"""
Pharmacy Node
=============
Validates that the dispensing pharmacy can fulfill all requirements of this order:

  - CII dispensing capability (if controlled substance)
  - Specialty dispensing (if specialty drug)
  - Compounding capability (if compound order)
  - REMS pharmacy enrollment (if drug has REMS program)
  - Surescripts / eprescribing active

On success: sets status=APPROVED and updates the order via the orders MCP agent.
On failure: sets status=DENIED (hard stop — cannot dispense at selected pharmacy).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig


async def pharmacy_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Validate pharmacy capability and finalize the order status.
    """
    clients  = config["configurable"]["mcp_clients"]
    pharm_client  = clients["pharmacy"]
    orders_client = clients["orders"]

    order    = state["raw_event"]
    order_id = state["order_id"]
    drug     = state.get("drug") or {}

    audit:  list[dict] = []
    errors: list[str]  = []
    sop_flags: list[dict] = []

    ncpdp_id      = order.get("pharmacy_ncpdp_id", "")
    drug_ndc      = order.get("drug_ndc", "")
    drug_schedule = drug.get("dea_schedule", "NON_CS")
    rems_program  = drug.get("rems_program")

    is_cii         = drug_schedule == "CII"
    is_specialty   = drug.get("is_specialty", False)
    is_compounding = order.get("is_compounding", False)

    if not ncpdp_id:
        errors.append("pharmacy: no pharmacy_ncpdp_id on order")
        return {
            "pharmacy":    None,
            "errors":      errors,
            "status":      "DENIED",
            "audit_trail": audit,
        }

    # ── Pharmacy lookup ──────────────────────────────────────────────────
    try:
        pharmacy = await pharm_client.call_tool(
            "pharmacy_lookup_ncpdp", {"ncpdp_id": ncpdp_id}
        )
    except Exception as exc:
        errors.append(f"pharmacy.lookup: {exc}")
        return {
            "pharmacy":    None,
            "errors":      errors,
            "status":      "DENIED",
            "audit_trail": audit,
        }

    if not pharmacy:
        errors.append(f"pharmacy: no record for NCPDP {ncpdp_id}")
        return {
            "pharmacy":    None,
            "errors":      errors,
            "status":      "DENIED",
            "audit_trail": audit,
        }

    audit.append({
        "domain":    "pharmacy",
        "action":    "lookup",
        "order_id":  order_id,
        "timestamp": datetime.utcnow().isoformat(),
        "outcome":   "found",
    })

    # ── Capability check ─────────────────────────────────────────────────
    try:
        cap = await pharm_client.call_tool(
            "pharmacy_capability_check",
            {
                "ncpdp_id":            ncpdp_id,
                "requires_cii":        is_cii,
                "requires_specialty":  is_specialty,
                "requires_compounding": is_compounding,
                "rems_program":        rems_program,
                "order_id":            order_id,
            },
        )
    except Exception as exc:
        errors.append(f"pharmacy.capability_check: {exc}")
        return {
            "pharmacy":    pharmacy,
            "errors":      errors,
            "status":      "DENIED",
            "audit_trail": audit,
        }

    audit.append({
        "domain":    "pharmacy",
        "action":    "capability_check",
        "order_id":  order_id,
        "timestamp": datetime.utcnow().isoformat(),
        "outcome":   "capable" if cap.get("capable") else "not_capable",
    })

    if not cap.get("capable"):
        missing = cap.get("missing_capabilities", [])
        errors.append(
            f"HARD STOP — pharmacy cannot fulfill order: missing {missing}"
        )
        sop_flags.append({
            "flag":                "PHARMACY_INCAPABLE",
            "missing_capabilities": missing,
            "ncpdp_id":            ncpdp_id,
        })
        # Update order status in MongoDB
        await _update_order_status(orders_client, order_id, "DENIED", audit)
        return {
            "pharmacy":    {**pharmacy, "capability": cap},
            "errors":      errors,
            "sop_flags":   sop_flags,
            "status":      "DENIED",
            "audit_trail": audit,
        }

    # ── All checks passed — APPROVE ──────────────────────────────────────
    audit.append({
        "domain":    "pharmacy",
        "action":    "order_approved",
        "order_id":  order_id,
        "timestamp": datetime.utcnow().isoformat(),
        "outcome":   "APPROVED",
    })

    await _update_order_status(orders_client, order_id, "APPROVED", audit)

    return {
        "pharmacy":    {**pharmacy, "capability": cap},
        "errors":      errors,
        "sop_flags":   sop_flags,
        "status":      "APPROVED",
        "audit_trail": audit,
        "agent_confidences": {"pharmacy": 1.0},
    }


async def _update_order_status(
    orders_client: Any,
    order_id: str,
    new_status: str,
    audit: list[dict],
) -> None:
    """Update order status in MongoDB via the orders MCP agent."""
    try:
        await orders_client.call_tool(
            "order_update_status",
            {"order_id": order_id, "status": new_status},
        )
    except Exception as exc:
        audit.append({
            "domain":    "pharmacy",
            "action":    "order_status_update_failed",
            "order_id":  order_id,
            "timestamp": datetime.utcnow().isoformat(),
            "outcome":   str(exc),
        })
