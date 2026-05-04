"""
eRx Platform -- Mock PBM Adapter (NCPDP D.0 Eligibility/Formulary)

Simulates realistic PBM responses for development and integration testing.
Real NCPDP D.0 connections require clearinghouse agreements (Surescripts/Availity).

Response shape matches what a real PBM would return via NCPDP D.0 270/271 transactions.
Seed data BINs map to specific payer scenarios for deterministic test outcomes.
"""

from __future__ import annotations

from typing import Any

# ── Payer routing table (BIN -> payer scenario) ───────────────────────────────

_PAYER_SCENARIOS: dict[str, dict[str, Any]] = {
    # CVS Caremark -- commercial formulary, standard copays
    "610415": {
        "payer_id": "CVS01",
        "payer_name": "CVS Caremark",
        "eligible": True,
        "coverage_type": "COMMERCIAL",
        "lis_level": None,
        "coverage_gap": False,
        "formulary_by_schedule": {
            "NON_CS": {"covered": True, "tier": "1", "patient_copay": 10.0, "plan_pays": 90.0},
            "CII":    {"covered": True, "tier": "3", "patient_copay": 60.0, "plan_pays": 140.0, "prior_auth_required": True},
            "CIII":   {"covered": True, "tier": "2", "patient_copay": 35.0, "plan_pays": 65.0},
            "CIV":    {"covered": True, "tier": "2", "patient_copay": 35.0, "plan_pays": 65.0},
            "CV":     {"covered": True, "tier": "2", "patient_copay": 35.0, "plan_pays": 65.0},
        },
        "response_code": "A",  # A = Approved
    },
    # Express Scripts -- Medicare Part D
    "004336": {
        "payer_id": "ESI01",
        "payer_name": "Express Scripts Medicare",
        "eligible": True,
        "coverage_type": "MEDICARE_PART_D",
        "lis_level": "2",
        "coverage_gap": False,
        "formulary_by_schedule": {
            "NON_CS": {"covered": True, "tier": "1", "patient_copay": 3.40, "plan_pays": 46.60},
            "CII":    {"covered": True, "tier": "4", "patient_copay": 100.0, "plan_pays": 200.0, "prior_auth_required": True},
            "CIII":   {"covered": True, "tier": "2", "patient_copay": 8.50, "plan_pays": 41.50},
            "CIV":    {"covered": True, "tier": "2", "patient_copay": 8.50, "plan_pays": 41.50},
            "CV":     {"covered": True, "tier": "1", "patient_copay": 3.40, "plan_pays": 26.60},
        },
        "response_code": "A",
    },
    # OptumRx -- Medicaid managed care
    "610011": {
        "payer_id": "OPT01",
        "payer_name": "OptumRx Medicaid",
        "eligible": True,
        "coverage_type": "MEDICAID",
        "lis_level": None,
        "coverage_gap": False,
        "formulary_by_schedule": {
            "NON_CS": {"covered": True, "tier": "1", "patient_copay": 1.00, "plan_pays": 99.0},
            "CII":    {"covered": False, "tier": None, "prior_auth_required": True},
            "CIII":   {"covered": True, "tier": "2", "patient_copay": 3.00, "plan_pays": 47.0, "prior_auth_required": True},
            "CIV":    {"covered": True, "tier": "2", "patient_copay": 3.00, "plan_pays": 47.0},
            "CV":     {"covered": True, "tier": "1", "patient_copay": 1.00, "plan_pays": 29.0},
        },
        "response_code": "A",
    },
    # Ineligible member
    "999999": {
        "payer_id": "UNK99",
        "payer_name": "Unknown Payer",
        "eligible": False,
        "coverage_type": None,
        "lis_level": None,
        "coverage_gap": False,
        "response_code": "R",  # R = Rejected
        "reject_codes": ["60"],  # 60 = Product/Service Not Covered
    },
}

