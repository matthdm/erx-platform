"""
eRx Platform — Patient MCP Server

Serves domain tools to the LangGraph orchestrator via SSE transport.
Port: 8101  |  Service: mcp-patient

Tools:
    patient_lookup          — fetch by ObjectId
    patient_search          — search by name (+ optional state)
    patient_by_mbi          — fetch by Medicare Beneficiary Identifier
    patient_by_insurance    — fetch by member_id + payer_id
    patient_allergy_profile — full allergy + active medication list
    patient_allergy_check   — DC (drug-allergy) conflict check
    patient_minor_check     — minor flag + age for consent gate
    patient_create          — create new patient (PHI encrypted at insert)
    health                  — liveness probe
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import Any

from fastmcp import FastMCP

from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("mcp-patient")
PORT = int(os.getenv("PORT", "8101"))


@asynccontextmanager
async def lifespan(app: FastMCP):  # type: ignore[type-arg]
    await init_db()
    log.info("mcp.started", domain="patient", port=PORT)
    yield
    await close_db()
    log.info("mcp.stopped", domain="patient")


mcp = FastMCP("mcp-patient", lifespan=lifespan)


# ── Tools ─────────────────────────────────────────────────────────────────────

@mcp.tool()
async def health() -> dict[str, Any]:
    """Health check — returns service name and status."""
    return {"service": "mcp-patient", "status": "ok", "port": PORT}


@mcp.tool()
async def patient_lookup(patient_id: str, order_id: str = "") -> dict[str, Any]:
    """
    Fetch a full patient record by MongoDB ObjectId string.

    Returns decrypted patient data including dob (ISO date) and ssn (if present).
    PHI fields are decrypted for orchestrator use — transport is internal-only.

    Args:
        patient_id: MongoDB ObjectId as hex string (24 chars).
        order_id:   The order being processed — used for audit correlation.

    Returns:
        Full patient dict with decrypted PHI fields plus id, allergies,
        active_medications, insurance, minor flag, and state_of_residence.

    Raises:
        ValueError: if patient_id is invalid format or patient not found.
    """
    from agents.patient.service import lookup_by_id
    return await lookup_by_id(patient_id, order_id=order_id or None)


@mcp.tool()
async def patient_search(
    last_name: str,
    first_name: str,
    state: str = "",
) -> list[dict[str, Any]]:
    """
    Search for patients by last and first name (case-insensitive).

    Because DOB is encrypted at rest, DOB filtering must be done by the caller
    on the returned list. Returns at most 20 results.

    Args:
        last_name:  Patient last name (exact, case-insensitive).
        first_name: Patient first name (exact, case-insensitive).
        state:      Optional 2-char state code to narrow results.

    Returns:
        List of matching patient dicts (may be empty).
    """
    from agents.patient.service import search_by_name
    return await search_by_name(last_name, first_name, state=state or None)


@mcp.tool()
async def patient_by_mbi(mbi: str, order_id: str = "") -> dict[str, Any] | None:
    """
    Fetch a patient by Medicare Beneficiary Identifier (CMS MBI format).

    MBI is stored unencrypted and uniquely indexed. Returns None if not found.

    Args:
        mbi:      11-character Medicare Beneficiary Identifier.
        order_id: Order being processed — used for audit correlation.

    Returns:
        Patient dict or None.
    """
    from agents.patient.service import lookup_by_mbi
    return await lookup_by_mbi(mbi, order_id=order_id or None)


@mcp.tool()
async def patient_by_insurance(
    member_id: str,
    payer_id: str,
    order_id: str = "",
) -> dict[str, Any] | None:
    """
    Find a patient by insurance member ID and NCPDP payer ID.

    Used during eligibility routing to match inbound D.0 responses back to patients.

    Args:
        member_id: Insurance member / cardholder ID.
        payer_id:  NCPDP payer ID (up to 10 chars).
        order_id:  Order being processed — for audit correlation.

    Returns:
        Patient dict or None.
    """
    from agents.patient.service import lookup_by_insurance
    return await lookup_by_insurance(member_id, payer_id, order_id=order_id or None)


@mcp.tool()
async def patient_allergy_profile(
    patient_id: str,
    order_id: str = "",
) -> dict[str, Any]:
    """
    Return a patient's full allergy profile and active medication list.

    Used by the drug agent for:
    - Drug-Allergy (DC) conflict checks
    - Drug-Drug Interaction (DD) checks
    - Therapeutic Duplication (TD) checks
    - Cumulative dose assessment (APAP, opioid MME)

    Args:
        patient_id: MongoDB ObjectId as hex string.
        order_id:   Order being processed — for audit correlation.

    Returns:
        {
            "patient_id": str,
            "allergies": list[dict],           # KnownAllergy objects
            "active_medications": list[dict],  # ActiveMedication objects
            "minor": bool,
            "state_of_residence": str,
        }
    """
    from agents.patient.service import get_allergy_profile
    return await get_allergy_profile(patient_id, order_id=order_id or None)


@mcp.tool()
async def patient_allergy_check(
    patient_id: str,
    drug_ndc: str = "",
    drug_rxcui: str = "",
    drug_class: str = "",
    order_id: str = "",
) -> dict[str, Any]:
    """
    Check whether a drug conflicts with the patient's known allergies.

    Implements NCPDP DUR conflict code DC (Drug-Allergy Contraindication).
    Matching logic: NDC match → RxCUI match → drug class substring match.

    Severity 4 (anaphylaxis) sets hard_stop=True — no human override is permitted
    per SOP-DRG-005. Severity 3 requires clinical review.

    Args:
        patient_id:  MongoDB ObjectId string.
        drug_ndc:    11-digit NDC of the drug being prescribed.
        drug_rxcui:  RxNorm concept ID.
        drug_class:  Drug class string (e.g. "penicillins", "sulfonamides").
        order_id:    Order being processed — for audit correlation.

    Returns:
        {
            "conflict": bool,
            "severity": "1"|"2"|"3"|"4" | None,
            "allergen_name": str | None,
            "allergen_class": str | None,
            "reaction_type": str | None,
            "reaction_desc": str | None,
            "conflict_desc": str | None,
            "hard_stop": bool,
        }
    """
    from agents.patient.service import check_allergy_conflict
    return await check_allergy_conflict(
        patient_id,
        drug_ndc=drug_ndc or None,
        drug_rxcui=drug_rxcui or None,
        drug_class=drug_class or None,
        order_id=order_id or None,
    )


@mcp.tool()
async def patient_minor_check(
    patient_id: str,
    order_id: str = "",
) -> dict[str, Any]:
    """
    Return minor status and age for a patient.

    Required before dispensing Schedule CII-CV controlled substances to young patients.
    Implements SOP-PAT-006: parental/guardian consent gate for minors.

    Args:
        patient_id: MongoDB ObjectId string.
        order_id:   Order being processed — for audit and SOP reference.

    Returns:
        {
            "patient_id": str,
            "is_minor": bool,
            "state_of_residence": str,
            "age": int | None,  # calculated from decrypted DOB; None if decryption fails
        }
    """
    from agents.patient.service import verify_minor_status
    return await verify_minor_status(patient_id, order_id=order_id or None)


@mcp.tool()
async def patient_create(
    data: dict[str, Any],
    order_id: str = "",
) -> dict[str, Any]:
    """
    Create a new patient record with PHI encrypted at rest.

    All PHI fields (dob, ssn) are Fernet-encrypted before MongoDB insert.
    Never call this with dob already encrypted — pass ISO date string (YYYY-MM-DD).

    Required keys in `data`:
        name:              {last, first, [middle, prefix, suffix]}
        dob:               "YYYY-MM-DD" plaintext ISO date (will be encrypted)
        gender:            "M" | "F" | "O" | "U"
        state_of_residence: 2-char USPS state code
        address:           {line1, city, state, zip}

    Optional keys:
        mbi, ssn, phone_home, phone_cell, email,
        insurance: [{payer_id, payer_name, bin, member_id, ...}],
        allergies: [{allergen_name, severity, reaction_type, ...}],
        active_medications: [{drug_name, ndc, rxcui, dose, ...}],
        minor: bool, restricted_access: bool

    Returns:
        {"patient_id": str, "created": True}
    """
    from agents.patient.service import create_patient
    return await create_patient(data, order_id=order_id or None)


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=PORT)
