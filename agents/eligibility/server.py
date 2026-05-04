"""
eRx Platform -- Eligibility MCP Server
Port: 8108  |  Service: mcp-eligibility
"""

from __future__ import annotations
import os
from contextlib import asynccontextmanager
from fastmcp import FastMCP
from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-eligibility")
PORT = int(os.getenv("PORT", "8108"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="eligibility", port=PORT)
    yield
    await close_db()


mcp = FastMCP("mcp-eligibility", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    return {"service": "mcp-eligibility", "status": "ok", "port": PORT}


@mcp.tool()
async def eligibility_check(
    order_id: str,
    patient_id: str,
    drug_ndc: str,
    drug_rxcui: str,
    drug_schedule: str,
    bin: str,
    member_id: str,
    payer_id: str,
    payer_name: str,
    pcn: str | None = None,
    group_id: str | None = None,
    force_refresh: bool = False,
) -> dict:
    """
    Run NCPDP D.0 eligibility + formulary check for an order.

    Results are cached 24h. Set force_refresh=True to bypass cache.

    Returns: eligible (bool), formulary (tier/copay/PA required),
    dur_alerts (list), cached (bool), response_code.

    If formulary.prior_auth_required=True, the orchestrator must
    initiate a Prior Auth flow before routing to pharmacy.
    """
    from agents.eligibility.service import check_eligibility
    return await check_eligibility(
        order_id=order_id,
        patient_id=patient_id,
        drug_ndc=drug_ndc,
        drug_rxcui=drug_rxcui,
        drug_schedule=drug_schedule,
        bin=bin,
        member_id=member_id,
        payer_id=payer_id,
        payer_name=payer_name,
        pcn=pcn,
        group_id=group_id,
        force_refresh=force_refresh,
    )


@mcp.tool()
async def eligibility_get_cached(order_id: str) -> dict:
    """
    Retrieve the most recent (possibly expired) eligibility check for an order.
    Returns {"found": false} if no check exists. Includes "expired" flag.
    """
    from agents.eligibility.service import get_cached_check
    result = await get_cached_check(order_id)
    return result if result is not None else {"found": False, "order_id": order_id}


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
