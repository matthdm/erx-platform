"""
Prescriber Node - Digital Worker
==================================
Claude-powered prescriber validation agent.

This node is a true "digital worker" — it uses the Claude LLM with MCP
prescriber tools to autonomously validate the prescriber according to all
applicable regulatory requirements. The LLM decides which tools to call,
in what order, and synthesises a structured compliance decision.

Intelligence vs. Determinism design:
  - LLM reasoning is used when order_classification.domains_requiring_llm
    includes "prescriber" (set by planner) OR when the drug is controlled.
  - For NON_CS orders with no edge cases, we run a lightweight Python
    pre-screen (OIG + license) before falling back to LLM only if flags
    are raised. This avoids unnecessary API calls for trivial orders.

The LLM agent receives:
  1. The domain SOP system prompt (from state["sop_context"]["prescriber"])
     assembled by the planner from the active MongoDB SOP rules.
  2. The prescriber MCP tools (lookup, DEA, EPCS, license, NP authority, OIG).
  3. A structured task message with order context.

The agent autonomously:
  - Looks up the prescriber record
  - Runs all applicable validation tools
  - Reasons about edge cases (cross-state, NP authority, REMS)
  - Returns a structured JSON decision

Sets in state:
  - prescriber:          the looked-up prescriber record
  - requires_supervisor: True if NP/PA + CS + restricted practice
  - errors:              validation failures
  - sop_flags:           compliance flags
  - agent_confidences.prescriber: 0.0-1.0 LLM confidence
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig

from shared.agent_runner import (
    run_domain_agent,
    PRESCRIBER_TOOLS,
    PRESCRIBER_OUTPUT_SCHEMA,
)

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

_CONTROLLED = {"CII", "CIII", "CIV", "CV"}

# Default system prompt when planner has not pre-fetched SOPs
_FALLBACK_SYSTEM_PROMPT = """You are the Prescriber Compliance Agent for a HIPAA-compliant
electronic prescribing platform. Your role is to validate that the prescriber is legally
authorized to prescribe the ordered drug in the patient's state.

Mandatory checks (in order):
1. OIG LEIE exclusion — HARD STOP if excluded
2. Active state license in patient's state
3. DEA authority (controlled substances only) — schedule, state, expiry
4. EPCS enrollment (21 CFR 1311) — required for all e-CS orders
5. NP/PA practice authority (mid-level credentials only)

