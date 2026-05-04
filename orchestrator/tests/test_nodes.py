"""
Orchestrator node unit tests.

Each node function is tested in isolation with a MockMcpClient.
No LangGraph runtime is involved — nodes are pure async functions
(state: dict, config: dict) → dict.

Run:
    pytest orchestrator/tests/test_nodes.py -v
"""

from __future__ import annotations

import pytest

from shared.mcp_client import MockMcpClient


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

ORDER_ID   = "507f1f77bcf86cd799439060"
PATIENT_ID = "507f1f77bcf86cd799439001"

RAW_ORDER = {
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

PATIENT_RECORD = {
    "id":        PATIENT_ID,
    "name":      {"first": "Jane", "last": "Doe"},
    "dob":       "1985-04-15",
    "insurance": {
        "bin":        "610415",
        "member_id":  "M123456",
        "payer_id":   "CVS01",
        "payer_name": "CVS Caremark",
    },
    "active_medications": [
        {"name": "warfarin", "rxcui": "11289"},
    ],
}

DRUG_RECORD = {
    "id":           "507f1f77bcf86cd799439020",
    "ndc":          "12345670001",
    "rxcui":        "723",
    "name":         "Amoxicillin 500mg",
    "dea_schedule": "NON_CS",
    "rems_required": False,
    "is_specialty":  False,
}

DRUG_RECORD_CII = {
    "id":           "507f1f77bcf86cd799439021",
    "ndc":          "99999990001",
    "rxcui":        "7804",
    "name":         "Oxycodone 10mg",
    "dea_schedule": "CII",
    "rems_required": False,
    "is_specialty":  False,
}

SIG_RECORD = {
    "id":       "507f1f77bcf86cd799439050",
    "order_id": ORDER_ID,
    "sig_text": "Take 1 tablet by mouth three times daily",
}

PRESCRIBER_RECORD = {
    "id":         "507f1f77bcf86cd799439040",
    "npi":        "1234567890",
    "name":       {"first": "John", "last": "Smith"},
    "credential": "MD",
}

NP_PRESCRIBER = {
    "id":         "507f1f77bcf86cd799439041",
    "npi":        "1111111111",
    "name":       {"first": "Alice", "last": "Brown"},
    "credential": "NP",
}

PROVIDER_RECORD = {
    "id":       "507f1f77bcf86cd799439010",
    "npi":      "9876543210",
    "org_name": "Sunshine Medical Group",
    "oig_status": "CLEAR",
}

PHARMACY_RECORD = {
    "id":        "507f1f77bcf86cd799439030",
    "ncpdp_id":  "4064756",
    "npi":       "1122334455",
    "name":      "CVS Pharmacy #1234",
    "pharmacy_type": "RETAIL",
    "surescripts_active": True,
}


def make_config(clients: dict) -> dict:
    return {"configurable": {"mcp_clients": clients}}


# ===========================================================================
# gather_node tests
# ===========================================================================

class TestGatherNode:

    @pytest.mark.asyncio
    async def test_happy_path_non_cs(self):
        from orchestrator.nodes.gather import gather_node

        state = {"order_id": ORDER_ID, "raw_event": RAW_ORDER}
        config = make_config({
            "patient": MockMcpClient({"patient_lookup": PATIENT_RECORD}),
            "drug":    MockMcpClient({
                "drug_lookup_ndc":       DRUG_RECORD,
                "drug_interaction_check": {"interactions": []},
            }),
            "sig":     MockMcpClient({"sig_lookup_by_order": SIG_RECORD}),
        })

        result = await gather_node(state, config)

        assert result["patient"]["id"] == PATIENT_ID
        assert result["drug"]["dea_schedule"] == "NON_CS"
        assert result["sig"]["order_id"] == ORDER_ID
        assert result["drug_interactions"] == []
        assert result["errors"] == []
        assert result["status"] == "PROCESSING"

    @pytest.mark.asyncio
    async def test_patient_not_found_sets_error(self):
        from orchestrator.nodes.gather import gather_node

        state = {"order_id": ORDER_ID, "raw_event": RAW_ORDER}
        config = make_config({
            "patient": MockMcpClient({"patient_lookup": {}}),  # empty = not found
            "drug":    MockMcpClient({"drug_lookup_ndc": DRUG_RECORD}),
            "sig":     MockMcpClient({"sig_lookup_by_order": SIG_RECORD}),
        })

        result = await gather_node(state, config)

        assert result["status"] == "ERROR"
        assert any("patient" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_drug_not_found_sets_error(self):
        from orchestrator.nodes.gather import gather_node

        state = {"order_id": ORDER_ID, "raw_event": RAW_ORDER}
        config = make_config({
            "patient": MockMcpClient({"patient_lookup": PATIENT_RECORD}),
            "drug":    MockMcpClient({"drug_lookup_ndc": {}}),
            "sig":     MockMcpClient({"sig_lookup_by_order": SIG_RECORD}),
        })

        result = await gather_node(state, config)

        assert result["status"] == "ERROR"
        assert any("drug" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_sig_missing_is_warning_not_hard_stop(self):
        from orchestrator.nodes.gather import gather_node

        state = {"order_id": ORDER_ID, "raw_event": RAW_ORDER}
        config = make_config({
            "patient": MockMcpClient({"patient_lookup": PATIENT_RECORD}),
            "drug":    MockMcpClient({
                "drug_lookup_ndc":        DRUG_RECORD,
                "drug_interaction_check": {"interactions": []},
            }),
            "sig":     MockMcpClient({"sig_lookup_by_order": {}}),
        })

        result = await gather_node(state, config)

        # Sig missing → warning in audit but status still PROCESSING
        assert result["patient"] is not None
        assert result["drug"] is not None

    @pytest.mark.asyncio
    async def test_interaction_check_called_when_patient_has_meds(self):
        from orchestrator.nodes.gather import gather_node

        drug_client = MockMcpClient({
            "drug_lookup_ndc": DRUG_RECORD,
            "drug_interaction_check": {"interactions": [
                {"severity": "MODERATE", "description": "warfarin interaction"}
            ]},
        })

        state = {"order_id": ORDER_ID, "raw_event": RAW_ORDER}
        config = make_config({
            "patient": MockMcpClient({"patient_lookup": PATIENT_RECORD}),
            "drug":    drug_client,
            "sig":     MockMcpClient({"sig_lookup_by_order": SIG_RECORD}),
        })

        result = await gather_node(state, config)

        assert len(result["drug_interactions"]) == 1
        drug_client.assert_called("drug_interaction_check")


# ===========================================================================
# provider_node tests
# ===========================================================================

class TestProviderNode:

    @pytest.mark.asyncio
    async def test_provider_found_oig_clear(self):
        from orchestrator.nodes.provider import provider_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   PATIENT_RECORD,
        }
        config = make_config({
            "provider": MockMcpClient({
                "provider_lookup_npi": PROVIDER_RECORD,
                "provider_oig_check":  {"oig_status": "CLEAR", "hard_stop": False},
            }),
        })

        result = await provider_node(state, config)

        assert result["provider"]["oig_status"] == "CLEAR"
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_oig_excluded_sets_denied_status(self):
        from orchestrator.nodes.provider import provider_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   PATIENT_RECORD,
        }
        config = make_config({
            "provider": MockMcpClient({
                "provider_lookup_npi": PROVIDER_RECORD,
                "provider_oig_check":  {
                    "oig_status": "EXCLUDED",
                    "hard_stop":  True,
                    "message":    "Provider excluded from federal programs",
                },
            }),
        })

        result = await provider_node(state, config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_no_provider_npi_returns_warning(self):
        from orchestrator.nodes.provider import provider_node

        raw = {**RAW_ORDER, "provider_npi": None}
        state = {
            "order_id":  ORDER_ID,
            "raw_event": raw,
            "patient":   {**PATIENT_RECORD, "provider_npi": None},
        }
        config = make_config({"provider": MockMcpClient({})})

        result = await provider_node(state, config)

        assert result["provider"] is None
        assert any("no provider_npi" in e for e in result["errors"])


# ===========================================================================
# prescriber_node tests
# ===========================================================================

class TestPrescriberNode:

    @pytest.mark.asyncio
    async def test_md_non_cs_all_valid(self):
        from orchestrator.nodes.prescriber import prescriber_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi":    PRESCRIBER_RECORD,
                "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
                "prescriber_validate_license": {"valid": True},
            }),
            "drug": MockMcpClient({}),
        })

        result = await prescriber_node(state, config)

        assert result["prescriber"]["npi"] == "1234567890"
        assert result["requires_supervisor"] is False
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_md_cii_epcs_and_dea_checked(self):
        from orchestrator.nodes.prescriber import prescriber_node

        cii_order = {**RAW_ORDER}
        state = {
            "order_id":  ORDER_ID,
            "raw_event": cii_order,
            "drug":      DRUG_RECORD_CII,
        }
        config = make_config({
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi":    PRESCRIBER_RECORD,
                "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
                "prescriber_validate_dea":  {"valid": True},
                "prescriber_validate_epcs": {"valid": True},
                "prescriber_validate_license": {"valid": True},
            }),
            "drug": MockMcpClient({"drug_rems_check": {"rems_required": False}}),
        })

        result = await prescriber_node(state, config)

        assert result["errors"] == []
        assert result["requires_supervisor"] is False

    @pytest.mark.asyncio
    async def test_np_restricted_state_cii_sets_supervisor(self):
        from orchestrator.nodes.prescriber import prescriber_node

        cii_order = {**RAW_ORDER, "patient_state": "FL"}
        state = {
            "order_id":  ORDER_ID,
            "raw_event": cii_order,
            "drug":      DRUG_RECORD_CII,
        }
        config = make_config({
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi":    NP_PRESCRIBER,
                "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
                "prescriber_validate_dea":  {"valid": True},
                "prescriber_validate_epcs": {"valid": True},
                "prescriber_validate_license": {"valid": True},
                "prescriber_np_authority":  {"authority": "RESTRICTED"},
            }),
            "drug": MockMcpClient({"drug_rems_check": {"rems_required": False}}),
        })

        result = await prescriber_node(state, config)

        assert result["requires_supervisor"] is True
        assert any("RESTRICTED" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_oig_excluded_prescriber_hard_stop(self):
        from orchestrator.nodes.prescriber import prescriber_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi": PRESCRIBER_RECORD,
                "prescriber_oig_check":  {
                    "oig_status": "EXCLUDED",
                    "hard_stop":  True,
                    "message":    "Prescriber excluded",
                },
            }),
            "drug": MockMcpClient({}),
        })

        result = await prescriber_node(state, config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_invalid_dea_adds_error(self):
        from orchestrator.nodes.prescriber import prescriber_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": {**RAW_ORDER},
            "drug":      DRUG_RECORD_CII,
        }
        config = make_config({
            "prescriber": MockMcpClient({
                "prescriber_lookup_npi":    PRESCRIBER_RECORD,
                "prescriber_oig_check":     {"oig_status": "CLEAR", "hard_stop": False},
                "prescriber_validate_dea":  {"valid": False, "reason": "No CII registration in TX"},
                "prescriber_validate_epcs": {"valid": True},
                "prescriber_validate_license": {"valid": True},
            }),
            "drug": MockMcpClient({"drug_rems_check": {"rems_required": False}}),
        })

        result = await prescriber_node(state, config)

        assert any("DEA" in e for e in result["errors"])


