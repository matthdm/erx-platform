from __future__ import annotations

from datetime import datetime, timezone
import random
import string


_RNG = random.Random(20260501)
_BASE64 = string.ascii_letters + string.digits + "-_"
_MBI_LETTERS = "ACDEFGHJKLMNPQRTUVWXY"
_MBI_ALNUM = _MBI_LETTERS + string.digits


def _oid(i: int) -> dict[str, str]:
    return {"$oid": f"6650f1a9d2c4b7e8a9{i:06x}"}


def _fernet_token() -> str:
    return "gAAAAA" + "".join(_RNG.choice(_BASE64) for _ in range(88))


def _mbi(i: int) -> str:
    rng = random.Random(9100 + i)
    return (
        rng.choice("123456789")
        + rng.choice(_MBI_LETTERS)
        + rng.choice(_MBI_ALNUM)
        + rng.choice(string.digits)
        + rng.choice(_MBI_LETTERS)
        + rng.choice(_MBI_ALNUM)
        + rng.choice(string.digits)
        + rng.choice(_MBI_LETTERS)
        + rng.choice(_MBI_ALNUM)
        + rng.choice(_MBI_ALNUM)
        + rng.choice(string.digits)
    )


def _phone(area: str, i: int) -> str:
    return f"{area}{(2300000 + i * 137) % 10000000:07d}"


def _email(first: str, last: str, i: int) -> str | None:
    if i % 5 not in {1, 2, 3}:
        return None
    domains = ["email.com", "examplemail.com", "healthmail.com"]
    return f"{first.lower()}.{last.lower()}{i}@{domains[i % len(domains)]}"


def _insurance(
    payer_id: str,
    payer_name: str,
    bin_value: str,
    pcn: str | None,
    i: int,
    coverage_type: str = "P",
    person_code: str = "01",
    relationship: str = "1",
    effective_date: str = "2024-01-01",
    termination_date: str | None = None,
) -> dict[str, str | None]:
    return {
        "payer_id": payer_id,
        "payer_name": payer_name,
        "bin": bin_value,
        "pcn": pcn,
        "group_id": None if payer_id == "MCARE" else f"GRP{i:05d}",
        "member_id": f"{payer_id}{i:09d}"[:20],
        "person_code": person_code,
        "relationship": relationship,
        "coverage_type": coverage_type,
        "effective_date": effective_date,
        "termination_date": termination_date,
    }


def _commercial_insurance(i: int, coverage_type: str = "P", expired: bool = False) -> dict[str, str | None]:
    plans = [
        ("CVS01", "CVS Caremark", "610415", "ADV"),
        ("ESI01", "Express Scripts", "004336", "MEDCO" if i % 2 else "ADV"),
        ("OPT01", "OptumRx", "610020", "ODRX"),
        ("HUM01", "Humana", "610191", "05400000"),
        ("PRIME", "Prime Therapeutics", "610011", "PRIME"),
    ]
    payer_id, payer_name, bin_value, pcn = plans[i % len(plans)]
    return _insurance(
        payer_id,
        payer_name,
        bin_value,
        pcn,
        i,
        coverage_type=coverage_type,
        termination_date="2025-02-28" if expired else None,
    )


def _medicare_insurance(i: int, coverage_type: str = "P", expired: bool = False) -> dict[str, str | None]:
    return _insurance(
        "MCARE",
        "Medicare Part D",
        "610014",
        None,
        i,
        coverage_type=coverage_type,
        termination_date="2025-03-31" if expired else None,
    )


def _medicaid_insurance(state: str, i: int, expired: bool = False) -> dict[str, str | None]:
    return _insurance(
        f"{state}MCD",
        f"{state} Medicaid",
        f"600{(i % 99) + 1:03d}",
        "MCD",
        i,
        termination_date="2025-04-30" if expired else None,
    )


def _allergy(
    name: str,
    allergy_class: str | None,
    reaction_type: str,
    severity: str,
    desc: str | None,
    onset: str | None,
    rxcui: str | None = None,
) -> dict[str, str | None]:
    return {
        "allergen_name": name,
        "allergen_ndc": None,
        "allergen_rxcui": rxcui,
        "allergen_class": allergy_class,
        "reaction_type": reaction_type,
        "severity": severity,
        "reaction_desc": desc,
        "onset_date": onset,
        "reported_by": "provider" if severity in {"3", "4"} else "patient",
    }


