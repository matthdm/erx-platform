"""
eRx Platform — Sig MCP Server

Serves domain tools to the LangGraph orchestrator via SSE transport.
Port: 8106  |  Service: mcp-sig

Add tools as @mcp.tool() decorated async functions in this file
or import them from service.py.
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
    log.info("mcp.stopped", domain="sig")


mcp = FastMCP("mcp-sig", lifespan=lifespan)


@mcp.tool()
async def health() -> dict:  # type: ignore[return]
    """Health check — returns service name and status."""
    return {"service": "mcp-sig", "status": "ok", "port": PORT}


# ── Domain tools go here ──────────────────────────────────────────────────────
# Example:
#
# @mcp.tool()
# async def sig_lookup(id: str) -> dict:
#     \"\"\"Look up a sig record by ID.\"\"\"
#     from service import lookup
#     return await lookup(id)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
