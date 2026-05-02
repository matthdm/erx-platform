from datetime import datetime, timedelta


PRESCRIBER_NPIS = [
    # 13 MDs/DOs (indices 0–12): all hold full DEA authority including CII.
    # CII opioid orders (n=31–42) resolve to indices 0–11 — all MD/DO. Safe.
    "1234567893",  # MD Patel,   FL — South Florida Primary Care Group
    "1831192848",  # MD Garcia,  FL — South Florida Primary Care Group
    "1900000039",  # MD Bennett, TX — Lone Star Integrated Practice
    "1900000054",  # MD Walker,  TX — Lone Star Integrated Practice
    "1900000088",  # MD Chen,    CA — Pacific Coast Specialty Group
    "1900000138",  # MD Rosen,   NY — Hudson Valley Medical Associates
    "1900000179",  # MD Morgan,  OR — Cascadia Primary Care Collective
    "1900000195",  # MD Lee,     WA — Cascadia Primary Care Collective
    "1900000294",  # MD Stone,   AZ — Desert Dermatology Associates
    "1122334455",  # DO Nguyen,  FL — South Florida Primary Care Group
    "1900000047",  # DO Shah,    TX — Lone Star Integrated Practice
    "1900000096",  # DO Alvarez, CA — Pacific Coast Specialty Group
    "1900000146",  # DO Martin,  NY — Hudson Valley Medical Associates
    # 1 PA (index 13): supervised, full schedule authority under MD supervisor.
    "1900000005",  # PA Miller,  FL — South Florida Primary Care Group
    # 1 NP (index 14): FL restricted practice, no CII. Only reached by non-CII orders.
    "1497758544",  # NP Johnson, FL — South Florida Primary Care Group
]

ORG_NPIS = ["1669432163", "1083893556", "1720382376", "1245319599", None]
MAIL_ORDER_NCPDP = "7654321"
LOCAL_PHARMACIES = ["1234567", "2345678", "3456789", "4567890", "5678901", "6789012"]

