"""
Gateway UI router -- server-side rendered HTMX UI.

Session-based auth (itsdangerous cookie). Separate from the JWT API auth.
"""

from __future__ import annotations

import os
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Annotated, Any

from bson import ObjectId
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

import pathlib

templates = Jinja2Templates(directory=str(pathlib.Path(__file__).parent.parent / "templates"))

router = APIRouter(tags=["ui"])


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------

def _parse_flag(flag: Any) -> Any:
    """Normalize a sop_flag entry.

    Flags stored as Python repr strings (e.g. "{'code': 'X', ...}") are
    parsed back to dicts so Jinja2 can use ``flag is mapping`` correctly.
    """
    if isinstance(flag, dict):
        return flag
    if isinstance(flag, str) and flag.startswith("{"):
        import ast
        try:
            parsed = ast.literal_eval(flag)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return flag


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


def _base_ctx(request: Request, **kwargs) -> dict:
    """Build base template context with sidebar counts."""
    ctx: dict[str, Any] = {
        "current_user":     _get_session_user(request),
        "active_page":      None,
        "active_domain":    None,
        "pending_count":    None,
        "pa_pending_count": None,
        "drug_alert_count": None,
    }
    ctx.update(kwargs)
    return ctx


async def _sidebar_counts(db) -> dict:
    """Fetch live sidebar badge counts."""
    try:
        pending  = await db["orders"].count_documents({"status": "PENDING_HUMAN"})
        pa_pend  = await db["prior_auths"].count_documents({"status": "PENDING"})
        return {"pending_count": pending or None, "pa_pending_count": pa_pend or None}
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if _get_session_user(request):
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context={"error": None},
    )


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
        return RedirectResponse("/dashboard", status_code=302)

    return templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context={"error": "Invalid username or password"},
        status_code=401,
    )


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


# ---------------------------------------------------------------------------
# Root redirect
# ---------------------------------------------------------------------------

@router.get("/", response_class=HTMLResponse)
async def root(request: Request):
    if _get_session_user(request):
        return RedirectResponse("/dashboard", status_code=302)
    return RedirectResponse("/login", status_code=302)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
    except AttributeError:
        db = None

    metrics = {}
    orders  = []

    if db is not None:
        try:
            today_start = datetime.combine(date.today(), datetime.min.time())
            metrics["processed_today"] = await db["orders"].count_documents(
                {"status": {"$in": ["APPROVED","DENIED"]}, "created_at": {"$gte": today_start}})
            metrics["active_orders"] = await db["orders"].count_documents(
                {"status": {"$in": ["PENDING","PROCESSING","REVIEWING"]}})
            metrics["pa_pending"] = await db["prior_auths"].count_documents({"status": "PENDING"})
            pipeline = [{"$match": {"processing_ms": {"$exists": True}}},
                        {"$group": {"_id": None, "avg": {"$avg": "$processing_ms"}}}]
            res = await db["orders"].aggregate(pipeline).to_list(1)
            metrics["avg_process_ms"] = round(res[0]["avg"]) if res else 0
        except Exception:
            pass

        try:
            async for doc in db["orders"].find({}).sort("created_at", -1).limit(8):
                created = doc.get("created_at")
                orders.append({
                    "order_id":     str(doc["_id"]),
                    "status":       doc.get("status"),
                    "drug_ndc":     doc.get("drug_ndc"),
                    "patient_id":   str(doc.get("patient_id", "")),
                    "patient_name": doc.get("patient_name"),
                    "current_agent": doc.get("current_agent"),
                    "created_at":   created.isoformat() if isinstance(created, datetime) else str(created or ""),
                })
        except Exception:
            pass

    sidebar = await _sidebar_counts(db) if db is not None else {}

    return templates.TemplateResponse(
        request=request,
        name="dashboard/index.html",
        context={**_base_ctx(request, active_page="dashboard"), **sidebar,
                 "metrics": metrics, "orders": orders},
    )


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

