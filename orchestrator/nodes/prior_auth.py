"""
Prior Auth Node
===============
Submits a prior authorization request (or checks an existing one) via
the prior_auth MCP agent.

Lifecycle handled here:
  - First visit: call prior_auth_submit → creates the PA in MongoDB
  - Subsequent visits (workflow re-enters after a PA poll): call prior_auth_status
  - On APPROVED → allows routing to pharmacy node
  - On DENIED   → sets status=DENIED, short-circuits
  - On PENDING  → sets status=PENDING_PA (workflow will be polled externally)

SLA tracking is handled inside the prior_auth MCP agent (it detects breaches
on status check).  The node surfaces sla_breached=True as a flag.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig


async def prior_auth_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Submit PA or check existing PA status.  Route based on outcome.
    """
    clients  = config["configurable"]["mcp_clients"]
    client   = clients["prior_auth"]

    order    = state["raw_event"]
    order_id = state["order_id"]
    patient  = state.get("patient")   or {}
    drug     = state.get("drug")      or {}
    eligibility = state.get("eligibility") or {}

    audit:  list[dict] = []
    errors: list[str]  = []
    sop_flags: list[dict] = []

    # Insurance fields — may be a list of plans; use the first (primary)
    raw_insurance = patient.get("insurance") or {}
    insurance  = raw_insurance[0] if isinstance(raw_insurance, list) else raw_insurance
    payer_id   = insurance.get("payer_id", "")
    payer_name = insurance.get("payer_name", "")
    bin_       = insurance.get("bin", "")

    prescriber_npi = order.get("prescriber_npi", "")
    drug_ndc       = order.get("drug_ndc", "")
    drug_rxcui     = drug.get("rxcui", "")
    drug_schedule  = drug.get("dea_schedule", "NON_CS")
    patient_state  = order.get("patient_state", "")
    patient_id     = str(order.get("patient_id", ""))

    # ── Check if PA already exists for this order ─────────────────────
    existing_pa: dict | None = None
    try:
        existing_pa = await client.call_tool(
            "prior_auth_get_by_order", {"order_id": order_id}
        )
    except Exception:
        pass  # No existing PA — will submit fresh

    if existing_pa and existing_pa.get("id"):
        # PA already submitted — check its current status
        try:
            status_result = await client.call_tool(
                "prior_auth_status",
                {"pa_id": existing_pa["id"], "order_id": order_id},
            )
        except Exception as exc:
            errors.append(f"prior_auth.status: {exc}")
            return {
                "prior_auth":  existing_pa,
                "errors":      errors,
                "audit_trail": audit,
            }

        pa_status = status_result.get("status", "PENDING")
        sla_breached = status_result.get("sla_breached", False)

        audit.append({
            "domain":    "prior_auth",
            "action":    "status_check",
            "order_id":  order_id,
            "timestamp": datetime.utcnow().isoformat(),
            "outcome":   pa_status,
        })

        if sla_breached:
            sop_flags.append({
                "flag":       "PA_SLA_BREACHED",
                "pa_id":      existing_pa.get("id"),
                "sla_deadline": status_result.get("sla_deadline"),
            })
            errors.append(f"prior_auth: SLA breached for PA {existing_pa.get('id')}")

        return _build_pa_result(pa_status, status_result, errors, sop_flags, audit)

    # ── Submit new PA ─────────────────────────────────────────────────
    try:
        pa_result = await client.call_tool(
            "prior_auth_submit",
            {
                "order_id":      order_id,
                "patient_id":    patient_id,
                "prescriber_npi": prescriber_npi,
                "drug_ndc":      drug_ndc,
                "drug_rxcui":    drug_rxcui,
                "payer_id":      payer_id,
                "payer_name":    payer_name,
                "bin":           bin_,
                "drug_schedule": drug_schedule,
                "patient_state": patient_state,
            },
        )
    except Exception as exc:
        errors.append(f"prior_auth.submit: {exc}")
        return {
            "prior_auth":  None,
            "errors":      errors,
            "audit_trail": audit,
        }

    pa_status = pa_result.get("status", "PENDING")
    audit.append({
        "domain":    "prior_auth",
        "action":    "submit",
        "order_id":  order_id,
        "timestamp": datetime.utcnow().isoformat(),
        "outcome":   pa_status,
    })

    return _build_pa_result(pa_status, pa_result, errors, sop_flags, audit)


def _build_pa_result(
    pa_status: str,
    pa_data: dict,
    errors: list[str],
    sop_flags: list[dict],
    audit: list[dict],
) -> dict[str, Any]:
    """Map PA status to graph state fields."""
    if pa_status == "APPROVED":
        return {
            "prior_auth":  pa_data,
            "errors":      errors,
            "sop_flags":   sop_flags,
            "audit_trail": audit,
            "status":      "PROCESSING",
        }
    if pa_status == "DENIED":
        errors.append("prior_auth: PA denied by payer")
        return {
            "prior_auth":  pa_data,
            "errors":      errors,
            "sop_flags":   sop_flags,
            "audit_trail": audit,
            "status":      "DENIED",
        }
    # PENDING or unknown
    return {
        "prior_auth":  pa_data,
        "errors":      errors,
        "sop_flags":   sop_flags,
        "audit_trail": audit,
        "status":      "PENDING_PA",
    }
