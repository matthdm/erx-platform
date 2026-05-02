"""
Seed data for Domain 8: Eligibility.

The prompt's volume table contains overlapping result types. This module keeps
the primary coverage buckets exact, then layers PA, step therapy, quantity
limit, Medicare/LIS, coverage gap, and DUR edge cases on top.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


PAYERS = [
    ("610415", "ADV", "GRP98765", "CVS01", "CVS Caremark", "COMMERCIAL"),
    ("003858", "A4", "BCBS2026", "ESI01", "Express Scripts", "COMMERCIAL"),
    ("610502", "MEDDADV", "PDP4455", "CMSD01", "SilverScript Medicare Part D", "MEDICARE_PART_D"),
    ("004336", "MCAIDADV", "MCDTX01", "TXMCD", "Texas Medicaid Vendor Drug", "MEDICAID"),
    ("610014", "TRI", "DODA001", "DOD01", "TRICARE Pharmacy Program", "TRICARE"),
    ("610011", "IRX", "UHC2026", "OPT01", "OptumRx", "COMMERCIAL"),
]

NON_MEDICARE_PAYERS = [payer for payer in PAYERS if payer[5] != "MEDICARE_PART_D"]

DRUGS = [
    ("00093416201", "723", "lisinopril"),
    ("65862059805", "6809", "metformin"),
    ("68180051303", "617320", "atorvastatin"),
    ("00093015001", "314076", "omeprazole"),
    ("00093720110", "197361", "amoxicillin"),
    ("00173068220", "745752", "Advair Diskus"),
    ("00002442102", "860975", "Januvia"),
    ("00002143380", "1991302", "Ozempic"),
    ("00024592501", "1114198", "Eliquis"),
    ("00006027731", "993541", "Xarelto"),
    ("00597015230", "1599555", "Entresto"),
    ("00074210001", "1157529", "Humira"),
    ("50242021501", "1657213", "Repatha"),
    ("00069030730", "1665093", "Ibrance"),
    ("00002075201", "1991311", "Trulicity"),
    ("00006053601", "1049630", "Oxycodone/APAP"),
    ("00054017713", "197591", "alprazolam"),
    ("00172540960", "197699", "nitrofurantoin"),
    ("00071015523", "1049502", "isotretinoin"),
    ("00406055201", "1049621", "hydrocodone/APAP"),
]

ALT_NDCS = [
    ["00093505801", "68180047903"],
    ["65862000805", "16729018201", "00093073301"],
    ["68180047903", "60505025708"],
    ["00054023525", "57237022105"],
    ["00143988701", "65862001201", "00093226401"],
]


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _amount_cents(value: float | None) -> str | None:
    if value is None:
        return None
    return str(int(round(value * 100)))


def _dur(code: str, desc: str, severity: str, significance: str) -> dict:
    service = "M0" if severity == "3" else "P0"
    result = "1B" if code in {"HD", "TD"} else "1A"
    if code == "DD":
        service = "MA"
    return {
        "conflict_code": code,
        "conflict_desc": desc,
        "severity_code": severity,
        "clinical_significance": significance,
        "professional_service_code": service,
        "result_of_service": result,
    }


DUR_BY_ORDER = {
    4: [_dur("DD", "Major drug-drug interaction: opioid plus benzodiazepine combination.", "3", "Concurrent CNS depressants increase respiratory depression and overdose risk.")],
    12: [_dur("DD", "Major drug-drug interaction: opioid plus benzodiazepine combination.", "3", "Avoid combination or document risk mitigation and naloxone counseling.")],
    52: [_dur("DD", "Major drug-drug interaction: opioid plus benzodiazepine combination.", "3", "Specialty claim returned hard DUR review for opioid/benzodiazepine overlap.")],
    66: [_dur("DD", "Major drug-drug interaction: opioid plus benzodiazepine combination.", "3", "PBM requires prescriber consultation before approval.")],
    71: [_dur("DD", "Major drug-drug interaction: opioid plus benzodiazepine combination.", "3", "Quantity limit PA returned major CNS depressant interaction warning.")],
    7: [_dur("DC", "Drug-allergy conflict: documented penicillin-class allergy.", "3", "Patient allergy record indicates severe beta-lactam reaction.")],
    30: [_dur("DC", "Drug-allergy conflict: sulfonamide-class allergy on file.", "2", "Pharmacist review recommended before dispensing.")],
    56: [_dur("DC", "Drug-allergy conflict: documented allergy to preferred formulary class.", "2", "Alternative NDCs supplied for payer review.")],
    9: [_dur("TD", "Therapeutic duplication: active medication in same anticoagulant class.", "2", "Duplicate anticoagulant therapy increases bleeding risk.")],
    33: [_dur("TD", "Therapeutic duplication: current GLP-1 agonist therapy already active.", "2", "Verify discontinuation of prior agent before filling.")],
    45: [_dur("TD", "Therapeutic duplication: duplicate statin therapy detected.", "2", "Therapy overlap should be resolved before dispensing.")],
    73: [_dur("TD", "Therapeutic duplication: patient already taking same therapeutic class.", "2", "Quantity limit exception requires medication reconciliation.")],
    14: [_dur("HD", "High dose alert: prescribed dose exceeds usual maintenance range.", "2", "Confirm dose and renal adjustment before fill.")],
    47: [_dur("HD", "High dose alert: daily dose above payer safety threshold.", "2", "Dose reduction or prescriber confirmation recommended.")],
    74: [_dur("HD", "High dose alert: quantity and sig imply excessive daily exposure.", "2", "PA override requires documented clinical rationale.")],
    21: [_dur("PG", "Drug-pregnancy alert: teratogenic medication risk.", "3", "Pregnancy status must be verified before dispensing.")],
    50: [_dur("PG", "Drug-pregnancy alert: teratogenic medication risk.", "3", "REMS counseling and pregnancy test documentation required.")],
    19: [_dur("PA", "Drug-age alert: Beers Criteria medication for elderly patient.", "2", "Use caution in older adults due to fall and cognitive risk.")],
    39: [_dur("PA", "Drug-age alert: elderly patient safety warning.", "2", "Lower dose or alternative therapy may be appropriate.")],
}


def _coverage_bucket(i: int) -> tuple[bool, str | None, float | None, float | None]:
    if i <= 25:
        copays = [0.0, 2.0, 3.0, 5.0, 7.5, 10.0, 12.0, 15.0]
        return True, "1", copays[(i - 1) % len(copays)], None
    if i <= 40:
        copays = [25.0, 30.0, 35.0, 40.0, 45.0, 50.0]
        return True, "2", copays[(i - 26) % len(copays)], None
    if i <= 50:
        copays = [55.0, 60.0, 70.0, 80.0, 90.0, 100.0]
        return True, "3", copays[(i - 41) % len(copays)], None
    if i <= 55:
        copays = [125.0, 175.0, 225.0, 275.0, 300.0]
        return True, "4", copays[i - 51], None
    if i <= 65:
        return False, None, None, None
    copays = [95.0, 110.0, 125.0, 150.0, 175.0, 200.0, 225.0, 250.0, 275.0, 300.0]
    return True, "5", copays[(i - 66) % len(copays)], None


def _formulary(i: int, eligible: bool, tier: str | None, copay: float | None, coinsurance: float | None) -> dict:
    step_required = 66 <= i <= 70
    quantity_limit = 71 <= i <= 75
    prior_auth = 51 <= i <= 55 or 66 <= i <= 70 or 71 <= i <= 72
    alt_ndcs = ALT_NDCS[i % len(ALT_NDCS)] if (not eligible or i in {28, 42, 56, 60, 66, 69, 72}) else []

    if not eligible:
        return {
            "covered": False,
            "tier": None,
            "patient_copay": None,
            "patient_coinsurance": None,
            "plan_pays": None,
            "formulary_alt_ndcs": alt_ndcs,
            "step_therapy_required": False,
            "step_therapy_drugs": [],
            "quantity_limit_applies": False,
            "quantity_limit_amount": None,
            "quantity_limit_days": None,
            "prior_auth_required": False,
            "pa_type_code": None,
        }

    step_drugs = []
    if step_required:
        step_drugs = ["metformin", "sitagliptin"] if i == 66 else ["generic preferred agent", "preferred brand agent"]
    return {
        "covered": True,
        "tier": tier,
        "patient_copay": copay,
        "patient_coinsurance": coinsurance,
        "plan_pays": None if copay is None else round(max(4.5, (45 + i * 3.65) - copay), 2),
        "formulary_alt_ndcs": alt_ndcs,
        "step_therapy_required": step_required,
        "step_therapy_drugs": step_drugs,
        "quantity_limit_applies": quantity_limit,
        "quantity_limit_amount": 30.0 if quantity_limit else None,
        "quantity_limit_days": 30 if quantity_limit else None,
        "prior_auth_required": prior_auth,
        "pa_type_code": "SP" if tier in {"4", "5"} and prior_auth else ("PA" if prior_auth else None),
    }


def _pbm_raw(status: str, copay: float | None, reject_codes: list[str], i: int) -> dict:
    response = {
        "transaction_response_status": status,
        "patient_pay_amount": _amount_cents(copay),
        "ingredient_cost_paid": _amount_cents(None if copay is None else max(0.0, 42.50 + i - copay)),
        "dispensing_fee_paid": "200",
        "authorization_number": f"AUTH{i:06d}" if status == "P" else None,
    }
    if reject_codes:
        response["reject_code"] = reject_codes[0]
        response["reject_message"] = "Formulary not covered"
    return {key: value for key, value in response.items() if value is not None}


def _build_checks() -> list[dict]:
    checks: list[dict] = []
    base = datetime(2025, 6, 20, 14, 25, 30, tzinfo=timezone.utc)

    for i in range(1, 81):
        payer = NON_MEDICARE_PAYERS[(i - 1) % len(NON_MEDICARE_PAYERS)]
        if 16 <= i <= 22 or 38 <= i <= 40:
            payer = PAYERS[2]
        if i in {1, 2, 3}:
            payer = PAYERS[3]

        eligible, tier, copay, coinsurance = _coverage_bucket(i)
        lis_level = None
        coverage_gap = i in {38, 39, 40}

        if i in {16, 17, 18}:
            lis_level = "1"
            copay = [0.0, 1.25, 2.5][[16, 17, 18].index(i)]
        elif i in {19, 20}:
            lis_level = "2"
            copay = 4.15
        elif i in {21, 22}:
            lis_level = "3"
            copay = 8.3
        if coverage_gap:
            copay = None
            coinsurance = 0.25

        formulary = _formulary(i, eligible, tier, copay, coinsurance)
        if coverage_gap:
            formulary["patient_coinsurance"] = 0.25
            formulary["patient_copay"] = None
            formulary["plan_pays"] = 185.0 + i

        response_code = "R" if not eligible else ("P" if formulary["prior_auth_required"] else "A")
        reject_codes = ["511-FB"] if not eligible else []
        checked = base + timedelta(minutes=7 * (i - 1))
        drug = DRUGS[(i - 1) % len(DRUGS)]

        checks.append(
            {
                "_id": {"$oid": f"507f1f77bcf86cd799439{0x80 + i - 1:03x}"},
                "order_id": f"507f1f77bcf86cd799439{60 + i:03d}",
                "patient_id": f"6650f1a9d2c4b7e8a9{((i - 1) % 60):06x}",
                "drug_ndc": drug[0],
                "drug_rxcui": drug[1],
                "bin": payer[0],
                "pcn": payer[1],
                "group_id": payer[2],
                "member_id": f"U{202600000 + i:09d}",
                "payer_id": payer[3],
                "payer_name": payer[4],
                "eligible": eligible,
                "coverage_type": payer[5],
                "formulary": formulary,
                "dur_alerts": DUR_BY_ORDER.get(i, []),
                "lis_level": lis_level,
                "coverage_gap": coverage_gap,
                "pbm_response_raw": _pbm_raw(response_code, formulary["patient_copay"], reject_codes, i),
                "transaction_id": f"TXN-20250620-{1200 + i:06d}",
                "response_code": response_code,
                "reject_codes": reject_codes,
                "checked_at": _iso(checked),
                "expires_at": _iso(checked + timedelta(hours=24)),
            }
        )
    return checks


ELIGIBILITY_CHECKS = _build_checks()


def _validate() -> None:
    assert len(ELIGIBILITY_CHECKS) == 80
    assert [doc["order_id"] for doc in ELIGIBILITY_CHECKS] == [f"507f1f77bcf86cd799439{60 + i:03d}" for i in range(1, 81)]
    assert sum(not doc["eligible"] for doc in ELIGIBILITY_CHECKS) == 10
    assert sum(doc["formulary"]["tier"] == "1" for doc in ELIGIBILITY_CHECKS if doc["eligible"]) == 25
    assert sum(doc["formulary"]["tier"] == "2" for doc in ELIGIBILITY_CHECKS if doc["eligible"]) == 15
    assert sum(doc["formulary"]["tier"] == "3" for doc in ELIGIBILITY_CHECKS if doc["eligible"]) == 10
    assert sum(doc["formulary"]["tier"] == "4" for doc in ELIGIBILITY_CHECKS if doc["eligible"]) == 5
    assert sum(doc["formulary"]["prior_auth_required"] for doc in ELIGIBILITY_CHECKS) == 12
    assert sum(doc["formulary"]["step_therapy_required"] for doc in ELIGIBILITY_CHECKS) == 5
    assert sum(doc["formulary"]["quantity_limit_applies"] for doc in ELIGIBILITY_CHECKS) == 5
    assert sum(doc["coverage_type"] == "MEDICARE_PART_D" for doc in ELIGIBILITY_CHECKS) == 10
    assert sum(doc["coverage_gap"] for doc in ELIGIBILITY_CHECKS) == 3
    counts: dict[str, int] = {}
    for doc in ELIGIBILITY_CHECKS:
        for alert in doc["dur_alerts"]:
            counts[alert["conflict_code"]] = counts.get(alert["conflict_code"], 0) + 1
    assert counts["DD"] == 5
    assert counts["DC"] == 3
    assert counts["TD"] == 4
    assert counts["HD"] == 3
    assert counts["PG"] == 2
    assert counts["PA"] == 2


_validate()
