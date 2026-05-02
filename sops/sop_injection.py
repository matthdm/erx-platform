"""
eRx Platform — SOP Injection Engine
====================================
All SOP rules — federal, state, and payer — are stored in the
`state_sop_modules` MongoDB collection and served at runtime.
Nothing is hardcoded here. Updated rules are live the moment
they are inserted into MongoDB, no code deployment required.

Collection structure (scope field):
  FEDERAL  — universal rules (CMS, DEA, NCPDP, HIPAA). state_code=None.
  STATE    — state-specific overlays. state_code=two-letter abbrev.
  PAYER    — payer-specific rules. state_code=None.

SOP versioning:
  Each rule is a separate document with a unique rule_code.
  When a rule changes:
    1. Insert new document: same rule_code, version+1, status=ACTIVE
    2. Set old document:    status=SUPERSEDED
  All queries filter status=ACTIVE — agents automatically receive
  the current rule with no intervention required.

Prompt assembly order (per agent per order):
  1. Agent header  (scope=FEDERAL, rule_code ends in -HDR, domain=X)
  2. Federal rules (scope=FEDERAL, domain=X, ordered by rule_code)
  3. State rules   (scope=STATE, state_code IN [patient_state, prescriber_state],
                    domain=X, filtered by drug schedule applicability)

Supervisor special-case injection:
  get_rules_by_codes(rule_codes) fetches specific rules the supervisor
  can inject into sub-agent prompts for targeted scenario handling
  (e.g. inject SOP-PRX-006 into prescriber agent when CII+telemedicine
  cross-state is detected before routing to that agent).

Usage:
    # Full prompt for a domain agent
    prompt = await build_system_prompt(
        domain="prescriber",
        patient_state="FL",
        prescriber_state="FL",
        drug_schedule=DEASchedule.CII,
    )

    # Supervisor fetches specific rules to inject into a sub-agent
    cs_rules = await get_rules_by_codes(["SOP-PRX-003", "SOP-PRX-004"])
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

# Allow import from schemas/ regardless of working directory
sys.path.insert(0, str(Path(__file__).parent.parent / "schemas"))

from canonical_schemas import StateSopModule, SOPApplicability, DEASchedule


# ── Schedule → applicability code mapping ────────────────────────────────

def _schedule_to_applicability(schedule: DEASchedule) -> list[str]:
    """Map DEA schedule to SOPApplicability codes for MongoDB filtering."""
    mapping = {
        DEASchedule.CII:    [SOPApplicability.CII,  SOPApplicability.ALL_CS, SOPApplicability.ALL_DRUGS],
        DEASchedule.CIII:   [SOPApplicability.CIII, SOPApplicability.ALL_CS, SOPApplicability.ALL_DRUGS],
        DEASchedule.CIV:    [SOPApplicability.CIV,  SOPApplicability.ALL_CS, SOPApplicability.ALL_DRUGS],
        DEASchedule.CV:     [SOPApplicability.CV,   SOPApplicability.ALL_CS, SOPApplicability.ALL_DRUGS],
        DEASchedule.NON_CS: [SOPApplicability.ALL_DRUGS],
    }
    return [s.value for s in mapping.get(schedule, [SOPApplicability.ALL_DRUGS])]


# ── Core prompt builder ──────────────────────────────────────────────────

async def build_system_prompt(
    domain:           str,
    patient_state:    str,
    prescriber_state: str,
    drug_schedule:    DEASchedule,
    drug_class:       str | None = None,
) -> str:
    """
    Build the complete system prompt for a domain agent from MongoDB.

    Assembles:
      1. Agent header (role + authority) — FEDERAL scope, rule_code=SOP-{DOMAIN}-HDR
      2. All active federal rules for this domain — FEDERAL scope, ordered by rule_code
      3. All active state rules for patient_state + prescriber_state filtered by drug schedule
    """
    today = date.today().isoformat()
    applicability_codes = _schedule_to_applicability(drug_schedule)
    relevant_states     = list({patient_state, prescriber_state})

    date_filter = {
        "effective_date":  {"$lte": today},
        "$or": [
            {"expiration_date": None},
            {"expiration_date": {"$gte": today}},
        ],
        "status": "ACTIVE",
    }

    # ── 1. Agent header (role / authority block) ─────────────────────
    hdr_code = f"SOP-{domain.upper().replace('_', '')}-HDR"
    # Normalise prior_auth → PRIORAUTH, etc.
    domain_prefix = {
        "patient":    "PAT",
        "provider":   "PRV",
        "prescriber": "PRX",
        "drug":       "DRG",
        "sig":        "SIG",
        "eligibility":"ELG",
        "prior_auth": "PA",
        "pharmacy":   "PHR",
        "supervisor": "SUP",
    }.get(domain, domain.upper())
    hdr_code = f"SOP-{domain_prefix}-HDR"

    header_docs = await StateSopModule.find({
        "scope":     "FEDERAL",
        "domain":    domain,
        "rule_code": hdr_code,
        **date_filter,
    }).to_list()
    header = header_docs[0].content if header_docs else f"You are the {domain.title()} Agent."

    # ── 2. Federal rules ─────────────────────────────────────────────
    federal_docs = await StateSopModule.find({
        "scope":  "FEDERAL",
        "domain": domain,
        "rule_code": {"$ne": hdr_code},
        **date_filter,
    }).sort("rule_code").to_list()

    # ── 3. State-specific rules ──────────────────────────────────────
    state_docs = await StateSopModule.find({
        "scope":      "STATE",
        "state_code": {"$in": relevant_states},
        "domain":     domain,
        "applies_to": {"$elemMatch": {"$in": applicability_codes}},
        **date_filter,
    }).sort([("state_code", 1), ("rule_code", 1)]).to_list()

    # ── Assemble ─────────────────────────────────────────────────────
    parts = [header]

    if federal_docs:
        parts.append("\n## Federal SOP Rules\n")
        for doc in federal_docs:
            parts.append(f"\n{doc.rule_code} — {doc.title}")
            parts.append(doc.content)
            if doc.source_citation:
                parts.append(f"*Source: {doc.source_citation}*")

    if state_docs:
        parts.append(
            f"\n\n## State-Specific Rules (Active for This Order)\n"
            f"Patient state: {patient_state} | Prescriber state: {prescriber_state}\n"
            f"Drug schedule: {drug_schedule.value}\n"
        )
        by_state: dict[str, list[StateSopModule]] = {}
        for doc in state_docs:
            by_state.setdefault(doc.state_code, []).append(doc)
        for state, mods in sorted(by_state.items()):
            parts.append(f"\n### {state} Rules\n")
            for mod in mods:
                parts.append(f"\n**{mod.rule_code} — {mod.title}**")
                parts.append(mod.content)
                if mod.source_citation:
                    parts.append(f"*Source: {mod.source_citation}*")

    return "\n".join(parts)


# ── Supervisor special-case injection ────────────────────────────────────

async def get_rules_by_codes(rule_codes: list[str]) -> list[StateSopModule]:
    """
    Fetch specific SOP rules by rule_code.

    The Supervisor Agent calls this to inject targeted rules into a
    sub-agent's prompt before routing an order with a known edge condition.

    Example: cross-state CII telemedicine order detected →
        rules = await get_rules_by_codes(["SOP-PRX-003", "SOP-PRX-004"])
        extra_context = format_rules_as_text(rules)
        # pass extra_context into prescriber agent invocation
    """
    return await StateSopModule.find({
        "rule_code": {"$in": rule_codes},
        "status":    "ACTIVE",
    }).sort("rule_code").to_list()


def format_rules_as_text(rules: list[StateSopModule]) -> str:
    """
    Render a list of fetched SOP rules as plain text for prompt injection.
    Supervisor uses this to build the special-case addendum it sends to sub-agents.
    """
    if not rules:
        return ""
    lines = ["\n## Supervisor-Injected Rules (Special Case)\n"]
    for rule in rules:
        lines.append(f"\n**{rule.rule_code} — {rule.title}**")
        lines.append(rule.content)
        if rule.source_citation:
            lines.append(f"*Source: {rule.source_citation}*")
    return "\n".join(lines)


# ── Convenience: full supervisor prompt ──────────────────────────────────

async def build_supervisor_prompt(
    patient_state:    str,
    prescriber_state: str,
    drug_schedule:    DEASchedule,
) -> str:
    """
    Build the Supervisor Agent's complete system prompt.
    Supervisor always receives ALL state rules for both states,
    regardless of drug schedule, because it must apply the most
    restrictive applicable rule across all dimensions.
    """
    today = date.today().isoformat()
    relevant_states = list({patient_state, prescriber_state})

    date_filter = {
        "effective_date": {"$lte": today},
        "$or": [
            {"expiration_date": None},
            {"expiration_date": {"$gte": today}},
        ],
        "status": "ACTIVE",
    }

    header_docs = await StateSopModule.find({
        "scope": "FEDERAL", "domain": "supervisor", "rule_code": "SOP-SUP-HDR",
        **date_filter,
    }).to_list()
    header = header_docs[0].content if header_docs else "You are the Supervisor Agent."

    federal_docs = await StateSopModule.find({
        "scope": "FEDERAL", "domain": "supervisor",
        "rule_code": {"$ne": "SOP-SUP-HDR"},
        **date_filter,
    }).sort("rule_code").to_list()

    # Supervisor gets all state rules for both states across all domains
    state_docs = await StateSopModule.find({
        "scope":      "STATE",
        "state_code": {"$in": relevant_states},
        "status":     "ACTIVE",
        "effective_date": {"$lte": today},
        "$or": [
            {"expiration_date": None},
            {"expiration_date": {"$gte": today}},
        ],
    }).sort([("state_code", 1), ("domain", 1), ("rule_code", 1)]).to_list()

    parts = [header]
    if federal_docs:
        parts.append("\n## Supervisor Master SOP Rules\n")
        for doc in federal_docs:
            parts.append(f"\n{doc.rule_code} — {doc.title}")
            parts.append(doc.content)

    if state_docs:
        parts.append(
            f"\n\n## All Active State Rules (Patient: {patient_state} | Prescriber: {prescriber_state})\n"
            "Apply the most restrictive applicable rule across all domains.\n"
        )
        by_state: dict[str, list[StateSopModule]] = {}
        for doc in state_docs:
            by_state.setdefault(doc.state_code, []).append(doc)
        for state, mods in sorted(by_state.items()):
            parts.append(f"\n### {state}\n")
            for mod in mods:
                parts.append(f"\n**{mod.rule_code} [{mod.domain}] — {mod.title}**")
                parts.append(mod.content)

    return "\n".join(parts)
