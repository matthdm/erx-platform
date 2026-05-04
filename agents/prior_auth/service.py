"""
eRx Platform -- Prior Auth domain business logic.

NCPDP SCRIPT ePA transactions + CoverMyMeds integration (mock).
CMS 2026 PA Rule: Standard <= 7 calendar days, Expedited <= 72 hours.
"""

from __future__ import annotations

import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))  # repo root for agents.* imports

from canonical_schemas import (  # noqa: E402
    PACriteria,
    PAStatus,
    PAStatusEvent,
    PAUrgency,
    PriorAuth,
)

from shared.audit import write_audit
from agents.prior_auth.mock_payer import simulate_pa_submission, simulate_pa_decision


def _serialize(pa: PriorAuth) -> dict[str, Any]:
    doc = pa.model_dump(mode="json")
    doc["id"] = str(pa.id)
    return doc


async def submit_prior_auth(
    order_id: str,
    patient_id: str,
    prescriber_npi: str,
    drug_ndc: str,
    drug_rxcui: str,
    payer_id: str,
    payer_name: str,
    bin: str,
    drug_schedule: str,
    patient_state: str,
    urgency: str = "STANDARD",
    pa_type: str = "DRUG",
    diagnosis_codes: list[str] | None = None,
) -> dict[str, Any]:
    """
    Submit a new PA request to the payer (via mock adapter).

    If auto_approval_eligible=True, status is immediately set to APPROVED.
    Otherwise status = PENDING with SLA deadline per CMS 2026 rule.

    Returns: pa_id, status, auto_approved, gold_card_eligible, sla_deadline.
    """
    t0 = time.monotonic()
    diag = diagnosis_codes or []

    # Check for existing PA for this order
    existing = await PriorAuth.find_one({"order_id": order_id})
    if existing:
        return {
            "pa_id": str(existing.id),
            "status": existing.status,
            "auto_approved": existing.auto_approval_eligible,
            "already_exists": True,
        }

    # Simulate payer submission
    submission = simulate_pa_submission(
        payer_id=payer_id,
        drug_schedule=drug_schedule,
        urgency=urgency,
        prescriber_npi=prescriber_npi,
        patient_state=patient_state,
        diagnosis_codes=diag,
    )

    try:
        urgency_enum = PAUrgency(urgency)
    except ValueError:
        urgency_enum = PAUrgency.STANDARD

    initial_status = PAStatus(submission["initial_status"])
    sla_deadline = datetime.fromisoformat(submission["sla_deadline"])

    status_history = [
        PAStatusEvent(
            status=initial_status,
            actor="agent:prior_auth",
            notes=f"Submitted to {payer_name} -- {'auto-approved' if submission['auto_approval_eligible'] else 'pending payer review'}",
            source="system",
        )
    ]

    pa = PriorAuth(
        order_id=order_id,
        patient_id=patient_id,
        prescriber_npi=prescriber_npi,
        drug_ndc=drug_ndc,
        drug_rxcui=drug_rxcui,
        payer_id=payer_id,
        payer_name=payer_name,
        bin=bin,
        pa_reference_id=submission["pa_reference_id"],
        covermymeds_id=submission["covermymeds_id"],
        ncpdp_epa_id=submission["ncpdp_epa_id"],
        urgency=urgency_enum,
        pa_type=pa_type,
        diagnosis_codes=diag,
        auto_approval_eligible=submission["auto_approval_eligible"],
        gold_card_eligible=submission["gold_card_eligible"],
        gold_card_state=submission.get("gold_card_state"),
        status=initial_status,
        status_history=status_history,
        submitted_at=datetime.utcnow(),
        sla_deadline=sla_deadline,
    )
    await pa.insert()

    await write_audit(
        domain="prior_auth", action="prior_auth.submit",
        actor="agent:prior_auth",
        outcome="APPROVED" if submission["auto_approval_eligible"] else "PASS",
        order_id=order_id,
        patient_id=patient_id,
        input_summary=f"order_id={order_id} payer={payer_id} urgency={urgency} auto_approved={submission['auto_approval_eligible']}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=True,
    )
    return {
        "pa_id": str(pa.id),
        "status": initial_status,
        "auto_approved": submission["auto_approval_eligible"],
        "gold_card_eligible": submission["gold_card_eligible"],
        "sla_deadline": submission["sla_deadline"],
        "pa_reference_id": submission["pa_reference_id"],
        "covermymeds_id": submission["covermymeds_id"],
        "already_exists": False,
    }


