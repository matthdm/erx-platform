"""
Gather Node
============
Runs patient lookup, drug lookup, and sig lookup in parallel using
asyncio.gather(), then sequentially checks drug–allergy interactions.

This is the first node in the graph.  All downstream nodes depend on
the patient, drug, and sig objects placed into state here.

Hard stop on any error (missing patient / drug) — the rest of the
pipeline cannot proceed without these core records.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig

from langgraph.types import interrupt


async def gather_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Parallel: patient_lookup + drug_lookup_ndc + sig_lookup_by_order.
    Sequential after: drug_interaction_check (needs patient allergy rxcuis).
    """
    clients = config["configurable"]["mcp_clients"]
    patient_client  = clients["patient"]
    drug_client     = clients["drug"]
    sig_client      = clients["sig"]

    order     = state["raw_event"]
    order_id  = state["order_id"]
    patient_id = str(order.get("patient_id", ""))
    drug_ndc   = order.get("drug_ndc", "")

    audit: list[dict] = []
    errors: list[str] = []

    # ── Parallel lookups ────────────────────────────────────────────────
    patient_task = asyncio.create_task(
        patient_client.call_tool("patient_lookup", {"patient_id": patient_id})
    )
    drug_task = asyncio.create_task(
        drug_client.call_tool("drug_lookup_ndc", {"ndc": drug_ndc})
    )
    sig_task = asyncio.create_task(
        sig_client.call_tool("sig_lookup_by_order", {"order_id": order_id})
    )

    patient_result, drug_result, sig_result = await asyncio.gather(
        patient_task, drug_task, sig_task, return_exceptions=True
    )

    # ── Unpack results ──────────────────────────────────────────────────
    patient: dict | None = None
    if isinstance(patient_result, Exception):
        errors.append(f"gather.patient: {patient_result}")
    elif not patient_result:
        errors.append("gather.patient: record not found")
    else:
        patient = patient_result
        audit.append({
            "domain": "patient", "action": "lookup",
            "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
            "outcome": "found",
        })

    drug: dict | None = None
    if isinstance(drug_result, Exception):
        errors.append(f"gather.drug: {drug_result}")
    elif not drug_result:
        errors.append("gather.drug: record not found")
    else:
        drug = drug_result
        audit.append({
            "domain": "drug", "action": "lookup",
            "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
            "outcome": "found",
        })

    sig: dict | None = None
    if isinstance(sig_result, Exception):
        # Sig missing is a warning, not a hard stop — sig may not exist yet
        errors.append(f"gather.sig: {sig_result}")
    else:
        sig = sig_result or None
        if sig:
            audit.append({
                "domain": "sig", "action": "lookup",
                "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
                "outcome": "found",
            })

    # Hard stop — cannot continue without patient or drug
    if not patient or not drug:
        return {
            "patient": patient,
            "drug": drug,
            "sig": sig,
            "drug_interactions": [],
            "errors": errors,
            "status": "ERROR",
            "audit_trail": audit,
        }

    # ── Drug–allergy interaction check (sequential, needs patient meds) ─
    drug_interactions: list[dict] = []
    patient_rxcuis: list[str] = [
        m.get("rxcui", "") for m in (patient.get("active_medications") or [])
        if m.get("rxcui")
    ]
    rxcui = drug.get("rxcui", "")

    if rxcui and patient_rxcuis:
        try:
            interaction_result = await drug_client.call_tool(
                "drug_interaction_check",
                {"ndc": drug_ndc, "patient_rxcuis": patient_rxcuis},
            )
            drug_interactions = interaction_result.get("interactions", [])
            audit.append({
                "domain": "drug", "action": "interaction_check",
                "order_id": order_id, "timestamp": datetime.utcnow().isoformat(),
                "outcome": f"{len(drug_interactions)} interactions found",
            })
        except Exception as exc:
            errors.append(f"gather.drug_interactions: {exc}")

    return {
        "patient": patient,
        "drug": drug,
        "sig": sig,
        "drug_interactions": drug_interactions,
        "errors": errors,
        "status": "PROCESSING",
        "audit_trail": audit,
    }
