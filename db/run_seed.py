"""
eRx Platform - domain data seed orchestrator.

Seeds the 9 core domain collections + SOPs that represent a realistic
production-like environment for local development and integration testing.

Run from the repo root:

    python db/run_seed.py [--uri mongodb://localhost:27017] [--db erx_platform] [--drop]

Seeding order respects foreign-key dependencies:
    1. drugs         (referenced by orders, eligibility, prior_auths)
    2. pharmacies    (referenced by orders)
    3. providers     (referenced by orders via org NPI)
    4. prescribers   (referenced by orders, prior_auths)
    5. patients      (referenced by orders, eligibility, prior_auths)
    6. orders        (referenced by sigs, eligibility, prior_auths)
    7. sigs          (one per order)
    8. eligibility   (one per order)
    9. prior_auths   (subset of PA-requiring orders)
   10. state_sop_modules  (erx_sop_seed - upsert-safe, run any time)

For pipeline failure-scenario testing, run separately:
    python db/scenarios/seed_edge_cases.py
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import sys
from pathlib import Path

# Ensure seed-data modules are importable
SEED_DIR = Path(__file__).parent / "seed-data"
sys.path.insert(0, str(SEED_DIR))

from bson import ObjectId  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402


BULK_SEED_ORDER = [
    # (module_name, collection_name, data_attr)
    ("seed_drugs",       "drugs",             "DRUGS"),
    ("seed_pharmacies",  "pharmacies",        "PHARMACIES"),
    ("seed_providers",   "providers",         "PROVIDERS"),
    ("seed_prescribers", "prescribers",       "PRESCRIBERS"),
    ("seed_patients",    "patients",          "PATIENTS"),
    ("seed_orders",      "orders",            "ORDERS"),
    ("seed_sigs",        "sigs",              "SIGS"),
    ("seed_eligibility", "eligibility_checks","ELIGIBILITY_CHECKS"),
    ("seed_prior_auths", "prior_auths",       "PRIOR_AUTHS"),
]

UPSERT_SEEDS = [
    # Modules with their own async seed() (handle upserts internally)
    "erx_sop_seed",
]


def to_bson(value):
    """Convert Extended JSON helpers in seed files into BSON-native values."""
    if isinstance(value, dict):
        if set(value) == {"$oid"}:
            return ObjectId(value["$oid"])
        return {key: to_bson(inner_value) for key, inner_value in value.items()}
    if isinstance(value, list):
        return [to_bson(item) for item in value]
    return value


async def bulk_insert(db, collection_name: str, documents: list[dict], drop: bool) -> int:
    col = db[collection_name]
    if drop:
        await col.drop()
    if not documents:
        return 0
    converted_documents = [to_bson(document) for document in documents]
    if drop:
        result = await col.insert_many(converted_documents, ordered=False)
        return len(result.inserted_ids)

    for document in converted_documents:
        await col.replace_one({"_id": document["_id"]}, document, upsert=True)
    return len(converted_documents)


async def main(uri: str, db_name: str, drop: bool, skip_orders: bool = False, orders_only: bool = False) -> None:
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    print(f"\n{'=' * 60}")
    print(f"  eRx Platform Seed  ->  {uri}  /  {db_name}")
    print(f"  drop={drop}")
    print(f"{'=' * 60}\n")

    # Split seed order into reference data and transaction data
    ORDER_COLLECTIONS = {"orders", "sigs", "eligibility_checks", "prior_auths"}
    ref_seeds  = [(m, c, a) for m, c, a in BULK_SEED_ORDER if c not in ORDER_COLLECTIONS]
    txn_seeds  = [(m, c, a) for m, c, a in BULK_SEED_ORDER if c in ORDER_COLLECTIONS]
    seeds_to_run = txn_seeds if orders_only else (ref_seeds if skip_orders else BULK_SEED_ORDER)

    # 1. Bulk-insert selected domain seed modules
    for module_name, collection, data_attr in seeds_to_run:
        mod = importlib.import_module(module_name)
        documents = getattr(mod, data_attr)
        count = await bulk_insert(db, collection, documents, drop)
        print(f"  OK  {collection:<25}  {count:>4} documents")

    # 2. SOP upserts (skip when orders_only)
    if not orders_only:
     for module_name in UPSERT_SEEDS:
        mod = importlib.import_module(module_name)
        original_url = getattr(mod, "MONGODB_URL", None)
        original_db  = getattr(mod, "DB_NAME", None)
        if original_url is not None:
            mod.MONGODB_URL = uri
        if original_db is not None:
            mod.DB_NAME = db_name
        await mod.seed()
        print(f"  OK  {'state_sop_modules':<25}  upserted")
        if original_url is not None:
            mod.MONGODB_URL = original_url
        if original_db is not None:
            mod.DB_NAME = original_db

    await db["setup"].insert_one({"seeded_at": __import__("datetime").datetime.utcnow().isoformat()})
    print(f"\n  Seed complete.\n")
    print(f"  To load pipeline test scenarios:")
    print(f"    python db/scenarios/seed_edge_cases.py\n")

    client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed eRx Platform domain data.")
    parser.add_argument("--uri",  default="mongodb://localhost:27017", help="MongoDB connection URI")
    parser.add_argument("--db",   default="erx_platform",             help="Database name")
    parser.add_argument("--drop",        action="store_true", help="Drop collections before inserting")
    parser.add_argument("--skip-orders", action="store_true", help="Seed only reference data (patients, drugs, etc.) -- no orders")
    parser.add_argument("--orders-only", action="store_true", help="Seed only transaction data (orders, sigs, eligibility, prior_auths)")
    args = parser.parse_args()

    asyncio.run(main(args.uri, args.db, args.drop, args.skip_orders, args.orders_only))