# ===========================================================================
# supervisor_review_node tests
# ===========================================================================

class TestSupervisorReviewNode:

    @pytest.mark.asyncio
    async def test_initial_pass_sets_requires_human(self):
        from orchestrator.nodes.supervisor_review import supervisor_review_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "prescriber": NP_PRESCRIBER,
            "drug":       DRUG_RECORD_CII,
            "patient":    PATIENT_RECORD,
            "sop_flags":  [{"flag": "NP_AUTHORITY_CHECK", "authority": "RESTRICTED"}],
            "errors":     ["prescriber.np_authority: RESTRICTED"],
            "human_decision": None,
        }
        config = make_config({})

        result = await supervisor_review_node(state, config)

        assert result["requires_human"] is True
        assert result["status"] == "PENDING_HUMAN"
        assert "human_context" in result
        assert result["human_context"]["order_id"] == ORDER_ID

    @pytest.mark.asyncio
    async def test_approved_decision_clears_supervisor_flag(self):
        from orchestrator.nodes.supervisor_review import supervisor_review_node

        state = {
            "order_id":       ORDER_ID,
            "raw_event":      RAW_ORDER,
            "human_decision": "APPROVED",
        }
        config = make_config({})

        result = await supervisor_review_node(state, config)

        assert result["requires_supervisor"] is False
        assert result["requires_human"] is False
        assert result["status"] == "PROCESSING"

    @pytest.mark.asyncio
    async def test_rejected_decision_sets_denied(self):
        from orchestrator.nodes.supervisor_review import supervisor_review_node

        state = {
            "order_id":       ORDER_ID,
            "raw_event":      RAW_ORDER,
            "human_decision": "REJECTED",
        }
        config = make_config({})

        result = await supervisor_review_node(state, config)

        assert result["status"] == "DENIED"
        assert result["requires_human"] is False

    @pytest.mark.asyncio
    async def test_overridden_passes_through_override(self):
        from orchestrator.nodes.supervisor_review import supervisor_review_node

        state = {
            "order_id":       ORDER_ID,
            "raw_event":      RAW_ORDER,
            "human_decision": "OVERRIDDEN",
            "human_override": {"supervisor_npi": "9999999999"},
        }
        config = make_config({})

        result = await supervisor_review_node(state, config)

        assert result["status"] == "PROCESSING"
        assert result["human_override"]["supervisor_npi"] == "9999999999"


