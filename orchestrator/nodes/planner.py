"""
Planner Node
=============
First LLM node in the graph. Runs immediately after gather (so patient,
drug, and sig records are available) and before any domain validation.

Responsibilities:
  1. Classify the order: risk level, DEA schedule, REMS, edge cases.
  2. Pre-fetch all relevant SOPs from MongoDB (Python — no LLM needed here).
  3. Call Claude to reason over the order + SOPs and produce an execution plan.
  4. Write sop_context (per-domain system prompts) and order_classification
     + plan into state for downstream digital workers to consume.

Why LLM here?
  The planner detects scenarios that pure Python cannot resolve:
  - Cross-state prescribing ambiguity (patient in FL, prescriber licensed in TX)
  - REMS programs with partial enrollment history
  - Drug-class combinations that warrant elevated scrutiny beyond schedule alone
  - State-specific SOP combinations that interact (e.g. FL + CII + telehealth)
  The planner's output tells downstream agents which SOPs are active and what
  to watch for, enabling targeted LLM reasoning only where needed.

Planner does NOT call any MCP tools — it works from:
  - state["raw_event"]: order fields (patient_state, prescriber_npi, drug_ndc)
  - state["patient"]:   insurance, demographics
  - state["drug"]:      schedule, REMS, interactions
  - MongoDB SOP collection: via sop_injection.build_system_prompt / get_rules_by_codes
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.runnables import RunnableConfig

# Allow sop_injection to find canonical_schemas
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from shared.agent_runner import run_domain_agent, PLANNER_OUTPUT_SCHEMA

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

# Controlled substance schedules that require elevated scrutiny
_CONTROLLED = {"CII", "CIII", "CIV", "CV"}

# States with restricted NP practice authority for CS (AANP 2026)
_RESTRICTED_NP_STATES = {"FL", "TX", "GA", "OK", "TN", "SC", "NC", "AL", "MS"}


async def planner_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    LLM-powered order classification and SOP pre-fetch.

    Injects into state:
      - sop_context:         {domain: system_prompt_string} for each domain agent
      - order_classification: structured classification dict
      - plan:                 planner's execution guidance
    """
    order    = state.get("raw_event", {})
    order_id = state.get("order_id", "")
    patient  = state.get("patient") or {}
    drug     = state.get("drug") or {}

    audit:  list[dict] = []
    errors: list[str]  = []

    patient_state  = order.get("patient_state", "")
    drug_schedule  = drug.get("dea_schedule", "NON_CS")
    rems_required  = drug.get("rems_required", False)
    rems_program   = drug.get("rems_program", "")
    is_controlled  = drug_schedule in _CONTROLLED

    # ── 1. Pre-fetch SOPs from MongoDB (Python) ──────────────────────────
    sop_context: dict[str, str] = {}
    try:
        sop_context = await _fetch_sop_context(
            patient_state=patient_state,
            drug_schedule=drug_schedule,
            is_controlled=is_controlled,
        )
        audit.append({
            "domain":    "planner",
            "action":    "sop_fetch",
            "order_id":  order_id,
            "timestamp": datetime.utcnow().isoformat(),
            "outcome":   f"{len(sop_context)} domain prompts fetched",
        })
    except Exception as exc:
        errors.append(f"planner.sop_fetch: {exc}")
        # Fallback: empty dict — downstream agents will use their own minimal fallback prompts
        sop_context = {}

    # ── 2. Build planner system prompt ───────────────────────────────────
    system_prompt = _build_planner_system_prompt()

    # ── 3. Build user message with full order context ────────────────────
    user_message = _build_planner_user_message(
        order_id=order_id,
        order=order,
        patient=patient,
        drug=drug,
        sop_summary=_summarise_sop_context(sop_context),
    )

    # ── 4. Call Claude planner ───────────────────────────────────────────
    mock_llm = config.get("configurable", {}).get("mock_llm")

    try:
        classification = await run_domain_agent(
            domain="planner",
            system_prompt=system_prompt,
            user_message=user_message,
            tool_definitions=[],   # planner uses no tools — pure reasoning
            mcp_client=_NoopClient(),
            model=MODEL,
            mock_llm=mock_llm,
        )
        audit.append({
            "domain":    "planner",
            "action":    "order_classification",
            "order_id":  order_id,
            "timestamp": datetime.utcnow().isoformat(),
            "outcome":   classification.get("risk_level", "UNKNOWN"),
        })
    except Exception as exc:
        errors.append(f"planner.llm: {exc}")
        # Fallback classification — conservative
        classification = _fallback_classification(drug_schedule, is_controlled, rems_required)

    # ── 5. Inject specific SOP rules flagged by planner ──────────────────
    key_sop_codes = classification.get("key_sop_codes", [])
    if key_sop_codes:
        try:
            injected = await _inject_specific_rules(key_sop_codes, sop_context)
            sop_context = injected
        except Exception as exc:
            errors.append(f"planner.sop_inject: {exc}")

    return {
        "sop_context":          sop_context,
        "order_classification": classification,
        "plan": {
            "risk_level":          classification.get("risk_level", "MODERATE"),
            "domains_needing_llm": classification.get("domains_requiring_llm", []),
            "edge_cases":          classification.get("edge_cases", []),
            "routing_notes":       classification.get("routing_notes", ""),
        },
        "errors":      errors,
        "audit_trail": audit,
    }


# ---------------------------------------------------------------------------
# SOP fetch helpers
# ---------------------------------------------------------------------------

