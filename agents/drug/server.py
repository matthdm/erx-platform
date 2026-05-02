"""
eRx Platform — Drug MCP Server

Serves domain tools to the LangGraph orchestrator via SSE transport.
Port: 8105  |  Service: mcp-drug

Add tools as @mcp.tool() decorated async functions in this file
or import them from service.py.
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
async def health() -> dict:  # type: ignore[return]
    """Health check — returns service name and status."""
    return {"service": "mcp-drug", "status": "ok", "port": PORT}


# ── Domain tools go here ──────────────────────────────────────────────────────
# Example:
#
# @mcp.tool()
# async def drug_lookup(id: str) -> dict:
#     \"\"\"Look up a drug record by ID.\"\"\"
#     from service import lookup
#     return await lookup(id)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
