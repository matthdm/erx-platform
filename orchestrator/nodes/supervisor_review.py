"""
Supervisor Review Node
======================
Human-in-the-loop interrupt point.

This node is reached only when requires_supervisor=True (mid-level
practitioner ordering a controlled substance in a restricted-practice state)
or when requires_human=True is set by any upstream node.

LangGraph interrupts execution here via interrupt_before=["supervisor_review"].
The orchestrator's main loop detects the INTERRUPTED checkpoint and:
  1. Persists the workflow state to MongoDB
  2. Notifies the gateway (which renders the human review UI)
  3. Waits for the human decision via the gateway's /api/orders/{id}/review endpoint
  4. Resumes the graph with human_decision + human_override injected into state

Node behavior:
  - Assembles human_context from the current state (all flags + drug + prescriber)
  - Checks if a human decision has already been provided (resume path)
  - On APPROVED → clears requires_supervisor, proceeds
  - On REJECTED → sets status=DENIED and short-circuits to END
  - On OVERRIDDEN → injects human_override into state and continues

The node never calls any MCP server — it is purely state manipulation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from langchain_core.runnables import RunnableConfig


async def supervisor_review_node(state: dict[str, Any], config: RunnableConfig) -> dict[str, Any]:
    """
    Human-in-the-loop checkpoint.

    When interrupted (no human_decision yet), this node builds human_context
    for the UI and sets requires_human=True.  On resume (human_decision present),
    it routes based on the decision.
    """
    order_id     = state["order_id"]
    human_decision = state.get("human_decision")
    audit: list[dict] = []

    # ── Resume path: human has already provided a decision ───────────────
    if human_decision:
        decision = human_decision.upper()
        audit.append({
            "domain":    "supervisor_review",
            "action":    "human_decision_received",
            "order_id":  order_id,
            "timestamp": datetime.utcnow().isoformat(),
            "outcome":   decision,
        })

        if decision == "REJECTED":
            return {
                "status":      "DENIED",
                "requires_human": False,
                "errors":      [f"supervisor_review: order rejected by human reviewer"],
                "audit_trail": audit,
            }

        if decision in ("APPROVED", "OVERRIDDEN"):
            override = state.get("human_override") or {}
            return {
                "requires_supervisor": False,
                "requires_human":      False,
                "status":              "PROCESSING",
                "human_override":      override,
                "audit_trail":         audit,
            }

        # Unknown decision — treat as pending
        return {
            "requires_human": True,
            "errors":         [f"supervisor_review: unknown decision '{human_decision}'"],
            "audit_trail":    audit,
        }

    # ── Initial pass: build context for the human reviewer ──────────────
    prescriber = state.get("prescriber") or {}
    drug       = state.get("drug")       or {}
    patient    = state.get("patient")    or {}
    sop_flags  = state.get("sop_flags")  or []
    errors     = state.get("errors")     or []

    human_context = {
        "order_id":   order_id,
        "reason":     "Supervisor co-sign required",
        "flags":      sop_flags,
        "errors":     errors,
        "prescriber": {
            "npi":        prescriber.get("npi"),
            "name":       prescriber.get("name"),
            "credential": prescriber.get("credential"),
        },
        "drug": {
            "ndc":          drug.get("ndc"),
            "name":         drug.get("name"),
            "dea_schedule": drug.get("dea_schedule"),
            "rems_required": drug.get("rems_required", False),
        },
        "patient_state": state["raw_event"].get("patient_state"),
        "drug_schedule": drug.get("dea_schedule"),
        "timestamp":     datetime.utcnow().isoformat(),
    }

    audit.append({
        "domain":    "supervisor_review",
        "action":    "human_review_requested",
        "order_id":  order_id,
        "timestamp": datetime.utcnow().isoformat(),
        "outcome":   "awaiting_human",
    })

    return {
        "requires_human":  True,
        "human_context":   human_context,
        "status":          "PENDING_HUMAN",
        "audit_trail":     audit,
    }
