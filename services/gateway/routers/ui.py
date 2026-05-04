"""
Gateway UI router -- server-side rendered HTMX UI.

Session-based auth (itsdangerous cookie). Separate from the JWT API auth.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Annotated, Any

from bson import ObjectId
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

import pathlib

templates = Jinja2Templates(directory=str(pathlib.Path(__file__).parent.parent / "templates"))

router = APIRouter(tags=["ui"])


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------

def _serialize_val(v: Any) -> Any:
    if isinstance(v, ObjectId):
        return str(v)
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, dict):
        return {k: _serialize_val(vv) for k, vv in v.items()}
    if isinstance(v, list):
        return [_serialize_val(item) for item in v]
    return v


def _serialize_doc(doc: dict) -> dict:
    out = {k: _serialize_val(v) for k, v in doc.items()}
    out["order_id"] = str(doc["_id"])
    return out


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

def _get_session_user(request: Request) -> str | None:
    return request.session.get("username")


def _redirect_to_login() -> RedirectResponse:
    return RedirectResponse("/login", status_code=302)


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if _get_session_user(request):
        return RedirectResponse("/orders", status_code=302)
    return templates.TemplateResponse("auth/login.html", {"request": request, "error": None})


@router.post("/login")
async def login_submit(
    request: Request,
    username: Annotated[str, Form()],
    password: Annotated[str, Form()],
):
    test_user = os.getenv("ERX_TEST_USER", "admin")
    test_pwd  = os.getenv("ERX_TEST_PASSWORD", "erx_test_2026")

    if username == test_user and password == test_pwd:
        request.session["username"] = username
        return RedirectResponse("/orders", status_code=302)

    return templates.TemplateResponse(
        "auth/login.html",
        {"request": request, "error": "Invalid username or password"},
        status_code=401,
    )


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


# ---------------------------------------------------------------------------
# UI routes
# ---------------------------------------------------------------------------

@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return RedirectResponse("/orders", status_code=302)


@router.get("/orders", response_class=HTMLResponse)
async def orders_list(request: Request, status: str | None = None):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
    except AttributeError:
        return templates.TemplateResponse("orders/index.html", {
            "request": request, "orders": [], "status_filter": status,
            "current_user": user, "active_page": "orders",
            "flash": {"type": "error", "message": "Database not ready -- please try again."},
        })

    query: dict[str, Any] = {}
    if status:
        query["status"] = status

    orders = []
    try:
        cursor = db["orders"].find(query).sort("created_at", -1).limit(50)
        async for doc in cursor:
            created = doc.get("created_at")
            orders.append({
                "order_id":     str(doc["_id"]),
                "status":       doc.get("status"),
                "drug_ndc":     doc.get("drug_ndc"),
                "patient_id":   str(doc.get("patient_id", "")),
                "errors_count": len(doc.get("errors") or []),
                "created_at":   created.isoformat() if isinstance(created, datetime) else str(created or ""),
            })
    except Exception:
        pass

    return templates.TemplateResponse("orders/index.html", {
        "request":       request,
        "orders":        orders,
        "status_filter": status,
        "current_user":  user,
        "active_page":   "review" if status == "PENDING_HUMAN" else "orders",
    })


@router.get("/orders/{order_id}", response_class=HTMLResponse)
async def order_detail(request: Request, order_id: str):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
        doc = await db["orders"].find_one({"_id": ObjectId(order_id)})
    except Exception:
        doc = None

    if not doc:
        return templates.TemplateResponse("orders/index.html", {
            "request": request, "orders": [], "status_filter": None,
            "current_user": user, "active_page": "orders",
            "flash": {"type": "error", "message": "Order not found"},
        })

    return templates.TemplateResponse("orders/detail.html", {
        "request":      request,
        "order":        _serialize_doc(doc),
        "current_user": user,
        "active_page":  "orders",
    })


@router.get("/orders/{order_id}/review", response_class=HTMLResponse)
async def order_review_get(request: Request, order_id: str):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
        doc = await db["orders"].find_one({"_id": ObjectId(order_id)})
    except Exception:
        doc = None

    if not doc:
        return RedirectResponse("/orders", status_code=302)

    return templates.TemplateResponse("orders/review.html", {
        "request":      request,
        "order":        _serialize_doc(doc),
        "current_user": user,
        "active_page":  "review",
    })


# ---------------------------------------------------------------------------
# Review submission -- session-protected so UI users don't need a JWT token
# ---------------------------------------------------------------------------

@router.post("/orders/{order_id}/review")
async def order_review_post(
    request: Request,
    order_id: str,
    decision: Annotated[str, Form()],
    reviewer_notes: Annotated[str, Form()] = "",
    override_notes: Annotated[str, Form()] = "",
):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    if decision not in ("APPROVED", "REJECTED", "OVERRIDDEN"):
        return JSONResponse({"error": "Invalid decision"}, status_code=400)

    try:
        db = request.app.state.motor_db
        doc = await db["orders"].find_one({"_id": ObjectId(order_id)})
    except Exception:
        doc = None

    if not doc:
        return RedirectResponse("/orders", status_code=302)

    override = {"notes": override_notes} if override_notes else {}
    await db["orders"].update_one(
        {"_id": ObjectId(order_id)},
        {"$set": {
            "human_decision": decision,
            "human_override": override,
            "reviewer_notes": reviewer_notes,
            "reviewed_by":    user,
            "reviewed_at":    datetime.utcnow(),
            "status":         "REVIEWING",
        }},
    )

    langgraph_app = getattr(request.app.state, "langgraph_app", None)
    mcp_clients   = getattr(request.app.state, "mcp_clients", None)
    if langgraph_app and mcp_clients:
        try:
            from orchestrator.main import resume_workflow
            await resume_workflow(
                app=langgraph_app,
                order_id=order_id,
                human_decision=decision,
                human_override=override,
                mcp_clients=mcp_clients,
            )
        except Exception:
            pass

    return RedirectResponse(f"/orders/{order_id}", status_code=303)


# ---------------------------------------------------------------------------
# HTMX partials
# ---------------------------------------------------------------------------

@router.get("/partials/orders", response_class=HTMLResponse)
async def partial_orders(request: Request, status: str | None = None):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)

    try:
        db = request.app.state.motor_db
    except AttributeError:
        return HTMLResponse("", status_code=503)

    query: dict[str, Any] = {}
    if status:
        query["status"] = status

    orders = []
    try:
        cursor = db["orders"].find(query).sort("created_at", -1).limit(50)
        async for doc in cursor:
            created = doc.get("created_at")
            orders.append({
                "order_id":     str(doc["_id"]),
                "status":       doc.get("status"),
                "drug_ndc":     doc.get("drug_ndc"),
                "patient_id":   str(doc.get("patient_id", "")),
                "errors_count": len(doc.get("errors") or []),
                "created_at":   created.isoformat() if isinstance(created, datetime) else str(created or ""),
            })
    except Exception:
        pass

    return templates.TemplateResponse("partials/order_row.html", {
        "request": request,
        "orders":  orders,
    })
