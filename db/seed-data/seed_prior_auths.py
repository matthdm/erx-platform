"""Seed data for Domain 9: Prior Authorization.

The prompt asks for 35 PriorAuth documents. Some requested distribution rows
overlap and the status counts exceed 35, so this file prioritizes 35 valid
documents while covering all required edge cases explicitly.
"""

from copy import deepcopy


PAYERS = [
    ("ESI01", "Express Scripts", "004336"),
    ("CVS01", "CVS Caremark", "610591"),
    ("OPT01", "OptumRx", "610494"),
    ("ANT01", "Anthem Commercial", "020099"),
    ("HUM01", "Humana Medicare Advantage", "015581"),
    ("MCDTX", "Texas Medicaid PBM", "013089"),
]

PRESCRIBERS = [
    # All MDs with full DEA authority — valid against seed_prescribers.py
    "1234567893",  # MD Patel,   FL
    "1831192848",  # MD Garcia,  FL
    "1900000039",  # MD Bennett, TX
    "1900000088",  # MD Chen,    CA
    "1900000138",  # MD Rosen,   NY
    "1900000054",  # MD Walker,  TX
]


def order_oid(n: int) -> str:
    """1-based order number → ObjectId string matching seed_orders._oid(n)."""
    return f"507f1f77bcf86cd799439{60 + n:03d}"


def patient_oid(n: int) -> str:
    """1-based patient number → ObjectId string matching seed_patients._oid(n-1)."""
    return f"6650f1a9d2c4b7e8a9{n - 1:06x}"

DRUGS = {
    "adalimumab": ("00074055402", "1655840", "SPECIALTY", ["M05.79"]),
    "aripiprazole": ("59148000913", "352308", "DRUG", ["F31.9"]),
    "pregabalin": ("00071101668", "607018", "STEP_THERAPY", ["G62.9"]),
    "oxycodone_er": ("59011041010", "1049502", "DRUG", ["G89.4"]),
    "isotretinoin": ("00115231208", "404060", "DRUG", ["L70.0"]),
    "empagliflozin": ("00597015230", "1545653", "STEP_THERAPY", ["E11.65"]),
    "teclistamab": ("57894045001", "2666947", "SPECIALTY", ["C90.00"]),
}


def oid(index):
    return {"$oid": f"507f1f77bcf86cd799439{90 + index:03d}"}


def cmm(index):
    return f"CMM-{index:08x}"[-12:]


def epa(index):
    return f"EPA-{index:011d}A"


def pa_ref(state, index):
    return f"PA-2025-{state}-{index:08d}"


def auth_ref(payer_id, date_text, index):
    return f"AUTH-{payer_id}-{date_text}-{8000 + index}"


def event(status, timestamp, actor, notes, source="system"):
    return {
        "status": status,
        "timestamp": timestamp,
        "actor": actor,
        "notes": notes,
        "source": source,
    }


def p2p(requested=None, scheduled=None, completed=None, outcome=None):
    return {
        "requested_at": requested,
        "scheduled_at": scheduled,
        "completed_at": completed,
        "payer_contact": "Dr. Elaine Shah, payer medical director, 555-0174" if requested else None,
        "outcome": outcome,
    }


