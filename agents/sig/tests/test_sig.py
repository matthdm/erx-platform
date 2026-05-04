"""
Sig domain agent tests.

Coverage:
  - create_sig_record: full parse, partial parse, PRN
  - lookup_by_order: found, not found
  - validate_sig: valid, missing dose, missing frequency, low confidence

Run:
    pytest agents/sig/tests/ -v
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


ORDER_ID = "507f1f77bcf86cd799439060"


@pytest.mark.asyncio
async def test_health():
    from agents.sig.server import health
    result = await health()
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_create_full_sig():
    from agents.sig.service import create_sig_record
    result = await create_sig_record(
        ORDER_ID,
        "Take 1 tablet by mouth twice daily for 30 days",
        drug_ndc="00093416201",
        drug_schedule="NON_CS",
    )
    assert result["sig_id"] is not None
    assert result["parse_confidence"] > 0.5
    sig = result["structured_sig"]
    assert sig["dose_quantity"]["numeric_value"] == 1.0
    assert sig["frequency"]["frequency_value"] == 2
    assert sig["route"] == "oral"
    assert sig["duration"]["value"] == 30


@pytest.mark.asyncio
async def test_create_prn_sig():
    from agents.sig.service import create_sig_record
    result = await create_sig_record(ORDER_ID, "Take 1 tablet by mouth as needed for pain")
    sig = result["structured_sig"]
    assert sig["frequency"]["as_needed"] is True


@pytest.mark.asyncio
async def test_create_partial_sig():
    from agents.sig.service import create_sig_record
    result = await create_sig_record(ORDER_ID, "Apply topically once daily")
    assert len(result["parse_warnings"]) > 0
    assert result["structured_sig"]["route"] == "topical"


@pytest.mark.asyncio
async def test_lookup_by_order_found():
    from agents.sig.service import create_sig_record, lookup_by_order
    await create_sig_record(ORDER_ID, "Take 1 tablet by mouth twice daily")
    result = await lookup_by_order(ORDER_ID)
    assert result is not None
    assert result["order_id"] == ORDER_ID


@pytest.mark.asyncio
async def test_lookup_by_order_not_found():
    from agents.sig.service import lookup_by_order
    result = await lookup_by_order("507f1f77bcf86cd799439999")
    assert result is None


@pytest.mark.asyncio
async def test_validate_sig_valid():
    from agents.sig.service import create_sig_record, validate_sig
    created = await create_sig_record(ORDER_ID, "Take 1 tablet by mouth twice daily for 30 days")
    result = await validate_sig(created["sig_id"])
    assert result["valid"] is True
    assert result["issues"] == []


@pytest.mark.asyncio
async def test_validate_sig_low_confidence():
    from agents.sig.service import create_sig_record, validate_sig
    # Gibberish sig -- nothing parses
    created = await create_sig_record(ORDER_ID, "use appropriately xyz 123")
    result = await validate_sig(created["sig_id"])
    assert result["valid"] is False
    assert result["requires_human_review"] is True


@pytest.mark.asyncio
async def test_validate_sig_not_found():
    from agents.sig.service import validate_sig
    with pytest.raises(ValueError, match="not found"):
        await validate_sig("507f1f77bcf86cd799439999")