async def check_pa_status(pa_id: str, order_id: str | None = None) -> dict[str, Any]:
    """Fetch current status of a PA request."""
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(pa_id)
    except Exception as exc:
        raise ValueError(f"Invalid pa_id: {pa_id!r}") from exc

    pa = await PriorAuth.get(oid)
    if pa is None:
        raise ValueError(f"PriorAuth {pa_id} not found")

    # SLA breach check
    now = datetime.utcnow()
    sla_breached = (
        pa.sla_deadline is not None
        and pa.sla_deadline < now
        and pa.status == PAStatus.PENDING
    )
    if sla_breached and not pa.sla_breached:
        pa.sla_breached = True
        await pa.save()

    await write_audit(
        domain="prior_auth", action="prior_auth.status_check",
        actor="agent:prior_auth", outcome="PASS",
        order_id=order_id or pa.order_id,
        patient_id=pa.patient_id,
        input_summary=f"pa_id={pa_id} status={pa.status} sla_breached={sla_breached}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    result = _serialize(pa)
    result["sla_breached"] = sla_breached
    return result


async def process_pa_decision(
    pa_id: str,
    drug_schedule: str,
    diagnosis_codes: list[str] | None = None,
) -> dict[str, Any]:
    """
    Simulate receiving a payer decision on a pending PA.

    In production this would be triggered by a webhook or polling.
    Updates PA status and appends to status_history.
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(pa_id)
    except Exception as exc:
        raise ValueError(f"Invalid pa_id: {pa_id!r}") from exc

    pa = await PriorAuth.get(oid)
    if pa is None:
        raise ValueError(f"PriorAuth {pa_id} not found")

    if pa.status != PAStatus.PENDING:
        return {"pa_id": pa_id, "status": pa.status, "already_decided": True}

    diag = diagnosis_codes or pa.diagnosis_codes
    decision = simulate_pa_decision(
        payer_id=pa.payer_id,
        pa_reference_id=pa.pa_reference_id or "",
        drug_schedule=drug_schedule,
        diagnosis_codes=diag,
    )

    new_status = PAStatus(decision["status"])
    event = PAStatusEvent(
        status=new_status,
        actor="payer_system",
        notes=decision.get("denial_reason") or "Payer decision received",
        source="payer",
    )
    pa.status = new_status
    pa.status_history.append(event)
    pa.denial_reason = decision.get("denial_reason")
    pa.denial_code = decision.get("denial_code")
    pa.approval_reference = decision.get("approval_reference")
    pa.approved_quantity = decision.get("approved_quantity")
    pa.approved_days_supply = decision.get("approved_days_supply")
    if decision.get("valid_from"):
        pa.valid_from = date.fromisoformat(decision["valid_from"])
    if decision.get("valid_through"):
        pa.valid_through = date.fromisoformat(decision["valid_through"])
    pa.updated_at = datetime.utcnow()
    await pa.save()

    await write_audit(
        domain="prior_auth", action="prior_auth.decision",
        actor="agent:prior_auth",
        outcome=new_status,
        order_id=pa.order_id,
        patient_id=pa.patient_id,
        input_summary=f"pa_id={pa_id} decision={new_status} denial_code={decision.get('denial_code')}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "pa_id": pa_id,
        "status": new_status,
        "denial_reason": pa.denial_reason,
        "denial_code": pa.denial_code,
        "approval_reference": pa.approval_reference,
        "approved_days_supply": pa.approved_days_supply,
        "valid_through": pa.valid_through.isoformat() if pa.valid_through else None,
        "already_decided": False,
    }


async def get_pa_for_order(order_id: str) -> dict[str, Any] | None:
    """Fetch the PA record for a given order."""
    t0 = time.monotonic()
    pa = await PriorAuth.find_one({"order_id": order_id})
    await write_audit(
        domain="prior_auth", action="prior_auth.lookup_by_order",
        actor="agent:prior_auth",
        outcome="PASS" if pa else "FAIL",
        order_id=order_id,
        input_summary=f"order_id={order_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    if pa is None:
        return None
    return _serialize(pa)
