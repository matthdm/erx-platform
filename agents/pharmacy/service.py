"""
eRx Platform -- Pharmacy domain business logic.

NCPDP pharmacy directory: lookup by NCPDP ID or NPI, capability checks,
REMS enrollment verification, Surescripts routing status, proximity search.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from canonical_schemas import Pharmacy, PharmacyType  # noqa: E402

from shared.audit import write_audit


def _serialize(pharmacy: Pharmacy) -> dict[str, Any]:
    doc = pharmacy.model_dump(mode="json")
    doc["id"] = str(pharmacy.id)
    return doc


async def lookup_by_ncpdp(ncpdp_id: str) -> dict[str, Any] | None:
    """Fetch pharmacy by 7-digit NCPDP ID."""
    t0 = time.monotonic()
    pharmacy = await Pharmacy.find_one(Pharmacy.ncpdp_id == ncpdp_id)
    await write_audit(
        domain="pharmacy", action="pharmacy.lookup_by_ncpdp",
        actor="agent:pharmacy",
        outcome="PASS" if pharmacy else "FAIL",
        input_summary=f"ncpdp_id={ncpdp_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return _serialize(pharmacy) if pharmacy else None


async def lookup_by_npi(npi: str) -> dict[str, Any] | None:
    """Fetch pharmacy by NPI."""
    t0 = time.monotonic()
    pharmacy = await Pharmacy.find_one(Pharmacy.npi == npi)
    await write_audit(
        domain="pharmacy", action="pharmacy.lookup_by_npi",
        actor="agent:pharmacy",
        outcome="PASS" if pharmacy else "FAIL",
        input_summary=f"npi={npi}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return _serialize(pharmacy) if pharmacy else None


async def search_pharmacies(
    state: str,
    pharmacy_type: str | None = None,
    surescripts_active: bool | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Search pharmacies by state and optional filters."""
    t0 = time.monotonic()
    query = Pharmacy.find(Pharmacy.state_licensed_in == state)
    if pharmacy_type:
        query = query.find(Pharmacy.pharmacy_type == pharmacy_type)
    if surescripts_active is not None:
        query = query.find(Pharmacy.surescripts_active == surescripts_active)

    pharmacies = await query.limit(limit).to_list()
    await write_audit(
        domain="pharmacy", action="pharmacy.search",
        actor="agent:pharmacy", outcome="PASS",
        input_summary=f"state={state} type={pharmacy_type} results={len(pharmacies)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return [_serialize(p) for p in pharmacies]


async def check_capability(
    ncpdp_id: str,
    requires_cii: bool = False,
    requires_specialty: bool = False,
    requires_compounding: bool = False,
    rems_program: str | None = None,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Verify that a pharmacy can fulfill an order given its requirements.

    Returns dict with: capable (bool), hard_stop (bool), missing_capabilities (list).
    """
    t0 = time.monotonic()
    pharmacy = await Pharmacy.find_one(Pharmacy.ncpdp_id == ncpdp_id)

    if pharmacy is None:
        return {
            "capable": False, "hard_stop": True,
            "missing_capabilities": [f"Pharmacy NCPDP {ncpdp_id} not found in directory"],
        }

    missing = []

    if requires_cii and not pharmacy.dispenses_cii:
        missing.append("CII dispensing not authorized")
    if requires_specialty and not pharmacy.specialty_capable:
        missing.append("Specialty dispensing capability not present")
    if requires_compounding and not pharmacy.compounding_capable:
        missing.append("Compounding capability not present")
    if rems_program and rems_program not in pharmacy.rems_programs:
        missing.append(f"Not enrolled in REMS program: {rems_program}")
    if not pharmacy.accepts_eprescribing:
        missing.append("Pharmacy does not accept ePrescribing")
    if not pharmacy.surescripts_active:
        missing.append("Pharmacy not active on Surescripts network")

    capable = len(missing) == 0
    await write_audit(
        domain="pharmacy", action="pharmacy.capability_check",
        actor="agent:pharmacy",
        outcome="PASS" if capable else "FAIL",
        order_id=order_id,
        input_summary=f"ncpdp={ncpdp_id} capable={capable} missing={missing}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "ncpdp_id": ncpdp_id,
        "pharmacy_name": pharmacy.name,
        "capable": capable,
        "hard_stop": not capable,
        "missing_capabilities": missing,
    }


async def verify_rems_enrollment(ncpdp_id: str, rems_program: str, order_id: str | None = None) -> dict[str, Any]:
    """Check if a pharmacy is enrolled in a specific REMS program."""
    t0 = time.monotonic()
    pharmacy = await Pharmacy.find_one(Pharmacy.ncpdp_id == ncpdp_id)

    if pharmacy is None:
        raise ValueError(f"Pharmacy NCPDP {ncpdp_id} not found")

    enrolled = rems_program in pharmacy.rems_programs
    await write_audit(
        domain="pharmacy", action="pharmacy.rems_enrollment_check",
        actor="agent:pharmacy",
        outcome="PASS" if enrolled else "FAIL",
        order_id=order_id,
        input_summary=f"ncpdp={ncpdp_id} rems_program={rems_program} enrolled={enrolled}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "ncpdp_id": ncpdp_id,
        "pharmacy_name": pharmacy.name,
        "rems_program": rems_program,
        "enrolled": enrolled,
        "hard_stop": not enrolled,
        "message": (
            f"Pharmacy enrolled in {rems_program}"
            if enrolled
            else f"HARD STOP: Pharmacy not enrolled in {rems_program} -- cannot dispense"
        ),
    }
