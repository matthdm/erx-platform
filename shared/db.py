"""
eRx Platform — MongoDB connection and Beanie initialization.

Usage (call once at service startup):
    from shared.db import init_db, close_db

    @app.on_event("startup")
    async def startup():
        await init_db()

    @app.on_event("shutdown")
    async def shutdown():
        await close_db()

Then anywhere in the service:
    from shared.db import get_db
    db = await get_db()
    # or just use Beanie models directly — they don't need db after init
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pydantic_settings import BaseSettings
from beanie import init_beanie

# Allow schemas/ to be imported regardless of working directory
sys.path.insert(0, str(Path(__file__).parent.parent / "schemas"))

from canonical_schemas import (  # noqa: E402
    Patient,
    Provider,
    Prescriber,
    Drug,
    SigRecord,
    Order,
    Pharmacy,
    EligibilityCheck,
    PriorAuth,
    StateSopModule,
    AuditLog,
)


class DBSettings(BaseSettings):
    MONGODB_URL: str = "mongodb://localhost:27017"
    DB_NAME: str = "erx_platform"

    model_config = {"env_file": ".env", "extra": "ignore"}


# All Beanie document models — order matters for dependency resolution
ALL_DOCUMENT_MODELS = [
    Patient,
    Provider,
    Prescriber,
    Drug,
    SigRecord,
    Order,
    Pharmacy,
    EligibilityCheck,
    PriorAuth,
    StateSopModule,
    AuditLog,
]

_client: Optional[AsyncIOMotorClient] = None  # type: ignore[type-arg]
_db: Optional[AsyncIOMotorDatabase] = None  # type: ignore[type-arg]


async def init_db(
    mongodb_url: str | None = None,
    db_name: str | None = None,
) -> AsyncIOMotorDatabase:  # type: ignore[type-arg]
    """
    Connect to MongoDB and initialize Beanie.
    Call once at service startup. Safe to call multiple times (no-op after first).
    """
    global _client, _db

    if _db is not None:
        return _db  # already initialized

    settings = DBSettings()
    url = mongodb_url or settings.MONGODB_URL
    name = db_name or settings.DB_NAME

    _client = AsyncIOMotorClient(
        url,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
    )
    _db = _client[name]

    await init_beanie(database=_db, document_models=ALL_DOCUMENT_MODELS, skip_indexes=True)  # type: ignore[arg-type]
    return _db


async def get_db() -> AsyncIOMotorDatabase:  # type: ignore[type-arg]
    """Return the initialized database. Raises if init_db() was not called."""
    if _db is None:
        raise RuntimeError("Database not initialized. Call await init_db() at service startup.")
    return _db


async def close_db() -> None:
    """Close the MongoDB connection. Call at service shutdown."""
    global _client, _db
    if _client is not None:
        _client.close()
        _client = None
        _db = None