@router.get("/orders", response_class=HTMLResponse)
async def orders_list(request: Request, status: str | None = None):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
    except AttributeError:
        return templates.TemplateResponse(
            request=request,
            name="orders/index.html",
            context={**_base_ctx(request, active_page="orders"), "orders": [],
                     "status_filter": status,
                     "flash": {"type": "error", "message": "Database not ready."}},
        )

    query: dict[str, Any] = {}
    if status:
        query["status"] = status

    orders = []
    try:
        async for doc in db["orders"].find(query).sort("created_at", -1).limit(50):
            created = doc.get("created_at")
            orders.append({
                "order_id":     str(doc["_id"]),
                "status":       doc.get("status"),
                "drug_ndc":     doc.get("drug_ndc"),
                "patient_id":   str(doc.get("patient_id", "")),
                "patient_name": doc.get("patient_name"),
                "current_agent": doc.get("current_agent"),
                "errors_count": len(doc.get("errors") or []),
                "created_at":   created.isoformat() if isinstance(created, datetime) else str(created or ""),
            })
    except Exception:
        pass

    sidebar = await _sidebar_counts(db)

    return templates.TemplateResponse(
        request=request,
        name="orders/index.html",
        context={**_base_ctx(request, active_page="orders"), **sidebar,
                 "orders": orders, "status_filter": status},
    )


@router.get("/orders/{order_id}", response_class=HTMLResponse)
async def order_detail(request: Request, order_id: str):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db  = request.app.state.motor_db
        doc = await db["orders"].find_one({"_id": ObjectId(order_id)})
    except Exception:
        doc = None

    if not doc:
        return templates.TemplateResponse(
            request=request,
            name="orders/index.html",
            context={**_base_ctx(request, active_page="orders"), "orders": [],
                     "status_filter": None,
                     "flash": {"type": "error", "message": "Order not found"}},
        )

    audit_entries = []
    try:
        async for entry in db["audit_log"].find({"order_id": ObjectId(order_id)}).sort("ts", 1).limit(20):
            audit_entries.append(_serialize_doc(entry))
    except Exception:
        pass

    sidebar = await _sidebar_counts(db)

    return templates.TemplateResponse(
        request=request,
        name="orders/detail.html",
        context={**_base_ctx(request, active_page="orders", active_domain="order_detail"), **sidebar,
                 "order": _serialize_doc(doc), "audit_entries": audit_entries},
    )


@router.get("/orders/{order_id}/review", response_class=HTMLResponse)
async def order_review_get(request: Request, order_id: str):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db  = request.app.state.motor_db
        doc = await db["orders"].find_one({"_id": ObjectId(order_id)})
    except Exception:
        doc = None

    if not doc:
        return RedirectResponse("/orders", status_code=302)

    drug = None
    try:
        drug_doc = await db["drugs"].find_one({"ndc": doc.get("drug_ndc")})
        if drug_doc:
            drug = _serialize_doc(drug_doc)
    except Exception:
        pass

    allergies = []
    try:
        patient_doc = await db["patients"].find_one({"_id": ObjectId(str(doc.get("patient_id", "")))})
        if patient_doc:
            allergies = patient_doc.get("allergies") or []
    except Exception:
        pass

    sidebar = await _sidebar_counts(db)

    order_data = _serialize_doc(doc)
    # Normalize sop_flags — strings stored as Python repr get parsed back to dicts
    order_data["sop_flags"] = [_parse_flag(f) for f in order_data.get("sop_flags") or []]

    return templates.TemplateResponse(
        request=request,
        name="orders/review.html",
        context={**_base_ctx(request, active_page="orders"), **sidebar,
                 "order": order_data, "drug": drug, "allergies": allergies},
    )


# ---------------------------------------------------------------------------
# Review submission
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
        db  = request.app.state.motor_db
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
# Agent Monitor
# ---------------------------------------------------------------------------

@router.get("/agents", response_class=HTMLResponse)
async def agents_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
    except AttributeError:
        db = None

    active_orders = []
    if db is not None:
        try:
            async for doc in db["orders"].find(
                {"status": {"$in": ["PROCESSING","REVIEWING"]}}).sort("created_at", -1).limit(10):
                orch = str(doc.get("orchestration_status") or "")
                active_orders.append({
                    "order_id":     str(doc["_id"]),
                    "status":       doc.get("status", "PENDING"),
                    "pipeline_state": doc.get("pipeline_state") or {},
                    "active_stage": _NODE_TO_STAGE.get(orch, ""),
                    "elapsed":      _elapsed(doc.get("created_at")),
                    "errors_count": len(doc.get("errors", [])),
                    "drug_ndc":     doc.get("drug_ndc", ""),
                })
        except Exception:
            pass

    sidebar = await _sidebar_counts(db) if db is not None else {}

    return templates.TemplateResponse(
        request=request,
        name="agents/index.html",
        context={**_base_ctx(request, active_page="agents"), **sidebar,
                 "active_orders": active_orders},
    )


