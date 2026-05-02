"""
eRx Platform - Sig seed data.

Exports SIGS as 80 SigRecord-compatible dictionaries using placeholder order IDs
order_001 through order_080.
"""

from __future__ import annotations


CREATED_AT = "2025-06-20T14:30:00Z"


def oid(n: int) -> dict[str, str]:
    return {"$oid": f"507f1f77bcf86cd799439{0x50 + n - 1:03x}"}


def dose(value: float, unit: str, calculated: float | None = None) -> dict:
    return {"numeric_value": value, "unit": unit, "calculated_dose": calculated}


def freq(
    value: int,
    unit: str = "day",
    interval: int | None = None,
    timing: str | None = None,
    prn: bool = False,
    reason: str | None = None,
) -> dict:
    return {
        "frequency_value": value,
        "frequency_unit": unit,
        "interval_value": interval,
        "interval_unit": "hour" if interval is not None else None,
        "timing_event": timing,
        "as_needed": prn,
        "as_needed_reason": reason,
    }


def duration(value: int, unit: str = "day") -> dict:
    return {"value": value, "unit": unit}


def parsed(
    method: str | None,
    form: str | None,
    quantity: dict | None,
    route: str | None,
    frequency: dict | None,
    *,
    sig_duration: dict | None = None,
    max_dose: dict | None = None,
    site: str | None = None,
    vehicle: str | None = None,
    instructions: list[str] | None = None,
    indication: str | None = None,
) -> dict:
    return {
        "dose_delivery_method": method,
        "dose_form": form,
        "dose_quantity": quantity,
        "route": route,
        "frequency": frequency,
        "duration": sig_duration,
        "max_dose_per_period": max_dose,
        "site": site,
        "vehicle": vehicle,
        "additional_instructions": instructions or [],
        "indication": indication,
    }


def record(
    n: int,
    raw: str,
    structured_sig: dict | None,
    confidence: float,
    *,
    clean: str | None = None,
    warnings: list[str] | None = None,
    dose_ok: bool | None = True,
    route_ok: bool | None = True,
    days_ok: bool | None = True,
    max_exceeded: bool = False,
    ndc: str | None = None,
    rxcui: str | None = None,
    schedule: str | None = "NON_CS",
) -> dict:
    return {
        "_id": oid(n),
        "order_id": f"507f1f77bcf86cd799439{60 + n:03d}",
        "sig_text_raw": raw,
        "sig_text_clean": clean if clean is not None else raw,
        "structured_sig": structured_sig,
        "parse_confidence": confidence,
        "parse_warnings": warnings or [],
        "dose_in_range": dose_ok,
        "route_form_compatible": route_ok,
        "days_supply_consistent": days_ok,
        "max_daily_dose_exceeded": max_exceeded,
        "drug_ndc": ndc,
        "drug_rxcui": rxcui,
        "drug_schedule": schedule,
        "created_at": CREATED_AT,
    }


VERBOSE_STEROID = (
    "Take 3 tablets by mouth once daily for 3 days, then take 2 tablets by mouth once daily for 3 days, "
    "then take 1 tablet by mouth once daily for 3 days, then stop. Take each dose in the morning with food "
    "and a full glass of water. Do not take extra doses if a dose is missed; resume the schedule the next "
    "morning and contact the prescriber if symptoms worsen, if fever develops, if blood sugar readings are "
    "unexpectedly high, or if severe mood changes, swelling, shortness of breath, black stools, or rash occur. "
    "Avoid alcohol and non-prescribed anti-inflammatory medicines unless the prescriber has specifically said "
    "they are safe. Keep the written taper calendar with the bottle until therapy is complete."
)

VERBOSE_INSULIN = (
    "Inject 8 units subcutaneously before breakfast and 8 units before dinner. Check blood glucose before each "
    "meal and at bedtime while using this prescription. Hold the meal dose and call the diabetes care team if "
    "blood glucose is below 70 mg/dL or if the patient is not able to eat. Rotate injection sites between the "
    "abdomen and thigh, keep opened pen at room temperature according to product labeling, never share pen "
    "needles, and discard needles in a sharps container. If severe shaking, confusion, sweating, vomiting, or "
    "loss of consciousness occurs, follow the hypoglycemia plan and seek urgent medical care. Bring glucose log "
    "to follow-up appointment."
)

