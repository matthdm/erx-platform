"""
Eligibility domain agent tests.

Coverage:
  - check_eligibility: eligible (CVS commercial), ineligible (BIN 999999), Medicare Part D
  - cache hit (second call without force_refresh)
  - prior_auth_required flag for CII + commercial
  - get_cached_check: found, not found

Run:
    pytest agents/eligibility/tests/ -v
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
    drug_ndc="00093416201",
    drug_rxcui="723",
    drug_schedule="NON_CS",
    bin="610415",
    member_id="CVSMEMBER001",
    payer_id="CVS01",
    payer_name="CVS Caremark",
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
    from agents.eligibility.server import health
    result = await health()
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_check_eligible_commercial():
    from agents.eligibility.service import check_eligibility
    result = await check_eligibility(**BASE)
    assert result["eligible"] is True
    assert result["coverage_type"] == "COMMERCIAL"
    assert result["formulary"]["covered"] is True
    assert result["formulary"]["tier"] == "1"
    assert result["cached"] is False


@pytest.mark.asyncio
async def test_check_ineligible():
    from agents.eligibility.service import check_eligibility
    result = await check_eligibility(**dict(BASE, bin="999999", payer_id="UNK99", payer_name="Unknown"))
    assert result["eligible"] is False
    assert result["formulary"] is None
    assert "60" in result["reject_codes"]


@pytest.mark.asyncio
async def test_check_medicare_part_d():
    from agents.eligibility.service import check_eligibility
    result = await check_eligibility(**dict(BASE, bin="004336", payer_id="ESI01", payer_name="Express Scripts Medicare"))
    assert result["coverage_type"] == "MEDICARE_PART_D"
    assert result["lis_level"] == "2"


@pytest.mark.asyncio
async def test_cii_requires_pa():
    from agents.eligibility.service import check_eligibility
    result = await check_eligibility(**dict(BASE, drug_schedule="CII"))
    assert result["formulary"]["prior_auth_required"] is True


@pytest.mark.asyncio
async def test_cache_hit():
    from agents.eligibility.service import check_eligibility
    first = await check_eligibility(**BASE)
    assert first["cached"] is False

    second = await check_eligibility(**BASE)
    assert second["cached"] is True


@pytest.mark.asyncio
async def test_force_refresh_bypasses_cache():
    from agents.eligibility.service import check_eligibility
    await check_eligibility(**BASE)
    result = await check_eligibility(**dict(BASE, force_refresh=True))
    assert result["cached"] is False


@pytest.mark.asyncio
async def test_get_cached_found():
    from agents.eligibility.service import check_eligibility, get_cached_check
    await check_eligibility(**BASE)
    result = await get_cached_check(ORDER_ID)
    assert result is not None
    assert result["order_id"] == ORDER_ID
    assert result["expired"] is False


@pytest.mark.asyncio
async def test_get_cached_not_found():
    from agents.eligibility.service import get_cached_check
    result = await get_cached_check("507f1f77bcf86cd799439999")
    assert result is None
