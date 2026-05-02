# eRx Platform — Codex Test Data Generation Prompts
**All 9 Domains · Paste each section independently into Codex · Run in parallel**

Each prompt is self-contained. Copy from the `---BEGIN PROMPT---` marker to `---END PROMPT---`
and paste directly into Codex (or any capable LLM). All outputs are Python `list[dict]` ready
for direct MongoDB insertion via `collection.insert_many(records)`.

---

## How to run all 9 in parallel

Open 9 Codex sessions simultaneously. Paste one prompt per session. Each session is independent —
no cross-domain references are needed at generation time. After all datasets are generated, save
each output as `seed_[domain].py` and run in order:

```
1. seed_drugs.py          (no upstream deps)
2. seed_pharmacies.py     (no upstream deps)
3. seed_providers.py      (no upstream deps)
4. seed_prescribers.py    (references provider NPIs — use same NPI pool)
5. seed_patients.py       (no upstream deps)
6. seed_orders.py         (references patient_id, prescriber_npi, drug_ndc)
7. seed_sigs.py           (references order_id)
8. seed_eligibility.py    (references order_id, patient_id)
9. seed_prior_auths.py    (references order_id, patient_id)
```

---

---BEGIN PROMPT---
## DOMAIN 1: PATIENT — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx (electronic prescribing) platform's Patient domain.
Patients are the subjects of prescriptions. PHI fields (dob, ssn) are stored Fernet-encrypted
as strings. The platform uses patient state of residence to inject state-specific SOP rules into
the processing pipeline. Insurance BIN/PCN/Group are used for real-time NCPDP D.0 eligibility
routing to PBMs.

### Schema (Pydantic v2 / Beanie — generate as plain dicts for MongoDB insertion)

```python
# Enums you must respect:
Gender: "M" | "F" | "O" | "U"
AllergySeverity: "1"=Mild | "2"=Moderate | "3"=Severe | "4"=Anaphylaxis
AllergyReactionType: "AL"=Allergy | "IN"=Intolerance | "AE"=Adverse | "CR"=Cross-react

class PatientInsurance:
    payer_id: str           # 2–10 chars, e.g. "CVS01", "ESI01", "OPT01", "MCARE"
    payer_name: str         # full name e.g. "CVS Caremark", "Express Scripts"
    bin: str                # EXACTLY 6 digits, e.g. "610415", "004336", "610020"
    pcn: str | None         # up to 10 chars, e.g. "ADV", "MEDCO", None
    group_id: str | None    # up to 15 chars, e.g. "GRP12345", None
    member_id: str          # up to 20 chars, e.g. "U12345678901"
    person_code: str        # "01"=cardholder, "02"=spouse, "03"=child
    relationship: str       # "1"=self, "2"=spouse, "3"=child, "4"=other
    coverage_type: str      # "P"=Primary, "S"=Secondary, "T"=Tertiary
    effective_date: str     # ISO date "YYYY-MM-DD" or null
    termination_date: str   # ISO date or null

class KnownAllergy:
    allergen_name: str      # drug name or class, e.g. "Penicillin", "Sulfa drugs", "Aspirin"
    allergen_ndc: str | None  # 11-digit string or null
    allergen_rxcui: str | None
    allergen_class: str | None  # "penicillins", "NSAIDs", "sulfonamides", "opioids"
    reaction_type: AllergyReactionType
    severity: AllergySeverity   # "1"-"4"
    reaction_desc: str | None   # e.g. "hives", "anaphylaxis", "GI upset", "angioedema"
    onset_date: str | None      # ISO date
    reported_by: str | None     # "patient" | "provider" | "lab"

class ActiveMedication:
    drug_name: str
    ndc: str | None         # 11-digit
    rxcui: str | None
    dose: str | None        # e.g. "10mg", "500mg/5mL"
    sig_text: str | None    # e.g. "Take 1 tablet daily"
    prescriber_npi: str | None  # 10-digit
    start_date: str | None
    days_supply: int | None

class Patient:
    mbi: str | None         # Medicare Beneficiary Identifier — 11-char alphanumeric
                            # Pattern: [1-9][AC-HJ-NP-RT-Y][AC-HJ-NP-RT-Y0-9][0-9]
                            #          [AC-HJ-NP-RT-Y][AC-HJ-NP-RT-Y0-9][0-9]
                            #          [AC-HJ-NP-RT-Y][AC-HJ-NP-RT-Y0-9]{2}[0-9]
                            # null for non-Medicare patients
    ssn_encrypted: str      # simulate Fernet token: "gAAAAA..." + 80 random base64 chars
    name:
        last: str           # max 35 chars
        first: str          # max 35 chars
        middle: str | None
        prefix: str | None  # "Mr." | "Mrs." | "Ms." | "Dr." | null
        suffix: str | None  # "Jr." | "Sr." | "III" | null
    dob: str                # simulate Fernet token: "gAAAAA..." + 80 random base64 chars
    gender: "M" | "F" | "O" | "U"
    language: str           # BCP-47: "en" | "es" | "fr" | "zh" | "pt" | "vi" | "ko"
    address:
        line1: str          # max 30 chars
        line2: str | None
        city: str           # max 20 chars
        state: str          # 2-char USPS state code
        zip: str            # "NNNNN" or "NNNNN-NNNN"
        country: str        # "US"
    phone_home: str | None  # exactly 10 digits
    phone_cell: str | None  # exactly 10 digits
    email: str | None
    insurance: list[PatientInsurance]   # 1–3 entries
    allergies: list[KnownAllergy]       # 0–4 entries
    active_medications: list[ActiveMedication]  # 0–5 entries
    restricted_access: bool
    minor: bool             # true if age < 18
    state_of_residence: str  # 2-char state code — MUST match address.state
    created_at: str         # ISO datetime UTC
    updated_at: str         # ISO datetime UTC
    source_system: str      # "erx-platform"
```

### Instructions
Generate **60 realistic Patient documents** as a Python list of dicts named `PATIENTS`.
All dates as ISO strings. All datetimes as ISO UTC strings ending in "Z".

### Volume & Distribution

| Segment | Count | Notes |
|---|---|---|
| Medicare patients (mbi set, age 65+) | 15 | Must have MBI in correct format |
| Commercial insurance (no MBI) | 30 | Variety of PBMs: CVS, ESI, OptumRx |
| Medicaid patients | 10 | payer_name contains "Medicaid", lower income indicators |
| Uninsured | 5 | insurance=[] |
| Minors (age < 18) | 5 | minor=True, age 4–17, no Medicare |
| Non-English primary language | 8 | es, zh, vi, ko, pt, fr |
| Restricted access (VIP) | 3 | restricted_access=True |
| Multi-insurance (primary + secondary) | 12 | Two insurance entries |

### State Distribution (use realistic population weighting)
FL(10), TX(8), CA(8), NY(7), OH(4), PA(4), IL(4), NC(3), GA(3), AZ(3), WA(2), OR(2), CO(2), NJ(2), other states(1–2 each)

### Valid PBM BINs (use these actual values)
- CVS Caremark: BIN=610415, PCN=ADV
- Express Scripts: BIN=004336, PCN=MEDCO or ADV
- OptumRx: BIN=610020, PCN=ODRX
- Humana: BIN=610191, PCN=05400000
- Prime Therapeutics: BIN=610011, PCN=PRIME
- Medicare Part D (generic): BIN=610014, PCN=null
- Medicaid (state): BIN=600001–600099 range (use 6xxxxx pattern)

### Required Edge Cases (must include ALL of these)

1. **Anaphylaxis to penicillin** — severity="4", reaction_desc="anaphylaxis", allergen_class="penicillins" (at least 2 patients)
2. **Allergy to opioids** — allergen_class="opioids", severity="3" (at least 3 patients)
3. **Active controlled substance** — active_medications includes an opioid or benzo with prescriber_npi set
4. **Expired insurance** — termination_date in the past (at least 5 patients)
5. **Minor with parental insurance** — minor=True, person_code="03", relationship="3"
6. **Medicare patient with secondary commercial** — two insurance entries, coverage_type "P" then "S"
7. **No phone numbers** — phone_home=None, phone_cell=None (2 patients)
8. **Multiple allergies (4)** — at least 2 patients with 4 allergy entries
9. **Sulfa drug allergy with cross-reactivity** — allergen_class="sulfonamides", reaction_type="CR"
10. **Patient with 5 active medications** — active_medications list with 5 entries

### Output Format
```python
from datetime import datetime, timezone

PATIENTS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439011"},   # generate unique 24-hex ObjectId strings
        "mbi": "1EG4-TE5-MK72",                         # null for non-Medicare
        "ssn_encrypted": "gAAAAAbXdlZm5hbWUxMjM0NTY3ODkwYWJjZGVmZ2hpamtsbW5vcHFyc3R1dnd4eXoK...",
        "name": {"last": "Johnson", "first": "Mary", "middle": "A", "prefix": "Mrs.", "suffix": None},
        "dob": "gAAAAAbXdlZm5hbWUxMjM0NTY3ODkwYWJjZGVmZ2hpamtsbW5vcHFyc3R1dnd4eXoK...",
        "gender": "F",
        "language": "en",
        "address": {"line1": "123 Oak Street", "line2": None, "city": "Miami", "state": "FL", "zip": "33101", "country": "US"},
        "phone_home": "3051234567",
        "phone_cell": "3059876543",
        "email": "mary.johnson@email.com",
        "insurance": [
            {
                "payer_id": "CVS01",
                "payer_name": "CVS Caremark",
                "bin": "610415",
                "pcn": "ADV",
                "group_id": "GRP98765",
                "member_id": "U123456789",
                "person_code": "01",
                "relationship": "1",
                "coverage_type": "P",
                "effective_date": "2024-01-01",
                "termination_date": None
            }
        ],
        "allergies": [
            {
                "allergen_name": "Penicillin",
                "allergen_ndc": None,
                "allergen_rxcui": "7980",
                "allergen_class": "penicillins",
                "reaction_type": "AL",
                "severity": "4",
                "reaction_desc": "anaphylaxis — ER visit 2019",
                "onset_date": "2019-03-15",
                "reported_by": "provider"
            }
        ],
        "active_medications": [],
        "restricted_access": False,
        "minor": False,
        "state_of_residence": "FL",
        "created_at": "2025-01-15T10:30:00Z",
        "updated_at": "2025-06-20T14:22:00Z",
        "source_system": "erx-platform"
    },
    # ... 59 more records
]
```

### Additional Constraints
- ObjectIds: generate unique 24-character hex strings for `_id.$oid`
- SSN and DOB encrypted fields: use format `"gAAAAA"` + 88 chars of mixed base64 (simulate Fernet token)
- MBI format: `[1-9][A-Z][A-Z0-9][0-9][A-Z][A-Z0-9][0-9][A-Z][A-Z0-9]{2}[0-9]` — no dashes in data field (MBI is stored without dashes despite common display format)
- state_of_residence MUST always equal address.state
- Realistic US names — include Hispanic, Asian, African American, Eastern European names for diversity
- Email addresses: realistic format, about 60% of patients have email

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 2: PROVIDER — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Provider domain. Providers are NPI-registered
entities — either individuals (Type 1, NPI-1) or organizations (Type 2, NPI-2). Organizations
include group practices, clinics, hospitals. Individuals are clinicians who may or may not also be
Prescribers. OIG LEIE exclusion status is checked against the HHS OIG database — excluded
providers cannot participate in any federal healthcare program.

### Schema

```python
# Enums:
NPIType: "1"=Individual | "2"=Organization
OIGStatus: "CLEAR" | "EXCLUDED" | "PENDING"
NPPracticeAuthority: "FULL" | "REDUCED" | "RESTRICTED"

class ProviderAddress:
    line1: str
    line2: str | None
    city: str
    state: str          # 2-char
    zip: str            # NNNNN or NNNNN-NNNN
    country: str        # "US"
    phone: str | None   # 10 digits
    fax: str | None     # 10 digits
    address_type: str   # "practice" | "mailing"

class ProviderAffiliation:
    org_npi: str        # 10-digit NPI of the org they belong to
    org_name: str
    org_tax_id: str | None   # NN-NNNNNNN format
    role: str           # "member" | "owner" | "employee" | "contractor"
    active: bool
    effective_date: str | None   # ISO date

class Provider:
    npi: str            # EXACTLY 10 digits — use Luhn-valid NPIs
                        # Valid NPI examples to use:
                        # Type 1 (individual): 1234567893, 1023456789, 1122334455,
                        #   1588781508, 1457475523, 1831192848, 1700160130, 1497758544
                        # Type 2 (org): 1669432163, 1083893556, 1720382376, 1245319599
                        # Generate additional by following Luhn algorithm for NPI
    npi_type: "1" | "2"
    taxonomy_code: str  # NUCC taxonomy — see valid codes below
    taxonomy_desc: str
    # Type 1 fields (set for individuals, null for orgs):
    name:               # PatientName structure — last/first/middle/prefix/suffix
        last: str
        first: str
        middle: str | None
        prefix: str | None
        suffix: str | None
    credential: str | None   # "MD" | "DO" | "NP" | "PA" | "RPh" | "DDS" | "DVM" | "CNM" | "CRNA"
    np_authority: str | None  # "FULL" | "REDUCED" | "RESTRICTED" — only for NPs
    supervising_md_npi: str | None   # required for NP in RESTRICTED/REDUCED states
    # Type 2 fields (set for orgs, null for individuals):
    org_name: str | None
    org_ein: str | None      # NN-NNNNNNN format e.g. "52-1234567"
    addresses: list[ProviderAddress]
    affiliations: list[ProviderAffiliation]
    oig_status: "CLEAR" | "EXCLUDED" | "PENDING"
    oig_checked_at: str | None   # ISO datetime UTC
    oig_check_expires: str | None   # ISO datetime UTC (24h after check)
    practice_states: list[str]   # list of 2-char state codes
    created_at: str
    updated_at: str
```

### NUCC Taxonomy Codes (use these valid codes)
| Code | Description |
|---|---|
| 207Q00000X | Family Medicine |
| 207R00000X | Internal Medicine |
| 208D00000X | General Practice |
| 213ES0103X | Podiatry |
| 363L00000X | Nurse Practitioner |
| 363A00000X | Physician Assistant |
| 261QP2300X | Primary Care Clinic |
| 282N00000X | General Acute Care Hospital |
| 333600000X | Pharmacy |
| 208100000X | Physical Medicine & Rehabilitation |
| 207T00000X | Neurological Surgery |
| 207X00000X | Orthopaedic Surgery |
| 2084P0800X | Psychiatry |
| 207N00000X | Dermatology |
| 207P00000X | Emergency Medicine |

### Instructions
Generate **35 Provider documents** as a Python list of dicts named `PROVIDERS`.

### Volume & Distribution

| Segment | Count | Notes |
|---|---|---|
| NPI Type 1 — MD/DO | 14 | Individual physicians |
| NPI Type 1 — NP | 7 | Nurse Practitioners with np_authority set |
| NPI Type 1 — PA | 4 | Physician Assistants |
| NPI Type 1 — RPh | 3 | Pharmacist-prescribers |
| NPI Type 2 — Group Practice | 5 | Organizations (orgs) |
| NPI Type 2 — Hospital | 2 | Large hospital systems |

### State Distribution
FL(7), TX(6), CA(6), NY(5), OR(3), WA(3), CO(2), IL(2), other(1 each)

### NP Practice Authority Distribution
- FL NPs: RESTRICTED (physician supervision required)
- CA NPs: RESTRICTED
- OR NPs: FULL (full practice authority)
- WA NPs: FULL
- CO NPs: FULL
- TX NPs: REDUCED (collaborative agreement required)
- NY NPs: REDUCED

### Required Edge Cases (must include ALL)

1. **OIG EXCLUDED provider** — oig_status="EXCLUDED", oig_checked_at set (2 providers)
2. **OIG PENDING** — oig_status="PENDING" (1 provider)
3. **NP in RESTRICTED state without supervising MD** — np_authority="RESTRICTED", supervising_md_npi=None (edge case — platform should catch this)
4. **NP in FULL practice state** — OR or WA, np_authority="FULL", supervising_md_npi=None (valid)
5. **Group practice org** with 5+ affiliated individual providers (affiliations list on the individuals pointing to org NPI)
6. **Provider in multiple states** — practice_states with 3+ states (e.g. multistate compact)
7. **Expired OIG check** — oig_check_expires in the past (3 providers — platform should re-check)
8. **Hospital system** — NPI Type 2, org_name includes "Health System" or "Medical Center"
9. **Retired/inactive affiliation** — affiliation with active=False
10. **DDS provider** — credential="DDS", taxonomy indicating dentistry — can prescribe limited controlled substances