VERBOSE_AMOX = (
    "Give 6.5 mL by mouth twice daily for 10 days for ear infection. Shake the bottle well for at least 10 "
    "seconds before each dose, measure only with the oral syringe provided by the pharmacy, and give doses as "
    "close to 12 hours apart as possible. The child may take the medicine with milk or food if stomach upset "
    "occurs. Finish the full course even if ear pain or fever improves. Call the prescriber promptly for hives, "
    "facial swelling, breathing trouble, severe diarrhea, persistent vomiting, or if fever continues beyond 48 "
    "hours after starting therapy. Refrigerate if directed on the label and discard any remaining suspension "
    "after the labeled expiration date."
)


SPECS = [
    # Simple oral tablet/capsule once daily - 20
    ("Take 1 tablet by mouth daily for blood pressure", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for blood pressure"), .98, "00093013001", "29046"),
    ("Take 1 tablet by mouth once daily for cholesterol", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for cholesterol"), .98, "00071015523", "83367"),
    ("Take 1 tablet by mouth daily with breakfast for diabetes", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, timing="with breakfast"), vehicle="with food", indication="for diabetes"), .97, "00093721456", "6809"),
    ("Take 1 capsule by mouth daily for acid reflux", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(1, interval=24), indication="for acid reflux"), .98, "00093517101", "7646"),
    ("Take 1 tablet by mouth daily for thyroid replacement", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, timing="upon waking"), indication="for thyroid replacement"), .97, "00093001001", "10582"),
    ("Take 1 tablet by mouth daily for heart protection", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for heart protection"), .97, "00143126701", "1191"),
    ("Take 1 capsule by mouth daily for depression", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(1, interval=24), indication="for depression"), .96, "00093073801", "4493"),
    ("Take 1 tablet by mouth once daily for anxiety", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for anxiety"), .96, "00591040701", "321988"),
    ("Take 1 tablet by mouth daily for swelling", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for swelling"), .97, "00054429931", "4603"),
    ("Take 1 capsule by mouth daily for nerve pain", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(1, interval=24), indication="for nerve pain"), .96, "00071080324", "25480"),
    ("Take 1 tablet by mouth daily for prostate symptoms", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for prostate symptoms"), .96, "00093735656", "77492"),
    ("Take 1 tablet by mouth daily for blood pressure and kidney protection", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for blood pressure"), .50, "00093735398", "29046"),
    ("Take 1 tablet by mouth every morning for blood pressure", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, timing="upon waking"), indication="for blood pressure"), .98, "00185082001", "197361"),
    ("Take 1 tablet by mouth every evening for cholesterol", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, timing="at bedtime"), indication="for cholesterol"), .98, "16729000517", "36567"),
    ("Take 1 capsule by mouth daily for migraine prevention", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(1, interval=24), indication="for migraine prevention"), .96, "00228275411", "35636"),
    ("Take 1 tablet by mouth daily with food for arthritis", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, timing="with food"), vehicle="with food", indication="for arthritis"), .97, "00093051105", "41493"),
    ("Take one by mouth daily", None, .24, None, None),
    ("Take 1 tablet by mouth daily; dispense suppositories", parsed("swallow", "SUP", dose(1.0, "tablet"), "oral", freq(1, interval=24)), .88, "00574704012", "198509"),
    ("Take 1 tablet by mouth daily for gout prevention", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24), indication="for gout prevention"), .97, "00054001820", "519"),
    ("Take 1 capsule by mouth daily for overactive bladder", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(1, interval=24), indication="for overactive bladder"), .96, "00093520401", "1300791"),

    # Oral tablet BID/TID - 15
    ("Take 1 tablet by mouth twice daily with food for 10 days", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12, timing="with food"), sig_duration=duration(10), vehicle="with food", indication="for infection"), .98, "00093416201", "723"),
    ("Take 1 capsule by mouth twice daily for 7 days", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(2, interval=12), sig_duration=duration(7), indication="for infection"), .98, "68180065806", "197517"),
    ("Take 1 tablet by mouth three times daily for 5 days", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(3, interval=8), sig_duration=duration(5), indication="for infection"), .97, "00093008901", "308192"),
    ("Take 1 tablet by mouth twice daily for urinary tract infection", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12), sig_duration=duration(5), indication="for infection"), .97, "16714075501", "197319"),
    ("Take 1 tablet by mouth three times daily with meals", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(3, interval=8, timing="with food"), vehicle="with food"), .96, "00093029301", "1049625"),
    ("Take 2 tablets by mouth twice daily for pain", parsed("swallow", "TAB", dose(2.0, "tablet"), "oral", freq(2, interval=12), indication="for pain"), .97, "00093015001", "5640"),
    ("Take 1 tablet by mouth twice daily for seizure prevention", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12), indication="for seizure prevention"), .96, "00093022001", "2599"),
    ("Take 1 tablet by mouth three times daily for muscle spasm", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(3, interval=8), indication="for muscle spasm"), .96, "00591565801", "21949"),
    ("Take 1 capsule by mouth twice daily with meals for diabetes", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(2, interval=12, timing="with food"), vehicle="with food", indication="for diabetes"), .97, "00093721456", "6809"),
    ("Take 1 tablet by mouth twice daily for heart rhythm", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12), indication="for heart rhythm"), .97, "00093075201", "6918"),
    ("Take 1 tablet by mouth three times daily for 10 days", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(3, interval=8), sig_duration=duration(10), indication="for infection"), .97, "00093226401", "18631"),
    ("Take 1 capsule by mouth twice daily until finished", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(2, interval=12), indication="for infection"), .93, "00904655561", "197516"),
    ("Take 2 tablets by mouth three times daily", parsed("swallow", "TAB", dose(2.0, "tablet"), "oral", freq(3, interval=8)), .95, "00093020401", "1049502"),
    ("Take 1 tablet orally twice daily; quantity 30 for 30 days", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12)), .96, "00093015001", "5640"),
    ("Take 1 tablet by mouth three times daily for nausea", None, .21, None, None),

    # PRN / as needed - 12
    ("Take 1 tablet by mouth every 6 hours as needed for nausea", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(4, interval=6, prn=True, reason="for nausea"), indication="for nausea"), .97, "00054007725", "26225"),
    ("Take 1 tablet by mouth at bedtime as needed for sleep. Do not take with alcohol.", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, timing="at bedtime", prn=True, reason="for sleep"), instructions=["avoid alcohol"], indication="for sleep"), .97, "00093007301", "197901"),
    ("Take 1 tablet by mouth twice daily as needed for anxiety", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12, prn=True, reason="for anxiety"), indication="for anxiety"), .96, "00093034201", "202479"),
    ("Take 1-2 tablets by mouth every 4-6 hours as needed for pain. Do not exceed 8 tablets in 24 hours.", parsed("swallow", "TAB", dose(2.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for pain"), max_dose=dose(8.0, "tablet"), instructions=["do not exceed 8 tablets in 24 hours"], indication="for pain"), .90, "50580048790", "161"),
    ("Dissolve 1 tablet under the tongue as needed for chest pain. If no relief in 5 minutes call 911.", parsed("dissolve", "TAB", dose(1.0, "tablet"), "oral", freq(1, "hour", prn=True, reason="for chest pain"), instructions=["if no relief in 5 minutes call 911"], indication="for chest pain"), .94, "00071041813", "4917"),
    ("Take 1 tablet by mouth every 8 hours as needed for muscle spasm", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(3, interval=8, prn=True, reason="for muscle spasm"), indication="for muscle spasm"), .96, "00093015001", "21949"),
    ("Take 10 mL by mouth every 6 hours as needed for cough", parsed("swallow", "SOL", dose(10.0, "mL"), "oral", freq(4, interval=6, prn=True, reason="for cough"), indication="for cough"), .95, "00031874212", "996520"),
    ("Chew 1 tablet by mouth daily as needed for heartburn", parsed("chew", "TAB", dose(1.0, "tablet"), "oral", freq(1, interval=24, prn=True, reason="for heartburn"), indication="for heartburn"), .96, "00135003001", "199390"),
    ("Take 2 tablets by mouth every 4 hours as needed for fever; max 12 tablets per day", parsed("swallow", "TAB", dose(2.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for fever"), max_dose=dose(12.0, "tablet"), indication="for fever"), .95, "50580048790", "161"),
    ("Take 1 capsule by mouth every 8 hours as needed for itching", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(3, interval=8, prn=True, reason="for itching"), indication="for itching"), .94, "00904665961", "3498"),
    ("Use as directed when needed", None, .18, None, None),
    ("Take 1 tablet by mouth every 4 hours as needed for pain, may repeat frequently", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for pain"), indication="for pain"), .42, "00406051201", "1049621"),

    # Controlled substance CII opioid - 10
    ("Take 1 tablet by mouth every 6 hours as needed for severe pain. Do not exceed 4 tablets per day.", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(4, interval=6, prn=True, reason="for pain"), max_dose=dose(4.0, "tablet"), indication="for pain"), .96, "00406051201", "1049621", "CII"),
    ("Take 1 tablet by mouth every 4 hours as needed for severe pain. Do not exceed 6 tablets per day.", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for pain"), max_dose=dose(6.0, "tablet"), indication="for pain"), .96, "00406055201", "1049502", "CII"),
    ("Take 1 tablet by mouth twice daily for chronic pain", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12), indication="for pain"), .95, "59011044010", "1049543", "CII"),
    ("Take 1 tablet by mouth every 8 hours for post operative pain", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(3, interval=8), indication="for pain"), .95, "00406035701", "856999", "CII"),
    ("Take 2 tablets by mouth every 4 hours as needed for severe pain. Do not exceed 12 tablets per day.", parsed("swallow", "TAB", dose(2.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for pain"), max_dose=dose(12.0, "tablet"), indication="for pain"), .94, "00406055201", "1049502", "CII"),
    ("Take 1 tablet by mouth every 12 hours for cancer pain. Swallow whole; do not crush.", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(2, interval=12), instructions=["do not crush"], indication="for pain"), .96, "59011045110", "1049574", "CII"),
    ("Take 1 tablet by mouth every 6 hours for acute fracture pain", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(4, interval=6), indication="for pain"), .95, "00406035701", "856999", "CII"),
    ("Take one to two tablets every few hours for pain", parsed("swallow", "TAB", dose(2.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for pain"), indication="for pain"), .38, "00406051201", "1049621", "CII"),
    ("Take 1 tablet by mouth every 4 hours as needed for pain; do not exceed prescribed amount", parsed("swallow", "TAB", dose(1.0, "tablet"), "oral", freq(6, interval=4, prn=True, reason="for pain"), indication="for pain"), .91, "00406055201", "1049502", "CII"),
    ("Take 1 morphine suppository by mouth every 3 hours as needed for severe pain. Maximum 8 doses daily.", parsed("swallow", "SUP", None, "oral", freq(8, interval=3, prn=True, reason="for pain"), max_dose=dose(8.0, "unit"), indication="for pain"), .92, "00406055201", "1049502", "CII"),

    # Inhaler - 5
    ("Inhale 2 puffs by mouth twice daily. Rinse mouth after use.", parsed("inhale", "INH", dose(2.0, "puff"), "inhalation", freq(2, interval=12), instructions=["rinse mouth after use"], indication="for asthma"), .98, "00173068220", "896229"),
    ("Inhale 1 puff by mouth once daily", parsed("inhale", "INH", dose(1.0, "puff"), "inhalation", freq(1, interval=24), indication="for COPD"), .98, "00173087310", "1596445"),
    ("Inhale 2 puffs every 4 hours as needed for wheezing", parsed("inhale", "INH", dose(2.0, "puff"), "inhalation", freq(6, interval=4, prn=True, reason="for wheezing"), indication="for wheezing"), .97, "00085113201", "745679"),
    ("Inhale 1 puff twice daily and rinse mouth after each use", parsed("inhale", "INH", dose(1.0, "puff"), "inhalation", freq(2, interval=12), instructions=["rinse mouth after use"], indication="for asthma"), .97, "00173071620", "896185"),
    ("Use inhaler 2 puffs morning and night", parsed("inhale", "INH", dose(2.0, "puff"), "inhalation", freq(2, interval=12), indication="for asthma"), .53, "00173068220", "896229"),

    # Topical application - 5
    ("Apply a thin layer to affected area twice daily. Avoid eyes and mucous membranes.", parsed("apply", "CRE", None, "topical", freq(2, interval=12), site="affected area", instructions=["avoid eyes and mucous membranes"], indication="for rash"), .97, "00168003115", "617320"),
    ("Apply 1 patch to skin once daily and remove after 12 hours", parsed("apply", "PAT", dose(1.0, "patch"), "topical", freq(1, interval=24), instructions=["remove after 12 hours"], indication="for pain"), .97, "00591352530", "1011702"),
    ("Apply cream to affected area three times daily for 7 days", parsed("apply", "CRE", None, "topical", freq(3, interval=8), sig_duration=duration(7), site="affected area", indication="for fungal infection"), .96, "51672128902", "861004"),
    ("Apply ointment to affected area at bedtime", parsed("apply", "CRE", None, "topical", freq(1, interval=24, timing="at bedtime"), site="affected area"), .95, "00168001115", "198013"),
    ("Apply 2 g topically four times daily to affected knee", parsed("apply", "CRE", dose(2.0, "mg"), "topical", freq(4, interval=6), site="affected area", indication="for arthritis pain"), .94, "00168080360", "855635"),

    # Injectable / subcutaneous - 5
    ("Inject 10 units subcutaneously before breakfast and 10 units before dinner", parsed("inject", "SOL", dose(10.0, "unit"), "subcutaneous", freq(2, interval=12, timing="with breakfast"), site="abdomen", instructions=["inject before breakfast and before dinner"], indication="for diabetes"), .98, "00002879959", "311040"),
    ("Inject 20 units subcutaneously at bedtime", parsed("inject", "SOL", dose(20.0, "unit"), "subcutaneous", freq(1, interval=24, timing="at bedtime"), site="abdomen", indication="for diabetes"), .98, "00088221905", "274783"),
    ("Inject 0.5 mL subcutaneously once weekly", parsed("inject", "SOL", dose(0.5, "mL"), "subcutaneous", freq(1, "week"), site="abdomen", indication="for diabetes"), .97, "00169413013", "1991302"),
    ("Inject 2 mg subcutaneously once weekly for opioid use disorder", parsed("inject", "SOL", dose(2.0, "mg"), "subcutaneous", freq(1, "week"), site="abdomen", indication="for opioid use disorder"), .96, "12496020803", "1307058", "CIII"),
    (VERBOSE_INSULIN, parsed("inject", "SOL", dose(8.0, "unit"), "subcutaneous", freq(2, interval=12, timing="with breakfast"), site="abdomen", instructions=["check blood glucose before each meal", "hold dose if not eating", "rotate injection sites"], indication="for diabetes"), .94, "00002879959", "311040"),

    # Complex / multi-instruction - 5
    (VERBOSE_STEROID, parsed("swallow", "TAB", dose(3.0, "tablet"), "oral", freq(1, interval=24, timing="with food"), sig_duration=duration(9), vehicle="with food", instructions=["taper schedule", "avoid alcohol", "take with full glass of water"], indication="for inflammation"), .87, "00054472825", "8640"),
    ("Take 40mg daily for 3 days, then 20mg daily for 3 days, then 10mg daily for 3 days, then stop", parsed("swallow", "TAB", dose(40.0, "mg"), "oral", freq(1, interval=24), sig_duration=duration(9), instructions=["taper schedule"], indication="for inflammation"), .89, "00054472825", "8640"),
    ("Instill 1 drop in right eye twice daily", parsed("apply", "SOL", None, "topical", freq(2, interval=12), site="right eye", indication="for eye infection"), .95, "00065043105", "312075"),
    ("Take with blue pill after lunch, skip if dizzy, call office if worse", None, .22, None, None),
    ("Take 1 capsule by mouth twice daily, then 1 capsule daily after rash improves", parsed("swallow", "CAP", dose(1.0, "capsule"), "oral", freq(2, interval=12), instructions=["conditional step-down after rash improves"]), .55, "00093316001", "197361"),

    # Pediatric weight-based - 3
    (VERBOSE_AMOX, parsed("swallow", "SOL", dose(6.5, "mL", 520.0), "oral", freq(2, interval=12), sig_duration=duration(10), vehicle="with milk", instructions=["shake well", "measure with oral syringe", "finish full course"], indication="for ear infection"), .91, "00093415573", "308189"),
    ("Give 8 mL by mouth three times daily for 10 days for ear infection", parsed("swallow", "SOL", dose(8.0, "mL", 400.0), "oral", freq(3, interval=8), sig_duration=duration(10), indication="for ear infection"), .94, "00093415573", "308189"),
    ("Give 5 mL by mouth twice daily for 10 days for ear infection", parsed("swallow", "SOL", dose(5.0, "mL", 250.0), "oral", freq(2, interval=12), sig_duration=duration(10), indication="for ear infection"), .94, "00093415573", "308189"),
]


SIGS: list[dict] = []

for index, spec in enumerate(SPECS, start=1):
    raw, structured, confidence, ndc, rxcui, *schedule = spec
    kwargs = {}

    if structured is None:
        kwargs.update(
            clean=None,
            warnings=["unable to parse structured sig"],
            dose_ok=None,
            route_ok=None,
            days_ok=None,
        )
    elif 0.3 <= confidence <= 0.6:
        kwargs["warnings"] = ["low confidence parse; prescriber directions require review"]

    if index in {18, 57}:
        kwargs["route_ok"] = False
        kwargs.setdefault("warnings", []).append("route and dose form appear incompatible")

    if index in {14, 39, 79}:
        kwargs["days_ok"] = False
        kwargs.setdefault("warnings", []).append("days supply inconsistent with dose frequency")

    if index in {44, 49, 50}:
        kwargs["max_exceeded"] = True
        kwargs["dose_ok"] = False
        kwargs.setdefault("warnings", []).append("maximum daily dose threshold exceeded")

    if index in {40, 41, 44, 45, 49, 50} and structured is not None:
        kwargs.setdefault("warnings", []).append("CII opioid PRN requires pharmacist review")

    SIGS.append(
        record(
            index,
            raw,
            structured,
            confidence,
            ndc=ndc,
            rxcui=rxcui,
            schedule=None if structured is None else (schedule[0] if schedule else "NON_CS"),
            **kwargs,
        )
    )


assert len(SIGS) == 80
assert len({sig["order_id"] for sig in SIGS}) == 80
assert all(len(sig["sig_text_raw"]) <= 1000 for sig in SIGS)
assert sum(sig["structured_sig"] is None for sig in SIGS) == 4
assert sum(sig["parse_confidence"] < 0.3 for sig in SIGS) == 4
assert sum(0.3 <= sig["parse_confidence"] <= 0.6 for sig in SIGS) == 5
assert sum(sig["max_daily_dose_exceeded"] for sig in SIGS) == 3
assert sum(sig["route_form_compatible"] is False for sig in SIGS) == 2
assert sum(sig["days_supply_consistent"] is False for sig in SIGS) == 3
assert sum(len(sig["sig_text_raw"]) > 500 for sig in SIGS) == 3
