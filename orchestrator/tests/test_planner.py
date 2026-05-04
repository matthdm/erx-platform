"""
Tests for orchestrator/nodes/planner.py

Tests cover:
  - planner_node: LLM-path with mock_llm + mocked SOP fetch
  - planner_node: fallback classification when LLM call raises
  - planner_node: missing patient_state / drug handled gracefully
  - planner_node: key_sop_codes injection path
  - _fallback_classification: CII => HIGH risk, NON_CS => LOW risk
  - _build_planner_user_message: includes order fields
  - _build_planner_system_prompt: includes PLANNER_OUTPUT_SCHEMA
  - plan dict: domains_needing_llm, risk_level, edge_cases correctly mapped
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "schemas"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _end_turn(payload: dict) -> dict:
    return {
        "id": "msg_planner", "type": "message", "role": "assistant",
        "stop_reason": "end_turn",
        "content": [{"type": "text", "text": json.dumps(payload)}],
        "model": "claude-sonnet-4-6", "usage": {},
    }


def _make_mock_llm(payload: dict):
    async def _mock(messages, tools, system):
        return _end_turn(payload)
    return _mock


def _make_state(
    patient_state: str = "TX",
    drug_schedule: str = "CII",
    rems: bool = False,
    npi: str = "1234567890",
    ndc: str = "12345670001",
):
    return {
        "order_id":  "ORD-PLAN-001",
        "raw_event": {
            "patient_state":     patient_state,
            "prescriber_npi":    npi,
            "drug_ndc":          ndc,
            "days_supply":       30,
            "refills_requested": 0,
        },
        "patient": {
            "insurance": {"payer_id": "PYR001", "bin": "123456", "member_id": "M001"},
        },
        "drug": {
            "name":          "Adderall XR",
            "dea_schedule":  drug_schedule,
            "rems_required": rems,
            "rems_program":  "iPLEDGE" if rems else None,
            "is_specialty":  False,
        },
        "errors":      [],
        "audit_trail": [],
    }


def _make_config(mock_llm=None):
    return {"configurable": {"mcp_clients": {}, "mock_llm": mock_llm}}


def _good_classification(schedule="CII", controlled=True, edge_cases=None, domains=None, codes=None):
    return {
        "risk_level":            "HIGH" if schedule == "CII" else "MODERATE" if controlled else "LOW",
        "is_controlled":         controlled,
        "dea_schedule":          schedule,
        "rems_required":         False,
        "edge_cases":            edge_cases or [],
        "domains_requiring_llm": domains or (["prescriber"] if controlled else []),
        "key_sop_codes":         codes or [],
        "routing_notes":         "Test classification.",
    }


# ---------------------------------------------------------------------------
# Tests: planner_node
# ---------------------------------------------------------------------------

class TestPlannerNode:

    @pytest.mark.asyncio
    async def test_llm_path_happy_case(self):
        """Planner calls LLM and returns sop_context + plan + order_classification."""
        from orchestrator.nodes.planner import planner_node

        classification = _good_classification("CII", True, ["CII_TX"], ["prescriber"])
        mock_llm = _make_mock_llm(classification)

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch, \
             patch("orchestrator.nodes.planner._inject_specific_rules", new_callable=AsyncMock) as mock_inject:
            mock_fetch.return_value = {
                "prescriber":  "PRESCRIBER SYSTEM PROMPT",
                "eligibility": "ELIGIBILITY SYSTEM PROMPT",
            }
            mock_inject.return_value = {"prescriber": "PRESCRIBER SYSTEM PROMPT"}

            result = await planner_node(_make_state(), _make_config(mock_llm))

        assert "sop_context" in result
        assert "plan" in result
        assert "order_classification" in result
        assert result["plan"]["risk_level"] == "HIGH"
        assert "prescriber" in result["plan"]["domains_needing_llm"]
        assert result["order_classification"]["dea_schedule"] == "CII"
        assert len(result["audit_trail"]) >= 1

    @pytest.mark.asyncio
    async def test_llm_failure_uses_fallback(self):
        """When mock_llm raises, planner falls back to conservative classification."""
        from orchestrator.nodes.planner import planner_node

        async def _failing_llm(messages, tools, system):
            raise RuntimeError("Anthropic API unavailable")

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = {}
            result = await planner_node(_make_state(drug_schedule="CII"), _make_config(_failing_llm))

        assert result["plan"]["risk_level"] == "HIGH"
        assert "prescriber" in result["plan"]["domains_needing_llm"]
        assert any("planner.llm" in e for e in result.get("errors", []))

    @pytest.mark.asyncio
    async def test_non_cs_fallback_is_low_risk(self):
        """NON_CS order with fallback classification => LOW risk."""
        from orchestrator.nodes.planner import planner_node

        async def _failing_llm(messages, tools, system):
            raise RuntimeError("timeout")

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = {}
            result = await planner_node(_make_state(drug_schedule="NON_CS"), _make_config(_failing_llm))

        assert result["plan"]["risk_level"] == "LOW"
        assert result["plan"]["domains_needing_llm"] == []

    @pytest.mark.asyncio
    async def test_sop_fetch_error_is_recorded(self):
        """If SOP fetch raises, error is recorded but planner continues."""
        from orchestrator.nodes.planner import planner_node

        classification = _good_classification("NON_CS", False)
        mock_llm = _make_mock_llm(classification)

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.side_effect = RuntimeError("MongoDB timeout")
            result = await planner_node(_make_state(drug_schedule="NON_CS"), _make_config(mock_llm))

        assert result["sop_context"] == {}
        assert any("planner.sop_fetch" in e for e in result.get("errors", []))

    @pytest.mark.asyncio
    async def test_key_sop_codes_triggers_injection(self):
        """When classification includes key_sop_codes, _inject_specific_rules is called."""
        from orchestrator.nodes.planner import planner_node

        classification = _good_classification(
            "CII", True, ["CROSS_STATE_CS"], ["prescriber"], ["PRE-DEA-001", "PRE-EPCS-001"]
        )
        mock_llm = _make_mock_llm(classification)

        injected_prompt = "BASE PROMPT -- injected PRE-DEA-001"

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch, \
             patch("orchestrator.nodes.planner._inject_specific_rules", new_callable=AsyncMock) as mock_inject:
            mock_fetch.return_value = {"prescriber": "BASE PROMPT"}
            mock_inject.return_value = {"prescriber": injected_prompt}

            result = await planner_node(_make_state(), _make_config(mock_llm))

        mock_inject.assert_called_once()
        call_args = mock_inject.call_args[0]
        assert "PRE-DEA-001" in call_args[0]
        assert injected_prompt in result["sop_context"].get("prescriber", "")

    @pytest.mark.asyncio
    async def test_rems_triggers_eligibility_in_llm_domains(self):
        """Fallback for REMS drug adds eligibility to domains_needing_llm."""
        from orchestrator.nodes.planner import planner_node

        async def _failing_llm(messages, tools, system):
            raise RuntimeError("timeout")

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = {}
            result = await planner_node(
                _make_state(drug_schedule="NON_CS", rems=True), _make_config(_failing_llm)
            )

        assert "eligibility" in result["plan"]["domains_needing_llm"]

    @pytest.mark.asyncio
    async def test_plan_dict_has_required_keys(self):
        """plan dict always has risk_level, domains_needing_llm, edge_cases, routing_notes."""
        from orchestrator.nodes.planner import planner_node

        classification = _good_classification("NON_CS", False)
        mock_llm = _make_mock_llm(classification)

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch, \
             patch("orchestrator.nodes.planner._inject_specific_rules", new_callable=AsyncMock) as mock_inject:
            mock_fetch.return_value = {}
            mock_inject.return_value = {}
            result = await planner_node(_make_state(drug_schedule="NON_CS"), _make_config(mock_llm))

        plan = result["plan"]
        for key in ("risk_level", "domains_needing_llm", "edge_cases", "routing_notes"):
            assert key in plan, f"plan missing key: {key}"

    @pytest.mark.asyncio
    async def test_audit_trail_entry_shape(self):
        """Planner adds at least one well-formed audit entry."""
        from orchestrator.nodes.planner import planner_node

        classification = _good_classification("CIII", True)
        mock_llm = _make_mock_llm(classification)

        with patch("orchestrator.nodes.planner._fetch_sop_context", new_callable=AsyncMock) as mock_fetch, \
             patch("orchestrator.nodes.planner._inject_specific_rules", new_callable=AsyncMock) as mock_inject:
            mock_fetch.return_value = {}
            mock_inject.return_value = {}
            result = await planner_node(_make_state(drug_schedule="CIII"), _make_config(mock_llm))

        trail = result.get("audit_trail", [])
        assert len(trail) >= 1
        entry = trail[0]
        assert entry["domain"] == "planner"
        assert entry["order_id"] == "ORD-PLAN-001"
        assert "timestamp" in entry
        assert "outcome" in entry


# ---------------------------------------------------------------------------
# Tests: _fallback_classification
# ---------------------------------------------------------------------------

class TestFallbackClassification:

    def test_cii_is_high(self):
        from orchestrator.nodes.planner import _fallback_classification
        result = _fallback_classification("CII", True, False)
        assert result["risk_level"] == "HIGH"
        assert result["is_controlled"] is True
        assert "prescriber" in result["domains_requiring_llm"]

    def test_ciii_is_moderate(self):
        from orchestrator.nodes.planner import _fallback_classification
        result = _fallback_classification("CIII", True, False)
        assert result["risk_level"] == "MODERATE"

    def test_non_cs_is_low(self):
        from orchestrator.nodes.planner import _fallback_classification
        result = _fallback_classification("NON_CS", False, False)
        assert result["risk_level"] == "LOW"
        assert result["domains_requiring_llm"] == []

    def test_rems_adds_eligibility(self):
        from orchestrator.nodes.planner import _fallback_classification
        result = _fallback_classification("NON_CS", False, True)
        assert "eligibility" in result["domains_requiring_llm"]

    def test_routing_notes_mention_fallback(self):
        from orchestrator.nodes.planner import _fallback_classification
        result = _fallback_classification("CII", True, False)
        assert "Fallback" in result["routing_notes"]

    def test_output_has_required_keys(self):
        from orchestrator.nodes.planner import _fallback_classification
        result = _fallback_classification("NON_CS", False, False)
        required = {
            "risk_level", "is_controlled", "dea_schedule", "rems_required",
            "edge_cases", "domains_requiring_llm", "key_sop_codes", "routing_notes",
        }
        assert required.issubset(result.keys())


# ---------------------------------------------------------------------------
# Tests: prompt builders
# ---------------------------------------------------------------------------

class TestPromptBuilders:

    def test_system_prompt_includes_output_schema(self):
        from orchestrator.nodes.planner import _build_planner_system_prompt
        prompt = _build_planner_system_prompt()
        assert "risk_level" in prompt
        assert "domains_requiring_llm" in prompt
        assert "edge_cases" in prompt

    def test_user_message_includes_order_fields(self):
        from orchestrator.nodes.planner import _build_planner_user_message
        order = {
            "patient_state": "FL", "prescriber_npi": "9876543210",
            "drug_ndc": "12345678901", "days_supply": 30, "refills_requested": 2,
        }
        patient = {"insurance": {"payer_id": "P001", "bin": "654321"}}
        drug = {
            "name": "Isotretinoin", "dea_schedule": "NON_CS",
            "rems_required": True, "rems_program": "iPLEDGE", "is_specialty": True,
        }
        msg = _build_planner_user_message("ORD-001", order, patient, drug, "  - prescriber: 50 lines")
        assert "FL" in msg
        assert "9876543210" in msg
        assert "iPLEDGE" in msg
        assert "ORD-001" in msg
        assert "NON_CS" in msg

    def test_user_message_includes_sop_summary(self):
        from orchestrator.nodes.planner import _build_planner_user_message
        order = {"patient_state": "TX", "prescriber_npi": "1234567890",
                 "drug_ndc": "00000000001", "days_supply": 30, "refills_requested": 0}
        patient = {"insurance": {}}
        drug = {"name": "Lisinopril", "dea_schedule": "NON_CS",
                "rems_required": False, "rems_program": None, "is_specialty": False}
        sop_summary = "  - prescriber: 42 lines of SOP context loaded"
        msg = _build_planner_user_message("ORD-999", order, patient, drug, sop_summary)
        assert "42 lines" in msg