def criteria_for(drug_key, outcome="met"):
    criteria = {
        "adalimumab": [
            ("Diagnosis RA or Crohn's confirmed by specialist", True, "M05.79", "ICD-10"),
            ("Tried >=2 conventional DMARDs for >=3 months each", True, "methotrexate 6mo, hydroxychloroquine 4mo", "clinical_note"),
            ("No active TB or untreated latent TB", True, "TB test negative 2026-01-10", "lab_result"),
            ("Physician attestation of medical necessity", True, "attestation_doc_ref_pa", "prescriber"),
        ],
        "aripiprazole": [
            ("Diagnosis schizophrenia or bipolar disorder", True, "F31.9", "ICD-10"),
            ("Tried >=1 first-generation antipsychotic", True, "haloperidol discontinued for EPS", "clinical_note"),
            ("Dose within plan limit", True, "15 mg daily", "prescriber"),
        ],
        "pregabalin": [
            ("Diagnosis supports neuropathic pain", True, "G62.9", "ICD-10"),
            ("Tried gabapentin for >=30 days", True, "gabapentin 300 mg TID for 45 days", "claim_history"),
            ("Renal dose reviewed", True, "eGFR 72 mL/min", "lab_result"),
        ],
        "oxycodone_er": [
            ("Chronic pain diagnosis documented", True, "G89.4", "ICD-10"),
            ("Tried non-opioid therapy", True, "NSAID and PT trial documented", "clinical_note"),
            ("Not on duplicative long-acting opioid therapy", True, "PDMP reviewed 2026-02-05", "prescriber"),
        ],
        "isotretinoin": [
            ("Severe nodular acne documented", True, "L70.0", "ICD-10"),
            ("Tried two topical courses", True, "tretinoin and benzoyl peroxide failures", "clinical_note"),
            ("iPLEDGE enrollment active", True, "iPLEDGE ID verified", "prescriber"),
        ],
        "empagliflozin": [
            ("Type 2 diabetes diagnosis confirmed", True, "E11.65", "ICD-10"),
            ("Tried metformin for >=90 days", True, "metformin 1000 mg BID for 120 days", "claim_history"),
            ("A1C greater than 7.5 percent", True, "A1C 8.4 percent on 2026-01-15", "lab_result"),
        ],
        "teclistamab": [
            ("Relapsed or refractory multiple myeloma documented", True, "C90.00", "ICD-10"),
            ("Prior exposure to proteasome inhibitor, IMiD, and anti-CD38 antibody", True, "bortezomib, lenalidomide, daratumumab", "oncology_note"),
            ("BCMA REMS enrollment verified before dispensing", True, "REMS auth REMS-BCMA-2026-0042", "prescriber"),
            ("Inpatient monitoring plan documented for CRS/ICANS risk", True, "72h monitoring order on file", "clinical_note"),
        ],
    }
    rows = deepcopy(criteria[drug_key])
    if outcome == "medical_necessity_gap":
        rows[0] = (rows[0][0], False, None, None)
    if outcome == "step_gap":
        rows[1] = (rows[1][0], False, "No qualifying step-therapy claim found", "claim_history")
    if outcome == "incomplete":
        rows[-1] = (rows[-1][0], False, None, None)
    return [
        {"criterion": name, "met": met, "evidence": evidence, "source": source}
        for name, met, evidence, source in rows
    ]


def build(index, *, order, patient, drug_key, payer_index, state, status, submitted_at,
          sla_deadline, updated_at, urgency="STANDARD", criteria_outcome="met",
          auto=False, gold_state=None, ref=True, approval=False, approved_quantity=None,
          approved_days_supply=None, valid_from=None, valid_through=None,
          denial_reason=None, denial_code=None, history_notes=None, p2p_data=None,
          appeal_submitted_at=None, appeal_outcome=None, covermymeds=True,
          ncpdp=True, breached=False):
    payer_id, payer_name, bin_number = PAYERS[payer_index % len(PAYERS)]
    ndc, rxcui, pa_type, diagnoses = DRUGS[drug_key]
    status_history = [event("PENDING", submitted_at, "prior_auth_agent", "PA submitted to payer")]
    if history_notes:
        status_history.extend(history_notes)
    elif status != "PENDING":
        status_history.append(event(status, updated_at, "payer_system", f"PA {status.lower()}", "payer"))

    return {
        "_id": oid(index),
        "order_id": order,
        "patient_id": patient,
        "prescriber_npi": PRESCRIBERS[index % len(PRESCRIBERS)],
        "drug_ndc": ndc,
        "drug_rxcui": rxcui,
        "payer_id": payer_id,
        "payer_name": payer_name,
        "bin": bin_number,
        "pa_reference_id": pa_ref(state, 120000 + index) if ref else None,
        "covermymeds_id": cmm(0xA8F3D2C0 + index) if covermymeds else None,
        "ncpdp_epa_id": epa(1234567890 + index) if ncpdp else None,
        "urgency": urgency,
        "pa_type": pa_type,
        "diagnosis_codes": diagnoses,
        "criteria": criteria_for(drug_key, criteria_outcome),
        "auto_approval_eligible": auto,
        "gold_card_eligible": gold_state is not None,
        "gold_card_state": gold_state,
        "status": status,
        "status_history": status_history,
        "denial_reason": denial_reason,
        "denial_code": denial_code,
        "approval_reference": auth_ref(payer_id, updated_at[:10].replace("-", ""), index) if approval else None,
        "approved_quantity": approved_quantity,
        "approved_days_supply": approved_days_supply,
        "valid_from": valid_from,
        "valid_through": valid_through,
        "submitted_at": submitted_at,
        "sla_deadline": sla_deadline,
        "sla_breached": breached,
        "p2p": p2p_data,
        "appeal_submitted_at": appeal_submitted_at,
        "appeal_outcome": appeal_outcome,
        "created_at": submitted_at,
        "updated_at": updated_at,
    }


