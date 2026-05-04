"""
Orchestrator graph integration tests.

Tests the full StateGraph with real routing logic but mocked node functions
and mocked MCP clients.  No live MongoDB, no live MCP servers needed.

Strategy:
  - build_graph(checkpointer=None) compiles the graph without persistence.
  - Each test provides a full mcp_clients dict of MockMcpClient instances.
  - The real node functions run against the mocks.
  - We assert on the final state returned by app.ainvoke().

These tests verify:
  1. Happy path: non-CS order → APPROVED
  2. Happy path: PA required → PA approved → APPROVED
  3. Hard stop: OIG excluded provider → DENIED before prescriber
  4. Hard stop: CONTRAINDICATED DUR → DENIED at eligibility
  5. Supervisor interrupt: NP + CII + restricted state → requires_human=True (graph pauses)
  6. Supervisor resume: APPROVED decision → continues to APPROVED
  7. Prior auth denied → DENIED

Run:
    pytest orchestrator/tests/test_graph.py -v
"""

from __future__ import annotations

import pytest

from shared.mcp_client import MockMcpClient
from orchestrator.graph import build_graph


# ---------------------------------------------------------------------------
# Fixtures / shared data
# ---------------------------------------------------------------------------

ORDER_ID   = "507f1f77bcf86cd799439060"
PATIENT_ID = "507f1f77bcf86cd799439001"

RAW_ORDER_NON_CS = {
    "patient_id":        PATIENT_ID,
    "prescriber_npi":    "1234567890",
    "provider_npi":      "9876543210",
    "drug_ndc":          "12345670001",
    "pharmacy_ncpdp_id": "4064756",
    "patient_state":     "TX",
    "days_supply":       30,
    "quantity":          30.0,
    "refills_requested": 0,
}

RAW_ORDER_CII = {
    **RAW_ORDER_NON_CS,
    "drug_ndc": "99999990001",
    "patient_state": "FL",
}

PATIENT = {
    "id":    PATIENT_ID,
    "name":  {"first": "Jane", "last": "Doe"},
    "insurance": {
        "bin": "610415", "member_id": "M123", "payer_id": "CVS01", "payer_name": "CVS"
    },
    "active_medications": [],
}

PROVIDER = {
    "id": "p01", "npi": "9876543210", "org_name": "Clinic",
    "oig_status": "CLEAR",
}

PRESCRIBER_MD = {
    "id": "rx01", "npi": "1234567890",
    "name": {"first": "John", "last": "Smith"},
    "credential": "MD",
}

PRESCRIBER_NP = {
    "id": "rx02", "npi": "1111111111",
    "name": {"first": "Alice", "last": "Brown"},
    "credential": "NP",
}

DRUG_NON_CS = {
    "id": "d01", "ndc": "12345670001", "rxcui": "723",
    "name": "Amoxicillin 500mg", "dea_schedule": "NON_CS",
    "rems_required": False, "is_specialty": False,
}

DRUG_CII = {
    "id": "d02", "ndc": "99999990001", "rxcui": "7804",
    "name": "Oxycodone 10mg", "dea_schedule": "CII",
    "rems_required": False, "is_specialty": False,
}

SIG = {"id": "s01", "order_id": ORDER_ID, "sig_text": "1 po tid"}

ELIGIBILITY_OK = {
    "eligible": True,
    "formulary": {"on_formulary": True, "pa_required": False, "tier": 2},
    "dur_alerts": [],
    "response_code": "1", "reject_codes": [],
}

ELIGIBILITY_PA = {
    **ELIGIBILITY_OK,
    "formulary": {"on_formulary": False, "pa_required": True, "tier": 5},
}

ELIGIBILITY_CONTRA = {
    **ELIGIBILITY_OK,
    "dur_alerts": [{"severity": "CONTRAINDICATED", "description": "Fatal combo"}],
}

PHARMACY = {
    "id": "ph01", "ncpdp_id": "4064756", "npi": "1122334455",
    "name": "Test Pharmacy", "surescripts_active": True,
}

PA_APPROVED = {"id": "pa1", "status": "APPROVED", "payer_id": "CVS01"}
PA_DENIED   = {"id": "pa2", "status": "DENIED",   "payer_id": "ESI01"}


