"""
eRx Platform — Canonical Domain Schemas
NCPDP SCRIPT 2017071 / DEA 21 CFR 1311 / CMS Part D / HIPAA-aligned
Beanie ODM (Motor + Pydantic v2) — ready for Codex test data generation

Domain schemas:
  Patient | Provider | Prescriber | Order | Drug | Sig | Pharmacy | Eligibility | PriorAuth
"""

from __future__ import annotations
from beanie import Document, Indexed
from pydantic import BaseModel, Field, field_validator
from datetime import datetime, date
from enum import Enum
from typing import Annotated
import re


# ══════════════════════════════════════════════════════════════════════════
# SHARED ENUMERATIONS  (industry-standard code sets)
# ══════════════════════════════════════════════════════════════════════════

class Gender(str, Enum):
    MALE        = "M"
    FEMALE      = "F"
    OTHER       = "O"
    UNKNOWN     = "U"

class DEASchedule(str, Enum):
    """DEA Controlled Substance Schedules — 21 CFR Part 1308"""
    CII    = "CII"    # High abuse potential, severe dependence (opioids, stimulants)
    CIII   = "CIII"   # Less abuse potential than CII (buprenorphine, anabolic steroids)
    CIV    = "CIV"    # Lower abuse potential (benzodiazepines, tramadol)
    CV     = "CV"     # Lowest abuse potential (cough preps with <200mg codeine/100ml)
    NON_CS = "NON_CS" # Non-controlled substance

class AllergySeverity(str, Enum):
    """NCPDP DUR Conflict Codes"""
    MILD         = "1"  # Mild reaction
    MODERATE     = "2"  # Moderate — pharmacist review required
    SEVERE       = "3"  # Severe — FAIL order
    ANAPHYLAXIS  = "4"  # Anaphylaxis — hard stop, never dispense

class AllergyReactionType(str, Enum):
    ALLERGY       = "AL"
    INTOLERANCE   = "IN"
    ADVERSE       = "AE"
    CROSS_REACT   = "CR"

class NPPracticeAuthority(str, Enum):
    """NP Prescribing Authority — AANP Categories (2026)"""
    FULL        = "FULL"       # Full practice authority — no MD required
    REDUCED     = "REDUCED"    # Collaborative agreement required
    RESTRICTED  = "RESTRICTED" # Physician supervision required

class OrderStatus(str, Enum):
    RECEIVED      = "RECEIVED"
    VALIDATING    = "VALIDATING"
    PENDING_PA    = "PENDING_PA"
    PA_APPROVED   = "PA_APPROVED"
    PA_DENIED     = "PA_DENIED"
    PENDING_HUMAN = "PENDING_HUMAN"
    APPROVED      = "APPROVED"
    SENT_TO_PHR   = "SENT_TO_PHARMACY"
    DISPENSED     = "DISPENSED"
    CANCELLED     = "CANCELLED"
    REJECTED      = "REJECTED"

class FormularyTier(str, Enum):
    """Standard 5-tier PBM formulary structure"""
    TIER_1 = "1"  # Generic ($0–$15 typical copay)
    TIER_2 = "2"  # Preferred Brand ($25–$50)
    TIER_3 = "3"  # Non-Preferred Brand ($50–$100)
    TIER_4 = "4"  # Specialty ($100–$300+)
    TIER_5 = "5"  # Select Specialty / Non-Formulary

class PAStatus(str, Enum):
    PENDING    = "PENDING"
    APPROVED   = "APPROVED"
    DENIED     = "DENIED"
    APPEALING  = "APPEALING"
    CANCELLED  = "CANCELLED"
    EXPIRED    = "EXPIRED"

class PAUrgency(str, Enum):
    STANDARD   = "STANDARD"   # 7 calendar day SLA (CMS 2026 rule)
    EXPEDITED  = "EXPEDITED"  # 72 hour SLA (CMS 2026 rule)
    URGENT     = "URGENT"     # Life-threatening — same day

class NCPDPTransactionType(str, Enum):
    """NCPDP SCRIPT 2017071 Message Types"""
    NEW_RX              = "NewRx"
    REFILL_REQUEST      = "RxRenewalRequest"
    REFILL_RESPONSE     = "RxRenewalResponse"
    CHANGE_REQUEST      = "RxChangeRequest"
    CHANGE_RESPONSE     = "RxChangeResponse"
    CANCEL_RX           = "CancelRx"
    CANCEL_RESPONSE     = "CancelRxResponse"
    FILL_INDICATOR      = "RxFillIndicator"
    TRANSFER_REQUEST    = "RxTransferRequest"
    EPA_REQUEST         = "PAInitiationRequest"
    EPA_RESPONSE        = "PAInitiationResponse"
    EPA_APPEAL          = "PAAppealRequest"


# ══════════════════════════════════════════════════════════════════════════
# 1. PATIENT DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class PatientName(BaseModel):
    last:   str = Field(..., min_length=1, max_length=35,  description="NCPDP: PatientLastName")
    first:  str = Field(..., min_length=1, max_length=35,  description="NCPDP: PatientFirstName")
    middle: str | None = Field(None, max_length=35,        description="NCPDP: PatientMiddleName")
    prefix: str | None = Field(None, max_length=10)
    suffix: str | None = Field(None, max_length=10)

class PatientAddress(BaseModel):
    """NCPDP PatientAddress segment"""
    line1:   str        = Field(..., max_length=30, description="Street address line 1")
    line2:   str | None = Field(None, max_length=20)
    city:    str        = Field(..., max_length=20)
    state:   str        = Field(..., min_length=2, max_length=2, description="USPS 2-char state code")
    zip:     str        = Field(..., pattern=r"^\d{5}(-\d{4})?$")
    country: str        = Field(default="US", max_length=3)

