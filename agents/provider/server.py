"""
eRx Platform -- Provider MCP Server

NPI registry lookups, OIG LEIE exclusion checks, org affiliation queries.
Port: 8102  |  Service: mcp-provider
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastmcp import FastMCP

from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-provider")
PORT = int(os.getenv("PORT", "8102"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="provider", port=PORT)
    yield
    await close_db()
    log.info("mcp.stopped", domain="provider")


mcp = FastMCP("mcp-provider", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    """Health check."""
    return {"service": "mcp-provider", "status": "ok", "port": PORT}


@mcp.tool()
async def provider_lookup(provider_id: str) -> dict:
    """
    Fetch a provider record by MongoDB ObjectId.

    Args:
        provider_id: MongoDB ObjectId hex string.

    Returns full provider document including NPI, taxonomy, OIG status, affiliations.
    """
    from agents.provider.service import lookup_by_id
    return await lookup_by_id(provider_id)


@mcp.tool()
async def provider_lookup_npi(npi: str) -> dict:
    """
    Fetch a provider by NPI (10-digit NPPES identifier).

    Args:
        npi: 10-digit NPI string.

    Returns provider document or {"found": false} if not found.
    """
    from agents.provider.service import lookup_by_npi
    result = await lookup_by_npi(npi)
    return result if result is not None else {"found": False, "npi": npi}


@mcp.tool()
async def provider_search_org(
    org_name: str,
    state: str | None = None,
    limit: int = 20,
) -> dict:
    """
    Search for provider organizations by name (case-insensitive partial match).

    Args:
        org_name: Organization name or partial name to search.
        state:    Optional 2-letter state code to restrict results.
        limit:    Maximum number of results (default 20).

    Returns dict with "results" list and "count".
    """
    from agents.provider.service import search_by_org_name
    results = await search_by_org_name(org_name, state=state, limit=limit)
    return {"results": results, "count": len(results)}


@mcp.tool()
async def provider_search_taxonomy(
    taxonomy_code: str,
    state: str | None = None,
    limit: int = 20,
) -> dict:
    """
    Search providers by NUCC taxonomy code.

    Args:
        taxonomy_code: NUCC taxonomy (e.g. "207Q00000X" for Family Medicine).
        state:         Optional 2-letter state filter.
        limit:         Maximum results (default 20).

    Returns dict with "results" list and "count".
    """
    from agents.provider.service import search_by_taxonomy
    results = await search_by_taxonomy(taxonomy_code, state=state, limit=limit)
    return {"results": results, "count": len(results)}


@mcp.tool()
async def provider_oig_check(npi: str) -> dict:
    """
    Check OIG LEIE exclusion status for a provider NPI.

    CRITICAL: An excluded provider MUST NOT process or receive any eRx orders.
    This is a federal compliance requirement (42 CFR 1001).

    Args:
        npi: 10-digit provider NPI.

    Returns dict with: npi, oig_status, excluded (bool), hard_stop (bool), message.
    """
    from agents.provider.service import check_oig_status
    return await check_oig_status(npi)


@mcp.tool()
async def provider_get_affiliations(individual_npi: str) -> dict:
    """
    Get organization affiliations for an individual (NPI Type 1) provider.

    Used to verify the provider org NPI on incoming orders matches
    an active affiliation for the ordering individual.

    Args:
        individual_npi: 10-digit NPI of the individual provider.

    Returns dict with "affiliations" list.
    """
    from agents.provider.service import get_org_affiliations
    affiliations = await get_org_affiliations(individual_npi)
    return {"individual_npi": individual_npi, "affiliations": affiliations}


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