def _med(
    name: str,
    dose: str,
    sig: str,
    i: int,
    rxcui: str | None = None,
    npi: str | None = None,
    days_supply: int = 30,
) -> dict[str, str | int | None]:
    return {
        "drug_name": name,
        "ndc": f"{(10000000000 + i * 7919) % 100000000000:011d}",
        "rxcui": rxcui,
        "dose": dose,
        "sig_text": sig,
        "prescriber_npi": npi,
        "start_date": f"2025-{(i % 12) + 1:02d}-{(i % 25) + 1:02d}",
        "days_supply": days_supply,
    }


_NAMES = [
    ("Mary", "Johnson", "A", "Mrs.", None, "F"),
    ("Robert", "Williams", "L", "Mr.", None, "M"),
    ("Gloria", "Martinez", None, "Mrs.", None, "F"),
    ("James", "Brown", "T", "Mr.", "Sr.", "M"),
    ("Patricia", "Davis", "E", "Ms.", None, "F"),
    ("Charles", "Miller", None, "Mr.", None, "M"),
    ("Linda", "Garcia", "R", "Mrs.", None, "F"),
    ("George", "Wilson", "K", "Mr.", None, "M"),
    ("Barbara", "Anderson", None, "Ms.", None, "F"),
    ("Henry", "Taylor", "J", "Mr.", None, "M"),
    ("Ruth", "Thomas", None, "Mrs.", None, "F"),
    ("Miguel", "Hernandez", "C", "Mr.", None, "M"),
    ("Evelyn", "Moore", None, "Mrs.", None, "F"),
    ("Samuel", "Jackson", "P", "Mr.", "Jr.", "M"),
    ("Elaine", "White", None, "Ms.", None, "F"),
    ("Sarah", "Smith", "A", "Ms.", None, "F"),
    ("Daniel", "Nguyen", None, "Mr.", None, "M"),
    ("Jessica", "Rodriguez", "M", "Ms.", None, "F"),
    ("Carlos", "Lopez", None, "Mr.", None, "M"),
    ("Aisha", "Thompson", "T", "Dr.", None, "F"),
    ("Michael", "Chen", None, "Mr.", None, "M"),
    ("Amanda", "Clark", "N", "Ms.", None, "F"),
    ("Wei", "Zhang", None, "Mr.", None, "M"),
    ("Brian", "Lewis", "D", "Mr.", None, "M"),
    ("Natalie", "Walker", None, "Ms.", None, "F"),
    ("Kevin", "Hall", "B", "Mr.", None, "M"),
    ("Yolanda", "Young", None, "Ms.", None, "F"),
    ("Marcus", "Allen", "R", "Mr.", None, "M"),
    ("Linh", "Tran", None, "Ms.", None, "F"),
    ("Heather", "King", "S", "Ms.", None, "F"),
    ("Sofia", "Rivera", None, None, None, "F"),
    ("Ethan", "Wright", "J", "Mr.", None, "M"),
    ("Olivia", "Scott", None, "Ms.", None, "F"),
    ("Jiho", "Kim", None, "Mr.", None, "M"),
    ("Grace", "Green", "L", "Ms.", None, "F"),
    ("Mateo", "Gonzalez", None, None, None, "M"),
    ("Chloe", "Baker", "M", "Ms.", None, "F"),
    ("Ivan", "Petrov", None, "Mr.", None, "M"),
    ("Tanya", "Adams", "K", "Ms.", None, "F"),
    ("Ana", "Silva", None, "Mrs.", None, "F"),
    ("Noah", "Nelson", "P", None, None, "M"),
    ("Mia", "Carter", None, None, None, "F"),
    ("Jamal", "Mitchell", "Q", "Mr.", None, "M"),
    ("Hannah", "Perez", None, "Ms.", None, "F"),
    ("Derek", "Roberts", "V", "Mr.", None, "M"),
    ("Rosa", "Morales", None, "Ms.", None, "F"),
    ("Nadine", "Bennett", "F", "Ms.", None, "F"),
    ("Leo", "Torres", None, None, None, "M"),
    ("Darius", "Cooper", "H", "Mr.", None, "M"),
    ("Fatima", "Ali", None, "Ms.", None, "F"),
    ("Jean", "Moreau", "L", "Mr.", None, "M"),
    ("Tiffany", "Reed", None, "Ms.", None, "F"),
    ("Omar", "Hassan", "N", "Mr.", None, "M"),
    ("Kendra", "Bailey", None, "Ms.", None, "F"),
    ("Luis", "Santos", "G", "Mr.", None, "M"),
    ("Emily", "Brooks", None, "Ms.", None, "F"),
    ("Isabella", "Flores", None, None, None, "F"),
    ("Pavel", "Kowalski", "M", "Mr.", None, "M"),
    ("Mei", "Lin", None, "Ms.", None, "F"),
    ("Teresa", "Campbell", "D", "Mrs.", None, "F"),
]


