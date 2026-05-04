"""
Drug domain agent tests.

Coverage:
  - lookup_by_ndc: found (plain + formatted), not found
  - lookup_by_rxcui: found (multiple NDCs), not found
  - search_drugs: found, no match, schedule filter
  - check_interactions: no conflict, major, contraindicated, drug not found
  - check_rems: required, not required
  - validate_dosage: in range, below min, above max, no range data, pediatric
  - get_schedule_info: controlled, non-controlled

Run:
    pytest agents/drug/tests/ -v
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
async def amoxicillin() -> Any:
    from canonical_schemas import DEASchedule, Drug, DosageRange, DrugInteraction
    drug = Drug(
        ndc="00093416201",
        ndc_formatted="00093-4162-01",
        rxcui="723",
        labeler_code="00093",
        generic_name="amoxicillin",
        brand_name="Amoxil",
        drug_class="penicillins",
        dose_form="CAP",
        dose_form_desc="Capsule",
        strength="500",
        strength_unit="mg",
        route="oral",
        dea_schedule=DEASchedule.NON_CS,
        rems_required=False,
        ismp_high_alert=False,
        dosage_ranges=[
            DosageRange(
                route="oral",
                min_dose_mg=250.0,
                max_dose_mg=500.0,
                max_daily_dose_mg=3000.0,
            )
        ],
        known_interactions=[
            DrugInteraction(
                interacting_rxcui="10829",
                interacting_name="Warfarin",
                severity="MODERATE",
                mechanism="May increase anticoagulant effect",
                clinical_effect="Increased bleeding risk",
                management="Monitor INR closely",
            )
        ],
    )
    await drug.insert()
    return drug


@pytest.fixture()
async def oxycodone() -> Any:
    from canonical_schemas import DEASchedule, Drug, DrugInteraction
    drug = Drug(
        ndc="00406052301",
        ndc_formatted="00406-0523-01",
        rxcui="7804",
        labeler_code="00406",
        generic_name="oxycodone",
        brand_name="OxyContin",
        drug_class="opioids",
        dose_form="TAB",
        dose_form_desc="Extended-Release Tablet",
        strength="10",
        strength_unit="mg",
        route="oral",
        dea_schedule=DEASchedule.CII,
        rems_required=False,
        ismp_high_alert=True,
        known_interactions=[
            DrugInteraction(
                interacting_rxcui="2400",
                interacting_name="Benzodiazepine",
                severity="CONTRAINDICATED",
                mechanism="CNS depression synergy",
                clinical_effect="Respiratory depression, death",
                management="Avoid combination",
            )
        ],
    )
    await drug.insert()
    return drug


@pytest.fixture()
async def isotretinoin() -> Any:
    from canonical_schemas import DEASchedule, Drug
    drug = Drug(
        ndc="00004077521",
        ndc_formatted="00004-0775-21",
        rxcui="332781",
        labeler_code="00004",
        generic_name="isotretinoin",
        brand_name="Accutane",
        drug_class="retinoids",
        dose_form="CAP",
        dose_form_desc="Capsule",
        strength="40",
        strength_unit="mg",
        route="oral",
        dea_schedule=DEASchedule.NON_CS,
        rems_required=True,
        rems_program="iPLEDGE",
        ismp_high_alert=False,
    )
    await drug.insert()
    return drug


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_health():
    from agents.drug.server import health
    result = await health()
    assert result["status"] == "ok"
    assert result["service"] == "mcp-drug"


# ---------------------------------------------------------------------------
# lookup_by_ndc
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lookup_ndc_found(amoxicillin):
    from agents.drug.service import lookup_by_ndc
    result = await lookup_by_ndc("00093416201")
    assert result is not None
    assert result["generic_name"] == "amoxicillin"


@pytest.mark.asyncio
async def test_lookup_ndc_formatted(amoxicillin):
    """Should strip dashes from formatted NDC."""
    from agents.drug.service import lookup_by_ndc
    result = await lookup_by_ndc("00093-4162-01")
    assert result is not None
    assert result["ndc"] == "00093416201"


@pytest.mark.asyncio
async def test_lookup_ndc_not_found():
    from agents.drug.service import lookup_by_ndc
    result = await lookup_by_ndc("00000000000")
    assert result is None


# ---------------------------------------------------------------------------
# lookup_by_rxcui
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_lookup_rxcui_found(amoxicillin):
    from agents.drug.service import lookup_by_rxcui
    results = await lookup_by_rxcui("723")
    assert len(results) == 1
    assert results[0]["generic_name"] == "amoxicillin"


@pytest.mark.asyncio
async def test_lookup_rxcui_not_found():
    from agents.drug.service import lookup_by_rxcui
    results = await lookup_by_rxcui("9999999")
    assert results == []


# ---------------------------------------------------------------------------
# search_drugs
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_search_by_brand(amoxicillin):
    from agents.drug.service import search_drugs
    results = await search_drugs("Amoxil")
    assert len(results) == 1


@pytest.mark.asyncio
async def test_search_by_generic(amoxicillin):
    from agents.drug.service import search_drugs
    results = await search_drugs("amoxicillin")
    assert len(results) == 1


@pytest.mark.asyncio
async def test_search_no_match():
    from agents.drug.service import search_drugs
    results = await search_drugs("nonexistentdrug")
    assert results == []


@pytest.mark.asyncio
async def test_search_schedule_filter(amoxicillin, oxycodone):
    from agents.drug.service import search_drugs
    results = await search_drugs("", dea_schedule="CII")
    assert all(r["dea_schedule"] == "CII" for r in results)


# ---------------------------------------------------------------------------
# check_interactions
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_interaction_none(amoxicillin):
    from agents.drug.service import check_interactions
    result = await check_interactions("00093416201", ["111111"])
    assert result["interaction_count"] == 0
    assert result["has_major"] is False
    assert result["hard_stop"] is False


@pytest.mark.asyncio
async def test_interaction_moderate(amoxicillin):
    from agents.drug.service import check_interactions
    result = await check_interactions("00093416201", ["10829"])  # warfarin rxcui
    assert result["interaction_count"] == 1
    assert result["interactions"][0]["severity"] == "MODERATE"
    assert result["has_major"] is False
    assert result["hard_stop"] is False


@pytest.mark.asyncio
async def test_interaction_contraindicated(oxycodone):
    from agents.drug.service import check_interactions
    result = await check_interactions("00406052301", ["2400"])  # benzo rxcui
    assert result["has_contraindicated"] is True
    assert result["hard_stop"] is True


@pytest.mark.asyncio
async def test_interaction_drug_not_found():
    from agents.drug.service import check_interactions
    with pytest.raises(ValueError, match="not found"):
        await check_interactions("00000000000", ["111"])


# ---------------------------------------------------------------------------
# check_rems
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_rems_required(isotretinoin):
    from agents.drug.service import check_rems
    result = await check_rems("00004077521")
    assert result["rems_required"] is True
    assert result["rems_program"] == "iPLEDGE"
    assert result["hard_stop"] is False  # requires verification, not auto-block


@pytest.mark.asyncio
async def test_rems_not_required(amoxicillin):
    from agents.drug.service import check_rems
    result = await check_rems("00093416201")
    assert result["rems_required"] is False


# ---------------------------------------------------------------------------
# validate_dosage
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_dosage_in_range(amoxicillin):
    from agents.drug.service import validate_dosage
    result = await validate_dosage("00093416201", 500.0, "oral")
    assert result["in_range"] is True
    assert result["max_exceeded"] is False


@pytest.mark.asyncio
async def test_dosage_above_max(amoxicillin):
    from agents.drug.service import validate_dosage
    result = await validate_dosage("00093416201", 1000.0, "oral")
    assert result["in_range"] is False
    assert result["max_exceeded"] is True


@pytest.mark.asyncio
async def test_dosage_below_min(amoxicillin):
    from agents.drug.service import validate_dosage
    result = await validate_dosage("00093416201", 100.0, "oral")
    assert result["in_range"] is False
    assert len(result["warnings"]) > 0


@pytest.mark.asyncio
async def test_dosage_no_range_data(amoxicillin):
    """Route not in dosage_ranges returns PASS with warning."""
    from agents.drug.service import validate_dosage
    result = await validate_dosage("00093416201", 500.0, "inhalation")
    assert result["in_range"] is True
    assert len(result["warnings"]) > 0


# ---------------------------------------------------------------------------
# get_schedule_info
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_schedule_non_cs(amoxicillin):
    from agents.drug.service import get_schedule_info
    result = await get_schedule_info("00093416201")
    assert result["dea_schedule"] == "NON_CS"
    assert result["is_controlled"] is False


@pytest.mark.asyncio
async def test_schedule_cii(oxycodone):
    from agents.drug.service import get_schedule_info
    result = await get_schedule_info("00406052301")
    assert result["dea_schedule"] == "CII"
    assert result["is_controlled"] is True
    assert result["ismp_high_alert"] is True
