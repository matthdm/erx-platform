"""
eRx Platform -- Prescriber domain business logic.

Validates prescriber authority for controlled and non-controlled substances:
  - DEA registration validity + schedule authority (21 CFR Part 1301)
  - EPCS enrollment (21 CFR Part 1311) for electronic CII-CV orders
  - State medical/CS license validity
  - OIG LEIE exclusion check (42 CFR 1001)
  - NP/PA scope of practice (AANP categories: FULL / REDUCED / RESTRICTED)
  - Ryan Haight Act (21 USC 829) -- CII-CV via telemedicine requires in-person visit
  - PDMP check result cache lookup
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
    DEASchedule,
    EPCSEnrollment,
    NPPracticeAuthority,
    Prescriber,
)

from shared.audit import write_audit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize(prescriber: Prescriber) -> dict[str, Any]:
    doc = prescriber.model_dump(mode="json")
    doc["id"] = str(prescriber.id)
    return doc


def _dea_schedules_cover(registered: list[DEASchedule], required: DEASchedule) -> bool:
    """Return True if the DEA registration covers the required schedule."""
    if required == DEASchedule.NON_CS:
        return True
    hierarchy = [DEASchedule.CII, DEASchedule.CIII, DEASchedule.CIV, DEASchedule.CV]
    if required not in hierarchy:
        return True
    req_idx = hierarchy.index(required)
    for sched in registered:
        if sched in hierarchy and hierarchy.index(sched) <= req_idx:
            return True
    return False


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

async def lookup_by_id(prescriber_id: str) -> dict[str, Any]:
    """Fetch a prescriber record by MongoDB ObjectId."""
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(prescriber_id)
    except Exception as exc:
        raise ValueError(f"Invalid prescriber_id format: {prescriber_id!r}") from exc

    prescriber = await Prescriber.get(oid)
    if prescriber is None:
        raise ValueError(f"Prescriber {prescriber_id} not found")

    await write_audit(
        domain="prescriber",
        action="prescriber.lookup_by_id",
        actor="agent:prescriber",
        outcome="PASS",
        input_summary=f"prescriber_id={prescriber_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(prescriber)


async def lookup_by_npi(npi: str) -> dict[str, Any] | None:
    """Fetch a prescriber by NPI."""
    t0 = time.monotonic()
    prescriber = await Prescriber.find_one(Prescriber.npi == npi)

    await write_audit(
        domain="prescriber",
        action="prescriber.lookup_by_npi",
        actor="agent:prescriber",
        outcome="PASS" if prescriber else "FAIL",
        input_summary=f"npi={npi}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(prescriber) if prescriber else None


async def lookup_by_dea(dea_number: str) -> dict[str, Any] | None:
    """Find a prescriber by DEA registration number."""
    t0 = time.monotonic()
    prescriber = await Prescriber.find_one(
        {"dea_registrations.dea_number": dea_number}
    )

    await write_audit(
        domain="prescriber",
        action="prescriber.lookup_by_dea",
        actor="agent:prescriber",
        outcome="PASS" if prescriber else "FAIL",
        input_summary=f"dea_number=***{dea_number[-3:]}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(prescriber) if prescriber else None


async def validate_dea_authority(
    npi: str,
    state: str,
    drug_schedule: str,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Validate that a prescriber holds a current DEA registration in the given
    state that covers the drug's DEA schedule.

    DEA rules (21 CFR 1301.11):
      - Registration must be ACTIVE (not expired/suspended/revoked)
      - Registration must be for the correct state
      - CII schedules require explicit CII authority
      - Telemedicine exceptions handled by Ryan Haight check (separate tool)

    Returns dict with: authorized (bool), hard_stop (bool), reason, dea_number.
    """
    t0 = time.monotonic()
    try:
        required_schedule = DEASchedule(drug_schedule)
    except ValueError:
        raise ValueError(f"Invalid DEA schedule: {drug_schedule!r}")

    prescriber = await Prescriber.find_one(Prescriber.npi == npi)
    if prescriber is None:
        await write_audit(
            domain="prescriber", action="prescriber.dea_validate",
            actor="agent:prescriber", outcome="FAIL", order_id=order_id,
            input_summary=f"npi={npi} state={state} schedule={drug_schedule} reason=prescriber_not_found",
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return {
            "authorized": False, "hard_stop": True,
            "reason": f"Prescriber NPI {npi} not found",
            "dea_number": None,
        }

    # Non-controlled -- no DEA required
    if required_schedule == DEASchedule.NON_CS:
        await write_audit(
            domain="prescriber", action="prescriber.dea_validate",
            actor="agent:prescriber", outcome="PASS", order_id=order_id,
            input_summary=f"npi={npi} state={state} schedule=NON_CS skip_dea=True",
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
        return {"authorized": True, "hard_stop": False, "reason": "Non-controlled substance -- no DEA required", "dea_number": None}

    today = date.today()
    active_regs = [
        reg for reg in prescriber.dea_registrations
        if reg.state == state
        and reg.status == "ACTIVE"
        and reg.expiration >= today
    ]

    if not active_regs:
        reason = f"No active DEA registration in state {state}"
        outcome = "FAIL"
    else:
        # Find one that covers the required schedule
        covering_reg = next(
            (r for r in active_regs if _dea_schedules_cover(r.schedules, required_schedule)),
            None,
        )
        if covering_reg is None:
            reason = f"DEA registration in {state} does not authorize {drug_schedule}"
            outcome = "FAIL"
        else:
            await write_audit(
                domain="prescriber", action="prescriber.dea_validate",
                actor="agent:prescriber", outcome="PASS", order_id=order_id,
                input_summary=f"npi={npi} state={state} schedule={drug_schedule} dea=***{covering_reg.dea_number[-3:]}",
                duration_ms=int((time.monotonic() - t0) * 1000),
            )
            return {
                "authorized": True, "hard_stop": False,
                "reason": f"DEA registration {covering_reg.dea_number} authorizes {drug_schedule} in {state}",
                "dea_number": covering_reg.dea_number,
                "expiration": covering_reg.expiration.isoformat(),
            }

    await write_audit(
        domain="prescriber", action="prescriber.dea_validate",
        actor="agent:prescriber", outcome=outcome, order_id=order_id,
        input_summary=f"npi={npi} state={state} schedule={drug_schedule} reason={reason}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {"authorized": False, "hard_stop": True, "reason": reason, "dea_number": None}


async def validate_epcs(npi: str, order_id: str | None = None) -> dict[str, Any]:
    """
    Verify that a prescriber is enrolled and verified for EPCS (21 CFR 1311).

    EPCS is required for all electronic prescriptions for controlled substances.
    Requirements:
      - enrolled = True
      - identity_proofed = True (NIST 800-63 AL3)
      - two_factor_verified = True (DEA-compliant 2FA)

    Returns dict with: epcs_valid (bool), hard_stop (bool), reason, details.
    """
    t0 = time.monotonic()
    prescriber = await Prescriber.find_one(Prescriber.npi == npi)

    if prescriber is None:
        return {
            "epcs_valid": False, "hard_stop": True,
            "reason": f"Prescriber NPI {npi} not found",
            "details": {},
        }

    epcs = prescriber.epcs
    enrolled = epcs.enrolled
    identity_proofed = epcs.identity_proofed
    two_factor = epcs.two_factor_verified

    valid = enrolled and identity_proofed and two_factor

    reasons = []
    if not enrolled:
        reasons.append("not enrolled in EPCS")
    if not identity_proofed:
        reasons.append("identity proofing incomplete (NIST 800-63 AL3 required)")
    if not two_factor:
        reasons.append("two-factor verification incomplete")

    reason = "; ".join(reasons) if reasons else "EPCS enrollment verified"

    await write_audit(
        domain="prescriber", action="prescriber.epcs_validate",
        actor="agent:prescriber",
        outcome="PASS" if valid else "FAIL",
        order_id=order_id,
        input_summary=f"npi={npi} epcs_valid={valid}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "epcs_valid": valid,
        "hard_stop": not valid,
        "reason": reason,
        "details": {
            "enrolled": enrolled,
            "identity_proofed": identity_proofed,
            "two_factor_verified": two_factor,
            "credential_provider": epcs.credential_provider,
        },
    }


async def validate_state_license(
    npi: str,
    state: str,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Validate that the prescriber holds a current, active medical license in the
    given state.

    Returns dict with: licensed (bool), hard_stop (bool), reason, license_number.
    """
    t0 = time.monotonic()
    prescriber = await Prescriber.find_one(Prescriber.npi == npi)

    if prescriber is None:
        return {"licensed": False, "hard_stop": True, "reason": f"Prescriber NPI {npi} not found", "license_number": None}

    today = date.today()
    active_licenses = [
        lic for lic in prescriber.state_licenses
        if lic.state == state
        and lic.status == "ACTIVE"
        and lic.expiration >= today
    ]

    if active_licenses:
        lic = active_licenses[0]
        outcome, licensed, reason = "PASS", True, f"Active {lic.license_type} license {lic.license_number} in {state} (expires {lic.expiration})"
        lic_num = lic.license_number
    else:
        outcome, licensed, reason = "FAIL", False, f"No active medical license in state {state}"
        lic_num = None

    await write_audit(
        domain="prescriber", action="prescriber.license_validate",
        actor="agent:prescriber", outcome=outcome, order_id=order_id,
        input_summary=f"npi={npi} state={state} licensed={licensed}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {"licensed": licensed, "hard_stop": not licensed, "reason": reason, "license_number": lic_num}


async def check_oig_status(npi: str, order_id: str | None = None) -> dict[str, Any]:
    """
    Check OIG LEIE exclusion status for a prescriber.
    Excluded prescribers cannot write any federal program orders.
    """
    t0 = time.monotonic()
    prescriber = await Prescriber.find_one(Prescriber.npi == npi)

    if prescriber is None:
        raise ValueError(f"Prescriber NPI {npi} not found")

    excluded = prescriber.oig_status == "EXCLUDED"
    await write_audit(
        domain="prescriber", action="prescriber.oig_check",
        actor="agent:prescriber",
        outcome="FAIL" if excluded else "PASS",
        order_id=order_id,
        input_summary=f"npi={npi} oig_status={prescriber.oig_status}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "npi": npi,
        "oig_status": prescriber.oig_status,
        "excluded": excluded,
        "hard_stop": excluded,
        "message": (
            f"HARD STOP: Prescriber NPI {npi} is OIG LEIE excluded"
            if excluded
            else f"Prescriber NPI {npi} cleared OIG LEIE check"
        ),
    }


async def check_np_authority(
    npi: str,
    state: str,
    drug_schedule: str,
    order_id: str | None = None,
) -> dict[str, Any]:
    """
    Verify NP/PA scope of practice for prescribing in the given state.

    Rules (AANP 2026 categories):
      FULL     -- may prescribe independently; no supervision required
      REDUCED  -- collaborative agreement required; check collaborative_agreement_state
      RESTRICTED -- physician supervision required; check supervising_md_npi

    CII specifically: RESTRICTED NPs generally cannot prescribe CII without
    physician co-signature (state-specific; SOP rules add detail).

    Returns dict with: authorized (bool), authority_type, supervising_md_npi, notes.
    """
    t0 = time.monotonic()
    try:
        required_schedule = DEASchedule(drug_schedule)
    except ValueError:
        raise ValueError(f"Invalid DEA schedule: {drug_schedule!r}")

    prescriber = await Prescriber.find_one(Prescriber.npi == npi)
    if prescriber is None:
        return {"authorized": False, "hard_stop": True, "reason": f"Prescriber NPI {npi} not found", "authority_type": None}

    # Only applies to NP/PA credentials; MDs/DOs always authorized
    non_independent = {"NP", "PA", "APRN", "CNM", "CRNA"}
    if prescriber.credential not in non_independent:
        return {
            "authorized": True,
            "hard_stop": False,
            "authority_type": "INDEPENDENT",
            "reason": f"{prescriber.credential} credential -- full independent prescribing",
            "supervising_md_npi": None,
        }

    # Check state license for NP authority
    state_lic = next(
        (lic for lic in prescriber.state_licenses if lic.state == state and lic.status == "ACTIVE"),
        None,
    )

    if state_lic is None:
        result = {
            "authorized": False, "hard_stop": True,
            "reason": f"No active {prescriber.credential} license in {state}",
            "authority_type": None, "supervising_md_npi": None,
        }
    elif prescriber.supervising_md_npi is None and state in ("FL", "TX", "GA", "OK"):
        # Simplified: restricted states require supervisor for controlled substances
        restricted = required_schedule in (DEASchedule.CII, DEASchedule.CIII, DEASchedule.CIV, DEASchedule.CV)
        if restricted:
            result = {
                "authorized": False, "hard_stop": True,
                "reason": f"{prescriber.credential} in {state} requires supervising MD for {drug_schedule}",
                "authority_type": "RESTRICTED", "supervising_md_npi": None,
            }
        else:
            result = {
                "authorized": True, "hard_stop": False,
                "reason": f"{prescriber.credential} authorized for non-controlled in {state}",
                "authority_type": "RESTRICTED", "supervising_md_npi": None,
            }
    else:
        result = {
            "authorized": True, "hard_stop": False,
            "reason": f"{prescriber.credential} authorized in {state}",
            "authority_type": "FULL" if prescriber.supervising_md_npi is None else "REDUCED",
            "supervising_md_npi": prescriber.supervising_md_npi,
        }

    await write_audit(
        domain="prescriber", action="prescriber.np_authority_check",
        actor="agent:prescriber",
        outcome="PASS" if result["authorized"] else "FAIL",
        order_id=order_id,
        input_summary=f"npi={npi} state={state} schedule={drug_schedule} credential={prescriber.credential}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return result


async def get_pdmp_cache(npi: str, state: str) -> dict[str, Any]:
    """
    Return cached PDMP check result for a prescriber+state combination.

    PDMP (Prescription Drug Monitoring Program) check results are cached
    per prescriber per state. Cache TTL varies by state (typically 24h-7d).

    Returns dict with: state, result, flags, expires_at, requires_refresh (bool).
    """
    t0 = time.monotonic()
    prescriber = await Prescriber.find_one(Prescriber.npi == npi)

    if prescriber is None:
        raise ValueError(f"Prescriber NPI {npi} not found")

    import datetime as dt
    now = dt.datetime.utcnow()

    cached = next(
        (r for r in prescriber.pdmp_records if r.state == state),
        None,
    )

    if cached is None:
        result = {
            "state": state, "result": None, "flags": [],
            "expires_at": None, "requires_refresh": True,
            "message": f"No cached PDMP result for state {state} -- fresh check required",
        }
    else:
        expired = cached.expires_at < now
        result = {
            "state": state,
            "result": cached.result,
            "flags": cached.flags,
            "checked_at": cached.checked_at.isoformat(),
            "expires_at": cached.expires_at.isoformat(),
            "requires_refresh": expired,
            "message": "PDMP cache expired -- refresh recommended" if expired else "PDMP result current",
        }

    await write_audit(
        domain="prescriber", action="prescriber.pdmp_cache_lookup",
        actor="agent:prescriber", outcome="PASS",
        input_summary=f"npi={npi} state={state} cached={cached is not None}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return result
