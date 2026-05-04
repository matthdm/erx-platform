"""
eRx Platform -- Drug MCP Server

NDC/RxNorm lookups, interaction checks, REMS verification, dosage validation.
Port: 8105  |  Service: mcp-drug
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastmcp import FastMCP

from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-drug")
PORT = int(os.getenv("PORT", "8105"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="drug", port=PORT)
    yield
    await close_db()
    log.info("mcp.stopped", domain="drug")


mcp = FastMCP("mcp-drug", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    """Health check."""
    return {"service": "mcp-drug", "status": "ok", "port": PORT}


@mcp.tool()
async def drug_lookup_ndc(ndc: str) -> dict:
    """
    Fetch drug by 11-digit NDC. Accepts formatted (NNNNN-NNNN-NN) or plain NDC.
    Returns {"found": false} if not in database.
    """
    from agents.drug.service import lookup_by_ndc
    result = await lookup_by_ndc(ndc)
    return result if result is not None else {"found": False, "ndc": ndc}


@mcp.tool()
async def drug_lookup_rxcui(rxcui: str) -> dict:
    """
    Fetch all drug records matching an RxNorm CUI (one RxCUI may map to many NDCs).
    Returns {"results": [...], "count": N}.
    """
    from agents.drug.service import lookup_by_rxcui
    results = await lookup_by_rxcui(rxcui)
    return {"results": results, "count": len(results)}


@mcp.tool()
async def drug_search(
    query: str,
    dea_schedule: str | None = None,
    limit: int = 20,
) -> dict:
    """
    Search drugs by brand or generic name (case-insensitive partial match).

    Args:
        query:        Name fragment to search.
        dea_schedule: Optional filter: CII | CIII | CIV | CV | NON_CS.
        limit:        Max results (default 20).
    """
    from agents.drug.service import search_drugs
    results = await search_drugs(query, dea_schedule=dea_schedule, limit=limit)
    return {"results": results, "count": len(results)}


@mcp.tool()
async def drug_interaction_check(
    ndc: str,
    active_medication_rxcuis: list[str],
    order_id: str | None = None,
) -> dict:
    """
    Check drug-drug interactions between the prescribed NDC and patient's current medications.

    CONTRAINDICATED interactions are a HARD STOP.
    MAJOR interactions require clinical escalation.

    Args:
        ndc:                       Prescribed drug NDC (11-digit).
        active_medication_rxcuis:  RxCUI list from patient's active medications.
        order_id:                  Order reference for audit trail.
    """
    from agents.drug.service import check_interactions
    return await check_interactions(ndc, active_medication_rxcuis, order_id=order_id)


@mcp.tool()
async def drug_rems_check(ndc: str, order_id: str | None = None) -> dict:
    """
    Check if a drug requires FDA REMS enrollment.

    REMS programs (iPLEDGE, TIRF REMS, Clozapine REMS, etc.) require
    prescriber, pharmacy, and sometimes patient enrollment before dispensing.

    Args:
        ndc:      Drug NDC (11-digit).
        order_id: Order reference for audit trail.
    """
    from agents.drug.service import check_rems
    return await check_rems(ndc, order_id=order_id)


@mcp.tool()
async def drug_dosage_check(
    ndc: str,
    dose_mg: float,
    route: str,
    patient_weight_kg: float | None = None,
    is_pediatric: bool = False,
    order_id: str | None = None,
) -> dict:
    """
    Validate prescribed dose against safe dosage ranges.

    For ISMP high-alert medications, exceeding the max dose is a HARD STOP.
    For other drugs, max exceeded triggers escalation to pharmacist review.

    Args:
        ndc:               Drug NDC.
        dose_mg:           Prescribed dose in milligrams.
        route:             Administration route (oral | inhalation | subcutaneous | etc.).
        patient_weight_kg: Required for weight-based pediatric dosing.
        is_pediatric:      Set True for patients under 18.
        order_id:          Order reference.
    """
    from agents.drug.service import validate_dosage
    return await validate_dosage(
        ndc, dose_mg, route,
        patient_weight_kg=patient_weight_kg,
        is_pediatric=is_pediatric,
        order_id=order_id,
    )


@mcp.tool()
async def drug_schedule_info(ndc: str) -> dict:
    """
    Return DEA schedule and compliance metadata for a drug NDC.

    Used by the orchestrator to determine which validation checks are needed:
    DEA authority check, EPCS, PDMP, CII refill limits, etc.
    """
    from agents.drug.service import get_schedule_info
    return await get_schedule_info(ndc)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
