"""
eRx Platform -- Orders MCP Server
Port: 8104  |  Service: mcp-orders
"""

from __future__ import annotations
import os
from contextlib import asynccontextmanager
from fastmcp import FastMCP
from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-orders")
PORT = int(os.getenv("PORT", "8104"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="orders", port=PORT)
    yield
    await close_db()


mcp = FastMCP("mcp-orders", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    return {"service": "mcp-orders", "status": "ok", "port": PORT}


@mcp.tool()
async def order_create(payload: dict) -> dict:
    """
    Create a new prescription order from an NCPDP SCRIPT NewRx payload.
    Required keys: patient_id, prescriber_npi, drug_ndc, sig_text,
    quantity, quantity_unit, days_supply, patient_state, prescriber_state.
    """
    from agents.orders.service import create_order
    return await create_order(payload)


@mcp.tool()
async def order_lookup(order_id: str) -> dict:
    """Fetch an order by MongoDB ObjectId."""
    from agents.orders.service import lookup_order
    return await lookup_order(order_id)


@mcp.tool()
async def order_lookup_message_id(message_id: str) -> dict:
    """Fetch order by NCPDP MessageID (idempotency). Returns {"found": false} if missing."""
    from agents.orders.service import lookup_by_message_id
    result = await lookup_by_message_id(message_id)
    return result if result is not None else {"found": False, "message_id": message_id}


@mcp.tool()
async def order_update_status(
    order_id: str,
    new_status: str,
    agent: str,
    notes: str = "",
    actor: str | None = None,
) -> dict:
    """
    Transition order to new status. Appends to status_history.
    Valid statuses: RECEIVED | VALIDATING | PENDING_PA | PA_APPROVED | PA_DENIED |
    PENDING_HUMAN | APPROVED | SENT_TO_PHARMACY | DISPENSED | CANCELLED | REJECTED.
    """
    from agents.orders.service import update_status
    return await update_status(order_id, new_status, agent, notes=notes, actor=actor)


@mcp.tool()
async def order_get_by_patient(
    patient_id: str,
    status: str | None = None,
    limit: int = 50,
) -> dict:
    """Get all orders for a patient. Optionally filter by status."""
    from agents.orders.service import get_orders_by_patient
    results = await get_orders_by_patient(patient_id, status=status, limit=limit)
    return {"orders": results, "count": len(results)}


@mcp.tool()
async def order_get_by_prescriber(
    prescriber_npi: str,
    status: str | None = None,
    limit: int = 50,
) -> dict:
    """Get orders by prescriber NPI. Optionally filter by status."""
    from agents.orders.service import get_orders_by_prescriber
    results = await get_orders_by_prescriber(prescriber_npi, status=status, limit=limit)
    return {"orders": results, "count": len(results)}


@mcp.tool()
async def order_validate_refills(
    order_id: str,
    drug_schedule: str,
    requested_refills: int,
) -> dict:
    """
    Validate refill count against federal DEA schedule limits.
    CII=0, CIII-IV=5, CV=5, NON_CS=11 max. HARD STOP if exceeded.
    """
    from agents.orders.service import validate_refills
    return await validate_refills(order_id, drug_schedule, requested_refills)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