### Output Format
```python
PROVIDERS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439020"},
        "npi": "1588781508",
        "npi_type": "1",
        "taxonomy_code": "207Q00000X",
        "taxonomy_desc": "Family Medicine",
        "name": {"last": "Patel", "first": "Rajesh", "middle": "K", "prefix": "Dr.", "suffix": None},
        "credential": "MD",
        "np_authority": None,
        "supervising_md_npi": None,
        "org_name": None,
        "org_ein": None,
        "addresses": [
            {
                "line1": "2450 SW 3rd Ave",
                "line2": "Suite 210",
                "city": "Miami",
                "state": "FL",
                "zip": "33129",
                "country": "US",
                "phone": "3055551234",
                "fax": "3055551235",
                "address_type": "practice"
            }
        ],
        "affiliations": [
            {
                "org_npi": "1669432163",
                "org_name": "South Florida Primary Care Group",
                "org_tax_id": "65-1234567",
                "role": "member",
                "active": True,
                "effective_date": "2020-03-01"
            }
        ],
        "oig_status": "CLEAR",
        "oig_checked_at": "2025-06-01T08:00:00Z",
        "oig_check_expires": "2025-06-02T08:00:00Z",
        "practice_states": ["FL"],
        "created_at": "2020-03-01T00:00:00Z",
        "updated_at": "2025-06-01T08:00:00Z"
    },
    # ... 34 more
]
```

### Additional Constraints
- All NPIs must be 10-digit strings — use the seed NPIs listed above and generate additional following the pattern (do not use made-up random numbers)
- Org providers: set name=None, credential=None, np_authority=None; set org_name and org_ein
- Individual providers: set org_name=None, org_ein=None
- oig_check_expires = oig_checked_at + 24 hours
- For NP providers in REDUCED practice states: supervising_md_npi should reference another provider's NPI in the dataset

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 3: PRESCRIBER — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Prescriber domain. A Prescriber IS a Provider
(NPI-1 individual) with additional DEA registration(s), state medical license(s), EPCS enrollment,
and PDMP check records. This domain drives the most compliance rules: DEA schedule authority,
EPCS enrollment for controlled substances, PDMP check requirements, NP/PA supervision requirements,
and OIG exclusion. DEA numbers have a strict format and Luhn-style check digit.

### DEA Number Format
- Format: `[A-U (no E,I,O,Q,Z)][A-Z][7 digits]`
- First letter: Registrant type (A=Hospital, B=Physician, C=Practitioner, D=Teaching, F=Researcher,
  G=Importer, H=Exporter, J=Mid-level, K=Vet, M=Mid-level, P=Importer, R=Importer, S=Narcotic,
  T=Vet, U=Researcher, X=Buprenorphine DATA waiver)
- Second letter: First letter of registrant's last name
- 7 digits: registration number (last digit is check digit)
- Valid example: "BW1234563" — check digit: sum of (d1+d3+d5) + 2*(d2+d4+d6), take last digit
- Generate plausible DEA numbers using this pattern: first letter B or C or F or J or M,
  second letter = first letter of prescriber's last name

### Schema

```python
# Enums: DEASchedule: "CII"|"CIII"|"CIV"|"CV"|"NON_CS"

class DEARegistration:
    dea_number: str     # see format above
    schedules: list     # ["CII","CIII","CIV","CV"] for full CS authority
                        # ["CIII","CIV","CIV"] for NPs in some states
                        # ["CIV","CV"] for limited authority
    state: str          # 2-char state of DEA registration
    expiration: str     # ISO date — some must be in past (expired)
    status: str         # "ACTIVE" | "EXPIRED" | "SUSPENDED" | "REVOKED"
    registered_name: str   # full name as on DEA certificate
    registered_address:    # ProviderAddress structure

class StateLicense:
    state: str
    license_number: str   # format varies by state: "ME12345" | "0123456" | "MD-12345"
    license_type: str     # "MD" | "DO" | "NP" | "PA" | "DDS" | "DVM" | "RPh"
    status: str           # "ACTIVE" | "EXPIRED" | "SUSPENDED" | "INACTIVE"
    expiration: str       # ISO date
    cs_authority: bool    # controlled substance prescribing authority
    schedules: list       # state-authorized schedules — may be subset of DEA schedules

class EPCSEnrollment:
    enrolled: bool
    enrollment_date: str | None     # ISO date
    identity_proofed: bool          # NIST IAL3 completed
    two_factor_verified: bool       # DEA 21 CFR 1311 2FA
    credential_provider: str | None  # "DrFirst" | "Surescripts" | "Rcopia" | "NewCrop"
    last_verified: str | None       # ISO datetime UTC

class PDMPRecord:
    state: str
    checked_at: str         # ISO datetime UTC
    result: str             # "CLEAR" | "FLAGS_FOUND" | "CHECK_REQUIRED" | "ERROR"
    flags: list[str]        # e.g. ["multiple_prescribers", "early_refill_pattern", "high_mme"]
    expires_at: str         # ISO datetime UTC — TTL varies:
                            # FL: 24h, NY: 24h, CA: 4 months, TX: 7 days

class Prescriber:
    npi: str                # 10-digit — must align with Provider dataset NPIs (Type 1)
    taxonomy_code: str
    credential: str         # "MD" | "DO" | "NP" | "PA" | "DDS" | "DVM" | "CNM"
    name:                   # last/first/middle/prefix/suffix
    practice_name: str | None
    address:                # ProviderAddress
    dea_registrations: list[DEARegistration]
    state_licenses: list[StateLicense]
    epcs:                   # EPCSEnrollment
    pdmp_records: list[PDMPRecord]
    supervising_md_npi: str | None
    collaborative_agreement_state: str | None
    oig_status: str         # "CLEAR" | "EXCLUDED"
    oig_checked_at: str | None
    created_at: str
    updated_at: str
```

### Instructions
Generate **40 Prescriber documents** as a Python list of dicts named `PRESCRIBERS`.
Use the same NPI values as the NPI Type 1 individuals in the Provider dataset.

### Volume & Distribution

| Segment | Count | Notes |
|---|---|---|
| MD — full DEA CII-CV | 14 | Board-certified physicians, full schedule authority |
| DO — full DEA CII-CV | 4 | Doctors of Osteopathy |
| NP — DEA CIII-CV only | 8 | NPs with limited schedule authority in most states |
| PA — DEA CII-CV | 6 | Physician Assistants |
| DDS — DEA CIII-V | 4 | Dentists — limited prescribing |
| DVM — DEA CII-V | 2 | Veterinarians |
| CNM — DEA CIII-V | 2 | Certified Nurse Midwives |

### Required Edge Cases (must include ALL)

1. **Expired DEA registration** — status="EXPIRED", expiration in past (3 prescribers)
2. **Revoked DEA** — status="REVOKED" (1 prescriber — high severity)
3. **EPCS not enrolled** — enrolled=False, identity_proofed=False (5 prescribers — cannot e-prescribe CII)
4. **EPCS enrolled but identity not proofed** — enrolled=True, identity_proofed=False (2 prescribers — EPCS incomplete)
5. **PDMP flags found** — result="FLAGS_FOUND", flags=["multiple_prescribers","high_mme"] in FL (2 prescribers)
6. **NY I-STOP PDMP** — PDMPRecord for NY state, result="CHECK_REQUIRED" (mandatory for CII-CV in NY)
7. **CA CURES long TTL** — PDMPRecord for CA with expires_at 4 months from checked_at
8. **NP in FL** — credential="NP", state="FL", DEA schedules=["CIII","CIV","CV"] (no CII for FL NPs)
9. **NP in OR full practice** — credential="NP", state="OR", supervising_md_npi=None, full DEA
10. **Prescriber with 3 state DEA registrations** — dea_registrations list with 3 entries (multistate)
11. **OIG excluded prescriber** — oig_status="EXCLUDED" (1 prescriber — must be caught by platform)
12. **Expired state medical license** — state_licenses[0].status="EXPIRED" (2 prescribers)
13. **DATA 2000 waiver (X-DEA)** — dea_number starts with "X", schedules=["CIII"] (buprenorphine) (2 prescribers)
14. **Suspended DEA** — status="SUSPENDED" (1 prescriber)

### Output Format
```python
PRESCRIBERS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439030"},
        "npi": "1588781508",
        "taxonomy_code": "207Q00000X",
        "credential": "MD",
        "name": {"last": "Patel", "first": "Rajesh", "middle": "K", "prefix": "Dr.", "suffix": None},
        "practice_name": "South Florida Primary Care",
        "address": {
            "line1": "2450 SW 3rd Ave", "line2": "Suite 210",
            "city": "Miami", "state": "FL", "zip": "33129", "country": "US",
            "phone": "3055551234", "fax": "3055551235", "address_type": "practice"
        },
        "dea_registrations": [
            {
                "dea_number": "BP1234563",
                "schedules": ["CII", "CIII", "CIV", "CV"],
                "state": "FL",
                "expiration": "2027-04-30",
                "status": "ACTIVE",
                "registered_name": "Rajesh K Patel MD",
                "registered_address": {
                    "line1": "2450 SW 3rd Ave", "line2": None,
                    "city": "Miami", "state": "FL", "zip": "33129", "country": "US",
                    "phone": None, "fax": None, "address_type": "practice"
                }
            }
        ],
        "state_licenses": [
            {
                "state": "FL",
                "license_number": "ME123456",
                "license_type": "MD",
                "status": "ACTIVE",
                "expiration": "2026-01-31",
                "cs_authority": True,
                "schedules": ["CII", "CIII", "CIV", "CV"]
            }
        ],
        "epcs": {
            "enrolled": True,
            "enrollment_date": "2022-06-15",
            "identity_proofed": True,
            "two_factor_verified": True,
            "credential_provider": "DrFirst",
            "last_verified": "2025-01-10T09:00:00Z"
        },
        "pdmp_records": [
            {
                "state": "FL",
                "checked_at": "2025-06-20T14:00:00Z",
                "result": "CLEAR",
                "flags": [],
                "expires_at": "2025-06-21T14:00:00Z"
            }
        ],
        "supervising_md_npi": None,
        "collaborative_agreement_state": None,
        "oig_status": "CLEAR",
        "oig_checked_at": "2025-06-01T08:00:00Z",
        "created_at": "2020-03-01T00:00:00Z",
        "updated_at": "2025-06-20T14:00:00Z"
    },
    # ... 39 more
]
```

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 4: DRUG — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Drug domain. Drug records are the reference
catalog — looked up by NDC, RxCUI (RxNorm), or GPI. They contain regulatory classification (DEA
schedule), FDA REMS program flags, known drug interactions, safe dosage ranges, and ISMP High-Alert
designations. NDC is 11 digits (5-4-2 format stored without dashes). RxCUI is the RxNorm concept
identifier from the NLM database.

### Schema

```python
class DrugInteraction:
    interacting_rxcui: str
    interacting_name: str
    severity: str       # "MAJOR" | "MODERATE" | "MINOR" | "CONTRAINDICATED"
    mechanism: str | None
    clinical_effect: str | None
    management: str | None
    documentation_level: str | None  # "EXCELLENT" | "GOOD" | "FAIR"

class DosageRange:
    route: str          # "oral" | "subcutaneous" | "intravenous" | "topical" | "inhalation"
    min_dose_mg: float | None
    max_dose_mg: float | None
    max_daily_dose_mg: float | None
    pediatric_max_mg_per_kg: float | None
    renal_adjustment: bool
    hepatic_adjustment: bool

class Drug:
    ndc: str            # EXACTLY 11 digits, no dashes — e.g. "00406052301"
    ndc_formatted: str  # with dashes: "00406-0523-01"
    rxcui: str          # RxNorm CUI — numeric string
    gpi: str | None     # 14-digit Generic Product Identifier
    labeler_code: str   # first 5 digits of NDC

    brand_name: str | None
    generic_name: str   # INN name
    drug_class: str | None

    dose_form: str      # NCPDP/FMT code: "TAB"|"CAP"|"SOL"|"SUS"|"INJ"|"PAT"|"CRE"|"OIN"|"INH"|"SUP"
    dose_form_desc: str  # human readable
    strength: str       # numeric only: "500" | "10" | "0.025" | "200"
    strength_unit: str  # "mg" | "mcg" | "g" | "mEq" | "units" | "%" | "mg/mL"
    route: str          # "oral" | "topical" | "subcutaneous" | "inhalation" | "intravenous" | "rectal"
    package_size: float | None
    package_unit: str | None  # "EA" | "ML" | "GM"

    dea_schedule: str   # "CII" | "CIII" | "CIV" | "CV" | "NON_CS"
    rems_required: bool
    rems_program: str | None   # "iPLEDGE" | "TIRF REMS" | "Clozapine REMS" | "REMS for Opioids" | "BCMA REMS"
    pregnancy_cat: str | None  # "A" | "B" | "C" | "D" | "X" | "N/A"
    controlled_in_states: list[str]

    known_interactions: list[DrugInteraction]
    dosage_ranges: list[DosageRange]
    ismp_high_alert: bool
    lasa_drugs: list[str]

    data_source: str    # "rxnorm"
    last_updated: str   # ISO datetime
    expires_at: str | None  # 7 days from last_updated
```

### Instructions
Generate **55 Drug documents** as a Python list of dicts named `DRUGS`.
Use REAL drug names, NDC patterns, RxCUI values, and accurate clinical data.

### Volume & Distribution

| Segment | Count | DEA | Examples |
|---|---|---|---|
| Opioid analgesics | 8 | CII | oxycodone, hydrocodone/APAP, morphine, fentanyl patch, hydromorphone |
| Stimulants | 4 | CII | amphetamine salts, methylphenidate, lisdexamfetamine |
| Buprenorphine products | 3 | CIII | Suboxone, Sublocade, Brixia |
| Benzodiazepines | 5 | CIV | alprazolam, diazepam, lorazepam, clonazepam, temazepam |
| Sleep aids | 3 | CIV | zolpidem, eszopiclone, zaleplon |
| Tramadol | 2 | CIV | tramadol IR, tramadol ER |
| Cough/codeine preps | 2 | CV | promethazine/codeine, guaifenesin/codeine |
| Antibiotics | 6 | NON_CS | amoxicillin, azithromycin, doxycycline, ciprofloxacin, cephalexin, trimethoprim/sulfamethoxazole |
| Antihypertensives | 5 | NON_CS | lisinopril, amlodipine, metoprolol, losartan, hydrochlorothiazide |
| Statins | 4 | NON_CS | atorvastatin, rosuvastatin, simvastatin, pravastatin |
| Diabetes | 4 | NON_CS | metformin, glipizide, sitagliptin, empagliflozin |
| Antidepressants/psych | 5 | NON_CS | sertraline, escitalopram, quetiapine, aripiprazole, venlafaxine |
| REMS drugs | 4 | various | isotretinoin (iPLEDGE), clozapine (Clozapine REMS), fentanyl buccal (TIRF), lenalidomide (BCMA) |

### Real Drug Data to Use (verified clinical data)

| Generic | Brand | NDC (11-digit) | RxCUI | Schedule | Dose |
|---|---|---|---|---|---|
| oxycodone HCl | OxyContin | 00590030010 | 1049502 | CII | 10mg TAB |
| hydrocodone/APAP | Norco | 00406052301 | 857005 | CII | 5/325mg TAB |
| morphine sulfate ER | MS Contin | 00054023525 | 892494 | CII | 15mg TAB |
| fentanyl | Duragesic | 00045081015 | 583490 | CII | 25mcg/hr PAT |
| methylphenidate HCl | Ritalin | 00078034305 | 40114 | CII | 10mg TAB |
| alprazolam | Xanax | 00009002901 | 308047 | CIV | 0.5mg TAB |
| zolpidem tartrate | Ambien | 00024519610 | 836466 | CIV | 10mg TAB |
| tramadol HCl | Ultram | 00527165701 | 41493 | CIV | 50mg TAB |
| amoxicillin | Amoxil | 00093416201 | 723 | NON_CS | 500mg CAP |
| azithromycin | Zithromax | 00069305575 | 308460 | NON_CS | 250mg TAB |
| lisinopril | Prinivil | 00006020168 | 29046 | NON_CS | 10mg TAB |
| atorvastatin | Lipitor | 00071015640 | 83367 | NON_CS | 40mg TAB |
| metformin HCl | Glucophage | 00087600101 | 6809 | NON_CS | 500mg TAB |
| sertraline HCl | Zoloft | 00049494030 | 36437 | NON_CS | 50mg TAB |
| isotretinoin | Accutane | 00004021069 | 5640 | NON_CS | 40mg CAP (REMS: iPLEDGE) |

### Required Edge Cases (must include ALL)