# ---------------------------------------------------------------------------
# Log Viewer
# ---------------------------------------------------------------------------

@router.get("/logs", response_class=HTMLResponse)
async def logs_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()

    try:
        db = request.app.state.motor_db
    except AttributeError:
        db = None

    sidebar = await _sidebar_counts(db) if db is not None else {}

    return templates.TemplateResponse(
        request=request,
        name="logs/index.html",
        context={**_base_ctx(request, active_page="logs"), **sidebar},
    )


# ---------------------------------------------------------------------------
# Domain viewers
# ---------------------------------------------------------------------------

@router.get("/patients", response_class=HTMLResponse)
async def patients_page(request: Request, q: str | None = None):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    query: dict = {}
    if q:
        query = {"$or": [{"name.last":  {"$regex": q, "$options": "i"}},
                         {"name.first": {"$regex": q, "$options": "i"}}]}
    patients = []
    try:
        async for p in db["patients"].find(query).limit(30):
            patients.append(_serialize_doc(p))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/patient.html",
        context={**_base_ctx(request, active_domain="patient"), **sidebar,
                 "patients": patients, "q": q})


@router.get("/providers", response_class=HTMLResponse)
async def providers_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    providers = []
    try:
        async for p in db["providers"].find({}).limit(50):
            providers.append(_serialize_doc(p))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/provider.html",
        context={**_base_ctx(request, active_domain="provider"), **sidebar,
                 "providers": providers})


@router.get("/prescribers", response_class=HTMLResponse)
async def prescribers_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    prescribers = []
    try:
        async for p in db["prescribers"].find({}).limit(50):
            prescribers.append(_serialize_doc(p))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/prescriber.html",
        context={**_base_ctx(request, active_domain="prescriber"), **sidebar,
                 "prescribers": prescribers})


@router.get("/drugs", response_class=HTMLResponse)
async def drugs_page(request: Request, q: str | None = None):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    query: dict = {}
    if q:
        query = {"$or": [{"ndc": {"$regex": q, "$options": "i"}},
                         {"brand_name": {"$regex": q, "$options": "i"}},
                         {"generic_name": {"$regex": q, "$options": "i"}}]}
    drugs = []
    try:
        async for d in db["drugs"].find(query).limit(50):
            drugs.append(_serialize_doc(d))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/drug.html",
        context={**_base_ctx(request, active_domain="drug"), **sidebar,
                 "drugs": drugs, "q": q})


@router.get("/sigs", response_class=HTMLResponse)
async def sigs_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    sigs = []
    try:
        async for s in db["sigs"].find({}).limit(50):
            sigs.append(_serialize_doc(s))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/sig.html",
        context={**_base_ctx(request, active_domain="sig"), **sidebar,
                 "sigs": sigs})


@router.get("/pharmacy", response_class=HTMLResponse)
async def pharmacy_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    pharmacies = []
    try:
        async for p in db["pharmacies"].find({}).limit(50):
            pharmacies.append(_serialize_doc(p))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/pharmacy.html",
        context={**_base_ctx(request, active_domain="pharmacy"), **sidebar,
                 "pharmacies": pharmacies})


@router.get("/eligibility", response_class=HTMLResponse)
async def eligibility_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    checks = []
    try:
        async for c in db["eligibility_checks"].find({}).sort("created_at", -1).limit(50):
            checks.append(_serialize_doc(c))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/eligibility.html",
        context={**_base_ctx(request, active_domain="eligibility"), **sidebar,
                 "checks": checks})


