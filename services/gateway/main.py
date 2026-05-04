"""
eRx Platform — FastAPI Gateway

Serves:
  /auth/*     JWT auth (token endpoint)
  /api/*      JSON REST endpoints (Bearer-protected)
  /           HTMX UI (Jinja2 templates)
  /health     Health check (no auth)
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from motor.motor_asyncio import AsyncIOMotorClient
from starlette.middleware.sessions import SessionMiddleware

from shared.db import close_db, init_db
from shared.logging import configure_logging, set_log_db

log = configure_logging("gateway")

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DB_NAME     = os.getenv("DB_NAME", "erx_platform")
SECRET_KEY  = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio

    # Motor client for direct queries in the gateway (UI/API routes)
    motor_client = AsyncIOMotorClient(MONGODB_URL)
    app.state.motor_db = motor_client[DB_NAME]

    # Beanie + shared models — retry for up to 30 s so containers can start in any order
    for attempt in range(6):
        try:
            await init_db()
            log.info("gateway.db_ready")
            break
        except Exception as exc:
            if attempt == 5:
                log.error("gateway.db_failed_permanently", error=str(exc))
                # Continue anyway — health endpoint will show mongo=error
            else:
                log.warning("gateway.db_not_ready", attempt=attempt + 1, error=str(exc))
                await asyncio.sleep(5)

    # Enable MongoDB log sink now that the DB is ready
    set_log_db(app.state.motor_db)

    # Build MCP clients and compile LangGraph app (non-fatal — gateway still serves the UI
    # without the orchestrator in edge cases where agents are down)
    try:
        from shared.mcp_client import McpAgentClient
        from orchestrator.graph import create_app as build_langgraph_app

        mcp_urls = {
            "patient":     os.getenv("MCP_PATIENT_URL",     "http://localhost:8101/sse"),
            "provider":    os.getenv("MCP_PROVIDER_URL",    "http://localhost:8102/sse"),
            "prescriber":  os.getenv("MCP_PRESCRIBER_URL",  "http://localhost:8103/sse"),
            "orders":      os.getenv("MCP_ORDERS_URL",      "http://localhost:8104/sse"),
            "drug":        os.getenv("MCP_DRUG_URL",        "http://localhost:8105/sse"),
            "sig":         os.getenv("MCP_SIG_URL",         "http://localhost:8106/sse"),
            "pharmacy":    os.getenv("MCP_PHARMACY_URL",    "http://localhost:8107/sse"),
            "eligibility": os.getenv("MCP_ELIGIBILITY_URL", "http://localhost:8108/sse"),
            "prior_auth":  os.getenv("MCP_PRIOR_AUTH_URL",  "http://localhost:8109/sse"),
        }
        app.state.mcp_clients = {name: McpAgentClient(url) for name, url in mcp_urls.items()}
        app.state.langgraph_app = await build_langgraph_app(MONGODB_URL, DB_NAME)
        log.info("gateway.langgraph_ready")
    except Exception as exc:
        log.warning("gateway.langgraph_unavailable", error=str(exc))
        app.state.mcp_clients = None
        app.state.langgraph_app = None

    log.info("gateway.started", port=8000)
    yield

    motor_client.close()
    await close_db()


app = FastAPI(title="eRx Platform Gateway", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# Static files (CSS, icons)
import pathlib
static_dir = pathlib.Path(__file__).parent / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

templates = Jinja2Templates(directory=str(pathlib.Path(__file__).parent / "templates"))

# -- Routers --

from services.gateway.auth import router as auth_router
from services.gateway.routers.api import router as api_router

app.include_router(auth_router, prefix="/auth")
app.include_router(api_router, prefix="/api")

# UI router -- included after Chunk D templates are created
try:
    from services.gateway.routers.ui import router as ui_router
    app.include_router(ui_router)
except ImportError:
    pass
