"""
eRx Platform - Patient domain business logic.

Business logic lives here. server.py calls into this module.
Keep I/O (MongoDB, HTTP) in this file; keep server.py thin.

PHI discipline:
  - dob and ssn_encrypted are Fernet-encrypted at rest.
  - Decrypt before returning to the orchestrator.
  - NEVER log raw PHI -- use hash_for_audit() for identifiers in audit records.
  - input_summary passed to write_audit() must be PHI-free.
"""

from __future__ import annotations

import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from canonical_schemas import (  # noqa: E402
    AllergySeverity,
    KnownAllergy,
    Patient,
    PatientAddress,
    PatientInsurance,
    PatientName,
)

from shared.audit import write_audit
from shared.security import (
    decrypt_phi,
    encrypt_phi,
    encrypt_phi_optional,
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _safe_patient(patient: Patient, *, decrypt: bool = True) -> dict[str, Any]:
    """
    Serialize a Patient document for return to the orchestrator.

    Decrypts dob and ssn so the orchestrator can reason over them.
    PHI is included because the MCP channel is internal-only.
    """
    doc = patient.model_dump(mode="json")
    doc["id"] = str(patient.id)

    if decrypt:
        try:
            doc["dob"] = decrypt_phi(patient.dob)
        except ValueError:
            doc["dob"] = None

        if patient.ssn_encrypted:
            try:
                doc["ssn"] = decrypt_phi(patient.ssn_encrypted)
            except ValueError:
                doc["ssn"] = None
        else:
            doc["ssn"] = None
        doc.pop("ssn_encrypted", None)

    return doc


def _calculate_age(dob_str: str) -> int:
    """Return patient age in years given a decrypted ISO date string."""
    dob = date.fromisoformat(dob_str)
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

async def lookup_by_id(
    patient_id: str,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Fetch a patient record by ObjectId string.

    Returns the full patient dict with decrypted dob and ssn.
    Writes an audit record for HIPAA compliance.
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(patient_id)
    except Exception as exc:
        raise ValueError(f"Invalid patient_id format: {patient_id!r}") from exc

    patient = await Patient.get(oid)
    duration_ms = int((time.monotonic() - t0) * 1000)

    if patient is None:
        await write_audit(
            domain="patient",
            action="patient.lookup",
            actor="agent:patient",
            outcome="FAIL",
            order_id=order_id,
            patient_id=patient_id,
            input_summary="patient_id lookup - not found",
            duration_ms=duration_ms,
            phi_accessed=False,
        )
        raise ValueError(f"Patient not found: {patient_id}")

    await write_audit(
        domain="patient",
        action="patient.lookup",
        actor="agent:patient",
        outcome="PASS",
        order_id=order_id,
        patient_id=patient_id,
        input_summary="patient_id lookup - found",
        duration_ms=duration_ms,
        phi_accessed=True,
    )
    return _safe_patient(patient)


async def search_by_name(
    last_name: str,
    first_name: str,
    state: str | None = None,
) -> list[dict[str, Any]]:
    """
    Search patients by last + first name (case-insensitive), optionally filtered by state.

    DOB is encrypted at rest so cannot be filtered server-side.
    Caller must filter by decrypted DOB if a DOB match is required.
    Returns at most 20 results.
    """
    t0 = time.monotonic()
    query: dict[str, Any] = {
        "name.last":  {"$regex": f"^{last_name}$",  "$options": "i"},
        "name.first": {"$regex": f"^{first_name}$", "$options": "i"},
    }
    if state:
        query["state_of_residence"] = state.upper()

    patients = await Patient.find(query).limit(20).to_list()
    duration_ms = int((time.monotonic() - t0) * 1000)

    await write_audit(
        domain="patient",
        action="patient.search",
        actor="agent:patient",
        outcome="PASS",
        input_summary=f"name search - {len(patients)} result(s)",
        duration_ms=duration_ms,
        phi_accessed=True,
    )
    return [_safe_patient(p) for p in patients]


async def lookup_by_mbi(
    mbi: str,
    order_id: str | None = None,
) -> dict[str, Any] | None:
    """
    Find a patient by Medicare Beneficiary Identifier (MBI).

    MBI is stored unencrypted and uniquely indexed. Returns None if not found.
    """
    t0 = time.monotonic()
    patient = await Patient.find_one(Patient.mbi == mbi.upper())
    duration_ms = int((time.monotonic() - t0) * 1000)

    found = patient is not None
    await write_audit(
        domain="patient",
        action="patient.mbi_lookup",
        actor="agent:patient",
        outcome="PASS" if found else "FAIL",
        order_id=order_id,
        patient_id=str(patient.id) if patient else None,
        input_summary=f"MBI lookup - {'found' if found else 'not found'}",
        duration_ms=duration_ms,
        phi_accessed=found,
    )
    return _safe_patient(patient) if patient else None


async def lookup_by_insurance(
    member_id: str,
    payer_id: str,
    order_id: str | None = None,
) -> dict[str, Any] | None:
    """
    Find a patient by insurance member_id + payer_id (NCPDP D.0 routing).

    Returns the first matching patient or None.
    """
    t0 = time.monotonic()
    patient = await Patient.find_one({
        "insurance.member_id": member_id,
        "insurance.payer_id": payer_id,
    })
    duration_ms = int((time.monotonic() - t0) * 1000)

    found = patient is not None
    await write_audit(
        domain="patient",
        action="patient.insurance_lookup",
        actor="agent:patient",
        outcome="PASS" if found else "FAIL",
        order_id=order_id,
        patient_id=str(patient.id) if patient else None,
        input_summary=f"insurance lookup payer={payer_id} - {'found' if found else 'not found'}",
        duration_ms=duration_ms,
        phi_accessed=found,
    )
    return _safe_patient(patient) if patient else None


async def get_allergy_profile(
    patient_id: str,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Return a patient's full allergy profile and active medications.

    Used by the drug agent for drug-allergy interaction and DUR checks.
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(patient_id)
    except Exception as exc:
        raise ValueError(f"Invalid patient_id: {patient_id!r}") from exc

    patient = await Patient.get(oid)
    if patient is None:
        raise ValueError(f"Patient not found: {patient_id}")

    duration_ms = int((time.monotonic() - t0) * 1000)
    await write_audit(
        domain="patient",
        action="patient.allergy_profile",
        actor="agent:patient",
        outcome="PASS",
        order_id=order_id,
        patient_id=patient_id,
        input_summary=(
            f"allergy profile - {len(patient.allergies)} allergies, "
            f"{len(patient.active_medications)} active meds"
        ),
        duration_ms=duration_ms,
        phi_accessed=True,
    )

    return {
        "patient_id": patient_id,
        "allergies": [a.model_dump(mode="json") for a in patient.allergies],
        "active_medications": [m.model_dump(mode="json") for m in patient.active_medications],
        "minor": patient.minor,
        "state_of_residence": patient.state_of_residence,
    }


async def check_allergy_conflict(
    patient_id: str,
    drug_ndc: str | None,
    drug_rxcui: str | None,
    drug_class: str | None,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Check a patient's allergy list against an incoming drug.

    Implements NCPDP DUR conflict code DC (Drug-Allergy) logic:
    - NDC match -> conflict
    - RxCUI match -> conflict
    - Drug class substring match against allergen_class -> conflict

    Returns severity 4 (anaphylaxis) with hard_stop=True -- no override permitted.
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(patient_id)
    except Exception as exc:
        raise ValueError(f"Invalid patient_id: {patient_id!r}") from exc

    patient = await Patient.get(oid)
    if patient is None:
        raise ValueError(f"Patient not found: {patient_id}")

    conflict_allergy: KnownAllergy | None = None

    for allergy in patient.allergies:
        if drug_ndc and allergy.allergen_ndc and allergy.allergen_ndc == drug_ndc:
            conflict_allergy = allergy
            break
        if drug_rxcui and allergy.allergen_rxcui and allergy.allergen_rxcui == drug_rxcui:
            conflict_allergy = allergy
            break
        if (drug_class and allergy.allergen_class
                and drug_class.lower() in allergy.allergen_class.lower()):
            conflict_allergy = allergy
            break

    duration_ms = int((time.monotonic() - t0) * 1000)
    conflict_found = conflict_allergy is not None

    severity_val = (
        conflict_allergy.severity.value
        if conflict_found and hasattr(conflict_allergy.severity, "value")
        else str(conflict_allergy.severity) if conflict_found else None
    )

    await write_audit(
        domain="patient",
        action="patient.allergy_check",
        actor="agent:patient",
        outcome="FAIL" if conflict_found else "PASS",
        order_id=order_id,
        patient_id=patient_id,
        input_summary=(
            f"allergy check drug_class={drug_class} - "
            f"{'CONFLICT severity=' + str(severity_val) if conflict_found else 'clear'}"
        ),
        duration_ms=duration_ms,
        phi_accessed=True,
    )

    if not conflict_found:
        return {
            "conflict": False,
            "severity": None,
            "allergen_name": None,
            "allergen_class": None,
            "reaction_type": None,
            "reaction_desc": None,
            "conflict_desc": None,
            "hard_stop": False,
        }

    assert conflict_allergy is not None
    hard_stop = severity_val == AllergySeverity.ANAPHYLAXIS.value
    reaction_type = (
        conflict_allergy.reaction_type.value
        if hasattr(conflict_allergy.reaction_type, "value")
        else str(conflict_allergy.reaction_type)
    )

    return {
        "conflict": True,
        "severity": severity_val,
        "allergen_name": conflict_allergy.allergen_name,
        "allergen_class": conflict_allergy.allergen_class,
        "reaction_type": reaction_type,
        "reaction_desc": conflict_allergy.reaction_desc,
        "conflict_desc": (
            f"Drug-allergy conflict: {drug_class or drug_ndc} - patient has "
            f"documented {conflict_allergy.allergen_class or conflict_allergy.allergen_name} allergy "
            f"(severity {severity_val}, "
            f"{conflict_allergy.reaction_desc or 'reaction on file'})"
        ),
        "hard_stop": hard_stop,
    }


async def verify_minor_status(
    patient_id: str,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Return minor flag and state_of_residence for a patient.

    Implements SOP-PAT-006: parental/guardian consent gate for minors.
    Age is calculated from decrypted DOB when possible.
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(patient_id)
    except Exception as exc:
        raise ValueError(f"Invalid patient_id: {patient_id!r}") from exc

    patient = await Patient.get(oid)
    if patient is None:
        raise ValueError(f"Patient not found: {patient_id}")

    age: int | None = None
    try:
        dob_plaintext = decrypt_phi(patient.dob)
        age = _calculate_age(dob_plaintext)
    except Exception:
        pass  # fall back to stored minor flag

    duration_ms = int((time.monotonic() - t0) * 1000)
    await write_audit(
        domain="patient",
        action="patient.minor_check",
        actor="agent:patient",
        outcome="PASS",
        order_id=order_id,
        patient_id=patient_id,
        input_summary=f"minor check - is_minor={patient.minor} state={patient.state_of_residence}",
        sop_references=["SOP-PAT-006"],
        duration_ms=duration_ms,
        phi_accessed=True,
    )

    return {
        "patient_id": patient_id,
        "is_minor": patient.minor,
        "state_of_residence": patient.state_of_residence,
        "age": age,
    }


async def create_patient(
    data: dict[str, Any],
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Create a new patient record, encrypting all PHI fields before insert.

    dob must be a plaintext ISO date string (YYYY-MM-DD).
    ssn (optional) is encrypted via encrypt_phi_optional.
    """
    t0 = time.monotonic()

    dob_plaintext = data.get("dob")
    if not dob_plaintext:
        raise ValueError("dob is required")

    ssn_plaintext = data.pop("ssn", None)

    patient = Patient(
        name=PatientName(**data["name"]),
        dob=encrypt_phi(dob_plaintext),
        ssn_encrypted=encrypt_phi_optional(ssn_plaintext),
        gender=data.get("gender", "U"),
        language=data.get("language", "en"),
        mbi=data.get("mbi"),
        address=PatientAddress(**data["address"]),
        phone_home=data.get("phone_home"),
        phone_cell=data.get("phone_cell"),
        email=data.get("email"),
        insurance=[PatientInsurance(**i) for i in data.get("insurance", [])],
        allergies=[],
        active_medications=data.get("active_medications", []),
        minor=data.get("minor", False),
        restricted_access=data.get("restricted_access", False),
        state_of_residence=data["state_of_residence"].upper(),
        source_system=data.get("source_system", "erx-platform"),
    )
    await patient.insert()

    patient_id = str(patient.id)
    duration_ms = int((time.monotonic() - t0) * 1000)

    await write_audit(
        domain="patient",
        action="patient.create",
        actor="agent:patient",
        outcome="PASS",
        order_id=order_id,
        patient_id=patient_id,
        input_summary=f"patient created state={patient.state_of_residence}",
        duration_ms=duration_ms,
        phi_accessed=True,
    )

    return {"patient_id": patient_id, "created": True}
