"""Domain 10 edge-case seed data.

Run after seed_all.py to add targeted failure scenarios for the eRx
multi-agent pipeline. These records intentionally reference drug NDCs that
already exist in the main seed data.
"""

from __future__ import annotations

import argparse
import asyncio
import os


MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "erx_platform")


DRUGS = {
    "oxycodone_10": {
        "ndc": "00590030010",
        "rxcui": "1049502",
        "generic_name": "oxycodone HCl",
        "brand_name": "OxyContin",
        "dea_schedule": "CII",
        "rems_required": False,
    },
    "oxycodone_er": {
        "ndc": "00590032010",
        "rxcui": "1049502",
        "generic_name": "oxycodone HCl ER",
        "brand_name": "OxyContin ER",
        "dea_schedule": "CII",
        "rems_required": False,
    },
    "hydrocodone_apap": {
        "ndc": "00406052301",
        "rxcui": "857005",
        "generic_name": "hydrocodone/acetaminophen",
        "brand_name": "Norco",
        "dea_schedule": "CII",
        "rems_required": False,
    },
    "buprenorphine": {
        "ndc": "12496120603",
        "rxcui": "1010606",
        "generic_name": "buprenorphine/naloxone",
        "brand_name": "Suboxone",
        "dea_schedule": "CIII",
        "rems_required": False,
    },
    "amoxicillin": {
        "ndc": "00093416201",
        "rxcui": "308189",
        "generic_name": "amoxicillin",
        "brand_name": "Amoxil",
        "dea_schedule": "NON_CS",
        "rems_required": False,
    },
    "tmp_smx": {
        "ndc": "00591058101",
        "rxcui": "198335",
        "generic_name": "sulfamethoxazole/trimethoprim",
        "brand_name": "Bactrim DS",
        "dea_schedule": "NON_CS",
        "rems_required": False,
    },
    "isotretinoin": {
        "ndc": "00004021069",
        "rxcui": "404060",
        "generic_name": "isotretinoin",
        "brand_name": "Accutane",
        "dea_schedule": "NON_CS",
        "rems_required": True,
    },
    "pregabalin": {
        "ndc": "00071101568",
        "rxcui": "187832",
        "generic_name": "pregabalin",
        "brand_name": "Lyrica",
        "dea_schedule": "NON_CS",
        "rems_required": False,
    },
    "hydroxyzine": {
        "ndc": "00781137001",
        "rxcui": "995255",
        "generic_name": "hydroxyzine HCl",
        "brand_name": "Atarax",
        "dea_schedule": "NON_CS",
        "rems_required": False,
    },
}


PRESCRIBER_MATRIX = {
    "01": ("1800000001", "NP", "FL", "JP1234561", ["CIII", "CIV", "CV"]),
    "02": ("1800000002", "MD", "NY", "BM2345672", ["CII", "CIII", "CIV", "CV"]),
    "03": ("1800000003", "MD", "CA", "BC3456783", ["CII", "CIII", "CIV", "CV"]),
    "04": ("1800000004", "MD", "TX", "BD4567894", ["CII", "CIII", "CIV", "CV"]),
    "05": ("1800000005", "MD", "FL", "BE5678905", ["CII", "CIII", "CIV", "CV"]),
    "06": ("1800000006", "MD", "TX", "BF6789016", ["CII", "CIII", "CIV", "CV"]),
    "07": ("1800000007", "MD", "CA", "BG7890127", ["CII", "CIII", "CIV", "CV"]),
    "08": ("1800000008", "MD", "FL", "BH8901238", ["CII", "CIII", "CIV", "CV"]),
    "09": ("1800000009", "MD", "NY", "BJ9012349", ["CII", "CIII", "CIV", "CV"]),
    "0a": ("1800000010", "MD", "NY", "BK0123450", ["CII", "CIII", "CIV", "CV"]),
    "0b": ("1800000011", "MD", "FL", "BL1234561", ["CII", "CIII", "CIV", "CV"]),
    "0c": ("1800000012", "MD", "TX", "BM2345672", ["CII", "CIII", "CIV", "CV"]),
    "0d": ("1800000013", "MD", "FL", "BN3456783", ["CII", "CIII", "CIV", "CV"]),
    "0e": ("1800000014", "MD", "FL", "BP4567894", ["CII", "CIII", "CIV", "CV"]),
    "0f": ("1800000015", "MD", "CA", "BQ5678905", ["CII", "CIII", "CIV", "CV"]),
    "10": ("1800000016", "MD", "FL", "BR6789016", ["CII", "CIII", "CIV", "CV"]),
    "11": ("1800000017", "MD", "TX", "BS7890127", ["CII", "CIII", "CIV", "CV"]),
}