_STATE_CITY_ZIP = [
    ("FL", "Miami", "33101", "305"),
    ("FL", "Tampa", "33602", "813"),
    ("FL", "Orlando", "32801", "407"),
    ("FL", "Jacksonville", "32202", "904"),
    ("FL", "St Petersburg", "33701", "727"),
    ("FL", "Hialeah", "33010", "305"),
    ("FL", "Tallahassee", "32301", "850"),
    ("FL", "Fort Myers", "33901", "239"),
    ("FL", "Sarasota", "34236", "941"),
    ("FL", "Lakeland", "33801", "863"),
    ("TX", "Houston", "77002", "713"),
    ("TX", "Dallas", "75201", "214"),
    ("TX", "Austin", "78701", "512"),
    ("TX", "San Antonio", "78205", "210"),
    ("TX", "Fort Worth", "76102", "817"),
    ("TX", "El Paso", "79901", "915"),
    ("TX", "Plano", "75024", "972"),
    ("TX", "Laredo", "78040", "956"),
    ("CA", "Los Angeles", "90012", "213"),
    ("CA", "San Diego", "92101", "619"),
    ("CA", "San Jose", "95113", "408"),
    ("CA", "Fresno", "93721", "559"),
    ("CA", "Sacramento", "95814", "916"),
    ("CA", "Oakland", "94612", "510"),
    ("CA", "Riverside", "92501", "951"),
    ("CA", "Irvine", "92614", "949"),
    ("NY", "New York", "10001", "212"),
    ("NY", "Buffalo", "14202", "716"),
    ("NY", "Rochester", "14604", "585"),
    ("NY", "Albany", "12207", "518"),
    ("NY", "Yonkers", "10701", "914"),
    ("NY", "Syracuse", "13202", "315"),
    ("NY", "Queens", "11375", "718"),
    ("OH", "Columbus", "43215", "614"),
    ("OH", "Cleveland", "44114", "216"),
    ("OH", "Cincinnati", "45202", "513"),
    ("OH", "Dayton", "45402", "937"),
    ("PA", "Philadelphia", "19103", "215"),
    ("PA", "Pittsburgh", "15222", "412"),
    ("PA", "Allentown", "18101", "610"),
    ("PA", "Erie", "16501", "814"),
    ("IL", "Chicago", "60601", "312"),
    ("IL", "Aurora", "60505", "630"),
    ("IL", "Rockford", "61101", "815"),
    ("IL", "Peoria", "61602", "309"),
    ("NC", "Charlotte", "28202", "704"),
    ("NC", "Raleigh", "27601", "919"),
    ("NC", "Durham", "27701", "919"),
    ("GA", "Atlanta", "30303", "404"),
    ("GA", "Savannah", "31401", "912"),
    ("GA", "Augusta", "30901", "706"),
    ("AZ", "Phoenix", "85004", "602"),
    ("AZ", "Tucson", "85701", "520"),
    ("AZ", "Mesa", "85201", "480"),
    ("WA", "Seattle", "98101", "206"),
    ("OR", "Portland", "97204", "503"),
    ("CO", "Denver", "80202", "303"),
    ("NJ", "Newark", "07102", "973"),
    ("MI", "Detroit", "48226", "313"),
    ("VA", "Richmond", "23219", "804"),
]


