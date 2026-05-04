"""
Eligibility Node - Digital Worker
====================================
Claude-powered eligibility and formulary assessment agent.

Intelligence design:
  Pure Python handles the mechanical eligibility call and clear-cut outcomes:
  - Ineligible patient (reject code present) -> DENIED, no LLM needed.
  - Eligible + on formulary + no DUR alerts -> APPROVED, no LLM needed.

  LLM reasoning activates for the judgment-intensive cases:
  - CONTRAINDICATED DUR alert (clinical context needed before hard stop)
  - HIGH/MODERATE DUR alerts where severity must be weighed against clinical need
  - PA required determination when formulary status is ambiguous
  - REMS-flagged drugs needing clinical context
  - Edge cases surfaced by the planner (e.g. step therapy, quantity limits)

The LLM agent receives:
  1. The eligibility SOP system prompt (from state["sop_context"]["eligibility"])
  2. The eligibility MCP tools
  3. Full clinical context: drug record, DUR alerts, formulary data, interactions
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig

from shared.agent_runner import (
    run_domain_agent,
    ELIGIBILITY_TOOLS,
    ELIGIBILITY_OUTPUT_SCHEMA,
)

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

_FALLBACK_SYSTEM_PROMPT = """You are the Eligibility and Formulary Assessment Agent for a
HIPAA-compliant electronic prescribing platform.

Your role is to interpret eligibility results, formulary status, and DUR alerts to
determine whether the order should proceed, requires prior authorization, or must be denied.

Clinical judgment responsibilities:
- Assess DUR alert severity in the context of the specific drug combination
- Determine whether a CONTRAINDICATED flag represents a true clinical hard stop
  or a theoretical interaction that the prescriber should be informed of
- Interpret partial formulary coverage and step therapy requirements
- Apply CMS 2026 PA rules for applicable drug classes