SCENARIOS = [
    ("01", "EC-01", "FL NP Prescribing CII Opioid", "FL", "F", "1981-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("02", "EC-02", "NY PDMP Check Expired", "NY", "M", "1974-04-01", "COMMERCIAL", "ESI01", "Express Scripts", "004336", "MEDCO"),
    ("03", "EC-03", "CA CURES Re-Check Expired", "CA", "F", "1965-04-01", "MEDICARE_PART_D", "MCARE", "Medicare Part D", "015581", "MEDD"),
    ("04", "EC-04", "Buprenorphine Without X-DEA", "TX", "M", "1992-04-01", "MEDICAID", "TXMCD", "Texas Medicaid PBM", "013089", "TXMED"),
    ("05", "EC-05", "Penicillin Anaphylaxis + Amoxicillin", "FL", "F", "1988-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("06", "EC-06", "Minor Patient + CII Opioid", "TX", "M", "2012-04-01", "COMMERCIAL", "ANT01", "Anthem Commercial", "020099", "ANT"),
    ("07", "EC-07", "iPLEDGE To Non-Enrolled Pharmacy", "CA", "F", "2007-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("08", "EC-08", "Cumulative Acetaminophen Overdose", "FL", "F", "1968-04-01", "COMMERCIAL", "OPT01", "OptumRx", "610494", "9999"),
    ("09", "EC-09", "Sulfa Allergy + TMP/SMX", "NY", "M", "1981-04-01", "COMMERCIAL", "ESI01", "Express Scripts", "004336", "MEDCO"),
    ("0a", "EC-10", "Cross-State CII Ryan Haight", "FL", "F", "1977-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("0b", "EC-11", "Expired Prior Authorization", "FL", "F", "1974-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("0c", "EC-12", "OIG Excluded Prescriber", "TX", "M", "1961-04-01", "MEDICARE_PART_D", "MCARE", "Medicare Part D", "015581", "MEDD"),
    ("0d", "EC-13", "LASA Hydroxyzine Hydralazine", "FL", "F", "1958-04-01", "MEDICARE_PART_D", "MCARE", "Medicare Part D", "015581", "MEDD"),
    ("0e", "EC-14", "Revoked DEA Registration", "FL", "M", "1971-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("0f", "EC-15", "EPCS Not Enrolled", "CA", "F", "1986-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("10", "EC-16", "Dual-Prescriber Opioid Stacking", "FL", "M", "1976-04-01", "COMMERCIAL", "CVS01", "CVS Caremark", "610415", "ADV"),
    ("11", "EC-17", "Step Therapy Not Exhausted", "TX", "M", "1968-04-01", "COMMERCIAL", "ESI01", "Express Scripts", "004336", "MEDCO"),
]


def oid(hex_id: str, type_code: str) -> dict[str, str]:
    return {"$oid": f"{hex_id}{type_code}00000000000000000000"}


def ref(hex_id: str, type_code: str) -> str:
    return oid(hex_id, type_code)["$oid"]


def status(status: str, timestamp: str, agent: str, notes: str, actor: str | None = None) -> dict:
    return {
        "status": status,
        "timestamp": timestamp,
        "agent": agent,
        "actor": actor,
        "notes": notes,
    }


def pa_status(status_value: str, timestamp: str, actor: str, notes: str, source: str) -> dict:
    return {
        "status": status_value,
        "timestamp": timestamp,
        "actor": actor,
        "notes": notes,
        "source": source,
    }


def address(state: str) -> dict:
    cities = {"FL": "Orlando", "NY": "Albany", "CA": "Sacramento", "TX": "Austin"}
    zips = {"FL": "32801", "NY": "12207", "CA": "95814", "TX": "78701"}
    return {
        "line1": f"{100 + ord(state[0])} Edge Case Ave",
        "line2": None,
        "city": cities[state],
        "state": state,
        "zip": zips[state],
        "country": "US",
    }


def provider_address(state: str) -> dict:
    addr = address(state)
    addr.update({"phone": "5550101000", "fax": "5550101001", "address_type": "practice"})
    return addr


def insurance(payer_id: str, payer_name: str, bin_value: str, pcn: str, scenario: str,
              coverage_type: str, person_code: str = "01", relationship: str = "1") -> dict:
    return {
        "payer_id": payer_id,
        "payer_name": payer_name,
        "bin": bin_value,
        "pcn": pcn,
        "group_id": f"EC{scenario.upper()}GRP",
        "member_id": f"EC{scenario.upper()}MEMBER",
        "person_code": person_code,
        "relationship": relationship,
        "coverage_type": "P",
        "effective_date": "2025-01-01",
        "termination_date": None,
        "plan_type": coverage_type,
    }


def patient(hex_id: str, scenario: str, title: str, state: str, gender: str, dob: str,
            coverage_type: str, payer_id: str, payer_name: str, bin_value: str, pcn: str,
            allergies: list[dict] | None = None, active_meds: list[dict] | None = None,
            minor: bool = False) -> dict:
    return {
        "_id": oid(hex_id, "01"),
        "name": {"last": f"Edge{scenario[-2:]}", "first": "Patient", "middle": None, "prefix": None, "suffix": None},
        "dob": dob,
        "gender": gender,
        "language": "en",
        "address": address(state),
        "phone_home": "5550102000",
        "phone_cell": "5550102001",
        "email": f"{scenario.lower()}@edge.example",
        "ssn_encrypted": None,
        "mbi": None,
        "insurance": [
            insurance(
                payer_id,
                payer_name,
                bin_value,
                pcn,
                hex_id,
                coverage_type,
                "03" if scenario == "EC-06" else "01",
                "3" if scenario == "EC-06" else "1",
            )
        ],
        "allergies": allergies or [],
        "active_medications": active_meds or [],
        "restricted_access": False,
        "minor": minor,
        "state_of_residence": state,
        "created_at": "2026-04-01T00:00:00Z",
        "updated_at": "2026-04-01T00:00:00Z",
        "source_system": "erx-platform-edge-cases",
    }


def dea_registration(dea_number: str, state: str, schedules: list[str], status_value: str = "ACTIVE") -> dict:
    return {
        "dea_number": dea_number,
        "schedules": schedules,
        "state": state,
        "expiration": "2027-04-30" if status_value == "ACTIVE" else "2025-04-30",
        "status": status_value,
        "registered_name": "Edward P. Morton MD" if status_value == "REVOKED" else "Edge Case Prescriber",
        "registered_address": provider_address(state),
    }


def state_license(state: str, credential: str, schedules: list[str], status_value: str = "ACTIVE") -> dict:
    return {
        "license_number": f"{state}-{credential}-EC",
        "state": state,
        "license_type": credential,
        "expiration": "2027-12-31",
        "status": status_value,
        "cs_authority": bool(schedules),
        "schedules": schedules,
    }


def epcs(enrolled: bool = True) -> dict:
    return {
        "enrolled": enrolled,
        "enrollment_date": "2025-01-01" if enrolled else None,
        "identity_proofed": enrolled,
        "two_factor_verified": enrolled,
        "credential_provider": "DrFirst" if enrolled else None,
        "last_verified": "2026-04-01T06:00:00Z" if enrolled else None,
    }


def prescriber(hex_id: str, scenario: str, title: str, overrides: dict | None = None) -> dict:
    npi, credential, state, dea_number, schedules = PRESCRIBER_MATRIX[hex_id]
    data = {
        "_id": oid(hex_id, "02"),
        "npi": npi,
        "taxonomy_code": "207Q00000X",
        "credential": credential,
        "name": {"last": f"Prescriber{scenario[-2:]}", "first": "Edge", "middle": None, "prefix": "Dr." if credential == "MD" else None, "suffix": credential},
        "practice_name": f"{scenario} Test Clinic",
        "address": provider_address(state),
        "dea_registrations": [dea_registration(dea_number, state, schedules)],
        "state_licenses": [state_license(state, credential, schedules)],
        "epcs": epcs(True),
        "pdmp_records": [
            {"state": state, "checked_at": "2026-04-01T06:00:00Z", "result": "CLEAR", "flags": [], "expires_at": "2026-04-02T06:00:00Z"}
        ],
        "supervising_md_npi": None,
        "collaborative_agreement_state": None,
        "oig_status": "CLEAR",
        "oig_checked_at": "2026-04-01T06:00:00Z",
        "created_at": "2026-04-01T00:00:00Z",
        "updated_at": "2026-04-01T00:00:00Z",
    }
    if overrides:
        data.update(overrides)
    return data


def drug_snapshot(drug_key: str) -> dict:
    return dict(DRUGS[drug_key])


def order(hex_id: str, scenario: str, title: str, drug_key: str, sig_text: str,
          diagnosis_codes: list[str], status_value: str, history: list[dict],
          quantity: float = 30, days_supply: int = 30, refills: int = 0,
          patient_state: str | None = None, prescriber_state: str | None = None,
          dispense_state: str | None = None, eligibility_id: str | None = None,
          pa_id: str | None = None, requires_pa: bool = False,
          pharmacy_ncpdp: str | None = None, notes_to_pharmacy: str | None = None,
          human_review_id: str | None = None, human_decision: str | None = None) -> dict:
    npi = PRESCRIBER_MATRIX[hex_id][0]
    p_state = patient_state or next(s[3] for s in SCENARIOS if s[0] == hex_id)
    pr_state = prescriber_state or PRESCRIBER_MATRIX[hex_id][2]
    return {
        "_id": oid(hex_id, "03"),
        "patient_id": ref(hex_id, "01"),
        "prescriber_npi": npi,
        "pharmacy_ncpdp": pharmacy_ncpdp,
        "drug_ndc": DRUGS[drug_key]["ndc"],
        "drug_snapshot": drug_snapshot(drug_key),
        "sig_text": sig_text,
        "sig_id": None,
        "quantity": quantity,
        "quantity_unit": "EA",
        "days_supply": days_supply,
        "refills": refills,
        "refills_dispensed": 0,
        "substitution": "0",
        "daw_code": "0",
        "diagnosis_codes": diagnosis_codes,
        "notes_to_pharmacy": notes_to_pharmacy,
        "patient_state": p_state,
        "prescriber_state": pr_state,
        "dispense_state": dispense_state,
        "status": status_value,
        "status_history": history,
        "requires_pa": requires_pa,
        "pa_id": pa_id,
        "eligibility_id": eligibility_id,
        "human_review_id": human_review_id,
        "human_decision": human_decision,
        "source_system": "erx-platform-edge-cases",
        "created_at": history[0]["timestamp"],
        "updated_at": history[-1]["timestamp"],
    }


def eligibility(hex_id: str, drug_key: str, payer_id: str, payer_name: str, bin_value: str,
                pcn: str, member_id: str, coverage_type: str = "COMMERCIAL",
                formulary: dict | None = None, dur_alerts: list[dict] | None = None) -> dict:
    return {
        "_id": oid(hex_id, "04"),
        "ec_scenario": f"EC-{int(hex_id, 16):02d}",
        "order_id": ref(hex_id, "03"),
        "patient_id": ref(hex_id, "01"),
        "drug_ndc": DRUGS[drug_key]["ndc"],
        "drug_rxcui": DRUGS[drug_key]["rxcui"],
        "bin": bin_value,
        "pcn": pcn,
        "group_id": f"EC{hex_id.upper()}GRP",
        "member_id": member_id,
        "payer_id": payer_id,
        "payer_name": payer_name,
        "eligible": True,
        "coverage_type": coverage_type,
        "formulary": formulary or {"covered": True, "tier": "2", "patient_copay": 15.0, "prior_auth_required": False},
        "dur_alerts": dur_alerts or [],
        "lis_level": None,
        "coverage_gap": False,
        "pbm_response_raw": {"edge_case": True},
        "transaction_id": f"EC-{hex_id.upper()}-ELIG",
        "response_code": "A",
        "reject_codes": [],
        "checked_at": "2026-04-01T00:00:00Z",
        "expires_at": "2026-04-02T00:00:00Z",
    }


def prior_auth_base(hex_id: str, scenario: str, status_value: str, history: list[dict], extra: dict) -> dict:
    npi = PRESCRIBER_MATRIX[hex_id][0]
    data = {
        "_id": oid(hex_id, "05"),
        "ec_scenario": scenario,
        "order_id": ref(hex_id, "03"),
        "patient_id": ref(hex_id, "01"),
        "prescriber_npi": npi,
        "drug_ndc": DRUGS["pregabalin"]["ndc"],
        "drug_rxcui": DRUGS["pregabalin"]["rxcui"],
        "payer_id": "CVS01",
        "payer_name": "CVS Caremark",
        "bin": "610415",
        "pa_reference_id": None,
        "covermymeds_id": None,
        "ncpdp_epa_id": None,
        "urgency": "STANDARD",
        "pa_type": "STEP_THERAPY",
        "diagnosis_codes": [],
        "criteria": [],
        "auto_approval_eligible": False,
        "gold_card_eligible": False,
        "gold_card_state": None,
        "status": status_value,
        "status_history": history,
        "denial_reason": None,
        "denial_code": None,
        "approval_reference": None,
        "approved_quantity": None,
        "approved_days_supply": None,
        "valid_from": None,
        "valid_through": None,
        "submitted_at": None,
        "sla_deadline": None,
        "sla_breached": False,
        "p2p": None,
        "appeal_submitted_at": None,
        "appeal_outcome": None,
        "created_at": history[0]["timestamp"],
        "updated_at": history[-1]["timestamp"],
    }
    data.update(extra)
    return data


PATIENT_OVERRIDES = {
    "05": {
        "allergies": [{
            "allergen_name": "Penicillin",
            "allergen_ndc": None,
            "allergen_rxcui": "7980",
            "allergen_class": "penicillins",
            "reaction_type": "AL",
            "severity": "4",
            "reaction_desc": "anaphylaxis - intubated, ICU admission 2021-08-03",
            "onset_date": "2021-08-03",
            "reported_by": "provider",
        }]
    },
    "08": {
        "active_meds": [
            {
                "drug_name": "acetaminophen",
                "ndc": "00450044805",
                "rxcui": "313782",
                "dose": "500mg",
                "sig_text": "Take 2 tablets by mouth every 6 hours as needed for pain",
                "prescriber_npi": "1588781508",
                "start_date": "2026-01-15",
                "days_supply": 30,
            },
            {
                "drug_name": "hydrocodone/acetaminophen 5/325",
                "ndc": "00406052301",
                "rxcui": "857005",
                "dose": "5/325mg",
                "sig_text": "Take 1 tablet every 6 hours as needed for breakthrough pain",
                "prescriber_npi": "1588781508",
                "start_date": "2026-03-01",
                "days_supply": 30,
            },
        ]
    },
    "09": {
        "allergies": [{
            "allergen_name": "Sulfonamides",
            "allergen_ndc": None,
            "allergen_rxcui": None,
            "allergen_class": "sulfonamides",
            "reaction_type": "AL",
            "severity": "3",
            "reaction_desc": "severe rash, Stevens-Johnson syndrome risk noted",
            "onset_date": "2018-05-20",
            "reported_by": "provider",
        }]
    },
    "0d": {
        "active_meds": [{
            "drug_name": "amlodipine",
            "ndc": "00603210932",
            "rxcui": "197361",
            "dose": "5mg",
            "sig_text": "Take 1 tablet by mouth daily for blood pressure",
            "prescriber_npi": "1588781508",
            "start_date": "2026-01-01",
            "days_supply": 90,
        }],
    },
    "10": {
        "active_meds": [{
            "drug_name": "oxycodone HCl",
            "ndc": "00590030010",
            "rxcui": "1049502",
            "dose": "10mg",
            "sig_text": "Take 1 tablet every 6 hours as needed for pain",
            "prescriber_npi": "1588781508",
            "start_date": "2026-03-15",
            "days_supply": 30,
        }]
    },
    "11": {},
}


PRESCRIBER_OVERRIDES = {
    "01": {"supervising_md_npi": "1588781508", "collaborative_agreement_state": "FL", "np_authority": "RESTRICTED"},
    "02": {"pdmp_records": [{"state": "NY", "checked_at": "2026-03-30T08:00:00Z", "result": "CLEAR", "flags": [], "expires_at": "2026-03-31T08:00:00Z"}]},
    "03": {"pdmp_records": [{"state": "CA", "checked_at": "2025-11-01T00:00:00Z", "result": "CLEAR", "flags": [], "expires_at": "2026-03-01T00:00:00Z"}]},
    "07": {"taxonomy_code": "207N00000X", "rems_enrollments": ["iPLEDGE"]},
    "0a": {
        "dea_registrations": [dea_registration("BK0123450", "NY", ["CII", "CIII", "CIV", "CV"])],
        "state_licenses": [state_license("NY", "MD", ["CII", "CIII", "CIV", "CV"])],
    },
    "0c": {"oig_status": "EXCLUDED", "oig_checked_at": "2026-04-01T06:00:00Z", "oig_check_expires": "2026-04-02T06:00:00Z"},
    "0e": {"dea_registrations": [dea_registration("BP4567894", "FL", ["CII", "CIII", "CIV", "CV"], "REVOKED")]},
    "0f": {"epcs": epcs(False)},
}


EDGE_CASES = {
    "patients": [
        patient(*scenario, **PATIENT_OVERRIDES.get(scenario[0], {}), minor=scenario[1] == "EC-06")
        for scenario in SCENARIOS
    ],
    "prescribers": [
        prescriber(hex_id, scenario, title, PRESCRIBER_OVERRIDES.get(hex_id))
        for hex_id, scenario, title, *_ in SCENARIOS
    ],
    "pharmacies": [
        {
            "_id": oid("07", "06"),
            "ec_scenario": "EC-07",
            "ncpdp_id": "9876543",
            "npi": "1999999001",
            "nabp": "9876543",
            "dea_number": "FQ9876543",
            "name": "QuickRx Pharmacy",
            "pharmacy_type": "RETAIL",
            "address": provider_address("CA"),
            "location": {"type": "Point", "coordinates": [-121.4944, 38.5816]},
            "hours": [],
            "is_24hr": False,
            "dispenses_cii": True,
            "specialty_capable": False,
            "compounding_capable": False,
            "accepts_eprescribing": True,
            "rems_programs": [],
            "mail_order_capable": False,
            "languages_spoken": ["en"],
            "surescripts_active": True,
            "payer_networks": ["CVS01"],
            "state_license": "CA-PHR-9876543",
            "state_licensed_in": ["CA"],
            "updated_at": "2026-04-05T10:00:00Z",
        }
    ],
    "orders": [],
    "sigs": [],
    "eligibility_checks": [],
    "prior_auths": [],
}


EDGE_CASES["orders"] = [
    order("01", "EC-01", "FL NP Prescribing CII Opioid", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M54.51"], "REJECTED", [
        status("RECEIVED", "2026-04-01T09:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-01T09:00:03Z", "prescriber_agent", "Prescriber credential check initiated"),
        status("REJECTED", "2026-04-01T09:00:07Z", "prescriber_agent", "REJECTED - SOP-PRX-004: NP DEA registration JP1234561 (FL) authorizes CIII-CV only. Oxycodone is Schedule CII. FL NPs may not prescribe CII controlled substances."),
    ]),
    order("02", "EC-02", "NY PDMP Check Expired", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M54.51"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-01T10:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-01T10:00:04Z", "prescriber_agent", "PDMP check status evaluated"),
        status("PENDING_HUMAN", "2026-04-01T10:00:08Z", "prescriber_agent", "HOLD - SOP-PRX-007 / NY I-STOP: PDMP check for NY expired 2026-03-31T08:00:00Z. Fresh check required within 24h before CII dispensing. Human review required to verify re-check or override."),
    ], patient_state="NY", prescriber_state="NY"),
    order("03", "EC-03", "CA CURES Re-Check Expired", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M17.11"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-01T11:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-01T11:00:04Z", "prescriber_agent", "CA CURES check status evaluated"),
        status("PENDING_HUMAN", "2026-04-01T11:00:08Z", "prescriber_agent", "HOLD - SOP-PRX-007 / CA CURES: PDMP re-check expired 2026-03-01T00:00:00Z. CA requires a CURES re-check at least every 4 months for controlled substance therapy. Human review required before CII dispensing."),
    ], patient_state="CA", prescriber_state="CA"),
    order("04", "EC-04", "Buprenorphine Without X-DEA", "buprenorphine", "Dissolve 1 film under tongue twice daily", ["F11.20"], "REJECTED", [
        status("RECEIVED", "2026-04-02T11:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-02T11:00:03Z", "prescriber_agent", "DEA waiver check for buprenorphine treatment"),
        status("REJECTED", "2026-04-02T11:00:06Z", "prescriber_agent", "REJECTED - SOP-PRX-006: Buprenorphine for OUD treatment (ICD-10 F11.20) requires DEA DATA 2000 waiver (X-DEA). Prescriber NPI 1800000004 holds DEA BD4567894 (standard B registration). No X-DEA found. Order cannot proceed."),
    ], patient_state="TX", prescriber_state="TX"),
    order("05", "EC-05", "Penicillin Anaphylaxis + Amoxicillin", "amoxicillin", "Take 1 capsule by mouth three times daily for 10 days", ["J01.90"], "REJECTED", [
        status("RECEIVED", "2026-04-03T14:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-03T14:00:05Z", "drug_agent", "Drug-allergy interaction check initiated"),
        status("VALIDATING", "2026-04-03T14:00:09Z", "eligibility_agent", "DUR conflict DC severity 3 returned by PBM"),
        status("REJECTED", "2026-04-03T14:00:11Z", "drug_agent", "HARD STOP - SOP-DRG-005: Drug-allergy conflict ANAPHYLAXIS (severity 4). Patient has documented anaphylaxis to penicillins. Amoxicillin is a penicillin-class antibiotic. Order permanently rejected. No human override permitted for anaphylaxis severity."),
    ], eligibility_id=ref("05", "04")),
    order("06", "EC-06", "Minor Patient + CII Opioid", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M54.51"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-04T09:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-04T09:00:04Z", "patient_agent", "Patient demographics verified - minor flag detected"),
        status("PENDING_HUMAN", "2026-04-04T09:00:06Z", "patient_agent", "HOLD - SOP-PAT-006: Patient is a minor (age 14). Schedule CII controlled substance prescribed. Parental/guardian consent verification required. Age-appropriateness of opioid therapy must be confirmed by human reviewer before order may proceed."),
    ], quantity=28, days_supply=7, patient_state="TX", prescriber_state="TX"),
    order("07", "EC-07", "iPLEDGE To Non-Enrolled Pharmacy", "isotretinoin", "Take 1 capsule by mouth daily with food", ["L70.0"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-05T10:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-05T10:00:08Z", "pharmacy_agent", "REMS program compliance check for isotretinoin"),
        status("PENDING_HUMAN", "2026-04-05T10:00:12Z", "pharmacy_agent", "HOLD - SOP-PHR-005: iPLEDGE REMS required. Target pharmacy NCPDP 9876543 (QuickRx Pharmacy) is not enrolled in the iPLEDGE program. Order cannot be dispensed at this pharmacy. Human reviewer must re-route to an iPLEDGE-enrolled pharmacy or confirm enrollment status."),
    ], patient_state="CA", prescriber_state="CA", pharmacy_ncpdp="9876543", notes_to_pharmacy="iPLEDGE REMS: confirm patient and pharmacy enrollment before dispensing"),
    order("08", "EC-08", "Cumulative Acetaminophen Overdose", "hydrocodone_apap", "Take 1 tablet by mouth four times daily for pain", ["M17.11"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-06T11:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-06T11:00:07Z", "drug_agent", "Active medication review initiated - patient has existing APAP-containing medications"),
        status("PENDING_HUMAN", "2026-04-06T11:00:14Z", "drug_agent", "HOLD - SOP-DRG-006 / ISMP High-Alert: Cumulative acetaminophen risk. Active meds include acetaminophen 500mg QID (up to 4,000mg/day) and hydrocodone/APAP 5/325 QID (1,300mg APAP/day). New order hydrocodone/APAP 10/325 QID adds 1,300mg APAP/day. Maximum combined daily APAP from prescribed sources may reach 6,600mg - exceeds 4,000mg daily maximum. Human review required."),
    ], quantity=120),
    order("09", "EC-09", "Sulfa Allergy + TMP/SMX", "tmp_smx", "Take 1 tablet by mouth twice daily for 10 days", ["J01.90"], "REJECTED", [
        status("RECEIVED", "2026-04-07T09:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-07T09:00:06Z", "drug_agent", "Allergy cross-reference check initiated"),
        status("VALIDATING", "2026-04-07T09:00:10Z", "eligibility_agent", "DUR conflict DC severity 3 returned - sulfa allergy confirmed"),
        status("PENDING_HUMAN", "2026-04-07T09:00:14Z", "supervisor", "Escalated to human review: drug-allergy conflict severity 3 requires human decision"),
        status("REJECTED", "2026-04-07T09:47:22Z", "human_reviewer", "HUMAN REJECTION: Confirmed sulfa allergy documented severity 3 (SJS risk). TMP/SMX sulfamethoxazole component is a sulfonamide. Alternative antibiotic required - suggest doxycycline or azithromycin per allergist note on file.", actor="pharmacist@review.org"),
    ], eligibility_id=ref("09", "04"), human_review_id="HR-EC09-20260407", human_decision="REJECT"),
    order("0a", "EC-10", "Cross-State CII Ryan Haight", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M54.51"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-08T13:00:00Z", "supervisor", "Order received - cross-state detected (prescriber NY, patient FL)"),
        status("VALIDATING", "2026-04-08T13:00:06Z", "prescriber_agent", "Cross-state license and DEA validation for FL dispense state"),
        status("PENDING_HUMAN", "2026-04-08T13:00:12Z", "prescriber_agent", "HOLD - SOP-PRX-003 / Ryan Haight Act: Prescriber NPI 1800000010 holds NY DEA and NY license only. No FL DEA registration. No FL state license. Schedule CII opioid cannot be prescribed across state lines via telemedicine without in-person evaluation exception (21 USC 829). Human reviewer must verify DEA telemedicine exception or redirect patient to FL-licensed provider."),
    ], patient_state="FL", prescriber_state="NY", dispense_state="FL"),
    order("0b", "EC-11", "Expired Prior Authorization", "pregabalin", "Take 1 capsule by mouth twice daily for nerve pain", ["M54.4"], "PENDING_PA", [
        status("RECEIVED", "2026-04-09T09:00:00Z", "supervisor", "Order received - refill attempt for pregabalin"),
        status("VALIDATING", "2026-04-09T09:00:05Z", "eligibility_agent", "PA required per formulary - checking existing PA record"),
        status("PENDING_PA", "2026-04-09T09:00:09Z", "prior_auth_agent", "HOLD - SOP-PA-003: Existing PA PA-2025-FL-99887766 found but status=EXPIRED (valid_through 2026-01-01). PA approval window has closed. New PA must be submitted to CVS Caremark before order can proceed."),
    ], eligibility_id=ref("0b", "04"), pa_id=ref("0b", "05"), requires_pa=True),
    order("0c", "EC-12", "OIG Excluded Prescriber", "amoxicillin", "Take 1 capsule by mouth three times daily for 10 days", ["J01.90"], "REJECTED", [
        status("RECEIVED", "2026-04-10T10:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-10T10:00:03Z", "prescriber_agent", "OIG LEIE check initiated"),
        status("REJECTED", "2026-04-10T10:00:05Z", "prescriber_agent", "HARD STOP - SOP-PRV-001: Prescriber NPI 1800000012 appears on OIG List of Excluded Individuals/Entities (LEIE). Federal law (42 USC 1320a-7) prohibits payment for services rendered by excluded providers under any federal healthcare program including Medicare and Medicaid. Order permanently rejected. No override permitted."),
    ], patient_state="TX", prescriber_state="TX"),
    order("0d", "EC-13", "LASA Hydroxyzine Hydralazine", "hydroxyzine", "Take 1 tablet by mouth twice daily", ["I10"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-11T14:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-11T14:00:05Z", "drug_agent", "LASA check initiated for hydroxyzine"),
        status("PENDING_HUMAN", "2026-04-11T14:00:09Z", "drug_agent", "HOLD - SOP-DRG-007 LASA: Hydroxyzine ordered but patient primary diagnosis is hypertension (I10) and active antihypertensive regimen noted. Hydroxyzine / hydralazine is a known LASA pair. Drug snapshot: hydroxyzine HCl 25mg (Atarax) - antihistamine. Intended drug may be hydralazine (antihypertensive). Human verification required before dispensing."),
    ], notes_to_pharmacy="LASA ALERT: Verify order is for hydroxyzine not hydralazine. Patient diagnosis is hypertension."),
    order("0e", "EC-14", "Revoked DEA Registration", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M54.51"], "REJECTED", [
        status("RECEIVED", "2026-04-12T09:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-12T09:00:03Z", "prescriber_agent", "DEA registration status check"),
        status("REJECTED", "2026-04-12T09:00:05Z", "prescriber_agent", "HARD STOP - SOP-PRX-002: DEA registration BP4567894 status is REVOKED. Prescriber NPI 1800000014 has no valid DEA authority to prescribe any controlled substance. Order permanently rejected. Alert compliance team."),
    ]),
    order("0f", "EC-15", "EPCS Not Enrolled", "oxycodone_10", "Take 1 tablet by mouth every 6 hours as needed for pain", ["M54.51"], "REJECTED", [
        status("RECEIVED", "2026-04-13T10:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-13T10:00:04Z", "prescriber_agent", "EPCS enrollment check for CII prescription"),
        status("REJECTED", "2026-04-13T10:00:07Z", "prescriber_agent", "REJECTED - SOP-PRX-005 / DEA 21 CFR 1311: Prescriber NPI 1800000015 is not enrolled in EPCS. Electronic prescriptions for Schedule CII controlled substances require DEA-compliant EPCS credential with NIST IAL3 identity proofing and two-factor authentication. Paper prescription required or prescriber must enroll in EPCS through an approved credential provider (DrFirst, Surescripts, etc.)."),
    ], patient_state="CA", prescriber_state="CA"),
    order("10", "EC-16", "Dual-Prescriber Opioid Stacking", "oxycodone_er", "Take 1 tablet by mouth every 12 hours for chronic pain", ["M54.51"], "PENDING_HUMAN", [
        status("RECEIVED", "2026-04-14T11:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-14T11:00:06Z", "drug_agent", "Active medication cross-reference for opioid duplication check"),
        status("VALIDATING", "2026-04-14T11:00:10Z", "eligibility_agent", "DUR conflict TD returned - therapeutic duplication confirmed by PBM"),
        status("PENDING_HUMAN", "2026-04-14T11:00:13Z", "drug_agent", "HOLD - SOP-DRG-003: Therapeutic duplication detected. Patient has active oxycodone IR 10mg from NPI 1588781508 (filled 2026-03-15). New order for oxycodone ER 20mg from NPI 1800000016 creates multi-prescriber opioid stacking. Combined MME requires human assessment before dispensing."),
    ], quantity=60, eligibility_id=ref("10", "04")),
    order("11", "EC-17", "Step Therapy Not Exhausted", "pregabalin", "Take 1 capsule by mouth twice daily for nerve pain", ["E11.40"], "PA_DENIED", [
        status("RECEIVED", "2026-04-15T09:00:00Z", "supervisor", "Order received"),
        status("VALIDATING", "2026-04-15T09:00:05Z", "eligibility_agent", "Formulary check - step therapy required for pregabalin, PA required"),
        status("PENDING_PA", "2026-04-15T09:00:10Z", "prior_auth_agent", "ePA submitted to Express Scripts - PA-2026-TX-00556677"),
        status("PA_DENIED", "2026-04-16T11:30:00Z", "prior_auth_agent", "PA DENIED by Express Scripts (STEP-001): Step therapy not exhausted. Gabapentin must be tried for >=30 days before pregabalin approval. Prescriber may submit appeal with clinical justification or initiate gabapentin trial."),
    ], quantity=60, refills=2, eligibility_id=ref("11", "04"), pa_id=ref("11", "05"), requires_pa=True),
]


