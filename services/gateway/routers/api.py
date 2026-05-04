"""
Gateway API router — JSON REST endpoints.

All routes except /health require a valid Bearer token.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Annotated, Any

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from services.gateway.auth import User, get_current_user

router = APIRouter(tags=["api"])

# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class OrderCreateRequest(BaseModel):
    patient_id:        str
    drug_ndc:          str
    prescriber_npi:    str
    provider_npi:      str | None = None
    pharmacy_ncpdp_id: str
    patient_state:     str
    days_supply:       int
    quantity:          float
    refills_requested: int = 0
    sig_text:          str | None = None


class ReviewRequest(BaseModel):
    decision:        str          # APPROVED | REJECTED | OVERRIDDEN
    override:        dict | None = None
    reviewer_notes:  str | None = None


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _db(request: Request):
    return request.app.state.motor_db


def _oid(val: str) -> ObjectId:
    try:
        return ObjectId(val)
    except Exception:
        raise HTTPException(status_code=400, detail=f"Invalid ObjectId: {val}")


def _serialize(doc: dict) -> dict:
    """Convert ObjectId fields to strings for JSON serialisation."""
    out = {}
    for k, v in doc.items():
        if isinstance(v, ObjectId):
            out[k] = str(v)
        elif isinstance(v, datetime):
            out[k] = v.isoformat()
        elif isinstance(v, dict):
            out[k] = _serialize(v)
        elif isinstance(v, list):
            out[k] = [_serialize(i) if isinstance(i, dict) else (str(i) if isinstance(i, ObjectId) else i) for i in v]
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------------------
# Health (no auth)
# ---------------------------------------------------------------------------

@router.get("/health")
async def health(request: Request) -> dict:
    mongo_status = "ok"
    try:
        await _db(request).command("ping")
    except Exception:
        mongo_status = "error"
    return {
        "service":   "gateway",
        "status":    "ok",
        "mongodb":   mongo_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_order(
    body:    OrderCreateRequest,
    request: Request,
    _user:   Annotated[User, Depends(get_current_user)],
) -> dict:
    db = _db(request)
    doc = body.model_dump()
    doc["orchestration_status"] = None
    doc["created_at"] = datetime.now(timezone.utc)
    doc["status"] = "PENDING"

    result = await db["orders"].insert_one(doc)
    order_id = str(result.inserted_id)

    return {"order_id": order_id, "status": "PENDING", "message": "Order queued"}


@router.get("/orders")
async def list_orders(
    request: Request,
    _user:   Annotated[User, Depends(get_current_user)],
    status_filter: str | None = Query(None, alias="status"),
    limit:   int = Query(50, le=200),
    skip:    int = Query(0, ge=0),
) -> list[dict]:
    db = _db(request)
    query: dict[str, Any] = {}
    if status_filter:
        query["status"] = status_filter

    cursor = db["orders"].find(query).sort("created_at", -1).skip(skip).limit(limit)
    orders = []
    async for doc in cursor:
        orders.append({
            "order_id":             str(doc["_id"]),
            "status":               doc.get("status"),
            "orchestration_status": doc.get("orchestration_status"),
            "created_at":           doc.get("created_at", "").isoformat() if isinstance(doc.get("created_at"), datetime) else str(doc.get("created_at", "")),
            "drug_ndc":             doc.get("drug_ndc"),
            "patient_id":           str(doc.get("patient_id", "")),
            "errors_count":         len(doc.get("errors", [])),
        })
    return orders


@router.get("/orders/{order_id}")
async def get_order(
    order_id: str,
    request:  Request,
    _user:    Annotated[User, Depends(get_current_user)],
) -> dict:
    db  = _db(request)
    doc = await db["orders"].find_one({"_id": _oid(order_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Order not found")
    return _serialize(doc)


@router.post("/orders/{order_id}/review")
async def review_order(
    order_id: str,
    body:     ReviewRequest,
    request:  Request,
    _user:    Annotated[User, Depends(get_current_user)],
) -> dict:
    if body.decision not in ("APPROVED", "REJECTED", "OVERRIDDEN"):
        raise HTTPException(status_code=400, detail="decision must be APPROVED, REJECTED, or OVERRIDDEN")

    db  = _db(request)
    doc = await db["orders"].find_one({"_id": _oid(order_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Order not found")

    # Inject human decision into the order document so the orchestrator can pick it up
    await db["orders"].update_one(
        {"_id": _oid(order_id)},
        {"$set": {
            "human_decision":  body.decision,
            "human_override":  body.override or {},
            "reviewer_notes":  body.reviewer_notes or "",
            "reviewed_at":     datetime.now(timezone.utc),
            "status":          "REVIEWING",
        }},
    )

    # Resume the LangGraph workflow if the compiled app is available
    app_state = getattr(request.app.state, "langgraph_app", None)
    mcp_clients = getattr(request.app.state, "mcp_clients", None)

    if app_state and mcp_clients:
        try:
            from orchestrator.main import resume_workflow
            await resume_workflow(
                app=app_state,
                order_id=order_id,
                human_decision=body.decision,
                human_override=body.override or {},
                mcp_clients=mcp_clients,
            )
        except Exception as exc:
            # Log but don't fail — the orchestrator will pick it up via change stream
            import logging
            logging.getLogger(__name__).warning("review_resume_failed order=%s err=%s", order_id, exc)

    return {"order_id": order_id, "status": "RESUMED", "decision": body.decision}


@router.get("/orders/{order_id}/stream")
async def stream_order(
    order_id: str,
    request:  Request,
    _user:    Annotated[User, Depends(get_current_user)],
) -> StreamingResponse:
    """SSE stream: emits status_update events as the order progresses."""
    db = _db(request)

    async def event_generator():
        pipeline = [{"$match": {"documentKey._id": _oid(order_id)}}]
        async with db["orders"].watch(pipeline, full_document="updateLookup") as stream:
            async for change in stream:
                full = change.get("fullDocument") or {}
                data = {
                    "status":    full.get("status"),
                    "node":      full.get("orchestration_status"),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                import json
                yield f"event: status_update\ndata: {json.dumps(data)}\n\n"
                # Stop streaming once terminal state reached
                if full.get("status") in ("APPROVED", "DENIED", "ERROR"):
                    break

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":    "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