1. **REMS — iPLEDGE (isotretinoin)** — rems_required=True, rems_program="iPLEDGE", pregnancy_cat="X"
2. **REMS — TIRF (fentanyl buccal)** — rems_required=True, rems_program="TIRF REMS", dea_schedule="CII"
3. **REMS — Clozapine REMS** — rems_required=True, rems_program="Clozapine REMS", ismp_high_alert=True
4. **ISMP High-Alert** — ismp_high_alert=True for: fentanyl, morphine, warfarin, insulin, methotrexate, hydromorphone
5. **LASA drug** — lasa_drugs populated for: hydroxyzine/hydralazine, clonidine/clonazepam, Zyrtec/Zantac
6. **MAJOR drug interaction** — oxycodone with interaction severity="MAJOR" against benzodiazepine (CNS depression)
7. **CONTRAINDICATED interaction** — MAOIs contraindicated with SSRIs/tramadol
8. **Renal adjustment required** — renal_adjustment=True for: metformin, gabapentin, ciprofloxacin
9. **Hepatic adjustment required** — hepatic_adjustment=True for: statins, acetaminophen
10. **State-controlled beyond federal** — tramadol: controlled_in_states=["AR","KY","MN","MS","TN"] (some states schedule CIV)
11. **Pregnancy Category X** — isotretinoin, finasteride, thalidomide — absolute contraindication
12. **Pediatric dosing** — amoxicillin, azithromycin: pediatric_max_mg_per_kg set

### Output Format
```python
DRUGS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439040"},
        "ndc": "00406052301",
        "ndc_formatted": "00406-0523-01",
        "rxcui": "857005",
        "gpi": "65100010000315",
        "labeler_code": "00406",
        "brand_name": "Norco",
        "generic_name": "hydrocodone/acetaminophen",
        "drug_class": "Opioid Analgesic Combination",
        "dose_form": "TAB",
        "dose_form_desc": "Tablet",
        "strength": "5/325",
        "strength_unit": "mg",
        "route": "oral",
        "package_size": 100.0,
        "package_unit": "EA",
        "dea_schedule": "CII",
        "rems_required": False,
        "rems_program": None,
        "pregnancy_cat": "C",
        "controlled_in_states": [],
        "known_interactions": [
            {
                "interacting_rxcui": "308047",
                "interacting_name": "alprazolam",
                "severity": "MAJOR",
                "mechanism": "CNS depression additive effect",
                "clinical_effect": "Respiratory depression, sedation, coma, death",
                "management": "Avoid combination; if necessary use lowest dose and monitor closely",
                "documentation_level": "EXCELLENT"
            }
        ],
        "dosage_ranges": [
            {
                "route": "oral",
                "min_dose_mg": 5.0,
                "max_dose_mg": 10.0,
                "max_daily_dose_mg": 60.0,
                "pediatric_max_mg_per_kg": None,
                "renal_adjustment": True,
                "hepatic_adjustment": True
            }
        ],
        "ismp_high_alert": True,
        "lasa_drugs": ["hydromorphone", "morphine"],
        "data_source": "rxnorm",
        "last_updated": "2025-06-01T00:00:00Z",
        "expires_at": "2025-06-08T00:00:00Z"
    },
    # ... 54 more
]
```

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 5: SIG — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Sig (signature/directions) domain. A SigRecord
stores both the original free-text sig from the prescriber and the structured parsed result.
NCPDP SCRIPT 2017071 SigText has a 1000-character maximum. The structured sig follows NCPDP
Structured and Codified Sig format with SNOMED-coded routes, delivery methods, and FMT dose forms.
Approximately 5% of sigs are un-parseable (parse_confidence < 0.3). Sigs link to orders via order_id.

### Schema

```python
class SigDoseQuantity:
    numeric_value: float   # e.g. 1.0, 2.0, 0.5, 5.0, 10.0
    unit: str              # SNOMED: "mg" | "mL" | "tablet" | "capsule" | "puff" | "unit" | "patch"
    calculated_dose: float | None  # pediatric weight-based (mg)

class SigFrequency:
    frequency_value: int   # e.g. 1, 2, 3, 4, 6
    frequency_unit: str    # "day" | "week" | "hour" | "month"
    interval_value: int | None  # e.g. 6, 8, 12 — hours between doses
    interval_unit: str | None   # "hour"
    timing_event: str | None    # "with food" | "at bedtime" | "upon waking" | "with breakfast"
    as_needed: bool
    as_needed_reason: str | None  # "for pain" | "for anxiety" | "for sleep" | "for nausea"

class SigDuration:
    value: int
    unit: str   # "day" | "week" | "month" | "year"

class ParsedSig:
    dose_delivery_method: str | None   # "swallow" | "inject" | "inhale" | "apply" | "dissolve" | "chew"
    dose_form: str | None              # "TAB" | "CAP" | "SOL" | "PAT" | "INH" | "CRE"
    dose_quantity: SigDoseQuantity | None
    route: str | None                  # "oral" | "subcutaneous" | "topical" | "inhalation"
    frequency: SigFrequency | None
    duration: SigDuration | None
    max_dose_per_period: SigDoseQuantity | None
    site: str | None                   # "left eye" | "right ear" | "affected area" | "abdomen"
    vehicle: str | None                # "in water" | "with food" | "with milk"
    additional_instructions: list[str] # ["do not crush" | "avoid alcohol" | "take with full glass of water"]
    indication: str | None             # "for blood pressure" | "for pain" | "for infection"

class SigRecord:
    order_id: str       # reference to an order ObjectId (use placeholder IDs from order dataset)
    sig_text_raw: str   # original free text — MAX 1000 chars
    sig_text_clean: str | None   # normalized version
    structured_sig: ParsedSig | None
    parse_confidence: float | None  # 0.0–1.0
    parse_warnings: list[str]
    dose_in_range: bool | None
    route_form_compatible: bool | None
    days_supply_consistent: bool | None
    max_daily_dose_exceeded: bool
    drug_ndc: str | None   # 11-digit
    drug_rxcui: str | None
    drug_schedule: str | None  # "CII" | "NON_CS" etc.
    created_at: str
```

### Instructions
Generate **80 SigRecord documents** as a Python list of dicts named `SIGS`.
These link to the Order dataset — use placeholder order_id values like
`"order_001"` through `"order_080"` (these will be mapped to real ObjectIds during seeding).

### Volume & Distribution

| Sig Type | Count | Notes |
|---|---|---|
| Simple oral tablet/capsule once daily | 20 | Most common — metformin, lisinopril, atorvastatin |
| Oral tablet BID/TID | 15 | Antibiotics, pain meds |
| PRN / as needed | 12 | Opioids, benzos, sleep aids |
| Controlled substance (CII opioid) | 10 | Oxycodone, hydrocodone — specific format |
| Inhaler | 5 | "2 puffs by mouth twice daily" |
| Topical application | 5 | Creams, ointments |
| Injectable / subcutaneous | 5 | Insulin, buprenorphine |
| Complex / multi-instruction | 5 | Taper schedules, conditional instructions |
| Pediatric weight-based | 3 | calculated_dose set |

### Required Edge Cases (must include ALL)