async def _fetch_sop_context(
    patient_state: str,
    drug_schedule: str,
    is_controlled: bool,
) -> dict[str, str]:
    """
    Fetch system prompts for each relevant domain from MongoDB.
    Returns a dict keyed by domain name.
    """
    from sops.sop_injection import build_system_prompt
    from canonical_schemas import DEASchedule

    schedule_enum = _str_to_schedule(drug_schedule)

    domains = ["prescriber", "eligibility", "pharmacy", "prior_auth"]
    sop_context: dict[str, str] = {}

    for domain in domains:
        try:
            prompt = await build_system_prompt(
                domain=domain,
                patient_state=patient_state,
                prescriber_state=patient_state,  # refined later if cross-state detected
                drug_schedule=schedule_enum,
            )
            sop_context[domain] = prompt
        except Exception:
            sop_context[domain] = ""

    return sop_context


async def _inject_specific_rules(
    rule_codes: list[str],
    sop_context: dict[str, str],
) -> dict[str, str]:
    """
    Fetch specific SOP rules by code and append them to the relevant
    domain prompts. Used when the planner detects a known edge case.
    """
    from sops.sop_injection import get_rules_by_codes, format_rules_as_text

    rules = await get_rules_by_codes(rule_codes)
    if not rules:
        return sop_context

    injected_text = format_rules_as_text(rules)
    updated = dict(sop_context)

    # Append to each domain that has rules for these codes
    injected_domains = {r.domain for r in rules}
    for domain in injected_domains:
        if domain in updated:
            updated[domain] = updated[domain] + "\n\n" + injected_text
        else:
            updated[domain] = injected_text

    return updated


def _str_to_schedule(s: str):
    """Convert schedule string to DEASchedule enum, defaulting to NON_CS."""
    try:
        from canonical_schemas import DEASchedule
        return DEASchedule(s)
    except Exception:
        from canonical_schemas import DEASchedule
        return DEASchedule.NON_CS


def _summarise_sop_context(sop_context: dict[str, str]) -> str:
    """Build a brief summary of which SOP domains were loaded (for the LLM message)."""
    parts = []
    for domain, prompt in sop_context.items():
        line_count = len(prompt.splitlines()) if prompt else 0
        parts.append(f"  - {domain}: {line_count} lines of SOP context loaded")
    return "\n".join(parts) if parts else "  (no SOP context available)"


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

def _build_planner_system_prompt() -> str:
    return f"""You are the eRx Order Planner for a HIPAA-compliant electronic prescribing platform.

Your role is to analyze an incoming prescription order and produce a precise execution plan
for the downstream domain agents (digital workers) that will validate it.

You have access to pre-fetched SOP (Standard Operating Procedure) context from the platform's
MongoDB SOP repository. Your job is to classify the order and identify which edge cases apply.

Key classification dimensions:
1. DEA schedule and controlled substance status
2. Whether the prescriber is likely a mid-level practitioner (NP/PA/APRN)
3. Patient state and whether restricted NP practice authority applies
4. REMS drug programs (iPLEDGE, TIRF REMS, Clozapine REMS)
5. Drug interactions requiring clinical judgment
6. Cross-state prescribing scenarios
7. Telemedicine flags

For each edge case detected, cite the specific SOP rule code(s) from the loaded context.
If no relevant SOPs are loaded, note the gap.

{PLANNER_OUTPUT_SCHEMA}"""


def _build_planner_user_message(
    order_id: str,
    order: dict,
    patient: dict,
    drug: dict,
    sop_summary: str,
) -> str:
    raw_insurance = patient.get("insurance") or {}
    insurance = raw_insurance[0] if isinstance(raw_insurance, list) else raw_insurance
    drug_interactions = []  # available in state but not passed here — keep planner focused

    return f"""Analyze this eRx order and produce the execution plan.

ORDER DETAILS
=============
Order ID:        {order_id}
Patient State:   {order.get("patient_state", "UNKNOWN")}
Prescriber NPI:  {order.get("prescriber_npi", "UNKNOWN")}
Drug NDC:        {order.get("drug_ndc", "UNKNOWN")}
Days Supply:     {order.get("days_supply", "N/A")}
Refills:         {order.get("refills_requested", 0)}

DRUG RECORD
===========
Name:          {drug.get("name", "Unknown")}
DEA Schedule:  {drug.get("dea_schedule", "NON_CS")}
REMS Required: {drug.get("rems_required", False)}
REMS Program:  {drug.get("rems_program") or "N/A"}
Specialty:     {drug.get("is_specialty", False)}

INSURANCE / PAYER
=================
Payer ID:      {insurance.get("payer_id", "UNKNOWN")}
BIN:           {insurance.get("bin", "UNKNOWN")}

LOADED SOP CONTEXT
==================
{sop_summary}

Based on the above, classify this order and identify which downstream agents need LLM
reasoning vs. deterministic Python validation. Cite specific SOP codes where relevant.
Produce your JSON plan now."""


# ---------------------------------------------------------------------------
# Fallback helpers
# ---------------------------------------------------------------------------

def _fallback_classification(
    drug_schedule: str,
    is_controlled: bool,
    rems_required: bool,
) -> dict:
    """Conservative fallback when LLM call fails."""
    risk_level = "HIGH" if drug_schedule == "CII" else ("MODERATE" if is_controlled else "LOW")
    domains_needing_llm = ["prescriber"] if is_controlled else []
    if rems_required:
        domains_needing_llm.append("eligibility")
    return {
        "risk_level":            risk_level,
        "is_controlled":         is_controlled,
        "dea_schedule":          drug_schedule,
        "rems_required":         rems_required,
        "edge_cases":            [],
        "domains_requiring_llm": domains_needing_llm,
        "key_sop_codes":         [],
        "routing_notes":         "Fallback classification — LLM call failed.",
    }


class _NoopClient:
    """Placeholder MCP client for the planner (which calls no MCP tools)."""
    async def call_tool(self, tool_name: str, arguments: dict) -> dict:
        return {}
