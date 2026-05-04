"""
Provider domain agent tests.

Coverage:
  - provider_lookup: found, not found, invalid id
  - provider_lookup_npi: found, not found
  - search_by_org_name: match, no match, state filter
  - search_by_taxonomy: match, state filter
  - check_oig_status: clear, excluded
  - get_org_affiliations: has affiliations, not found
  - health check

Run:
    pytest agents/provider/tests/ -v
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest
from cryptography.fernet import Fernet
from mongomock_motor import AsyncMongoMockClient

_TEST_KEY = Fernet.generate_key().decode()
os.environ["PHI_ENCRYPTION_KEY"] = _TEST_KEY

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "schemas"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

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

    await init_beanie(
        database=mock_database,
        document_models=[
            Patient, Provider, Prescriber, Drug, SigRecord, Order,
            Pharmacy, EligibilityCheck, PriorAuth, StateSopModule, AuditLog,
        ],
    )
    yield mock_database

    db_module._client = None
    db_module._db = None


@pytest.fixture()
async def sample_org() -> Any:
    from canonical_schemas import (
        NPIType, OIGStatus, Provider, ProviderAddress, ProviderAffiliation,
    )
    provider = Provider(
        npi="1234567890",
        npi_type=NPIType.TYPE_2,
        taxonomy_code="261QP2300X",
        taxonomy_desc="Primary Care",
        org_name="General Health Partners",
        addresses=[
            ProviderAddress(
                line1="100 Medical Blvd",
                city="Tampa",
                state="FL",
                zip="33601",
                address_type="practice",
            )
        ],
        oig_status=OIGStatus.CLEAR,
        practice_states=["FL", "GA"],
    )
    await provider.insert()
    return provider


@pytest.fixture()
async def excluded_provider() -> Any:
    from canonical_schemas import NPIType, OIGStatus, Provider, ProviderAddress
    provider = Provider(
        npi="9876543210",
        npi_type=NPIType.TYPE_1,
        taxonomy_code="207Q00000X",
        taxonomy_desc="Family Medicine",
        org_name=None,
        addresses=[
            ProviderAddress(
                line1="999 Bad St",
                city="Miami",
                state="FL",
                zip="33101",
                address_type="practice",
            )
        ],
        oig_status=OIGStatus.EXCLUDED,
        practice_states=["FL"],
    )
    await provider.insert()
    return provider


@pytest.fixture()
async def provider_with_affiliation() -> Any:
    from canonical_schemas import (
        NPIType, OIGStatus, Provider, ProviderAddress, ProviderAffiliation,
    )
    provider = Provider(
        npi="1111111111",
        npi_type=NPIType.TYPE_1,
        taxonomy_code="207Q00000X",
        addresses=[
            ProviderAddress(line1="1 Dr Ave", city="Orlando", state="FL", zip="32801")
        ],
        affiliations=[
            ProviderAffiliation(
                org_npi="2222222222",
                org_name="Big Health System",
                role="employee",
                active=True,
            )
        ],
        oig_status=OIGStatus.CLEAR,
        practice_states=["FL"],
    )
    await provider.insert()
    return provider


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_health():
    from agents.provider.server import health
    result = await health()
    assert result["status"] == "ok"
    assert result["service"] == "mcp-provider"


# ---------------------------------------------------------------------------
# provider_lookup
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lookup_found(sample_org):
    from agents.provider.service import lookup_by_id
    result = await lookup_by_id(str(sample_org.id))
    assert result["npi"] == "1234567890"
    assert result["org_name"] == "General Health Partners"


@pytest.mark.asyncio
async def test_lookup_not_found():
    from agents.provider.service import lookup_by_id
    with pytest.raises(ValueError, match="not found"):
        await lookup_by_id("507f1f77bcf86cd799439999")


@pytest.mark.asyncio
async def test_lookup_invalid_id():
    from agents.provider.service import lookup_by_id
    with pytest.raises(ValueError, match="Invalid provider_id"):
        await lookup_by_id("not-an-objectid")


# ---------------------------------------------------------------------------
# provider_lookup_npi
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lookup_npi_found(sample_org):
    from agents.provider.service import lookup_by_npi
    result = await lookup_by_npi("1234567890")
    assert result is not None
    assert result["org_name"] == "General Health Partners"


@pytest.mark.asyncio
async def test_lookup_npi_not_found():
    from agents.provider.service import lookup_by_npi
    result = await lookup_by_npi("0000000000")
    assert result is None


# ---------------------------------------------------------------------------
# search_by_org_name
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_org_found(sample_org):
    from agents.provider.service import search_by_org_name
    results = await search_by_org_name("General Health")
    assert len(results) == 1
    assert results[0]["npi"] == "1234567890"


@pytest.mark.asyncio
async def test_search_org_no_match():
    from agents.provider.service import search_by_org_name
    results = await search_by_org_name("Nonexistent Clinic")
    assert results == []


@pytest.mark.asyncio
async def test_search_org_state_filter(sample_org):
    from agents.provider.service import search_by_org_name
    fl_results = await search_by_org_name("General Health", state="FL")
    assert len(fl_results) == 1

    tx_results = await search_by_org_name("General Health", state="TX")
    assert len(tx_results) == 0


# ---------------------------------------------------------------------------
# search_by_taxonomy
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_taxonomy_found(sample_org):
    from agents.provider.service import search_by_taxonomy
    results = await search_by_taxonomy("261QP2300X")
    assert len(results) == 1


@pytest.mark.asyncio
async def test_search_taxonomy_state_filter(sample_org):
    from agents.provider.service import search_by_taxonomy
    ga_results = await search_by_taxonomy("261QP2300X", state="GA")
    assert len(ga_results) == 1

    ny_results = await search_by_taxonomy("261QP2300X", state="NY")
    assert len(ny_results) == 0


# ---------------------------------------------------------------------------
# check_oig_status
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_oig_clear(sample_org):
    from agents.provider.service import check_oig_status
    result = await check_oig_status("1234567890")
    assert result["excluded"] is False
    assert result["hard_stop"] is False
    assert result["oig_status"] == "CLEAR"


@pytest.mark.asyncio
async def test_oig_excluded(excluded_provider):
    from agents.provider.service import check_oig_status
    result = await check_oig_status("9876543210")
    assert result["excluded"] is True
    assert result["hard_stop"] is True
    assert "HARD STOP" in result["message"]


@pytest.mark.asyncio
async def test_oig_not_found():
    from agents.provider.service import check_oig_status
    with pytest.raises(ValueError, match="not found"):
        await check_oig_status("0000000000")


# ---------------------------------------------------------------------------
# get_org_affiliations
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_affiliations_found(provider_with_affiliation):
    from agents.provider.service import get_org_affiliations
    result = await get_org_affiliations("1111111111")
    assert len(result) == 1
    assert result[0]["org_npi"] == "2222222222"
    assert result[0]["org_name"] == "Big Health System"


@pytest.mark.asyncio
async def test_affiliations_not_found():
    from agents.provider.service import get_org_affiliations
    result = await get_org_affiliations("0000000000")
    assert result == []
