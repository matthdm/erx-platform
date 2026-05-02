"""
eRx Platform — FastAPI Gateway

Serves:
  /           HTMX UI (Jinja2 templates)
  /api/*      JSON REST endpoints
  /stream/*   Server-Sent Events (MongoDB Change Streams)
  /health     Health check
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from shared.db import close_db, init_db
from shared.logging import configure_logging

log = configure_logging("gateway")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    log.info("gateway.started", port=8000)
    yield
    await close_db()


app = FastAPI(title="eRx Platform", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="services/gateway/static"), name="static")
templates = Jinja2Templates(directory="services/gateway/templates")


@app.get("/health")
async def health() -> dict:
    return {"service": "gateway", "status": "ok"}


# TODO: import and include routers
# from services.gateway.routers import api, ui
# app.include_router(api.router, prefix="/api")
# app.include_router(ui.router)