# ===========================================================================
# eligibility_node tests
# ===========================================================================

class TestEligibilityNode:

    ELIGIBLE_RESULT = {
        "eligible": True,
        "formulary": {"on_formulary": True, "pa_required": False, "tier": 2},
        "dur_alerts": [],
        "response_code": "1",
        "reject_codes": [],
    }

    @pytest.mark.asyncio
    async def test_eligible_no_pa(self):
        from orchestrator.nodes.eligibility import eligibility_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   PATIENT_RECORD,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "eligibility": MockMcpClient({"eligibility_check": self.ELIGIBLE_RESULT}),
        })

        result = await eligibility_node(state, config)

        assert result["eligibility"]["eligible"] is True
        assert result["requires_pa"] is False
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_pa_required_when_not_on_formulary(self):
        from orchestrator.nodes.eligibility import eligibility_node

        pa_result = {
            **self.ELIGIBLE_RESULT,
            "formulary": {"on_formulary": False, "pa_required": True, "tier": 5},
        }
        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   PATIENT_RECORD,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "eligibility": MockMcpClient({"eligibility_check": pa_result}),
        })

        result = await eligibility_node(state, config)

        assert result["requires_pa"] is True
        assert any(f["flag"] == "PA_REQUIRED" for f in result["sop_flags"])

    @pytest.mark.asyncio
    async def test_ineligible_patient_sets_denied(self):
        from orchestrator.nodes.eligibility import eligibility_node

        ineligible = {
            "eligible":     False,
            "reject_codes": ["70", "75"],
            "formulary":    {},
            "dur_alerts":   [],
        }
        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   PATIENT_RECORD,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "eligibility": MockMcpClient({"eligibility_check": ineligible}),
        })

        result = await eligibility_node(state, config)

        assert result["status"] == "DENIED"
        assert any("not eligible" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_contraindicated_dur_hard_stop(self):
        from orchestrator.nodes.eligibility import eligibility_node

        contra = {
            **self.ELIGIBLE_RESULT,
            "dur_alerts": [
                {"severity": "CONTRAINDICATED", "description": "Opioid + benzo contraindicated"}
            ],
        }
        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   PATIENT_RECORD,
            "drug":      DRUG_RECORD_CII,
        }
        config = make_config({
            "eligibility": MockMcpClient({"eligibility_check": contra}),
        })

        result = await eligibility_node(state, config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])
        assert any(f["flag"] == "DUR_CONTRAINDICATED" for f in result["sop_flags"])

    @pytest.mark.asyncio
    async def test_missing_insurance_returns_error(self):
        from orchestrator.nodes.eligibility import eligibility_node

        patient_no_ins = {**PATIENT_RECORD, "insurance": {}}
        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "patient":   patient_no_ins,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "eligibility": MockMcpClient({}),
        })

        result = await eligibility_node(state, config)

        assert result["eligibility"] is None
        assert any("bin" in e for e in result["errors"])


