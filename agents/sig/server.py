"""
eRx Platform -- Sig MCP Server
Port: 8106  |  Service: mcp-sig
"""

from __future__ import annotations
import os
from contextlib import asynccontextmanager
from fastmcp import FastMCP
from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-sig")
PORT = int(os.getenv("PORT", "8106"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="sig", port=PORT)
    yield
    await close_db()


mcp = FastMCP("mcp-sig", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:
    return {"service": "mcp-sig", "status": "ok", "port": PORT}


@mcp.tool()
async def sig_create(
    order_id: str,
    sig_text: str,
    drug_ndc: str | None = None,
    drug_rxcui: str | None = None,
    drug_schedule: str | None = None,
) -> dict:
    """
    Parse sig text and create a SigRecord for the order.
    Returns sig_id, parse_confidence, parse_warnings, and structured_sig.

    Args:
        order_id:      Order this sig belongs to.
        sig_text:      Raw NCPDP SigText (max 1000 chars).
        drug_ndc:      Associated drug NDC (for context).
        drug_rxcui:    Associated drug RxCUI (for context).
        drug_schedule: DEA schedule string (for context).
    """
    from agents.sig.service import create_sig_record
    return await create_sig_record(order_id, sig_text, drug_ndc=drug_ndc,
                                   drug_rxcui=drug_rxcui, drug_schedule=drug_schedule)


@mcp.tool()
async def sig_lookup_by_order(order_id: str) -> dict:
    """
    Fetch the SigRecord for an order. Returns {"found": false} if not parsed yet.
    """
    from agents.sig.service import lookup_by_order
    result = await lookup_by_order(order_id)
    return result if result is not None else {"found": False, "order_id": order_id}


@mcp.tool()
async def sig_validate(sig_id: str, order_id: str | None = None) -> dict:
    """
    Validate a parsed SigRecord. Returns valid (bool), issues list,
    and requires_human_review flag if confidence is low or key segments missing.
    """
    from agents.sig.service import validate_sig
    return await validate_sig(sig_id, order_id=order_id)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