DRUGS = {
    "amoxicillin": {
        "ndc": "00093416201", "rxcui": "723", "brand_name": "Amoxil",
        "generic_name": "amoxicillin", "dose_form": "CAP", "strength": "500",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Take 1 capsule by mouth three times daily for 10 days",
        "quantity": 30.0, "unit": "EA", "days": 10, "dx": ["J01.90"],
    },
    "lisinopril": {
        "ndc": "68180051303", "rxcui": "29046", "brand_name": "Prinivil",
        "generic_name": "lisinopril", "dose_form": "TAB", "strength": "10",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Take 1 tablet by mouth once daily",
        "quantity": 30.0, "unit": "TAB", "days": 30, "dx": ["I10"],
    },
    "atorvastatin": {
        "ndc": "60505257908", "rxcui": "617314", "brand_name": "Lipitor",
        "generic_name": "atorvastatin", "dose_form": "TAB", "strength": "20",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Take 1 tablet by mouth every evening",
        "quantity": 30.0, "unit": "TAB", "days": 30, "dx": ["E78.5"],
    },
    "metformin": {
        "ndc": "65862000899", "rxcui": "861007", "brand_name": "Glucophage",
        "generic_name": "metformin", "dose_form": "TAB", "strength": "500",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Take 1 tablet by mouth twice daily with meals",
        "quantity": 60.0, "unit": "TAB", "days": 30, "dx": ["E11.9"],
    },
    "amlodipine": {
        "ndc": "68180072103", "rxcui": "197361", "brand_name": "Norvasc",
        "generic_name": "amlodipine", "dose_form": "TAB", "strength": "5",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Take 1 tablet by mouth once daily",
        "quantity": 30.0, "unit": "TAB", "days": 30, "dx": ["I10"],
    },
    "oxycodone": {
        "ndc": "42858000101", "rxcui": "1049621", "brand_name": "Roxicodone",
        "generic_name": "oxycodone", "dose_form": "TAB", "strength": "5",
        "strength_unit": "mg", "dea_schedule": "CII", "rems_required": False,
        "sig": "Take 1 tablet by mouth every 6 hours as needed for severe pain",
        "quantity": 28.0, "unit": "TAB", "days": 7, "dx": ["M54.51"],
    },
    "hydrocodone_apap": {
        "ndc": "00406012301", "rxcui": "857001", "brand_name": "Norco",
        "generic_name": "hydrocodone bitartrate and acetaminophen", "dose_form": "TAB",
        "strength": "5-325", "strength_unit": "mg", "dea_schedule": "CII",
        "rems_required": False, "sig": "Take 1 tablet by mouth every 8 hours as needed for pain",
        "quantity": 21.0, "unit": "TAB", "days": 7, "dx": ["M17.11"],
    },
    "alprazolam": {
        "ndc": "59762037201", "rxcui": "308047", "brand_name": "Xanax",
        "generic_name": "alprazolam", "dose_form": "TAB", "strength": "0.5",
        "strength_unit": "mg", "dea_schedule": "CIV", "rems_required": False,
        "sig": "Take 1 tablet by mouth twice daily as needed for anxiety",
        "quantity": 60.0, "unit": "TAB", "days": 30, "dx": ["F41.1"],
    },
    "diazepam": {
        "ndc": "00591032101", "rxcui": "197590", "brand_name": "Valium",
        "generic_name": "diazepam", "dose_form": "TAB", "strength": "5",
        "strength_unit": "mg", "dea_schedule": "CIV", "rems_required": False,
        "sig": "Take 1 tablet by mouth at bedtime as needed",
        "quantity": 30.0, "unit": "TAB", "days": 30, "dx": ["F41.1"],
    },
    "humira": {
        "ndc": "00074055402", "rxcui": "1652639", "brand_name": "Humira",
        "generic_name": "adalimumab", "dose_form": "PEN", "strength": "40",
        "strength_unit": "mg/0.4mL", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Inject 40 mg subcutaneously every other week",
        "quantity": 2.0, "unit": "EA", "days": 28, "dx": ["M17.11"],
    },
    "ozempic": {
        "ndc": "00169413013", "rxcui": "1991302", "brand_name": "Ozempic",
        "generic_name": "semaglutide", "dose_form": "PEN", "strength": "2",
        "strength_unit": "mg/3mL", "dea_schedule": "NON_CS", "rems_required": False,
        "sig": "Inject 0.5 mg subcutaneously once weekly",
        "quantity": 3.0, "unit": "ML", "days": 28, "dx": ["E11.9"],
    },
    "isotretinoin": {
        "ndc": "57664039713", "rxcui": "404060", "brand_name": "Absorica",
        "generic_name": "isotretinoin", "dose_form": "CAP", "strength": "30",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": True,
        "sig": "Take 1 capsule by mouth twice daily with food",
        "quantity": 60.0, "unit": "EA", "days": 30, "dx": ["L70.0"],
    },
    "clozapine": {
        "ndc": "00378013201", "rxcui": "197535", "brand_name": "Clozaril",
        "generic_name": "clozapine", "dose_form": "TAB", "strength": "25",
        "strength_unit": "mg", "dea_schedule": "NON_CS", "rems_required": True,
        "sig": "Take 1 tablet by mouth every night",
        "quantity": 30.0, "unit": "TAB", "days": 30, "dx": ["F32.1"],
    },
}

EXACT_210_NOTE = (
    "Urgent: dispense full quantity after insurance verification; counsel patient on dosing, side effects, "
    "storage, and when to call prescriber; include medication guide and document pharmacist review completed now."
)
assert len(EXACT_210_NOTE) == 210


