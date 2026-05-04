"""
Patient domain agent tests.

Uses mongomock-motor for in-memory MongoDB -- no live database required.
PHI encryption uses a test Fernet key injected via os.environ.

Coverage targets:
  - patient_lookup: found, not found, invalid id
  - patient_search: exact match, case-insensitive, no match, state filter
  - patient_by_mbi: found, not found
  - patient_allergy_check: no conflict, class conflict, rxcui conflict, anaphylaxis hard-stop
  - patient_minor_check: adult, minor
  - patient_create: success, missing required field
  - health: status ok

Run:
    pytest agents/patient/tests/ -v
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest
from cryptography.fernet import Fernet
from mongomock_motor import AsyncMongoMockClient

# Inject a test PHI key BEFORE importing shared.security so _settings picks it up
_TEST_KEY = Fernet.generate_key().decode()
os.environ["PHI_ENCRYPTION_KEY"] = _TEST_KEY

# Make schema and shared importable from any cwd
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "schemas"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
async def mock_db(monkeypatch):
    """
    Replace Motor client with mongomock-motor and re-initialise Beanie.
    Resets singleton state before and after every test.
    """
    import shared.db as db_module
    from beanie import init_beanie
    from canonical_schemas import (
        AuditLog,
        Drug,
        EligibilityCheck,
        Order,
        Patient,
        Pharmacy,
        Prescriber,
        PriorAuth,
        Provider,
        SigRecord,
        StateSopModule,
    )

    # Reset module-level singletons so each test gets a clean DB
    db_module._client = None
    db_module._db = None

    client = AsyncMongoMockClient()
    mock_database = client["erx_test"]
    original_list_collection_names = mock_database.list_collection_names

    async def list_collection_names_compat(*args, **kwargs):
        kwargs.pop("authorizedCollections", None)
        kwargs.pop("nameOnly", None)
        return await original_list_collection_names(*args, **kwargs)

    monkeypatch.setattr(
        mock_database,
        "list_collection_names",
        list_collection_names_compat,
    )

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
def phi_encrypt():
    from shared.security import encrypt_phi
    return encrypt_phi


@pytest.fixture()
async def sample_patient(phi_encrypt) -> Any:
    from canonical_schemas import (
        AllergyReactionType,
        AllergySeverity,
        Gender,
        KnownAllergy,
        Patient,
        PatientAddress,
        PatientInsurance,
        PatientName,
    )
    patient = Patient(
        name=PatientName(last="Testman", first="Alice"),
        dob=phi_encrypt("1985-06-15"),
        gender=Gender.FEMALE,
        address=PatientAddress(line1="123 Main St", city="Orlando", state="FL", zip="32801"),
        state_of_residence="FL",
        mbi="1EG4TE5MK72",
        insurance=[
            PatientInsurance(
                payer_id="CVS01",
                payer_name="CVS Caremark",
                bin="610415",
                member_id="CVSMEMBER001",
                person_code="01",
                relationship="1",
                coverage_type="P",
            )
        ],
        allergies=[
            KnownAllergy(
                allergen_name="Penicillin",
                allergen_rxcui="7980",
                allergen_class="penicillins",
                reaction_type=AllergyReactionType.ALLERGY,
                severity=AllergySeverity.ANAPHYLAXIS,
                reaction_desc="anaphylaxis -- ICU admission 2020",
            )
        ],
        minor=False,
        source_system="test",
    )
    await patient.insert()
    return patient


@pytest.fixture()
async def minor_patient(phi_encrypt) -> Any:
    from canonical_schemas import Gender, Patient, PatientAddress, PatientName
    patient = Patient(
        name=PatientName(last="Young", first="Bobby"),
        dob=phi_encrypt("2011-03-20"),
        gender=Gender.MALE,
        address=PatientAddress(line1="456 Oak Ave", city="Austin", state="TX", zip="78701"),
        state_of_residence="TX",
        minor=True,
        source_system="test",
    )
    await patient.insert()
    return patient


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_health():
    from agents.patient.server import health
    result = await health()
    assert result["status"] == "ok"
    assert result["service"] == "mcp-patient"


# ---------------------------------------------------------------------------
# patient_lookup
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lookup_found(sample_patient):
    from agents.patient.service import lookup_by_id
    result = await lookup_by_id(str(sample_patient.id))
    assert result["id"] == str(sample_patient.id)
    assert result["dob"] == "1985-06-15"
    assert result["name"]["last"] == "Testman"
    assert result["state_of_residence"] == "FL"
    assert result["minor"] is False


@pytest.mark.asyncio
async def test_lookup_not_found():
    from agents.patient.service import lookup_by_id
    with pytest.raises(ValueError, match="not found"):
        await lookup_by_id("507f1f77bcf86cd799439999")


@pytest.mark.asyncio
async def test_lookup_invalid_id():
    from agents.patient.service import lookup_by_id
    with pytest.raises(ValueError, match="Invalid patient_id"):
        await lookup_by_id("not-an-objectid")


# ---------------------------------------------------------------------------
# patient_search
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_found(sample_patient):
    from agents.patient.service import search_by_name
    results = await search_by_name("Testman", "Alice")
    assert len(results) == 1
    assert results[0]["name"]["first"] == "Alice"


@pytest.mark.asyncio
async def test_search_case_insensitive(sample_patient):
    from agents.patient.service import search_by_name
    results = await search_by_name("testman", "alice")
    assert len(results) == 1


@pytest.mark.asyncio
async def test_search_no_match():
    from agents.patient.service import search_by_name
    results = await search_by_name("Nobody", "Nowhere")
    assert results == []


@pytest.mark.asyncio
async def test_search_state_filter(sample_patient, minor_patient):
    from agents.patient.service import search_by_name
    fl_results = await search_by_name("Testman", "Alice", state="FL")
    assert len(fl_results) == 1

    tx_results = await search_by_name("Young", "Bobby", state="TX")
    assert len(tx_results) == 1

    # Alice is FL -- should not appear in TX search
    no_results = await search_by_name("Testman", "Alice", state="TX")
    assert len(no_results) == 0


# ---------------------------------------------------------------------------
# patient_by_mbi
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_mbi_found(sample_patient):
    from agents.patient.service import lookup_by_mbi
    result = await lookup_by_mbi("1EG4TE5MK72")
    assert result is not None
    assert result["id"] == str(sample_patient.id)


@pytest.mark.asyncio
async def test_mbi_not_found():
    from agents.patient.service import lookup_by_mbi
    result = await lookup_by_mbi("1ZZ9ZZ9ZZ99")
    assert result is None


# ---------------------------------------------------------------------------
# patient_allergy_check
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_allergy_check_no_conflict(sample_patient):
    from agents.patient.service import check_allergy_conflict
    result = await check_allergy_conflict(
        str(sample_patient.id),
        drug_ndc="00093416201",
        drug_rxcui="308189",
        drug_class="macrolides",   # no allergy to macrolides on file
    )
    assert result["conflict"] is False
    assert result["hard_stop"] is False
    assert result["severity"] is None


@pytest.mark.asyncio
async def test_allergy_check_class_conflict_anaphylaxis(sample_patient):
    from agents.patient.service import check_allergy_conflict
    result = await check_allergy_conflict(
        str(sample_patient.id),
        drug_ndc="00093416201",
        drug_rxcui="308189",
        drug_class="penicillins",  # patient has anaphylaxis to penicillins
    )
    assert result["conflict"] is True
    assert result["severity"] == "4"
    assert result["hard_stop"] is True
    assert "penicillin" in result["conflict_desc"].lower()
    assert result["allergen_class"] == "penicillins"


@pytest.mark.asyncio
async def test_allergy_check_rxcui_conflict(phi_encrypt):
    from canonical_schemas import (
        AllergyReactionType,
        AllergySeverity,
        Gender,
        KnownAllergy,
        Patient,
        PatientAddress,
        PatientName,
    )
    patient = Patient(
        name=PatientName(last="Jones", first="Bob"),
        dob=phi_encrypt("1970-01-01"),
        gender=Gender.MALE,
        address=PatientAddress(line1="1 Test St", city="Miami", state="FL", zip="33101"),
        state_of_residence="FL",
        allergies=[
            KnownAllergy(
                allergen_name="Sulfa Drug",
                allergen_rxcui="10829",
                allergen_class="sulfonamides",
                reaction_type=AllergyReactionType.ALLERGY,
                severity=AllergySeverity.SEVERE,
                reaction_desc="SJS risk",
            )
        ],
        source_system="test",
    )
    await patient.insert()

    from agents.patient.service import check_allergy_conflict
    result = await check_allergy_conflict(
        str(patient.id),
        drug_rxcui="10829",
        drug_ndc=None,
        drug_class="",
    )
    assert result["conflict"] is True
    assert result["severity"] == "3"    # SEVERE
    assert result["hard_stop"] is False  # hard_stop only for severity 4


# ---------------------------------------------------------------------------
# patient_minor_check
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_minor_check_adult(sample_patient):
    from agents.patient.service import verify_minor_status
    result = await verify_minor_status(str(sample_patient.id))
    assert result["is_minor"] is False
    assert result["age"] is not None
    assert result["age"] >= 30
    assert result["state_of_residence"] == "FL"


@pytest.mark.asyncio
async def test_minor_check_minor(minor_patient):
    from agents.patient.service import verify_minor_status
    result = await verify_minor_status(str(minor_patient.id))
    assert result["is_minor"] is True
    assert result["age"] is not None
    assert result["age"] < 18
    assert result["state_of_residence"] == "TX"


# ---------------------------------------------------------------------------
# patient_create
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_patient():
    from agents.patient.service import create_patient, lookup_by_id
    result = await create_patient({
        "name": {"last": "New", "first": "Patient"},
        "dob": "1990-12-01",
        "gender": "F",
        "state_of_residence": "CA",
        "address": {"line1": "789 Elm St", "city": "Los Angeles", "state": "CA", "zip": "90001"},
    })
    assert result["created"] is True
    pid = result["patient_id"]
    assert len(pid) == 24  # ObjectId hex

    fetched = await lookup_by_id(pid)
    assert fetched["dob"] == "1990-12-01"
    assert fetched["name"]["last"] == "New"
    assert fetched["state_of_residence"] == "CA"


@pytest.mark.asyncio
async def test_create_patient_missing_dob():
    from agents.patient.service import create_patient
    with pytest.raises(ValueError, match="dob is required"):
        await create_patient({
            "name": {"last": "Bad", "first": "Data"},
            "gender": "M",
            "state_of_residence": "FL",
            "address": {"line1": "1 Fail St", "city": "Miami", "state": "FL", "zip": "33101"},
        })