_NON_ENGLISH = {18: "es", 22: "zh", 28: "vi", 33: "ko", 39: "pt", 45: "es", 50: "fr", 56: "es"}
_MINORS = {30, 35, 40, 47, 56}
_VIP = {0, 19, 46}
_NO_PHONE = {2, 52}
_EXPIRED = {6, 17, 24, 38, 49}


def _patient_insurance(i: int, state: str) -> list[dict[str, str | None]]:
    if i < 15:
        entries = [_medicare_insurance(i, expired=i in _EXPIRED)]
        if i < 5:
            entries.append(_commercial_insurance(100 + i, coverage_type="S"))
        return entries
    if i < 45:
        dependent = i in _MINORS
        entries = [
            _commercial_insurance(
                i,
                expired=i in _EXPIRED,
            )
        ]
        if dependent:
            entries[0]["person_code"] = "03"
            entries[0]["relationship"] = "3"
        if 15 <= i <= 21:
            entries.append(_commercial_insurance(120 + i, coverage_type="S"))
        return entries
    if i < 55:
        entries = [_medicaid_insurance(state, i, expired=i in _EXPIRED)]
        if i in _MINORS:
            entries[0]["person_code"] = "03"
            entries[0]["relationship"] = "3"
        return entries
    return []


def _patient_allergies(i: int) -> list[dict[str, str | None]]:
    by_patient = {
        0: [
            _allergy("Penicillin", "penicillins", "AL", "4", "anaphylaxis", "2019-03-15", "7980"),
            _allergy("Sulfa drugs", "sulfonamides", "CR", "3", "angioedema", "2018-08-12"),
            _allergy("Aspirin", "NSAIDs", "IN", "2", "GI upset", "2020-01-18", "1191"),
            _allergy("Codeine", "opioids", "AL", "3", "hives", "2017-05-22", "2670"),
        ],
        5: [_allergy("Morphine", "opioids", "AL", "3", "urticaria", "2016-09-02", "7052")],
        12: [_allergy("Sulfa drugs", "sulfonamides", "CR", "3", "cross-reactive rash", "2021-04-04")],
        16: [_allergy("Penicillin", "penicillins", "AL", "4", "anaphylaxis", "2022-11-03", "7980")],
        25: [
            _allergy("Hydrocodone", "opioids", "AL", "3", "bronchospasm", "2015-12-09", "5489"),
            _allergy("Latex", None, "AL", "2", "contact rash", "2014-06-01"),
            _allergy("Sulfa drugs", "sulfonamides", "CR", "3", "facial swelling", "2018-10-14"),
            _allergy("Naproxen", "NSAIDs", "AE", "2", "gastritis", "2020-07-19", "7258"),
        ],
        43: [_allergy("Oxycodone", "opioids", "AL", "3", "angioedema", "2019-09-21", "7804")],
    }
    if i in by_patient:
        return by_patient[i]
    if i % 9 == 0:
        return [_allergy("Aspirin", "NSAIDs", "IN", "2", "stomach pain", "2020-02-10", "1191")]
    if i % 11 == 0:
        return [_allergy("Azithromycin", "macrolides", "AE", "1", "mild nausea", "2021-05-17", "18631")]
    return []