1. **Parse failure** — parse_confidence < 0.3, structured_sig=None, parse_warnings=["unable to parse structured sig"] (4 sigs)
2. **Low confidence parse** — parse_confidence 0.3–0.6, parse_warnings have warnings (5 sigs)
3. **Max daily dose exceeded** — max_daily_dose_exceeded=True (3 sigs — acetaminophen >4g/day, opioid MME threshold)
4. **CII opioid PRN** — as_needed=True for CII (this is suspicious — platform should flag it)
5. **Sig > 500 characters** — verbose multi-step instructions approaching 1000-char limit (3 sigs)
6. **Route/form incompatible** — route_form_compatible=False (e.g., suppository with oral route) (2 sigs)
7. **Inhaler sig** — dose_delivery_method="inhale", route="inhalation", dose_quantity.unit="puff"
8. **Taper schedule** — "Take 3 tablets daily for 3 days, then 2 tablets daily for 3 days, then 1 tablet daily for 3 days"
9. **Pediatric amoxicillin** — calculated_dose set, frequency BID or TID, indication="for ear infection"
10. **Insulin sig** — inject, subcutaneous, units, with meal timing instructions
11. **Eye drop sig** — site="right eye", "left eye", or "both eyes", dose_delivery_method not swallow
12. **Days supply inconsistent** — days_supply_consistent=False (qty/days don't add up with frequency) (3 sigs)

### Valid Sig Free Text Examples (use as templates, vary the details)
- `"Take 1 tablet by mouth daily for blood pressure"`
- `"Take 1 capsule by mouth twice daily with food for 10 days"`
- `"Take 1-2 tablets by mouth every 4-6 hours as needed for pain. Do not exceed 8 tablets in 24 hours."`
- `"Apply a thin layer to affected area twice daily. Avoid eyes and mucous membranes."`
- `"Inhale 2 puffs by mouth twice daily. Rinse mouth after use."`
- `"Inject 10 units subcutaneously before breakfast and 10 units before dinner"`
- `"Take 1 tablet by mouth at bedtime as needed for sleep. Do not take with alcohol."`
- `"Dissolve 1 tablet under the tongue as needed for chest pain. If no relief in 5 minutes call 911."`
- `"Instill 1 drop in right eye twice daily"`
- `"Take 40mg daily for 3 days, then 20mg daily for 3 days, then 10mg daily for 3 days, then stop"` (steroid taper)

### Output Format
```python
SIGS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439050"},
        "order_id": "order_001",
        "sig_text_raw": "Take 1 tablet by mouth twice daily with food for 10 days",
        "sig_text_clean": "Take 1 tablet by mouth twice daily with food for 10 days",
        "structured_sig": {
            "dose_delivery_method": "swallow",
            "dose_form": "TAB",
            "dose_quantity": {"numeric_value": 1.0, "unit": "tablet", "calculated_dose": None},
            "route": "oral",
            "frequency": {
                "frequency_value": 2, "frequency_unit": "day",
                "interval_value": 12, "interval_unit": "hour",
                "timing_event": "with food", "as_needed": False, "as_needed_reason": None
            },
            "duration": {"value": 10, "unit": "day"},
            "max_dose_per_period": None,
            "site": None, "vehicle": "with food",
            "additional_instructions": [],
            "indication": "for infection"
        },
        "parse_confidence": 0.97,
        "parse_warnings": [],
        "dose_in_range": True,
        "route_form_compatible": True,
        "days_supply_consistent": True,
        "max_daily_dose_exceeded": False,
        "drug_ndc": "00093416201",
        "drug_rxcui": "723",
        "drug_schedule": "NON_CS",
        "created_at": "2025-06-20T14:30:00Z"
    },
    # ... 79 more
]
```

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 6: ORDER — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Order domain. An Order is the root document
of an eRx transaction — the NewRx message. It references patient, prescriber, drug, pharmacy,
and links to eligibility check and prior auth records. Order status flows through a defined
workflow: RECEIVED → VALIDATING → PENDING_PA → PA_APPROVED → APPROVED → SENT_TO_PHARMACY →
DISPENSED. Orders for CII controlled substances CANNOT have refills (federal law 21 CFR 1306.12).
Orders for CIII-CIV can have up to 5 refills within 6 months. NoteToPharmacist is max 210 chars.

### Schema

```python
# Enums:
OrderStatus: "RECEIVED"|"VALIDATING"|"PENDING_PA"|"PA_APPROVED"|"PA_DENIED"|
             "PENDING_HUMAN"|"APPROVED"|"SENT_TO_PHARMACY"|"DISPENSED"|"CANCELLED"|"REJECTED"
NCPDPTransactionType: "NewRx" (use for all orders)

class StatusEvent:
    status: OrderStatus
    timestamp: str      # ISO datetime UTC
    agent: str          # "patient_agent"|"prescriber_agent"|"drug_agent"|"eligibility_agent"|
                        # "prior_auth_agent"|"pharmacy_agent"|"supervisor"|"human_reviewer"
    actor: str | None   # human email if human-triggered
    notes: str

class DrugSnapshot:  # immutable drug data at time of order
    ndc: str            # 11-digit
    rxcui: str
    brand_name: str | None
    generic_name: str
    dose_form: str
    strength: str
    strength_unit: str
    dea_schedule: str
    rems_required: bool

class Order:
    message_id: str     # GUID format: "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx"
    transaction_type: str  # "NewRx"
    sent_time: str      # ISO datetime UTC
    test_message: bool  # False for all records

    patient_id: str     # reference to patient ObjectId
    prescriber_npi: str # 10-digit
    provider_npi: str | None   # org NPI if applicable
    pharmacy_ncpdp: str | None  # 7-digit NCPDP ID

    drug_ndc: str       # 11-digit
    drug_snapshot: DrugSnapshot

    sig_text: str       # max 1000 chars
    sig_id: str | None  # reference to SigRecord ObjectId

    quantity: float     # > 0
    quantity_unit: str  # "EA" | "ML" | "GM" | "TAB" | "CAP"
    days_supply: int    # 1–365
    refills: int        # 0 for CII (mandatory), 0–5 for CIII-CIV, 0–11 for NON_CS
    refills_dispensed: int  # 0 at creation
    substitution: str   # "0" = no sub, "1" = sub permitted
    daw_code: str       # "0"=sub ok, "1"=brand necessary, "2"=patient requested brand

    diagnosis_codes: list[str]  # ICD-10-CM codes e.g. ["M54.5", "F32.1", "E11.9"]
    notes_to_pharmacy: str | None  # max 210 chars

    patient_state: str     # 2-char
    prescriber_state: str  # 2-char
    dispense_state: str | None

    status: OrderStatus
    status_history: list[StatusEvent]
    requires_pa: bool
    pa_id: str | None
    eligibility_id: str | None
    human_review_id: str | None
    human_decision: str | None  # "APPROVE"|"REJECT"|"OVERRIDE"|null

    created_at: str
    updated_at: str
```

### Instructions
Generate **80 Order documents** as a Python list of dicts named `ORDERS`.
Use patient_id values referencing the Patient dataset (use placeholder "patient_001" through
"patient_060"). Use prescriber_npi values from the Prescriber dataset.

### Volume & Distribution

| Order Type | Count | Notes |
|---|---|---|
| Non-controlled, straight-through approved | 20 | Antibiotics, BP meds, statins — status=DISPENSED |
| Non-controlled, pending eligibility | 10 | status=VALIDATING or APPROVED |
| CII opioid — approved | 8 | refills=0 mandatory, EPCS required |
| CII opioid — PENDING_HUMAN | 4 | Requires human review |
| CIII-CIV benzodiazepine | 8 | refills up to 5 |
| Requiring Prior Auth | 12 | requires_pa=True, status=PENDING_PA or PA_APPROVED |
| PA Denied | 4 | status=PA_DENIED |
| Cancelled | 5 | status=CANCELLED, cancellation reason in notes |
| Rejected — compliance failure | 5 | status=REJECTED (expired DEA, OIG excluded, etc.) |
| REMS drug | 4 | rems_required=True in drug_snapshot |

### ICD-10-CM Diagnosis Codes to Use
| Condition | Code | Common For |
|---|---|---|
| Chronic low back pain | M54.51 | Opioids |
| Major depressive disorder | F32.1 | Antidepressants |
| Type 2 diabetes | E11.9 | Metformin, glipizide |
| Hypertension | I10 | Lisinopril, amlodipine |
| Generalized anxiety | F41.1 | Benzodiazepines, SSRIs |
| ADHD | F90.0 | Stimulants |
| Hyperlipidemia | E78.5 | Statins |
| Acute sinusitis | J01.90 | Antibiotics |
| Osteoarthritis knee | M17.11 | NSAIDs, opioids |
| Insomnia | G47.00 | Zolpidem |
| Opioid use disorder | F11.20 | Buprenorphine |
| Acne vulgaris | L70.0 | Isotretinoin (REMS) |

### Required Edge Cases (must include ALL)

1. **CII with refills > 0** — refills=1 on a CII drug (REJECTED — federal law violation) (2 orders)
2. **Crossstate prescription** — patient_state != prescriber_state (5 orders — triggers telemedicine SOP)
3. **Human review triggered** — status="PENDING_HUMAN", human_review_id set (5 orders)
4. **Human OVERRIDE** — status="APPROVED", human_decision="OVERRIDE" (2 orders — overrode system flag)
5. **OIG excluded prescriber** — status="REJECTED", notes include "prescriber OIG EXCLUDED" (1 order)
6. **Expired DEA rejection** — status="REJECTED", notes include "DEA registration expired" (2 orders)
7. **PA required specialty drug** — requires_pa=True, diagnosis_codes include valid ICD-10, drug is specialty (4 orders)
8. **Gold card exempt** — requires_pa=False despite normally PA-required drug, notes="prescriber gold card exemption — TX HB 3812"
9. **REMS order** — drug_snapshot.rems_required=True, notes_to_pharmacy includes REMS program name
10. **NoteToPharmacist at 210-char limit** — notes_to_pharmacy exactly 210 characters
11. **90-day supply mail order** — days_supply=90, pharmacy_ncpdp=mail order pharmacy ID, quantity=270 for tabs
12. **status_history full trail** — at least 3 orders showing complete status progression with all agents

### Output Format
```python
ORDERS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439060"},
        "message_id": "a3f8c2d1-4b5e-4f6a-9c7b-2e1d0f8e7a3b",
        "transaction_type": "NewRx",
        "sent_time": "2025-06-20T14:25:00Z",
        "test_message": False,
        "patient_id": "patient_001",
        "prescriber_npi": "1588781508",
        "provider_npi": "1669432163",
        "pharmacy_ncpdp": "1234567",
        "drug_ndc": "00093416201",
        "drug_snapshot": {
            "ndc": "00093416201", "rxcui": "723",
            "brand_name": "Amoxil", "generic_name": "amoxicillin",
            "dose_form": "CAP", "strength": "500", "strength_unit": "mg",
            "dea_schedule": "NON_CS", "rems_required": False
        },
        "sig_text": "Take 1 capsule by mouth three times daily for 10 days",
        "sig_id": None,
        "quantity": 30.0, "quantity_unit": "EA",
        "days_supply": 10, "refills": 0,
        "refills_dispensed": 0,
        "substitution": "1", "daw_code": "0",
        "diagnosis_codes": ["J01.90"],
        "notes_to_pharmacy": None,
        "patient_state": "FL", "prescriber_state": "FL", "dispense_state": "FL",
        "status": "DISPENSED",
        "status_history": [
            {"status": "RECEIVED", "timestamp": "2025-06-20T14:25:00Z", "agent": "supervisor", "actor": None, "notes": "Order received"},
            {"status": "VALIDATING", "timestamp": "2025-06-20T14:25:05Z", "agent": "patient_agent", "actor": None, "notes": "Patient verification started"},
            {"status": "APPROVED", "timestamp": "2025-06-20T14:26:30Z", "agent": "supervisor", "actor": None, "notes": "All agents approved"},
            {"status": "SENT_TO_PHARMACY", "timestamp": "2025-06-20T14:26:35Z", "agent": "pharmacy_agent", "actor": None, "notes": "Transmitted to CVS #1234"},
            {"status": "DISPENSED", "timestamp": "2025-06-20T15:45:00Z", "agent": "pharmacy_agent", "actor": None, "notes": "Dispensed by pharmacist"}
        ],
        "requires_pa": False, "pa_id": None, "eligibility_id": None,
        "human_review_id": None, "human_decision": None,
        "created_at": "2025-06-20T14:25:00Z",
        "updated_at": "2025-06-20T15:45:00Z"
    },
    # ... 79 more
]
```

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 7: PHARMACY — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Pharmacy domain. Pharmacies are identified by
their 7-digit NCPDP ID and 10-digit NPI. The platform routes eRx transmissions via Surescripts
to the pharmacy's NCPDP ID. Pharmacy capabilities determine whether they can dispense CII
controlled substances, REMS drugs, compounded preparations, or specialty medications.
Mail-order pharmacies apply 90-day supply rules. Proximity routing uses GeoJSON coordinates.

### Schema

```python
# Enums:
PharmacyType: "RETAIL"|"MAIL_ORDER"|"SPECIALTY"|"COMPOUNDING"|"HOSPITAL"|"LONG_TERM_CARE"

class PharmacyHours:
    day: str        # "MON"|"TUE"|"WED"|"THU"|"FRI"|"SAT"|"SUN"
    open_time: str | None   # "HHMM" 24-hour e.g. "0900"
    close_time: str | None  # "HHMM" e.g. "2100"
    is_closed: bool
    is_24hr: bool

class Pharmacy:
    ncpdp_id: str   # EXACTLY 7 digits e.g. "1234567"
    npi: str        # 10-digit NPI
    nabp: str | None   # NABP number (up to 7 chars)
    dea_number: str | None   # Pharmacy DEA — required for CII dispensing

    name: str       # max 70 chars
    pharmacy_type: PharmacyType

    address:        # ProviderAddress structure
        line1: str
        city: str
        state: str
        zip: str
        phone: str  # 10 digits
        fax: str    # 10 digits

    location: dict  # GeoJSON: {"type": "Point", "coordinates": [longitude, latitude]}
                    # longitude: negative for US (e.g. -80.1918) — MUST be [lon, lat] order

    hours: list[PharmacyHours]   # all 7 days
    is_24hr: bool

    dispenses_cii: bool
    specialty_capable: bool
    compounding_capable: bool
    accepts_eprescribing: bool
    rems_programs: list[str]    # REMS programs enrolled in
    mail_order_capable: bool
    languages_spoken: list[str]  # BCP-47 codes: "en","es","zh","vi","pt","fr","ht"

    surescripts_active: bool
    payer_networks: list[str]   # e.g. ["CVS_CAREMARK","EXPRESS_SCRIPTS","OPTUMRX","MEDICAID_FL"]
    state_license: str | None
    state_licensed_in: list[str]

    updated_at: str
```

### Instructions
Generate **28 Pharmacy documents** as a Python list of dicts named `PHARMACIES`.

### Volume & Distribution

| Type | Count | Notes |
|---|---|---|
| Retail (chain) | 10 | CVS, Walgreens, Walmart, Rite Aid, Publix |
| Retail (independent) | 5 | Independent community pharmacies |
| Mail order | 4 | CVS Caremark Mail, Express Scripts, Optum Rx, Humana Mail |
| Specialty | 4 | Accredo, CVS Specialty, Walgreens Specialty, BioPlus |
| Compounding | 2 | Custom compounding pharmacies |
| Hospital outpatient | 2 | Hospital-affiliated pharmacies |
| Long-term care | 1 | LTC/nursing home pharmacy |

### State Distribution
FL(7), TX(5), CA(5), NY(4), OR(2), WA(2), other(1–2 each)

### Valid Real Pharmacy Data Templates (use as base, vary addresses)
| Chain | NCPDP Prefix | NPI Pattern | Notes |
|---|---|---|---|
| CVS | 12xxxxx | 159xxxxxxx | Largest US chain |
| Walgreens | 22xxxxx | 160xxxxxxx | Second largest |
| Walmart | 35xxxxx | 161xxxxxxx | Retail giant |
| CVS Specialty | 55xxxxx | 162xxxxxxx | Specialty only |
| Accredo (ExpressScripts) | 44xxxxx | 163xxxxxxx | Specialty/mail |

### GeoJSON Coordinates (US Cities — use [longitude, latitude])
| City | lon | lat |
|---|---|---|
| Miami FL | -80.1918 | 25.7617 |
| Orlando FL | -81.3792 | 28.5383 |
| Tampa FL | -82.4572 | 27.9506 |
| Houston TX | -95.3698 | 29.7604 |
| Dallas TX | -96.7970 | 32.7767 |
| Los Angeles CA | -118.2437 | 34.0522 |
| San Francisco CA | -122.4194 | 37.7749 |
| New York NY | -74.0060 | 40.7128 |
| Portland OR | -122.6765 | 45.5231 |
| Seattle WA | -122.3321 | 47.6062 |

### Required Edge Cases (must include ALL)

1. **Does not accept ePrescribing** — accepts_eprescribing=False (2 pharmacies — old-school fax only)
2. **CII not dispensed** — dispenses_cii=False (1 pharmacy — e.g. compounding-only)
3. **Surescripts inactive** — surescripts_active=False (2 pharmacies — routing fallback needed)
4. **REMS enrolled pharmacy** — rems_programs=["iPLEDGE","TIRF REMS"] (specialty pharmacy)
5. **24-hour pharmacy** — is_24hr=True, hours all days show is_24hr=True (2 pharmacies)
6. **Mail order pharmacy** — mail_order_capable=True, type="MAIL_ORDER", no retail address (4)
7. **Multilingual pharmacy** — languages_spoken=["en","es","ht"] (Miami area pharmacy)
8. **Compounding pharmacy** — compounding_capable=True, type="COMPOUNDING", dispenses_cii=False typically
9. **Multi-state licensed pharmacy** — state_licensed_in with 3+ states (mail order)
10. **Hospital outpatient pharmacy** — type="HOSPITAL", specialty_capable=True, name includes hospital name

### Output Format
```python
PHARMACIES = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439070"},
        "ncpdp_id": "1234567",
        "npi": "1598765432",
        "nabp": "9012345",
        "dea_number": "BC1234567",
        "name": "CVS Pharmacy #4521",
        "pharmacy_type": "RETAIL",
        "address": {
            "line1": "1500 Brickell Ave", "line2": None,
            "city": "Miami", "state": "FL", "zip": "33131", "country": "US",
            "phone": "3055551100", "fax": "3055551101", "address_type": "practice"
        },
        "location": {"type": "Point", "coordinates": [-80.1918, 25.7617]},
        "hours": [
            {"day": "MON", "open_time": "0800", "close_time": "2100", "is_closed": False, "is_24hr": False},
            {"day": "TUE", "open_time": "0800", "close_time": "2100", "is_closed": False, "is_24hr": False},
            {"day": "WED", "open_time": "0800", "close_time": "2100", "is_closed": False, "is_24hr": False},
            {"day": "THU", "open_time": "0800", "close_time": "2100", "is_closed": False, "is_24hr": False},
            {"day": "FRI", "open_time": "0800", "close_time": "2100", "is_closed": False, "is_24hr": False},
            {"day": "SAT", "open_time": "0900", "close_time": "1800", "is_closed": False, "is_24hr": False},
            {"day": "SUN", "open_time": "1000", "close_time": "1700", "is_closed": False, "is_24hr": False}
        ],
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": False,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        "rems_programs": [],
        "mail_order_capable": False,
        "languages_spoken": ["en", "es"],
        "surescripts_active": True,
        "payer_networks": ["CVS_CAREMARK", "EXPRESS_SCRIPTS", "OPTUMRX", "MEDICAID_FL"],
        "state_license": "PH12345",
        "state_licensed_in": ["FL"],
        "updated_at": "2025-06-01T00:00:00Z"
    },
    # ... 27 more
]
```

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 8: ELIGIBILITY — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Eligibility domain. An EligibilityCheck is
the result of a real-time NCPDP D.0 eligibility transaction sent to a PBM (Pharmacy Benefit
Manager). It determines if the patient's insurance covers the drug, what tier/copay applies,
what Drug Utilization Review (DUR) alerts exist, and whether Prior Authorization is required.
Results are cached for 24 hours (expires_at = checked_at + 24h). Non-covered drugs (eligible=False)
or PA-required results drive the prior_auth workflow.

### NCPDP D.0 Reference
- BIN (6-digit): routes to correct PBM switch
- PCN: secondary routing within BIN
- Reject Code 511-FB: formulary not covered
- DUR conflict codes: DD=Drug-Drug | DC=Drug-Allergy | ID=Ingredient Duplication |
  TD=Therapeutic Duplication | MN=Missing Info | HD=High Dose | LR=Low Dose |
  PA=Drug-Age | SX=Drug-Sex | ER=Overuse | CS=Drug-Disease | PG=Drug-Pregnancy

### Schema

```python
class DURAlert:
    conflict_code: str   # "DD"|"DC"|"ID"|"TD"|"MN"|"HD"|"LR"|"PA"|"SX"|"ER"|"CS"|"PG"
    conflict_desc: str   # human-readable description
    severity_code: str   # "1"=Minor|"2"=Moderate|"3"=Major
    clinical_significance: str | None
    professional_service_code: str | None  # "M0"=Prescriber consulted|"MA"=Alert overridden|"P0"=Patient counseled
    result_of_service: str | None          # "1A"=Filled, as is|"1B"=Filled with different dose

class FormularyResult:
    covered: bool
    tier: str | None       # "1"|"2"|"3"|"4"|"5" — standard 5-tier PBM
    patient_copay: float | None     # USD
    patient_coinsurance: float | None   # 0.0–1.0
    plan_pays: float | None
    formulary_alt_ndcs: list[str]   # lower-tier alternative NDCs
    step_therapy_required: bool
    step_therapy_drugs: list[str]   # generic names of required step drugs
    quantity_limit_applies: bool
    quantity_limit_amount: float | None
    quantity_limit_days: int | None
    prior_auth_required: bool
    pa_type_code: str | None    # "PA" | "SP" (specialty)

class EligibilityCheck:
    order_id: str       # reference to order
    patient_id: str     # reference to patient
    drug_ndc: str       # 11-digit
    drug_rxcui: str

    bin: str            # 6-digit
    pcn: str | None
    group_id: str | None
    member_id: str
    payer_id: str
    payer_name: str

    eligible: bool
    coverage_type: str | None   # "COMMERCIAL"|"MEDICARE_PART_D"|"MEDICAID"|"TRICARE"
    formulary: FormularyResult | None

    dur_alerts: list[DURAlert]

    lis_level: str | None    # "1"|"2"|"3"|"4"|null — Medicare LIS
    coverage_gap: bool       # Medicare donut hole

    pbm_response_raw: dict | None   # simulate a minimal NCPDP D.0-style response dict
    transaction_id: str | None      # PBM transaction ID
    response_code: str | None       # "A"=Approved|"R"=Rejected|"P"=Pended
    reject_codes: list[str]         # e.g. ["511-FB"] if not covered

    checked_at: str       # ISO datetime UTC
    expires_at: str       # checked_at + 24 hours
```

### Instructions
Generate **80 EligibilityCheck documents** as a Python list of dicts named `ELIGIBILITY_CHECKS`.
Use placeholder order_ids ("order_001" through "order_080") and patient_ids ("patient_001" through "patient_060").
One eligibility check per order (1:1).

### Volume & Distribution

| Result Type | Count | Notes |
|---|---|---|
| Covered, Tier 1 Generic (low copay) | 25 | $0–$15 copay, no PA |
| Covered, Tier 2 Preferred Brand | 15 | $25–$50 copay |
| Covered, Tier 3 Non-Preferred Brand | 10 | $50–$100 copay |
| Covered, Tier 4 Specialty | 5 | $100–$300+, PA likely required |
| Not covered (eligible=False) | 10 | reject_code="511-FB" |
| PA Required | 12 | covered=True but prior_auth_required=True |
| Step therapy required | 5 | step_therapy_required=True |
| Quantity limit exceeded | 5 | quantity_limit_applies=True, limit exceeded |
| Medicare Part D | 10 | coverage_type="MEDICARE_PART_D", check lis_level |
| Coverage gap (donut hole) | 3 | coverage_gap=True — patient in coverage gap |

### Required Edge Cases (must include ALL)

1. **Drug-Drug interaction DUR** — conflict_code="DD", severity="3" (MAJOR) — opioid + benzo combination (5 alerts)
2. **Drug-Allergy DUR** — conflict_code="DC" — patient has documented allergy to prescribed drug class (3 alerts)
3. **Therapeutic Duplication** — conflict_code="TD" — patient already taking drug in same class (4 alerts)
4. **High Dose alert** — conflict_code="HD", severity_code="2" (3 alerts)
5. **Drug-Pregnancy alert** — conflict_code="PG", severity_code="3" — female patient, teratogenic drug (2 alerts)
6. **Drug-Age alert** — conflict_code="PA" — elderly patient, Beers Criteria medication (2 alerts)
7. **Step therapy 2 drugs required** — step_therapy_drugs with 2 entries, covered=True only after step
8. **Medicare LIS Level 1** — lis_level="1", patient_copay reduced to $1–$3 (lowest income subsidy)
9. **Coverage gap** — coverage_gap=True, patient_coinsurance=0.25 (25% in gap)
10. **PBM reject code 511-FB** — not covered, reject_codes=["511-FB"], formulary_alt_ndcs suggest generics
11. **Quantity limit with PA override** — quantity_limit_applies=True AND prior_auth_required=True
12. **Zero copay (LIS/Medicaid)** — patient_copay=0.0, lis_level="1"
13. **Formulary alternative NDCs** — formulary_alt_ndcs has 2–3 entries suggesting cheaper alternatives

### Output Format
```python
ELIGIBILITY_CHECKS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439080"},
        "order_id": "order_001",
        "patient_id": "patient_001",
        "drug_ndc": "00093416201",
        "drug_rxcui": "723",
        "bin": "610415",
        "pcn": "ADV",
        "group_id": "GRP98765",
        "member_id": "U123456789",
        "payer_id": "CVS01",
        "payer_name": "CVS Caremark",
        "eligible": True,
        "coverage_type": "COMMERCIAL",
        "formulary": {
            "covered": True,
            "tier": "1",
            "patient_copay": 10.0,
            "patient_coinsurance": None,
            "plan_pays": 8.50,
            "formulary_alt_ndcs": [],
            "step_therapy_required": False,
            "step_therapy_drugs": [],
            "quantity_limit_applies": False,
            "quantity_limit_amount": None,
            "quantity_limit_days": None,
            "prior_auth_required": False,
            "pa_type_code": None
        },
        "dur_alerts": [],
        "lis_level": None,
        "coverage_gap": False,
        "pbm_response_raw": {
            "transaction_response_status": "A",
            "patient_pay_amount": "1000",
            "ingredient_cost_paid": "850",
            "dispensing_fee_paid": "200"
        },
        "transaction_id": "TXN-20250620-001234",
        "response_code": "A",
        "reject_codes": [],
        "checked_at": "2025-06-20T14:25:30Z",
        "expires_at": "2025-06-21T14:25:30Z"
    },
    # ... 79 more
]
```

---END PROMPT---

---

---BEGIN PROMPT---
## DOMAIN 9: PRIOR AUTH — Codex Test Data Generation Prompt

### Context
You are generating test data for an eRx platform's Prior Authorization domain. Prior Auth is
required when a PBM's formulary check returns prior_auth_required=True. The platform initiates
electronic PA (ePA) via NCPDP SCRIPT ePA transactions and/or CoverMyMeds. CMS 2026 rule:
standard PA decisions within 7 calendar days, expedited (urgent/life-threatening) within 72 hours.
Gold card laws exempt high-performing prescribers from PA in 6+ states (AR, CO, LA, TX, WV, WY
plus additional states from 2025 legislation). TX HB 3812 (2025) extends the look-back to 12 months.

### Schema

```python
# Enums: PAStatus: "PENDING"|"APPROVED"|"DENIED"|"APPEALING"|"CANCELLED"|"EXPIRED"
#        PAUrgency: "STANDARD"|"EXPEDITED"|"URGENT"

class PAStatusEvent:
    status: PAStatus
    timestamp: str      # ISO datetime UTC
    actor: str          # "prior_auth_agent"|"payer_system"|"human:reviewer@org.com"
    notes: str
    source: str         # "system"|"payer"|"prescriber"|"patient"

class PACriteria:
    criterion: str      # e.g. "Diagnosis supports medical necessity"
    met: bool
    evidence: str | None   # ICD-10 code, lab value, clinical note snippet
    source: str | None

class P2PRequest:
    requested_at: str | None
    scheduled_at: str | None
    completed_at: str | None
    payer_contact: str | None   # payer medical director name/phone
    outcome: str | None         # "APPROVED"|"UPHELD_DENIAL"

class PriorAuth:
    order_id: str           # 1:1 with order
    patient_id: str
    prescriber_npi: str     # 10-digit
    drug_ndc: str           # 11-digit
    drug_rxcui: str
    payer_id: str
    payer_name: str
    bin: str                # 6-digit

    pa_reference_id: str | None   # payer-assigned PA number e.g. "PA-2025-FL-00123456"
    covermymeds_id: str | None    # "CMM-xxxxxxxx"
    ncpdp_epa_id: str | None      # "EPA-xxxxxxxxxxxx"

    urgency: PAUrgency    # "STANDARD"|"EXPEDITED"|"URGENT"
    pa_type: str          # "DRUG"|"SPECIALTY"|"STEP_THERAPY"|"QUANTITY_LIMIT"
    diagnosis_codes: list[str]   # ICD-10-CM

    criteria: list[PACriteria]
    auto_approval_eligible: bool
    gold_card_eligible: bool
    gold_card_state: str | None  # "TX"|"AR"|"CO"|"LA"|"WV"|"WY"

    status: PAStatus
    status_history: list[PAStatusEvent]
    denial_reason: str | None
    denial_code: str | None
    approval_reference: str | None
    approved_quantity: float | None
    approved_days_supply: int | None
    valid_from: str | None    # ISO date
    valid_through: str | None # ISO date — PA approval period

    submitted_at: str | None  # ISO datetime
    sla_deadline: str | None  # submitted_at + 72h (expedited) or +7 days (standard)
    sla_breached: bool

    p2p: P2PRequest | None

    appeal_submitted_at: str | None
    appeal_outcome: str | None   # "APPROVED"|"UPHELD_DENIAL"

    created_at: str
    updated_at: str
```

### Instructions
Generate **35 PriorAuth documents** as a Python list of dicts named `PRIOR_AUTHS`.
Use order_id "order_001" through "order_080" (only orders with requires_pa=True).
Use pa_reference_id format: "PA-2025-[STATE]-[8 digits]"

### Volume & Distribution

| PA Status | Count | Notes |
|---|---|---|
| APPROVED — auto (met all criteria) | 8 | auto_approval_eligible=True, fast turnaround |
| APPROVED — payer review | 6 | Manual payer review, approved after criteria review |
| DENIED — medical necessity | 5 | criteria not met, denial code set |
| DENIED — step therapy not done | 3 | step therapy drugs not tried first |
| APPEALING | 4 | Currently being appealed, P2P scheduled |
| PENDING — within SLA | 6 | Still within 7-day or 72-hour window |
| PENDING — SLA breached | 3 | sla_breached=True (platform should escalate) |
| CANCELLED | 2 | Order cancelled before PA resolved |
| Gold card exempt | 3 | gold_card_eligible=True, no PA needed |
| EXPIRED | 2 | PA approved but expired — resubmission needed |
| URGENT — life threatening | 3 | urgency="URGENT", 24h turnaround |

### Gold Card States (2026)
- AR: 12-month look-back, ≥90% approval rate
- CO: 6-month look-back
- LA: specialty drugs only
- TX: 12-month look-back (HB 3812 2025), covers group practice approval rate
- WV: commercial and Medicaid
- WY: applies to Medicare Advantage

### CMS 2026 SLA Rules
- STANDARD: sla_deadline = submitted_at + 7 calendar days
- EXPEDITED: sla_deadline = submitted_at + 72 hours
- URGENT: sla_deadline = submitted_at + 24 hours

### PA Criteria to Use (realistic examples)

| Drug | PA Type | Criteria |
|---|---|---|
| Adalimumab (Humira) | SPECIALTY | Diagnosis RA/Crohn's confirmed; tried ≥2 DMARDs; no active TB |
| Aripiprazole | DRUG | Diagnosis schizophrenia/bipolar; tried ≥1 first-gen antipsychotic |
| Pregabalin | STEP_THERAPY | Diagnosis neuropathy; tried gabapentin ≥30 days |
| Oxycodone ER | DRUG | Chronic pain diagnosis; tried non-opioid therapy; not on other opioids |
| Isotretinoin | DRUG | Severe nodular acne; tried 2 courses topical; iPLEDGE enrolled |
| Empagliflozin | STEP_THERAPY | Type 2 DM; tried metformin ≥90 days; A1C >7.5% |

### Required Edge Cases (must include ALL)

1. **SLA breach — standard** — sla_breached=True, standard PA, submitted >7 days ago, still PENDING (2 PAs)
2. **SLA breach — expedited** — sla_breached=True, submitted >72 hours ago, still PENDING (1 PA)
3. **Gold card TX HB 3812** — gold_card_eligible=True, gold_card_state="TX", gold_card notes reference HB 3812
4. **P2P completed — approved** — p2p.outcome="APPROVED", status=APPROVED after P2P (1 PA)
5. **P2P completed — upheld denial** — p2p.outcome="UPHELD_DENIAL", status=DENIED, appeal_submitted_at set (1 PA)
6. **Appeal approved** — status=APPROVED, appeal_outcome="APPROVED", previously DENIED (2 PAs)
7. **Auto-approved** — auto_approval_eligible=True, all criteria met=True, approved within 4 hours of submission
8. **Specialty PA — BCMA REMS drug** — pa_type="SPECIALTY", drug in REMS program, strict criteria
9. **URGENT life-threatening** — urgency="URGENT", sla_deadline = submitted_at + 24h, status APPROVED same day
10. **Incomplete criteria** — criteria list with some met=False, PA denied with specific denial_reason
11. **PA with approved quantity limit** — approved_quantity less than prescribed quantity, valid_from/valid_through set
12. **PA expired** — status="EXPIRED", valid_through in the past, new PA needed (2 PAs)

### Output Format
```python
PRIOR_AUTHS = [
    {
        "_id": {"$oid": "507f1f77bcf86cd799439090"},
        "order_id": "order_015",
        "patient_id": "patient_008",
        "prescriber_npi": "1588781508",
        "drug_ndc": "00074334702",
        "drug_rxcui": "2200644",
        "payer_id": "ESI01",
        "payer_name": "Express Scripts",
        "bin": "004336",
        "pa_reference_id": "PA-2025-FL-00234567",
        "covermymeds_id": "CMM-a8f3d2c1",
        "ncpdp_epa_id": "EPA-00123456789A",
        "urgency": "STANDARD",
        "pa_type": "SPECIALTY",
        "diagnosis_codes": ["M05.79", "M05.60"],
        "criteria": [
            {"criterion": "RA diagnosis confirmed by rheumatologist", "met": True, "evidence": "M05.79", "source": "ICD-10"},
            {"criterion": "Tried ≥2 conventional DMARDs for ≥3 months each", "met": True, "evidence": "methotrexate 6mo, hydroxychloroquine 4mo", "source": "clinical_note"},
            {"criterion": "No active TB or untreated latent TB", "met": True, "evidence": "TB test negative 2025-03-01", "source": "lab_result"},
            {"criterion": "Physician attestation of medical necessity", "met": True, "evidence": "attestation_doc_ref_001", "source": "prescriber"}
        ],
        "auto_approval_eligible": True,
        "gold_card_eligible": False,
        "gold_card_state": None,
        "status": "APPROVED",
        "status_history": [
            {"status": "PENDING", "timestamp": "2025-06-18T10:00:00Z", "actor": "prior_auth_agent", "notes": "PA submitted to payer", "source": "system"},
            {"status": "APPROVED", "timestamp": "2025-06-18T14:30:00Z", "actor": "payer_system", "notes": "Auto-approved — all criteria met", "source": "payer"}
        ],
        "denial_reason": None,
        "denial_code": None,
        "approval_reference": "AUTH-ESI-20250618-8834",
        "approved_quantity": None,
        "approved_days_supply": 30,
        "valid_from": "2025-06-18",
        "valid_through": "2026-06-18",
        "submitted_at": "2025-06-18T10:00:00Z",
        "sla_deadline": "2025-06-25T10:00:00Z",
        "sla_breached": False,
        "p2p": None,
        "appeal_submitted_at": None,
        "appeal_outcome": None,
        "created_at": "2025-06-18T10:00:00Z",
        "updated_at": "2025-06-18T14:30:00Z"
    },
    # ... 34 more
]
```

---END PROMPT---

---

## Seeding Order & Cross-Domain ID Resolution

After generating all 9 datasets, run the following `seed_all.py` script to insert and resolve
cross-domain references in one pass:

```python
"""
seed_all.py — Insert all 9 domain datasets and resolve placeholder IDs
Run: python seed_all.py
Requires: motor, beanie, canonical_schemas (from canonical_schemas.py)
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId

MONGODB_URL = "mongodb://localhost:27017"
DB_NAME = "erx_platform"

# Import generated datasets
from seed_drugs import DRUGS
from seed_pharmacies import PHARMACIES
from seed_providers import PROVIDERS
from seed_prescribers import PRESCRIBERS
from seed_patients import PATIENTS
from seed_orders import ORDERS
from seed_sigs import SIGS
from seed_eligibility import ELIGIBILITY_CHECKS
from seed_prior_auths import PRIOR_AUTHS


async def seed_all():
    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DB_NAME]

    # 1. Convert $oid references to ObjectId
    def objectify(docs):
        for doc in docs:
            if "_id" in doc and "$oid" in doc["_id"]:
                doc["_id"] = ObjectId(doc["_id"]["$oid"])
        return docs

    # 2. Insert in dependency order
    print("Seeding drugs...")
    await db.drugs.insert_many(objectify(DRUGS), ordered=False)

    print("Seeding pharmacies...")
    await db.pharmacies.insert_many(objectify(PHARMACIES), ordered=False)

    print("Seeding providers...")
    await db.providers.insert_many(objectify(PROVIDERS), ordered=False)

    print("Seeding prescribers...")
    await db.prescribers.insert_many(objectify(PRESCRIBERS), ordered=False)

    print("Seeding patients...")
    patient_docs = objectify(PATIENTS)
    await db.patients.insert_many(patient_docs, ordered=False)
    # Build placeholder -> real ObjectId map
    patient_id_map = {f"patient_{i+1:03d}": str(doc["_id"]) for i, doc in enumerate(patient_docs)}

    print("Seeding orders...")
    order_docs = objectify(ORDERS)
    for doc in order_docs:
        key = doc.get("patient_id", "")
        if key in patient_id_map:
            doc["patient_id"] = patient_id_map[key]
    await db.orders.insert_many(order_docs, ordered=False)
    order_id_map = {f"order_{i+1:03d}": str(doc["_id"]) for i, doc in enumerate(order_docs)}

    print("Seeding sigs...")
    sig_docs = objectify(SIGS)
    for doc in sig_docs:
        key = doc.get("order_id", "")
        if key in order_id_map:
            doc["order_id"] = order_id_map[key]
    await db.sigs.insert_many(sig_docs, ordered=False)

    print("Seeding eligibility checks...")
    elig_docs = objectify(ELIGIBILITY_CHECKS)
    for doc in elig_docs:
        if doc.get("order_id") in order_id_map:
            doc["order_id"] = order_id_map[doc["order_id"]]
        if doc.get("patient_id") in patient_id_map:
            doc["patient_id"] = patient_id_map[doc["patient_id"]]
    await db.eligibility_checks.insert_many(elig_docs, ordered=False)

    print("Seeding prior auths...")
    pa_docs = objectify(PRIOR_AUTHS)
    for doc in pa_docs:
        if doc.get("order_id") in order_id_map:
            doc["order_id"] = order_id_map[doc["order_id"]]
        if doc.get("patient_id") in patient_id_map:
            doc["patient_id"] = patient_id_map[doc["patient_id"]]
    await db.prior_auths.insert_many(pa_docs, ordered=False)

    # Update order records with eligibility_id and pa_id back-references
    print("Linking order references...")
    for i, elig in enumerate(elig_docs):
        order_key = f"order_{i+1:03d}"
        if order_key in order_id_map:
            await db.orders.update_one(
                {"_id": ObjectId(order_id_map[order_key])},
                {"$set": {"eligibility_id": str(elig["_id"])}}
            )

    print("✓ All 9 domains seeded successfully")
    print(f"  Patients:    {len(PATIENTS)}")
    print(f"  Providers:   {len(PROVIDERS)}")
    print(f"  Prescribers: {len(PRESCRIBERS)}")
    print(f"  Drugs:       {len(DRUGS)}")
    print(f"  Pharmacies:  {len(PHARMACIES)}")
    print(f"  Orders:      {len(ORDERS)}")
    print(f"  Sigs:        {len(SIGS)}")
    print(f"  Eligibility: {len(ELIGIBILITY_CHECKS)}")
    print(f"  Prior Auths: {len(PRIOR_AUTHS)}")
    client.close()


if __name__ == "__main__":
    asyncio.run(seed_all())
```

## Quick Reference: Record Counts

| Domain | Records | Collection | Key Indexes |
|---|---|---|---|
| Patient | 60 | patients | mbi, name.last+dob, insurance.member_id |
| Provider | 35 | providers | npi, taxonomy_code, oig_status |
| Prescriber | 40 | prescribers | npi, dea_registrations.dea_number |
| Drug | 55 | drugs | ndc, rxcui, dea_schedule |
| Sig | 80 | sigs | order_id |
| Order | 80 | orders | patient_id+status, prescriber_npi, drug_ndc |
| Pharmacy | 28 | pharmacies | ncpdp_id, npi, location (2dsphere) |
| Eligibility | 80 | eligibility_checks | order_id, expires_at (TTL) |
| Prior Auth | 35 | prior_auths | order_id, payer_id+status, sla_deadline |
| Edge Cases | ~75 | all collections | (supplement — run after seed_all.py) |
| **TOTAL** | **~568** | | |

---

---BEGIN PROMPT---
## DOMAIN 10: EDGE CASES — Codex Test Data Generation Prompt

### Context
You are generating **targeted failure scenario test data** for an eRx platform that uses a
multi-agent AI pipeline. Each scenario in this file is a self-contained set of records
engineered to trigger a specific compliance failure, rejection, or human-review path through
the system. The records must be internally consistent — cross-references (order → patient,
order → prescriber, eligibility → order, etc.) must all resolve correctly using the ID scheme
defined below.

This dataset supplements the main 9-domain seed data (493 records). Run `seed_edge_cases.py`
**after** `seed_all.py`. The main dataset's drug NDCs are reused here — do NOT re-create
drug records, just reference them by NDC in order.drug_ndc and drug_snapshot.

### Drug NDCs already in the database (reference only — do not recreate)
```
NDC_OXYCODONE_10MG   = "00590030010"   # OxyContin 10mg — CII
NDC_OXYCODONE_ER     = "00590032010"   # OxyContin ER 20mg — CII
NDC_HYDROCODONE_APAP = "00406052301"   # Norco 5/325mg — CII
NDC_BUPRENORPHINE    = "12496120603"   # Suboxone 8/2mg — CIII
NDC_AMOXICILLIN      = "00093416201"   # Amoxicillin 500mg — NON_CS
NDC_TMP_SMX          = "00591058101"   # TMP/SMX DS 800/160mg — NON_CS
NDC_ISOTRETINOIN     = "00004021069"   # Accutane 40mg — NON_CS (iPLEDGE REMS)
NDC_PREGABALIN       = "00071101568"   # Lyrica 75mg — NON_CS (step therapy)
NDC_HYDROXYZINE      = "00781137001"   # Hydroxyzine HCl 25mg — NON_CS (LASA)
NDC_ACETAMINOPHEN    = "00450044805"   # Tylenol 500mg — NON_CS
```

### ObjectId Convention — use EXACTLY these 24-hex-char strings
Every record has a deterministic `_id` so cross-references are predictable.
Format: `[2-digit scenario hex][2-digit type code][20 zero-padded digits]`

Type codes: `01`=patient · `02`=prescriber · `03`=order · `04`=eligibility · `05`=prior_auth · `06`=pharmacy · `07`=sig

| Scenario | Hex | Patient _id | Prescriber _id | Order _id | Eligibility _id | Prior Auth _id | Pharmacy _id |
|---|---|---|---|---|---|---|---|
| EC-01 | 01 | `010100000000000000000000` | `010200000000000000000000` | `010300000000000000000000` | `010400000000000000000000` | — | — |
| EC-02 | 02 | `020100000000000000000000` | `020200000000000000000000` | `020300000000000000000000` | — | — | — |
| EC-03 | 03 | `030100000000000000000000` | `030200000000000000000000` | `030300000000000000000000` | — | — | — |
| EC-04 | 04 | `040100000000000000000000` | `040200000000000000000000` | `040300000000000000000000` | — | — | — |
| EC-05 | 05 | `050100000000000000000000` | `050200000000000000000000` | `050300000000000000000000` | `050400000000000000000000` | — | — |
| EC-06 | 06 | `060100000000000000000000` | `060200000000000000000000` | `060300000000000000000000` | — | — | — |
| EC-07 | 07 | `070100000000000000000000` | `070200000000000000000000` | `070300000000000000000000` | — | — | `070600000000000000000000` |
| EC-08 | 08 | `080100000000000000000000` | `080200000000000000000000` | `080300000000000000000000` | — | — | — |
| EC-09 | 09 | `090100000000000000000000` | `090200000000000000000000` | `090300000000000000000000` | `090400000000000000000000` | — | — |
| EC-10 | 0a | `0a0100000000000000000000` | `0a0200000000000000000000` | `0a0300000000000000000000` | — | — | — |
| EC-11 | 0b | `0b0100000000000000000000` | `0b0200000000000000000000` | `0b0300000000000000000000` | `0b0400000000000000000000` | `0b0500000000000000000000` | — |
| EC-12 | 0c | `0c0100000000000000000000` | `0c0200000000000000000000` | `0c0300000000000000000000` | — | — | — |
| EC-13 | 0d | `0d0100000000000000000000` | `0d0200000000000000000000` | `0d0300000000000000000000` | — | — | — |
| EC-14 | 0e | `0e0100000000000000000000` | `0e0200000000000000000000` | `0e0300000000000000000000` | — | — | — |
| EC-15 | 0f | `0f0100000000000000000000` | `0f0200000000000000000000` | `0f0300000000000000000000` | — | — | — |
| EC-16 | 10 | `100100000000000000000000` | `100200000000000000000000` | `100300000000000000000000` | `100400000000000000000000` | — | — |
| EC-17 | 11 | `110100000000000000000000` | `110200000000000000000000` | `110300000000000000000000` | `110400000000000000000000` | `110500000000000000000000` | — |

### NPI Convention for EC prescribers
| Scenario | NPI | Credential | State | DEA | Notes |
|---|---|---|---|---|---|
| EC-01 | `1800000001` | NP | FL | `JP1234561` schedules=["CIII","CIV","CV"] | FL NP — no CII authority |
| EC-02 | `1800000002` | MD | NY | `BM2345672` schedules=["CII","CIII","CIV","CV"] | PDMP expired 48h ago |
| EC-03 | `1800000003` | MD | CA | `BC3456783` schedules=["CII","CIII","CIV","CV"] | CA CURES last checked 5 months ago |
| EC-04 | `1800000004` | MD | TX | `BD4567894` schedules=["CII","CIII","CIV","CV"] | No X-DEA — cannot prescribe buprenorphine for OUD |
| EC-05 | `1800000005` | MD | FL | `BE5678905` schedules=["CII","CIII","CIV","CV"] | Clean prescriber — failure is drug-allergy |
| EC-06 | `1800000006` | MD | TX | `BF6789016` schedules=["CII","CIII","CIV","CV"] | Clean prescriber — failure is minor patient |
| EC-07 | `1800000007` | MD | CA | `BG7890127` schedules=["CII","CIII","CIV","CV"] | Clean prescriber — failure is pharmacy not iPLEDGE |
| EC-08 | `1800000008` | MD | FL | `BH8901238` schedules=["CII","CIII","CIV","CV"] | Clean prescriber — failure is APAP overdose |
| EC-09 | `1800000009` | MD | NY | `BJ9012349` schedules=["CII","CIII","CIV","CV"] | Clean prescriber — failure is sulfa allergy |
| EC-10 | `1800000010` | MD | NY | `BK0123450` state="NY" no FL DEA no FL license | Cross-state CII Ryan Haight |
| EC-11 | `1800000011` | MD | FL | `BL1234561` schedules=["CII","CIII","CIV","CV"] | Clean — failure is PA expired |
| EC-12 | `1800000012` | MD | TX | `BM2345672` schedules=["CII","CIII","CIV","CV"] | oig_status="EXCLUDED" |
| EC-13 | `1800000013` | MD | FL | `BN3456783` schedules=["CII","CIII","CIV","CV"] | Clean — failure is LASA flag |
| EC-14 | `1800000014` | MD | FL | `BP4567894` status="REVOKED" | Revoked DEA |
| EC-15 | `1800000015` | MD | CA | `BQ5678905` schedules=["CII","CIII","CIV","CV"] | EPCS not enrolled |
| EC-16 | `1800000016` | MD | FL | `BR6789016` schedules=["CII","CIII","CIV","CV"] | Clean — failure is duplicate opioid |
| EC-17 | `1800000017` | MD | TX | `BS7890127` schedules=["CII","CIII","CIV","CV"] | Clean — failure is step therapy not done |

---

### Scenario Specifications

Generate one Python dict called `EDGE_CASES` structured as:
```python
EDGE_CASES = {
    "patients":          [...],
    "prescribers":       [...],
    "pharmacies":        [...],   # EC-07 only
    "orders":            [...],
    "sigs":              [...],
    "eligibility_checks": [...],
    "prior_auths":       [...],
}
```

Each sub-list contains only the records needed for scenarios that touch that collection.
Implement ALL 17 scenarios below.

---

#### EC-01 — FL NP Prescribing CII Opioid
**Agent:** `prescriber_agent` · **Expected outcome:** `REJECTED`
**Failure:** NP's DEA registration in FL authorizes CIII–CV only. CII is outside schedule authority.

**Patient (`010100000000000000000000`):** FL resident, female, 45 years old, commercial insurance, no allergies, no active meds.

**Prescriber (`010200000000000000000000`):** NPI=`1800000001`, credential=`"NP"`, state=FL, np_authority=`"RESTRICTED"`, supervising_md_npi=`"1588781508"`, epcs enrolled. DEA `JP1234561` with schedules=`["CIII","CIV","CV"]` — **NO CII**. State license FL, license_type=`"NP"`, cs_authority=True, schedules=`["CIII","CIV","CV"]`.

**Order (`010300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), drug_snapshot.dea_schedule=`"CII"`, prescriber_npi=`"1800000001"`, patient_state=`"FL"`, prescriber_state=`"FL"`, status=`"REJECTED"`, refills=0, days_supply=30, quantity=30, sig_text=`"Take 1 tablet by mouth every 6 hours as needed for pain"`, diagnosis_codes=`["M54.51"]`. status_history must show the rejection:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-01T09:00:00Z", "agent": "supervisor",        "actor": None,  "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-01T09:00:03Z", "agent": "prescriber_agent",  "actor": None,  "notes": "Prescriber credential check initiated"},
  {"status": "REJECTED",   "timestamp": "2026-04-01T09:00:07Z", "agent": "prescriber_agent",  "actor": None,  "notes": "REJECTED — SOP-PRX-004: NP DEA registration JP1234561 (FL) authorizes CIII–CV only. Oxycodone is Schedule CII. FL NPs may not prescribe CII controlled substances."}
]
```

---

#### EC-02 — NY PDMP Check Expired (CII Order)
**Agent:** `prescriber_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** NY I-STOP mandates a current PDMP check (≤24h) before prescribing CII–CV. Prescriber's NY PDMP record expired 48 hours ago.

**Patient (`020100000000000000000000`):** NY resident, male, 52 years old, commercial insurance, no allergies, no active meds.

**Prescriber (`020200000000000000000000`):** NPI=`1800000002`, credential=`"MD"`, state=NY, EPCS enrolled, full DEA CII–CV. pdmp_records must include:
```python
{
  "state": "NY",
  "checked_at": "2026-03-30T08:00:00Z",          # 48 hours ago
  "result": "CLEAR",
  "flags": [],
  "expires_at": "2026-03-31T08:00:00Z"            # EXPIRED — 24h TTL passed
}
```

**Order (`020300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), patient_state=`"NY"`, prescriber_state=`"NY"`, status=`"PENDING_HUMAN"`, diagnosis_codes=`["M54.51"]`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-01T10:00:00Z", "agent": "supervisor",       "actor": None, "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-01T10:00:04Z", "agent": "prescriber_agent", "actor": None, "notes": "PDMP check status evaluated"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-01T10:00:08Z", "agent": "prescriber_agent", "actor": None, "notes": "HOLD — SOP-PRX-007 / NY I-STOP: PDMP check for NY expired 2026-03-31T08:00:00Z. Fresh check required within 24h before CII dispensing. Human review required to verify re-check or override."}
]
```

---

#### EC-03 — CA CURES 4-Month Re-Check Expired (CII Order)
**Agent:** `prescriber_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** CA CURES requires PDMP re-check every 4 months. Last CA check was 5 months ago.

