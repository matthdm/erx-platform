"""
eRx Platform -- Prior Auth MCP Server
Port: 8109  |  Service: mcp-prior-auth
"""

from __future__ import annotations
import os
from contextlib import asynccontextmanager
from fastmcp import FastMCP
from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-prior-auth")
PORT = int(os.getenv("PORT", "8109"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="prior_auth", port=PORT)
    yield
    await close_db()


mcp = FastMCP("mcp-prior-auth", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    return {"service": "mcp-prior-auth", "status": "ok", "port": PORT}


@mcp.tool()
async def prior_auth_submit(
    order_id: str,
    patient_id: str,
    prescriber_npi: str,
    drug_ndc: str,
    drug_rxcui: str,
    payer_id: str,
    payer_name: str,
    bin: str,
    drug_schedule: str,
    patient_state: str,
    urgency: str = "STANDARD",
    pa_type: str = "DRUG",
    diagnosis_codes: list[str] | None = None,
) -> dict:
    """
    Submit a PA request to the payer.

    CMS 2026 SLA: Standard=7 days, Expedited=72h, Urgent=same day.

    Returns: pa_id, status (PENDING | APPROVED), auto_approved,
    gold_card_eligible, sla_deadline, pa_reference_id.

    If auto_approved=True, the order can proceed to pharmacy routing immediately.
    If status=PENDING, poll prior_auth_decision or wait for webhook.
    """
    from agents.prior_auth.service import submit_prior_auth
    return await submit_prior_auth(
        order_id=order_id, patient_id=patient_id,
        prescriber_npi=prescriber_npi, drug_ndc=drug_ndc, drug_rxcui=drug_rxcui,
        payer_id=payer_id, payer_name=payer_name, bin=bin,
        drug_schedule=drug_schedule, patient_state=patient_state,
        urgency=urgency, pa_type=pa_type, diagnosis_codes=diagnosis_codes,
    )


@mcp.tool()
async def prior_auth_status(pa_id: str, order_id: str | None = None) -> dict:
    """
    Check current PA status. Also updates sla_breached if SLA deadline has passed.
    Returns full PriorAuth document with sla_breached flag.
    """
    from agents.prior_auth.service import check_pa_status
    return await check_pa_status(pa_id, order_id=order_id)


@mcp.tool()
async def prior_auth_decision(
    pa_id: str,
    drug_schedule: str,
    diagnosis_codes: list[str] | None = None,
) -> dict:
    """
    Simulate receiving a payer decision on a PENDING PA.

    Updates status to APPROVED or DENIED with denial_reason/code.
    If already_decided=True, status was already set (idempotent).
    """
    from agents.prior_auth.service import process_pa_decision
    return await process_pa_decision(pa_id, drug_schedule, diagnosis_codes=diagnosis_codes)


@mcp.tool()
async def prior_auth_get_by_order(order_id: str) -> dict:
    """
    Fetch the PA record for an order. Returns {"found": false} if no PA exists.
    """
    from agents.prior_auth.service import get_pa_for_order
    result = await get_pa_for_order(order_id)
    return result if result is not None else {"found": False, "order_id": order_id}


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