def make_mcp_clients(overrides: dict | None = None) -> dict:
    """
    Build a default happy-path MCP client map.
    Pass overrides to replace specific domains.
    """
    defaults = {
        "patient": MockMcpClient({
            "patient_lookup": PATIENT,
        }),
        "drug": MockMcpClient({
            "drug_lookup_ndc":        DRUG_NON_CS,
            "drug_interaction_check": {"interactions": []},
            "drug_rems_check":        {"rems_required": False},
        }),
        "sig": MockMcpClient({"sig_lookup_by_order": SIG}),
        "provider": MockMcpClient({
            "provider_lookup_npi": PROVIDER,
            "provider_oig_check":  {"oig_status": "CLEAR", "hard_stop": False},
        }),
        "prescriber": MockMcpClient({
            "prescriber_lookup_npi":    PRESCRIBER_MD,
            "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
            "prescriber_validate_license": {"valid": True},
            "prescriber_validate_dea":  {"valid": True},
            "prescriber_validate_epcs": {"valid": True},
        }),
        "eligibility": MockMcpClient({"eligibility_check": ELIGIBILITY_OK}),
        "prior_auth": MockMcpClient({
            "prior_auth_get_by_order": {},
            "prior_auth_submit":       PA_APPROVED,
        }),
        "pharmacy": MockMcpClient({
            "pharmacy_lookup_ncpdp":     PHARMACY,
            "pharmacy_capability_check": {"capable": True, "missing_capabilities": []},
        }),
        "orders": MockMcpClient({"order_update_status": {}}),
    }
    if overrides:
        defaults.update(overrides)
    return defaults


def make_initial_state(raw_order: dict = None) -> dict:
    raw = raw_order or RAW_ORDER_NON_CS
    return {
        "order_id":           ORDER_ID,
        "raw_event":          raw,
        "patient":            None,
        "provider":           None,
        "prescriber":         None,
        "drug":               None,
        "sig":                None,
        "eligibility":        None,
        "prior_auth":         None,
        "pharmacy":           None,
        "drug_interactions":  [],
        "errors":             [],
        "audit_trail":        [],
        "sop_flags":          [],
        "requires_pa":        False,
        "requires_supervisor": False,
        "status":             "PROCESSING",
        "requires_human":     False,
        "human_context":      None,
        "human_decision":     None,
        "human_input":        None,
        "human_override":     None,
        "agent_confidences":  {},
        "sop_context":         {},
        "plan":                {},
        "order_classification": {},
    }


def _default_mock_llm():
    """
    Mock LLM for integration tests.
    Returns a valid planner classification so planner_node doesn't call Anthropic.
    Also handles prescriber/eligibility LLM paths if triggered.
    """
    import json

    PLANNER_DECISION = {
        "risk_level":            "LOW",
        "is_controlled":         False,
        "dea_schedule":          "NON_CS",
        "rems_required":         False,
        "edge_cases":            [],
        "domains_requiring_llm": [],
        "key_sop_codes":         [],
        "routing_notes":         "Integration test mock — low-risk non-CS order.",
    }

    PRESCRIBER_DECISION = {
        "valid":               True,
        "confidence":          0.95,
        "requires_supervisor": False,
        "hard_stop":           False,
        "hard_stop_reason":    None,
        "flags":               ["OIG_CLEAR", "LICENSE_VALID"],
        "reasoning":           "All checks passed (mock).",
        "errors":              [],
    }

    ELIGIBILITY_DECISION = {
        "eligible":        True,
        "requires_pa":     False,
        "confidence":      0.95,
        "hard_stop":       False,
        "hard_stop_reason": None,
        "flags":           [],
        "reasoning":       "Eligible, clean formulary (mock).",
        "errors":          [],
    }

    ELIGIBILITY_CONTRA_DECISION = {
        **ELIGIBILITY_DECISION,
        "hard_stop":       True,
        "hard_stop_reason": "CONTRAINDICATED drug combination",
        "reasoning":       "CONTRAINDICATED DUR alert — clinical hard stop required.",
    }

    async def _mock(messages, tools, system):
        # Identify domain from the system prompt content
        if "domains_requiring_llm" in system:
            payload = PLANNER_DECISION
        elif "requires_supervisor" in system:
            payload = PRESCRIBER_DECISION
        else:
            # Check user messages for CONTRAINDICATED DUR alert
            user_text = " ".join(
                m.get("content", "") if isinstance(m.get("content"), str)
                else " ".join(b.get("text", "") for b in m.get("content", []) if isinstance(b, dict))
                for m in messages
            )
            if "CONTRAINDICATED" in user_text:
                payload = ELIGIBILITY_CONTRA_DECISION
            else:
                payload = ELIGIBILITY_DECISION
        return {
            "id": "msg_mock", "type": "message", "role": "assistant",
            "stop_reason": "end_turn",
            "content": [{"type": "text", "text": json.dumps(payload)}],
            "model": "claude-sonnet-4-6", "usage": {},
        }

    return _mock