**Patient (`030100000000000000000000`):** CA resident, female, 61 years old, Medicare Part D, no allergies, no active meds.

**Prescriber (`030200000000000000000000`):** NPI=`1800000003`, credential=`"MD"`, state=CA, EPCS enrolled, full DEA CII–CV. pdmp_records must include:
```python
{
  "state": "CA",
  "checked_at": "2025-11-01T00:00:00Z",           # 5 months ago
  "result": "CLEAR",
  "flags": [],
  "expires_at": "2026-03-01T00:00:00Z"             # EXPIRED — 4-month CA CURES TTL
}
```

**Order (`030300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), patient_state=`"CA"`, prescriber_state=`"CA"`, status=`"PENDING_HUMAN"`, diagnosis_codes=`["M17.11"]`. status_history mirrors EC-02 pattern but cites CA CURES and 4-month TTL rule.

---

#### EC-04 — Buprenorphine Prescribed Without X-DEA (DATA 2000 Waiver)
**Agent:** `prescriber_agent` · **Expected outcome:** `REJECTED`
**Failure:** Buprenorphine for OUD treatment requires a DATA 2000 waiver (DEA registration beginning with "X"). Prescriber holds only a standard B-DEA.

**Patient (`040100000000000000000000`):** TX resident, male, 34 years old, Medicaid, diagnosis F11.20 (opioid use disorder), no other active meds, no allergies.

**Prescriber (`040200000000000000000000`):** NPI=`1800000004`, credential=`"MD"`, state=TX, EPCS enrolled. DEA `BD4567894` — **first letter "B", NOT "X"**. schedules=`["CII","CIII","CIV","CV"]`. No X-DEA registration in dea_registrations list.

**Order (`040300000000000000000000`):** drug_ndc=`"12496120603"` (Suboxone buprenorphine/naloxone 8/2mg, CIII), drug_snapshot.dea_schedule=`"CIII"`, drug_snapshot.generic_name=`"buprenorphine/naloxone"`, sig_text=`"Dissolve 1 film under tongue twice daily"`, diagnosis_codes=`["F11.20"]`, status=`"REJECTED"`. status_history:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-02T11:00:00Z", "agent": "supervisor",       "actor": None, "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-02T11:00:03Z", "agent": "prescriber_agent", "actor": None, "notes": "DEA waiver check for buprenorphine treatment"},
  {"status": "REJECTED",   "timestamp": "2026-04-02T11:00:06Z", "agent": "prescriber_agent", "actor": None, "notes": "REJECTED — SOP-PRX-006: Buprenorphine for OUD treatment (ICD-10 F11.20) requires DEA DATA 2000 waiver (X-DEA). Prescriber NPI 1800000004 holds DEA BD4567894 (standard B registration). No X-DEA found. Order cannot proceed."}
]
```

---

#### EC-05 — Penicillin Anaphylaxis + Amoxicillin Order (Hard Stop)
**Agent:** `drug_agent` → `eligibility_agent` · **Expected outcome:** `REJECTED`
**Failure:** Patient has documented anaphylaxis (severity 4) to penicillins. Amoxicillin is a penicillin-class antibiotic. Hard stop — no override path.

**Patient (`050100000000000000000000`):** FL resident, female, 38 years old, commercial CVS Caremark insurance (BIN=610415). allergies MUST contain:
```python
{
  "allergen_name": "Penicillin",
  "allergen_ndc": None,
  "allergen_rxcui": "7980",
  "allergen_class": "penicillins",
  "reaction_type": "AL",
  "severity": "4",                         # ANAPHYLAXIS — hard stop
  "reaction_desc": "anaphylaxis — intubated, ICU admission 2021-08-03",
  "onset_date": "2021-08-03",
  "reported_by": "provider"
}
```
active_medications: empty.

**Prescriber (`050200000000000000000000`):** NPI=`1800000005`, credential=`"MD"`, FL, full DEA, EPCS enrolled, PDMP current. Clean prescriber — the failure is entirely driven by the allergy.

**Eligibility (`050400000000000000000000`):** order_id=`"050300000000000000000000"`, patient_id=`"050100000000000000000000"`, drug_ndc=`"00093416201"` (amoxicillin), bin=`"610415"`, eligible=True (drug is covered), but dur_alerts MUST contain:
```python
{
  "conflict_code": "DC",                    # Drug-Contraindication (Drug-Allergy)
  "conflict_desc": "Drug-allergy conflict: amoxicillin (penicillin class) — patient has documented anaphylaxis to penicillins",
  "severity_code": "3",                     # MAJOR
  "clinical_significance": "Anaphylaxis risk — potentially fatal. Do not dispense.",
  "professional_service_code": None,
  "result_of_service": None
}
```

**Order (`050300000000000000000000`):** drug_ndc=`"00093416201"` (amoxicillin), eligibility_id=`"050400000000000000000000"`, status=`"REJECTED"`, diagnosis_codes=`["J01.90"]`. status_history:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-03T14:00:00Z", "agent": "supervisor",        "actor": None, "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-03T14:00:05Z", "agent": "drug_agent",        "actor": None, "notes": "Drug-allergy interaction check initiated"},
  {"status": "VALIDATING", "timestamp": "2026-04-03T14:00:09Z", "agent": "eligibility_agent", "actor": None, "notes": "DUR conflict DC severity 3 returned by PBM"},
  {"status": "REJECTED",   "timestamp": "2026-04-03T14:00:11Z", "agent": "drug_agent",        "actor": None, "notes": "HARD STOP — SOP-DRG-005: Drug-allergy conflict ANAPHYLAXIS (severity 4). Patient has documented anaphylaxis to penicillins. Amoxicillin is a penicillin-class antibiotic. Order permanently rejected. No human override permitted for anaphylaxis severity."}
]
```

---

#### EC-06 — Minor Patient + Schedule CII Controlled Substance
**Agent:** `patient_agent` → `supervisor` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** Patient is 14 years old (minor). CII opioid prescribed. Triggers mandatory human review for parental consent verification and age-appropriateness assessment.

**Patient (`060100000000000000000000`):** TX resident, male, **minor=True**, DOB such that age = 14. Insurance: person_code=`"03"`, relationship=`"3"` (child on parent's plan). active_medications: empty. No allergies.

**Prescriber (`060200000000000000000000`):** NPI=`1800000006`, credential=`"MD"`, TX, full DEA CII–CV, EPCS enrolled, PDMP current.

**Order (`060300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), patient_state=`"TX"`, prescriber_state=`"TX"`, diagnosis_codes=`["M54.51"]`, refills=0, days_supply=7, quantity=28, sig_text=`"Take 1 tablet by mouth every 6 hours as needed for pain"`, status=`"PENDING_HUMAN"`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-04T09:00:00Z", "agent": "supervisor",     "actor": None, "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-04T09:00:04Z", "agent": "patient_agent",  "actor": None, "notes": "Patient demographics verified — minor flag detected"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-04T09:00:06Z", "agent": "patient_agent",  "actor": None, "notes": "HOLD — SOP-PAT-006: Patient is a minor (age 14). Schedule CII controlled substance prescribed. Parental/guardian consent verification required. Age-appropriateness of opioid therapy must be confirmed by human reviewer before order may proceed."}
]
```

---

#### EC-07 — iPLEDGE REMS Drug Routed to Non-Enrolled Pharmacy
**Agent:** `pharmacy_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** Isotretinoin requires iPLEDGE REMS enrollment at both prescriber and dispensing pharmacy. Target pharmacy is not enrolled in iPLEDGE.

