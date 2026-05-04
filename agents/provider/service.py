"""
eRx Platform -- Provider domain business logic.

Handles NPI-1 (individual) and NPI-2 (organization) provider records.
NPPES registry fields + OIG LEIE exclusion status.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from canonical_schemas import (  # noqa: E402
    OIGStatus,
    Provider,
)

from shared.audit import write_audit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _serialize(provider: Provider) -> dict[str, Any]:
    doc = provider.model_dump(mode="json")
    doc["id"] = str(provider.id)
    return doc


# ---------------------------------------------------------------------------
# Tool implementations
# ---------------------------------------------------------------------------

async def lookup_by_id(provider_id: str) -> dict[str, Any]:
    """Fetch a provider record by MongoDB ObjectId string."""
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(provider_id)
    except Exception as exc:
        raise ValueError(f"Invalid provider_id format: {provider_id!r}") from exc

    provider = await Provider.get(oid)
    if provider is None:
        raise ValueError(f"Provider {provider_id} not found")

    await write_audit(
        domain="provider",
        action="provider.lookup_by_id",
        actor="agent:provider",
        outcome="PASS",
        input_summary=f"provider_id={provider_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(provider)


async def lookup_by_npi(npi: str) -> dict[str, Any] | None:
    """Fetch a provider by NPI (returns None if not found)."""
    t0 = time.monotonic()
    provider = await Provider.find_one(Provider.npi == npi)

    await write_audit(
        domain="provider",
        action="provider.lookup_by_npi",
        actor="agent:provider",
        outcome="PASS" if provider else "FAIL",
        input_summary=f"npi={npi}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(provider) if provider else None


async def search_by_org_name(
    org_name: str,
    state: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """
    Case-insensitive partial match on org_name.
    Optionally filter by practice state.
    """
    t0 = time.monotonic()
    query = Provider.find({"org_name": {"$regex": org_name, "$options": "i"}})
    if state:
        query = query.find(Provider.practice_states == state)

    providers = await query.limit(limit).to_list()

    await write_audit(
        domain="provider",
        action="provider.search_by_org_name",
        actor="agent:provider",
        outcome="PASS",
        input_summary=f"org_name={org_name!r} state={state} results={len(providers)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return [_serialize(p) for p in providers]


async def search_by_taxonomy(
    taxonomy_code: str,
    state: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Find providers by NUCC taxonomy code, optionally filtered by practice state."""
    t0 = time.monotonic()
    query = Provider.find(Provider.taxonomy_code == taxonomy_code)
    if state:
        query = query.find(Provider.practice_states == state)

    providers = await query.limit(limit).to_list()

    await write_audit(
        domain="provider",
        action="provider.search_by_taxonomy",
        actor="agent:provider",
        outcome="PASS",
        input_summary=f"taxonomy={taxonomy_code} state={state} results={len(providers)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return [_serialize(p) for p in providers]


async def check_oig_status(npi: str) -> dict[str, Any]:
    """
    Return OIG LEIE exclusion status for a provider NPI.

    Returns dict with keys: npi, oig_status, oig_checked_at, excluded (bool).
    An EXCLUDED provider MUST NOT receive eRx orders -- hard stop.
    """
    t0 = time.monotonic()
    provider = await Provider.find_one(Provider.npi == npi)

    if provider is None:
        await write_audit(
            domain="provider",
            action="provider.oig_check",
            actor="agent:provider",
            outcome="FAIL",
            input_summary=f"npi={npi} reason=not_found",
            duration_ms=int((time.monotonic() - t0) * 1000),
            phi_accessed=False,
        )
        raise ValueError(f"Provider NPI {npi} not found -- cannot verify OIG status")

    excluded = provider.oig_status == OIGStatus.EXCLUDED
    outcome = "FAIL" if excluded else "PASS"

    await write_audit(
        domain="provider",
        action="provider.oig_check",
        actor="agent:provider",
        outcome=outcome,
        input_summary=f"npi={npi} oig_status={provider.oig_status}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return {
        "npi": npi,
        "oig_status": provider.oig_status,
        "oig_checked_at": provider.oig_checked_at.isoformat() if provider.oig_checked_at else None,
        "excluded": excluded,
        "hard_stop": excluded,
        "message": (
            f"HARD STOP: Provider NPI {npi} is OIG LEIE excluded -- no eRx permitted"
            if excluded
            else f"Provider NPI {npi} cleared OIG LEIE check"
        ),
    }


async def get_org_affiliations(individual_npi: str) -> list[dict[str, Any]]:
    """
    Return the list of organization affiliations for an individual (NPI-1) provider.
    Used to verify the provider org NPI on an incoming order.
    """
    t0 = time.monotonic()
    provider = await Provider.find_one(Provider.npi == individual_npi)

    if provider is None:
        return []

    await write_audit(
        domain="provider",
        action="provider.get_affiliations",
        actor="agent:provider",
        outcome="PASS",
        input_summary=f"npi={individual_npi} affiliations={len(provider.affiliations)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return [a.model_dump(mode="json") for a in provider.affiliations]