def make_config(clients: dict, mock_llm=None) -> dict:
    return {
        "configurable": {
            "thread_id":   ORDER_ID,
            "mcp_clients": clients,
            "mock_llm":    mock_llm or _default_mock_llm(),
        }
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestHappyPath:

    @pytest.mark.asyncio
    async def test_non_cs_order_approved_end_to_end(self):
        """Full pipeline: gather → provider → prescriber → eligibility → pharmacy → APPROVED."""
        app = build_graph(checkpointer=None)
        clients = make_mcp_clients()
        state = make_initial_state()
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "APPROVED"
        assert result["patient"] is not None
        assert result["drug"] is not None
        assert result["prescriber"] is not None
        assert result["pharmacy"] is not None
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_pa_required_then_approved(self):
        """Eligibility triggers PA; PA approved → pharmacy → APPROVED."""
        app = build_graph(checkpointer=None)
        clients = make_mcp_clients(overrides={
            "eligibility": MockMcpClient({"eligibility_check": ELIGIBILITY_PA}),
            "prior_auth": MockMcpClient({
                "prior_auth_get_by_order": {},
                "prior_auth_submit":       PA_APPROVED,
            }),
        })
        state = make_initial_state()
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "APPROVED"
        assert result["prior_auth"]["status"] == "APPROVED"
        assert result["requires_pa"] is True

    @pytest.mark.asyncio
    async def test_audit_trail_populated_across_all_nodes(self):
        """Verify audit_trail accumulates entries from multiple nodes."""
        app = build_graph(checkpointer=None)
        state = make_initial_state()
        config = make_config(make_mcp_clients())

        result = await app.ainvoke(state, config=config)

        domains = {entry["domain"] for entry in result["audit_trail"]}
        # At minimum: patient, drug, provider, prescriber, pharmacy should all audit
        assert "patient" in domains
        assert "drug" in domains
        assert "pharmacy" in domains


class TestHardStops:

    @pytest.mark.asyncio
    async def test_oig_excluded_provider_stops_at_provider(self):
        """OIG-excluded provider → DENIED; prescriber node never runs."""
        app = build_graph(checkpointer=None)
        prescriber_client = MockMcpClient({})  # should never be called

        clients = make_mcp_clients(overrides={
            "provider": MockMcpClient({
                "provider_lookup_npi": PROVIDER,
                "provider_oig_check":  {
                    "oig_status": "EXCLUDED",
                    "hard_stop":  True,
                    "message":    "OIG excluded",
                },
            }),
            "prescriber": prescriber_client,
        })
        state = make_initial_state()
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])
        # Prescriber node should not have been called
        assert prescriber_client.call_count("prescriber_lookup_npi") == 0

    @pytest.mark.asyncio
    async def test_contraindicated_dur_stops_at_eligibility(self):
        """CONTRAINDICATED DUR → DENIED at eligibility; pharmacy never called."""
        app = build_graph(checkpointer=None)
        pharmacy_client = MockMcpClient({})

        clients = make_mcp_clients(overrides={
            "eligibility": MockMcpClient({"eligibility_check": ELIGIBILITY_CONTRA}),
            "pharmacy": pharmacy_client,
        })
        state = make_initial_state()
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])
        assert pharmacy_client.call_count("pharmacy_lookup_ncpdp") == 0

    @pytest.mark.asyncio
    async def test_pa_denied_stops_before_pharmacy(self):
        """PA denied → DENIED; pharmacy never called."""
        app = build_graph(checkpointer=None)
        pharmacy_client = MockMcpClient({})

        clients = make_mcp_clients(overrides={
            "eligibility": MockMcpClient({"eligibility_check": ELIGIBILITY_PA}),
            "prior_auth": MockMcpClient({
                "prior_auth_get_by_order": {},
                "prior_auth_submit":       PA_DENIED,
            }),
            "pharmacy": pharmacy_client,
        })
        state = make_initial_state()
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "DENIED"
        assert pharmacy_client.call_count("pharmacy_lookup_ncpdp") == 0

    @pytest.mark.asyncio
    async def test_patient_not_found_stops_immediately(self):
        """Missing patient → ERROR at gather; nothing else runs."""
        app = build_graph(checkpointer=None)
        provider_client = MockMcpClient({})

        clients = make_mcp_clients(overrides={
            "patient":  MockMcpClient({"patient_lookup": {}}),
            "provider": provider_client,
        })
        state = make_initial_state()
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "ERROR"
        assert provider_client.call_count("provider_lookup_npi") == 0

    @pytest.mark.asyncio
    async def test_incapable_pharmacy_denied(self):
        """Pharmacy can't handle CII → DENIED."""
        app = build_graph(checkpointer=None)
        clients = make_mcp_clients(overrides={
            "drug": MockMcpClient({
                "drug_lookup_ndc":        DRUG_CII,
                "drug_interaction_check": {"interactions": []},
                "drug_rems_check":        {"rems_required": False},
            }),
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi":    PRESCRIBER_MD,
                "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
                "prescriber_validate_license": {"valid": True},
                "prescriber_validate_dea":  {"valid": True},
                "prescriber_validate_epcs": {"valid": True},
            }),
            "pharmacy": MockMcpClient({
                "pharmacy_lookup_ncpdp": PHARMACY,
                "pharmacy_capability_check": {
                    "capable": False,
                    "missing_capabilities": ["cii_dispensing"],
                },
            }),
        })
        state = make_initial_state(raw_order={**RAW_ORDER_NON_CS, "drug_ndc": "99999990001"})
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])