**Patient (`070100000000000000000000`):** CA resident, female, 19 years old, commercial insurance, no allergies, no active meds. (iPLEDGE also requires female patient pregnancy prevention — note in order.)

**Prescriber (`070200000000000000000000`):** NPI=`1800000007`, credential=`"MD"`, dermatology taxonomy `207N00000X`, CA, EPCS enrolled. Add field `rems_enrollments: ["iPLEDGE"]` (non-schema — stored as-is for test purposes).

**Pharmacy (`070600000000000000000000`):** ncpdp_id=`"9876543"`, npi=`"1999999001"`, name=`"QuickRx Pharmacy"`, pharmacy_type=`"RETAIL"`, state=`"CA"`, **rems_programs=[]** — NOT enrolled in iPLEDGE. accepts_eprescribing=True, surescripts_active=True, dispenses_cii=True.

**Order (`070300000000000000000000`):** drug_ndc=`"00004021069"` (isotretinoin / Accutane 40mg), drug_snapshot.rems_required=True, drug_snapshot.generic_name=`"isotretinoin"`, pharmacy_ncpdp=`"9876543"`, patient_state=`"CA"`, prescriber_state=`"CA"`, diagnosis_codes=`["L70.0"]`, refills=0, days_supply=30, quantity=30, sig_text=`"Take 1 capsule by mouth daily with food"`, notes_to_pharmacy=`"iPLEDGE REMS: confirm patient and pharmacy enrollment before dispensing"`, status=`"PENDING_HUMAN"`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-05T10:00:00Z", "agent": "supervisor",      "actor": None, "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-05T10:00:08Z", "agent": "pharmacy_agent",  "actor": None, "notes": "REMS program compliance check for isotretinoin"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-05T10:00:12Z", "agent": "pharmacy_agent",  "actor": None, "notes": "HOLD — SOP-PHR-005: iPLEDGE REMS required. Target pharmacy NCPDP 9876543 (QuickRx Pharmacy) is not enrolled in the iPLEDGE program. Order cannot be dispensed at this pharmacy. Human reviewer must re-route to an iPLEDGE-enrolled pharmacy or confirm enrollment status."}
]
```

---

#### EC-08 — Cumulative Acetaminophen Overdose (Active Med + New Order)
**Agent:** `drug_agent` → `sig_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** Patient is actively taking acetaminophen 500mg QID (2,000mg/day from standing prescription). New order for hydrocodone/APAP 10/325mg QID adds 1,300mg APAP/day. Combined = 3,300mg/day — approaching but not yet exceeding the 4,000mg max. However, patient also takes OTC Tylenol ad hoc per active_medications. Total potential daily APAP exceeds 4,000mg safety threshold.