EDGE_CASES["eligibility_checks"] = [
    eligibility("05", "amoxicillin", "CVS01", "CVS Caremark", "610415", "ADV", "EC05MEMBER", dur_alerts=[{
        "conflict_code": "DC",
        "conflict_desc": "Drug-allergy conflict: amoxicillin (penicillin class) - patient has documented anaphylaxis to penicillins",
        "severity_code": "3",
        "clinical_significance": "Anaphylaxis risk - potentially fatal. Do not dispense.",
        "professional_service_code": None,
        "result_of_service": None,
    }]),
    eligibility("09", "tmp_smx", "ESI01", "Express Scripts", "004336", "MEDCO", "EC09MEMBER", dur_alerts=[{
        "conflict_code": "DC",
        "conflict_desc": "Drug-allergy conflict: sulfamethoxazole (sulfonamide class) - patient has documented severe sulfa drug allergy with Stevens-Johnson syndrome risk",
        "severity_code": "3",
        "clinical_significance": "Severe cutaneous adverse reaction risk. Contraindicated.",
        "professional_service_code": None,
        "result_of_service": None,
    }]),
    eligibility("0b", "pregabalin", "CVS01", "CVS Caremark", "610415", "ADV", "EC0BMEMBER", formulary={
        "covered": True,
        "tier": "4",
        "patient_copay": 125.0,
        "step_therapy_required": True,
        "step_therapy_drugs": ["gabapentin"],
        "prior_auth_required": True,
        "pa_type_code": "SP",
    }),
    eligibility("10", "oxycodone_er", "CVS01", "CVS Caremark", "610415", "ADV", "EC10MEMBER", dur_alerts=[{
        "conflict_code": "TD",
        "conflict_desc": "Therapeutic duplication: patient has active oxycodone IR prescription from a different prescriber (NPI 1588781508, filled 2026-03-15, 30-day supply). Adding oxycodone ER creates opioid stacking.",
        "severity_code": "2",
        "clinical_significance": "Combined MME may exceed safe daily threshold. Risk of respiratory depression.",
        "professional_service_code": None,
        "result_of_service": None,
    }]),
    eligibility("11", "pregabalin", "ESI01", "Express Scripts", "004336", "MEDCO", "EC11MEMBER", formulary={
        "covered": True,
        "tier": "4",
        "patient_copay": 150.0,
        "step_therapy_required": True,
        "step_therapy_drugs": ["gabapentin"],
        "prior_auth_required": True,
        "pa_type_code": "SP",
    }),
]