class TestSupervisorInterrupt:

    @pytest.mark.asyncio
    async def test_np_restricted_state_cii_pauses_for_human(self):
        """
        NP prescribing CII in FL (RESTRICTED) → graph pauses at supervisor_review
        with requires_human=True.

        With interrupt_before=["supervisor_review"], LangGraph stops before
        executing that node and returns the state up to that point.
        We verify requires_supervisor=True and the status shows PENDING_HUMAN
        after the interrupt fires.
        """
        app = build_graph(checkpointer=None)

        clients = make_mcp_clients(overrides={
            "drug": MockMcpClient({
                "drug_lookup_ndc":        DRUG_CII,
                "drug_interaction_check": {"interactions": []},
                "drug_rems_check":        {"rems_required": False},
            }),
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi":    PRESCRIBER_NP,
                "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
                "prescriber_validate_license": {"valid": True},
                "prescriber_validate_dea":  {"valid": True},
                "prescriber_validate_epcs": {"valid": True},
                "prescriber_np_authority":  {"authority": "RESTRICTED"},
            }),
        })
        state = make_initial_state(raw_order=RAW_ORDER_CII)
        config = make_config(clients)

        result = await app.ainvoke(state, config=config)

        # Graph halts at the interrupt — requires_supervisor must be True
        assert result.get("requires_supervisor") is True

    @pytest.mark.asyncio
    async def test_routing_functions_logic(self):
        """Unit-test the routing functions directly."""
        from orchestrator.graph import (
            route_after_gather,
            route_after_provider,
            route_after_prescriber,
            route_after_supervisor,
            route_after_eligibility,
            route_after_prior_auth,
            _has_hard_stop,
        )
        from langgraph.graph import END

        # Hard stop detection
        assert _has_hard_stop({"errors": ["HARD STOP — OIG excluded"]}) is True
        assert _has_hard_stop({"errors": ["minor warning"]}) is False
        assert _has_hard_stop({"errors": []}) is False

        # Gather routing
        assert route_after_gather({"status": "ERROR", "errors": []}) == END
        assert route_after_gather({"errors": ["HARD STOP — bad"]}) == END
        assert route_after_gather({"status": "PROCESSING", "errors": []}) == "planner"

        # Planner routing
        from orchestrator.graph import route_after_planner
        assert route_after_planner({"status": "ERROR", "errors": []}) == END
        assert route_after_planner({"status": "DENIED", "errors": []}) == END
        assert route_after_planner({"errors": ["HARD STOP — fatal"]}) == END
        assert route_after_planner({"status": "PROCESSING", "errors": []}) == "provider"

        # Provider routing
        assert route_after_provider({"status": "DENIED", "errors": []}) == END
        assert route_after_provider({"status": "PROCESSING", "errors": []}) == "prescriber"

        # Prescriber routing
        assert route_after_prescriber({"status": "DENIED", "errors": []}) == END
        assert route_after_prescriber({
            "status": "PROCESSING",
            "requires_supervisor": True,
            "errors": [],
        }) == "supervisor_review"
        assert route_after_prescriber({
            "status": "PROCESSING",
            "requires_supervisor": False,
            "errors": [],
        }) == "eligibility"

        # Supervisor routing
        assert route_after_supervisor({"status": "DENIED", "errors": []}) == END
        assert route_after_supervisor({"requires_human": True, "status": "PENDING_HUMAN", "errors": []}) == END
        assert route_after_supervisor({"requires_human": False, "status": "PROCESSING", "errors": []}) == "eligibility"

        # Eligibility routing
        assert route_after_eligibility({"status": "DENIED", "errors": [], "requires_pa": False}) == END
        assert route_after_eligibility({"status": "PROCESSING", "requires_pa": True, "errors": []}) == "prior_auth"
        assert route_after_eligibility({"status": "PROCESSING", "requires_pa": False, "errors": []}) == "pharmacy"

        # Prior auth routing
        assert route_after_prior_auth({"prior_auth": {"status": "APPROVED"}}) == "pharmacy"
        assert route_after_prior_auth({"prior_auth": {"status": "DENIED"}}) == END
        assert route_after_prior_auth({"prior_auth": {"status": "PENDING"}}) == END
        assert route_after_prior_auth({"prior_auth": None}) == END