CASES = [
    # 8 auto approvals, all criteria met and approved within 4 hours.
    dict(order=order_oid(1),  patient=patient_oid(1),  drug_key="adalimumab",    payer_index=0, state="FL", status="APPROVED",  submitted_at="2026-01-06T09:00:00Z", sla_deadline="2026-01-13T09:00:00Z", updated_at="2026-01-06T11:20:00Z", auto=True, approval=True, approved_days_supply=30, valid_from="2026-01-06", valid_through="2027-01-06", history_notes=[event("APPROVED", "2026-01-06T11:20:00Z", "payer_system", "Auto-approved: all criteria met", "payer")]),
    dict(order=order_oid(2),  patient=patient_oid(2),  drug_key="empagliflozin", payer_index=1, state="TX", status="APPROVED",  submitted_at="2026-01-07T12:10:00Z", sla_deadline="2026-01-14T12:10:00Z", updated_at="2026-01-07T13:05:00Z", auto=True, approval=True, approved_days_supply=90, valid_from="2026-01-07", valid_through="2027-01-07", history_notes=[event("APPROVED", "2026-01-07T13:05:00Z", "payer_system", "Auto-approved: step therapy and A1C criteria matched", "payer")]),
    dict(order=order_oid(3),  patient=patient_oid(3),  drug_key="pregabalin",    payer_index=2, state="CA", status="APPROVED",  submitted_at="2026-01-08T08:30:00Z", sla_deadline="2026-01-15T08:30:00Z", updated_at="2026-01-08T10:00:00Z", auto=True, approval=True, approved_days_supply=30, valid_from="2026-01-08", valid_through="2027-01-08", history_notes=[event("APPROVED", "2026-01-08T10:00:00Z", "payer_system", "Auto-approved: gabapentin trial verified", "payer")]),
    dict(order=order_oid(4),  patient=patient_oid(4),  drug_key="aripiprazole",  payer_index=3, state="NY", status="APPROVED",  submitted_at="2026-01-09T15:00:00Z", sla_deadline="2026-01-16T15:00:00Z", updated_at="2026-01-09T17:45:00Z", auto=True, approval=True, approved_days_supply=30, valid_from="2026-01-09", valid_through="2027-01-09", history_notes=[event("APPROVED", "2026-01-09T17:45:00Z", "payer_system", "Auto-approved: diagnosis and prior antipsychotic claim verified", "payer")]),
    dict(order=order_oid(5),  patient=patient_oid(5),  drug_key="isotretinoin",  payer_index=4, state="WA", status="APPROVED",  submitted_at="2026-01-10T10:00:00Z", sla_deadline="2026-01-17T10:00:00Z", updated_at="2026-01-10T13:25:00Z", auto=True, approval=True, approved_days_supply=30, valid_from="2026-01-10", valid_through="2026-07-10", history_notes=[event("APPROVED", "2026-01-10T13:25:00Z", "payer_system", "Auto-approved: iPLEDGE and topical failures verified", "payer")]),
    dict(order=order_oid(6),  patient=patient_oid(6),  drug_key="oxycodone_er",  payer_index=5, state="TX", status="APPROVED",  submitted_at="2026-01-11T09:15:00Z", sla_deadline="2026-01-18T09:15:00Z", updated_at="2026-01-11T12:00:00Z", auto=True, approval=True, approved_quantity=60.0, approved_days_supply=30, valid_from="2026-01-11", valid_through="2026-04-11", history_notes=[event("APPROVED", "2026-01-11T12:00:00Z", "payer_system", "Auto-approved with quantity limit: approved 60 tablets instead of requested 90", "payer")]),
    dict(order=order_oid(7),  patient=patient_oid(7),  drug_key="adalimumab",    payer_index=0, state="CO", status="APPROVED",  submitted_at="2026-01-12T08:00:00Z", sla_deadline="2026-01-15T08:00:00Z", updated_at="2026-01-12T09:30:00Z", urgency="EXPEDITED", auto=True, approval=True, approved_days_supply=30, valid_from="2026-01-12", valid_through="2027-01-12", history_notes=[event("APPROVED", "2026-01-12T09:30:00Z", "payer_system", "Auto-approved: expedited clinical match", "payer")]),
    dict(order=order_oid(8),  patient=patient_oid(8),  drug_key="empagliflozin", payer_index=1, state="AR", status="APPROVED",  submitted_at="2026-01-13T07:30:00Z", sla_deadline="2026-01-20T07:30:00Z", updated_at="2026-01-13T08:15:00Z", auto=True, approval=True, approved_days_supply=90, valid_from="2026-01-13", valid_through="2027-01-13", history_notes=[event("APPROVED", "2026-01-13T08:15:00Z", "payer_system", "Auto-approved: all criteria met", "payer")]),

    # 6 payer-review approvals, including P2P approved, appeal approved x2, BCMA REMS, and urgent same-day approvals.
    dict(order=order_oid(9),  patient=patient_oid(9),  drug_key="teclistamab",   payer_index=2, state="MA", status="APPROVED",  submitted_at="2026-02-01T09:00:00Z", sla_deadline="2026-02-04T09:00:00Z", updated_at="2026-02-02T14:10:00Z", urgency="EXPEDITED", approval=True, approved_days_supply=28, valid_from="2026-02-02", valid_through="2026-08-02", history_notes=[event("APPROVED", "2026-02-02T14:10:00Z", "human:oncology.reviewer@payer.com", "Manual approval for BCMA REMS drug after strict REMS and monitoring criteria review", "payer")]),
    dict(order=order_oid(10), patient=patient_oid(10), drug_key="adalimumab",    payer_index=3, state="IL", status="APPROVED",  submitted_at="2026-02-02T10:30:00Z", sla_deadline="2026-02-09T10:30:00Z", updated_at="2026-02-05T16:00:00Z", approval=True, approved_days_supply=30, valid_from="2026-02-05", valid_through="2027-02-05", p2p_data=p2p("2026-02-03T12:00:00Z", "2026-02-05T15:30:00Z", "2026-02-05T15:55:00Z", "APPROVED"), history_notes=[event("APPROVED", "2026-02-05T16:00:00Z", "human:reviewer@payer.com", "Approved after peer-to-peer clarified DMARD failures", "payer")]),
    dict(order=order_oid(11), patient=patient_oid(11), drug_key="isotretinoin",  payer_index=4, state="AZ", status="APPROVED",  submitted_at="2026-02-03T08:45:00Z", sla_deadline="2026-02-10T08:45:00Z", updated_at="2026-02-08T11:20:00Z", approval=True, approved_days_supply=30, valid_from="2026-02-08", valid_through="2026-08-08", appeal_submitted_at="2026-02-05T10:00:00Z", appeal_outcome="APPROVED", history_notes=[event("DENIED", "2026-02-04T13:00:00Z", "payer_system", "Initial denial: missing iPLEDGE proof", "payer"), event("APPROVED", "2026-02-08T11:20:00Z", "human:reviewer@payer.com", "Appeal approved after iPLEDGE documentation received", "payer")]),
    dict(order=order_oid(12), patient=patient_oid(12), drug_key="pregabalin",    payer_index=5, state="WV", status="APPROVED",  submitted_at="2026-02-04T13:00:00Z", sla_deadline="2026-02-11T13:00:00Z", updated_at="2026-02-09T09:40:00Z", approval=True, approved_days_supply=30, valid_from="2026-02-09", valid_through="2027-02-09", appeal_submitted_at="2026-02-06T09:30:00Z", appeal_outcome="APPROVED", history_notes=[event("DENIED", "2026-02-05T16:15:00Z", "payer_system", "Initial denial: gabapentin trial not located", "payer"), event("APPROVED", "2026-02-09T09:40:00Z", "human:reviewer@payer.com", "Appeal approved after outside pharmacy history was attached", "payer")]),
    dict(order=order_oid(13), patient=patient_oid(13), drug_key="oxycodone_er",  payer_index=0, state="FL", status="APPROVED",  submitted_at="2026-02-10T06:00:00Z", sla_deadline="2026-02-11T06:00:00Z", updated_at="2026-02-10T14:35:00Z", urgency="URGENT", approval=True, approved_quantity=60.0, approved_days_supply=30, valid_from="2026-02-10", valid_through="2026-05-10", history_notes=[event("APPROVED", "2026-02-10T14:35:00Z", "human:reviewer@payer.com", "URGENT life-threatening cancer pain bridge approved same day with quantity limit", "payer")]),
    dict(order=order_oid(14), patient=patient_oid(14), drug_key="aripiprazole",  payer_index=1, state="CA", status="APPROVED",  submitted_at="2026-02-11T09:00:00Z", sla_deadline="2026-02-12T09:00:00Z", updated_at="2026-02-11T18:00:00Z", urgency="URGENT", approval=True, approved_days_supply=30, valid_from="2026-02-11", valid_through="2026-05-11", history_notes=[event("APPROVED", "2026-02-11T18:00:00Z", "human:reviewer@payer.com", "URGENT approval same day due to acute psychiatric destabilization risk", "payer")]),

    # 3 gold-card exemptions — no ePA submitted, no PA reference number.
    dict(order=order_oid(15), patient=patient_oid(15), drug_key="adalimumab",    payer_index=5, state="TX", status="APPROVED",  submitted_at="2026-02-12T10:00:00Z", sla_deadline="2026-02-12T10:00:00Z", updated_at="2026-02-12T10:05:00Z", gold_state="TX", ref=False, covermymeds=False, ncpdp=False, approval=True, valid_from="2026-02-12", valid_through="2027-02-12", approved_days_supply=30, history_notes=[event("APPROVED", "2026-02-12T10:05:00Z", "prior_auth_agent", "Gold card exemption applied under TX HB 3812 2025; 12-month group practice approval rate satisfied", "system")]),
    dict(order=order_oid(16), patient=patient_oid(16), drug_key="pregabalin",    payer_index=3, state="AR", status="APPROVED",  submitted_at="2026-02-13T11:00:00Z", sla_deadline="2026-02-13T11:00:00Z", updated_at="2026-02-13T11:04:00Z", gold_state="AR", ref=False, covermymeds=False, ncpdp=False, approval=True, valid_from="2026-02-13", valid_through="2027-02-13", approved_days_supply=30, history_notes=[event("APPROVED", "2026-02-13T11:04:00Z", "prior_auth_agent", "Gold card exemption applied: AR 12-month look-back and >=90 percent approval rate met", "system")]),
    dict(order=order_oid(17), patient=patient_oid(17), drug_key="teclistamab",   payer_index=4, state="LA", status="APPROVED",  submitted_at="2026-02-14T09:30:00Z", sla_deadline="2026-02-14T09:30:00Z", updated_at="2026-02-14T09:36:00Z", gold_state="LA", ref=False, covermymeds=False, ncpdp=False, approval=True, valid_from="2026-02-14", valid_through="2026-08-14", approved_days_supply=28, history_notes=[event("APPROVED", "2026-02-14T09:36:00Z", "prior_auth_agent", "Gold card exemption applied for LA specialty drug rule", "system")]),

    # Denials: medical necessity and step therapy, including incomplete criteria and P2P upheld denial.
    dict(order=order_oid(18), patient=patient_oid(18), drug_key="adalimumab",    payer_index=0, state="GA", status="DENIED",    submitted_at="2026-03-01T09:00:00Z", sla_deadline="2026-03-08T09:00:00Z", updated_at="2026-03-03T10:00:00Z", criteria_outcome="medical_necessity_gap", denial_reason="Diagnosis did not support medical necessity for requested biologic", denial_code="MN001", history_notes=[event("DENIED", "2026-03-03T10:00:00Z", "payer_system", "Denied: diagnosis criterion not met", "payer")]),
    dict(order=order_oid(19), patient=patient_oid(19), drug_key="isotretinoin",  payer_index=1, state="NV", status="DENIED",    submitted_at="2026-03-02T13:00:00Z", sla_deadline="2026-03-09T13:00:00Z", updated_at="2026-03-04T15:10:00Z", criteria_outcome="incomplete", denial_reason="Incomplete criteria: iPLEDGE enrollment evidence missing", denial_code="MN014", history_notes=[event("DENIED", "2026-03-04T15:10:00Z", "payer_system", "Denied: iPLEDGE evidence missing", "payer")]),
    dict(order=order_oid(20), patient=patient_oid(20), drug_key="teclistamab",   payer_index=2, state="MI", status="DENIED",    submitted_at="2026-03-03T08:00:00Z", sla_deadline="2026-03-06T08:00:00Z", updated_at="2026-03-05T12:00:00Z", urgency="EXPEDITED", criteria_outcome="medical_necessity_gap", denial_reason="BCMA REMS specialty criteria incomplete; oncology diagnosis and monitoring plan not sufficient", denial_code="MN301", history_notes=[event("DENIED", "2026-03-05T12:00:00Z", "human:reviewer@payer.com", "Denied: strict REMS criteria not fully satisfied", "payer")]),
    dict(order=order_oid(21), patient=patient_oid(21), drug_key="oxycodone_er",  payer_index=3, state="OH", status="DENIED",    submitted_at="2026-03-04T11:20:00Z", sla_deadline="2026-03-11T11:20:00Z", updated_at="2026-03-07T09:00:00Z", criteria_outcome="incomplete", denial_reason="Non-opioid therapy documentation missing", denial_code="MN022", p2p_data=p2p("2026-03-05T14:00:00Z", "2026-03-07T08:30:00Z", "2026-03-07T08:55:00Z", "UPHELD_DENIAL"), appeal_submitted_at="2026-03-08T10:00:00Z", appeal_outcome="UPHELD_DENIAL", history_notes=[event("DENIED", "2026-03-04T18:00:00Z", "payer_system", "Initial denial: non-opioid therapy documentation missing", "payer"), event("DENIED", "2026-03-07T09:00:00Z", "human:reviewer@payer.com", "P2P completed; denial upheld", "payer")]),
    dict(order=order_oid(22), patient=patient_oid(22), drug_key="pregabalin",    payer_index=4, state="WY", status="DENIED",    submitted_at="2026-03-05T10:00:00Z", sla_deadline="2026-03-12T10:00:00Z", updated_at="2026-03-06T16:30:00Z", criteria_outcome="step_gap", denial_reason="Step therapy not completed: gabapentin trial required before pregabalin", denial_code="ST101", history_notes=[event("DENIED", "2026-03-06T16:30:00Z", "payer_system", "Denied: step therapy prerequisite not met", "payer")]),
    dict(order=order_oid(23), patient=patient_oid(23), drug_key="empagliflozin", payer_index=5, state="TX", status="DENIED",    submitted_at="2026-03-06T09:45:00Z", sla_deadline="2026-03-13T09:45:00Z", updated_at="2026-03-07T14:20:00Z", criteria_outcome="step_gap", denial_reason="Step therapy not completed: metformin trial less than 90 days", denial_code="ST202", history_notes=[event("DENIED", "2026-03-07T14:20:00Z", "payer_system", "Denied: metformin duration below plan requirement", "payer")]),
    dict(order=order_oid(24), patient=patient_oid(24), drug_key="aripiprazole",  payer_index=0, state="PA", status="DENIED",    submitted_at="2026-03-07T12:15:00Z", sla_deadline="2026-03-14T12:15:00Z", updated_at="2026-03-09T10:30:00Z", criteria_outcome="step_gap", denial_reason="Step therapy not completed: first-generation antipsychotic trial absent", denial_code="ST303", history_notes=[event("DENIED", "2026-03-09T10:30:00Z", "payer_system", "Denied: required first-generation antipsychotic trial not found", "payer")]),

    # Appealing, P2P scheduled.
    dict(order=order_oid(25), patient=patient_oid(25), drug_key="adalimumab",    payer_index=1, state="NC", status="APPEALING", submitted_at="2026-03-12T09:00:00Z", sla_deadline="2026-03-19T09:00:00Z", updated_at="2026-03-16T10:00:00Z", denial_reason="DMARD history incomplete on initial submission", denial_code="MN040", p2p_data=p2p("2026-03-15T09:00:00Z", "2026-03-18T15:00:00Z"), appeal_submitted_at="2026-03-16T10:00:00Z", history_notes=[event("DENIED", "2026-03-14T12:00:00Z", "payer_system", "Initial denial: DMARD history incomplete", "payer"), event("APPEALING", "2026-03-16T10:00:00Z", "prior_auth_agent", "Appeal submitted; P2P scheduled", "system")]),
    dict(order=order_oid(26), patient=patient_oid(26), drug_key="isotretinoin",  payer_index=2, state="OR", status="APPEALING", submitted_at="2026-03-13T11:00:00Z", sla_deadline="2026-03-20T11:00:00Z", updated_at="2026-03-17T09:00:00Z", denial_reason="Topical treatment history incomplete", denial_code="MN041", p2p_data=p2p("2026-03-16T08:30:00Z", "2026-03-19T13:00:00Z"), appeal_submitted_at="2026-03-17T09:00:00Z", history_notes=[event("DENIED", "2026-03-15T15:30:00Z", "payer_system", "Initial denial: topical treatment evidence incomplete", "payer"), event("APPEALING", "2026-03-17T09:00:00Z", "prior_auth_agent", "Appeal submitted with dermatology notes", "system")]),
    dict(order=order_oid(27), patient=patient_oid(27), drug_key="empagliflozin", payer_index=3, state="CO", status="APPEALING", submitted_at="2026-03-14T10:00:00Z", sla_deadline="2026-03-21T10:00:00Z", updated_at="2026-03-18T08:45:00Z", denial_reason="A1C evidence not attached", denial_code="MN042", p2p_data=p2p("2026-03-17T11:00:00Z", "2026-03-20T09:00:00Z"), appeal_submitted_at="2026-03-18T08:45:00Z", history_notes=[event("DENIED", "2026-03-16T14:10:00Z", "payer_system", "Initial denial: A1C evidence missing", "payer"), event("APPEALING", "2026-03-18T08:45:00Z", "prior_auth_agent", "Appeal submitted with lab attachment", "system")]),
    dict(order=order_oid(28), patient=patient_oid(28), drug_key="oxycodone_er",  payer_index=4, state="WY", status="APPEALING", submitted_at="2026-03-15T09:20:00Z", sla_deadline="2026-03-22T09:20:00Z", updated_at="2026-03-18T13:00:00Z", denial_reason="Opioid safety documentation incomplete", denial_code="MN043", p2p_data=p2p("2026-03-18T08:00:00Z", "2026-03-21T10:00:00Z"), appeal_submitted_at="2026-03-18T13:00:00Z", history_notes=[event("DENIED", "2026-03-17T12:00:00Z", "payer_system", "Initial denial: safety documentation incomplete", "payer"), event("APPEALING", "2026-03-18T13:00:00Z", "prior_auth_agent", "Appeal submitted; P2P scheduled", "system")]),

    # Pending, including all SLA breach edge cases relative to 2026-05-01.
    dict(order=order_oid(29), patient=patient_oid(29), drug_key="adalimumab",    payer_index=0, state="FL", status="PENDING",   submitted_at="2026-04-30T09:00:00Z", sla_deadline="2026-05-07T09:00:00Z", updated_at="2026-04-30T09:00:00Z"),
    dict(order=order_oid(30), patient=patient_oid(30), drug_key="teclistamab",   payer_index=1, state="TX", status="PENDING",   submitted_at="2026-04-30T12:00:00Z", sla_deadline="2026-05-01T12:00:00Z", updated_at="2026-04-30T12:00:00Z", urgency="URGENT"),
    dict(order=order_oid(31), patient=patient_oid(31), drug_key="empagliflozin", payer_index=2, state="CA", status="PENDING",   submitted_at="2026-04-29T08:00:00Z", sla_deadline="2026-05-02T08:00:00Z", updated_at="2026-04-29T08:00:00Z", urgency="EXPEDITED"),
    dict(order=order_oid(32), patient=patient_oid(32), drug_key="pregabalin",    payer_index=3, state="CO", status="PENDING",   submitted_at="2026-04-20T10:00:00Z", sla_deadline="2026-04-27T10:00:00Z", updated_at="2026-05-01T08:00:00Z", breached=True, history_notes=[event("PENDING", "2026-05-01T08:00:00Z", "prior_auth_agent", "SLA breached: standard PA pending more than 7 calendar days; escalation queued")]),
    dict(order=order_oid(33), patient=patient_oid(33), drug_key="isotretinoin",  payer_index=4, state="WA", status="PENDING",   submitted_at="2026-04-21T14:00:00Z", sla_deadline="2026-04-28T14:00:00Z", updated_at="2026-05-01T08:10:00Z", breached=True, history_notes=[event("PENDING", "2026-05-01T08:10:00Z", "prior_auth_agent", "SLA breached: standard PA pending more than 7 calendar days; payer follow-up required")]),
    dict(order=order_oid(34), patient=patient_oid(34), drug_key="adalimumab",    payer_index=5, state="TX", status="PENDING",   submitted_at="2026-04-27T07:00:00Z", sla_deadline="2026-04-30T07:00:00Z", updated_at="2026-05-01T08:20:00Z", urgency="EXPEDITED", breached=True, history_notes=[event("PENDING", "2026-05-01T08:20:00Z", "prior_auth_agent", "SLA breached: expedited PA pending more than 72 hours; escalation queued")]),

    # Cancelled and expired.
    dict(order=order_oid(35), patient=patient_oid(35), drug_key="aripiprazole",  payer_index=0, state="NY", status="CANCELLED", submitted_at="2026-04-01T09:00:00Z", sla_deadline="2026-04-08T09:00:00Z", updated_at="2026-04-02T11:00:00Z", history_notes=[event("CANCELLED", "2026-04-02T11:00:00Z", "human:reviewer@org.com", "Order cancelled before PA resolved", "prescriber")]),
    dict(order=order_oid(36), patient=patient_oid(36), drug_key="pregabalin",    payer_index=1, state="CA", status="CANCELLED", submitted_at="2026-04-02T09:30:00Z", sla_deadline="2026-04-09T09:30:00Z", updated_at="2026-04-03T10:15:00Z", history_notes=[event("CANCELLED", "2026-04-03T10:15:00Z", "human:reviewer@org.com", "Patient changed therapy before payer decision", "patient")]),
    dict(order=order_oid(37), patient=patient_oid(37), drug_key="adalimumab",    payer_index=2, state="MA", status="EXPIRED",   submitted_at="2025-03-10T09:00:00Z", sla_deadline="2025-03-17T09:00:00Z", updated_at="2026-03-16T00:05:00Z", approval=True, approved_days_supply=30, valid_from="2025-03-15", valid_through="2026-03-15", history_notes=[event("APPROVED", "2025-03-15T10:00:00Z", "payer_system", "PA approved for one year", "payer"), event("EXPIRED", "2026-03-16T00:05:00Z", "prior_auth_agent", "PA expired; new PA needed for refill", "system")]),
    dict(order=order_oid(38), patient=patient_oid(38), drug_key="empagliflozin", payer_index=3, state="CO", status="EXPIRED",   submitted_at="2025-04-01T12:00:00Z", sla_deadline="2025-04-08T12:00:00Z", updated_at="2026-04-02T00:05:00Z", approval=True, approved_days_supply=90, valid_from="2025-04-01", valid_through="2026-04-01", history_notes=[event("APPROVED", "2025-04-01T16:00:00Z", "payer_system", "PA approved for one year", "payer"), event("EXPIRED", "2026-04-02T00:05:00Z", "prior_auth_agent", "PA expired; resubmission needed", "system")]),
]