_DEFAULT_SCENARIO = {
    "payer_id": "GEN01",
    "payer_name": "Generic PBM",
    "eligible": True,
    "coverage_type": "COMMERCIAL",
    "lis_level": None,
    "coverage_gap": False,
    "formulary_by_schedule": {
        "NON_CS": {"covered": True, "tier": "1", "patient_copay": 15.0, "plan_pays": 85.0},
        "CII":    {"covered": True, "tier": "3", "patient_copay": 75.0, "plan_pays": 125.0, "prior_auth_required": True},
        "CIII":   {"covered": True, "tier": "2", "patient_copay": 40.0, "plan_pays": 60.0},
        "CIV":    {"covered": True, "tier": "2", "patient_copay": 40.0, "plan_pays": 60.0},
        "CV":     {"covered": True, "tier": "2", "patient_copay": 40.0, "plan_pays": 60.0},
    },
    "response_code": "A",
}


def simulate_eligibility_check(
    bin: str,
    member_id: str,
    drug_ndc: str,
    drug_rxcui: str,
    drug_schedule: str,
    payer_id: str | None = None,
    pcn: str | None = None,
    group_id: str | None = None,
) -> dict[str, Any]:
    """
    Simulate an NCPDP D.0 270/271 eligibility + formulary check.

    Returns a dict shaped like an EligibilityCheck document's fields.
    In production this would call the real PBM via the clearinghouse.
    """
    import uuid
    scenario = _PAYER_SCENARIOS.get(bin, _DEFAULT_SCENARIO)

    if not scenario["eligible"]:
        return {
            "eligible": False,
            "payer_id": scenario["payer_id"],
            "payer_name": scenario["payer_name"],
            "coverage_type": None,
            "formulary": None,
            "dur_alerts": [],
            "lis_level": None,
            "coverage_gap": False,
            "transaction_id": str(uuid.uuid4()),
            "response_code": scenario.get("response_code", "R"),
            "reject_codes": scenario.get("reject_codes", ["60"]),
            "pbm_response_raw": {"bin": bin, "member_id": member_id, "scenario": "ineligible"},
        }

    formulary_table = scenario.get("formulary_by_schedule", {})
    formulary_data = formulary_table.get(drug_schedule, formulary_table.get("NON_CS", {}))

    formulary = {
        "covered": formulary_data.get("covered", True),
        "tier": formulary_data.get("tier"),
        "patient_copay": formulary_data.get("patient_copay"),
        "patient_coinsurance": None,
        "plan_pays": formulary_data.get("plan_pays"),
        "formulary_alt_ndcs": [],
        "step_therapy_required": False,
        "step_therapy_drugs": [],
        "quantity_limit_applies": False,
        "quantity_limit_amount": None,
        "quantity_limit_days": None,
        "prior_auth_required": formulary_data.get("prior_auth_required", False),
        "pa_type_code": "1" if formulary_data.get("prior_auth_required") else None,
    }

    # DUR alerts: simulate a DD (drug-drug) alert for opioid NDCs as example
    dur_alerts = []
    if drug_schedule == "CII" and "oxycodone" in drug_ndc.lower() or drug_rxcui in ("7804",):
        dur_alerts.append({
            "conflict_code": "DD",
            "conflict_desc": "Potential opioid duplicate therapy",
            "severity_code": "2",
            "clinical_significance": "Monitor for additive CNS depression",
            "professional_service_code": "M0",
            "result_of_service": None,
        })

    return {
        "eligible": True,
        "payer_id": scenario["payer_id"],
        "payer_name": scenario["payer_name"],
        "coverage_type": scenario["coverage_type"],
        "formulary": formulary,
        "dur_alerts": dur_alerts,
        "lis_level": scenario.get("lis_level"),
        "coverage_gap": scenario.get("coverage_gap", False),
        "transaction_id": str(uuid.uuid4()),
        "response_code": scenario.get("response_code", "A"),
        "reject_codes": [],
        "pbm_response_raw": {
            "bin": bin,
            "member_id": member_id,
            "drug_ndc": drug_ndc,
            "scenario": "mock_pbm_response",
        },
    }
