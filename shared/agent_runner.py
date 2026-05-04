"""
eRx Platform - Claude Agentic Tool-Use Loop
=============================================
Core helper that runs a Claude LLM agent with MCP tools in an autonomous
agentic loop until the model signals it is done (stop_reason="end_turn").

Design:
  - Tool definitions are provided as Anthropic-format dicts (name, description,
    input_schema). These are the same tools exposed by each FastMCP server,
    translated to Claude's tool schema format.
  - Tool execution is delegated to a McpAgentClient (or MockMcpClient in tests).
  - The loop continues until Claude returns end_turn with no tool calls, or
    until max_rounds is reached (safety limit).
  - The final text block in the response is returned as the agent's answer.
  - The caller is responsible for parsing the structured JSON from the text.

Injection for tests:
  - Pass a mock_llm callable to override the real Anthropic API call.
  - mock_llm(messages, tools, system) -> anthropic.types.Message-compatible dict

Usage::

    result = await run_domain_agent(
        domain="prescriber",
        system_prompt=sop_prompt,
        user_message="Validate prescriber 1234567890 for CII in TX...",
        tool_definitions=PRESCRIBER_TOOLS,
        mcp_client=clients["prescriber"],
        model="claude-sonnet-4-6",
    )
    # result is a dict parsed from the agent's final JSON response
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)

DEFAULT_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")
MAX_ROUNDS    = int(os.getenv("AGENT_MAX_ROUNDS", "10"))


# ---------------------------------------------------------------------------
# Tool schema definitions for each domain
# ---------------------------------------------------------------------------

PRESCRIBER_TOOLS: list[dict] = [
    {
        "name": "prescriber_lookup_npi",
        "description": "Fetch the prescriber record by NPI number.",
        "input_schema": {
            "type": "object",
            "properties": {"npi": {"type": "string", "description": "National Provider Identifier"}},
            "required": ["npi"],
        },
    },
    {
        "name": "prescriber_validate_dea",
        "description": (
            "Validate DEA authority: checks the prescriber has an active, "
            "non-expired DEA registration in the given state that covers the drug schedule."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "npi":           {"type": "string"},
                "state":         {"type": "string", "description": "Two-letter patient state code"},
                "drug_schedule": {"type": "string", "enum": ["CII", "CIII", "CIV", "CV", "NON_CS"]},
                "order_id":      {"type": "string"},
            },
            "required": ["npi", "state", "drug_schedule"],
        },
    },
    {
        "name": "prescriber_validate_epcs",
        "description": (
            "Validate EPCS enrollment (21 CFR 1311). Required for all electronic "
            "controlled substance prescriptions. Returns valid=true only if enrolled, "
            "identity-proofed, and two-factor verified."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "npi":      {"type": "string"},
                "order_id": {"type": "string"},
            },
            "required": ["npi"],
        },
    },
    {
        "name": "prescriber_validate_license",
        "description": "Validate the prescriber has an active state license in the patient's state.",
        "input_schema": {
            "type": "object",
            "properties": {
                "npi":      {"type": "string"},
                "state":    {"type": "string"},
                "order_id": {"type": "string"},
            },
            "required": ["npi", "state"],
        },
    },
    {
        "name": "prescriber_oig_check",
        "description": (
            "Check OIG LEIE exclusion. Returns hard_stop=true if the prescriber "
            "is excluded from federal health care programs. This is a mandatory check."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "npi":      {"type": "string"},
                "order_id": {"type": "string"},
            },
            "required": ["npi"],
        },
    },
    {
        "name": "prescriber_np_authority",
        "description": (
            "Check NP/PA/APRN practice authority in the patient's state. "
            "Returns authority level: FULL, REDUCED, or RESTRICTED. "
            "RESTRICTED or REDUCED + controlled substance = requires supervisor co-sign."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "npi":      {"type": "string"},
                "state":    {"type": "string"},
                "order_id": {"type": "string"},
            },
            "required": ["npi", "state"],
        },
    },
    {
        "name": "prescriber_pdmp_cache",
        "description": "Retrieve cached PDMP (Prescription Drug Monitoring Program) data for a prescriber.",
        "input_schema": {
            "type": "object",
            "properties": {
                "npi":   {"type": "string"},
                "state": {"type": "string"},
            },
            "required": ["npi", "state"],
        },
    },
]

ELIGIBILITY_TOOLS: list[dict] = [
    {
        "name": "eligibility_check",
        "description": (
            "Run a real-time eligibility check (NCPDP D.0 270/271). "
            "Returns eligible status, formulary tier, PA requirements, and DUR alerts."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id":      {"type": "string"},
                "patient_id":    {"type": "string"},
                "drug_ndc":      {"type": "string"},
                "drug_rxcui":    {"type": "string"},
                "drug_schedule": {"type": "string"},
                "bin":           {"type": "string"},
                "member_id":     {"type": "string"},
                "payer_id":      {"type": "string"},
            },
            "required": ["order_id", "patient_id", "drug_ndc", "drug_rxcui",
                         "drug_schedule", "bin", "member_id", "payer_id"],
        },
    },
    {
        "name": "eligibility_get_cached",
        "description": "Retrieve a cached eligibility result for an order (24h TTL).",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
]


# ---------------------------------------------------------------------------
# Core agentic loop
# ---------------------------------------------------------------------------

async def run_domain_agent(
    domain: str,
    system_prompt: str,
    user_message: str,
    tool_definitions: list[dict],
    mcp_client: Any,
    model: str = DEFAULT_MODEL,
    max_rounds: int = MAX_ROUNDS,
    mock_llm: Callable | None = None,
) -> dict:
    """
    Run a Claude agent with tools until it produces a final answer.

    Args:
        domain:           Domain name for logging (e.g. "prescriber").
        system_prompt:    Claude system prompt (assembled from SOPs).
        user_message:     Initial user message describing the task.
        tool_definitions: List of Anthropic-format tool schemas.
        mcp_client:       McpAgentClient or MockMcpClient for tool execution.
        model:            Claude model identifier.
        max_rounds:       Safety limit on tool-call rounds.
        mock_llm:         Optional coroutine replacing the real Anthropic call.
                          Signature: async (messages, tools, system) -> message_dict.
                          Used in unit tests.

    Returns:
        Parsed dict from the agent's final JSON response.
        Falls back to {"raw_response": text} if the response is not valid JSON.
    """
    import anthropic

    messages: list[dict] = [{"role": "user", "content": user_message}]
    client = anthropic.AsyncAnthropic() if mock_llm is None else None

    for round_num in range(max_rounds):
        logger.debug(
            "agent_runner.round",
            extra={"domain": domain, "round": round_num, "messages": len(messages)},
        )

        # ── Call Claude (real or mock) ────────────────────────────────────
        if mock_llm is not None:
            raw = await mock_llm(messages=messages, tools=tool_definitions, system=system_prompt)
            # raw may be a dict or an anthropic Message — normalise to dict
            if not isinstance(raw, dict):
                raw = _message_to_dict(raw)
        else:
            response = await client.messages.create(
                model=model,
                max_tokens=4096,
                system=system_prompt,
                tools=tool_definitions,
                messages=messages,
            )
            raw = _message_to_dict(response)

        stop_reason = raw.get("stop_reason", "end_turn")
        content     = raw.get("content", [])

        # ── Extract text blocks for the final answer ──────────────────────
        text_blocks = [b for b in content if b.get("type") == "text"]
        tool_blocks = [b for b in content if b.get("type") == "tool_use"]

        # Append assistant turn to message history
        messages.append({"role": "assistant", "content": content})

        # ── No tool calls → we're done ────────────────────────────────────
        if stop_reason == "end_turn" or not tool_blocks:
            final_text = text_blocks[-1]["text"] if text_blocks else ""
            return _parse_agent_response(final_text, domain)

        # ── Execute tool calls ────────────────────────────────────────────
        tool_results = []
        for block in tool_blocks:
            tool_name  = block["name"]
            tool_input = block.get("input", {})
            tool_id    = block["id"]

            logger.info(
                "agent_runner.tool_call",
                extra={"domain": domain, "tool": tool_name, "round": round_num},
            )

            try:
                result = await mcp_client.call_tool(tool_name, tool_input)
                result_text = json.dumps(result)
                is_error = False
            except Exception as exc:
                result_text = json.dumps({"error": str(exc)})
                is_error = True
                logger.warning(
                    "agent_runner.tool_error",
                    extra={"domain": domain, "tool": tool_name, "error": str(exc)},
                )

            tool_results.append({
                "type":        "tool_result",
                "tool_use_id": tool_id,
                "content":     result_text,
                "is_error":    is_error,
            })

        # Append tool results as user turn
        messages.append({"role": "user", "content": tool_results})

    # Max rounds exceeded — return whatever text we have
    last_text = ""
    for msg in reversed(messages):
        if msg["role"] == "assistant":
            for block in msg.get("content", []):
                if block.get("type") == "text":
                    last_text = block["text"]
                    break
            if last_text:
                break

    logger.warning("agent_runner.max_rounds_exceeded", extra={"domain": domain})
    return _parse_agent_response(last_text, domain)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _message_to_dict(message: Any) -> dict:
    """Convert an Anthropic Message object to a plain dict."""
    if isinstance(message, dict):
        return message

    content = []
    for block in getattr(message, "content", []):
        btype = getattr(block, "type", "text")
        if btype == "text":
            content.append({"type": "text", "text": getattr(block, "text", "")})
        elif btype == "tool_use":
            content.append({
                "type":  "tool_use",
                "id":    getattr(block, "id", ""),
                "name":  getattr(block, "name", ""),
                "input": getattr(block, "input", {}),
            })

    return {
        "id":           getattr(message, "id", ""),
        "type":         "message",
        "role":         "assistant",
        "content":      content,
        "stop_reason":  getattr(message, "stop_reason", "end_turn"),
        "model":        getattr(message, "model", ""),
        "usage":        {},
    }


def _parse_agent_response(text: str, domain: str) -> dict:
    """
    Parse the agent's final text response as JSON.

    Agents are instructed to respond with a JSON object. If the text
    contains a JSON block (```json ... ```), extract that. Otherwise
    try to parse the whole text.
    """
    if not text:
        return {"domain": domain, "error": "empty response"}

    # Extract JSON code block if present
    if "```json" in text:
        start = text.index("```json") + 7
        end   = text.index("```", start)
        text  = text[start:end].strip()
    elif "```" in text:
        start = text.index("```") + 3
        end   = text.index("```", start)
        text  = text[start:end].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"domain": domain, "raw_response": text}


# ---------------------------------------------------------------------------
# Structured output prompt helpers
# ---------------------------------------------------------------------------

PRESCRIBER_OUTPUT_SCHEMA = """
Respond ONLY with a JSON object (no prose outside the JSON) matching this schema:
{
  "valid": boolean,              // true if prescriber passes all applicable checks
  "confidence": number,          // 0.0-1.0 confidence in your decision
  "requires_supervisor": boolean, // true if mid-level + CS + restricted state
  "hard_stop": boolean,          // true if OIG excluded or other unrecoverable failure
  "hard_stop_reason": string | null,
  "flags": [string],             // e.g. ["DEA_VALID", "EPCS_ENROLLED", "NP_RESTRICTED_STATE"]
  "reasoning": string,           // brief clinical/regulatory rationale
  "errors": [string]             // list of validation failures (empty if valid)
}
"""

ELIGIBILITY_OUTPUT_SCHEMA = """
Respond ONLY with a JSON object matching this schema:
{
  "eligible": boolean,
  "requires_pa": boolean,
  "confidence": number,          // 0.0-1.0
  "hard_stop": boolean,          // true only for CONTRAINDICATED DUR alert
  "hard_stop_reason": string | null,
  "flags": [string],             // e.g. ["FORMULARY_TIER_5", "DUR_MODERATE", "PA_REQUIRED"]
  "reasoning": string,
  "errors": [string]
}
"""

PLANNER_OUTPUT_SCHEMA = """
Respond ONLY with a JSON object matching this schema:
{
  "risk_level": "LOW" | "MODERATE" | "HIGH",
  "is_controlled": boolean,
  "dea_schedule": string,        // "CII", "CIII", "CIV", "CV", or "NON_CS"
  "rems_required": boolean,
  "edge_cases": [string],        // e.g. ["NP_RESTRICTED_STATE", "CROSS_STATE_CS", "REMS_IPLEDGE"]
  "domains_requiring_llm": [string],  // which domain agents need LLM reasoning
  "key_sop_codes": [string],     // specific rule codes to inject into sub-agents
  "routing_notes": string        // brief note for the supervisor
}
"""
