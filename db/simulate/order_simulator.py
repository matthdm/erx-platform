"""
eRx Order Simulator
====================
Inserts synthetic eRx orders into MongoDB at random intervals to simulate
live traffic without manual curl commands.

Scenario mix (matches handoff spec):
  60% NON_CS routine orders   (fast Python path)
  20% CII/CIII controlled     (triggers prescriber CS validation)
  10% REMS / DUR-flagged      (triggers eligibility LLM digital worker)
  10% NP prescriber + CS      (triggers supervisor interrupt)

Startup: waits for MongoDB to be ready and seed data to exist before looping.
Shutdown: graceful on SIGTERM.

Run standalone:
  python -m db.simulate.order_simulator

Or as a container:
  command: python -m db.simulate.order_simulator
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import signal
import sys
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient
from tenacity import retry, stop_after_attempt, wait_exponential

log = logging.getLogger("order-simulator")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

MONGODB_URL    = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DB_NAME        = os.getenv("DB_NAME", "erx_platform")
INTERVAL_MIN   = int(os.getenv("SIMULATION_INTERVAL_MIN", "5"))
INTERVAL_MAX   = int(os.getenv("SIMULATION_INTERVAL_MAX", "30"))

_shutdown = asyncio.Event()


def _handle_sigterm(*_):
    log.info("simulator.shutdown_requested")
    _shutdown.set()


# ---------------------------------------------------------------------------
# Seed data IDs (from db/seed-data — must match actual documents)
# ---------------------------------------------------------------------------

# Patient ObjectIds — from actual seed data
PATIENT_IDS = [
    "6650f1a9d2c4b7e8a9000000", "6650f1a9d2c4b7e8a9000001",
    "6650f1a9d2c4b7e8a9000002", "6650f1a9d2c4b7e8a9000003",
    "6650f1a9d2c4b7e8a9000004", "6650f1a9d2c4b7e8a9000005",
    "6650f1a9d2c4b7e8a9000006", "6650f1a9d2c4b7e8a9000007",
    "010100000000000000000000", "020100000000000000000000",
    "030100000000000000000000", "040100000000000000000000",
]

# Drug NDCs — from actual drug seed
DRUG_NDC_NON_CS  = "00071010124"   # NON_CS
DRUG_NDC_CIII    = "12496120803"   # CIII
DRUG_NDC_CII     = "00590030010"   # CII
DRUG_NDC_REMS    = "63459054130"   # REMS-flagged CII

# Prescriber NPIs — from actual prescriber seed
NPI_MD           = "1234567893"    # MD
NPI_NP_RESTRICTED = "1497758544"  # NP

# Provider NPIs — from actual provider seed
PROVIDER_NPI     = "1122334455"

# Pharmacy NCPDPs — from actual pharmacy seed
PHARMACY_NCPDP   = "1234567"

# States — NP restricted states for supervisor scenario (from seed patient data)
RESTRICTED_STATES    = ["FL", "GA", "NC"]
UNRESTRICTED_STATES  = ["CA", "NY", "CO", "AZ", "IL"]


# ---------------------------------------------------------------------------
# Scenario builders
# ---------------------------------------------------------------------------

def _non_cs_order(patient_id: str) -> dict:
    state = random.choice(UNRESTRICTED_STATES + RESTRICTED_STATES)
    return {
        "patient_id":        patient_id,
        "drug_ndc":          DRUG_NDC_NON_CS,
        "prescriber_npi":    NPI_MD,
        "provider_npi":      PROVIDER_NPI,
        "pharmacy_ncpdp_id": PHARMACY_NCPDP,
        "patient_state":     state,
        "days_supply":       random.choice([30, 60, 90]),
        "quantity":          float(random.randint(20, 90)),
        "refills_requested": random.randint(0, 3),
        "sig_text":          "Take 1 tablet by mouth daily",
        "_scenario":         "NON_CS",
    }


def _controlled_order(patient_id: str) -> dict:
    ndc = random.choice([DRUG_NDC_CII, DRUG_NDC_CIII])
    state = random.choice(UNRESTRICTED_STATES)  # MD can prescribe anywhere
    return {
        "patient_id":        patient_id,
        "drug_ndc":          ndc,
        "prescriber_npi":    NPI_MD,
        "provider_npi":      PROVIDER_NPI,
        "pharmacy_ncpdp_id": PHARMACY_NCPDP,
        "patient_state":     state,
        "days_supply":       30,
        "quantity":          float(random.randint(20, 60)),
        "refills_requested": 0,
        "sig_text":          "Take as directed",
        "_scenario":         "CONTROLLED",
    }


def _rems_order(patient_id: str) -> dict:
    state = random.choice(UNRESTRICTED_STATES)
    return {
        "patient_id":        patient_id,
        "drug_ndc":          DRUG_NDC_REMS,
        "prescriber_npi":    NPI_MD,
        "provider_npi":      PROVIDER_NPI,
        "pharmacy_ncpdp_id": PHARMACY_NCPDP,
        "patient_state":     state,
        "days_supply":       30,
        "quantity":          float(random.randint(10, 30)),
        "refills_requested": 0,
        "sig_text":          "As directed per REMS program",
        "_scenario":         "REMS",
    }


def _np_cs_order(patient_id: str) -> dict:
    state = random.choice(RESTRICTED_STATES)
    return {
        "patient_id":        patient_id,
        "drug_ndc":          DRUG_NDC_CII,
        "prescriber_npi":    NPI_NP_RESTRICTED,
        "provider_npi":      PROVIDER_NPI,
        "pharmacy_ncpdp_id": PHARMACY_NCPDP,
        "patient_state":     state,
        "days_supply":       30,
        "quantity":          float(random.randint(20, 30)),
        "refills_requested": 0,
        "sig_text":          "Take as directed",
        "_scenario":         "NP_CS_RESTRICTED",
    }


def _pick_scenario(patient_id: str) -> dict:
    """Weighted random scenario selection per handoff spec."""
    roll = random.random()
    if roll < 0.60:
        return _non_cs_order(patient_id)
    elif roll < 0.80:
        return _controlled_order(patient_id)
    elif roll < 0.90:
        return _rems_order(patient_id)
    else:
        return _np_cs_order(patient_id)


# ---------------------------------------------------------------------------
# MongoDB helpers
# ---------------------------------------------------------------------------

@retry(stop=stop_after_attempt(20), wait=wait_exponential(multiplier=1, min=2, max=10))
async def _wait_for_mongo(client: AsyncIOMotorClient) -> None:
    await client.admin.command("ping")
    log.info("simulator.mongodb_ready")


async def _wait_for_seed(db) -> None:
    for attempt in range(30):
        count = await db["patients"].count_documents({})
        if count > 0:
            log.info("simulator.seed_ready patients=%d", count)
            return
        log.info("simulator.waiting_for_seed attempt=%d", attempt + 1)
        await asyncio.sleep(5)
    log.warning("simulator.seed_never_populated — proceeding anyway")


async def _insert_order(db, order: dict) -> str:
    order["created_at"] = datetime.now(timezone.utc)
    order["status"]     = "PENDING"
    result = await db["orders"].insert_one(order)
    return str(result.inserted_id)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

async def simulate() -> None:
    signal.signal(signal.SIGTERM, _handle_sigterm)

    client = AsyncIOMotorClient(MONGODB_URL)
    db     = client[DB_NAME]

    log.info("simulator.connecting mongodb=%s", MONGODB_URL)
    await _wait_for_mongo(client)
    await _wait_for_seed(db)

    log.info("simulator.started interval=%d-%ds", INTERVAL_MIN, INTERVAL_MAX)

    while not _shutdown.is_set():
        patient_id = random.choice(PATIENT_IDS)
        order      = _pick_scenario(patient_id)
        scenario   = order.pop("_scenario", "UNKNOWN")

        order_id = await _insert_order(db, order)
        log.info(
            "simulator.order_inserted order_id=%s scenario=%s drug=%s",
            order_id, scenario, order["drug_ndc"],
        )

        delay = random.randint(INTERVAL_MIN, INTERVAL_MAX)
        try:
            await asyncio.wait_for(_shutdown.wait(), timeout=delay)
        except asyncio.TimeoutError:
            pass

    client.close()
    log.info("simulator.stopped")


if __name__ == "__main__":
    asyncio.run(simulate())
