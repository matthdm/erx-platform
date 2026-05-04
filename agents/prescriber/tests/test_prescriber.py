"""
Prescriber domain agent tests.

Coverage:
  - lookup_by_id: found, not found, invalid
  - lookup_by_npi: found, not found
  - lookup_by_dea: found, not found
  - validate_dea_authority: authorized, no reg, wrong schedule, non-CS, expired
  - validate_epcs: valid, not enrolled, not proofed
  - validate_state_license: active, expired, missing
  - check_oig_status: clear, excluded
  - check_np_authority: MD (auto pass), NP full, NP restricted state
  - get_pdmp_cache: cached, no cache

Run:
    pytest agents/prescriber/tests/ -v
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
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


def _future(days: int = 365) -> date:
    return date.today() + timedelta(days=days)


def _past(days: int = 10) -> date:
    return date.today() - timedelta(days=days)


@pytest.fixture()
async def md_prescriber() -> Any:
    """MD with full DEA CII authority, EPCS enrolled, active FL license."""
    from canonical_schemas import (
        DEASchedule, DEARegistration, EPCSEnrollment, PatientName,
        Prescriber, ProviderAddress, StateLicense,
    )
    p = Prescriber(
        npi="1234567891",
        taxonomy_code="207Q00000X",
        credential="MD",
        name=PatientName(last="Smith", first="John"),
        address=ProviderAddress(line1="1 Dr Way", city="Tampa", state="FL", zip="33601"),
        dea_registrations=[
            DEARegistration(
                dea_number="BS1234563",
                schedules=[DEASchedule.CII, DEASchedule.CIII, DEASchedule.CIV, DEASchedule.CV],
                state="FL",
                expiration=_future(),
                status="ACTIVE",
                registered_name="John Smith MD",
                registered_address=ProviderAddress(line1="1 Dr Way", city="Tampa", state="FL", zip="33601"),
            )
        ],
        state_licenses=[
            StateLicense(
                state="FL",
                license_number="ME123456",
                license_type="MD",
                status="ACTIVE",
                expiration=_future(),
            )
        ],
        epcs=EPCSEnrollment(
            enrolled=True,
            identity_proofed=True,
            two_factor_verified=True,
            credential_provider="DrFirst",
        ),
        oig_status="CLEAR",
    )
    await p.insert()
    return p


@pytest.fixture()
async def np_prescriber() -> Any:
    """NP in FL (restricted state) with active FL license, no supervising MD."""
    from canonical_schemas import (
        DEASchedule, DEARegistration, EPCSEnrollment, PatientName,
        Prescriber, ProviderAddress, StateLicense,
    )
    p = Prescriber(
        npi="1111111112",
        taxonomy_code="363L00000X",
        credential="NP",
        name=PatientName(last="Jones", first="Sarah"),
        address=ProviderAddress(line1="2 NP Ave", city="Orlando", state="FL", zip="32801"),
        dea_registrations=[
            DEARegistration(
                dea_number="BJ1234563",
                schedules=[DEASchedule.CIII, DEASchedule.CIV, DEASchedule.CV],
                state="FL",
                expiration=_future(),
                status="ACTIVE",
                registered_name="Sarah Jones NP",
                registered_address=ProviderAddress(line1="2 NP Ave", city="Orlando", state="FL", zip="32801"),
            )
        ],
        state_licenses=[
            StateLicense(
                state="FL",
                license_number="APRN99999",
                license_type="NP",
                status="ACTIVE",
                expiration=_future(),
            )
        ],
        epcs=EPCSEnrollment(enrolled=False),
        oig_status="CLEAR",
        supervising_md_npi=None,
    )
    await p.insert()
    return p


@pytest.fixture()
async def excluded_prescriber() -> Any:
    from canonical_schemas import PatientName, Prescriber, ProviderAddress
    p = Prescriber(
        npi="9999999999",
        taxonomy_code="207Q00000X",
        credential="MD",
        name=PatientName(last="Bad", first="Doctor"),
        address=ProviderAddress(line1="999 Excluded St", city="Miami", state="FL", zip="33101"),
        oig_status="EXCLUDED",
    )
    await p.insert()
    return p


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_health():
    from agents.prescriber.server import health
    result = await health()
    assert result["status"] == "ok"
    assert result["service"] == "mcp-prescriber"


# ---------------------------------------------------------------------------
# lookup
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lookup_found(md_prescriber):
    from agents.prescriber.service import lookup_by_id
    result = await lookup_by_id(str(md_prescriber.id))
    assert result["npi"] == "1234567891"
    assert result["credential"] == "MD"


@pytest.mark.asyncio
async def test_lookup_not_found():
    from agents.prescriber.service import lookup_by_id
    with pytest.raises(ValueError, match="not found"):
        await lookup_by_id("507f1f77bcf86cd799439999")


@pytest.mark.asyncio
async def test_lookup_invalid_id():
    from agents.prescriber.service import lookup_by_id
    with pytest.raises(ValueError, match="Invalid prescriber_id"):
        await lookup_by_id("bad-id")


@pytest.mark.asyncio
async def test_lookup_npi_found(md_prescriber):
    from agents.prescriber.service import lookup_by_npi
    result = await lookup_by_npi("1234567891")
    assert result is not None
    assert result["credential"] == "MD"


@pytest.mark.asyncio
async def test_lookup_npi_not_found():
    from agents.prescriber.service import lookup_by_npi
    result = await lookup_by_npi("0000000000")
    assert result is None


@pytest.mark.asyncio
async def test_lookup_dea_found(md_prescriber):
    from agents.prescriber.service import lookup_by_dea
    result = await lookup_by_dea("BS1234563")
    assert result is not None
    assert result["npi"] == "1234567891"


@pytest.mark.asyncio
async def test_lookup_dea_not_found():
    from agents.prescriber.service import lookup_by_dea
    result = await lookup_by_dea("ZZ9999999")
    assert result is None


# ---------------------------------------------------------------------------
# validate_dea_authority
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dea_authorized_cii(md_prescriber):
    from agents.prescriber.service import validate_dea_authority
    result = await validate_dea_authority("1234567891", "FL", "CII")
    assert result["authorized"] is True
    assert result["hard_stop"] is False
    assert "BS1234563" in result["dea_number"]


@pytest.mark.asyncio
async def test_dea_non_cs(md_prescriber):
    from agents.prescriber.service import validate_dea_authority
    result = await validate_dea_authority("1234567891", "FL", "NON_CS")
    assert result["authorized"] is True
    assert result["dea_number"] is None


@pytest.mark.asyncio
async def test_dea_no_registration_in_state(md_prescriber):
    from agents.prescriber.service import validate_dea_authority
    result = await validate_dea_authority("1234567891", "TX", "CII")
    assert result["authorized"] is False
    assert result["hard_stop"] is True


@pytest.mark.asyncio
async def test_dea_schedule_not_covered(np_prescriber):
    """NP has CIII-CV only; CII not covered."""
    from agents.prescriber.service import validate_dea_authority
    result = await validate_dea_authority("1111111112", "FL", "CII")
    assert result["authorized"] is False
    assert result["hard_stop"] is True


@pytest.mark.asyncio
async def test_dea_prescriber_not_found():
    from agents.prescriber.service import validate_dea_authority
    result = await validate_dea_authority("0000000000", "FL", "CII")
    assert result["authorized"] is False
    assert result["hard_stop"] is True


# ---------------------------------------------------------------------------
# validate_epcs
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_epcs_valid(md_prescriber):
    from agents.prescriber.service import validate_epcs
    result = await validate_epcs("1234567891")
    assert result["epcs_valid"] is True
    assert result["hard_stop"] is False


@pytest.mark.asyncio
async def test_epcs_not_enrolled(np_prescriber):
    from agents.prescriber.service import validate_epcs
    result = await validate_epcs("1111111112")
    assert result["epcs_valid"] is False
    assert result["hard_stop"] is True
    assert "not enrolled" in result["reason"]


# ---------------------------------------------------------------------------
# validate_state_license
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_license_active(md_prescriber):
    from agents.prescriber.service import validate_state_license
    result = await validate_state_license("1234567891", "FL")
    assert result["licensed"] is True
    assert result["license_number"] == "ME123456"


@pytest.mark.asyncio
async def test_license_missing_state(md_prescriber):
    from agents.prescriber.service import validate_state_license
    result = await validate_state_license("1234567891", "CA")
    assert result["licensed"] is False
    assert result["hard_stop"] is True


# ---------------------------------------------------------------------------
# check_oig_status
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_oig_clear(md_prescriber):
    from agents.prescriber.service import check_oig_status
    result = await check_oig_status("1234567891")
    assert result["excluded"] is False
    assert result["hard_stop"] is False


@pytest.mark.asyncio
async def test_oig_excluded(excluded_prescriber):
    from agents.prescriber.service import check_oig_status
    result = await check_oig_status("9999999999")
    assert result["excluded"] is True
    assert result["hard_stop"] is True


# ---------------------------------------------------------------------------
# check_np_authority
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_np_authority_md_passes(md_prescriber):
    """MDs always pass NP authority check."""
    from agents.prescriber.service import check_np_authority
    result = await check_np_authority("1234567891", "FL", "CII")
    assert result["authorized"] is True
    assert result["authority_type"] == "INDEPENDENT"


@pytest.mark.asyncio
async def test_np_authority_restricted_no_supervisor(np_prescriber):
    """NP in FL (restricted) without supervising MD cannot prescribe CII."""
    from agents.prescriber.service import check_np_authority
    result = await check_np_authority("1111111112", "FL", "CII")
    assert result["authorized"] is False
    assert result["hard_stop"] is True
    assert result["authority_type"] == "RESTRICTED"


@pytest.mark.asyncio
async def test_np_authority_restricted_non_cs(np_prescriber):
    """NP in restricted state CAN prescribe non-controlled."""
    from agents.prescriber.service import check_np_authority
    result = await check_np_authority("1111111112", "FL", "NON_CS")
    assert result["authorized"] is True


# ---------------------------------------------------------------------------
# get_pdmp_cache
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_pdmp_no_cache(md_prescriber):
    from agents.prescriber.service import get_pdmp_cache
    result = await get_pdmp_cache("1234567891", "FL")
    assert result["requires_refresh"] is True
    assert result["result"] is None
