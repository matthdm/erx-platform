"""
eRx Platform -- Pharmacy MCP Server
Port: 8107  |  Service: mcp-pharmacy
"""

from __future__ import annotations
import os
from contextlib import asynccontextmanager
from fastmcp import FastMCP
from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-pharmacy")
PORT = int(os.getenv("PORT", "8107"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="pharmacy", port=PORT)
    yield
    await close_db()


mcp = FastMCP("mcp-pharmacy", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    """Health check."""
    return {"service": "mcp-pharmacy", "status": "ok", "port": PORT}


@mcp.tool()
async def pharmacy_lookup_ncpdp(ncpdp_id: str) -> dict:
    """Fetch pharmacy by 7-digit NCPDP ID. Returns {"found": false} if not found."""
    from agents.pharmacy.service import lookup_by_ncpdp
    result = await lookup_by_ncpdp(ncpdp_id)
    return result if result is not None else {"found": False, "ncpdp_id": ncpdp_id}


@mcp.tool()
async def pharmacy_lookup_npi(npi: str) -> dict:
    """Fetch pharmacy by NPI."""
    from agents.pharmacy.service import lookup_by_npi
    result = await lookup_by_npi(npi)
    return result if result is not None else {"found": False, "npi": npi}


@mcp.tool()
async def pharmacy_search(
    state: str,
    pharmacy_type: str | None = None,
    surescripts_active: bool | None = None,
    limit: int = 20,
) -> dict:
    """
    Search pharmacies by state, type, and Surescripts status.

    Args:
        state:              2-letter state code.
        pharmacy_type:      RETAIL | MAIL_ORDER | SPECIALTY | COMPOUNDING | HOSPITAL | LONG_TERM_CARE.
        surescripts_active: Filter by Surescripts routing availability.
        limit:              Max results (default 20).
    """
    from agents.pharmacy.service import search_pharmacies
    results = await search_pharmacies(state, pharmacy_type=pharmacy_type,
                                      surescripts_active=surescripts_active, limit=limit)
    return {"results": results, "count": len(results)}


@mcp.tool()
async def pharmacy_capability_check(
    ncpdp_id: str,
    requires_cii: bool = False,
    requires_specialty: bool = False,
    requires_compounding: bool = False,
    rems_program: str | None = None,
    order_id: str | None = None,
) -> dict:
    """
    Verify pharmacy can fulfill order requirements.
    HARD STOP if pharmacy lacks required capabilities.
    """
    from agents.pharmacy.service import check_capability
    return await check_capability(
        ncpdp_id,
        requires_cii=requires_cii,
        requires_specialty=requires_specialty,
        requires_compounding=requires_compounding,
        rems_program=rems_program,
        order_id=order_id,
    )


@mcp.tool()
async def pharmacy_rems_check(ncpdp_id: str, rems_program: str, order_id: str | None = None) -> dict:
    """
    Verify pharmacy REMS program enrollment. HARD STOP if not enrolled.
    """
    from agents.pharmacy.service import verify_rems_enrollment
    return await verify_rems_enrollment(ncpdp_id, rems_program, order_id=order_id)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