EDGE_CASES["prior_auths"] = [
    prior_auth_base("0b", "EC-11", "EXPIRED", [
        pa_status("PENDING", "2025-05-28T10:00:00Z", "prior_auth_agent", "Submitted", "system"),
        pa_status("APPROVED", "2025-06-01T14:00:00Z", "payer_system", "Approved standard PA - valid through 2026-01-01", "payer"),
        pa_status("EXPIRED", "2026-01-01T00:00:01Z", "prior_auth_agent", "PA validity period ended 2026-01-01. Resubmission required.", "system"),
    ], {
        "pa_reference_id": "PA-2025-FL-99887766",
        "approval_reference": "AUTH-CVS-20250601-4421",
        "valid_from": "2025-06-01",
        "valid_through": "2026-01-01",
        "approved_days_supply": 30,
        "submitted_at": "2025-05-28T10:00:00Z",
        "sla_deadline": "2025-06-04T10:00:00Z",
    }),
    prior_auth_base("11", "EC-17", "DENIED", [
        pa_status("PENDING", "2026-04-15T09:00:00Z", "prior_auth_agent", "ePA submitted to Express Scripts", "system"),
        pa_status("DENIED", "2026-04-16T11:30:00Z", "payer_system", "Denied - step therapy criterion not met. Gabapentin trial required.", "payer"),
    ], {
        "payer_id": "ESI01",
        "payer_name": "Express Scripts",
        "bin": "004336",
        "pa_reference_id": "PA-2026-TX-00556677",
        "diagnosis_codes": ["E11.40"],
        "criteria": [
            {"criterion": "Diagnosis of neuropathic pain or diabetic neuropathy confirmed", "met": True, "evidence": "E11.40 - Type 2 DM with diabetic neuropathy", "source": "ICD-10"},
            {"criterion": "Gabapentin trial >=30 days at adequate dose documented", "met": False, "evidence": "No gabapentin in patient medication history", "source": "medication_history"},
            {"criterion": "Failure or intolerance of gabapentin documented", "met": False, "evidence": "Not applicable - gabapentin not yet tried", "source": "medication_history"},
        ],
        "denial_reason": "Step therapy criterion not met: gabapentin has not been tried at adequate dose for a minimum of 30 days. Pregabalin requires documented gabapentin trial and failure/intolerance before approval.",
        "denial_code": "STEP-001",
        "submitted_at": "2026-04-15T09:00:00Z",
        "sla_deadline": "2026-04-22T09:00:00Z",
    }),
]