# ===========================================================================
# prior_auth_node tests
# ===========================================================================

class TestPriorAuthNode:

    PA_APPROVED = {
        "id":     "pa_abc123",
        "status": "APPROVED",
        "payer_id": "CVS01",
    }
    PA_DENIED = {
        "id":     "pa_def456",
        "status": "DENIED",
        "payer_id": "ESI01",
    }
    PA_PENDING = {
        "id":     "pa_ghi789",
        "status": "PENDING",
        "payer_id": "CVS01",
    }

    @pytest.mark.asyncio
    async def test_submit_and_approved(self):
        from orchestrator.nodes.prior_auth import prior_auth_node

        state = {
            "order_id":   ORDER_ID,
            "raw_event":  RAW_ORDER,
            "patient":    PATIENT_RECORD,
            "drug":       DRUG_RECORD,
            "eligibility": {"eligible": True},
        }
        config = make_config({
            "prior_auth": MockMcpClient({
                "prior_auth_get_by_order": {},   # no existing PA
                "prior_auth_submit":       self.PA_APPROVED,
            }),
        })

        result = await prior_auth_node(state, config)

        assert result["prior_auth"]["status"] == "APPROVED"
        assert result["status"] == "PROCESSING"

    @pytest.mark.asyncio
    async def test_submit_denied_sets_denied_status(self):
        from orchestrator.nodes.prior_auth import prior_auth_node

        state = {
            "order_id":   ORDER_ID,
            "raw_event":  RAW_ORDER,
            "patient":    PATIENT_RECORD,
            "drug":       DRUG_RECORD_CII,
            "eligibility": {"eligible": True},
        }
        config = make_config({
            "prior_auth": MockMcpClient({
                "prior_auth_get_by_order": {},
                "prior_auth_submit":       self.PA_DENIED,
            }),
        })

        result = await prior_auth_node(state, config)

        assert result["status"] == "DENIED"
        assert any("denied" in e for e in result["errors"])

    @pytest.mark.asyncio
    async def test_existing_pa_status_check(self):
        from orchestrator.nodes.prior_auth import prior_auth_node

        state = {
            "order_id":   ORDER_ID,
            "raw_event":  RAW_ORDER,
            "patient":    PATIENT_RECORD,
            "drug":       DRUG_RECORD,
            "eligibility": {},
        }
        config = make_config({
            "prior_auth": MockMcpClient({
                "prior_auth_get_by_order": {"id": "pa_abc123", "status": "PENDING"},
                "prior_auth_status":       {"status": "APPROVED", "sla_breached": False},
            }),
        })

        result = await prior_auth_node(state, config)

        assert result["prior_auth"]["status"] == "APPROVED"

    @pytest.mark.asyncio
    async def test_sla_breach_adds_flag(self):
        from orchestrator.nodes.prior_auth import prior_auth_node

        state = {
            "order_id":   ORDER_ID,
            "raw_event":  RAW_ORDER,
            "patient":    PATIENT_RECORD,
            "drug":       DRUG_RECORD,
            "eligibility": {},
        }
        config = make_config({
            "prior_auth": MockMcpClient({
                "prior_auth_get_by_order": {"id": "pa_abc123", "status": "PENDING"},
                "prior_auth_status": {
                    "status":       "PENDING",
                    "sla_breached": True,
                    "sla_deadline": "2026-04-01T00:00:00",
                },
            }),
        })

        result = await prior_auth_node(state, config)

        assert any(f["flag"] == "PA_SLA_BREACHED" for f in result["sop_flags"])
        assert any("SLA breached" in e for e in result["errors"])


