"""
eRx Platform -- Mock Payer Adapter (NCPDP SCRIPT ePA / CoverMyMeds)

Simulates realistic prior auth responses for development and testing.
Real ePA connections require CoverMyMeds or payer-direct agreements.

CMS 2026 Prior Auth Rule SLA requirements:
  Standard PA:   7 calendar days
  Expedited PA:  72 hours
  Urgent PA:     Same day (life-threatening)

Response scenarios are keyed by payer_id for deterministic test outcomes.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

_PAYER_SCENARIOS: dict[str, dict[str, Any]] = {
    # CVS Caremark -- auto-approves most non-CS after criteria met
    "CVS01": {
        "payer_name": "CVS Caremark",
        "auto_approve_non_cs": True,
        "auto_approve_cii": False,
        "gold_card_states": ["TX", "AR", "CO"],
        "standard_denial_reason": None,
        "approval_days": 30,
        "approval_quantity": None,  # uses ordered quantity
    },
    # Express Scripts -- Medicare Part D -- requires clinical criteria
    "ESI01": {
        "payer_name": "Express Scripts Medicare",
        "auto_approve_non_cs": False,
        "auto_approve_cii": False,
        "gold_card_states": [],
        "standard_denial_reason": "Step therapy required: trial preferred agent first",
        "denial_code": "STP",
        "approval_days": 90,
        "approval_quantity": None,
    },
    # OptumRx Medicaid -- manual review for CII
    "OPT01": {
        "payer_name": "OptumRx Medicaid",
        "auto_approve_non_cs": True,
        "auto_approve_cii": False,
        "gold_card_states": [],
        "standard_denial_reason": None,
        "approval_days": 30,
        "approval_quantity": None,
    },
}

_DEFAULT_SCENARIO = {
    "payer_name": "Generic PBM",
    "auto_approve_non_cs": True,
    "auto_approve_cii": False,
    "gold_card_states": [],
    "standard_denial_reason": None,
    "approval_days": 30,
    "approval_quantity": None,
}


def simulate_pa_submission(
    payer_id: str,
    drug_schedule: str,
    urgency: str,
    prescriber_npi: str,
    patient_state: str,
    diagnosis_codes: list[str],
) -> dict[str, Any]:
    """
    Simulate submitting a PA request to a payer.

    Returns a dict with: pa_reference_id, covermymeds_id, ncpdp_epa_id,
    auto_approval_eligible, gold_card_eligible, initial_status, sla_deadline.
    """
    from datetime import datetime, timezone
    scenario = _PAYER_SCENARIOS.get(payer_id, _DEFAULT_SCENARIO)
    now = datetime.utcnow()

    # SLA deadline per CMS 2026 rule
    if urgency == "EXPEDITED":
        sla_deadline = now + timedelta(hours=72)
    elif urgency == "URGENT":
        sla_deadline = now + timedelta(hours=4)
    else:
        sla_deadline = now + timedelta(days=7)

    # Gold card check
    gold_card_eligible = patient_state in scenario.get("gold_card_states", [])

    # Auto-approval check
    is_controlled = drug_schedule in ("CII", "CIII", "CIV", "CV")
    auto_approve = (
        gold_card_eligible
        or (not is_controlled and scenario.get("auto_approve_non_cs", False))
        or (drug_schedule == "CII" and scenario.get("auto_approve_cii", False))
    )

    # Require ICD-10 codes for non-auto approvals
    has_diagnosis = len(diagnosis_codes) > 0

    final_auto = auto_approve and has_diagnosis

    return {
        "pa_reference_id": f"PA-{payer_id[:3]}-{uuid.uuid4().hex[:8].upper()}",
        "covermymeds_id": f"CMM-{uuid.uuid4().hex[:12].upper()}",
        "ncpdp_epa_id": str(uuid.uuid4()),
        "auto_approval_eligible": final_auto,
        "gold_card_eligible": gold_card_eligible,
        "gold_card_state": patient_state if gold_card_eligible else None,
        "initial_status": "APPROVED" if final_auto else "PENDING",
        "sla_deadline": sla_deadline.isoformat(),
        "submitted_at": now.isoformat(),
        "denial_code": None,
        "denial_reason": None,
    }


def simulate_pa_decision(
    payer_id: str,
    pa_reference_id: str,
    drug_schedule: str,
    diagnosis_codes: list[str],
) -> dict[str, Any]:
    """
    Simulate a payer decision on a pending PA.

    In production this would poll the payer portal or receive a webhook.
    Here we return a deterministic outcome based on payer scenario + drug schedule.
    """
    from datetime import datetime, timezone, timedelta
    scenario = _PAYER_SCENARIOS.get(payer_id, _DEFAULT_SCENARIO)
    now = datetime.utcnow()

    is_controlled = drug_schedule in ("CII", "CIII", "CIV", "CV")
    has_diagnosis = len(diagnosis_codes) > 0

    # ESI01 always denies without step therapy completion for Part D
    if payer_id == "ESI01" and is_controlled:
        return {
            "status": "DENIED",
            "denial_reason": scenario.get("standard_denial_reason", "Not medically necessary"),
            "denial_code": scenario.get("denial_code", "MN"),
            "approval_reference": None,
            "approved_quantity": None,
            "approved_days_supply": None,
            "valid_from": None,
            "valid_through": None,
            "decided_at": now.isoformat(),
        }

    if has_diagnosis:
        valid_from = date.today()
        valid_through = valid_from + timedelta(days=scenario.get("approval_days", 30))
        return {
            "status": "APPROVED",
            "denial_reason": None,
            "denial_code": None,
            "approval_reference": f"APPR-{uuid.uuid4().hex[:8].upper()}",
            "approved_quantity": scenario.get("approval_quantity"),
            "approved_days_supply": scenario.get("approval_days", 30),
            "valid_from": valid_from.isoformat(),
            "valid_through": valid_through.isoformat(),
            "decided_at": now.isoformat(),
        }

    return {
        "status": "DENIED",
        "denial_reason": "Insufficient clinical documentation -- ICD-10 codes required",
        "denial_code": "MN",
        "approval_reference": None,
        "approved_quantity": None,
        "approved_days_supply": None,
        "valid_from": None,
        "valid_through": None,
        "decided_at": now.isoformat(),
    }
