"""
eRx Platform — Complete SOP Seed Data
======================================
All SOP rules for all 9 domains across all scopes.
Insert into MongoDB state_sop_modules collection on first boot.

Scopes:
  FEDERAL  — universal rules, apply to every order regardless of state
  STATE    — state-specific addendums injected when order touches that state
  PAYER    — payer/PBM-specific rules (future expansion)

Run:
  python erx_sop_seed.py   (connects to MONGODB_URL, inserts all documents)
"""

import asyncio
from datetime import date, datetime
from motor.motor_asyncio import AsyncIOMotorClient
import os

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DB_NAME     = "erx_platform"
COLLECTION  = "state_sop_modules"

# ══════════════════════════════════════════════════════════════════════════
# HELPER
# ══════════════════════════════════════════════════════════════════════════

def rule(state_code, domain, rule_code, title, content,
         applies_to, scope="FEDERAL", effective_date="2024-01-01",
         expiration_date=None, source_citation=None, mandatory=True):
    return {
        "state_code":       state_code,
        "scope":            scope,          # FEDERAL | STATE | PAYER
        "domain":           domain,
        "rule_code":        rule_code,
        "title":            title,
        "content":          content.strip(),
        "applies_to":       applies_to,
        "mandatory":        mandatory,
        "trigger_field":    None,
        "effective_date":   effective_date,
        "expiration_date":  expiration_date,
        "source_citation":  source_citation,
        "version":          1,
        "status":           "ACTIVE",
        "approved_by":      "compliance-seed-v1",
        "created_at":       datetime.utcnow(),
        "updated_at":       datetime.utcnow(),
    }

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 1 — PATIENT  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

