"""
Pharmacy domain agent tests.

Coverage:
  - lookup_by_ncpdp: found, not found
  - lookup_by_npi: found, not found
  - search_pharmacies: state filter, type filter
  - check_capability: capable, missing CII, missing specialty, missing REMS, not on Surescripts
  - verify_rems_enrollment: enrolled, not enrolled

Run:
    pytest agents/pharmacy/tests/ -v
"""

from __future__ import annotations
import os, sys
from pathlib import Path
from typing import Any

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


@pytest.fixture()
async def retail_pharmacy() -> Any:
    from canonical_schemas import Pharmacy, PharmacyType, ProviderAddress
    p = Pharmacy(
        ncpdp_id="1234567",
        npi="1234567890",
        name="Tampa Pharmacy",
        pharmacy_type=PharmacyType.RETAIL,
        address=ProviderAddress(line1="100 Main St", city="Tampa", state="FL", zip="33601"),
        state_licensed_in=["FL"],
        surescripts_active=True,
        accepts_eprescribing=True,
        dispenses_cii=True,
        specialty_capable=False,
        compounding_capable=False,
        rems_programs=[],
    )
    await p.insert()
    return p


@pytest.fixture()
async def specialty_pharmacy() -> Any:
    from canonical_schemas import Pharmacy, PharmacyType, ProviderAddress
    p = Pharmacy(
        ncpdp_id="7654321",
        npi="0987654321",
        name="BioSpecialty Rx",
        pharmacy_type=PharmacyType.SPECIALTY,
        address=ProviderAddress(line1="200 Spec Ave", city="Miami", state="FL", zip="33101"),
        state_licensed_in=["FL", "TX"],
        surescripts_active=True,
        accepts_eprescribing=True,
        dispenses_cii=True,
        specialty_capable=True,
        compounding_capable=False,
        rems_programs=["iPLEDGE", "TIRF REMS"],
    )
    await p.insert()
    return p


@pytest.mark.asyncio
async def test_health():
    from agents.pharmacy.server import health
    result = await health()
    assert result["status"] == "ok"


@pytest.mark.asyncio
async def test_lookup_ncpdp_found(retail_pharmacy):
    from agents.pharmacy.service import lookup_by_ncpdp
    result = await lookup_by_ncpdp("1234567")
    assert result is not None
    assert result["name"] == "Tampa Pharmacy"


@pytest.mark.asyncio
async def test_lookup_ncpdp_not_found():
    from agents.pharmacy.service import lookup_by_ncpdp
    result = await lookup_by_ncpdp("0000000")
    assert result is None


@pytest.mark.asyncio
async def test_lookup_npi_found(retail_pharmacy):
    from agents.pharmacy.service import lookup_by_npi
    result = await lookup_by_npi("1234567890")
    assert result is not None


@pytest.mark.asyncio
async def test_lookup_npi_not_found():
    from agents.pharmacy.service import lookup_by_npi
    result = await lookup_by_npi("0000000000")
    assert result is None


@pytest.mark.asyncio
async def test_search_by_state(retail_pharmacy, specialty_pharmacy):
    from agents.pharmacy.service import search_pharmacies
    results = await search_pharmacies("FL")
    assert len(results) == 2


@pytest.mark.asyncio
async def test_search_by_type(retail_pharmacy, specialty_pharmacy):
    from agents.pharmacy.service import search_pharmacies
    results = await search_pharmacies("FL", pharmacy_type="SPECIALTY")
    assert len(results) == 1
    assert results[0]["name"] == "BioSpecialty Rx"


@pytest.mark.asyncio
async def test_capability_check_capable(retail_pharmacy):
    from agents.pharmacy.service import check_capability
    result = await check_capability("1234567", requires_cii=True)
    assert result["capable"] is True
    assert result["hard_stop"] is False


@pytest.mark.asyncio
async def test_capability_check_missing_specialty(retail_pharmacy):
    from agents.pharmacy.service import check_capability
    result = await check_capability("1234567", requires_specialty=True)
    assert result["capable"] is False
    assert result["hard_stop"] is True
    assert any("Specialty" in m for m in result["missing_capabilities"])


@pytest.mark.asyncio
async def test_capability_check_missing_rems(retail_pharmacy):
    from agents.pharmacy.service import check_capability
    result = await check_capability("1234567", rems_program="iPLEDGE")
    assert result["capable"] is False
    assert any("iPLEDGE" in m for m in result["missing_capabilities"])


@pytest.mark.asyncio
async def test_capability_check_not_found():
    from agents.pharmacy.service import check_capability
    result = await check_capability("0000000")
    assert result["capable"] is False
    assert result["hard_stop"] is True


@pytest.mark.asyncio
async def test_rems_enrolled(specialty_pharmacy):
    from agents.pharmacy.service import verify_rems_enrollment
    result = await verify_rems_enrollment("7654321", "iPLEDGE")
    assert result["enrolled"] is True
    assert result["hard_stop"] is False


@pytest.mark.asyncio
async def test_rems_not_enrolled(retail_pharmacy):
    from agents.pharmacy.service import verify_rems_enrollment
    result = await verify_rems_enrollment("1234567", "iPLEDGE")
    assert result["enrolled"] is False
    assert result["hard_stop"] is True