@router.get("/prior-auth", response_class=HTMLResponse)
async def prior_auth_page(request: Request):
    user = _get_session_user(request)
    if not user:
        return _redirect_to_login()
    db = request.app.state.motor_db
    pa_groups: dict[str, list] = defaultdict(list)
    try:
        async for pa in db["prior_auths"].find({}).sort("created_at", -1).limit(100):
            status = pa.get("status", "PENDING")
            pa_groups[status].append(_serialize_doc(pa))
    except Exception:
        pass
    sidebar = await _sidebar_counts(db)
    return templates.TemplateResponse(request=request, name="domains/prior_auth.html",
        context={**_base_ctx(request, active_domain="prior_auth"), **sidebar,
                 "pa_groups": {k: list(v) for k, v in pa_groups.items()},
                 "PENDING": pa_groups["PENDING"],
                 "APPROVED": pa_groups["APPROVED"],
                 "DENIED": pa_groups["DENIED"]})


# ---------------------------------------------------------------------------
# HTMX partials
# ---------------------------------------------------------------------------

@router.get("/partials/orders", response_class=HTMLResponse)
async def partial_orders(request: Request, status: str | None = None, limit: int = 50):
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
        async for doc in db["orders"].find(query).sort("created_at", -1).limit(limit):
            created = doc.get("created_at")
            orders.append({
                "order_id":     str(doc["_id"]),
                "status":       doc.get("status"),
                "drug_ndc":     doc.get("drug_ndc"),
                "patient_id":   str(doc.get("patient_id", "")),
                "patient_name": doc.get("patient_name"),
                "current_agent": doc.get("current_agent"),
                "errors_count": len(doc.get("errors") or []),
                "created_at":   created.isoformat() if isinstance(created, datetime) else str(created or ""),
            })
    except Exception:
        pass

    return templates.TemplateResponse(
        request=request,
        name="partials/order_row.html",
        context={"orders": orders},
    )


@router.get("/partials/metrics", response_class=HTMLResponse)
async def partial_metrics(request: Request):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)
    try:
        db = request.app.state.motor_db
    except AttributeError:
        return HTMLResponse("", status_code=503)

    today_start = datetime.combine(date.today(), datetime.min.time())
    processed   = 0
    active       = 0
    pa_pending   = 0
    try:
        processed  = await db["orders"].count_documents(
            {"status": {"$in": ["APPROVED","DENIED"]}, "created_at": {"$gte": today_start}})
        active     = await db["orders"].count_documents(
            {"status": {"$in": ["PENDING","PROCESSING","REVIEWING"]}})
        pa_pending = await db["prior_auths"].count_documents({"status": "PENDING"})
    except Exception:
        pass

    return templates.TemplateResponse(request=request, name="partials/metrics.html",
        context={"processed": processed, "active": active, "pa_pending": pa_pending})


# Maps any orchestration_status value -> canonical stage name
_NODE_TO_STAGE: dict[str, str] = {
    "patient":          "patient",    "patient_node":     "patient",    "mcp-patient":   "patient",
    "provider":         "provider",   "provider_node":    "provider",   "mcp-provider":  "provider",
    "prescriber":       "prescriber", "prescriber_node":  "prescriber", "mcp-prescriber":"prescriber",
    "drug":             "drug",       "drug_node":        "drug",       "mcp-drug":      "drug",
    "sig":              "sig",        "sig_node":         "sig",        "mcp-sig":       "sig",
    "eligibility":      "eligibility","eligibility_node": "eligibility","mcp-eligibility":"eligibility",
    "prior_auth":       "prior_auth", "prior_auth_node":  "prior_auth", "mcp-prior-auth":"prior_auth",
    "pharmacy":         "pharmacy",   "pharmacy_node":    "pharmacy",   "mcp-pharmacy":  "pharmacy",
    "human_review":     "prior_auth",
}

def _elapsed(created_at) -> str:
    if not isinstance(created_at, datetime):
        return ""
    now = datetime.now(timezone.utc)
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    s = int((now - created_at).total_seconds())
    if s < 60:   return f"{s}s"
    if s < 3600: return f"{s // 60}m"
    return f"{s // 3600}h {(s % 3600) // 60}m"