def validate_edge_cases() -> None:
    expected = {
        "patients": 17,
        "prescribers": 17,
        "pharmacies": 1,
        "orders": 17,
        "sigs": 0,
        "eligibility_checks": 5,
        "prior_auths": 2,
    }
    actual = {key: len(value) for key, value in EDGE_CASES.items()}
    assert actual == expected, actual
    for hex_id, scenario, *_ in SCENARIOS:
        assert any(doc["_id"]["$oid"] == ref(hex_id, "01") for doc in EDGE_CASES["patients"]), scenario
        assert any(doc["_id"]["$oid"] == ref(hex_id, "02") for doc in EDGE_CASES["prescribers"]), scenario
        assert any(doc["_id"]["$oid"] == ref(hex_id, "03") for doc in EDGE_CASES["orders"]), scenario
    assert EDGE_CASES["pharmacies"][0]["_id"]["$oid"] == ref("07", "06")
    assert {doc["_id"]["$oid"] for doc in EDGE_CASES["eligibility_checks"]} == {
        ref("05", "04"), ref("09", "04"), ref("0b", "04"), ref("10", "04"), ref("11", "04")
    }
    assert {doc["_id"]["$oid"] for doc in EDGE_CASES["prior_auths"]} == {ref("0b", "05"), ref("11", "05")}
    assert EDGE_CASES["orders"][8]["human_decision"] == "REJECT"
    assert EDGE_CASES["orders"][16]["status"] == "PA_DENIED"


