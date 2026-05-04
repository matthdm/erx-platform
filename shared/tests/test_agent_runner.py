"""
Tests for shared/agent_runner.py

Tests cover:
  - run_domain_agent with mock_llm (no real API calls)
  - Single-round: agent responds immediately with JSON (no tools)
  - Multi-round: agent calls a tool, then produces final answer
  - Max-rounds safety: loop terminates even if model keeps calling tools
  - JSON parsing: raw JSON, ```json block, and fallback for non-JSON
  - Tool error handling: mcp_client raises, agent receives error result
  - PRESCRIBER_TOOLS / ELIGIBILITY_TOOLS / PLANNER_OUTPUT_SCHEMA exports
  - _parse_agent_response helper
  - _message_to_dict normalisation for anthropic Message objects
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "schemas"))


def _end_turn_response(text: str) -> dict:
    return {
        "id": "msg_test", "type": "message", "role": "assistant",
        "stop_reason": "end_turn",
        "content": [{"type": "text", "text": text}],
        "model": "claude-sonnet-4-6", "usage": {},
    }


def _tool_use_response(tool_name: str, tool_input: dict, tool_id: str = "tu_001") -> dict:
    return {
        "id": "msg_test_tool", "type": "message", "role": "assistant",
        "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": tool_id, "name": tool_name, "input": tool_input}],
        "model": "claude-sonnet-4-6", "usage": {},
    }


def _make_sequential_mock(*responses):
    call_count = {"n": 0}
    async def _mock(messages, tools, system):
        idx = min(call_count["n"], len(responses) - 1)
        call_count["n"] += 1
        return responses[idx]
    return _mock


class FakeMcpClient:
    def __init__(self, results=None):
        self.results = results or {}
        self.calls = []

    async def call_tool(self, tool_name, arguments):
        self.calls.append((tool_name, arguments))
        if tool_name in self.results:
            r = self.results[tool_name]
            if isinstance(r, Exception):
                raise r
            return r
        return {"ok": True, "tool": tool_name}


class TestRunDomainAgent:

    @pytest.mark.asyncio
    async def test_single_round_json_response(self):
        from shared.agent_runner import run_domain_agent, PRESCRIBER_TOOLS
        expected = {"valid": True, "confidence": 0.95, "hard_stop": False,
                    "hard_stop_reason": None, "flags": ["OIG_CLEAR"],
                    "requires_supervisor": False, "reasoning": "All checks passed.", "errors": []}
        mock_llm = _make_sequential_mock(_end_turn_response(json.dumps(expected)))
        client = FakeMcpClient()
        result = await run_domain_agent(
            domain="prescriber", system_prompt="You are the prescriber agent.",
            user_message="Validate prescriber 1234567890.",
            tool_definitions=PRESCRIBER_TOOLS, mcp_client=client, mock_llm=mock_llm,
        )
        assert result["valid"] is True
        assert result["confidence"] == 0.95
        assert "OIG_CLEAR" in result["flags"]
        assert len(client.calls) == 0

    @pytest.mark.asyncio
    async def test_multi_round_with_tool_call(self):
        from shared.agent_runner import run_domain_agent, PRESCRIBER_TOOLS
        final_decision = {"valid": True, "confidence": 0.90, "hard_stop": False,
                          "hard_stop_reason": None, "flags": ["LICENSE_VALID"],
                          "requires_supervisor": False, "reasoning": "License valid.", "errors": []}
        tool_call = _tool_use_response("prescriber_validate_license", {"npi": "1234567890", "state": "TX"})
        mock_llm = _make_sequential_mock(tool_call, _end_turn_response(json.dumps(final_decision)))
        client = FakeMcpClient({"prescriber_validate_license": {"valid": True, "state": "TX"}})
        result = await run_domain_agent(
            domain="prescriber", system_prompt="You are the prescriber agent.",
            user_message="Validate prescriber 1234567890 in TX.",
            tool_definitions=PRESCRIBER_TOOLS, mcp_client=client, mock_llm=mock_llm,
        )
        assert result["valid"] is True
        assert len(client.calls) == 1
        assert client.calls[0][0] == "prescriber_validate_license"
        assert client.calls[0][1]["npi"] == "1234567890"

    @pytest.mark.asyncio
    async def test_tool_error_is_reported_to_agent(self):
        from shared.agent_runner import run_domain_agent, PRESCRIBER_TOOLS
        final_decision = {"valid": False, "confidence": 0.50, "hard_stop": False,
                          "hard_stop_reason": None, "flags": [],
                          "requires_supervisor": False, "reasoning": "Tool unavailable.", "errors": ["timeout"]}
        tool_call = _tool_use_response("prescriber_oig_check", {"npi": "1234567890"})
        mock_llm = _make_sequential_mock(tool_call, _end_turn_response(json.dumps(final_decision)))
        client = FakeMcpClient({"prescriber_oig_check": TimeoutError("timeout")})
        result = await run_domain_agent(
            domain="prescriber", system_prompt="You are the prescriber agent.",
            user_message="Run OIG check.",
            tool_definitions=PRESCRIBER_TOOLS, mcp_client=client, mock_llm=mock_llm,
        )
        assert "valid" in result

    @pytest.mark.asyncio
    async def test_max_rounds_terminates(self):
        from shared.agent_runner import run_domain_agent, PRESCRIBER_TOOLS
        infinite_tool = _tool_use_response("prescriber_oig_check", {"npi": "9999999999"})
        async def _mock_llm(messages, tools, system):
            return infinite_tool
        client = FakeMcpClient()
        result = await run_domain_agent(
            domain="prescriber", system_prompt="You are the prescriber agent.",
            user_message="Validate.", tool_definitions=PRESCRIBER_TOOLS,
            mcp_client=client, max_rounds=3, mock_llm=_mock_llm,
        )
        assert isinstance(result, dict)
        assert len(client.calls) == 3

    @pytest.mark.asyncio
    async def test_json_in_code_block(self):
        from shared.agent_runner import run_domain_agent, ELIGIBILITY_TOOLS
        decision = {"eligible": True, "requires_pa": False, "confidence": 0.98,
                    "hard_stop": False, "hard_stop_reason": None, "flags": [], "reasoning": "Clean.", "errors": []}
        text_with_block = "Here is my decision:\n```json\n" + json.dumps(decision) + "\n```"
        mock_llm = _make_sequential_mock(_end_turn_response(text_with_block))
        client = FakeMcpClient()
        result = await run_domain_agent(
            domain="eligibility", system_prompt="You are the eligibility agent.",
            user_message="Assess eligibility.",
            tool_definitions=ELIGIBILITY_TOOLS, mcp_client=client, mock_llm=mock_llm,
        )
        assert result["eligible"] is True
        assert result["requires_pa"] is False
        assert result["confidence"] == 0.98

    @pytest.mark.asyncio
    async def test_non_json_response_falls_back(self):
        from shared.agent_runner import run_domain_agent, PRESCRIBER_TOOLS
        mock_llm = _make_sequential_mock(_end_turn_response("I cannot determine this."))
        client = FakeMcpClient()
        result = await run_domain_agent(
            domain="prescriber", system_prompt="You are the prescriber agent.",
            user_message="Validate.", tool_definitions=PRESCRIBER_TOOLS,
            mcp_client=client, mock_llm=mock_llm,
        )
        assert result.get("domain") == "prescriber"
        assert "raw_response" in result

    @pytest.mark.asyncio
    async def test_empty_response_returns_error(self):
        from shared.agent_runner import run_domain_agent, PRESCRIBER_TOOLS
        mock_llm = _make_sequential_mock(_end_turn_response(""))
        client = FakeMcpClient()
        result = await run_domain_agent(
            domain="prescriber", system_prompt="You are the prescriber agent.",
            user_message="Validate.", tool_definitions=PRESCRIBER_TOOLS,
            mcp_client=client, mock_llm=mock_llm,
        )
        assert result.get("domain") == "prescriber"
        assert "error" in result


class TestParseAgentResponse:

    def test_plain_json(self):
        from shared.agent_runner import _parse_agent_response
        result = _parse_agent_response('{"valid": true}', "prescriber")
        assert result["valid"] is True

    def test_json_code_block(self):
        from shared.agent_runner import _parse_agent_response
        text = '```json\n{"valid": true}\n```'
        result = _parse_agent_response(text, "prescriber")
        assert result["valid"] is True

    def test_plain_code_block(self):
        from shared.agent_runner import _parse_agent_response
        text = '```\n{"valid": false}\n```'
        result = _parse_agent_response(text, "prescriber")
        assert result["valid"] is False

    def test_non_json_fallback(self):
        from shared.agent_runner import _parse_agent_response
        result = _parse_agent_response("not json at all", "eligibility")
        assert result["domain"] == "eligibility"
        assert result["raw_response"] == "not json at all"

    def test_empty_string(self):
        from shared.agent_runner import _parse_agent_response
        result = _parse_agent_response("", "planner")
        assert result["domain"] == "planner"
        assert "error" in result


class TestMessageToDict:

    def test_passthrough_dict(self):
        from shared.agent_runner import _message_to_dict
        d = {"stop_reason": "end_turn", "content": []}
        assert _message_to_dict(d) is d

    def test_anthropic_message_object(self):
        from shared.agent_runner import _message_to_dict

        class FakeTextBlock:
            type = "text"
            text = "hello"

        class FakeMessage:
            id = "msg_x"
            content = [FakeTextBlock()]
            stop_reason = "end_turn"
            model = "claude-sonnet-4-6"

        result = _message_to_dict(FakeMessage())
        assert result["stop_reason"] == "end_turn"
        assert result["content"][0]["type"] == "text"
        assert result["content"][0]["text"] == "hello"

    def test_tool_use_block_normalised(self):
        from shared.agent_runner import _message_to_dict

        class FakeToolBlock:
            type = "tool_use"
            id = "tu_001"
            name = "prescriber_lookup_npi"
            input = {"npi": "1234567890"}

        class FakeMessage:
            id = "msg_y"
            content = [FakeToolBlock()]
            stop_reason = "tool_use"
            model = "claude-sonnet-4-6"

        result = _message_to_dict(FakeMessage())
        assert result["content"][0]["type"] == "tool_use"
        assert result["content"][0]["name"] == "prescriber_lookup_npi"


class TestToolSchemaExports:

    def test_prescriber_tools_structure(self):
        from shared.agent_runner import PRESCRIBER_TOOLS
        assert isinstance(PRESCRIBER_TOOLS, list)
        assert len(PRESCRIBER_TOOLS) >= 5
        names = {t["name"] for t in PRESCRIBER_TOOLS}
        assert "prescriber_lookup_npi" in names
        assert "prescriber_oig_check" in names
        assert "prescriber_validate_dea" in names
        assert "prescriber_validate_epcs" in names
        assert "prescriber_validate_license" in names

    def test_eligibility_tools_structure(self):
        from shared.agent_runner import ELIGIBILITY_TOOLS
        assert isinstance(ELIGIBILITY_TOOLS, list)
        assert len(ELIGIBILITY_TOOLS) >= 1
        names = {t["name"] for t in ELIGIBILITY_TOOLS}
        assert "eligibility_check" in names

    def test_planner_output_schema_exported(self):
        from shared.agent_runner import PLANNER_OUTPUT_SCHEMA
        assert "risk_level" in PLANNER_OUTPUT_SCHEMA
        assert "domains_requiring_llm" in PLANNER_OUTPUT_SCHEMA
        assert "edge_cases" in PLANNER_OUTPUT_SCHEMA

    def test_all_tools_have_required_fields(self):
        from shared.agent_runner import PRESCRIBER_TOOLS, ELIGIBILITY_TOOLS
        for tool in PRESCRIBER_TOOLS + ELIGIBILITY_TOOLS:
            assert "name" in tool
            assert "description" in tool
            assert "input_schema" in tool
            assert tool["input_schema"]["type"] == "object"