class PatientInsurance(BaseModel):
    """NCPDP D.0 eligibility / claim routing fields"""
    payer_id:      str        = Field(..., max_length=10,  description="NCPDP payer ID")
    payer_name:    str        = Field(..., max_length=50)
    bin:           str        = Field(..., pattern=r"^\d{6}$", description="NCPDP BIN — 6-digit routing")
    pcn:           str | None = Field(None, max_length=10, description="Processor Control Number — secondary routing")
    group_id:      str | None = Field(None, max_length=15, description="Plan group identifier")
    member_id:     str        = Field(..., max_length=20,  description="Member/Cardholder ID")
    person_code:   str        = Field(default="01", max_length=3, description="01=cardholder, 02+=dependent")
    relationship:  str        = Field(default="1", description="01=self, 02=spouse, 03=child, 04=other")
    coverage_type: str        = Field(default="P", description="P=Primary, S=Secondary, T=Tertiary")
    effective_date: date | None = None
    termination_date: date | None = None

class KnownAllergy(BaseModel):
    """NCPDP SCRIPT MedicationAllergyDetail"""
    allergen_name:   str              = Field(..., max_length=70)
    allergen_ndc:    str | None       = Field(None, pattern=r"^\d{11}$")
    allergen_rxcui:  str | None       = None
    allergen_class:  str | None       = None  # drug class (e.g., "penicillins")
    reaction_type:   AllergyReactionType = AllergyReactionType.ALLERGY
    severity:        AllergySeverity  = Field(..., description="DUR severity code")
    reaction_desc:   str | None       = None
    onset_date:      date | None      = None
    reported_by:     str | None       = None  # patient | provider | lab

class ActiveMedication(BaseModel):
    """Current medication — used for interaction checks and duplicate Rx detection"""
    drug_name:    str
    ndc:          str | None = Field(None, pattern=r"^\d{11}$")
    rxcui:        str | None = None
    dose:         str | None = None
    sig_text:     str | None = None
    prescriber_npi: str | None = None
    start_date:   date | None = None
    days_supply:  int | None = None

