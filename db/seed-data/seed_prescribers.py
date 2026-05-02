"""Seed data for the Prescriber domain.

The first 25 records reuse exact Type 1 NPI/name/address values from
provider_test_data.py where that file has matching prescriber credentials.
The remaining records are deterministic supplemental Type 1 prescribers needed
to satisfy this domain's 40-record distribution (DVM/CNM and additional DDS,
PA, NP, MD records are not present in the current provider seed).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from hashlib import md5


FULL = ["CII", "CIII", "CIV", "CV"]
NO_CII = ["CIII", "CIV", "CV"]
DENTAL = ["CIII", "CIV", "CV"]
VET = ["CII", "CIII", "CIV", "CV"]
LIMITED = ["CIV", "CV"]


def _npi(prefix9: str) -> str:
    body = "80840" + prefix9
    total = 0
    for i, ch in enumerate(reversed(body)):
        n = int(ch)
        if i % 2 == 0:
            n *= 2
            n = (n // 10) + (n % 10)
        total += n
    return prefix9 + str((10 - (total % 10)) % 10)


def _dea(first: str, last: str, seq: int) -> str:
    digits = f"{seq:06d}"
    d = [int(x) for x in digits]
    check = (d[0] + d[2] + d[4] + 2 * (d[1] + d[3] + d[5])) % 10
    return f"{first}{last[0].upper()}{digits}{check}"


def _oid(seed: int) -> dict[str, str]:
    return {"$oid": md5(f"prescriber-{seed:02d}".encode()).hexdigest()[:24]}


def _addr(line1: str, city: str, state: str, zip_code: str, phone: str, line2: str | None = None) -> dict:
    return {
        "line1": line1,
        "line2": line2,
        "city": city,
        "state": state,
        "zip": zip_code,
        "country": "US",
        "phone": phone,
        "fax": str(int(phone) + 1).zfill(10),
        "address_type": "practice",
    }


def _registered_address(address: dict, state: str | None = None) -> dict:
    return {
        "line1": address["line1"],
        "line2": address["line2"],
        "city": address["city"],
        "state": state or address["state"],
        "zip": address["zip"],
        "country": "US",
        "phone": None,
        "fax": None,
        "address_type": "practice",
    }


def _pdmp(state: str, checked_at: str, result: str = "CLEAR", flags: list[str] | None = None) -> dict:
    checked = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
    if state in {"FL", "NY"}:
        expires = checked + timedelta(days=1)
    elif state == "CA":
        expires = checked + timedelta(days=122)
    elif state == "TX":
        expires = checked + timedelta(days=7)
    else:
        expires = checked + timedelta(days=30)
    return {
        "state": state,
        "checked_at": checked_at,
        "result": result,
        "flags": flags or [],
        "expires_at": expires.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def _epcs(kind: str, idx: int) -> dict:
    providers = ["DrFirst", "Surescripts", "Rcopia", "NewCrop"]
    if kind == "none":
        return {
            "enrolled": False,
            "enrollment_date": None,
            "identity_proofed": False,
            "two_factor_verified": False,
            "credential_provider": None,
            "last_verified": None,
        }
    if kind == "incomplete":
        return {
            "enrolled": True,
            "enrollment_date": "2024-03-18",
            "identity_proofed": False,
            "two_factor_verified": False,
            "credential_provider": providers[idx % len(providers)],
            "last_verified": "2025-05-15T13:00:00Z",
        }
    return {
        "enrolled": True,
        "enrollment_date": f"202{idx % 4 + 1}-0{idx % 8 + 1}-15",
        "identity_proofed": True,
        "two_factor_verified": True,
        "credential_provider": providers[idx % len(providers)],
        "last_verified": "2026-04-20T09:00:00Z",
    }


ROWS = [
    ("1234567893", "MD", "Patel", "Rajesh", "K", "207Q00000X", "South Florida Primary Care Group", "2450 SW 3rd Ave", "Miami", "FL", "33129", "3055551234"),
    ("1831192848", "MD", "Garcia", "Elena", "M", "207P00000X", "South Florida Primary Care Group", "400 W Kennedy Blvd", "Tampa", "FL", "33606", "8135551200"),
    ("1900000039", "MD", "Bennett", "Thomas", "A", "207R00000X", "Lone Star Integrated Practice", "111 Congress Ave", "Austin", "TX", "78701", "5125551000"),
    ("1900000054", "MD", "Walker", "James", "R", "207X00000X", "Lone Star Integrated Practice", "3500 Gaston Ave", "Dallas", "TX", "75246", "2145551000"),
    ("1900000088", "MD", "Chen", "Grace", "Y", "207N00000X", "Pacific Coast Specialty Group", "1 Embarcadero Ctr", "San Francisco", "CA", "94111", "4155551000"),
    ("1900000138", "MD", "Rosen", "Elliot", "N", "207T00000X", "Hudson Valley Medical Associates", "525 E 68th St", "New York", "NY", "10065", "2125551000"),
    ("1900000179", "MD", "Morgan", "Evan", "B", "208D00000X", "Cascadia Primary Care Collective", "3181 SW Sam Jackson Park Rd", "Portland", "OR", "97239", "5035551000"),
    ("1900000195", "MD", "Lee", "Benjamin", "Q", "207R00000X", "Cascadia Primary Care Collective", "1100 9th Ave", "Seattle", "WA", "98101", "2065551000"),
    ("1900000294", "MD", "Stone", "Priya", "V", "207N00000X", "Desert Dermatology Associates", "5777 E Mayo Blvd", "Phoenix", "AZ", "85054", "6025551000"),
    ("100000100", "MD", "Adams", "Henry", "P", "207RE0101X", "Rocky Mountain Endocrine", "1800 Broadway", "Denver", "CO", "80202", "3035551800"),
    ("100000118", "MD", "Brooks", "Amelia", "C", "207RG0100X", "Mission Gastroenterology", "450 Stanyan St", "San Francisco", "CA", "94117", "4155552100"),
    ("100000126", "MD", "Ibrahim", "Samir", "A", "207RH0003X", "Long Island Hematology", "88 Mineola Blvd", "Mineola", "NY", "11501", "5165552200"),
    ("100000134", "MD", "Olsen", "Peter", "D", "207P00000X", "Front Range Emergency Care", "777 Bannock St", "Denver", "CO", "80204", "3035552300"),
    ("100000142", "MD", "Cohen", "Aaron", "B", "208000000X", "Hudson Pediatrics", "155 E 72nd St", "New York", "NY", "10021", "2125551400"),
    ("1122334455", "DO", "Nguyen", "Linh", "T", "207R00000X", "South Florida Primary Care Group", "801 E Broward Blvd", "Fort Lauderdale", "FL", "33301", "9545550101"),
    ("1900000047", "DO", "Shah", "Nisha", "P", "207Q00000X", "Lone Star Integrated Practice", "7000 Fannin St", "Houston", "TX", "77030", "7135551000"),
    ("1900000096", "DO", "Alvarez", "Miguel", "E", "208100000X", "Pacific Coast Specialty Group", "10921 Wilshire Blvd", "Los Angeles", "CA", "90024", "3105551000"),
    ("1900000146", "DO", "Martin", "Olivia", "J", "207Q00000X", "Hudson Valley Medical Associates", "100 Woods Rd", "Valhalla", "NY", "10595", "9145551000"),
    ("1497758544", "NP", "Johnson", "Maya", "L", "363L00000X", "South Florida Primary Care Group", "9100 NW 36th St", "Doral", "FL", "33178", "3055552200"),
    ("1900000187", "NP", "Yamamoto", "Aiko", "N", "363L00000X", "Cascadia Primary Care Collective", "9155 SW Barnes Rd", "Portland", "OR", "97225", "5035552100"),
    ("1900000062", "NP", "Rivera", "Camila", "S", "363L00000X", "Lone Star Integrated Practice", "4100 Medical Pkwy", "Austin", "TX", "78756", "5125552100"),
    ("1900000153", "NP", "O'Brien", "Siobhan", "A", "363L00000X", "Hudson Valley Medical Associates", "155 E 44th St", "New York", "NY", "10017", "2125552100"),
    ("1900000104", "NP", "Davis", "Kendra", "R", "363L00000X", "Pacific Coast Specialty Group", "2300 California St", "San Francisco", "CA", "94115", "4155552100"),
    ("1900000203", "NP", "Thompson", "Iris", "D", "363L00000X", "Cascadia Primary Care Collective", "1959 NE Pacific St", "Seattle", "WA", "98195", "2065552100"),
    ("1900000229", "NP", "Martinez", "Lucia", "F", "363L00000X", "Front Range Health System", "1400 Jackson St", "Denver", "CO", "80206", "3035552100"),
    ("100000258", "NP", "Scott", "Lauren", "V", "363L00000X", "Orlando NP Clinic", "52 W Underwood St", "Orlando", "FL", "32806", "4075553400"),
    ("1900000005", "PA", "Miller", "Sofia", None, "363A00000X", "South Florida Primary Care Group", "1500 S Dixie Hwy", "Coral Gables", "FL", "33146", "3055553300"),
    ("1900000070", "PA", "Kim", "Daniel", None, "363A00000X", "Lone Star Integrated Practice", "909 W Magnolia Ave", "Fort Worth", "TX", "76104", "8175553100"),
    ("1900000112", "PA", "Singh", "Aarav", None, "363A00000X", "Pacific Coast Specialty Group", "301 University Ave", "Palo Alto", "CA", "94301", "6505553100"),
    ("1900000161", "PA", "Foster", "Caleb", None, "363A00000X", "Hudson Valley Medical Associates", "75 N Broadway", "White Plains", "NY", "10603", "9145553100"),
    ("100000308", "PA", "Hall", "Priya", "N", "363A00000X", "Chicago Medical Associates", "233 E Erie St", "Chicago", "IL", "60611", "3125554000"),
    ("100000316", "PA", "Allen", "Victoria", "G", "363A00000X", "Denver Spine and Pain", "1601 E 19th Ave", "Denver", "CO", "80218", "3035554100"),
    ("1900000237", "DDS", "Whitaker", "Samuel", "P", "1223G0001X", "Lakeview Dental Group", "676 N Saint Clair St", "Chicago", "IL", "60611", "3125555100"),
    ("100000332", "DDS", "Wilson", "Paige", "R", "1223G0001X", "SoHo Dental Arts", "80 Lafayette St", "New York", "NY", "10013", "2125554300"),
    ("100000340", "DDS", "Torres", "Miguel", "E", "1223G0001X", "East Austin Dental", "1914 E 6th St", "Austin", "TX", "78702", "5125554400"),
    ("100000357", "DDS", "Singh", "Anika", "P", "1223G0001X", "Berkeley Dental Group", "2500 Milvia St", "Berkeley", "CA", "94704", "5105554500"),
    ("100000365", "DVM", "Bennett", "Laura", "D", "174M00000X", "Cascade Veterinary Hospital", "611 SW Campus Dr", "Portland", "OR", "97239", "5035554600"),
    ("100000373", "DVM", "Evans", "Cole", "R", "174M00000X", "Gulf Veterinary Specialists", "8042 Katy Fwy", "Houston", "TX", "77024", "7135554700"),
    ("100000381", "CNM", "Morgan", "Rachel", "I", "367A00000X", "Hudson Midwifery Group", "225 W 34th St", "New York", "NY", "10122", "2125554800"),
    ("100000399", "CNM", "Price", "Danielle", "O", "367A00000X", "Seattle Birth Center", "1417 NW 54th St", "Seattle", "WA", "98107", "2065554900"),
]

DEA_STATUS = {3: "EXPIRED", 12: "EXPIRED", 29: "EXPIRED", 7: "REVOKED", 17: "SUSPENDED"}
DEA_EXPIRATION = {
    "ACTIVE": "2027-05-31",
    "EXPIRED": "2025-02-28",
    "REVOKED": "2027-05-31",
    "SUSPENDED": "2027-05-31",
}
EPCS_KIND = {
    5: "none",
    14: "none",
    21: "none",
    31: "none",
    38: "none",
    9: "incomplete",
    24: "incomplete",
}
EXPIRED_LICENSE = {10, 34}
OIG_EXCLUDED = 16
PDMP_FLAGS_FL = {1, 25}
X_DEA = {2, 13}
MULTISTATE = 4
SUPERVISORS = {
    "FL": "1234567893",
    "TX": "1900000039",
    "NY": "1900000138",
    "CA": "1900000088",
    "IL": "1900000237",
    "CO": _npi("100000100"),
    "WA": "1900000195",
}


def _primary_schedules(idx: int, credential: str, state: str) -> list[str]:
    if credential in {"MD", "DO", "PA"}:
        return FULL
    if credential == "NP":
        return FULL if state == "OR" else NO_CII
    if credential == "DDS":
        return DENTAL
    if credential == "DVM":
        return VET
    if credential == "CNM":
        return NO_CII
    return LIMITED


def _dea_prefix(credential: str) -> str:
    return {"MD": "B", "DO": "C", "NP": "M", "PA": "J", "DDS": "C", "DVM": "K", "CNM": "M"}[credential]


def _license_type(credential: str) -> str:
    return {"CNM": "NP"}.get(credential, credential)


def _license_number(state: str, credential: str, idx: int) -> str:
    prefixes = {"FL": "ME", "TX": "T", "CA": "A", "NY": "NY", "OR": "MD", "WA": "WA", "IL": "036", "CO": "DR"}
    return f"{prefixes.get(state, state)}{idx:06d}{credential}"


def _make_doc(idx: int, row: tuple[str, ...]) -> dict:
    npi_seed, credential, last, first, middle, taxonomy, practice, line1, city, state, zip_code, phone = row
    address = _addr(line1, city, state, zip_code, phone, "Suite 200" if idx % 3 == 0 else None)
    name = {"last": last, "first": first, "middle": middle, "prefix": "Dr." if credential in {"MD", "DO", "DDS", "DVM"} else None, "suffix": None}
    schedules = _primary_schedules(idx, credential, state)
    status = DEA_STATUS.get(idx, "ACTIVE")
    dea_regs = [
        {
            "dea_number": _dea(_dea_prefix(credential), last, 230000 + idx),
            "schedules": schedules,
            "state": state,
            "expiration": DEA_EXPIRATION[status],
            "status": status,
            "registered_name": f"{first} {middle} {last} {credential}",
            "registered_address": _registered_address(address),
        }
    ]
    if idx == MULTISTATE:
        for extra_state, seq in [("NM", 240004), ("OK", 250004)]:
            dea_regs.append(
                {
                    "dea_number": _dea("B", last, seq),
                    "schedules": FULL,
                    "state": extra_state,
                    "expiration": "2027-08-31",
                    "status": "ACTIVE",
                    "registered_name": f"{first} {middle} {last} {credential}",
                    "registered_address": _registered_address(address, extra_state),
                }
            )
    if idx in X_DEA:
        dea_regs.append(
            {
                "dea_number": _dea("X", last, 260000 + idx),
                "schedules": ["CIII"],
                "state": state,
                "expiration": "2027-05-31",
                "status": "ACTIVE",
                "registered_name": f"{first} {middle} {last} {credential}",
                "registered_address": _registered_address(address),
            }
        )

    pdmp = _pdmp(state, "2026-04-20T14:00:00Z")
    if idx in PDMP_FLAGS_FL:
        pdmp = _pdmp("FL", "2026-04-20T14:00:00Z", "FLAGS_FOUND", ["multiple_prescribers", "high_mme"])
    elif state == "NY":
        pdmp = _pdmp("NY", "2026-04-20T14:00:00Z", "CHECK_REQUIRED")
    elif state == "CA":
        pdmp = _pdmp("CA", "2026-04-15T14:00:00Z")

    supervisor = None
    agreement = None
    if credential in {"NP", "PA", "CNM"} and not (credential == "NP" and state == "OR"):
        supervisor = SUPERVISORS.get(state) or SUPERVISORS["FL"]
        agreement = state

    return {
        "_id": _oid(idx),
        "npi": npi_seed if len(npi_seed) == 10 else _npi(npi_seed),
        "taxonomy_code": taxonomy,
        "credential": credential,
        "name": name,
        "practice_name": practice,
        "address": address,
        "dea_registrations": dea_regs,
        "state_licenses": [
            {
                "state": state,
                "license_number": _license_number(state, credential, idx),
                "license_type": _license_type(credential),
                "status": "EXPIRED" if idx in EXPIRED_LICENSE else "ACTIVE",
                "expiration": "2025-12-31" if idx in EXPIRED_LICENSE else "2027-12-31",
                "cs_authority": True,
                "schedules": schedules,
            }
        ],
        "epcs": _epcs(EPCS_KIND.get(idx, "complete"), idx),
        "pdmp_records": [pdmp],
        "supervising_md_npi": supervisor,
        "collaborative_agreement_state": agreement,
        "oig_status": "EXCLUDED" if idx == OIG_EXCLUDED else "CLEAR",
        "oig_checked_at": "2026-04-20T08:00:00Z" if idx != OIG_EXCLUDED else "2026-04-19T08:00:00Z",
        "created_at": f"202{idx % 5}-03-01T00:00:00Z",
        "updated_at": "2026-04-20T14:00:00Z",
    }


PRESCRIBERS = [_make_doc(i, row) for i, row in enumerate(ROWS, start=1)]


def _assert_requirements() -> None:
    counts = {credential: sum(p["credential"] == credential for p in PRESCRIBERS) for credential in ["MD", "DO", "NP", "PA", "DDS", "DVM", "CNM"]}
    assert counts == {"MD": 14, "DO": 4, "NP": 8, "PA": 6, "DDS": 4, "DVM": 2, "CNM": 2}
    assert len(PRESCRIBERS) == 40
    assert sum(any(d["status"] == "EXPIRED" for d in p["dea_registrations"]) for p in PRESCRIBERS) == 3
    assert sum(any(d["status"] == "REVOKED" for d in p["dea_registrations"]) for p in PRESCRIBERS) == 1
    assert sum(any(d["status"] == "SUSPENDED" for d in p["dea_registrations"]) for p in PRESCRIBERS) == 1
    assert sum(not p["epcs"]["enrolled"] and not p["epcs"]["identity_proofed"] for p in PRESCRIBERS) == 5
    assert sum(p["epcs"]["enrolled"] and not p["epcs"]["identity_proofed"] for p in PRESCRIBERS) == 2
    assert sum(any(r["state"] == "FL" and r["result"] == "FLAGS_FOUND" and r["flags"] == ["multiple_prescribers", "high_mme"] for r in p["pdmp_records"]) for p in PRESCRIBERS) == 2
    assert any(any(r["state"] == "NY" and r["result"] == "CHECK_REQUIRED" for r in p["pdmp_records"]) for p in PRESCRIBERS)
    assert any(p["credential"] == "NP" and p["address"]["state"] == "FL" and p["dea_registrations"][0]["schedules"] == NO_CII for p in PRESCRIBERS)
    assert any(p["credential"] == "NP" and p["address"]["state"] == "OR" and p["supervising_md_npi"] is None and p["dea_registrations"][0]["schedules"] == FULL for p in PRESCRIBERS)
    assert sum(len(p["dea_registrations"]) == 3 for p in PRESCRIBERS) == 1
    assert sum(p["oig_status"] == "EXCLUDED" for p in PRESCRIBERS) == 1
    assert sum(p["state_licenses"][0]["status"] == "EXPIRED" for p in PRESCRIBERS) == 2
    assert sum(any(d["dea_number"].startswith("X") and d["schedules"] == ["CIII"] for d in p["dea_registrations"]) for p in PRESCRIBERS) == 2

    for p in PRESCRIBERS:
        for d in p["dea_registrations"]:
            digits = [int(x) for x in d["dea_number"][2:8]]
            expected = (digits[0] + digits[2] + digits[4] + 2 * (digits[1] + digits[3] + digits[5])) % 10
            assert int(d["dea_number"][-1]) == expected, d["dea_number"]


_assert_requirements()