def _patient_medications(i: int) -> list[dict[str, str | int | None]]:
    if i == 20:
        return [
            _med("Oxycodone IR", "5mg", "Take 1 tablet every 6 hours as needed for pain", i, "7804", "1457392086", 7),
            _med("Naloxone nasal spray", "4mg", "Use 1 spray as needed for opioid overdose", i + 1, "1725064", "1457392086", 30),
        ]
    if i == 21:
        return [
            _med("Atorvastatin", "20mg", "Take 1 tablet nightly", i, "617318", "1982654321"),
            _med("Lisinopril", "10mg", "Take 1 tablet daily", i + 1, "29046", "1982654321"),
            _med("Metformin", "500mg", "Take 1 tablet twice daily with meals", i + 2, "6809", "1982654321"),
            _med("Albuterol HFA", "90mcg", "Inhale 2 puffs every 4 hours as needed", i + 3, "745679", "1982654321"),
            _med("Sertraline", "50mg", "Take 1 tablet each morning", i + 4, "36437", "1982654321"),
        ]
    if i == 31:
        return [_med("Alprazolam", "0.25mg", "Take 1 tablet at bedtime as needed", i, "596", "1043278990", 15)]
    meds = []
    if i % 4 == 0:
        meds.append(_med("Lisinopril", "10mg", "Take 1 tablet daily", i, "29046", f"18{i:08d}"[:10]))
    if i % 6 == 0:
        meds.append(_med("Metformin", "500mg", "Take 1 tablet twice daily", i + 40, "6809", f"17{i:08d}"[:10]))
    if i % 10 == 0 and i not in _MINORS:
        meds.append(_med("Atorvastatin", "20mg", "Take 1 tablet nightly", i + 80, "617318", f"16{i:08d}"[:10]))
    return meds[:5]


def _build_patients() -> list[dict]:
    patients = []
    for i, ((first, last, middle, prefix, suffix, gender), (state, city, zip_code, area)) in enumerate(
        zip(_NAMES, _STATE_CITY_ZIP)
    ):
        language = _NON_ENGLISH.get(i, "en")
        line2 = "Apt 2B" if i % 7 == 0 else None
        home = None if i in _NO_PHONE else _phone(area, i)
        cell = None if i in _NO_PHONE else _phone(area, i + 60)
        patients.append(
            {
                "_id": _oid(i),
                "mbi": _mbi(i) if i < 15 else None,
                "ssn_encrypted": _fernet_token(),
                "name": {
                    "last": last,
                    "first": first,
                    "middle": middle,
                    "prefix": prefix,
                    "suffix": suffix,
                },
                "dob": _fernet_token(),
                "gender": gender,
                "language": language,
                "address": {
                    "line1": f"{100 + i} {['Oak', 'Maple', 'Pine', 'Cedar', 'Main'][i % 5]} St",
                    "line2": line2,
                    "city": city,
                    "state": state,
                    "zip": zip_code,
                    "country": "US",
                },
                "phone_home": home,
                "phone_cell": cell,
                "email": _email(first, last, i),
                "insurance": _patient_insurance(i, state),
                "allergies": _patient_allergies(i),
                "active_medications": _patient_medications(i),
                "restricted_access": i in _VIP,
                "minor": i in _MINORS,
                "state_of_residence": state,
                "created_at": f"2025-{(i % 12) + 1:02d}-{(i % 25) + 1:02d}T10:{(i * 3) % 60:02d}:00Z",
                "updated_at": f"2025-{((i + 5) % 12) + 1:02d}-{((i + 7) % 25) + 1:02d}T14:{(i * 7) % 60:02d}:00Z",
                "source_system": "erx-platform",
            }
        )
    return patients


PATIENTS = _build_patients()


def _validate() -> None:
    assert len(PATIENTS) == 60
    assert sum(1 for p in PATIENTS if p["mbi"]) == 15
    assert sum(1 for p in PATIENTS if p["minor"]) == 5
    assert sum(1 for p in PATIENTS if p["language"] != "en") == 8
    assert sum(1 for p in PATIENTS if p["restricted_access"]) == 3
    assert sum(1 for p in PATIENTS if len(p["insurance"]) == 2) == 12
    assert sum(1 for p in PATIENTS if not p["insurance"]) == 5
    assert sum(1 for p in PATIENTS for ins in p["insurance"] if ins["termination_date"]) >= 5
    assert sum(1 for p in PATIENTS if p["phone_home"] is None and p["phone_cell"] is None) == 2
    assert sum(1 for p in PATIENTS if len(p["allergies"]) == 4) >= 2
    assert any(len(p["active_medications"]) == 5 for p in PATIENTS)
    assert all(p["address"]["state"] == p["state_of_residence"] for p in PATIENTS)
    assert all(len(p["ssn_encrypted"]) == 94 and len(p["dob"]) == 94 for p in PATIENTS)


_validate()
