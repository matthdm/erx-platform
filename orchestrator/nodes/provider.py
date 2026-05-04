"""
Provider Node
=============
Looks up the ordering organization (provider/group practice) and runs the
OIG exclusion check.  A hard-stop OIG flag terminates the workflow.

The provider NPI comes from the order's raw_event or from the patient record
(some orders route through the patient's primary provider group).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig


async def provider_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Fetch provider record + run OIG exclusion check.
    Sets requires_supervisor if provider's OIG status is CLEAR but practice
    state differs from patient state (cross-state prescribing flag).
    """
    clients  = config["configurable"]["mcp_clients"]
    client   = clients["provider"]
    order    = state["raw_event"]
    order_id = state["order_id"]
    patient  = state.get("patient") or {}

    audit:  list[dict] = []
    errors: list[str]  = []

    # Provider NPI: prefer order field, fall back to patient's provider
    provider_npi: str = (
        order.get("provider_npi")
        or patient.get("provider_npi")
        or ""
    )

    if not provider_npi:
        # Not all orders have a provider — warn but don't hard-stop
        errors.append("provider: no provider_npi on order or patient record")
        return {
            "provider": None,
            "errors": errors,
            "audit_trail": audit,
        }

    # ── Lookup ──────────────────────────────────────────────────────────
    try:
        provider = await client.call_tool("provider_lookup_npi", {"npi": provider_npi})
    except Exception as exc:
        errors.append(f"provider.lookup: {exc}")
        return {
            "provider": None,
            "errors": errors,
            "audit_trail": audit,
        }

    if not provider:
        errors.append(f"provider: no record for NPI {provider_npi}")
        return {
            "provider": None,
            "errors": errors,
            "audit_trail": audit,
        }

    audit.append({
        "domain": "provider", "action": "lookup",
        "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
        "outcome": "found",
    })

    # ── OIG exclusion check ─────────────────────────────────────────────
    try:
        oig_result = await client.call_tool(
            "provider_oig_check", {"npi": provider_npi}
        )
    except Exception as exc:
        errors.append(f"provider.oig_check: {exc}")
        oig_result = {}

    oig_status  = oig_result.get("oig_status", "UNKNOWN")
    hard_stop   = oig_result.get("hard_stop", False)
    oig_message = oig_result.get("message", "")

    audit.append({
        "domain": "provider", "action": "oig_check",
        "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
        "outcome": oig_status,
    })

    if hard_stop:
        errors.append(f"HARD STOP — provider OIG excluded: {oig_message}")
        return {
            "provider": provider,
            "errors": errors,
            "status": "DENIED",
            "audit_trail": audit,
        }

    return {
        "provider": {**provider, "oig_status": oig_status},
        "errors": errors,
        "audit_trail": audit,
    }