""" + PRESCRIBER_OUTPUT_SCHEMA


async def prescriber_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Claude-powered prescriber validation. Autonomous tool use + structured output.
    """
    clients    = config["configurable"]["mcp_clients"]
    mcp_client = clients["prescriber"]
    drug_client = clients["drug"]
    mock_llm   = config["configurable"].get("mock_llm")

    order    = state.get("raw_event", {})
    order_id = state.get("order_id", "")
    drug     = state.get("drug") or {}

    audit:     list[dict] = []
    errors:    list[str]  = []
    sop_flags: list[dict] = []

    prescriber_npi = order.get("prescriber_npi", "")
    patient_state  = order.get("patient_state", "")
    drug_schedule  = drug.get("dea_schedule", "NON_CS")
    drug_ndc       = order.get("drug_ndc", "")
    is_controlled  = drug_schedule in _CONTROLLED

    if not prescriber_npi:
        return {"prescriber": None, "errors": ["prescriber: no prescriber_npi on order"], "audit_trail": audit}

    # ── Determine whether to use LLM ────────────────────────────────────
    # Python handles standard CS validation (DEA, EPCS, NP authority).
    # LLM only activates for edge cases flagged by planner.
    plan = state.get("plan") or {}
    order_classification = state.get("order_classification") or {}
    domains_needing_llm = plan.get("domains_needing_llm", [])
    use_llm = "prescriber" in domains_needing_llm

    # ── Get SOP system prompt from planner ───────────────────────────────
    sop_context  = state.get("sop_context") or {}
    system_prompt = sop_context.get("prescriber") or _FALLBACK_SYSTEM_PROMPT

    # ── Build task message ───────────────────────────────────────────────
    rems_note = ""
    if drug.get("rems_required"):
        rems_note = f"\nREMS program: {drug.get('rems_program')} — verify prescriber enrollment."

    edge_cases = order_classification.get("edge_cases", [])
    edge_note  = f"\nEdge cases flagged by planner: {edge_cases}" if edge_cases else ""

    user_message = f"""Validate the prescriber for this eRx order.

Order ID:       {order_id}
Prescriber NPI: {prescriber_npi}
Patient State:  {patient_state}
Drug NDC:       {drug_ndc}
Drug Name:      {drug.get("name", "Unknown")}
DEA Schedule:   {drug_schedule}
Controlled:     {is_controlled}{rems_note}{edge_note}

Use the available tools to look up the prescriber and run all applicable validation
checks. Be thorough. After completing your tool calls, provide your final compliance
decision as a JSON object."""

    audit.append({
        "domain": "prescriber", "action": "validation_start",
        "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
        "outcome": f"llm={use_llm}",
    })

    # ── Run LLM agent (edge cases) or Python validation (standard) ──────
    if use_llm:
        decision = await _run_llm_agent(
            system_prompt=system_prompt,
            user_message=user_message,
            mcp_client=mcp_client,
            mock_llm=mock_llm,
        )
    elif is_controlled:
        decision = await _run_python_cs_screen(
            prescriber_npi=prescriber_npi,
            patient_state=patient_state,
            drug_schedule=drug_schedule,
            order_id=order_id,
            mcp_client=mcp_client,
        )
    else:
        decision = await _run_python_screen(
            prescriber_npi=prescriber_npi,
            patient_state=patient_state,
            order_id=order_id,
            mcp_client=mcp_client,
        )

    # ── Unpack decision ──────────────────────────────────────────────────
    is_valid           = decision.get("valid", False)
    requires_supervisor = decision.get("requires_supervisor", False)
    hard_stop          = decision.get("hard_stop", False)
    hard_stop_reason   = decision.get("hard_stop_reason")
    confidence         = decision.get("confidence", 0.5)
    agent_errors       = decision.get("errors", [])
    agent_flags        = decision.get("flags", [])
    reasoning          = decision.get("reasoning", "")

    for err in agent_errors:
        errors.append(f"prescriber: {err}")

    for flag in agent_flags:
        sop_flags.append({"flag": flag, "domain": "prescriber"})

    if hard_stop and hard_stop_reason:
        errors.append(f"HARD STOP — {hard_stop_reason}")

    audit.append({
        "domain": "prescriber", "action": "validation_complete",
        "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
        "outcome": f"valid={is_valid} confidence={confidence:.2f} reasoning={reasoning[:80]}",
    })

    # ── Fetch prescriber record for state (best-effort) ──────────────────
    prescriber = decision.get("prescriber_record")
    if not prescriber:
        try:
            prescriber = await mcp_client.call_tool(
                "prescriber_lookup_npi", {"npi": prescriber_npi}
            )
        except Exception:
            prescriber = {"npi": prescriber_npi}

    return {
        "prescriber":          prescriber,
        "requires_supervisor": requires_supervisor,
        "errors":              errors,
        "sop_flags":           sop_flags,
        "audit_trail":         audit,
        "status":              "DENIED" if hard_stop else "PROCESSING",
        "agent_confidences":   {"prescriber": confidence},
    }


# ---------------------------------------------------------------------------
# LLM agent path
# ---------------------------------------------------------------------------

async def _run_llm_agent(
    system_prompt: str,
    user_message: str,
    mcp_client: Any,
    mock_llm: Any,
) -> dict:
    """Run the full Claude prescriber agent with tool use."""
    return await run_domain_agent(
        domain="prescriber",
        system_prompt=system_prompt,
        user_message=user_message,
        tool_definitions=PRESCRIBER_TOOLS,
        mcp_client=mcp_client,
        mock_llm=mock_llm,
    )


# ---------------------------------------------------------------------------
# Lightweight Python pre-screen for NON_CS low-risk orders
# ---------------------------------------------------------------------------

async def _run_python_screen(
    prescriber_npi: str,
    patient_state: str,
    order_id: str,
    mcp_client: Any,
) -> dict:
    """
    Fast Python validation for low-risk (NON_CS, no edge cases) orders.
    Only checks OIG + license. Returns the same shape as the LLM decision.
    """
    flags: list[str] = []
    errors: list[str] = []
    hard_stop = False
    hard_stop_reason = None

    # OIG check
    try:
        oig = await mcp_client.call_tool("prescriber_oig_check", {"npi": prescriber_npi, "order_id": order_id})
        if oig.get("hard_stop"):
            hard_stop = True
            hard_stop_reason = f"OIG excluded: {oig.get('message', 'prescriber excluded')}"
            errors.append(hard_stop_reason)
        else:
            flags.append("OIG_CLEAR")
    except Exception as exc:
        errors.append(f"oig_check failed: {exc}")

    # License check
    try:
        lic = await mcp_client.call_tool(
            "prescriber_validate_license", {"npi": prescriber_npi, "state": patient_state, "order_id": order_id}
        )
        if lic.get("valid"):
            flags.append("LICENSE_VALID")
        else:
            errors.append(lic.get("reason", "No active license"))
    except Exception as exc:
        errors.append(f"license_check failed: {exc}")

    valid = not hard_stop and not errors
    return {
        "valid":               valid,
        "confidence":          0.9 if valid else 0.95,
        "requires_supervisor": False,
        "hard_stop":           hard_stop,
        "hard_stop_reason":    hard_stop_reason,
        "flags":               flags,
        "reasoning":           "Python pre-screen: OIG + license only (NON_CS low-risk).",
        "errors":              errors,
    }


