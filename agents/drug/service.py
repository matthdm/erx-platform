"""
eRx Platform -- Drug domain business logic.

NDC/RxNorm lookups, drug-drug interaction checks, REMS verification,
dosage range validation, and controlled substance schedule queries.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from canonical_schemas import DEASchedule, Drug  # noqa: E402

from shared.audit import write_audit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize(drug: Drug) -> dict[str, Any]:
    doc = drug.model_dump(mode="json")
    doc["id"] = str(drug.id)
    return doc


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

async def lookup_by_ndc(ndc: str) -> dict[str, Any] | None:
    """Fetch a drug record by 11-digit NDC."""
    t0 = time.monotonic()
    # Normalize: strip dashes if formatted NDC supplied
    ndc_clean = ndc.replace("-", "").strip()
    drug = await Drug.find_one(Drug.ndc == ndc_clean)

    await write_audit(
        domain="drug",
        action="drug.lookup_by_ndc",
        actor="agent:drug",
        outcome="PASS" if drug else "FAIL",
        input_summary=f"ndc={ndc_clean}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(drug) if drug else None


async def lookup_by_rxcui(rxcui: str) -> list[dict[str, Any]]:
    """Fetch all drug records matching an RxNorm CUI (may be multiple NDCs)."""
    t0 = time.monotonic()
    drugs = await Drug.find(Drug.rxcui == rxcui).to_list()

    await write_audit(
        domain="drug",
        action="drug.lookup_by_rxcui",
        actor="agent:drug",
        outcome="PASS",
        input_summary=f"rxcui={rxcui} results={len(drugs)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return [_serialize(d) for d in drugs]


async def search_drugs(
    query: str,
    dea_schedule: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """
    Full-text search on brand_name + generic_name.
    Optionally filter by DEA schedule.
    """
    t0 = time.monotonic()
    # Use regex for case-insensitive partial match (full-text index needs Atlas)
    name_filter = {
        "$or": [
            {"brand_name": {"$regex": query, "$options": "i"}},
            {"generic_name": {"$regex": query, "$options": "i"}},
        ]
    }
    filter_doc: dict = name_filter
    if dea_schedule:
        filter_doc = {"$and": [name_filter, {"dea_schedule": dea_schedule}]}

    drugs = await Drug.find(filter_doc).limit(limit).to_list()

    await write_audit(
        domain="drug",
        action="drug.search",
        actor="agent:drug",
        outcome="PASS",
        input_summary=f"query={query!r} schedule={dea_schedule} results={len(drugs)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return [_serialize(d) for d in drugs]


async def check_interactions(
    ndc: str,
    active_medication_rxcuis: list[str],
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Check drug-drug interactions between the prescribed NDC and the patient's
    active medications (by RxCUI list).

    Returns dict with: interactions (list), has_major (bool), has_contraindicated (bool).

    Interaction severity levels:
      CONTRAINDICATED -- never co-prescribe (hard stop)
      MAJOR           -- serious interaction, requires clinical review
      MODERATE        -- monitor closely
      MINOR           -- low clinical significance
    """
    t0 = time.monotonic()
    drug = await Drug.find_one(Drug.ndc == ndc)

    if drug is None:
        await write_audit(
            domain="drug", action="drug.interaction_check",
            actor="agent:drug", outcome="FAIL", order_id=order_id,
            input_summary=f"ndc={ndc} reason=drug_not_found",
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        raise ValueError(f"Drug NDC {ndc} not found")

    found_interactions = []
    for interaction in drug.known_interactions:
        if interaction.interacting_rxcui in active_medication_rxcuis:
            found_interactions.append({
                "interacting_rxcui": interaction.interacting_rxcui,
                "interacting_name": interaction.interacting_name,
                "severity": interaction.severity,
                "mechanism": interaction.mechanism,
                "clinical_effect": interaction.clinical_effect,
                "management": interaction.management,
            })

    has_major = any(i["severity"] in ("MAJOR", "CONTRAINDICATED") for i in found_interactions)
    has_contraindicated = any(i["severity"] == "CONTRAINDICATED" for i in found_interactions)

    outcome = "FAIL" if has_contraindicated else ("ESCALATE" if has_major else "PASS")
    await write_audit(
        domain="drug", action="drug.interaction_check",
        actor="agent:drug", outcome=outcome, order_id=order_id,
        input_summary=f"ndc={ndc} checked_against={len(active_medication_rxcuis)} interactions={len(found_interactions)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "ndc": ndc,
        "drug_name": drug.generic_name,
        "interactions": found_interactions,
        "interaction_count": len(found_interactions),
        "has_major": has_major,
        "has_contraindicated": has_contraindicated,
        "hard_stop": has_contraindicated,
    }


async def check_rems(ndc: str, order_id: str | None = None) -> dict[str, Any]:
    """
    Check if a drug requires REMS enrollment.

    FDA REMS programs (e.g. iPLEDGE for isotretinoin, TIRF REMS for fentanyl lollipops)
    require prescriber/pharmacy/patient enrollment before dispensing.

    Returns dict with: rems_required (bool), rems_program, hard_stop (bool).
    """
    t0 = time.monotonic()
    drug = await Drug.find_one(Drug.ndc == ndc)

    if drug is None:
        raise ValueError(f"Drug NDC {ndc} not found")

    outcome = "ESCALATE" if drug.rems_required else "PASS"
    await write_audit(
        domain="drug", action="drug.rems_check",
        actor="agent:drug", outcome=outcome, order_id=order_id,
        input_summary=f"ndc={ndc} rems_required={drug.rems_required} program={drug.rems_program}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "ndc": ndc,
        "drug_name": drug.generic_name,
        "rems_required": drug.rems_required,
        "rems_program": drug.rems_program,
        "hard_stop": False,  # REMS requires verification, not automatic block
        "message": (
            f"REMS required: prescriber and pharmacy must be enrolled in {drug.rems_program}"
            if drug.rems_required
            else "No REMS requirements"
        ),
    }


async def validate_dosage(
    ndc: str,
    dose_mg: float,
    route: str,
    patient_weight_kg: float | None = None,
    is_pediatric: bool = False,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Validate the prescribed dose against safe dosage ranges for the drug/route.

    Returns dict with: in_range (bool), max_exceeded (bool), warnings (list).
    """
    t0 = time.monotonic()
    drug = await Drug.find_one(Drug.ndc == ndc)

    if drug is None:
        raise ValueError(f"Drug NDC {ndc} not found")

    range_for_route = next(
        (r for r in drug.dosage_ranges if r.route.lower() == route.lower()),
        None,
    )

    if range_for_route is None:
        await write_audit(
            domain="drug", action="drug.dosage_validate",
            actor="agent:drug", outcome="PASS", order_id=order_id,
            input_summary=f"ndc={ndc} route={route} no_range_data=True",
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return {
            "ndc": ndc, "in_range": True, "max_exceeded": False,
            "warnings": [f"No dosage range data available for route '{route}' -- clinical review recommended"],
        }

    warnings = []
    in_range = True
    max_exceeded = False

    if range_for_route.min_dose_mg and dose_mg < range_for_route.min_dose_mg:
        warnings.append(f"Dose {dose_mg}mg below minimum {range_for_route.min_dose_mg}mg for {route}")
        in_range = False

    if range_for_route.max_dose_mg and dose_mg > range_for_route.max_dose_mg:
        warnings.append(f"Dose {dose_mg}mg exceeds maximum {range_for_route.max_dose_mg}mg for {route}")
        in_range = False
        max_exceeded = True

    if is_pediatric and patient_weight_kg and range_for_route.pediatric_max_mg_per_kg:
        ped_max = range_for_route.pediatric_max_mg_per_kg * patient_weight_kg
        if dose_mg > ped_max:
            warnings.append(f"Pediatric dose {dose_mg}mg exceeds weight-based max {ped_max:.1f}mg ({range_for_route.pediatric_max_mg_per_kg}mg/kg)")
            max_exceeded = True

    outcome = "FAIL" if max_exceeded else ("PASS" if in_range else "ESCALATE")
    await write_audit(
        domain="drug", action="drug.dosage_validate",
        actor="agent:drug", outcome=outcome, order_id=order_id,
        input_summary=f"ndc={ndc} dose={dose_mg}mg route={route} in_range={in_range}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "ndc": ndc,
        "drug_name": drug.generic_name,
        "dose_mg": dose_mg,
        "route": route,
        "in_range": in_range,
        "max_exceeded": max_exceeded,
        "hard_stop": max_exceeded and drug.ismp_high_alert,
        "warnings": warnings,
        "ismp_high_alert": drug.ismp_high_alert,
    }


async def get_schedule_info(ndc: str) -> dict[str, Any]:
    """
    Return DEA schedule and controlled substance metadata for a drug.
    Used by the orchestrator to determine which compliance checks to run.
    """
    t0 = time.monotonic()
    drug = await Drug.find_one(Drug.ndc == ndc)

    if drug is None:
        raise ValueError(f"Drug NDC {ndc} not found")

    is_controlled = drug.dea_schedule != DEASchedule.NON_CS
    await write_audit(
        domain="drug", action="drug.schedule_lookup",
        actor="agent:drug", outcome="PASS",
        input_summary=f"ndc={ndc} schedule={drug.dea_schedule}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "ndc": ndc,
        "generic_name": drug.generic_name,
        "brand_name": drug.brand_name,
        "dea_schedule": drug.dea_schedule,
        "is_controlled": is_controlled,
        "rems_required": drug.rems_required,
        "rems_program": drug.rems_program,
        "ismp_high_alert": drug.ismp_high_alert,
        "lasa_drugs": drug.lasa_drugs,
    }