def _iso(base, minutes=0, seconds=0):
    return (base + timedelta(minutes=minutes, seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _oid(n):
    return {"$oid": f"507f1f77bcf86cd799439{60 + n:03d}"}


def _snapshot(drug):
    return {
        "ndc": drug["ndc"],
        "rxcui": drug["rxcui"],
        "brand_name": drug["brand_name"],
        "generic_name": drug["generic_name"],
        "dose_form": drug["dose_form"],
        "strength": drug["strength"],
        "strength_unit": drug["strength_unit"],
        "dea_schedule": drug["dea_schedule"],
        "rems_required": drug["rems_required"],
    }


def _history(status, base, pharmacy, requires_pa=False, notes=None, full=False, actor=None):
    events = [
        ("RECEIVED", 0, 0, "supervisor", None, "Order received"),
        ("VALIDATING", 0, 5, "patient_agent", None, "Patient verification started"),
    ]
    if full:
        events.extend([
            ("VALIDATING", 0, 15, "prescriber_agent", None, "Prescriber credentials and DEA authority verified"),
            ("VALIDATING", 0, 25, "drug_agent", None, "Drug, dose, schedule, and REMS attributes checked"),
            ("VALIDATING", 0, 35, "eligibility_agent", None, "Eligibility coverage active"),
            ("VALIDATING", 0, 45, "prior_auth_agent", None, "No prior authorization required"),
        ])
    if requires_pa:
        events.append(("PENDING_PA", 1, 0, "prior_auth_agent", None, "Prior authorization required"))
        if status in {"PA_APPROVED", "APPROVED", "SENT_TO_PHARMACY", "DISPENSED"}:
            events.append(("PA_APPROVED", 75, 0, "prior_auth_agent", None, "Prior authorization approved"))
    if status == "PENDING_HUMAN":
        events.append(("PENDING_HUMAN", 2, 0, "supervisor", None, notes or "Human review required"))
        return [_event(base, *event) for event in events]
    if status == "PA_DENIED":
        events.append(("PA_DENIED", 80, 0, "prior_auth_agent", None, notes or "Prior authorization denied by payer"))
        return [_event(base, *event) for event in events]
    if status == "CANCELLED":
        events.append(("CANCELLED", 12, 0, "supervisor", actor, notes or "Order cancelled"))
        return [_event(base, *event) for event in events]
    if status == "REJECTED":
        events.append(("REJECTED", 3, 0, "prescriber_agent", None, notes or "Compliance validation failed"))
        return [_event(base, *event) for event in events]
    if status in {"APPROVED", "SENT_TO_PHARMACY", "DISPENSED", "PA_APPROVED"}:
        if full:
            events.append(("APPROVED", 2, 0, "human_reviewer", "reviewer@example.com", "Human reviewer audited agent decisions"))
        events.append(("APPROVED", 2, 30, "supervisor", None, notes or "All agents approved"))
    if status == "APPROVED":
        return [_event(base, *event) for event in events]
    if status == "PA_APPROVED":
        return [_event(base, *event) for event in events[:-1]]
    if status in {"SENT_TO_PHARMACY", "DISPENSED"}:
        events.append(("SENT_TO_PHARMACY", 2, 35, "pharmacy_agent", None, f"Transmitted to pharmacy {pharmacy}"))
    if status == "DISPENSED":
        events.append(("DISPENSED", 80, 0, "pharmacy_agent", None, "Dispensed by pharmacist"))
    return [_event(base, *event) for event in events]


def _event(base, status, minutes, seconds, agent, actor, notes):
    return {
        "status": status,
        "timestamp": _iso(base, minutes, seconds),
        "agent": agent,
        "actor": actor,
        "notes": notes,
    }


def _order(n, category, drug_key, status, *, requires_pa=False, pa=False, human=False,
           human_decision=None, patient_state="FL", prescriber_state="FL", dispense_state=None,
           pharmacy=None, notes=None, refills=None, days_supply=None, quantity=None, full_history=False,
           provider_npi=None, daw_code="0", substitution="1"):
    drug = DRUGS[drug_key]
    base = datetime(2025, 6, 20, 9, 0, 0) + timedelta(hours=n)
    pharmacy_id = pharmacy if pharmacy is not None else LOCAL_PHARMACIES[n % len(LOCAL_PHARMACIES)]
    final_state = dispense_state if dispense_state is not None else patient_state
    if refills is None:
        if drug["dea_schedule"] == "CII":
            refills = 0
        elif drug["dea_schedule"] in {"CIII", "CIV"}:
            refills = n % 6
        else:
            refills = n % 4
    order = {
        "_id": _oid(n),
        "message_id": f"00000000-0000-4{n:03x}-8{n % 10:03d}-{n:012d}"[-36:],
        "transaction_type": "NewRx",
        "sent_time": _iso(base),
        "test_message": False,
        "patient_id": f"6650f1a9d2c4b7e8a9{((n - 1) % 60):06x}",
        "prescriber_npi": PRESCRIBER_NPIS[(n - 1) % len(PRESCRIBER_NPIS)],
        "provider_npi": provider_npi if provider_npi is not None else ORG_NPIS[n % len(ORG_NPIS)],
        "pharmacy_ncpdp": pharmacy_id,
        "drug_ndc": drug["ndc"],
        "drug_snapshot": _snapshot(drug),
        "sig_text": drug["sig"],
        "sig_id": f"sig_{n:03d}",
        "quantity": quantity if quantity is not None else drug["quantity"],
        "quantity_unit": drug["unit"],
        "days_supply": days_supply if days_supply is not None else drug["days"],
        "refills": refills,
        "refills_dispensed": 0,
        "substitution": substitution,
        "daw_code": daw_code,
        "diagnosis_codes": drug["dx"],
        "notes_to_pharmacy": notes,
        "patient_state": patient_state,
        "prescriber_state": prescriber_state,
        "dispense_state": final_state,
        "status": status,
        "status_history": _history(status, base, pharmacy_id, requires_pa=requires_pa, notes=notes,
                                   full=full_history, actor="ops@example.com" if status == "CANCELLED" else None),
        "requires_pa": requires_pa,
        "pa_id": f"pa_{n:03d}" if pa or requires_pa else None,
        "eligibility_id": f"elig_{n:03d}",
        "human_review_id": f"hr_{n:03d}" if human else None,
        "human_decision": human_decision,
        "created_at": _iso(base),
        "updated_at": _history(status, base, pharmacy_id, requires_pa=requires_pa, notes=notes,
                               full=full_history)[-1]["timestamp"],
        "category": category,
    }
    return order


ORDERS = []

# Non-controlled, straight-through approved: 20
for i, drug_key in enumerate((["amoxicillin", "lisinopril", "atorvastatin", "metformin", "amlodipine"] * 4), 1):
    kwargs = {"full_history": i <= 3}
    if i == 4:
        kwargs.update({"days_supply": 90, "quantity": 270.0, "pharmacy": MAIL_ORDER_NCPDP})
    if i == 5:
        kwargs.update({"notes": "prescriber gold card exemption — TX HB 3812", "patient_state": "TX", "prescriber_state": "TX"})
    ORDERS.append(_order(i, "non_controlled_straight_through", drug_key, "DISPENSED", **kwargs))

# Non-controlled, pending eligibility: 10
for i in range(21, 31):
    status = "VALIDATING" if i % 2 else "APPROVED"
    note = "Eligibility response pending" if status == "VALIDATING" else None
    override_kwargs = {"human_decision": "OVERRIDE"} if i in {22, 24} else {}
    if i in {22, 24}:
        note = "System flag overridden after clinical review"
    ORDERS.append(_order(i, "non_controlled_pending_eligibility", ["metformin", "lisinopril"][i % 2], status,
                         notes=note, **override_kwargs))

# CII opioid approved: 8
for i in range(31, 39):
    ORDERS.append(_order(i, "cii_opioid_approved", ["oxycodone", "hydrocodone_apap"][i % 2], "APPROVED",
                         refills=0, notes="EPCS credential verified"))

# CII opioid pending human: 4
for i in range(39, 43):
    state_pairs = [("NY", "FL"), ("CA", "CA"), ("TX", "FL"), ("FL", "FL")]
    ps, prs = state_pairs[i - 39]
    ORDERS.append(_order(i, "cii_opioid_pending_human", ["oxycodone", "hydrocodone_apap"][i % 2],
                         "PENDING_HUMAN", refills=0, human=True, patient_state=ps, prescriber_state=prs,
                         notes="Human review required for CII opioid risk and telemedicine SOP"))

# CIII-CIV benzodiazepine: 8
for i in range(43, 51):
    kwargs = {}
    if i == 43:
        kwargs.update({"status": "PENDING_HUMAN", "human": True,
                       "notes": "Human review required for concurrent controlled substance history"})
    else:
        kwargs.update({"status": "APPROVED"})
    if i in {44, 45}:
        kwargs.update({"patient_state": "GA", "prescriber_state": "FL"})
    ORDERS.append(_order(i, "ciii_civ_benzodiazepine", ["alprazolam", "diazepam"][i % 2],
                         refills=min(5, i - 43), **kwargs))

# Requiring prior auth: 12
for i in range(51, 63):
    drug_key = ["humira", "ozempic", "humira", "ozempic"][i % 4]
    status = "PENDING_PA" if i % 2 else "PA_APPROVED"
    note = "Specialty drug PA required; diagnosis supports medical necessity" if i < 55 else None
    state_kwargs = {"patient_state": "CA", "prescriber_state": "NV"} if i == 51 else {}
    ORDERS.append(_order(i, "requiring_prior_auth", drug_key, status, requires_pa=True, pa=True, notes=note,
                         **state_kwargs))

# PA denied: 4
for i in range(63, 67):
    ORDERS.append(_order(i, "pa_denied", ["humira", "ozempic"][i % 2], "PA_DENIED", requires_pa=True, pa=True,
                         notes="Prior authorization denied: step therapy criteria not met"))

# Cancelled: 5
for i in range(67, 72):
    ORDERS.append(_order(i, "cancelled", ["amoxicillin", "lisinopril", "atorvastatin", "metformin", "amlodipine"][i - 67],
                         "CANCELLED", notes="Cancellation reason: prescriber voided duplicate order before transmission"))

# Rejected compliance failure: 5
rejections = [
    ("oxycodone", "REJECTED - CII refill request violates federal law 21 CFR 1306.12", 1),
    ("hydrocodone_apap", "REJECTED - CII refill request violates federal law 21 CFR 1306.12", 1),
    ("alprazolam", "prescriber OIG EXCLUDED - federal program participation blocked", 0),
    ("oxycodone", "DEA registration expired - controlled substance authority inactive", 0),
    ("hydrocodone_apap", "DEA registration expired - controlled substance authority inactive", 0),
]
for offset, (drug_key, note, refill_count) in enumerate(rejections, 72):
    ORDERS.append(_order(offset, "rejected_compliance_failure", drug_key, "REJECTED",
                         refills=refill_count, notes=note))

# REMS drug: 4
rems_notes = [
    "iPLEDGE REMS verified; dispense only within authorization window.",
    "Clozapine REMS ANC verified before dispensing.",
    EXACT_210_NOTE,
    "iPLEDGE REMS counseling completed; no substitution without prescriber confirmation.",
]
for i in range(77, 81):
    ORDERS.append(_order(i, "rems_drug", ["isotretinoin", "clozapine"][i % 2], "APPROVED",
                         notes=rems_notes[i - 77], daw_code="1" if i in {77, 80} else "0"))


def _validate():
    assert len(ORDERS) == 80
    counts = {}
    for order in ORDERS:
        counts[order["category"]] = counts.get(order["category"], 0) + 1
        assert order["transaction_type"] == "NewRx"
        assert order["test_message"] is False
        assert 1 <= order["days_supply"] <= 365
        assert order["quantity"] > 0
        assert order["refills_dispensed"] == 0
        assert len(order["drug_ndc"]) == 11
        assert len(order["prescriber_npi"]) == 10
        if order["notes_to_pharmacy"] is not None:
            assert len(order["notes_to_pharmacy"]) <= 210
        if order["drug_snapshot"]["dea_schedule"] == "CII" and order["status"] != "REJECTED":
            assert order["refills"] == 0
    assert counts == {
        "non_controlled_straight_through": 20,
        "non_controlled_pending_eligibility": 10,
        "cii_opioid_approved": 8,
        "cii_opioid_pending_human": 4,
        "ciii_civ_benzodiazepine": 8,
        "requiring_prior_auth": 12,
        "pa_denied": 4,
        "cancelled": 5,
        "rejected_compliance_failure": 5,
        "rems_drug": 4,
    }
    assert sum(o["drug_snapshot"]["dea_schedule"] == "CII" and o["refills"] > 0 for o in ORDERS) == 2
    assert sum(o["patient_state"] != o["prescriber_state"] for o in ORDERS) == 5
    assert sum(o["status"] == "PENDING_HUMAN" and bool(o["human_review_id"]) for o in ORDERS) == 5
    assert sum(o["status"] == "APPROVED" and o["human_decision"] == "OVERRIDE" for o in ORDERS) == 2
    assert sum("prescriber OIG EXCLUDED" in (o["notes_to_pharmacy"] or "") for o in ORDERS) == 1
    assert sum("DEA registration expired" in (o["notes_to_pharmacy"] or "") for o in ORDERS) == 2
    assert sum(o["requires_pa"] and o["drug_snapshot"]["generic_name"] in {"adalimumab", "semaglutide"} for o in ORDERS) >= 4
    assert any(o["requires_pa"] is False and o["notes_to_pharmacy"] == "prescriber gold card exemption — TX HB 3812" for o in ORDERS)
    assert sum(o["drug_snapshot"]["rems_required"] and bool(o["notes_to_pharmacy"]) for o in ORDERS) == 4
    assert any(o["notes_to_pharmacy"] and len(o["notes_to_pharmacy"]) == 210 for o in ORDERS)
    assert any(o["days_supply"] == 90 and o["pharmacy_ncpdp"] == MAIL_ORDER_NCPDP and o["quantity"] == 270.0 for o in ORDERS)
    assert sum(len({event["agent"] for event in o["status_history"]}) >= 8 for o in ORDERS) >= 3


_validate()

for order in ORDERS:
    order.pop("category")