# Keep exactly 35 records while retaining order IDs in the requested range.
# Dropped records are non-edge duplicates from overfull prompt categories.
SELECTED_CASES = [
    case
    for case in CASES
    if case["order"] not in {order_oid(20), order_oid(27), order_oid(29)}
]

PRIOR_AUTHS = [
    build(i + 1, **case)
    for i, case in enumerate(SELECTED_CASES)
]


if __name__ == "__main__":
    assert len(PRIOR_AUTHS) == 35
    assert sum(1 for pa in PRIOR_AUTHS if pa["urgency"] == "URGENT") == 3
    assert sum(1 for pa in PRIOR_AUTHS if pa["gold_card_eligible"]) == 3
    assert sum(1 for pa in PRIOR_AUTHS if pa["status"] == "EXPIRED") == 2
    assert sum(1 for pa in PRIOR_AUTHS if pa["status"] == "PENDING" and pa["sla_breached"]) == 3
    assert any("HB 3812" in ev["notes"] for pa in PRIOR_AUTHS for ev in pa["status_history"])
    assert any(pa["p2p"] and pa["p2p"]["outcome"] == "APPROVED" for pa in PRIOR_AUTHS)
    assert any(pa["p2p"] and pa["p2p"]["outcome"] == "UPHELD_DENIAL" for pa in PRIOR_AUTHS)
    assert sum(1 for pa in PRIOR_AUTHS if pa["appeal_outcome"] == "APPROVED") == 2
    print(f"Generated {len(PRIOR_AUTHS)} prior auth seed documents.")