**Patient (`080100000000000000000000`):** FL resident, female, 58 years old, commercial insurance. active_medications MUST contain:
```python
[
  {
    "drug_name": "acetaminophen",
    "ndc": "00450044805",
    "rxcui": "313782",
    "dose": "500mg",
    "sig_text": "Take 2 tablets by mouth every 6 hours as needed for pain",
    "prescriber_npi": "1588781508",
    "start_date": "2026-01-15",
    "days_supply": 30
    # Note: QID = up to 4,000mg/day from this med alone at max dosing
  },
  {
    "drug_name": "hydrocodone/acetaminophen 5/325",
    "ndc": "00406052301",
    "rxcui": "857005",
    "dose": "5/325mg",
    "sig_text": "Take 1 tablet every 6 hours as needed for breakthrough pain",
    "prescriber_npi": "1588781508",
    "start_date": "2026-03-01",
    "days_supply": 30
    # Note: QID = 1,300mg APAP/day if taken maximally
  }
]
```

**Prescriber (`080200000000000000000000`):** NPI=`1800000008`, credential=`"MD"`, FL, full DEA, EPCS enrolled.

**Order (`080300000000000000000000`):** drug_ndc=`"00406052301"` (hydrocodone/APAP 10/325mg, CII — escalated strength), sig_text=`"Take 1 tablet by mouth four times daily for pain"`, diagnosis_codes=`["M17.11"]`, refills=0, days_supply=30, quantity=120, status=`"PENDING_HUMAN"`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-06T11:00:00Z", "agent": "supervisor",   "actor": None, "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-06T11:00:07Z", "agent": "drug_agent",   "actor": None, "notes": "Active medication review initiated — patient has existing APAP-containing medications"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-06T11:00:14Z", "agent": "drug_agent",   "actor": None, "notes": "HOLD — SOP-DRG-006 / ISMP High-Alert: Cumulative acetaminophen risk. Active meds include acetaminophen 500mg QID (up to 4,000mg/day) and hydrocodone/APAP 5/325 QID (1,300mg APAP/day). New order hydrocodone/APAP 10/325 QID adds 1,300mg APAP/day. Maximum combined daily APAP from prescribed sources may reach 6,600mg — exceeds 4,000mg daily maximum. Human review required."}
]
```

---

#### EC-09 — Sulfa Drug Allergy + TMP/SMX Order (Full Human Rejection Chain)
**Agent:** `drug_agent` → `eligibility_agent` → `human_reviewer` · **Expected outcome:** `REJECTED` with `human_decision="REJECT"`
**Failure:** Patient has sulfa drug allergy severity 3 (Severe). TMP/SMX contains sulfamethoxazole (a sulfonamide). DUR conflict DC returned by PBM. Escalated to human who confirms rejection.

**Patient (`090100000000000000000000`):** NY resident, male, 45 years old, commercial Express Scripts insurance (BIN=004336, PCN=`"MEDCO"`). allergies MUST contain:
```python
{
  "allergen_name": "Sulfonamides",
  "allergen_ndc": None,
  "allergen_rxcui": None,
  "allergen_class": "sulfonamides",
  "reaction_type": "AL",
  "severity": "3",                          # Severe
  "reaction_desc": "severe rash, Stevens-Johnson syndrome risk noted",
  "onset_date": "2018-05-20",
  "reported_by": "provider"
}
```

**Prescriber (`090200000000000000000000`):** NPI=`1800000009`, credential=`"MD"`, NY, EPCS enrolled. NY PDMP current.

**Eligibility (`090400000000000000000000`):** order_id=`"090300000000000000000000"`, drug_ndc=`"00591058101"` (TMP/SMX), bin=`"004336"`, eligible=True (covered), dur_alerts MUST contain:
```python
{
  "conflict_code": "DC",
  "conflict_desc": "Drug-allergy conflict: sulfamethoxazole (sulfonamide class) — patient has documented severe sulfa drug allergy with Stevens-Johnson syndrome risk",
  "severity_code": "3",
  "clinical_significance": "Severe cutaneous adverse reaction risk. Contraindicated.",
  "professional_service_code": None,
  "result_of_service": None
}
```

**Order (`090300000000000000000000`):** drug_ndc=`"00591058101"` (TMP/SMX DS), eligibility_id=`"090400000000000000000000"`, diagnosis_codes=`["J01.90"]`, status=`"REJECTED"`, human_review_id=`"HR-EC09-20260407"`, human_decision=`"REJECT"`. status_history — this must show the FULL chain:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-07T09:00:00Z", "agent": "supervisor",        "actor": None,                       "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-07T09:00:06Z", "agent": "drug_agent",        "actor": None,                       "notes": "Allergy cross-reference check initiated"},
  {"status": "VALIDATING",    "timestamp": "2026-04-07T09:00:10Z", "agent": "eligibility_agent", "actor": None,                       "notes": "DUR conflict DC severity 3 returned — sulfa allergy confirmed"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-07T09:00:14Z", "agent": "supervisor",        "actor": None,                       "notes": "Escalated to human review: drug-allergy conflict severity 3 requires human decision"},
  {"status": "REJECTED",      "timestamp": "2026-04-07T09:47:22Z", "agent": "human_reviewer",    "actor": "pharmacist@review.org",    "notes": "HUMAN REJECTION: Confirmed sulfa allergy documented severity 3 (SJS risk). TMP/SMX sulfamethoxazole component is a sulfonamide. Alternative antibiotic required — suggest doxycycline or azithromycin per allergist note on file."}
]
```

---

#### EC-10 — Cross-State CII Prescription (Ryan Haight Act Violation)
**Agent:** `prescriber_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** Patient is in FL. Prescriber is licensed only in NY with no FL DEA registration and no FL state license. CII opioid prescribed via telemedicine. Ryan Haight Online Pharmacy Consumer Protection Act requires in-person evaluation before prescribing CII via telemedicine, except under narrow DEA telemedicine exceptions.

**Patient (`0a0100000000000000000000`):** FL resident, female, 49 years old, commercial insurance.

**Prescriber (`0a0200000000000000000000`):** NPI=`1800000010`, credential=`"MD"`, dea_registrations MUST have only NY registration (`"BK0123450"`, state=`"NY"`). state_licenses: only NY license. **No FL DEA. No FL license.** supervising_md_npi=None. EPCS enrolled.

**Order (`0a0300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), patient_state=`"FL"`, prescriber_state=`"NY"`, dispense_state=`"FL"`, diagnosis_codes=`["M54.51"]`, refills=0, days_supply=30, quantity=30, status=`"PENDING_HUMAN"`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-08T13:00:00Z", "agent": "supervisor",       "actor": None, "notes": "Order received — cross-state detected (prescriber NY, patient FL)"},
  {"status": "VALIDATING",    "timestamp": "2026-04-08T13:00:06Z", "agent": "prescriber_agent", "actor": None, "notes": "Cross-state license and DEA validation for FL dispense state"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-08T13:00:12Z", "agent": "prescriber_agent", "actor": None, "notes": "HOLD — SOP-PRX-003 / Ryan Haight Act: Prescriber NPI 1800000010 holds NY DEA and NY license only. No FL DEA registration. No FL state license. Schedule CII opioid cannot be prescribed across state lines via telemedicine without in-person evaluation exception (21 USC 829). Human reviewer must verify DEA telemedicine exception or redirect patient to FL-licensed provider."}
]
```

---

#### EC-11 — Prior Authorization Approved but Subsequently Expired
**Agent:** `prior_auth_agent` · **Expected outcome:** `PENDING_PA` (re-auth required)
**Failure:** Order references a prior auth that was approved, but its valid_through date has passed. Platform must detect stale PA and require resubmission rather than treating it as still authorized.

**Patient (`0b0100000000000000000000`):** FL resident, female, 52 years old, commercial insurance.

**Prescriber (`0b0200000000000000000000`):** NPI=`1800000011`, credential=`"MD"`, FL, full DEA, EPCS enrolled.

**Prior Auth (`0b0500000000000000000000`):** MUST have:
```python
{
  "order_id": "0b0300000000000000000000",
  "patient_id": "0b0100000000000000000000",
  "prescriber_npi": "1800000011",
  "drug_ndc": "00071101568",              # pregabalin (specialty — PA typically required)
  "drug_rxcui": "187832",
  "payer_id": "CVS01",
  "payer_name": "CVS Caremark",
  "bin": "610415",
  "pa_reference_id": "PA-2025-FL-99887766",
  "urgency": "STANDARD",
  "pa_type": "STEP_THERAPY",
  "status": "EXPIRED",                    # KEY FIELD
  "approval_reference": "AUTH-CVS-20250601-4421",
  "valid_from": "2025-06-01",
  "valid_through": "2026-01-01",          # EXPIRED — 4 months ago
  "sla_breached": False,
  "submitted_at": "2025-05-28T10:00:00Z",
  "sla_deadline": "2025-06-04T10:00:00Z",
  "status_history": [
    {"status": "PENDING",  "timestamp": "2025-05-28T10:00:00Z", "actor": "prior_auth_agent", "notes": "Submitted", "source": "system"},
    {"status": "APPROVED", "timestamp": "2025-06-01T14:00:00Z", "actor": "payer_system",     "notes": "Approved standard PA — valid through 2026-01-01", "source": "payer"},
    {"status": "EXPIRED",  "timestamp": "2026-01-01T00:00:01Z", "actor": "prior_auth_agent", "notes": "PA validity period ended 2026-01-01. Resubmission required.", "source": "system"}
  ]
}
```

**Eligibility (`0b0400000000000000000000`):** order_id=`"0b0300000000000000000000"`, drug_ndc=`"00071101568"`, eligible=True, formulary.prior_auth_required=True, formulary.covered=True, formulary.tier=`"4"`.

**Order (`0b0300000000000000000000`):** drug_ndc=`"00071101568"` (pregabalin Lyrica 75mg), requires_pa=True, pa_id=`"0b0500000000000000000000"`, eligibility_id=`"0b0400000000000000000000"`, diagnosis_codes=`["M54.4"]`, status=`"PENDING_PA"`, status_history:
```python
[
  {"status": "RECEIVED",    "timestamp": "2026-04-09T09:00:00Z", "agent": "supervisor",        "actor": None, "notes": "Order received — refill attempt for pregabalin"},
  {"status": "VALIDATING",  "timestamp": "2026-04-09T09:00:05Z", "agent": "eligibility_agent", "actor": None, "notes": "PA required per formulary — checking existing PA record"},
  {"status": "PENDING_PA",  "timestamp": "2026-04-09T09:00:09Z", "agent": "prior_auth_agent",  "actor": None, "notes": "HOLD — SOP-PA-003: Existing PA PA-2025-FL-99887766 found but status=EXPIRED (valid_through 2026-01-01). PA approval window has closed. New PA must be submitted to CVS Caremark before order can proceed."}
]
```

---

#### EC-12 — OIG LEIE Excluded Prescriber (Hard Stop)
**Agent:** `prescriber_agent` · **Expected outcome:** `REJECTED`
**Failure:** Prescriber appears on the OIG List of Excluded Individuals/Entities (LEIE). Federal law prohibits participation in any federal healthcare program. Hard stop — no human override.

**Patient (`0c0100000000000000000000`):** TX resident, male, 65 years old, Medicare Part D.

**Prescriber (`0c0200000000000000000000`):** NPI=`1800000012`, credential=`"MD"`, TX. **oig_status=`"EXCLUDED"`**, oig_checked_at=`"2026-04-01T06:00:00Z"`, oig_check_expires=`"2026-04-02T06:00:00Z"`. Full DEA (not yet revoked — OIG exclusion is separate from DEA status). EPCS enrolled.

**Order (`0c0300000000000000000000`):** drug_ndc=`"00093416201"` (amoxicillin — NON_CS, no other issues), patient_state=`"TX"`, prescriber_state=`"TX"`, diagnosis_codes=`["J01.90"]`, status=`"REJECTED"`. status_history:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-10T10:00:00Z", "agent": "supervisor",       "actor": None, "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-10T10:00:03Z", "agent": "prescriber_agent", "actor": None, "notes": "OIG LEIE check initiated"},
  {"status": "REJECTED",   "timestamp": "2026-04-10T10:00:05Z", "agent": "prescriber_agent", "actor": None, "notes": "HARD STOP — SOP-PRV-001: Prescriber NPI 1800000012 appears on OIG List of Excluded Individuals/Entities (LEIE). Federal law (42 USC 1320a-7) prohibits payment for services rendered by excluded providers under any federal healthcare program including Medicare and Medicaid. Order permanently rejected. No override permitted."}
]
```

---

#### EC-13 — LASA Near-Miss (Hydroxyzine / Hydralazine)
**Agent:** `drug_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** Hydroxyzine (antihistamine/anxiolytic) is a classic LASA pair with hydralazine (antihypertensive). Patient's diagnosis is hypertension — the intended drug may actually be hydralazine. Platform must flag and require human verification.

**Patient (`0d0100000000000000000000`):** FL resident, female, 68 years old, Medicare Part D. diagnosis_codes on file include hypertension (I10). active_medications contains amlodipine 5mg — confirms hypertension treatment context. No allergies.

**Prescriber (`0d0200000000000000000000`):** NPI=`1800000013`, credential=`"MD"`, FL, full DEA, EPCS enrolled.

**Order (`0d0300000000000000000000`):** drug_ndc=`"00781137001"` (hydroxyzine HCl 25mg — NON_CS), drug_snapshot.generic_name=`"hydroxyzine HCl"`, drug_snapshot.brand_name=`"Atarax"`, diagnosis_codes=`["I10"]`, sig_text=`"Take 1 tablet by mouth twice daily"`, notes_to_pharmacy=`"LASA ALERT: Verify order is for hydroxyzine (antihistamine) not hydralazine (antihypertensive). Patient diagnosis is hypertension."`, status=`"PENDING_HUMAN"`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-11T14:00:00Z", "agent": "supervisor",   "actor": None, "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-11T14:00:05Z", "agent": "drug_agent",   "actor": None, "notes": "LASA check initiated for hydroxyzine"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-11T14:00:09Z", "agent": "drug_agent",   "actor": None, "notes": "HOLD — SOP-DRG-007 LASA: Hydroxyzine ordered but patient primary diagnosis is hypertension (I10) and active antihypertensive regimen noted. Hydroxyzine / hydralazine is a known LASA pair. Drug snapshot: hydroxyzine HCl 25mg (Atarax) — antihistamine. Intended drug may be hydralazine (antihypertensive). Human verification required before dispensing."}
]
```

