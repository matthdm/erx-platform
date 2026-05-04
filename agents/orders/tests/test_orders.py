"""
Orders domain agent tests.

Coverage:
  - create_order: success, missing required field
  - lookup_order: found, not found, invalid id
  - lookup_by_message_id: found, not found
  - update_status: valid transition, invalid status
  - get_orders_by_patient: results, status filter
  - validate_refills: CII=0, CIII=5, NON_CS=11, over limit

Run:
    pytest agents/orders/tests/ -v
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


BASE_PAYLOAD = {
    "patient_id": "507f1f77bcf86cd799439001",
    "prescriber_npi": "1234567890",
    "drug_ndc": "00093416201",
    "sig_text": "Take 1 capsule by mouth twice daily",
    "quantity": 60,
    "quantity_unit": "EA",
    "days_supply": 30,
    "patient_state": "FL",
    "prescriber_state": "FL",
}


@pytest.mark.asyncio
async def test_health():
    from agents.orders.server import health
    result = await health()
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_create_order():
    from agents.orders.service import create_order, lookup_order
    result = await create_order(BASE_PAYLOAD)
    assert result["created"] is True
    order_id = result["order_id"]

    fetched = await lookup_order(order_id)
    assert fetched["patient_id"] == BASE_PAYLOAD["patient_id"]
    assert fetched["status"] == "RECEIVED"
    assert len(fetched["status_history"]) == 1


@pytest.mark.asyncio
async def test_create_order_missing_field():
    from agents.orders.service import create_order
    bad = dict(BASE_PAYLOAD)
    del bad["drug_ndc"]
    with pytest.raises(ValueError, match="Missing required"):
        await create_order(bad)


@pytest.mark.asyncio
async def test_lookup_not_found():
    from agents.orders.service import lookup_order
    with pytest.raises(ValueError, match="not found"):
        await lookup_order("507f1f77bcf86cd799439999")


@pytest.mark.asyncio
async def test_lookup_invalid_id():
    from agents.orders.service import lookup_order
    with pytest.raises(ValueError, match="Invalid order_id"):
        await lookup_order("bad-id")


@pytest.mark.asyncio
async def test_lookup_message_id():
    from agents.orders.service import create_order, lookup_by_message_id
    payload = dict(BASE_PAYLOAD, message_id="TEST-MSG-001")
    await create_order(payload)
    result = await lookup_by_message_id("TEST-MSG-001")
    assert result is not None
    assert result["message_id"] == "TEST-MSG-001"


@pytest.mark.asyncio
async def test_lookup_message_id_not_found():
    from agents.orders.service import lookup_by_message_id
    result = await lookup_by_message_id("NO-SUCH-MSG")
    assert result is None


@pytest.mark.asyncio
async def test_update_status():
    from agents.orders.service import create_order, update_status, lookup_order
    created = await create_order(BASE_PAYLOAD)
    oid = created["order_id"]
    result = await update_status(oid, "VALIDATING", agent="mcp-orchestrator")
    assert result["updated"] is True
    order = await lookup_order(oid)
    assert order["status"] == "VALIDATING"
    assert len(order["status_history"]) == 2


@pytest.mark.asyncio
async def test_update_status_invalid():
    from agents.orders.service import create_order, update_status
    created = await create_order(BASE_PAYLOAD)
    with pytest.raises(ValueError, match="Invalid order status"):
        await update_status(created["order_id"], "BOGUS_STATUS", agent="test")


@pytest.mark.asyncio
async def test_get_orders_by_patient():
    from agents.orders.service import create_order, get_orders_by_patient
    await create_order(BASE_PAYLOAD)
    await create_order(dict(BASE_PAYLOAD, message_id="MSG-2"))
    results = await get_orders_by_patient("507f1f77bcf86cd799439001")
    assert len(results) == 2


@pytest.mark.asyncio
async def test_get_orders_status_filter():
    from agents.orders.service import create_order, update_status, get_orders_by_patient
    r1 = await create_order(BASE_PAYLOAD)
    r2 = await create_order(dict(BASE_PAYLOAD, message_id="MSG-2"))
    await update_status(r1["order_id"], "APPROVED", agent="test")
    received = await get_orders_by_patient("507f1f77bcf86cd799439001", status="RECEIVED")
    assert len(received) == 1
    assert received[0]["status"] == "RECEIVED"


@pytest.mark.asyncio
async def test_validate_refills_cii():
    from agents.orders.service import validate_refills, create_order
    r = await create_order(BASE_PAYLOAD)
    result = await validate_refills(r["order_id"], "CII", 0)
    assert result["compliant"] is True

    result = await validate_refills(r["order_id"], "CII", 1)
    assert result["compliant"] is False
    assert result["hard_stop"] is True


@pytest.mark.asyncio
async def test_validate_refills_ciii():
    from agents.orders.service import validate_refills, create_order
    r = await create_order(BASE_PAYLOAD)
    result = await validate_refills(r["order_id"], "CIII", 5)
    assert result["compliant"] is True

    result = await validate_refills(r["order_id"], "CIII", 6)
    assert result["compliant"] is False


@pytest.mark.asyncio
async def test_validate_refills_non_cs():
    from agents.orders.service import validate_refills, create_order
    r = await create_order(BASE_PAYLOAD)
    result = await validate_refills(r["order_id"], "NON_CS", 11)
    assert result["compliant"] is True