# ===========================================================================
# pharmacy_node tests
# ===========================================================================

class TestPharmacyNode:

    @pytest.mark.asyncio
    async def test_capable_pharmacy_approves_order(self):
        from orchestrator.nodes.pharmacy import pharmacy_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "pharmacy": MockMcpClient({
                "pharmacy_lookup_ncpdp":     PHARMACY_RECORD,
                "pharmacy_capability_check": {
                    "capable": True,
                    "missing_capabilities": [],
                },
            }),
            "orders": MockMcpClient({
                "order_update_status": {"status": "APPROVED"},
            }),
        })

        result = await pharmacy_node(state, config)

        assert result["status"] == "APPROVED"
        assert result["errors"] == []

    @pytest.mark.asyncio
    async def test_incapable_pharmacy_hard_stop(self):
        from orchestrator.nodes.pharmacy import pharmacy_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "drug":      DRUG_RECORD_CII,
        }
        config = make_config({
            "pharmacy": MockMcpClient({
                "pharmacy_lookup_ncpdp": PHARMACY_RECORD,
                "pharmacy_capability_check": {
                    "capable": False,
                    "missing_capabilities": ["cii_dispensing"],
                },
            }),
            "orders": MockMcpClient({"order_update_status": {}}),
        })

        result = await pharmacy_node(state, config)

        assert result["status"] == "DENIED"
        assert any("HARD STOP" in e for e in result["errors"])
        assert any(f["flag"] == "PHARMACY_INCAPABLE" for f in result["sop_flags"])

    @pytest.mark.asyncio
    async def test_pharmacy_not_found_sets_denied(self):
        from orchestrator.nodes.pharmacy import pharmacy_node

        state = {
            "order_id":  ORDER_ID,
            "raw_event": RAW_ORDER,
            "drug":      DRUG_RECORD,
        }
        config = make_config({
            "pharmacy": MockMcpClient({
                "pharmacy_lookup_ncpdp": {},  # not found
            }),
            "orders": MockMcpClient({}),
        })

        result = await pharmacy_node(state, config)

        assert result["status"] == "DENIED"
        assert result["pharmacy"] is None


