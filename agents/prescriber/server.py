"""
eRx Platform -- Prescriber MCP Server

DEA validation, EPCS verification, OIG check, state license, NP authority, PDMP.
Port: 8103  |  Service: mcp-prescriber
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastmcp import FastMCP

from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-prescriber")
PORT = int(os.getenv("PORT", "8103"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="prescriber", port=PORT)
    yield
    await close_db()
    log.info("mcp.stopped", domain="prescriber")


mcp = FastMCP("mcp-prescriber", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    """Health check."""
    return {"service": "mcp-prescriber", "status": "ok", "port": PORT}


@mcp.tool()
async def prescriber_lookup(prescriber_id: str) -> dict:
    """Fetch prescriber by MongoDB ObjectId."""
    from agents.prescriber.service import lookup_by_id
    return await lookup_by_id(prescriber_id)


@mcp.tool()
async def prescriber_lookup_npi(npi: str) -> dict:
    """Fetch prescriber by NPI. Returns {"found": false} if not found."""
    from agents.prescriber.service import lookup_by_npi
    result = await lookup_by_npi(npi)
    return result if result is not None else {"found": False, "npi": npi}


@mcp.tool()
async def prescriber_lookup_dea(dea_number: str) -> dict:
    """Fetch prescriber by DEA registration number."""
    from agents.prescriber.service import lookup_by_dea
    result = await lookup_by_dea(dea_number)
    return result if result is not None else {"found": False, "dea_number": dea_number}


@mcp.tool()
async def prescriber_validate_dea(
    npi: str,
    state: str,
    drug_schedule: str,
    order_id: str | None = None,
) -> dict:
    """
    Validate DEA authority for the prescriber, state, and drug schedule.

    HARD STOP if unauthorized. DEA 21 CFR 1301 compliance.

    Args:
        npi:           Prescriber NPI (10-digit).
        state:         2-letter state code where Rx is being written.
        drug_schedule: DEA schedule string: CII | CIII | CIV | CV | NON_CS.
        order_id:      Optional order reference for audit trail.
    """
    from agents.prescriber.service import validate_dea_authority
    return await validate_dea_authority(npi, state, drug_schedule, order_id=order_id)


@mcp.tool()
async def prescriber_validate_epcs(npi: str, order_id: str | None = None) -> dict:
    """
    Verify EPCS enrollment for electronic controlled substance prescribing.

    21 CFR 1311: EPCS requires identity proofing (NIST 800-63 AL3) +
    two-factor authentication. HARD STOP if not enrolled/verified.

    Args:
        npi:      Prescriber NPI.
        order_id: Optional order reference.
    """
    from agents.prescriber.service import validate_epcs
    return await validate_epcs(npi, order_id=order_id)


@mcp.tool()
async def prescriber_validate_license(
    npi: str,
    state: str,
    order_id: str | None = None,
) -> dict:
    """
    Validate active state medical license for the prescriber in the given state.

    Args:
        npi:      Prescriber NPI.
        state:    2-letter state code.
        order_id: Optional order reference.
    """
    from agents.prescriber.service import validate_state_license
    return await validate_state_license(npi, state, order_id=order_id)


@mcp.tool()
async def prescriber_oig_check(npi: str, order_id: str | None = None) -> dict:
    """
    Check OIG LEIE exclusion status. HARD STOP if excluded.

    Args:
        npi:      Prescriber NPI.
        order_id: Optional order reference.
    """
    from agents.prescriber.service import check_oig_status
    return await check_oig_status(npi, order_id=order_id)


@mcp.tool()
async def prescriber_np_authority(
    npi: str,
    state: str,
    drug_schedule: str,
    order_id: str | None = None,
) -> dict:
    """
    Validate NP/PA scope of practice for prescribing in the given state.

    Checks AANP authority category (FULL/REDUCED/RESTRICTED) and whether
    the credential + state combination permits prescribing the drug schedule.

    Args:
        npi:           Prescriber NPI.
        state:         2-letter state where Rx is being written.
        drug_schedule: DEA schedule: CII | CIII | CIV | CV | NON_CS.
        order_id:      Optional order reference.
    """
    from agents.prescriber.service import check_np_authority
    return await check_np_authority(npi, state, drug_schedule, order_id=order_id)


@mcp.tool()
async def prescriber_pdmp_cache(npi: str, state: str) -> dict:
    """
    Retrieve cached PDMP check result for a prescriber+state.

    Returns cached result with expiry status. If requires_refresh=True,
    the orchestrator should flag for PDMP refresh before approving CII orders.

    Args:
        npi:   Prescriber NPI.
        state: 2-letter state code.
    """
    from agents.prescriber.service import get_pdmp_cache
    return await get_pdmp_cache(npi, state)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