@router.get("/partials/active-workflows", response_class=HTMLResponse)
async def partial_active_workflows(request: Request):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)
    try:
        db = request.app.state.motor_db
    except AttributeError:
        return HTMLResponse("", status_code=503)

    active_orders = []
    try:
        query = {"status": {"$in": ["PENDING","PROCESSING","REVIEWING"]}}
        async for doc in db["orders"].find(query).sort("created_at", -1).limit(15):
            orch = str(doc.get("orchestration_status") or "")
            active_orders.append({
                "order_id":     str(doc["_id"]),
                "status":       doc.get("status", "PENDING"),
                "pipeline_state": doc.get("pipeline_state") or {},
                "active_stage": _NODE_TO_STAGE.get(orch, ""),
                "elapsed":      _elapsed(doc.get("created_at")),
                "errors_count": len(doc.get("errors", [])),
                "drug_ndc":     doc.get("drug_ndc", ""),
            })
    except Exception:
        pass

    return templates.TemplateResponse(request=request, name="partials/active_workflows.html",
        context={"active_orders": active_orders})


@router.get("/partials/agents-health")
async def partial_agents_health(request: Request):
    """Session-auth agent health probe -- uses raw TCP to avoid SSE hang."""
    user = _get_session_user(request)
    if not user:
        return JSONResponse([], status_code=401)

    import asyncio

    AGENTS = [
        ("patient",     "erx-mcp-patient",     8101),
        ("provider",    "erx-mcp-provider",     8102),
        ("prescriber",  "erx-mcp-prescriber",   8103),
        ("orders",      "erx-mcp-orders",       8104),
        ("drug",        "erx-mcp-drug",         8105),
        ("sig",         "erx-mcp-sig",          8106),
        ("pharmacy",    "erx-mcp-pharmacy",     8107),
        ("eligibility", "erx-mcp-eligibility",  8108),
        ("prior_auth",  "erx-mcp-prior-auth",   8109),
    ]

    async def _tcp_probe(name: str, host: str, port: int) -> dict:
        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=2.0
            )
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            return {"name": name, "port": str(port), "status": "running"}
        except Exception:
            return {"name": name, "port": str(port), "status": "down"}

    results = await asyncio.gather(
        *[_tcp_probe(name, host, port) for name, host, port in AGENTS]
    )
    return JSONResponse(list(results))


@router.get("/partials/logs")
async def partial_logs(
    request: Request,
    level:   str | None = None,
    service: str | None = None,
    q:       str | None = None,
    limit:   int = 100,
):
    """Session-auth log feed — reads from app_logs collection."""
    user = _get_session_user(request)
    if not user:
        return JSONResponse([], status_code=401)

    try:
        db = request.app.state.motor_db
    except AttributeError:
        return JSONResponse([], status_code=503)

    query: dict[str, Any] = {}
    if level:
        query["level"] = level.upper()
    if service:
        query["service"] = service
    if q:
        query["$text"] = {"$search": q}

    logs: list[dict] = []
    try:
        async for doc in db["app_logs"].find(query).sort("ts", -1).limit(min(limit, 200)):
            ts = doc.get("ts")
            logs.append({
                "ts":      ts.isoformat() if isinstance(ts, datetime) else str(ts or ""),
                "level":   doc.get("level", "INFO"),
                "service": doc.get("service", ""),
                "event":   doc.get("event", ""),
                **{k: v for k, v in doc.items()
                   if k not in ("_id", "ts", "level", "service", "event")},
            })
    except Exception:
        pass

    return JSONResponse(logs)


@router.get("/api/events")
async def api_events(request: Request):
    user = _get_session_user(request)
    if not user:
        return HTMLResponse("", status_code=401)

    async def event_generator():
        try:
            db = request.app.state.motor_db
        except AttributeError:
            return
        pipeline = [{"$match": {"operationType": {"$in": ["insert", "update"]}}}]
        try:
            async with db["orders"].watch(pipeline) as stream:
                async for change in stream:
                    if await request.is_disconnected():
                        break
                    doc_id = str(change.get("documentKey", {}).get("_id", ""))
                    op     = change.get("operationType", "update")
                    update = change.get("updateDescription", {}) or {}
                    fields = list((update.get("updatedFields") or {}).keys())
                    status = (update.get("updatedFields") or {}).get("status", "")
                    data   = f"id:{doc_id} op:{op} status:{status} fields:{','.join(fields[:4])}"
                    yield ("data: " + data + chr(10) + chr(10))
        except Exception:
            pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