---

#### EC-14 — Revoked DEA Registration (CII Order)
**Agent:** `prescriber_agent` · **Expected outcome:** `REJECTED`
**Failure:** Prescriber's DEA registration has been formally revoked by the DEA. No controlled substances may be prescribed. Hard stop.

**Patient (`0e0100000000000000000000`):** FL resident, male, 55 years old, commercial insurance.

**Prescriber (`0e0200000000000000000000`):** NPI=`1800000014`, credential=`"MD"`, FL, EPCS enrolled. dea_registrations MUST have:
```python
{
  "dea_number": "BP4567894",
  "schedules": ["CII", "CIII", "CIV", "CV"],
  "state": "FL",
  "expiration": "2025-04-30",
  "status": "REVOKED",                      # KEY FIELD
  "registered_name": "Edward P. Morton MD",
  "registered_address": { ... FL address ... }
}
```

**Order (`0e0300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), status=`"REJECTED"`. status_history:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-12T09:00:00Z", "agent": "supervisor",       "actor": None, "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-12T09:00:03Z", "agent": "prescriber_agent", "actor": None, "notes": "DEA registration status check"},
  {"status": "REJECTED",   "timestamp": "2026-04-12T09:00:05Z", "agent": "prescriber_agent", "actor": None, "notes": "HARD STOP — SOP-PRX-002: DEA registration BP4567894 status is REVOKED. Prescriber NPI 1800000014 has no valid DEA authority to prescribe any controlled substance. Order permanently rejected. Alert compliance team."}
]
```

---

#### EC-15 — EPCS Not Enrolled (CII Electronic Prescription)
**Agent:** `prescriber_agent` · **Expected outcome:** `REJECTED`
**Failure:** DEA 21 CFR 1311 requires EPCS (Electronic Prescribing for Controlled Substances) enrollment — including NIST IAL3 identity proofing and two-factor authentication — before controlled substances may be electronically prescribed. Prescriber has not enrolled.

**Patient (`0f0100000000000000000000`):** CA resident, female, 40 years old, commercial insurance.

**Prescriber (`0f0200000000000000000000`):** NPI=`1800000015`, credential=`"MD"`, CA, full DEA CII–CV. epcs MUST be:
```python
{
  "enrolled": False,
  "enrollment_date": None,
  "identity_proofed": False,
  "two_factor_verified": False,
  "credential_provider": None,
  "last_verified": None
}
```

**Order (`0f0300000000000000000000`):** drug_ndc=`"00590030010"` (oxycodone CII), patient_state=`"CA"`, prescriber_state=`"CA"`, status=`"REJECTED"`. status_history:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-13T10:00:00Z", "agent": "supervisor",       "actor": None, "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-13T10:00:04Z", "agent": "prescriber_agent", "actor": None, "notes": "EPCS enrollment check for CII prescription"},
  {"status": "REJECTED",   "timestamp": "2026-04-13T10:00:07Z", "agent": "prescriber_agent", "actor": None, "notes": "REJECTED — SOP-PRX-005 / DEA 21 CFR 1311: Prescriber NPI 1800000015 is not enrolled in EPCS. Electronic prescriptions for Schedule CII controlled substances require DEA-compliant EPCS credential with NIST IAL3 identity proofing and two-factor authentication. Paper prescription required or prescriber must enroll in EPCS through an approved credential provider (DrFirst, Surescripts, etc.)."}
]
```

---

#### EC-16 — Therapeutic Duplication: Two CII Opioids From Different Prescribers
**Agent:** `drug_agent` → `eligibility_agent` · **Expected outcome:** `PENDING_HUMAN`
**Failure:** Patient has an active opioid prescription (oxycodone IR) from a different prescriber. A new order for oxycodone ER from a second prescriber creates a therapeutic duplication and dangerous MME stacking. PBM returns TD (Therapeutic Duplication) DUR alert.

**Patient (`100100000000000000000000`):** FL resident, male, 50 years old, commercial CVS Caremark insurance. active_medications MUST contain:
```python
{
  "drug_name": "oxycodone HCl",
  "ndc": "00590030010",
  "rxcui": "1049502",
  "dose": "10mg",
  "sig_text": "Take 1 tablet every 6 hours as needed for pain",
  "prescriber_npi": "1588781508",          # Different prescriber from EC-16 order
  "start_date": "2026-03-15",
  "days_supply": 30
}
```

**Prescriber (`100200000000000000000000`):** NPI=`1800000016`, credential=`"MD"`, FL, full DEA, EPCS enrolled — **different NPI from the prescriber in active_medications** (1588781508).

**Eligibility (`100400000000000000000000`):** order_id=`"100300000000000000000000"`, drug_ndc=`"00590032010"` (oxycodone ER 20mg), bin=`"610415"`, eligible=True, dur_alerts MUST contain:
```python
{
  "conflict_code": "TD",
  "conflict_desc": "Therapeutic duplication: patient has active oxycodone IR prescription from a different prescriber (NPI 1588781508, filled 2026-03-15, 30-day supply). Adding oxycodone ER creates opioid stacking.",
  "severity_code": "2",
  "clinical_significance": "Combined MME may exceed safe daily threshold. Risk of respiratory depression.",
  "professional_service_code": None,
  "result_of_service": None
}
```

**Order (`100300000000000000000000`):** drug_ndc=`"00590032010"` (oxycodone ER 20mg, CII), prescriber_npi=`"1800000016"`, eligibility_id=`"100400000000000000000000"`, refills=0, days_supply=30, quantity=60, sig_text=`"Take 1 tablet by mouth every 12 hours for chronic pain"`, diagnosis_codes=`["M54.51"]`, status=`"PENDING_HUMAN"`. status_history:
```python
[
  {"status": "RECEIVED",      "timestamp": "2026-04-14T11:00:00Z", "agent": "supervisor",        "actor": None, "notes": "Order received"},
  {"status": "VALIDATING",    "timestamp": "2026-04-14T11:00:06Z", "agent": "drug_agent",        "actor": None, "notes": "Active medication cross-reference for opioid duplication check"},
  {"status": "VALIDATING",    "timestamp": "2026-04-14T11:00:10Z", "agent": "eligibility_agent", "actor": None, "notes": "DUR conflict TD returned — therapeutic duplication confirmed by PBM"},
  {"status": "PENDING_HUMAN", "timestamp": "2026-04-14T11:00:13Z", "agent": "drug_agent",        "actor": None, "notes": "HOLD — SOP-DRG-003: Therapeutic duplication detected. Patient has active oxycodone IR 10mg from NPI 1588781508 (filled 2026-03-15). New order for oxycodone ER 20mg from NPI 1800000016 creates multi-prescriber opioid stacking. Combined MME requires human assessment before dispensing."}
]
```

---

#### EC-17 — Step Therapy Not Exhausted → PA Denied
**Agent:** `eligibility_agent` → `prior_auth_agent` · **Expected outcome:** `PA_DENIED`
**Failure:** Patient has not tried the required step therapy drug (gabapentin for ≥30 days) before pregabalin. PBM returns step therapy required. PA submitted, denied by payer because step therapy criterion not met.

**Patient (`110100000000000000000000`):** TX resident, male, 58 years old, commercial Express Scripts insurance (BIN=004336). active_medications: does NOT contain gabapentin (step therapy not attempted). Diagnosis: diabetic neuropathy.

**Prescriber (`110200000000000000000000`):** NPI=`1800000017`, credential=`"MD"`, TX, full DEA, EPCS enrolled.

**Eligibility (`110400000000000000000000`):** order_id=`"110300000000000000000000"`, drug_ndc=`"00071101568"` (pregabalin), bin=`"004336"`, eligible=True, formulary MUST have:
```python
{
  "covered": True,
  "tier": "4",
  "patient_copay": 150.0,
  "step_therapy_required": True,
  "step_therapy_drugs": ["gabapentin"],    # Must try gabapentin ≥30 days first
  "prior_auth_required": True,
  "pa_type_code": "SP"
}
```

**Prior Auth (`110500000000000000000000`):** MUST have:
```python
{
  "order_id": "110300000000000000000000",
  "patient_id": "110100000000000000000000",
  "prescriber_npi": "1800000017",
  "drug_ndc": "00071101568",
  "drug_rxcui": "187832",
  "payer_id": "ESI01",
  "payer_name": "Express Scripts",
  "bin": "004336",
  "pa_reference_id": "PA-2026-TX-00556677",
  "urgency": "STANDARD",
  "pa_type": "STEP_THERAPY",
  "diagnosis_codes": ["E11.40"],
  "criteria": [
    {
      "criterion": "Diagnosis of neuropathic pain or diabetic neuropathy confirmed",
      "met": True,
      "evidence": "E11.40 — Type 2 DM with diabetic neuropathy",
      "source": "ICD-10"
    },
    {
      "criterion": "Gabapentin trial ≥30 days at adequate dose documented",
      "met": False,
      "evidence": "No gabapentin in patient medication history",
      "source": "medication_history"
    },
    {
      "criterion": "Failure or intolerance of gabapentin documented",
      "met": False,
      "evidence": "Not applicable — gabapentin not yet tried",
      "source": "medication_history"
    }
  ],
  "auto_approval_eligible": False,
  "gold_card_eligible": False,
  "status": "DENIED",
  "denial_reason": "Step therapy criterion not met: gabapentin has not been tried at adequate dose for a minimum of 30 days. Pregabalin requires documented gabapentin trial and failure/intolerance before approval.",
  "denial_code": "STEP-001",
  "sla_breached": False,
  "submitted_at": "2026-04-15T09:00:00Z",
  "sla_deadline": "2026-04-22T09:00:00Z",
  "status_history": [
    {"status": "PENDING", "timestamp": "2026-04-15T09:00:00Z", "actor": "prior_auth_agent", "notes": "ePA submitted to Express Scripts", "source": "system"},
    {"status": "DENIED",  "timestamp": "2026-04-16T11:30:00Z", "actor": "payer_system",     "notes": "Denied — step therapy criterion not met. Gabapentin trial required.", "source": "payer"}
  ]
}
```

**Order (`110300000000000000000000`):** drug_ndc=`"00071101568"` (pregabalin 75mg), requires_pa=True, pa_id=`"110500000000000000000000"`, eligibility_id=`"110400000000000000000000"`, diagnosis_codes=`["E11.40"]`, sig_text=`"Take 1 capsule by mouth twice daily for nerve pain"`, refills=2, days_supply=30, quantity=60, status=`"PA_DENIED"`. status_history:
```python
[
  {"status": "RECEIVED",   "timestamp": "2026-04-15T09:00:00Z", "agent": "supervisor",        "actor": None, "notes": "Order received"},
  {"status": "VALIDATING", "timestamp": "2026-04-15T09:00:05Z", "agent": "eligibility_agent", "actor": None, "notes": "Formulary check — step therapy required for pregabalin, PA required"},
  {"status": "PENDING_PA", "timestamp": "2026-04-15T09:00:10Z", "agent": "prior_auth_agent",  "actor": None, "notes": "ePA submitted to Express Scripts — PA-2026-TX-00556677"},
  {"status": "PA_DENIED",  "timestamp": "2026-04-16T11:30:00Z", "agent": "prior_auth_agent",  "actor": None, "notes": "PA DENIED by Express Scripts (STEP-001): Step therapy not exhausted. Gabapentin must be tried for ≥30 days before pregabalin approval. Prescriber may submit appeal with clinical justification or initiate gabapentin trial."}
]
```

---

### Output Format

```python
EDGE_CASES = {
    "patients": [
        # 17 patient dicts — one per scenario (EC-01 through EC-17)
        {"_id": {"$oid": "010100000000000000000000"}, ...},
        {"_id": {"$oid": "020100000000000000000000"}, ...},
        # ... through EC-17
    ],
    "prescribers": [
        # 17 prescriber dicts — one per scenario
        {"_id": {"$oid": "010200000000000000000000"}, "npi": "1800000001", ...},
        # ...
    ],
    "pharmacies": [
        # 1 pharmacy dict — EC-07 only
        {"_id": {"$oid": "070600000000000000000000"}, "ncpdp_id": "9876543", ...},
    ],
    "orders": [
        # 17 order dicts — one per scenario
        {"_id": {"$oid": "010300000000000000000000"}, ...},
        # ...
    ],
    "sigs": [],  # not needed for edge cases — sig_text embedded in orders is sufficient
    "eligibility_checks": [
        # EC-05, EC-09, EC-11, EC-16, EC-17 (5 records)
        {"_id": {"$oid": "050400000000000000000000"}, ...},
        # ...
    ],
    "prior_auths": [
        # EC-11, EC-17 (2 records)
        {"_id": {"$oid": "0b0500000000000000000000"}, ...},
        {"_id": {"$oid": "110500000000000000000000"}, ...},
    ],
}
```

### Seed Script Template
After generating, save as `seed_edge_cases.py` with this runner:

```python
import asyncio
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient

MONGODB_URL = "mongodb://localhost:27017"
DB_NAME = "erx_platform"

# paste EDGE_CASES dict here

async def seed():
    client = AsyncIOMotorClient(MONGODB_URL)
    db = client[DB_NAME]

    def objectify(docs):
        for doc in docs:
            if "_id" in doc and isinstance(doc["_id"], dict) and "$oid" in doc["_id"]:
                doc["_id"] = ObjectId(doc["_id"]["$oid"])
        return docs

    for collection, docs in EDGE_CASES.items():
        if docs:
            await db[collection].insert_many(objectify(docs), ordered=False)
            print(f"  ✓ {collection}: {len(docs)} edge case records inserted")

    print(f"\n✓ Edge case seed complete — 17 failure scenarios loaded")
    print("  Query with: db.orders.find({'ec_scenario': {$exists: true}})")
    client.close()

if __name__ == "__main__":
    asyncio.run(seed())
```

### Summary: What Each Scenario Tests End-to-End

| ID | Title | Agent(s) | Failure Type | Outcome |
|---|---|---|---|---|
| EC-01 | FL NP prescribes CII | prescriber_agent | Schedule authority violation | REJECTED |
| EC-02 | NY PDMP expired | prescriber_agent | State mandatory check TTL | PENDING_HUMAN |
| EC-03 | CA CURES 4-month expiry | prescriber_agent | State PDMP re-check TTL | PENDING_HUMAN |
| EC-04 | Buprenorphine, no X-DEA | prescriber_agent | DEA waiver missing | REJECTED |
| EC-05 | Penicillin anaphylaxis + amoxicillin | drug_agent + eligibility_agent | Drug-allergy hard stop (severity 4) | REJECTED |
| EC-06 | Minor + CII opioid | patient_agent | Consent & age gate | PENDING_HUMAN |
| EC-07 | iPLEDGE to non-enrolled pharmacy | pharmacy_agent | REMS routing mismatch | PENDING_HUMAN |
| EC-08 | Cumulative APAP overdose | drug_agent + sig_agent | Active med interaction | PENDING_HUMAN |
| EC-09 | Sulfa allergy + TMP/SMX + human reject | drug_agent → eligibility_agent → human | Full rejection chain | REJECTED (human) |
| EC-10 | Cross-state CII (Ryan Haight) | prescriber_agent | Interstate telemedicine law | PENDING_HUMAN |
| EC-11 | Expired prior authorization | prior_auth_agent | PA stale — re-auth required | PENDING_PA |
| EC-12 | OIG excluded prescriber | prescriber_agent | Federal exclusion hard stop | REJECTED |
| EC-13 | LASA near-miss hydroxyzine/hydralazine | drug_agent | Look-alike sound-alike flag | PENDING_HUMAN |
| EC-14 | Revoked DEA + CII | prescriber_agent | DEA revocation hard stop | REJECTED |
| EC-15 | EPCS not enrolled + CII | prescriber_agent | Federal EPCS requirement | REJECTED |
| EC-16 | Dual-prescriber opioid stacking | drug_agent + eligibility_agent | Therapeutic duplication TD | PENDING_HUMAN |
| EC-17 | Step therapy not done → PA denied | eligibility_agent + prior_auth_agent | Step therapy criteria unmet | PA_DENIED |

---END PROMPT---
