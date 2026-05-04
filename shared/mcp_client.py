"""
eRx Platform — MCP Agent Client
=================================
Thin async wrapper for calling FastMCP SSE servers from the LangGraph orchestrator.

Usage (production):
    client = McpAgentClient("http://localhost:8101")
    result = await client.call_tool("patient_lookup", {"patient_id": "..."})

Usage (tests):
    mock = MockMcpClient({"patient_lookup": {"id": "abc", "name": {...}}})
    result = await mock.call_tool("patient_lookup", {"patient_id": "abc"})

The orchestrator injects clients through LangGraph RunnableConfig:
    config = {"configurable": {"mcp_clients": {"patient": client, ...}}}

Each McpAgentClient instance holds one base URL.  The SSE transport is opened
and torn down per call — this keeps connections stateless and avoids long-lived
SSE streams being interrupted mid-workflow.  For high-throughput production use,
replace with a persistent connection pool.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Protocol (for type checking / injection contract)
# ---------------------------------------------------------------------------

class AgentClientProtocol(Protocol):
    """Minimal interface every MCP client implementation must satisfy."""

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoke a named tool on the remote agent and return the parsed result."""
        ...


# ---------------------------------------------------------------------------
# Production client — talks to a FastMCP SSE server
# ---------------------------------------------------------------------------

class McpAgentClient:
    """
    Async client for a single FastMCP SSE server.

    Connects, initializes, calls the tool, and disconnects in one shot.
    This is intentionally simple: no connection pooling, no retry logic here
    (callers use tenacity if needed).
    """

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def call_tool(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Open an SSE connection, call the tool, return the parsed JSON result.

        Raises:
            McpToolError: if the server returns an error payload.
            Exception: propagated on connection failure.
        """
        from mcp import ClientSession
        from mcp.client.sse import sse_client

        sse_url = f"{self.base_url}/sse"
        logger.debug("mcp_call", extra={"tool": tool_name, "url": sse_url})

        async with sse_client(sse_url) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)

        # FastMCP tools return a list of TextContent items.
        # Extract the first text block and parse it as JSON.
        if not result.content:
            return {}

        raw_text = result.content[0].text if hasattr(result.content[0], "text") else ""
        if not raw_text:
            return {}

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            # Tool returned plain text — wrap it
            return {"result": raw_text}

        # Surface server-side errors as exceptions
        if isinstance(parsed, dict) and parsed.get("error"):
            raise McpToolError(
                tool=tool_name,
                message=parsed.get("message", str(parsed["error"])),
                payload=parsed,
            )

        return parsed

    def __repr__(self) -> str:
        return f"McpAgentClient({self.base_url!r})"


# ---------------------------------------------------------------------------
# Test double — deterministic, in-memory mock
# ---------------------------------------------------------------------------

class MockMcpClient:
    """
    In-memory MCP client for unit tests.

    Responses are keyed by tool_name.  A callable value is invoked with the
    arguments dict and must return a dict.  A plain dict value is returned as-is.

    Example::

        mock = MockMcpClient({
            "patient_lookup": {"id": "abc", "status": "found"},
            "drug_lookup_ndc": lambda args: {"ndc": args["ndc"], "dea_schedule": "CII"},
        })
        result = await mock.call_tool("patient_lookup", {"patient_id": "abc"})
    """

    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses: dict[str, Any] = responses or {}
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(
        self, tool_name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        self.calls.append((tool_name, arguments))
        resp = self.responses.get(tool_name)
        if resp is None:
            return {}
        if callable(resp):
            return resp(arguments)
        return resp

    def assert_called(self, tool_name: str) -> None:
        """Assert that a tool was called at least once (for test assertions)."""
        names = [c[0] for c in self.calls]
        assert tool_name in names, (
            f"Expected tool '{tool_name}' to be called, but calls were: {names}"
        )

    def call_count(self, tool_name: str) -> int:
        return sum(1 for c in self.calls if c[0] == tool_name)

    def __repr__(self) -> str:
        return f"MockMcpClient(tools={list(self.responses.keys())})"


# ---------------------------------------------------------------------------
# Error type
# ---------------------------------------------------------------------------

class McpToolError(Exception):
    """Raised when a FastMCP tool returns an error payload."""

    def __init__(self, tool: str, message: str, payload: dict) -> None:
        super().__init__(f"[{tool}] {message}")
        self.tool = tool
        self.message = message
        self.payload = payload


# ---------------------------------------------------------------------------
# Factory helpers — build the full client map for a production run
# ---------------------------------------------------------------------------

#: Default SSE port map matching infra/podman-compose.yml
AGENT_DEFAULT_PORTS: dict[str, int] = {
    "patient":    8101,
    "provider":   8102,
    "prescriber": 8103,
    "orders":     8104,
    "drug":       8105,
    "sig":        8106,
    "pharmacy":   8107,
    "eligibility":8108,
    "prior_auth": 8109,
}


def build_mcp_clients(
    host: str = "localhost",
    overrides: dict[str, str] | None = None,
) -> dict[str, McpAgentClient]:
    """
    Build a full {domain: McpAgentClient} map for production use.

    Environment variables MCP_{DOMAIN}_URL take precedence over defaults.
    ``overrides`` takes precedence over environment variables.

    Example::

        clients = build_mcp_clients()
        # or
        clients = build_mcp_clients(overrides={"patient": "http://mcp-patient:8101"})
    """
    import os

    clients: dict[str, McpAgentClient] = {}
    for domain, port in AGENT_DEFAULT_PORTS.items():
        env_key = f"MCP_{domain.upper().replace('_', '')}_URL"
        default_url = f"http://{host}:{port}"
        url = overrides.get(domain) if overrides else None
        url = url or os.getenv(env_key, default_url)
        clients[domain] = McpAgentClient(url)
    return clients
