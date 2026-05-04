"""
eRx Platform - Orchestrator entry point.

Watches MongoDB Change Streams for inbound eRx orders and routes them
through the LangGraph StateGraph.
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime

from shared.db import init_db, close_db
from shared.logging import configure_logging
from shared.mcp_client import build_mcp_clients
from orchestrator.graph import create_app, ErxState

log = configure_logging("orchestrator")

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "erx_platform")


# ---------------------------------------------------------------------------
# Claim helper - prevents duplicate processing
# ---------------------------------------------------------------------------

async def claim_order(db, order_id: str) -> dict | None:
    """
    Atomically claim an order for processing.

    Returns the order document if claimed, None if already claimed by another worker.
    """
    from pymongo import ReturnDocument
    from bson import ObjectId

    result = await db["orders"].find_one_and_update(
        {"_id": ObjectId(order_id), "orchestration_status": {"$in": [None, "PENDING"]}},
        {"$set": {
            "orchestration_status": "CLAIMED",
            "orchestration_claimed_at": datetime.utcnow(),
        }},
        return_document=ReturnDocument.AFTER,
    )
    return result


async def unclaim_order(db, order_id: str, error: str) -> None:
    """Reset orchestration_status to FAILED so the order can be retried."""
    from bson import ObjectId
    await db["orders"].update_one(
        {"_id": ObjectId(order_id)},
        {"$set": {
            "orchestration_status": "FAILED",
            "orchestration_error": error,
            "orchestration_failed_at": datetime.utcnow(),
        }},
    )


# ---------------------------------------------------------------------------
# Workflow runner
# ---------------------------------------------------------------------------

async def run_workflow(
    app,
    db,
    mcp_clients: dict,
    order_id: str,
    order_doc: dict,
) -> None:
    """Run the full eRx workflow for one order as a background asyncio task."""
    log.info("orchestrator.workflow.start", order_id=order_id)

    claimed = await claim_order(db, order_id)
    if claimed is None:
        log.info("orchestrator.workflow.already_claimed", order_id=order_id)
        return

    raw_event: dict = {
        "patient_id":        str(order_doc.get("patient_id", "")),
        "drug_ndc":          order_doc.get("drug_ndc", ""),
        "prescriber_npi":    order_doc.get("prescriber_npi", ""),
        "provider_npi":      order_doc.get("provider_npi"),
        "pharmacy_ncpdp_id": order_doc.get("pharmacy_ncpdp_id", ""),
        "patient_state":     order_doc.get("patient_state", ""),
        "days_supply":       order_doc.get("days_supply"),
        "quantity":          order_doc.get("quantity"),
        "refills_requested": order_doc.get("refills_requested", 0),
        "is_compounding":    order_doc.get("is_compounding", False),
        "sig_text":          order_doc.get("sig_text"),
        "message_id":        order_doc.get("message_id"),
    }

    initial_state: ErxState = {
        "order_id":           order_id,
        "raw_event":          raw_event,
        "patient":            None,
        "provider":           None,
        "prescriber":         None,
        "drug":               None,
        "sig":                None,
        "eligibility":        None,
        "prior_auth":         None,
        "pharmacy":           None,
        "drug_interactions":  [],
        "errors":             [],
        "audit_trail":        [],
        "sop_flags":          [],
        "requires_pa":        False,
        "requires_supervisor": False,
        "status":             "PROCESSING",
        "requires_human":     False,
        "human_context":      None,
        "human_decision":     None,
        "human_input":        None,
        "human_override":     None,
        "agent_confidences":  {},
        "sop_context":        {},
        "plan":               {},
        "order_classification": {},
    }

    config = {
        "configurable": {
            "thread_id":   order_id,
            "mcp_clients": mcp_clients,
        }
    }

    try:
        final_state = await app.ainvoke(initial_state, config=config)
        final_status = final_state.get("status", "UNKNOWN")

        from bson import ObjectId
        await db["orders"].update_one(
            {"_id": ObjectId(order_id)},
            {"$set": {
                "orchestration_status": final_status,
                "orchestration_completed_at": datetime.utcnow(),
                "status": final_status,
                "errors": final_state.get("errors", []),
                "audit_trail": final_state.get("audit_trail", []),
                "agent_confidences": final_state.get("agent_confidences", {}),
                "sop_flags": final_state.get("sop_flags", []),
                "requires_human": final_state.get("requires_human", False),
                "requires_pa": final_state.get("requires_pa", False),
                "requires_supervisor": final_state.get("requires_supervisor", False),
            }},
        )

        log.info(
            "orchestrator.workflow.complete",
            order_id=order_id,
            status=final_status,
            errors=len(final_state.get("errors") or []),
        )

    except Exception as exc:
        log.error("orchestrator.workflow.error", order_id=order_id, error=str(exc))
        await unclaim_order(db, order_id, str(exc))


# ---------------------------------------------------------------------------
# Human review resume
# ---------------------------------------------------------------------------

async def resume_workflow(
    app,
    order_id: str,
    human_decision: str,
    human_override: dict | None,
    mcp_clients: dict,
) -> dict:
    """
    Resume a workflow interrupted at supervisor_review.

    Called by the gateway when a human submits their review decision.
    human_decision: "APPROVED", "REJECTED", or "OVERRIDDEN"
    """
    config = {
        "configurable": {
            "thread_id":   order_id,
            "mcp_clients": mcp_clients,
        }
    }

    resume_state: dict = {
        "human_decision": human_decision,
        "human_override": human_override or {},
        "requires_human": False,
    }

    final_state = await app.ainvoke(resume_state, config=config)
    return final_state


# ---------------------------------------------------------------------------
# Change Stream watcher
# ---------------------------------------------------------------------------

async def watch_orders(app, db, mcp_clients: dict) -> None:
    """
    Watch orders collection for inserts and dispatch workflows.

    Stores a resume token in orchestrator_state so the watcher survives
    container restarts without missing events.
    """
    log.info("orchestrator.watcher.starting")

    state_doc = await db["orchestrator_state"].find_one({"_id": "change_stream_token"})
    resume_token = state_doc.get("token") if state_doc else None

    pipeline = [{"$match": {"operationType": "insert"}}]
    stream_opts: dict = {}
    if resume_token:
        stream_opts["resume_after"] = resume_token
        log.info("orchestrator.watcher.resuming", token=resume_token)

    # Limit concurrent LLM-calling workflows to stay within token rate limits.
    semaphore = asyncio.Semaphore(3)

    async def run_with_semaphore(order_id, order_doc):
        async with semaphore:
            await run_workflow(app, db, mcp_clients, order_id, order_doc)

    async with db["orders"].watch(pipeline, **stream_opts) as stream:
        log.info("orchestrator.watcher.ready")
        async for change in stream:
            order_doc = change.get("fullDocument", {})
            order_id = str(change["documentKey"]["_id"])

            log.info("orchestrator.order_received", order_id=order_id)

            asyncio.create_task(
                run_with_semaphore(order_id, order_doc)
            )

            await db["orchestrator_state"].update_one(
                {"_id": "change_stream_token"},
                {"$set": {"token": stream.resume_token}},
                upsert=True,
            )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

async def main() -> None:
    db = await init_db()
    log.info("orchestrator.started", mongodb=MONGODB_URL, db=DB_NAME)

    mcp_clients = build_mcp_clients()
    app = await create_app(MONGODB_URL, DB_NAME)

    try:
        await watch_orders(app, db, mcp_clients)
    except KeyboardInterrupt:
        log.info("orchestrator.shutdown")
    except Exception as exc:
        log.error("orchestrator.fatal", error=str(exc))
        sys.exit(1)
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