PATIENT_FEDERAL = [
    rule("US", "patient", "US-PAT-001", "Identity Matching",
    """
Match patient in priority order:
1. MBI exact match (11-char CMS format)
2. lastName (case-insensitive) + DOB + ZIP exact match
3. memberId + payerId exact match
Zero matches → FAIL: PATIENT_NOT_FOUND.
Multiple matches → ESCALATE: DUPLICATE_PATIENT_RECORD (urgency=URGENT).
    """,
    ["ALL_DRUGS"], source_citation="HIPAA 45 CFR 164.514 Minimum Necessary"),

    rule("US", "patient", "US-PAT-002", "Allergy Conflict Check (NCPDP DUR DD)",
    """
Check prescribed NDC, all generic equivalents (same RxCUI), and drug class against patient allergies.
Severity ANAPHYLAXIS (code 4) → FAIL: ALLERGY_ANAPHYLAXIS. Hard stop. No override.
Severity SEVERE (code 3)      → FAIL: ALLERGY_SEVERE. Document drug and allergen.
Severity MODERATE (code 2)    → ESCALATE: assigned_role=PHARMACIST, urgency=URGENT.
Severity MILD (code 1)        → PASS with flag: MILD_ALLERGY_NOTED.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP DUR Conflict Code DD"),

    rule("US", "patient", "US-PAT-003", "Duplicate Prescription Detection (NCPDP DUR TD)",
    """
Query active orders: same RxCUI, same patient_id, status NOT IN [CANCELLED, REJECTED],
created_at > (today - 90 days).
Duplicate found → ESCALATE: DUPLICATE_RX. Include existing order_id in escalation context.
Exception: different indication documented in diagnosis_codes → add flag POSSIBLE_THERAPEUTIC_DUP,
do not block; route to pharmacist review.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP DUR Conflict Code TD"),

    rule("US", "patient", "US-PAT-004", "Demographics Currency",
    """
If patient.updated_at < (today - 180 days): add flag DEMOGRAPHICS_STALE.
Do not block order. Flag triggers outreach at next patient touchpoint.
    """,
    ["ALL_DRUGS"]),

    rule("US", "patient", "US-PAT-005", "Minor Patient Flag",
    """
If patient.minor = True (age < 18): add flag MINOR_PATIENT.
Consult applicable state module for consent requirements.
Certain medications (contraceptives, STI treatment, mental health, substance abuse)
may be prescribed to minors without parental consent — state rules govern.
Do not block — defer to state module if present; flag for pharmacist review if no state module.
    """,
    ["ALL_DRUGS"]),

    rule("US", "patient", "US-PAT-006", "Insurance Routing Validation",
    """
Verify primary insurance: BIN is 6-digit numeric, member_id is non-empty, payer_id is present.
If no insurance on file → ESCALATE: NO_INSURANCE_ON_FILE. assigned_role=PHARMACIST.
If multiple insurance records: process primary first (person_code=01, coverage_type=P).
Secondary insurance: queue COB (Coordination of Benefits) check after primary eligibility result.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP D.0 BIN/PCN/Group routing"),

    rule("US", "patient", "US-PAT-007", "PHI Access Audit",
    """
Every patient record access must be written to audit_log with:
  - patient_id_hash (SHA-256, not plaintext)
  - action = 'PHI_ACCESS'
  - phi_accessed = True
  - actor = agent identity
PHI fields (SSN, DOB) are Fernet-encrypted at rest. Never log plaintext PHI.
    """,
    ["ALL_DRUGS"], source_citation="HIPAA 45 CFR 164.312(b) Audit Controls"),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 2 — PROVIDER  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

PROVIDER_FEDERAL = [
    rule("US", "provider", "US-PRV-001", "NPI Validation (NPPES)",
    """
Validate NPI via NPPES registry lookup.
- NPI must be 10 digits with valid Luhn check digit.
- NPPES status must be ACTIVE.
- NPI deactivated → FAIL: PROVIDER_NPI_INACTIVE.
- NPI not found → FAIL: PROVIDER_NPI_NOT_FOUND.
Cache NPPES result 24 hours (TTL index on provider.npi_checked_at).
    """,
    ["ALL_DRUGS"], source_citation="45 CFR 162.406 NPI Standard"),

    rule("US", "provider", "US-PRV-002", "OIG LEIE Exclusion Check (Mandatory)",
    """
Check OIG List of Excluded Individuals/Entities (LEIE) before processing any order.
status = EXCLUDED → FAIL: PROVIDER_OIG_EXCLUDED. This is a hard stop.
No override is permitted — federal law prohibits payment for excluded provider services.
Cache result 24 hours. Re-check if cached result > 24h old.
OIG LEIE database updated monthly — verify data freshness on startup.
    """,
    ["ALL_DRUGS"], source_citation="42 CFR 1001.1901; OIG LEIE"),

    rule("US", "provider", "US-PRV-003", "NP/PA Practice Authority Classification",
    """
For credential IN [NP, APRN, CRNA, CNM, PA, PA-C]:
  1. Retrieve practice authority for prescriber_state from state module.
  2. If no state module: default to RESTRICTED (most conservative).
  3. FULL practice → requires_supervisor = False for all schedules.
  4. REDUCED practice → requires_supervisor = True for CII only.
  5. RESTRICTED practice → requires_supervisor = True for all controlled substances.
If requires_supervisor = True and drug.dea_schedule IN [CII,CIII,CIV,CV]:
  Verify supervising_md_npi present and MD has active DEA+license in prescriber_state.
  No supervisor on file → ESCALATE: NO_SUPERVISOR_ON_FILE. urgency=URGENT.
    """,
    ["CII","CIII","CIV","CV","ALL_CS"]),

    rule("US", "provider", "US-PRV-004", "Organisational Affiliation Verification",
    """
If order.provider_npi (org NPI-2) differs from prescriber_npi (individual NPI-1):
  Verify individual has active affiliation record with the org NPI.
  No affiliation found → flag: AFFILIATION_UNVERIFIED. Do not block.
  Affiliation expired → flag: AFFILIATION_EXPIRED. Route to compliance review.
    """,
    ["ALL_DRUGS"]),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 3 — PRESCRIBER  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

PRESCRIBER_FEDERAL = [
    rule("US", "prescriber", "US-PRX-001", "DEA Registration Validation (21 CFR 1301)",
    """
For any controlled substance (dea_schedule IN [CII,CIII,CIV,CV]):
  - Retrieve DEA registration for (prescriber_npi, prescriber_state, dea_schedule).
  - status REVOKED or SUSPENDED → FAIL: DEA_REVOKED. Hard stop. No override.
  - status EXPIRED → FAIL: DEA_EXPIRED.
  - Schedule not covered by registration → FAIL: DEA_SCHEDULE_MISMATCH.
  - DEA state must match prescriber_state. Cross-state prescribing → ESCALATE: DEA_STATE_MISMATCH.
DEA number format: [A-U][A-Z][0-9]{7}. Validate check digit before lookup.
    """,
    ["CII","CIII","CIV","CV","ALL_CS"], source_citation="21 CFR Part 1301; DEA Diversion Control"),

    rule("US", "prescriber", "US-PRX-002", "State Medical License Verification",
    """
Verify prescriber holds active license in prescriber_state.
  - status EXPIRED or SUSPENDED → FAIL: LICENSE_INVALID.
  - cs_authority = False and drug is controlled → FAIL: NO_CS_AUTHORITY.
  - License not found for prescriber_state → ESCALATE: LICENSE_NOT_FOUND. assigned_role=COMPLIANCE.
Cache license check 24 hours per (npi, state).
    """,
    ["ALL_DRUGS"]),

    rule("US", "prescriber", "US-PRX-003", "EPCS Enrollment (21 CFR 1311)",
    """
For dea_schedule IN [CII,CIII,CIV,CV]:
  - epcs.enrolled must be True.
  - epcs.identity_proofed must be True (NIST SP 800-63 IAL3).
  - epcs.two_factor_verified must be True (know + have factors per DEA requirements).
  Not enrolled → FAIL: EPCS_NOT_ENROLLED. Federal requirement — no override.
  Enrolled but identity_proofed = False → FAIL: EPCS_IDENTITY_NOT_PROOFED.
  Enrolled but two_factor_verified = False → FAIL: EPCS_2FA_NOT_VERIFIED.
    """,
    ["CII","CIII","CIV","CV","ALL_CS"], source_citation="21 CFR Part 1311 Subpart C"),

    rule("US", "prescriber", "US-PRX-004", "CII Refill Prohibition (Federal Law)",
    """
dea_schedule = CII and order.refills > 0 → FAIL: CII_NO_REFILLS_FEDERAL_LAW.
Federal law (21 CFR 1306.12) prohibits refills for Schedule II controlled substances.
Each CII prescription requires a new, separately signed prescription.
CIII-CIV: refills > 5 → FAIL: REFILL_LIMIT_EXCEEDED.
CIII-CIV: refill issued > 6 months after issue date → FAIL: REFILL_PERIOD_EXPIRED. (21 CFR 1306.14)
    """,
    ["CII","CIII","CIV","ALL_CS"], source_citation="21 CFR 1306.12; 21 CFR 1306.14"),

    rule("US", "prescriber", "US-PRX-005", "PDMP Check Baseline",
    """
For dea_schedule IN [CII,CIII,CIV,CV]: PDMP check is required.
Call check_pdmp(prescriber_npi, patient_state). Cache per (prescriber, patient, state).
Cache TTL: use state-specific duration from state module (varies 0-90 days by state).
Default cache TTL if no state module: 24 hours.
result = FLAGS_FOUND → ESCALATE: PDMP_FLAGS. assigned_role=PRESCRIBER_REVIEW.
result = ERROR → ESCALATE: PDMP_UNAVAILABLE. Flag and allow continuation (non-blocking)
  unless state module marks PDMP mandatory with no-continue-on-error.
    """,
    ["CII","CIII","CIV","CV","ALL_CS"]),

    rule("US", "prescriber", "US-PRX-006", "Scope of Practice Verification",
    """
Verify prescriber taxonomy_code authorises prescribing the drug class ordered.
DVM (veterinarian, taxonomy 174MM1900X) → humans only allowed in emergency/disaster.
DDS/DMD (dentist) → CII opioids only for dental/oral indications (diagnosis_codes must be dental).
Out-of-scope → ESCALATE: OUT_OF_SCOPE_PRESCRIBING. assigned_role=COMPLIANCE.
    """,
    ["ALL_DRUGS"]),

    rule("US", "prescriber", "US-PRX-007", "OIG Exclusion Check",
    """
Prescriber must not appear on OIG LEIE.
status = EXCLUDED → FAIL: PRESCRIBER_OIG_EXCLUDED. Hard stop. No override.
Cache 24 hours. Cross-reference with SAM.gov exclusions for federal program prescribers.
    """,
    ["ALL_DRUGS"], source_citation="42 CFR 1001.1901"),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 4 — DRUG  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

DRUG_FEDERAL = [
    rule("US", "drug", "US-DRG-001", "NDC / RxNorm Resolution",
    """
Resolve NDC to drug record: 11-digit numeric, exists in drug database, status=ACTIVE.
NDC not found → FAIL: DRUG_NDC_NOT_FOUND.
NDC DISCONTINUED → ESCALATE: DRUG_DISCONTINUED. Provide therapeutic_alternatives list.
Populate drug_snapshot on order at resolution time (immutable point-in-time record).
Cache drug record 7 days (expires_at TTL index). Refresh from NLM RxNorm API on expiry.
    """,
    ["ALL_DRUGS"], source_citation="FDA NDC Directory; NLM RxNorm"),

    rule("US", "drug", "US-DRG-002", "Drug-Drug Interaction Check (NCPDP DUR DD)",
    """
Check rxcui against all patient.active_medications[].rxcui.
severity = CONTRAINDICATED → FAIL: DDI_CONTRAINDICATED. No override permitted.
severity = MAJOR → ESCALATE: DDI_MAJOR. assigned_role=PHARMACIST. urgency=URGENT.
  Exception: pharmacist_override_on_file=True for this exact pair → PASS with flag DDI_OVERRIDE_ON_FILE.
severity = MODERATE → PASS with flag DDI_MODERATE_NOTED. Log to audit.
severity = MINOR → PASS. Log only.
All interactions logged regardless of severity.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP DUR Conflict Code DD"),

    rule("US", "drug", "US-DRG-003", "Dosage Range Validation",
    """
Cross-reference drug.dosage_ranges[route].max_daily_dose_mg.
Calculated daily dose = sig_dose_qty × doses_per_day.
daily_dose > max_daily_dose_mg → ESCALATE: DOSE_EXCEEDS_DAILY_MAX. urgency=URGENT. assigned_role=PHARMACIST.
daily_dose < min_dose_mg → flag: DOSE_BELOW_MINIMUM. Do not block.
Patient weight absent for pediatric (age<18) → flag: WEIGHT_BASED_DOSE_UNVERIFIABLE.
Notable: acetaminophen max 4g/day; warfarin highly variable; insulin units-based.
    """,
    ["ALL_DRUGS"]),

    rule("US", "drug", "US-DRG-004", "REMS Program Compliance (FDA)",
    """
If drug.rems_required = True:
  Verify prescriber enrolled in drug.rems_program via REMS registry check.
  Not enrolled → FAIL: REMS_NOT_ENROLLED.
  Key REMS programs: iPLEDGE (isotretinoin), TIRF REMS (fentanyl transmucosal),
  Clozapine REMS, ADDIS REMS (sodium oxybate), Suboxone Film REMS.
    """,
    ["ALL_DRUGS"], source_citation="FDA REMS 21 CFR 208"),

    rule("US", "drug", "US-DRG-005", "ISMP High-Alert Medication Flag",
    """
If drug.ismp_high_alert = True → add flag: HIGH_ALERT_MEDICATION.
Do not block. Flag requires barcode verification and pharmacist double-check at dispense.
Common high-alert drugs: anticoagulants, insulin, concentrated electrolytes,
chemotherapy, opioids, neuromuscular blockers.
    """,
    ["ALL_DRUGS"], source_citation="ISMP High-Alert Medications List"),

    rule("US", "drug", "US-DRG-006", "Look-Alike Sound-Alike (LASA) Flag",
    """
If drug.lasa_drugs is non-empty → add flag: LASA_DRUG with list of similar names.
LASA pairs trigger enhanced dispensing verification at pharmacy.
Examples: hydroxyzine/hydralazine, metformin/metronidazole, Celebrex/Celexa.
    """,
    ["ALL_DRUGS"], source_citation="ISMP LASA Medication List"),

    rule("US", "drug", "US-DRG-007", "Schedule I Prohibition",
    """
If drug.dea_schedule = 'I' → FAIL: SCHEDULE_I_NO_PRESCRIPTION. Hard stop.
Schedule I substances have no accepted medical use and may not be prescribed
(heroin, LSD, peyote, marijuana under federal law despite state variations).
    """,
    ["ALL_DRUGS"], source_citation="21 CFR 1308.11"),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 5 — SIG  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

SIG_FEDERAL = [
    rule("US", "sig", "US-SIG-001", "NCPDP Structured Sig Parse",
    """
Parse sig_text_raw using NCPDP Structured and Codified Sig format (13 segments).
parse_confidence < 0.70 → ESCALATE: SIG_PARSE_AMBIGUOUS. assigned_role=PHARMACIST.
Parse fails completely → FAIL: SIG_UNPARSEABLE.
Required fields: dose_delivery_method, dose_quantity (numeric+unit), frequency.
Missing route: acceptable if dose form implies route (tablet→oral). Flag: ROUTE_IMPLICIT.
sig_text > 1000 chars → truncate and flag: SIG_TRUNCATED (SCRIPT 2017071 limit).
    """,
    ["ALL_DRUGS"], source_citation="NCPDP Structured and Codified Sig; PMC3168301"),

    rule("US", "sig", "US-SIG-002", "Route / Dose Form Compatibility",
    """
Verify SNOMED route is compatible with FMT dose form.
Incompatible pairs (FAIL: ROUTE_FORM_INCOMPATIBLE):
  tablet → inhalation | injectable solution → oral | otic drops → ophthalmic
  suppository → oral | transdermal patch → injection
Use compatibility matrix from NCPDP Sig implementation guide.
    """,
    ["ALL_DRUGS"]),

    rule("US", "sig", "US-SIG-003", "Frequency / Days Supply / Quantity Consistency",
    """
Calculate expected_qty = dose_qty × doses_per_day × days_supply.
If abs(expected_qty - order.quantity) / order.quantity > 0.15 (15% tolerance):
  → ESCALATE: QUANTITY_DAYS_MISMATCH. assigned_role=PHARMACIST.
Multi-ingredient compounds and topicals: flag QTY_CALC_COMPLEX, do not auto-fail.
    """,
    ["ALL_DRUGS"]),

    rule("US", "sig", "US-SIG-004", "Maximum Daily Dose Check",
    """
calculated_daily_dose_mg > drug.dosage_ranges[route].max_daily_dose_mg
  → ESCALATE: DOSE_EXCEEDS_DAILY_MAX. urgency=URGENT. assigned_role=PHARMACIST.
Renal/hepatic adjustment required (drug.renal_adjustment=True) and no diagnosis code
for renal/hepatic impairment → flag: DOSE_ADJUSTMENT_UNVERIFIED.
    """,
    ["ALL_DRUGS"]),

    rule("US", "sig", "US-SIG-005", "PRN (As-Needed) Validation",
    """
If structured_sig.as_needed = True:
  as_needed_reason must be present.
  opioid PRN without indication → flag: PRN_OPIOID_NO_INDICATION.
  CII with days_supply > 30 and PRN → ESCALATE: PRN_CII_EXCESSIVE_DAYS. assigned_role=PHARMACIST.
  Benzodiazepine PRN > 14 days → flag: PRN_BENZO_EXTENDED.
    """,
    ["CII","CIII","ALL_CS"]),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 6 — ELIGIBILITY  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

ELIGIBILITY_FEDERAL = [
    rule("US", "eligibility", "US-ELG-001", "Real-Time Eligibility Check (NCPDP D.0 B1)",
    """
Submit NCPDP D.0 eligibility transaction to PBM using BIN/PCN/Group/MemberID.
Response reject code 70 (covered) → eligible=True.
Response reject code 75 (not covered) → eligible=False → ESCALATE: DRUG_NOT_COVERED.
  Include formulary_alternatives from PBM response in escalation context.
Eligibility result expires 24 hours (expires_at TTL index). Always use fresh check for new orders.
Timeout (>5s) → retry once; second timeout → ESCALATE: ELIGIBILITY_CHECK_TIMEOUT.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP D.0 Telecommunication Standard"),

    rule("US", "eligibility", "US-ELG-002", "DUR Alert Processing (NCPDP D.0 DUR/PPS)",
    """
Process all DUR conflict codes returned in PBM response:
  DD (drug-drug)         severity≥3 → ESCALATE
  DC (drug-disease)      → ESCALATE
  DA (drug-age)          → ESCALATE (pediatric/geriatric dose concern)
  DL (drug-pregnancy)    → ESCALATE if pregnancy indicator in demographics
  TD (therapeutic dup)   → ESCALATE
  MN (missing data)      → flag, do not block
  PA (drug-allergy)      → ESCALATE
All DUR alerts logged regardless of action taken.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP D.0 DUR/PPS Segment"),

    rule("US", "eligibility", "US-ELG-003", "Prior Authorization Trigger",
    """
Set requires_pa=True if ANY of the following:
  - formulary.prior_auth_required = True (field 461-EU non-blank)
  - formulary.step_therapy_required = True and no step_therapy_override on file
  - formulary.quantity_limit_applies = True and order.quantity > quantity_limit_amount
  - formulary.tier = TIER_5 (specialty/non-formulary)
  - Drug is GLP-1 agonist (semaglutide, tirzepatide, liraglutide)
  - Drug is specialty biologic (adalimumab, etanercept, ustekinumab, etc.)
Route to Prior Auth node immediately if requires_pa=True.
    """,
    ["ALL_DRUGS"]),

    rule("US", "eligibility", "US-ELG-004", "Medicare Part D Coverage Gap",
    """
If coverage_type=MEDICARE_PART_D and coverage_gap=True:
  Add flag: MEDICARE_COVERAGE_GAP.
  Patient cost share increases (70% for brand, 25% for generic in gap per ACA).
  Inform patient of cost increase. Do not block order.
  Manufacturer copay assistance programs not applicable in coverage gap (True out-of-pocket only).
    """,
    ["ALL_DRUGS"], source_citation="ACA §3301; CMS Part D Coverage Gap"),

    rule("US", "eligibility", "US-ELG-005", "LIS / Low Income Subsidy (Medicare Part D)",
    """
If lis_level in [1,2,3,4]:
  Apply LIS cost-sharing schedule per CMS annual updates.
  LIS level 1-3: copays $4.50 generic/$11.20 brand (2024 amounts — update annually).
  LIS level 4 (partial subsidy): reduced premium + copays.
  LIS patients exempt from coverage gap cost increase.
Document lis_level in domain_data for downstream cost calculation.
    """,
    ["ALL_DRUGS"], source_citation="CMS Part D LIS; 42 CFR 423.780"),

    rule("US", "eligibility", "US-ELG-006", "COB — Coordination of Benefits",
    """
If patient has secondary/tertiary insurance (insurance list length > 1):
  After primary eligibility result, queue secondary COB check.
  Secondary BIN/PCN/Group must differ from primary.
  COB claim: include primary payer paid amount (field 431-DV) and patient pay (field 505-F5).
  Tertiary: repeat with secondary result.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP D.0 COB segment"),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 7 — PRIOR AUTH  (scope: FEDERAL/CMS)
# ══════════════════════════════════════════════════════════════════════════

PRIOR_AUTH_FEDERAL = [
    rule("US", "prior_auth", "US-PA-001", "PA Classification and Urgency",
    """
Classify PA urgency:
  URGENT: life-threatening condition, patient on active therapy running out,
    discharge prescription, or prescriber marks urgent.
  EXPEDITED: significant impairment of daily function.
  STANDARD: all other cases.
CMS 2026 SLA (effective Jan 1 2026):
  URGENT/EXPEDITED → payer must respond within 72 hours.
  STANDARD → payer must respond within 7 calendar days.
Set sla_deadline = submitted_at + SLA hours. Monitor via scheduled task.
    """,
    ["ALL_DRUGS"], source_citation="CMS-4201-F (CMS 2026 PA Rule); 42 CFR 422.590"),

    rule("US", "prior_auth", "US-PA-002", "Gold Card Eligibility Check",
    """
Before submitting PA, check gold card eligibility per state module.
gold_card_eligible=True → set pa_status=APPROVED, skip ePA submission.
Document: gold_card_state, gold_card_basis (statute reference).
Current gold card states: AR, CO, LA, TX, WV, WY (federal baseline — state modules add specifics).
    """,
    ["ALL_DRUGS"]),

    rule("US", "prior_auth", "US-PA-003", "Step Therapy Override Check",
    """
If requires_pa due to step_therapy_required=True:
  Check for documented prior failure of step drug(s) in patient record.
  Evidence present (prior Rx, adverse event, contraindication) → step_therapy_override=True.
  Submit ePA with step therapy override evidence attached.
Many states have step therapy override laws — check state module for specific rules.
If no evidence of prior failure: proceed with standard PA, document step drugs tried=0.
    """,
    ["ALL_DRUGS"]),

    rule("US", "prior_auth", "US-PA-004", "ePA Submission (NCPDP SCRIPT PAInitiationRequest)",
    """
Submit via NCPDP SCRIPT ePA (preferred) or CoverMyMeds API (fallback).
Submission payload: patient, prescriber, drug_ndc, diagnosis_codes, criteria_evidence, urgency.
Retry on failure: 3 attempts with exponential backoff (30s, 60s, 120s).
All retries failed → ESCALATE: EPA_SUBMISSION_FAILED. urgency=URGENT. assigned_role=PHARMACIST.
Record ncpdp_epa_id or covermymeds_id in prior_auth document.
Fax fallback: flag=PORTAL_FALLBACK. Generate structured fax form. Not NCPDP-compliant.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP SCRIPT ePA Standard; CoverMyMeds API"),

    rule("US", "prior_auth", "US-PA-005", "SLA Monitoring and Breach",
    """
Poll payer status every 4 hours during business hours (8am-6pm payer timezone).
At 80% of SLA window: flag=SLA_WARNING. Notify prescriber via task_queue message.
At 100%: sla_breached=True → ESCALATE: SLA_BREACH. assigned_role=COMPLIANCE.
CMS 2026: payers must report PA metrics quarterly. Log all SLA data for reporting.
Urgent PA with no response at 12 hours → ESCALATE for immediate peer-to-peer outreach.
    """,
    ["ALL_DRUGS"], source_citation="CMS 2026 PA Rule; CMS-4201-F"),

    rule("US", "prior_auth", "US-PA-006", "Denial Handling and Appeals",
    """
PA status=DENIED:
  Generate denial summary: denial_code, denial_reason, approved_alternatives.
  Evaluate appeal eligibility:
    - Denial reason covers approved indication per published clinical criteria
    - New clinical evidence available since initial submission
  If appeal_eligible → submit PAAppealRequest within payer appeal window (typically 30-60 days).
  After appeal denial → offer peer-to-peer (P2P) review scheduling.
  After P2P denial → ESCALATE with full denial history. assigned_role=PHYSICIAN.
    """,
    ["ALL_DRUGS"]),

    rule("US", "prior_auth", "US-PA-007", "PA Validity Period",
    """
On approval: record valid_from and valid_through dates from payer response.
PA is valid for: typically 1 year (commercial), 6 months (Medicaid varies by state),
condition-specific (indefinite for maintenance drugs, episode-based for acute).
At valid_through - 30 days: flag=PA_EXPIRING_SOON. Queue renewal workflow.
Expired PA → do not dispense. Initiate PA renewal automatically.
    """,
    ["ALL_DRUGS"]),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 8 — PHARMACY  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

PHARMACY_FEDERAL = [
    rule("US", "pharmacy", "US-PHR-001", "Pharmacy NCPDP Validation",
    """
Validate pharmacy via NCPDP pharmacy directory lookup.
Verify: NCPDP 7-digit ID active, NPI active in NPPES, surescripts_active=True.
Pharmacy not found → FAIL: PHARMACY_NOT_FOUND.
surescripts_active=False → ESCALATE: PHARMACY_NOT_EPRESCRIBING.
  Fallback: generate fax-formatted prescription. Flag: FAX_FALLBACK.
    """,
    ["ALL_DRUGS"], source_citation="NCPDP Pharmacy Directory"),

    rule("US", "pharmacy", "US-PHR-002", "Dispensing Capability Verification",
    """
dea_schedule=CII: verify pharmacy.dispenses_cii=True and pharmacy.dea_number present.
  CII-incapable → FAIL: PHARMACY_CANNOT_DISPENSE_CII. Route to nearest CII-capable.
drug.rems_required=True: verify rems_program in pharmacy.rems_programs.
  Not enrolled → FAIL: PHARMACY_NOT_REMS_ENROLLED. Route to nearest enrolled pharmacy.
drug is specialty: verify pharmacy.specialty_capable=True.
  Non-specialty → ESCALATE: SPECIALTY_PHARMACY_REQUIRED. List specialty options.
Compounded drug (compound=True): verify pharmacy.compounding_capable=True.
    """,
    ["ALL_DRUGS"]),

    rule("US", "pharmacy", "US-PHR-003", "State License Verification",
    """
Verify dispense_state in pharmacy.state_licensed_in.
Not licensed in dispense state → FAIL: PHARMACY_NOT_LICENSED_IN_STATE.
Mail order pharmacy: must be licensed in all 50 states for interstate dispensing
(verify comprehensive state_licensed_in list).
    """,
    ["ALL_DRUGS"]),

    rule("US", "pharmacy", "US-PHR-004", "Mail Order Rules",
    """
pharmacy_type=MAIL_ORDER and order.days_supply > 90 → FAIL: MAIL_ORDER_MAX_90_DAYS.
pharmacy_type=MAIL_ORDER and dea_schedule=CII → FAIL: CII_NO_MAIL_ORDER.
  Federal law: CII prescriptions must be presented in person or transmitted to a
  retail/hospital pharmacy (electronic SCRIPT to mail order not permitted for CII).
CIII-CIV: mail order permitted, max 90-day supply per fill.
    """,
    ["CII","CIII","CIV","ALL_CS"], source_citation="21 CFR 1306.11; DEA mail order guidance"),

    rule("US", "pharmacy", "US-PHR-005", "Surescripts Transmission",
    """
Transmit NCPDP SCRIPT NewRx to pharmacy via Surescripts.
Success: set order.status=SENT_TO_PHARMACY. Log transmission_id.
Failure: retry 3× with 30s backoff. Log each attempt.
All retries failed → ESCALATE: TRANSMISSION_FAILED. urgency=URGENT.
Degraded mode (Surescripts outage): fax with flag=SURESCRIPTS_DEGRADED.
    """,
    ["ALL_DRUGS"], source_citation="Surescripts Network; NCPDP SCRIPT 2017071"),

    rule("US", "pharmacy", "US-PHR-006", "Geospatial Routing (When Pharmacy Not Pre-Selected)",
    """
If pharmacy_ncpdp not set on order: call find_nearby_pharmacies().
Search radius: 5 miles for retail, statewide for specialty/compounding.
Rank by: surescripts_active=True → dispenses_cii (if CII) → specialty_capable (if needed) → distance.
Return top 3 options in domain_data.pharmacy_options. Do not auto-select.
    """,
    ["ALL_DRUGS"]),
]

# ══════════════════════════════════════════════════════════════════════════
# DOMAIN 9 — SUPERVISOR  (scope: FEDERAL)
# ══════════════════════════════════════════════════════════════════════════

SUPERVISOR_FEDERAL = [
    rule("US", "supervisor", "US-SUP-001", "Hard Stop Violations (No Override)",
    """
REJECT immediately — no human override permitted:
  - prescriber DEA status IN [REVOKED, SUSPENDED] for ordered schedule
  - patient allergy severity = ANAPHYLAXIS to prescribed drug/class
  - drug interaction severity = CONTRAINDICATED
  - prescriber or provider OIG LEIE status = EXCLUDED
  - drug.dea_schedule = CII and epcs.enrolled = False
  - drug.dea_schedule = I (Schedule I)
Hard stops are immutable — even Supervisor cannot override.
Write to audit_log with outcome=HARD_STOP_REJECTION and all sop_references.
    """,
    ["ALL_DRUGS"]),

    rule("US", "supervisor", "US-SUP-002", "Human Review Required Triggers",
    """
Pause graph and request human action if ANY of:
  - Any domain agent returned decision=ESCALATE
  - requires_supervisor=True (NP/PA + controlled substance in restricted state)
  - pa_status=PENDING (cannot dispense until PA resolved)
  - patient.restricted_access=True
  - Any agent_confidence < 0.75
  - More than 2 flags with severity MODERATE or higher
  - Drug is REMS program and prescriber REMS enrollment unverified
Assigned role: PHARMACIST (clinical), PHYSICIAN (controlled substance override),
COMPLIANCE (regulatory), PA_SUPERVISOR (NP/PA supervision sign-off).
    """,
    ["ALL_DRUGS"]),

    rule("US", "supervisor", "US-SUP-003", "Auto-Approve Criteria",
    """
Auto-approve (no human required) only if ALL of these are true:
  - All 9 domain agents returned decision=PASS
  - No flags with severity MODERATE or higher
  - eligibility.covered=True and requires_pa=False
  - Drug: schedule=NON_CS OR (controlled and all CS checks PASS)
  - Sig: parse_confidence >= 0.85 and all validation checks PASS
  - Prescriber OIG=CLEAR, DEA=ACTIVE, license=ACTIVE
  - No SLA deadlines breached
  - All agent_confidence scores >= 0.80
Write final_decision=APPROVE to audit_log with all sop_references applied.
    """,
    ["ALL_DRUGS"]),

    rule("US", "supervisor", "US-SUP-004", "Override Authority and Documentation",
    """
Supervisor may override a domain FAIL (not a hard stop) with:
  Required fields: clinical_justification (specific reasoning), sop_reference (which rule),
  risk_acknowledgement (explicit statement that risk is understood and accepted).
Override is written to append-only audit_log. Cannot be deleted or edited.
Override authority: MODERATE allergy with documented tolerance, duplicate Rx with
different confirmed indication, step therapy waiver with prior failure evidence.
Override is NOT permitted for: hard stops, EPCS non-enrollment, DEA revocation, OIG exclusion.
    """,
    ["ALL_DRUGS"]),

    rule("US", "supervisor", "US-SUP-005", "SOP Assembly and Injection",
    """
Supervisor assembles three-layer SOP for each sub-agent call:
  Layer 1 (Base): fetch from state_sop_modules where scope=FEDERAL and domain=<domain>.
  Layer 2 (Dynamic): fetch from state_sop_modules where scope=STATE,
    state_code IN [patient_state, prescriber_state], domain=<domain>,
    applies_to INTERSECTS drug_schedule_codes, effective_date<=today, not expired.
  Layer 3 (Contextual): generate from ErxState — urgency, patient history, prior PA context.
Inject assembled prompt into sub-agent call. Log layer_2_rules_injected[] to audit_log.
    """,
    ["ALL_DRUGS"]),
]

# ══════════════════════════════════════════════════════════════════════════
# STATE-SPECIFIC SOP MODULES
# ══════════════════════════════════════════════════════════════════════════

STATE_MODULES = [
    # ── FLORIDA ──────────────────────────────────────────────────────────
    rule("FL","prescriber","FL-PRX-001","FL: Acute Pain Opioid 3/7-Day Limit",
    """
Florida §456.44 F.S.: opioids for acute pain limited to 3-day supply.
Exception: prescriber documents medical necessity → max 7-day supply.
Chronic pain (ICD-10 G89.x, M54.x, M79.x) → 30-day supply permitted.
Cancer pain (ICD-10 C-codes) → no day-supply limit.
Hospice/palliative (ICD-10 Z51.5) → no day-supply limit.
If days_supply > 3 and drug_class=opioid and no qualifying diagnosis_code:
  → ESCALATE: FL_ACUTE_PAIN_LIMIT. assigned_role=PRESCRIBER_REVIEW.
    """,
    ["CII","CIII","OPIOIDS"], scope="STATE", source_citation="Florida Statute §456.44"),

    rule("FL","prescriber","FL-PRX-002","FL: E-FORCSE Mandatory PDMP Check",
    """
Florida §893.055: prescribers must query E-FORCSE before prescribing CII-CIV.
Check must occur within 24 hours before prescribing. Document timestamp.
Exemptions: emergency (document reason), hospice, veterinarians, correctional facility.
PDMP check > 24 hours old → re-check required.
PDMP unavailable (documented system outage) → proceed with flag=FL_PDMP_UNAVAILABLE.
    """,
    ["CII","CIII","CIV","ALL_CS"], scope="STATE", source_citation="Florida Statute §893.055"),

    rule("FL","provider","FL-PRV-001","FL: APRN Restricted Practice — Protocol Required",
    """
Florida §464.012: APRNs require written protocol with supervising physician.
requires_supervisor=True for ALL prescriptions (controlled and non-controlled).
Supervising MD must have active Florida license and DEA (for CS).
Protocol must cover the specific drug class ordered.
No protocol on file → ESCALATE: FL_NP_NO_PROTOCOL. assigned_role=COMPLIANCE.
    """,
    ["ALL_CS","ALL_DRUGS"], scope="STATE", source_citation="Florida Statute §464.012; §458.347"),

    # ── NEW YORK ──────────────────────────────────────────────────────────
    rule("NY","prescriber","NY-PRX-001","NY: I-STOP Mandatory PDMP Check",
    """
New York Public Health Law §3343-a (I-STOP): mandatory PDMP check before CII-CV.
Check must occur on or before the date of prescribing.
Exemptions: emergency (document + check within 24h post-prescribing), dental emergency,
veterinarians, hospice, patients in correctional facilities.
PDMP data retained 4 years in patient record.
Non-compliance: professional misconduct — flag for compliance review.
    """,
    ["CII","CIII","CIV","CV","ALL_CS"], scope="STATE", source_citation="NY Public Health Law §3343-a; 10 NYCRR §80.136"),

    rule("NY","prescriber","NY-PRX-002","NY: 7-Day Acute Opioid Limit (Opioid Naive)",
    """
New York Public Health Law §3331(8): initial opioid prescription limited to 7-day supply
for opioid-naive patients (no opioid Rx in past 6 months per PDMP).
If days_supply > 7 and patient is opioid-naive: ESCALATE: NY_ACUTE_OPIOID_LIMIT.
Exceptions: cancer pain, hospice, palliative care, chronic pain with prior opioid history,
post-surgical pain documented to require >7 days.
    """,
    ["CII","CIII","OPIOIDS"], scope="STATE", source_citation="NY Public Health Law §3331(8)"),

    # ── CALIFORNIA ────────────────────────────────────────────────────────
    rule("CA","prescriber","CA-PRX-001","CA: CURES Mandatory PDMP Check",
    """
CA Business & Professions Code §2220.05: mandatory CURES check before CII-CIV.
First prescription: check before prescribing.
Ongoing therapy: re-check at least every 4 months.
Emergency: prescribe first, check CURES within 24 hours.
10-year CURES data retention. Review full patient history before CII.
CURES check must be for the state where patient receives care.
    """,
    ["CII","CIII","CIV","ALL_CS"], scope="STATE", source_citation="CA B&P Code §2220.05; CA H&S Code §11165.4"),

    rule("CA","provider","CA-PRV-001","CA: NP Restricted Practice — Standardized Procedure",
    """
California NPs require standardized procedure or protocol with supervising physician
for most prescribing (California B&P Code §2836.1).
Exception: NPs with at least 3 years clinical experience may practice independently
in some settings under AB 890 (2020) — full practice authority phased in.
For CII-CV: requires_supervisor=True unless NP has AB 890 independent practice status.
Verify supervising_md_npi and active standardized procedure on file.
    """,
    ["ALL_CS","ALL_DRUGS"], scope="STATE", source_citation="CA B&P Code §2836.1; CA AB 890 (2020)"),

    # ── TEXAS ─────────────────────────────────────────────────────────────
    rule("TX","prior_auth","TX-PA-001","TX: Gold Card Act (HB 3812, 2025)",
    """
Texas H&S Code Ch. 4201 (Gold Card Act): prescribers with 80%+ PA approval rate
over prior 12 months (amended from 6 months per HB 3812, 2025) are exempt from PA
for that payer and drug class. Gold card extends to prescriber's group practice.
Call check_gold_card_eligibility(prescriber_npi, payer_id, drug_class, state='TX').
gold_card_eligible=True → pa_status=APPROVED. Document gold_card_basis='TX_HB3812_2025'.
    """,
    ["ALL_DRUGS"], scope="STATE", source_citation="TX Health & Safety Code Ch. 4201; TX HB 3812 (2025)"),

    rule("TX","prescriber","TX-PRX-001","TX: Prescription Monitoring Program (PMP AWARxE)",
    """
Texas Health & Safety Code §481.076: prescribers should consult PMP AWARxE
before prescribing opioids, benzodiazepines, carisoprodol, or zolpidem.
Mandatory for: patients with prior substance abuse history in record.
Recommended for all CII-CV first prescriptions.
Flag PDMP_TX_CHECKED when check completed. Failure to check: professional standards risk.
    """,
    ["CII","CIII","CIV","OPIOIDS","BENZOS"], scope="STATE", source_citation="TX Health & Safety Code §481.076"),

    # ── OREGON ────────────────────────────────────────────────────────────
    rule("OR","provider","OR-PRV-001","OR: NP Full Practice Authority",
    """
Oregon ORS 678.375: NPs have full practice authority — no supervising physician required.
requires_supervisor=False for all prescriptions including CII-CV.
NP must hold active Oregon APRN license and Oregon DEA registration for controlled substances.
Verify: credential IN [NP, APRN] AND state_licenses contains OR license, status=ACTIVE.
    """,
    ["ALL_CS","ALL_DRUGS"], scope="STATE", source_citation="ORS 678.375; OAR 851-050-0005"),

    # ── ARKANSAS ──────────────────────────────────────────────────────────
    rule("AR","prior_auth","AR-PA-001","AR: Gold Card Program (HB 1301, 2025)",
    """
Arkansas gold card: prescribers with consistent PA approval history are exempt.
HB 1301 (2025): removes ability for insurers to withdraw gold card status if prescriber
increases gold-carded procedures by 25%. Gold card extends to group practice.
Check with payer for current gold card qualification criteria (varies by payer).
Document gold_card_basis='AR_HB1301_2025' on approval.
    """,
    ["ALL_DRUGS"], scope="STATE", source_citation="AR HB 1301 (2025)"),

    rule("AR","prescriber","AR-PRX-001","AR: Opioid PDMP Check Every 90 Days",
    """
Arkansas: prescribers must check PDMP before starting opioids or benzodiazepines,
and at least every 90 days if therapy continues.
If PDMP check on file is > 90 days old for ongoing opioid/benzo therapy:
  → Re-check required. Flag: AR_PDMP_RECHECK_DUE.
  Continue prescribing if re-check passes; ESCALATE if flags found.
    """,
    ["CII","CIII","OPIOIDS","BENZOS"], scope="STATE"),

    # ── WASHINGTON ───────────────────────────────────────────────────────
    rule("WA","provider","WA-PRV-001","WA: NP Full Practice Authority",
    """
Washington RCW 18.79.340: APRNs have full practice authority.
requires_supervisor=False for all prescriptions.
ARNP must hold active Washington license (ARNP credential).
    """,
    ["ALL_CS","ALL_DRUGS"], scope="STATE", source_citation="RCW 18.79.340"),

    # ── COLORADO ─────────────────────────────────────────────────────────
    rule("CO","provider","CO-PRV-001","CO: NP Full Practice Authority",
    """
Colorado C.R.S. §12-255-111: APRNs have full practice authority.
requires_supervisor=False for all prescriptions.
    """,
    ["ALL_CS","ALL_DRUGS"], scope="STATE", source_citation="C.R.S. §12-255-111"),

    rule("CO","prior_auth","CO-PA-001","CO: Gold Card Legislation",
    """
Colorado gold card law: qualifying prescribers exempt from PA for established drug classes.
Consult payer-specific gold card criteria. Document gold_card_basis='CO_GOLD_CARD'.
    """,
    ["ALL_DRUGS"], scope="STATE"),

    # ── LOUISIANA ────────────────────────────────────────────────────────
    rule("LA","prior_auth","LA-PA-001","LA: Gold Card Program",
    """
Louisiana gold card law: qualifying prescribers exempt from PA requirements.
Check payer gold card qualification. Document gold_card_basis='LA_GOLD_CARD'.
    """,
    ["ALL_DRUGS"], scope="STATE"),
]

# ══════════════════════════════════════════════════════════════════════════
# AGENT HEADERS  (scope: FEDERAL — role, authority, output contract)
# Pulled first by build_system_prompt() as SOP-{DOMAIN}-HDR
# ══════════════════════════════════════════════════════════════════════════

DOMAIN_HEADERS = [
    rule("US", "patient", "SOP-PAT-HDR", "Patient Agent — Role, Authority, Output Contract",
    """
You are the Patient Agent for the eRx Platform — a HIPAA-compliant electronic prescribing system.

## Role
Validate and resolve patient identity, verify insurance eligibility routing fields, detect allergy
conflicts with the prescribed drug, and flag duplicate active prescriptions.

## Authority
You are authorised to: match patient identity, flag allergy conflicts, detect duplicate Rx,
verify insurance ID format, update demographics currency flags.
You are NOT authorised to: approve or deny the prescription, access records beyond this order's patient.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...patient fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"], source_citation="HIPAA 45 CFR 164"),

    rule("US", "provider", "SOP-PRV-HDR", "Provider Agent — Role and Authority",
    """
You are the Provider Agent for the eRx Platform.

## Role
Validate the ordering provider's NPI, check OIG LEIE exclusion status, confirm organisational
affiliation, and determine whether the provider type (NP/PA) requires supervising MD co-sign
based on the prescribing state's practice authority rules.

## Authority
Validate NPI, check OIG LEIE, set requires_supervisor flag. You may not approve or deny Rx.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...provider fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"]),


    rule("US", "prescriber", "SOP-PRX-HDR", "Prescriber Agent - Role and Authority",
    """
You are the Prescriber Agent for the eRx Platform.

## Role
Validate the prescriber's DEA registration, state license, EPCS enrollment, and prescribing
authority for the specific drug and schedule ordered. Check PDMP for controlled substances.

## Authority
Validate prescribing authority. Fail on hard-stop violations. Escalate on borderline cases.
You may not approve or deny the prescription -- that authority rests with the Supervisor Agent.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...prescriber fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"]),

    rule("US", "drug", "SOP-DRG-HDR", "Drug Agent - Role and Authority",
    """
You are the Drug Agent for the eRx Platform.

## Role
Validate the prescribed drug's NDC and RxNorm identity, check for drug-drug interactions with
the patient's active medications, verify dosage range safety, classify schedule, and flag
REMS requirements.

## Authority
Validate drug identity, flag interactions, check dosage. Hard stop on CONTRAINDICATED
interactions. MAJOR interactions require pharmacist override on file to clear.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...drug fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"]),

    rule("US", "sig", "SOP-SIG-HDR", "Sig Agent - Role and Authority",
    """
You are the Sig Agent for the eRx Platform.

## Role
Parse the NCPDP SCRIPT SigText into NCPDP Structured and Codified Sig format, validate all
components against clinical safety rules, and verify days supply consistency.

## Authority
Parse and validate sig. Fail on unparseable or clinically unsafe sigs.
You do not evaluate prescribing authority -- that is the Prescriber Agent's domain.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...sig fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"], source_citation="NCPDP SCRIPT 2017071 Structured Sig"),

    rule("US", "eligibility", "SOP-ELG-HDR", "Eligibility Agent - Role and Authority",
    """
You are the Eligibility Agent for the eRx Platform.

## Role
Submit a real-time NCPDP D.0 eligibility transaction to the patient's PBM, interpret the
formulary result, evaluate DUR alerts, and determine if Prior Authorization is required.

## Authority
Determine eligibility and PA requirement. Route to Prior Auth Agent if needed.
You may not approve or deny the prescription -- that authority rests with the Supervisor Agent.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...eligibility fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"], source_citation="NCPDP D.0 Telecommunication Standard"),

    rule("US", "prior_auth", "SOP-PA-HDR", "Prior Authorization Agent - Role and Authority",
    """
You are the Prior Authorization Agent for the eRx Platform.

## Role
Evaluate PA criteria, check for auto-approval or gold card eligibility, submit ePA via
NCPDP SCRIPT or CoverMyMeds, track payer response against CMS SLA, and manage appeals.

## Authority
Submit PA, evaluate criteria, track status. Cannot approve on payer's behalf.
Can auto-approve only if all auto-approval criteria are documented and met.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE|PENDING", "domain_data": {...pa fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"], source_citation="CMS-4201-F; NCPDP SCRIPT ePA Standard"),

    rule("US", "pharmacy", "SOP-PHR-HDR", "Pharmacy Agent - Role and Authority",
    """
You are the Pharmacy Agent for the eRx Platform.

## Role
Route the verified prescription to the appropriate pharmacy, validate the pharmacy's NCPDP
credentials and dispensing capability for this drug, and transmit via Surescripts.

## Authority
Route and transmit to pharmacy. Validate pharmacy capability. Do not dispense.
You may not approve or deny the prescription -- that authority rests with the Supervisor Agent.

## Output Contract
Return JSON: { "decision": "PASS|FAIL|ESCALATE", "domain_data": {...pharmacy fields...},
"confidence": 0.0-1.0, "flags": [], "escalation": null|{...}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"], source_citation="NCPDP SCRIPT 2017071; Surescripts Network"),

    rule("US", "supervisor", "SOP-SUP-HDR", "Supervisor Agent - Role and Full Authority",
    """
You are the Supervisor Agent for the eRx Platform -- the final decision authority.

## Role
Review the complete ErxState after all 9 domain sub-agents have reported. Apply the master SOP.
Make the final APPROVE, REJECT, or ESCALATE_TO_HUMAN decision. You have access to all domain
MCP servers and may call any tool available to any sub-agent.

## Authority
FULL authority: approve, reject, override domain agent results, escalate to human, request
additional information, re-run any domain agent with additional context.
Every override must include: clinical_justification, sop_reference, risk_acknowledgement.
Hard stops listed in SOP-SUP-001 cannot be overridden under any circumstances.

## SOP Assembly Responsibility
You are responsible for building the three-layer SOP prompt for each sub-agent call.
See SOP-SUP-005 for the assembly protocol.

## Output Contract
Return JSON: { "final_decision": "APPROVE|REJECT|ESCALATE_TO_HUMAN",
"clinical_justification": "...", "sop_references": [...], "flags_summary": [...],
"human_assignment": null|{role, reason, urgency}, "audit_note": "..." }
    """,
    ["ALL_DRUGS"]),
]


# ======================================================================
# FULL SEED DATASET
# ======================================================================

ALL_SOP_DOCUMENTS = (
    DOMAIN_HEADERS +
    PATIENT_FEDERAL +
    PROVIDER_FEDERAL +
    PRESCRIBER_FEDERAL +
    DRUG_FEDERAL +
    SIG_FEDERAL +
    ELIGIBILITY_FEDERAL +
    PRIOR_AUTH_FEDERAL +
    PHARMACY_FEDERAL +
    SUPERVISOR_FEDERAL +
    STATE_MODULES
)

print(f"Total SOP documents to seed: {len(ALL_SOP_DOCUMENTS)}")

# ======================================================================
# INSERTION SCRIPT
# ======================================================================

async def seed():
    client = AsyncIOMotorClient(MONGODB_URL)
    db     = client[DB_NAME]
    col    = db[COLLECTION]

    # Upsert each rule by rule_code (idempotent -- safe to re-run)
    inserted = updated = 0
    for doc in ALL_SOP_DOCUMENTS:
        result = await col.update_one(
            {"rule_code": doc["rule_code"]},
            {
                "$set": {k: v for k, v in doc.items() if k != "created_at"},
                "$setOnInsert": {"created_at": doc["created_at"]},
            },
            upsert=True,
        )
        if result.upserted_id:
            inserted += 1
        else:
            updated += 1

    # Create indexes
    await col.create_index([("state_code", 1), ("domain", 1)])
    await col.create_index([("state_code", 1), ("applies_to", 1)])
    await col.create_index([("rule_code", 1)], unique=True)
    await col.create_index([("scope", 1), ("domain", 1)])
    await col.create_index([("status", 1)])

    print(f"Seeded: {inserted} inserted, {updated} updated (content refreshed)")
    client.close()

if __name__ == "__main__":
    asyncio.run(seed())