# ---------------------------------------------------------------------------
# Python validation for controlled substance orders
# ---------------------------------------------------------------------------

async def _run_python_cs_screen(
    prescriber_npi: str,
    patient_state: str,
    drug_schedule: str,
    order_id: str,
    mcp_client: Any,
) -> dict:
    """
    Python validation for CS orders: OIG + license + DEA + EPCS + NP authority.
    Returns the same shape as the LLM decision dict.
    """
    flags: list[str] = []
    errors: list[str] = []
    hard_stop = False
    hard_stop_reason = None
    requires_supervisor = False

    # OIG check
    try:
        oig = await mcp_client.call_tool("prescriber_oig_check", {"npi": prescriber_npi, "order_id": order_id})
        if oig.get("hard_stop"):
            hard_stop = True
            hard_stop_reason = f"OIG excluded: {oig.get('message', 'prescriber excluded')}"
            errors.append(hard_stop_reason)
        else:
            flags.append("OIG_CLEAR")
    except Exception as exc:
        errors.append(f"oig_check failed: {exc}")

    # License check
    try:
        lic = await mcp_client.call_tool(
            "prescriber_validate_license", {"npi": prescriber_npi, "state": patient_state, "order_id": order_id}
        )
        if lic.get("valid"):
            flags.append("LICENSE_VALID")
        else:
            errors.append(lic.get("reason", "No active license in patient state"))
    except Exception as exc:
        errors.append(f"license_check failed: {exc}")

    # DEA validation for CS
    try:
        dea = await mcp_client.call_tool(
            "prescriber_validate_dea",
            {"npi": prescriber_npi, "state": patient_state, "drug_schedule": drug_schedule, "order_id": order_id},
        )
        if dea.get("valid"):
            flags.append("DEA_VALID")
        else:
            errors.append(f"DEA invalid: {dea.get('reason', 'No DEA registration for schedule/state')}")
    except Exception as exc:
        errors.append(f"dea_check failed: {exc}")

    # EPCS validation (required for all e-CS prescriptions)
    try:
        epcs = await mcp_client.call_tool(
            "prescriber_validate_epcs", {"npi": prescriber_npi, "order_id": order_id}
        )
        if epcs.get("valid"):
            flags.append("EPCS_VALID")
        else:
            errors.append(f"EPCS invalid: {epcs.get('reason', 'Not enrolled in EPCS')}")
    except Exception as exc:
        errors.append(f"epcs_check failed: {exc}")

    # Prescriber lookup — check credential for NP/PA authority
    prescriber_record: dict = {}
    try:
        prescriber_record = await mcp_client.call_tool("prescriber_lookup_npi", {"npi": prescriber_npi}) or {}
    except Exception:
        pass

    credential = prescriber_record.get("credential", "").upper()
    if credential in ("NP", "PA", "APRN", "CNM"):
        try:
            np_auth = await mcp_client.call_tool(
                "prescriber_np_authority", {"npi": prescriber_npi, "state": patient_state}
            )
            authority = np_auth.get("authority", "UNKNOWN")
            if authority == "RESTRICTED":
                requires_supervisor = True
                errors.append(
                    f"prescriber.np_authority: RESTRICTED — {credential} in {patient_state} "
                    f"requires co-sign for {drug_schedule}"
                )
                flags.append("NP_AUTHORITY_CHECK")
            else:
                flags.append(f"NP_AUTHORITY_{authority}")
        except Exception as exc:
            errors.append(f"np_authority_check failed: {exc}")

    valid = not hard_stop and not requires_supervisor and not [e for e in errors if "DEA invalid" in e or "EPCS invalid" in e]
    return {
        "valid":               valid,
        "confidence":          0.95 if valid else 0.9,
        "requires_supervisor": requires_supervisor,
        "hard_stop":           hard_stop,
        "hard_stop_reason":    hard_stop_reason,
        "flags":               flags,
        "reasoning":           f"Python CS screen: OIG + license + DEA + EPCS + NP authority ({drug_schedule}).",
        "errors":              errors,
        "prescriber_record":   prescriber_record,
    }