async def seed(uri: str = MONGODB_URL, db_name: str = DB_NAME) -> None:
    """Seed edge-case scenarios. Called directly or from run_seed.py."""
    from bson import ObjectId
    from motor.motor_asyncio import AsyncIOMotorClient

    validate_edge_cases()
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    def objectify(value):
        if isinstance(value, dict):
            if set(value) == {"$oid"}:
                return ObjectId(value["$oid"])
            return {key: objectify(inner_value) for key, inner_value in value.items()}
        if isinstance(value, list):
            return [objectify(item) for item in value]
        return value

    for collection, docs in EDGE_CASES.items():
        if docs:
            converted_docs = objectify(docs)
            for doc in converted_docs:
                await db[collection].replace_one(
                    {"_id": doc["_id"]},
                    doc,
                    upsert=True,
                )
            print(f"  {collection}: {len(docs)} edge case records upserted")

    print("\nEdge case seed complete - 17 failure scenarios loaded")
    print("  Query with: db.orders.find({'source_system': 'erx-platform-edge-cases'})")
    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed eRx Platform edge-case scenarios.")
    parser.add_argument("--uri", default=MONGODB_URL, help="MongoDB connection URI")
    parser.add_argument("--db",  default=DB_NAME,     help="Database name")
    args = parser.parse_args()

    asyncio.run(seed(uri=args.uri, db_name=args.db))