# ===========================================================================
# MockMcpClient tests
# ===========================================================================

class TestMockMcpClient:

    @pytest.mark.asyncio
    async def test_static_response(self):
        from shared.mcp_client import MockMcpClient

        mock = MockMcpClient({"my_tool": {"key": "value"}})
        result = await mock.call_tool("my_tool", {})
        assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_callable_response(self):
        from shared.mcp_client import MockMcpClient

        mock = MockMcpClient({
            "lookup": lambda args: {"found": args["id"]}
        })
        result = await mock.call_tool("lookup", {"id": "abc"})
        assert result == {"found": "abc"}

    @pytest.mark.asyncio
    async def test_missing_tool_returns_empty(self):
        from shared.mcp_client import MockMcpClient

        mock = MockMcpClient({})
        result = await mock.call_tool("nonexistent", {})
        assert result == {}

    @pytest.mark.asyncio
    async def test_assert_called(self):
        from shared.mcp_client import MockMcpClient

        mock = MockMcpClient({"tool_a": {}})
        await mock.call_tool("tool_a", {})
        mock.assert_called("tool_a")

        with pytest.raises(AssertionError):
            mock.assert_called("tool_b")

    @pytest.mark.asyncio
    async def test_call_count(self):
        from shared.mcp_client import MockMcpClient

        mock = MockMcpClient({"t": {}})
        await mock.call_tool("t", {})
        await mock.call_tool("t", {})
        assert mock.call_count("t") == 2
