"""
eRx Platform -- Eligibility domain business logic.

NCPDP D.0 eligibility and formulary checks via mock PBM adapter.
Results cached in eligibility_checks collection with 24h TTL.
"""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent))  # repo root for agents.* imports

from canonical_schemas import (  # noqa: E402
    DURAlert,
    EligibilityCheck,
    FormularyResult,
    FormularyTier,
    Patient,
)

from shared.audit import write_audit
from agents.eligibility.mock_pbm import simulate_eligibility_check


async def check_eligibility(
    order_id: str,
    patient_id: str,
    drug_ndc: str,
    drug_rxcui: str,
    drug_schedule: str,
    bin: str,
    member_id: str,
    payer_id: str,
    payer_name: str,
    pcn: str | None = None,
    group_id: str | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """
    Run an eligibility and formulary check for an order.

    Checks cache first (24h TTL). If cached and not expired, returns cached result.
    Otherwise calls mock PBM adapter and stores result.

    Returns: eligible, formulary, dur_alerts, prior_auth_required, cached (bool).
    """
    t0 = time.monotonic()

    # ── Cache lookup ───────────────────────────────────────────────────────────
    if not force_refresh:
        now = datetime.utcnow()
        cached = await EligibilityCheck.find_one(
            {
                "order_id": order_id,
                "expires_at": {"$gt": now},
            }
        )
        if cached:
            await write_audit(
                domain="eligibility", action="eligibility.check",
                actor="agent:eligibility", outcome="PASS",
                order_id=order_id, patient_id=patient_id,
                input_summary=f"order_id={order_id} cache_hit=True",
                duration_ms=int((time.monotonic() - t0) * 1000),
                phi_accessed=True,
            )
            result = cached.model_dump(mode="json")
            result["id"] = str(cached.id)
            result["cached"] = True
            return result

    # ── Call PBM (mock) ────────────────────────────────────────────────────────
    pbm_result = simulate_eligibility_check(
        bin=bin,
        member_id=member_id,
        drug_ndc=drug_ndc,
        drug_rxcui=drug_rxcui,
        drug_schedule=drug_schedule,
        payer_id=payer_id,
        pcn=pcn,
        group_id=group_id,
    )

    # ── Build FormularyResult ──────────────────────────────────────────────────
    formulary = None
    if pbm_result["formulary"]:
        fd = pbm_result["formulary"]
        tier_val = fd.get("tier")
        try:
            tier = FormularyTier(tier_val) if tier_val else None
        except ValueError:
            tier = None

        formulary = FormularyResult(
            covered=fd["covered"],
            tier=tier,
            patient_copay=fd.get("patient_copay"),
            patient_coinsurance=fd.get("patient_coinsurance"),
            plan_pays=fd.get("plan_pays"),
            formulary_alt_ndcs=fd.get("formulary_alt_ndcs", []),
            step_therapy_required=fd.get("step_therapy_required", False),
            step_therapy_drugs=fd.get("step_therapy_drugs", []),
            quantity_limit_applies=fd.get("quantity_limit_applies", False),
            quantity_limit_amount=fd.get("quantity_limit_amount"),
            quantity_limit_days=fd.get("quantity_limit_days"),
            prior_auth_required=fd.get("prior_auth_required", False),
            pa_type_code=fd.get("pa_type_code"),
        )

    # ── Build DURAlerts ────────────────────────────────────────────────────────
    dur_alerts = [
        DURAlert(
            conflict_code=d["conflict_code"],
            conflict_desc=d["conflict_desc"],
            severity_code=d["severity_code"],
            clinical_significance=d.get("clinical_significance"),
            professional_service_code=d.get("professional_service_code"),
            result_of_service=d.get("result_of_service"),
        )
        for d in pbm_result.get("dur_alerts", [])
    ]

    # ── Persist ────────────────────────────────────────────────────────────────
    now = datetime.utcnow()
    eligibility_record = EligibilityCheck(
        order_id=order_id,
        patient_id=patient_id,
        drug_ndc=drug_ndc,
        drug_rxcui=drug_rxcui,
        bin=bin,
        pcn=pcn,
        group_id=group_id,
        member_id=member_id,
        payer_id=pbm_result["payer_id"],
        payer_name=pbm_result["payer_name"],
        eligible=pbm_result["eligible"],
        coverage_type=pbm_result.get("coverage_type"),
        formulary=formulary,
        dur_alerts=dur_alerts,
        lis_level=pbm_result.get("lis_level"),
        coverage_gap=pbm_result.get("coverage_gap", False),
        pbm_response_raw=pbm_result.get("pbm_response_raw"),
        transaction_id=pbm_result.get("transaction_id"),
        response_code=pbm_result.get("response_code"),
        reject_codes=pbm_result.get("reject_codes", []),
        checked_at=now,
        expires_at=now + timedelta(hours=24),
    )
    await eligibility_record.insert()

    outcome = "PASS" if pbm_result["eligible"] else "FAIL"
    await write_audit(
        domain="eligibility", action="eligibility.check",
        actor="agent:eligibility", outcome=outcome,
        order_id=order_id, patient_id=patient_id,
        input_summary=f"order_id={order_id} eligible={pbm_result['eligible']} pa_required={formulary.prior_auth_required if formulary else False}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=True,
    )

    result = eligibility_record.model_dump(mode="json")
    result["id"] = str(eligibility_record.id)
    result["cached"] = False
    return result


async def get_cached_check(order_id: str) -> dict[str, Any] | None:
    """Return the most recent eligibility check for an order (may be expired)."""
    t0 = time.monotonic()
    check = await EligibilityCheck.find_one({"order_id": order_id})
    await write_audit(
        domain="eligibility", action="eligibility.cache_lookup",
        actor="agent:eligibility",
        outcome="PASS" if check else "FAIL",
        order_id=order_id,
        input_summary=f"order_id={order_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    if check is None:
        return None
    result = check.model_dump(mode="json")
    result["id"] = str(check.id)
    now = datetime.utcnow()
    result["expired"] = check.expires_at < now
    return result