""" + ELIGIBILITY_OUTPUT_SCHEMA

# DUR severities requiring LLM judgment
_LLM_DUR_SEVERITIES = {"CONTRAINDICATED", "HIGH", "MODERATE"}


async def eligibility_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Run eligibility check, then apply LLM reasoning where needed.
    """
    clients  = config["configurable"]["mcp_clients"]
    client   = clients["eligibility"]
    mock_llm = config["configurable"].get("mock_llm")

    order    = state.get("raw_event", {})
    order_id = state.get("order_id", "")
    patient  = state.get("patient") or {}
    drug     = state.get("drug")    or {}

    audit:     list[dict] = []
    errors:    list[str]  = []
    sop_flags: list[dict] = []

    raw_insurance = patient.get("insurance") or {}
    # Insurance may be a list of plans — use the first (primary) plan
    insurance    = raw_insurance[0] if isinstance(raw_insurance, list) else raw_insurance
    bin_         = insurance.get("bin", "")
    member_id    = insurance.get("member_id", "")
    payer_id     = insurance.get("payer_id", "")
    payer_name   = insurance.get("payer_name", "")
    drug_ndc     = order.get("drug_ndc", "")
    drug_rxcui   = drug.get("rxcui", "")
    drug_schedule = drug.get("dea_schedule", "NON_CS")
    patient_id   = str(order.get("patient_id", ""))
    drug_interactions = state.get("drug_interactions") or []

    if not bin_ or not member_id:
        return {
            "eligibility": None,
            "requires_pa": False,
            "errors":      ["eligibility: missing insurance bin/member_id"],
            "audit_trail": audit,
        }

    # ── Step 1: Mechanical eligibility call (always Python) ──────────────
    try:
        elig_result = await client.call_tool(
            "eligibility_check",
            {
                "order_id":      order_id,
                "patient_id":    patient_id,
                "drug_ndc":      drug_ndc,
                "drug_rxcui":    drug_rxcui,
                "drug_schedule": drug_schedule,
                "bin":           bin_,
                "member_id":     member_id,
                "payer_id":      payer_id,
                "payer_name":    payer_name,
            },
        )
    except Exception as exc:
        return {
            "eligibility": None,
            "requires_pa": False,
            "errors":      [f"eligibility.check: {exc}"],
            "audit_trail": audit,
        }

    audit.append({
        "domain":    "eligibility", "action": "eligibility_check",
        "order_id":  order_id, "timestamp": datetime.utcnow().isoformat(),
        "outcome":   "eligible" if elig_result.get("eligible") else "ineligible",
    })

    # ── Ineligible: clear Python decision, no LLM ───────────────────────
    if not elig_result.get("eligible"):
        return {
            "eligibility": elig_result,
            "requires_pa": False,
            "errors":      [f"eligibility: patient not eligible — {elig_result.get('reject_codes', [])}"],
            "status":      "DENIED",
            "audit_trail": audit,
        }

    # ── Determine if LLM judgment is needed ─────────────────────────────
    dur_alerts   = elig_result.get("dur_alerts") or []
    formulary    = elig_result.get("formulary")  or {}
    rems_flagged = drug.get("rems_required", False)
    plan         = state.get("plan") or {}
    order_classif = state.get("order_classification") or {}

    dur_severities   = {a.get("severity") for a in dur_alerts}
    has_contraindicated = "CONTRAINDICATED" in dur_severities
    has_high_moderate   = bool(dur_severities & {"HIGH", "MODERATE"})
    llm_in_plan         = "eligibility" in plan.get("domains_needing_llm", [])
    ambiguous_pa        = formulary.get("pa_required") is None and not formulary.get("on_formulary")

    # CONTRAINDICATED is a deterministic Python hard stop — no LLM needed
    if has_contraindicated:
        contra_alerts = [a for a in dur_alerts if a.get("severity") == "CONTRAINDICATED"]
        desc = contra_alerts[0].get("description", "Contraindicated drug combination") if contra_alerts else "Contraindicated"
        errors.append(f"HARD STOP — DUR CONTRAINDICATED: {desc}")
        sop_flags.append({"flag": "DUR_CONTRAINDICATED", "description": desc, "domain": "eligibility"})
        audit.append({
            "domain": "eligibility", "action": "dur_hard_stop",
            "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
            "outcome": f"CONTRAINDICATED: {desc}",
        })
        return {
            "eligibility":       elig_result,
            "requires_pa":       False,
            "errors":            errors,
            "sop_flags":         sop_flags,
            "audit_trail":       audit,
            "status":            "DENIED",
            "agent_confidences": {"eligibility": 1.0},
        }

    use_llm = has_high_moderate or rems_flagged or llm_in_plan or ambiguous_pa

    if not use_llm:
        # ── Fast Python path: eligible, clean formulary, no DUR ─────────
        requires_pa = bool(
            formulary.get("pa_required") or not formulary.get("on_formulary")
        )
        if requires_pa:
            sop_flags.append({"flag": "PA_REQUIRED", "formulary": formulary})
        return {
            "eligibility":       elig_result,
            "requires_pa":       requires_pa,
            "errors":            errors,
            "sop_flags":         sop_flags,
            "audit_trail":       audit,
            "agent_confidences": {"eligibility": 1.0},
        }

    # ── LLM judgment path ────────────────────────────────────────────────
    sop_context   = state.get("sop_context") or {}
    system_prompt = sop_context.get("eligibility") or _FALLBACK_SYSTEM_PROMPT

    interaction_summary = _format_interactions(drug_interactions)
    dur_summary         = _format_dur_alerts(dur_alerts)

    user_message = f"""Assess the eligibility result for this eRx order.

Order ID:          {order_id}
Drug NDC:          {drug_ndc}
Drug Name:         {drug.get("name", "Unknown")}
DEA Schedule:      {drug_schedule}
REMS Required:     {rems_flagged}
Patient State:     {order.get("patient_state", "")}

ELIGIBILITY RESULT
==================
Eligible:          {elig_result.get("eligible")}
On Formulary:      {formulary.get("on_formulary")}
PA Required:       {formulary.get("pa_required")}
Formulary Tier:    {formulary.get("tier")}
Response Code:     {elig_result.get("response_code")}

DUR ALERTS
==========
{dur_summary}

DRUG INTERACTIONS (from gather step)
=====================================
{interaction_summary}

Edge cases from planner: {order_classif.get("edge_cases", [])}

Assess whether this order should proceed, requires PA, or must be denied.
Apply clinical judgment to the DUR alerts — a CONTRAINDICATED flag does not
automatically mean denial if the prescriber may be aware and has clinical justification.
Respond with your JSON decision."""

    decision = await run_domain_agent(
        domain="eligibility",
        system_prompt=system_prompt,
        user_message=user_message,
        tool_definitions=ELIGIBILITY_TOOLS,
        mcp_client=client,
        mock_llm=mock_llm,
    )

    # ── Unpack LLM decision ──────────────────────────────────────────────
    hard_stop        = decision.get("hard_stop", False)
    hard_stop_reason = decision.get("hard_stop_reason")
    requires_pa      = decision.get("requires_pa", False)
    confidence       = decision.get("confidence", 0.7)
    agent_errors     = decision.get("errors", [])
    agent_flags      = decision.get("flags", [])
    reasoning        = decision.get("reasoning", "")

    for err in agent_errors:
        errors.append(f"eligibility: {err}")
    for flag in agent_flags:
        sop_flags.append({"flag": flag, "domain": "eligibility"})
    if hard_stop and hard_stop_reason:
        errors.append(f"HARD STOP — {hard_stop_reason}")

    audit.append({
        "domain": "eligibility", "action": "llm_assessment",
        "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
        "outcome": f"requires_pa={requires_pa} hard_stop={hard_stop} conf={confidence:.2f}",
    })

    return {
        "eligibility":       elig_result,
        "requires_pa":       requires_pa,
        "errors":            errors,
        "sop_flags":         sop_flags,
        "audit_trail":       audit,
        "status":            "DENIED" if hard_stop else "PROCESSING",
        "agent_confidences": {"eligibility": confidence},
    }


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _format_dur_alerts(alerts: list[dict]) -> str:
    if not alerts:
        return "  None"
    lines = []
    for a in alerts:
        lines.append(
            f"  [{a.get('severity', 'UNKNOWN')}] {a.get('description', 'No description')} "
            f"(interacting: {a.get('interacting_drug', 'N/A')})"
        )
    return "\n".join(lines)


def _format_interactions(interactions: list[dict]) -> str:
    if not interactions:
        return "  None detected"
    lines = []
    for i in interactions:
        lines.append(
            f"  [{i.get('severity', 'UNKNOWN')}] {i.get('description', 'N/A')} "
            f"(interacting rxcui: {i.get('interacting_rxcui', 'N/A')})"
        )
    return "\n".join(lines)
