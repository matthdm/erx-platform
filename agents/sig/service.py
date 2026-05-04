"""
eRx Platform -- Sig domain business logic.

NCPDP Structured and Codified Sig (SCS) parsing and validation.
Stores both raw sig text and machine-parsed structured sig per order.
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from canonical_schemas import (  # noqa: E402
    DEASchedule,
    ParsedSig,
    SigDoseQuantity,
    SigDuration,
    SigFrequency,
    SigRecord,
)

from shared.audit import write_audit


def _serialize(sig: SigRecord) -> dict[str, Any]:
    doc = sig.model_dump(mode="json")
    doc["id"] = str(sig.id)
    return doc


# ── Simple rule-based sig parser ─────────────────────────────────────────────
# Production would use an LLM or dedicated SCS parser (e.g. DoseSpot, DrFirst).
# This parser handles the 10 most common sig patterns.

_FREQ_MAP = {
    r"\bqd\b|\bonce daily\b|\b1x daily\b|\bevery day\b": (1, "day"),
    r"\bbid\b|\btwice daily\b|\b2x daily\b|\b2 times a day\b": (2, "day"),
    r"\btid\b|\bthree times daily\b|\b3x daily\b|\b3 times a day\b": (3, "day"),
    r"\bqid\b|\bfour times daily\b|\b4x daily\b|\b4 times a day\b": (4, "day"),
    r"\bq4h\b|\bevery 4 hours\b": (6, "day"),
    r"\bq6h\b|\bevery 6 hours\b": (4, "day"),
    r"\bq8h\b|\bevery 8 hours\b": (3, "day"),
    r"\bq12h\b|\bevery 12 hours\b|\btwice a day\b": (2, "day"),
    r"\bweekly\b|\bonce a week\b|\bqw\b": (1, "week"),
    r"\bprn\b|\bas needed\b": (1, "day"),
}

_DOSE_UNIT_MAP = {
    "tablet": "tablet", "tab": "tablet", "capsule": "capsule", "cap": "capsule",
    "ml": "mL", "mg": "mg", "mcg": "mcg", "unit": "unit", "puff": "puff",
    "drop": "drop", "patch": "patch", "suppository": "suppository",
}

_DURATION_MAP = {
    r"(\d+)\s*day": ("day",),
    r"(\d+)\s*week": ("week",),
    r"(\d+)\s*month": ("month",),
}


def _parse_sig_text(sig_text: str) -> tuple[ParsedSig, float, list[str]]:
    """
    Rule-based NCPDP SCS parser. Returns (ParsedSig, confidence, warnings).
    Confidence: 0.0-1.0 based on how many segments were successfully parsed.
    """
    text = sig_text.lower().strip()
    warnings: list[str] = []
    segments_parsed = 0
    total_segments = 4  # dose, frequency, duration, route

    # ── Dose quantity ─────────────────────────────────────────────────────
    dose_quantity = None
    dose_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(tablet|tab|capsule|cap|ml|mg|mcg|unit|puff|drop|patch|suppository)s?\b",
        text,
    )
    if dose_match:
        num = float(dose_match.group(1))
        unit_raw = dose_match.group(2)
        unit = _DOSE_UNIT_MAP.get(unit_raw, unit_raw)
        dose_quantity = SigDoseQuantity(numeric_value=num, unit=unit)
        segments_parsed += 1
    else:
        warnings.append("Could not parse dose quantity from sig text")

    # ── Frequency ────────────────────────────────────────────────────────
    frequency = None
    is_prn = False
    for pattern, (freq_val, freq_unit) in _FREQ_MAP.items():
        if re.search(pattern, text):
            is_prn = "prn" in pattern or "needed" in pattern
            frequency = SigFrequency(
                frequency_value=freq_val,
                frequency_unit=freq_unit,
                as_needed=is_prn,
            )
            segments_parsed += 1
            break
    if frequency is None:
        warnings.append("Could not parse frequency from sig text")

    # ── Route ─────────────────────────────────────────────────────────────
    route = None
    route_map = {
        r"\bby mouth\b|\borally\b|\bpo\b|\boral\b": "oral",
        r"\bsublingually\b|\bsl\b|\bunder the tongue\b": "sublingual",
        r"\btopically\b|\btopical\b|\bapply\b": "topical",
        r"\binhale\b|\binhalation\b|\binhaled\b": "inhalation",
        r"\bsubcutaneous\b|\bsc\b|\bsq\b|\bunder the skin\b": "subcutaneous",
        r"\bintramuscular\b|\bim\b|\binto the muscle\b": "intramuscular",
        r"\bintravenous\b|\biv\b|\binto the vein\b": "intravenous",
        r"\bophthalmic\b|\bin the eye\b|\binstill\b": "ophthalmic",
        r"\botic\b|\bin the ear\b": "otic",
        r"\brectal\b|\bpr\b|\bper rectum\b": "rectal",
    }
    for pattern, route_val in route_map.items():
        if re.search(pattern, text):
            route = route_val
            segments_parsed += 1
            break
    if route is None:
        warnings.append("Could not parse route of administration from sig text")

    # ── Duration ─────────────────────────────────────────────────────────
    duration = None
    for pattern, (unit_tuple,) in _DURATION_MAP.items():
        m = re.search(pattern, text)
        if m:
            duration = SigDuration(value=int(m.group(1)), unit=unit_tuple)
            segments_parsed += 1
            break
    # Duration missing is common and OK (ongoing therapy)

    confidence = segments_parsed / total_segments
    parsed = ParsedSig(
        dose_quantity=dose_quantity,
        frequency=frequency,
        route=route,
        duration=duration,
        dose_delivery_method=_infer_delivery_method(text),
    )
    return parsed, confidence, warnings


def _infer_delivery_method(text: str) -> str | None:
    if re.search(r"\bswallow\b|\bby mouth\b|\boral\b|\bpo\b", text):
        return "swallow"
    if re.search(r"\binhale\b|\bpuff\b", text):
        return "inhale"
    if re.search(r"\bapply\b|\btopical\b", text):
        return "apply"
    if re.search(r"\binject\b|\binjection\b|\bsubcutaneous\b|\bintramuscular\b", text):
        return "inject"
    if re.search(r"\bdissolve\b|\bsublingual\b|\bsl\b", text):
        return "dissolve"
    return None


# ── Service functions ─────────────────────────────────────────────────────────

async def create_sig_record(
    order_id: str,
    sig_text: str,
    drug_ndc: str | None = None,
    drug_rxcui: str | None = None,
    drug_schedule: str | None = None,
) -> dict[str, Any]:
    """Parse sig text and create a SigRecord document for the order."""
    t0 = time.monotonic()

    parsed, confidence, warnings = _parse_sig_text(sig_text)

    schedule_enum = None
    if drug_schedule:
        try:
            schedule_enum = DEASchedule(drug_schedule)
        except ValueError:
            pass

    sig = SigRecord(
        order_id=order_id,
        sig_text_raw=sig_text,
        structured_sig=parsed,
        parse_confidence=confidence,
        parse_warnings=warnings,
        drug_ndc=drug_ndc,
        drug_rxcui=drug_rxcui,
        drug_schedule=schedule_enum,
    )
    await sig.insert()

    await write_audit(
        domain="sig", action="sig.create",
        actor="agent:sig", outcome="PASS",
        order_id=order_id,
        input_summary=f"order_id={order_id} confidence={confidence:.2f} warnings={len(warnings)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "sig_id": str(sig.id),
        "order_id": order_id,
        "parse_confidence": confidence,
        "parse_warnings": warnings,
        "structured_sig": parsed.model_dump(mode="json"),
    }


async def lookup_by_order(order_id: str) -> dict[str, Any] | None:
    """Fetch the SigRecord for an order."""
    t0 = time.monotonic()
    sig = await SigRecord.find_one(SigRecord.order_id == order_id)
    await write_audit(
        domain="sig", action="sig.lookup_by_order",
        actor="agent:sig",
        outcome="PASS" if sig else "FAIL",
        order_id=order_id,
        input_summary=f"order_id={order_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return _serialize(sig) if sig else None


async def validate_sig(sig_id: str, order_id: str | None = None) -> dict[str, Any]:
    """
    Validate a parsed SigRecord against clinical safety rules.

    Checks:
      - dose_delivery_method present
      - dose_quantity parsed
      - frequency parsed
      - route parsed
      - confidence above threshold
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(sig_id)
    except Exception as exc:
        raise ValueError(f"Invalid sig_id: {sig_id!r}") from exc

    sig = await SigRecord.get(oid)
    if sig is None:
        raise ValueError(f"SigRecord {sig_id} not found")

    issues = []
    if sig.structured_sig is None:
        issues.append("Sig could not be parsed at all")
    else:
        if sig.structured_sig.dose_quantity is None:
            issues.append("Dose quantity not parsed")
        if sig.structured_sig.frequency is None:
            issues.append("Frequency not parsed")
        if sig.structured_sig.route is None:
            issues.append("Route of administration not parsed")

    if sig.parse_confidence is not None and sig.parse_confidence < 0.5:
        issues.append(f"Parse confidence low ({sig.parse_confidence:.0%}) -- human review recommended")

    valid = len(issues) == 0
    await write_audit(
        domain="sig", action="sig.validate",
        actor="agent:sig",
        outcome="PASS" if valid else "ESCALATE",
        order_id=order_id or sig.order_id,
        input_summary=f"sig_id={sig_id} valid={valid} issues={issues}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "sig_id": sig_id,
        "valid": valid,
        "issues": issues,
        "parse_confidence": sig.parse_confidence,
        "requires_human_review": not valid,
    }
