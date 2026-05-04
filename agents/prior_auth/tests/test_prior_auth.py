"""
Prior Auth domain agent tests.

Coverage:
  - submit_prior_auth: CVS commercial (auto-approve non-CS), pending CII, gold card
  - idempotent submit (already exists)
  - check_pa_status: pending, approved
  - process_pa_decision: approved with ICD-10, denied (ESI CII), denied (no diagnosis)
  - get_pa_for_order: found, not found

Run:
    pytest agents/prior_auth/tests/ -v
"""

from __future__ import annotations
import os, sys
from pathlib import Path
import pytest
from cryptography.fernet import Fernet
from mongomock_motor import AsyncMongoMockClient

_TEST_KEY = Fernet.generate_key().decode()
os.environ["PHI_ENCRYPTION_KEY"] = _TEST_KEY
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "schemas"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

ORDER_ID = "507f1f77bcf86cd799439060"
PATIENT_ID = "507f1f77bcf86cd799439001"

BASE = dict(
    order_id=ORDER_ID,
    patient_id=PATIENT_ID,
    prescriber_npi="1234567890",
    drug_ndc="00093416201",
    drug_rxcui="723",
    payer_id="CVS01",
    payer_name="CVS Caremark",
    bin="610415",
    drug_schedule="NON_CS",
    patient_state="FL",
    urgency="STANDARD",
    diagnosis_codes=["J06.9"],
)


@pytest.fixture(autouse=True)
async def mock_db(monkeypatch):
    import shared.db as db_module
    from beanie import init_beanie
    from canonical_schemas import (
        AuditLog, Drug, EligibilityCheck, Order, Patient,
        Pharmacy, Prescriber, PriorAuth, Provider, SigRecord, StateSopModule,
    )
    db_module._client = None
    db_module._db = None
    client = AsyncMongoMockClient()
    mock_database = client["erx_test"]
    original_list = mock_database.list_collection_names

    async def _compat(*args, **kwargs):
        kwargs.pop("authorizedCollections", None)
        kwargs.pop("nameOnly", None)
        return await original_list(*args, **kwargs)

    monkeypatch.setattr(mock_database, "list_collection_names", _compat)
    monkeypatch.setattr(db_module, "_client", client)
    monkeypatch.setattr(db_module, "_db", mock_database)
    await init_beanie(database=mock_database, document_models=[
        Patient, Provider, Prescriber, Drug, SigRecord, Order,
        Pharmacy, EligibilityCheck, PriorAuth, StateSopModule, AuditLog,
    ])
    yield mock_database
    db_module._client = None
    db_module._db = None


@pytest.mark.asyncio
async def test_health():
    from agents.prior_auth.server import health
    result = await health()
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_submit_auto_approved_non_cs():
    """CVS01 auto-approves non-controlled with diagnosis codes."""
    from agents.prior_auth.service import submit_prior_auth
    result = await submit_prior_auth(**BASE)
    assert result["auto_approved"] is True
    assert result["status"] == "APPROVED"
    assert result["already_exists"] is False
    assert result["pa_id"] is not None


@pytest.mark.asyncio
async def test_submit_pending_cii():
    """CII orders are not auto-approved -- require manual payer review."""
    from agents.prior_auth.service import submit_prior_auth
    result = await submit_prior_auth(**dict(BASE, drug_schedule="CII"))
    assert result["auto_approved"] is False
    assert result["status"] == "PENDING"
    assert result["sla_deadline"] is not None


@pytest.mark.asyncio
async def test_submit_idempotent():
    """Second submit for same order returns existing PA."""
    from agents.prior_auth.service import submit_prior_auth
    first = await submit_prior_auth(**BASE)
    second = await submit_prior_auth(**BASE)
    assert second["already_exists"] is True
    assert second["pa_id"] == first["pa_id"]


@pytest.mark.asyncio
async def test_submit_gold_card_tx():
    """CVS01 gold cards TX -- auto-approve even CII in TX."""
    from agents.prior_auth.service import submit_prior_auth
    result = await submit_prior_auth(**dict(BASE, patient_state="TX", drug_schedule="CII"))
    assert result["gold_card_eligible"] is True
    assert result["status"] == "APPROVED"


@pytest.mark.asyncio
async def test_check_status_found():
    from agents.prior_auth.service import submit_prior_auth, check_pa_status
    submitted = await submit_prior_auth(**BASE)
    status = await check_pa_status(submitted["pa_id"])
    assert status["status"] in ("APPROVED", "PENDING")
    assert status["payer_id"] == "CVS01"


@pytest.mark.asyncio
async def test_check_status_not_found():
    from agents.prior_auth.service import check_pa_status
    with pytest.raises(ValueError, match="not found"):
        await check_pa_status("507f1f77bcf86cd799439999")


@pytest.mark.asyncio
async def test_decision_approved():
    from agents.prior_auth.service import submit_prior_auth, process_pa_decision
    # CII -> PENDING (CVS01 doesn't auto-approve CII)
    submitted = await submit_prior_auth(**dict(BASE, drug_schedule="CII"))
    assert submitted["status"] == "PENDING"

    decision = await process_pa_decision(submitted["pa_id"], "CII", diagnosis_codes=["G89.29"])
    assert decision["status"] == "APPROVED"
    assert decision["approval_reference"] is not None
    assert decision["already_decided"] is False


@pytest.mark.asyncio
async def test_decision_denied_esi_cii():
    """ESI01 always denies CII (step therapy required)."""
    from agents.prior_auth.service import submit_prior_auth, process_pa_decision
    submitted = await submit_prior_auth(
        **dict(BASE, payer_id="ESI01", payer_name="Express Scripts Medicare",
               bin="004336", drug_schedule="CII")
    )
    decision = await process_pa_decision(submitted["pa_id"], "CII", diagnosis_codes=["G89.29"])
    assert decision["status"] == "DENIED"
    assert decision["denial_code"] == "STP"


@pytest.mark.asyncio
async def test_decision_denied_no_diagnosis():
    """No diagnosis codes -> denied (insufficient documentation)."""
    from agents.prior_auth.service import submit_prior_auth, process_pa_decision
    submitted = await submit_prior_auth(**dict(BASE, drug_schedule="CII", diagnosis_codes=[]))
    if submitted["status"] == "PENDING":
        decision = await process_pa_decision(submitted["pa_id"], "CII", diagnosis_codes=[])
        assert decision["status"] == "DENIED"


@pytest.mark.asyncio
async def test_decision_idempotent():
    from agents.prior_auth.service import submit_prior_auth, process_pa_decision
    submitted = await submit_prior_auth(**BASE)
    if submitted["status"] == "APPROVED":
        decision = await process_pa_decision(submitted["pa_id"], "NON_CS")
        assert decision["already_decided"] is True


@pytest.mark.asyncio
async def test_get_pa_by_order():
    from agents.prior_auth.service import submit_prior_auth, get_pa_for_order
    await submit_prior_auth(**BASE)
    result = await get_pa_for_order(ORDER_ID)
    assert result is not None
    assert result["order_id"] == ORDER_ID


@pytest.mark.asyncio
async def test_get_pa_not_found():
    from agents.prior_auth.service import get_pa_for_order
    result = await get_pa_for_order("507f1f77bcf86cd799439999")
    assert result is None