class Patient(Document):
    """
    Patient domain canonical schema.
    PHI fields (ssn_encrypted, dob) are Fernet-encrypted before write.
    NCPDP SCRIPT 2017071: Patient segment fields.
    """
    # ── Identity ───────────────────────────────────────────────────────
    mbi:           Indexed(str, unique=True) | None = Field(None, pattern=r"^[1-9][AC-HJ-NP-RT-Y][AC-HJ-NP-RT-Y0-9]\d[AC-HJ-NP-RT-Y][AC-HJ-NP-RT-Y0-9]\d[AC-HJ-NP-RT-Y][AC-HJ-NP-RT-Y0-9]{2}\d$",
                     description="Medicare Beneficiary Identifier — 11-char alphanumeric (CMS format)")
    ssn_encrypted: str | None = Field(None, description="Fernet-encrypted SSN — never stored plaintext")
    name:          PatientName
    dob:           str         = Field(..., description="Fernet-encrypted ISO date string YYYY-MM-DD")
    gender:        Gender      = Gender.UNKNOWN
    language:      str         = Field(default="en", max_length=5, description="BCP-47 language code")

    # ── Contact ────────────────────────────────────────────────────────
    address:        PatientAddress
    phone_home:     str | None = Field(None, pattern=r"^\d{10}$")
    phone_cell:     str | None = Field(None, pattern=r"^\d{10}$")
    email:          str | None = None

    # ── Insurance ──────────────────────────────────────────────────────
    insurance:      list[PatientInsurance] = Field(default_factory=list,
                      description="Ordered Primary, Secondary, Tertiary")

    # ── Clinical ───────────────────────────────────────────────────────
    allergies:           list[KnownAllergy]    = Field(default_factory=list)
    active_medications:  list[ActiveMedication] = Field(default_factory=list)
    restricted_access:   bool = Field(default=False,
                           description="VIP/sensitive condition flag — limits data exposure")
    minor:               bool = Field(default=False,
                           description="Age < 18 — triggers parental consent rules (state-specific)")

    # ── State context (for dynamic SOP injection) ──────────────────────
    state_of_residence: str = Field(..., min_length=2, max_length=2,
                              description="Drives state-specific SOP module injection")

    # ── Audit ──────────────────────────────────────────────────────────
    created_at:   datetime = Field(default_factory=datetime.utcnow)
    updated_at:   datetime = Field(default_factory=datetime.utcnow)
    source_system: str     = Field(default="erx-platform")

    class Settings:
        name = "patients"
        indexes = [
            [("mbi", 1)],
            [("name.last", 1), ("dob", 1)],
            [("insurance.member_id", 1), ("insurance.payer_id", 1)],
            [("state_of_residence", 1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# 2. PROVIDER DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class NPIType(str, Enum):
    TYPE_1 = "1"  # Individual (person)
    TYPE_2 = "2"  # Organization (group practice, hospital, pharmacy)

class OIGStatus(str, Enum):
    CLEAR    = "CLEAR"
    EXCLUDED = "EXCLUDED"
    PENDING  = "PENDING"

class ProviderAddress(BaseModel):
    line1:        str
    line2:        str | None = None
    city:         str
    state:        str  = Field(..., min_length=2, max_length=2)
    zip:          str  = Field(..., pattern=r"^\d{5}(-\d{4})?$")
    country:      str  = Field(default="US")
    phone:        str | None = Field(None, pattern=r"^\d{10}$")
    fax:          str | None = Field(None, pattern=r"^\d{10}$")
    address_type: str = Field(default="practice", description="practice | mailing | home")

class ProviderAffiliation(BaseModel):
    """Affiliation between individual NPI (Type 1) and org NPI (Type 2)"""
    org_npi:      str  = Field(..., pattern=r"^\d{10}$")
    org_name:     str
    org_tax_id:   str | None = None
    role:         str = Field(default="member", description="member | owner | employee | contractor")
    active:       bool = True
    effective_date: date | None = None

class Provider(Document):
    """
    Provider domain canonical schema.
    NPI-2 = Organizations. NPI-1 = Individuals (who may also be Prescribers).
    NPPES registry fields + OIG LEIE status.
    """
    npi:           Indexed(str, unique=True) = Field(..., pattern=r"^\d{10}$",
                     description="NPI — 10-digit NPPES identifier (Luhn-valid)")
    npi_type:      NPIType
    taxonomy_code: str        = Field(..., max_length=10,
                     description="NUCC taxonomy — e.g. 207Q00000X (Family Medicine)")
    taxonomy_desc: str | None = None

    # ── Individual fields (NPI Type 1) ─────────────────────────────────
    name:          PatientName | None = None  # reuse name model for individuals
    credential:    str | None = Field(None, max_length=20, description="MD, DO, NP, PA, RPh, etc.")
    np_authority:  NPPracticeAuthority | None = Field(None,
                     description="NP practice authority level — populated for NPs only")
    supervising_md_npi: str | None = Field(None, pattern=r"^\d{10}$",
                          description="Required for NPs in restricted/reduced practice states")

    # ── Organization fields (NPI Type 2) ───────────────────────────────
    org_name:      str | None = None
    org_ein:       str | None = Field(None, pattern=r"^\d{2}-\d{7}$", description="Employer ID Number")

    # ── Contact / Location ─────────────────────────────────────────────
    addresses:     list[ProviderAddress] = Field(default_factory=list)
    affiliations:  list[ProviderAffiliation] = Field(default_factory=list)

    # ── Compliance ────────────────────────────────────────────────────
    oig_status:         OIGStatus = Field(default=OIGStatus.CLEAR,
                           description="OIG LEIE exclusion check result")
    oig_checked_at:     datetime | None = None
    oig_check_expires:  datetime | None = None  # TTL: 24h cache

    # ── State context ─────────────────────────────────────────────────
    practice_states:    list[str] = Field(default_factory=list,
                          description="States where provider actively practices")

    created_at:   datetime = Field(default_factory=datetime.utcnow)
    updated_at:   datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "providers"
        indexes = [
            [("npi", 1)],
            [("taxonomy_code", 1)],
            [("oig_status", 1)],
            [("practice_states", 1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# 3. PRESCRIBER DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class DEARegistration(BaseModel):
    """DEA registration record — 21 CFR Part 1301"""
    dea_number:     str  = Field(..., pattern=r"^[ABCDEFGHJKMPRSTUXabcdefghjkmprstu][A-Za-z]\d{7}$",
                      description="DEA# format: [A-U][A-Z][0-9]{7} with Luhn-style check digit")
    schedules:      list[DEASchedule] = Field(..., description="Authorized schedule(s) for this registration")
    state:          str  = Field(..., min_length=2, max_length=2, description="State of registration")
    expiration:     date = Field(..., description="DEA registration expiration date")
    status:         str  = Field(default="ACTIVE", description="ACTIVE | EXPIRED | SUSPENDED | REVOKED")
    registered_name: str
    registered_address: ProviderAddress

class StateLicense(BaseModel):
    """State Controlled Substance / Medical License"""
    state:          str  = Field(..., min_length=2, max_length=2)
    license_number: str  = Field(..., max_length=20)
    license_type:   str  = Field(..., description="MD | DO | NP | PA | RPh | DDS | DVM | etc.")
    status:         str  = Field(default="ACTIVE")
    expiration:     date
    cs_authority:   bool = Field(default=True, description="Controlled substance prescribing authority")
    schedules:      list[DEASchedule] = Field(default_factory=list,
                      description="State-specific schedule authority (some states restrict CII)")

class EPCSEnrollment(BaseModel):
    """Electronic Prescribing for Controlled Substances — 21 CFR 1311"""
    enrolled:            bool = False
    enrollment_date:     date | None = None
    identity_proofed:    bool = Field(default=False,
                           description="NIST SP 800-63 AL3 identity proofing completed")
    two_factor_verified: bool = Field(default=False,
                           description="DEA-compliant 2FA: know + have + (optional) are")
    credential_provider: str | None = Field(None,
                           description="CSP/CA that issued EPCS credential (e.g., DrFirst, Surescripts)")
    last_verified:       datetime | None = None

class PDMPRecord(BaseModel):
    """PDMP check record — result cached per prescriber+state"""
    state:           str
    checked_at:      datetime
    result:          str    = Field(..., description="CLEAR | FLAGS_FOUND | CHECK_REQUIRED | ERROR")
    flags:           list[str] = Field(default_factory=list)
    expires_at:      datetime  # state-specific cache TTL

class Prescriber(Document):
    """
    Prescriber domain canonical schema.
    Extends Provider — a Prescriber IS a Provider (NPI-1) with DEA/license/EPCS.
    DEA 21 CFR 1301/1311, NCPDP SCRIPT Prescriber segment fields.
    """
    # ── NPI (links to Provider record) ─────────────────────────────────
    npi:            Indexed(str, unique=True) = Field(..., pattern=r"^\d{10}$")
    taxonomy_code:  str = Field(..., max_length=10, description="NUCC taxonomy")
    credential:     str = Field(..., max_length=20, description="MD | DO | NP | PA | DDS | DVM")
    name:           PatientName
    practice_name:  str | None = None
    address:        ProviderAddress

    # ── DEA ────────────────────────────────────────────────────────────
    dea_registrations: list[DEARegistration] = Field(default_factory=list,
                         description="One DEA registration per state typically")

    # ── State Licenses ─────────────────────────────────────────────────
    state_licenses:    list[StateLicense] = Field(default_factory=list)

    # ── EPCS ───────────────────────────────────────────────────────────
    epcs:              EPCSEnrollment = Field(default_factory=EPCSEnrollment)

    # ── PDMP ───────────────────────────────────────────────────────────
    pdmp_records:      list[PDMPRecord] = Field(default_factory=list,
                         description="Cached PDMP check results per state — TTL varies by state")

    # ── NP/PA Supervision ──────────────────────────────────────────────
    supervising_md_npi: str | None = Field(None, pattern=r"^\d{10}$",
                          description="MD supervisor NPI — required for PA/NP in restricted states")
    collaborative_agreement_state: str | None = Field(None,
                                     description="State of collaborative agreement (reduced practice states)")

    # ── Compliance ────────────────────────────────────────────────────
    oig_status:    str      = Field(default="CLEAR")
    oig_checked_at: datetime | None = None

    created_at:    datetime = Field(default_factory=datetime.utcnow)
    updated_at:    datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "prescribers"
        indexes = [
            [("npi", 1)],
            [("dea_registrations.dea_number", 1)],
            [("dea_registrations.state", 1), ("dea_registrations.status", 1)],
            [("state_licenses.state", 1), ("state_licenses.status", 1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# 4. DRUG DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class DrugInteraction(BaseModel):
    """Drug-drug interaction record — loaded from interaction database"""
    interacting_rxcui:   str
    interacting_name:    str
    severity:            str  = Field(..., description="MAJOR | MODERATE | MINOR | CONTRAINDICATED")
    mechanism:           str | None = None
    clinical_effect:     str | None = None
    management:          str | None = None
    documentation_level: str | None = Field(None, description="EXCELLENT | GOOD | FAIR | POOR")

class DosageRange(BaseModel):
    """Safe dosage range for a drug — source: clinical database"""
    route:             str
    min_dose_mg:       float | None = None
    max_dose_mg:       float | None = None
    max_daily_dose_mg: float | None = None
    pediatric_max_mg_per_kg: float | None = None
    renal_adjustment:  bool = False
    hepatic_adjustment: bool = False

class Drug(Document):
    """
    Drug domain canonical schema.
    NDC, RxNorm CUI, GPI — the three identifiers used across PBM/pharmacy/EHR.
    DEA schedule, FDA class, interaction database reference.
    """
    # ── Identifiers ────────────────────────────────────────────────────
    ndc:              Indexed(str, unique=True) = Field(..., pattern=r"^\d{11}$",
                        description="11-digit NDC (5-4-2 format, no dashes)")
    ndc_formatted:    str  = Field(..., description="Human-readable: NNNNN-NNNN-NN")
    rxcui:            Indexed(str) = Field(..., description="RxNorm Concept Unique Identifier")
    gpi:              str | None = Field(None, pattern=r"^\d{14}$",
                        description="14-digit Generic Product Identifier")
    labeler_code:     str  = Field(..., pattern=r"^\d{5}$", description="FDA NDC labeler (first 5 digits)")

    # ── Drug Names ────────────────────────────────────────────────────
    brand_name:       str | None = None
    generic_name:     str        = Field(..., description="INN/USAN generic name")
    drug_class:       str | None = Field(None, description="Pharmacological class")

    # ── Form / Strength / Route ────────────────────────────────────────
    dose_form:        str = Field(..., description="NCPDP/FMT dose form code — e.g. TAB, CAP, SOL")
    dose_form_desc:   str
    strength:         str = Field(..., description="e.g. 500, 10, 0.025")
    strength_unit:    str = Field(..., description="mg | mcg | g | mEq | units | %")
    route:            str = Field(..., description="SNOMED route — e.g. oral | topical | inhalation")
    package_size:     float | None = None
    package_unit:     str | None = None

    # ── Regulatory ────────────────────────────────────────────────────
    dea_schedule:     DEASchedule = Field(default=DEASchedule.NON_CS)
    rems_required:    bool  = Field(default=False,
                        description="FDA REMS (Risk Evaluation and Mitigation Strategy) program")
    rems_program:     str | None = None  # e.g. "iPLEDGE", "TIRF REMS", "Clozapine REMS"
    pregnancy_cat:    str | None = Field(None, description="FDA pregnancy category A/B/C/D/X or N/A")
    controlled_in_states: list[str] = Field(default_factory=list,
                            description="States with additional scheduling beyond federal (e.g., tramadol CIV in some states)")

    # ── Interactions & Dosage ─────────────────────────────────────────
    known_interactions: list[DrugInteraction] = Field(default_factory=list)
    dosage_ranges:      list[DosageRange]     = Field(default_factory=list)
    ismp_high_alert:    bool = Field(default=False, description="ISMP High-Alert Medication")
    lasa_drugs:         list[str] = Field(default_factory=list,
                          description="Look-Alike Sound-Alike drug names to flag")

    # ── Cache TTL ────────────────────────────────────────────────────
    data_source:    str      = Field(default="rxnorm", description="rxnorm | fdb | micromedex | multum")
    last_updated:   datetime = Field(default_factory=datetime.utcnow)
    expires_at:     datetime | None = Field(None, description="7-day TTL — auto-refresh from NLM RxNorm API")

    class Settings:
        name = "drugs"
        indexes = [
            [("ndc", 1)],
            [("rxcui", 1)],
            [("gpi", 1)],
            [("dea_schedule", 1)],
            [("brand_name", "text"), ("generic_name", "text")],
        ]


# ══════════════════════════════════════════════════════════════════════════
# 5. SIG DOMAIN  (NCPDP Structured and Codified Sig)
# ══════════════════════════════════════════════════════════════════════════

class SigDoseQuantity(BaseModel):
    """NCPDP Sig: Dose Quantity segment"""
    numeric_value:    float  = Field(..., description="Numeric dose quantity")
    unit:             str    = Field(..., description="SNOMED unit — e.g. mg, mL, tablet, puff, unit")
    calculated_dose:  float | None = Field(None, description="Weight-based calculated dose (mg) for pediatrics")

class SigFrequency(BaseModel):
    """NCPDP Sig: Administration Timing / Frequency segment"""
    frequency_value:  int    = Field(..., description="Number of times")
    frequency_unit:   str    = Field(..., description="SNOMED — day | week | hour | month")
    interval_value:   int | None = None
    interval_unit:    str | None = None  # hours between doses
    timing_event:     str | None = Field(None, description="SNOMED — with food | at bedtime | upon waking")
    as_needed:        bool   = Field(default=False, description="PRN indicator")
    as_needed_reason: str | None = None  # indication precursor for PRN

class SigDuration(BaseModel):
    """NCPDP Sig: Duration segment"""
    value: int
    unit:  str = Field(..., description="day | week | month | year")

class ParsedSig(BaseModel):
    """
    NCPDP Structured and Codified Sig — 13 segments.
    Source: PMC3168301 — JAMIA 2011 Sig format evaluation.
    """
    # ── Core segments (used in 96% of prescriptions) ──────────────────
    dose_delivery_method: str | None = Field(None,
                            description="SNOMED — e.g. swallow | inject | inhale | apply | dissolve")
    dose_form:            str | None = Field(None, description="FMT dose form code")
    dose_quantity:        SigDoseQuantity | None = None
    route:                str | None = Field(None, description="SNOMED route — oral | subcutaneous | topical")

    # ── Frequency (used in 81% of prescriptions) ──────────────────────
    frequency:            SigFrequency | None = None

    # ── Duration ──────────────────────────────────────────────────────
    duration:             SigDuration | None = None
    max_dose_per_period:  SigDoseQuantity | None = Field(None,
                            description="Maximum dose in a time period — e.g. max 4g/day for acetaminophen")

    # ── Site / Vehicle ────────────────────────────────────────────────
    site:                 str | None = Field(None, description="SNOMED site — left eye | right ear | affected area")
    vehicle:              str | None = None  # e.g. "in water", "with food"

    # ── Additional instructions ────────────────────────────────────────
    additional_instructions: list[str] = Field(default_factory=list)
    indication:           str | None = None  # "for blood pressure" | "for pain"

class SigRecord(Document):
    """
    Sig domain document — stores both original free text and structured parse.
    Links to order via order_id.
    """
    order_id:        Indexed(str)
    sig_text_raw:    str = Field(..., max_length=1000,
                       description="NCPDP SCRIPT SigText — original free-text sig (max 1000 chars in 2017071)")
    sig_text_clean:  str | None = Field(None, description="Normalized, expanded sig text")
    structured_sig:  ParsedSig | None = Field(None, description="Structured parse result")
    parse_confidence: float | None = Field(None, ge=0.0, le=1.0)
    parse_warnings:  list[str] = Field(default_factory=list)

    # ── Validation results ────────────────────────────────────────────
    dose_in_range:   bool | None = None
    route_form_compatible: bool | None = None
    days_supply_consistent: bool | None = None
    max_daily_dose_exceeded: bool = False

    # ── Drug context (needed for validation) ──────────────────────────
    drug_ndc:        str | None = None
    drug_rxcui:      str | None = None
    drug_schedule:   DEASchedule | None = None

    created_at:      datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "sigs"
        indexes = [[("order_id", 1)]]


# ══════════════════════════════════════════════════════════════════════════
# 6. ORDER DOMAIN  (NCPDP SCRIPT NewRx)
# ══════════════════════════════════════════════════════════════════════════

class StatusEvent(BaseModel):
    status:    OrderStatus
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    agent:     str      = Field(..., description="Which agent triggered this transition")
    actor:     str | None = Field(None, description="Human actor if human-triggered")
    notes:     str      = ""

class DrugSnapshot(BaseModel):
    """Point-in-time drug data captured at order time — immutable"""
    ndc:         str
    rxcui:       str
    brand_name:  str | None
    generic_name: str
    dose_form:   str
    strength:    str
    strength_unit: str
    dea_schedule: DEASchedule
    rems_required: bool = False

class Order(Document):
    """
    Order domain canonical schema.
    Root document of an eRx transaction.
    NCPDP SCRIPT 2017071 NewRx message fields.
    """
    # ── NCPDP Message Header ──────────────────────────────────────────
    message_id:        Indexed(str, unique=True) = Field(...,
                         description="NCPDP MessageID — GUID assigned by sending system")
    transaction_type:  NCPDPTransactionType = NCPDPTransactionType.NEW_RX
    sent_time:         datetime = Field(default_factory=datetime.utcnow,
                         description="NCPDP SentTime — ISO 8601")
    test_message:      bool = Field(default=False, description="True in test/dev environments")

    # ── Participants ──────────────────────────────────────────────────
    patient_id:        Indexed(str) = Field(..., description="patients._id reference")
    prescriber_npi:    Indexed(str) = Field(..., pattern=r"^\d{10}$")
    provider_npi:      str | None   = Field(None, description="Ordering org NPI if different from prescriber")
    pharmacy_ncpdp:    str | None   = Field(None, pattern=r"^\d{7}$",
                         description="NCPDP pharmacy ID — populated after pharmacy routing")

    # ── Drug ──────────────────────────────────────────────────────────
    drug_ndc:          Indexed(str)  = Field(..., pattern=r"^\d{11}$")
    drug_snapshot:     DrugSnapshot | None = Field(None,
                         description="Immutable drug data captured at order creation")

    # ── Sig ───────────────────────────────────────────────────────────
    sig_text:          str = Field(..., max_length=1000, description="NCPDP SigText — directions for use")
    sig_id:            str | None = Field(None, description="sigs._id after Sig Agent processes")

    # ── Dispensing ───────────────────────────────────────────────────
    quantity:          float = Field(..., gt=0, description="Dispensed quantity in dose units")
    quantity_unit:     str   = Field(..., description="EA | ML | GM | TAB | CAP | etc.")
    days_supply:       int   = Field(..., gt=0, le=365)
    refills:           int   = Field(default=0, ge=0, le=11,
                         description="Refills remaining — 0 for CII (federal law), max 5 in 6mo for CIII-CIV")
    refills_dispensed: int   = Field(default=0)
    substitution:      str   = Field(default="0",
                         description="0=no substitution, 1=substitution permitted")
    daw_code:          str   = Field(default="0",
                         description="Dispense As Written — NCPDP DAW: 0=substitution ok, 1=brand necessary")

    # ── Clinical context ─────────────────────────────────────────────
    diagnosis_codes:   list[str] = Field(default_factory=list,
                         description="ICD-10-CM codes supporting medical necessity")
    notes_to_pharmacy: str | None = Field(None, max_length=210,
                         description="NCPDP NoteToPharmacist — max 210 chars in SCRIPT 2017071")

    # ── State context (for dynamic SOP injection) ──────────────────────
    patient_state:     str = Field(..., min_length=2, max_length=2,
                         description="Patient's state — primary driver for state SOP injection")
    prescriber_state:  str = Field(..., min_length=2, max_length=2,
                         description="Prescriber's license state")
    dispense_state:    str | None = Field(None, min_length=2, max_length=2,
                         description="State where pharmacy dispenses — may differ from patient state")

    # ── Workflow state ────────────────────────────────────────────────
    status:            Indexed(OrderStatus) = OrderStatus.RECEIVED
    status_history:    list[StatusEvent]    = Field(default_factory=list)
    requires_pa:       bool = False
    pa_id:             str | None = Field(None, description="prior_auths._id reference")
    eligibility_id:    str | None = Field(None, description="eligibility_checks._id reference")

    # ── Human override ────────────────────────────────────────────────
    human_review_id:   str | None = None
    human_decision:    str | None = None

    # ── Audit ─────────────────────────────────────────────────────────
    created_at:        Indexed(datetime) = Field(default_factory=datetime.utcnow)
    updated_at:        datetime          = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "orders"
        indexes = [
            [("patient_id", 1), ("status", 1), ("created_at", -1)],
            [("prescriber_npi", 1), ("created_at", -1)],
            [("drug_ndc", 1), ("status", 1)],
            [("patient_state", 1)],
            [("status", 1), ("created_at", -1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# 7. PHARMACY DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class PharmacyType(str, Enum):
    RETAIL      = "RETAIL"
    MAIL_ORDER  = "MAIL_ORDER"    # 90-day supply rules apply
    SPECIALTY   = "SPECIALTY"     # REMS programs, specialty drugs
    COMPOUNDING = "COMPOUNDING"   # USP 795/797/800
    HOSPITAL    = "HOSPITAL"      # Inpatient dispensing
    LONG_TERM   = "LONG_TERM_CARE"

class PharmacyHours(BaseModel):
    day:        str  # MON | TUE | WED | THU | FRI | SAT | SUN
    open_time:  str | None = Field(None, pattern=r"^\d{4}$", description="HHMM 24-hour")
    close_time: str | None = Field(None, pattern=r"^\d{4}$")
    is_closed:  bool = False
    is_24hr:    bool = False

class Pharmacy(Document):
    """
    Pharmacy domain canonical schema.
    NCPDP pharmacy directory fields + Surescripts routing.
    """
    # ── Identifiers ──────────────────────────────────────────────────
    ncpdp_id:      Indexed(str, unique=True) = Field(..., pattern=r"^\d{7}$",
                     description="NCPDP pharmacy ID — 7-digit unique identifier")
    npi:           Indexed(str, unique=True) = Field(..., pattern=r"^\d{10}$")
    nabp:          str | None = Field(None, max_length=7,
                     description="NABP (National Association of Boards of Pharmacy) number")
    dea_number:    str | None = Field(None, description="Pharmacy DEA — required for CII dispensing")

    # ── Identity ─────────────────────────────────────────────────────
    name:          str = Field(..., max_length=70)
    pharmacy_type: PharmacyType = PharmacyType.RETAIL

    # ── Location ─────────────────────────────────────────────────────
    address:       ProviderAddress
    location:      dict | None = Field(None,
                     description="GeoJSON Point — {type: 'Point', coordinates: [lon, lat]}")
    # MongoDB 2dsphere index on location for proximity queries

    # ── Hours ─────────────────────────────────────────────────────────
    hours:         list[PharmacyHours] = Field(default_factory=list)
    is_24hr:       bool = False

    # ── Capabilities ─────────────────────────────────────────────────
    dispenses_cii:          bool = Field(default=True)
    specialty_capable:      bool = Field(default=False)
    compounding_capable:    bool = Field(default=False)
    accepts_eprescribing:   bool = Field(default=True)
    rems_programs:          list[str] = Field(default_factory=list,
                              description="REMS programs pharmacy is enrolled in")
    mail_order_capable:     bool = Field(default=False)
    languages_spoken:       list[str] = Field(default_factory=list)

    # ── Network / Routing ─────────────────────────────────────────────
    surescripts_active:     bool = Field(default=True)
    payer_networks:         list[str] = Field(default_factory=list,
                              description="PBM/payer networks pharmacy participates in")
    state_license:          str | None = None
    state_licensed_in:      list[str] = Field(default_factory=list,
                              description="States where pharmacy holds active license")

    updated_at:    datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "pharmacies"
        indexes = [
            [("ncpdp_id", 1)],
            [("npi", 1)],
            [("location", "2dsphere")],
            [("pharmacy_type", 1), ("surescripts_active", 1)],
            [("state_licensed_in", 1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# 8. ELIGIBILITY DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class DURAlert(BaseModel):
    """NCPDP D.0 Drug Utilization Review conflict codes"""
    conflict_code:    str  = Field(..., description="NCPDP DUR conflict code: DD | DC | ID | TD | MN | HD | LR | PA | SX | ER | CS | PG")
    conflict_desc:    str  = Field(..., description="Human-readable conflict description")
    severity_code:    str  = Field(..., description="1=Minor | 2=Moderate | 3=Major")
    clinical_significance: str | None = None
    professional_service_code: str | None = None  # M0 | MA | P0 | etc.
    result_of_service: str | None = None

class FormularyResult(BaseModel):
    """PBM formulary check result"""
    covered:              bool
    tier:                 FormularyTier | None = None
    patient_copay:        float | None = None   # USD
    patient_coinsurance:  float | None = None   # percentage
    plan_pays:            float | None = None
    formulary_alt_ndcs:   list[str]  = Field(default_factory=list,
                            description="Lower-tier alternative NDCs suggested by PBM")
    step_therapy_required: bool = False
    step_therapy_drugs:    list[str] = Field(default_factory=list)
    quantity_limit_applies: bool = False
    quantity_limit_amount:  float | None = None
    quantity_limit_days:    int | None   = None
    prior_auth_required:    bool = False
    pa_type_code:           str | None  = None  # PA type from NCPDP D.0 field 461-EU

class EligibilityCheck(Document):
    """
    Eligibility domain canonical schema.
    NCPDP D.0 real-time eligibility transaction result.
    TTL: 24 hours — re-check required after expiry.
    """
    order_id:       Indexed(str)
    patient_id:     Indexed(str)
    drug_ndc:       str  = Field(..., pattern=r"^\d{11}$")
    drug_rxcui:     str

    # ── Payer routing ─────────────────────────────────────────────────
    bin:            str  = Field(..., pattern=r"^\d{6}$")
    pcn:            str | None = None
    group_id:       str | None = None
    member_id:      str
    payer_id:       str
    payer_name:     str

    # ── Eligibility result ────────────────────────────────────────────
    eligible:       bool
    coverage_type:  str | None = None  # COMMERCIAL | MEDICARE_PART_D | MEDICAID | TRICARE
    formulary:      FormularyResult | None = None
    dur_alerts:     list[DURAlert] = Field(default_factory=list)

    # ── Medicare Part D specific ──────────────────────────────────────
    lis_level:      str | None = Field(None, description="Low Income Subsidy level 1-4 | None")
    coverage_gap:   bool = Field(default=False, description="Medicare donut hole applies")

    # ── Raw PBM response ──────────────────────────────────────────────
    pbm_response_raw: dict | None = Field(None, description="Full NCPDP D.0 response stored for audit")
    transaction_id:   str | None = None
    response_code:    str | None = None  # NCPDP D.0 Transaction Response Status
    reject_codes:     list[str] = Field(default_factory=list)  # NCPDP D.0 Reject Code field 511-FB

    checked_at:     datetime = Field(default_factory=datetime.utcnow)
    expires_at:     datetime = Field(..., description="24h TTL — auto-purge by MongoDB")

    class Settings:
        name = "eligibility_checks"
        indexes = [
            [("order_id", 1)],
            [("patient_id", 1), ("payer_id", 1), ("drug_ndc", 1)],
            [("expires_at", 1)],  # TTL index
        ]


# ══════════════════════════════════════════════════════════════════════════
# 9. PRIOR AUTH DOMAIN
# ══════════════════════════════════════════════════════════════════════════

class PAStatusEvent(BaseModel):
    status:    PAStatus
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    actor:     str      = Field(..., description="agent | payer_system | human:email")
    notes:     str      = ""
    source:    str      = Field(default="system", description="system | payer | prescriber | patient")

class PACriteria(BaseModel):
    """PA criteria evaluated against the request"""
    criterion:          str
    met:                bool
    evidence:           str | None = None
    source:             str | None = None  # ICD-10 code | lab result | clinical note

class P2PRequest(BaseModel):
    """Peer-to-Peer review request — physician calls payer MD"""
    requested_at:       datetime | None = None
    scheduled_at:       datetime | None = None
    completed_at:       datetime | None = None
    payer_contact:      str | None = None
    outcome:            str | None = None  # APPROVED | UPHELD_DENIAL

class PriorAuth(Document):
    """
    Prior Auth domain canonical schema.
    NCPDP SCRIPT ePA transactions + CoverMyMeds integration.
    CMS 2026: Standard PA ≤ 7 calendar days, Expedited ≤ 72 hours.
    """
    order_id:           Indexed(str, unique=True)
    patient_id:         Indexed(str)
    prescriber_npi:     str  = Field(..., pattern=r"^\d{10}$")
    drug_ndc:           str  = Field(..., pattern=r"^\d{11}$")
    drug_rxcui:         str
    payer_id:           Indexed(str)
    payer_name:         str
    bin:                str  = Field(..., pattern=r"^\d{6}$")

    # ── PA identifiers ────────────────────────────────────────────────
    pa_reference_id:    str | None = Field(None,
                          description="Payer-assigned PA reference number")
    covermymeds_id:     str | None = Field(None,
                          description="CoverMyMeds request ID if routed via CMM")
    ncpdp_epa_id:       str | None = Field(None,
                          description="NCPDP SCRIPT ePA transaction ID")

    # ── PA classification ─────────────────────────────────────────────
    urgency:            PAUrgency = PAUrgency.STANDARD
    pa_type:            str = Field(default="DRUG",
                          description="DRUG | SPECIALTY | STEP_THERAPY | QUANTITY_LIMIT")
    diagnosis_codes:    list[str] = Field(default_factory=list,
                          description="ICD-10-CM codes — medical necessity")

    # ── Criteria evaluation ───────────────────────────────────────────
    criteria:           list[PACriteria] = Field(default_factory=list)
    auto_approval_eligible: bool = Field(default=False,
                              description="Met all auto-approval criteria — no human payer review")
    gold_card_eligible: bool = Field(default=False,
                          description="Prescriber gold-carded in this state — PA exempt")
    gold_card_state:    str | None = None  # AR | CO | LA | TX | WV | WY + 2025 additions

    # ── Status ────────────────────────────────────────────────────────
    status:             Indexed(PAStatus) = PAStatus.PENDING
    status_history:     list[PAStatusEvent] = Field(default_factory=list)
    denial_reason:      str | None = None
    denial_code:        str | None = None
    approval_reference: str | None = None
    approved_quantity:  float | None = None
    approved_days_supply: int | None = None
    valid_from:         date | None = None
    valid_through:      date | None = None  # PA approval validity period

    # ── SLA tracking ─────────────────────────────────────────────────
    submitted_at:       datetime | None = None
    sla_deadline:       datetime | None = Field(None,
                          description="72h expedited | 7 calendar day standard (CMS 2026)")
    sla_breached:       bool = False

    # ── P2P ───────────────────────────────────────────────────────────
    p2p:                P2PRequest | None = None

    # ── Appeal ────────────────────────────────────────────────────────
    appeal_submitted_at: datetime | None = None
    appeal_outcome:      str | None      = None

    created_at:         Indexed(datetime) = Field(default_factory=datetime.utcnow)
    updated_at:         datetime          = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "prior_auths"
        indexes = [
            [("order_id", 1)],
            [("patient_id", 1), ("status", 1)],
            [("payer_id", 1), ("status", 1)],
            [("status", 1), ("sla_deadline", 1)],
            [("created_at", -1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# DYNAMIC SOP INJECTION — State-Specific Rule Modules
# ══════════════════════════════════════════════════════════════════════════

class SOPApplicability(str, Enum):
    CII         = "CII"
    CIII        = "CIII"
    CIV         = "CIV"
    CV          = "CV"
    ALL_CS      = "ALL_CS"      # All controlled substances
    OPIOIDS     = "OPIOIDS"
    BENZOS      = "BENZOS"
    STIMULANTS  = "STIMULANTS"
    ALL_DRUGS   = "ALL_DRUGS"

class StateSopModule(Document):
    """
    SOP rule module — injected into agent system prompts at runtime.
    ALL rules (federal + state + payer) live here. Nothing is hardcoded in application code.

    scope controls which documents are fetched:
      FEDERAL — universal rules (CMS, DEA, NCPDP, HIPAA). state_code=None. Always injected first.
      STATE   — state-specific overlays. state_code=two-letter code. Injected per order context.
      PAYER   — payer-specific rules (formulary policy, PA criteria). state_code=None or relevant state.

    Versioning: when a rule changes, insert a new document with version+1 and status=ACTIVE,
    then set the prior document to status=SUPERSEDED. Queries always filter status=ACTIVE.
    No code deployment required to push updated rules to agents.

    Supervisor injection: get_rules_by_codes(rule_codes) lets the supervisor fetch and inject
    specific rules into sub-agent prompts at runtime for targeted scenario handling.
    """
    state_code:     Indexed(str | None) = Field(None, min_length=2, max_length=2,
                      description="Two-letter state code for STATE scope; None for FEDERAL/PAYER scope")
    scope:          str          = Field(default="FEDERAL",
                      description="FEDERAL | STATE | PAYER — controls when this rule is injected")
    domain:         Indexed(str) = Field(...,
                      description="patient | provider | prescriber | drug | sig | pharmacy | eligibility | prior_auth | supervisor")
    rule_code:      str          = Field(..., description="e.g. FL-PRX-001, NY-ISTOP-001, CA-PDMP-001")
    title:          str
    content:        str          = Field(...,
                      description="Plain text rule injected verbatim into agent system prompt")
    applies_to:     list[SOPApplicability] = Field(default_factory=list,
                      description="Drug classes/schedules this rule applies to — filters injection")
    mandatory:      bool         = Field(default=True,
                      description="If True, always inject. If False, inject only when triggered.")
    trigger_field:  str | None   = Field(None,
                      description="ErxState field that triggers this rule (e.g. drug.dea_schedule='CII')")
    effective_date: date
    expiration_date: date | None = None
    source_citation: str | None  = Field(None, description="Statute/regulation citation")
    version:        int          = Field(default=1, description="Incremented on content changes")
    status:         str          = Field(default="ACTIVE", description="ACTIVE | DEPRECATED | SUPERSEDED")
    approved_by:    str | None   = Field(None, description="Approver identifier (e.g. compliance-seed-v1)")

    created_at:     datetime = Field(default_factory=datetime.utcnow)
    updated_at:     datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "state_sop_modules"
        indexes = [
            [("state_code", 1), ("domain", 1)],
            [("state_code", 1), ("applies_to", 1)],
            [("rule_code", 1)],
            [("scope", 1), ("domain", 1)],
            [("status", 1)],
        ]


# ══════════════════════════════════════════════════════════════════════════
# AUDIT LOG  (append-only, capped — HIPAA)
# ══════════════════════════════════════════════════════════════════════════

class AuditLog(Document):
    """
    HIPAA-compliant append-only audit trail.
    Capped collection — no updates, no deletes.
    """
    order_id:         str | None = None
    domain:           str        = Field(..., description="Domain agent or service name")
    action:           str        = Field(..., description="Tool call, state transition, human action, etc.")
    actor:            str        = Field(..., description="agent:patient | human:email@org.com")
    patient_id_hash:  str | None = Field(None, description="SHA-256 of patient_id — no PHI in audit log")
    input_summary:    str | None = None
    outcome:          str        = Field(..., description="PASS | FAIL | ESCALATE | APPROVED | REJECTED")
    sop_references:   list[str]  = Field(default_factory=list)
    state_rules_applied: list[str] = Field(default_factory=list)
    timestamp:        datetime   = Field(default_factory=datetime.utcnow)
    duration_ms:      int | None = None
    phi_accessed:     bool       = Field(default=False)

    class Settings:
        name      = "audit_log"
        # Capped at 10GB — append-only by MongoDB convention
        # Create via: db.createCollection("audit_log", {capped: True, size: 10737418240})


# ══════════════════════════════════════════════════════════════════════════
# ALL DOCUMENT MODELS — pass to Beanie init_beanie()
# ══════════════════════════════════════════════════════════════════════════

ALL_DOCUMENT_MODELS = [
    Patient,
    Provider,
    Prescriber,
    Drug,
    SigRecord,
    Order,
    Pharmacy,
    EligibilityCheck,
    PriorAuth,
    StateSopModule,
    AuditLog,
]
