"""
eRx Platform - MongoDB collection + index initialization.

Run once before seeding, or any time after schema changes:

    python db/setup/init_collections.py [--uri mongodb://localhost:27017] [--db erx_platform]

Creates all 11 collections and their compound indexes as defined in
canonical_schemas.py. Safe to re-run: index creation is idempotent.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from motor.motor_asyncio import AsyncIOMotorClient


# ---------------------------------------------------------------------------
# Collection index definitions
# Mirrors the Settings.indexes blocks in canonical_schemas.py.
# ---------------------------------------------------------------------------

COLLECTION_INDEXES: dict[str, list] = {
    "patients": [
        [("name.last", 1), ("dob", 1)],
        [("insurance.member_id", 1), ("insurance.payer_id", 1)],
        [("state_of_residence", 1)],
    ],
    "providers": [
        [("org_name", 1)],
        [("taxonomy_code", 1)],
        [("oig_status", 1)],
        [("practice_states", 1)],
    ],
    "prescribers": [
        [("dea_registrations.dea_number", 1)],
        [("dea_registrations.state", 1), ("dea_registrations.status", 1)],
        [("state_licenses.state", 1), ("state_licenses.status", 1)],
        [("oig_status", 1)],
    ],
    "drugs": [
        [("rxcui", 1)],
        [("gpi", 1)],
        [("dea_schedule", 1)],
        [("rems_required", 1)],
    ],
    "sigs": [
        [("order_id", 1)],
    ],
    "orders": [
        [("patient_id", 1), ("status", 1), ("created_at", -1)],
        [("prescriber_npi", 1), ("created_at", -1)],
        [("drug_ndc", 1), ("status", 1)],
        [("patient_state", 1)],
        [("status", 1), ("created_at", -1)],
    ],
    "pharmacies": [
        [("npi", 1)],
        [("pharmacy_type", 1), ("surescripts_active", 1)],
        [("state_licensed_in", 1)],
    ],
    "eligibility_checks": [
        [("order_id", 1)],
        [("patient_id", 1), ("checked_at", -1)],
        [("bin", 1), ("member_id", 1)],
        [("response_code", 1)],
    ],
    "prior_auths": [
        [("order_id", 1)],
        [("patient_id", 1), ("status", 1)],
        [("prescriber_npi", 1)],
        [("status", 1), ("sla_deadline", 1)],
    ],
    "state_sop_modules": [
        [("state_code", 1), ("domain", 1)],
        [("state_code", 1), ("applies_to", 1)],
        [("scope", 1), ("domain", 1)],
        [("status", 1)],
    ],
    "audit_log": [
        [("order_id", 1), ("timestamp", -1)],
        [("patient_id_hash", 1), ("timestamp", -1)],
        [("domain", 1), ("timestamp", -1)],
        [("actor", 1), ("timestamp", -1)],
        [("action", 1), ("timestamp", -1)],
        [("outcome", 1), ("timestamp", -1)],
    ],
    "app_logs": [
        [("ts", -1)],
        [("level", 1), ("ts", -1)],
        [("service", 1), ("ts", -1)],
    ],
}

UNIQUE_INDEXES: dict[str, dict] = {
    "patients": {
        "keys": [("mbi", 1)],
        "partialFilterExpression": {"mbi": {"$type": "string"}},
    },
    "providers": {"keys": [("npi", 1)]},
    "prescribers": {"keys": [("npi", 1)]},
    "drugs": {"keys": [("ndc", 1)]},
    "orders": {
        "keys": [("message_id", 1)],
        "partialFilterExpression": {"message_id": {"$type": "string"}},
    },
    "pharmacies": {"keys": [("ncpdp_id", 1)]},
    "state_sop_modules": {"keys": [("rule_code", 1)]},
}

GEOSPATIAL_INDEXES: dict[str, str] = {
    "pharmacies": "location",
}

# TTL indexes: collection -> (field, expireAfterSeconds)
TTL_INDEXES: dict[str, tuple[str, int]] = {
    "app_logs": ("ts", 30 * 24 * 3600),  # 30-day log retention
}


def index_name(index_spec: list[tuple[str, int | str]]) -> str:
    return "_".join(f"{field}_{direction}" for field, direction in index_spec)


async def ensure_index(col, index_spec: list[tuple[str, int | str]], **options) -> None:
    """
    Create an index, replacing an existing same-name index if options changed.

    This handles local databases initialized before partial unique filters were
    added for nullable fields such as patients.mbi and orders.message_id.
    """
    name = options.pop("name", index_name(index_spec))
    existing = None
    async for current in col.list_indexes():
        if current["name"] == name:
            existing = current
            break

    if existing is not None:
        expected_unique = options.get("unique")
        expected_partial = options.get("partialFilterExpression")
        unique_matches = expected_unique is None or existing.get("unique") == expected_unique
        partial_matches = existing.get("partialFilterExpression") == expected_partial
        if not unique_matches or not partial_matches:
            await col.drop_index(name)

    await col.create_index(index_spec, name=name, **options)


async def init_all(uri: str, db_name: str) -> bool:
    client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=5000)
    db = client[db_name]

    print(f"\n{'=' * 60}")
    print(f"  eRx Collection Init  ->  {uri}  /  {db_name}")
    print(f"{'=' * 60}\n")

    try:
        for collection_name, indexes in COLLECTION_INDEXES.items():
            col = db[collection_name]

            for index_spec in indexes:
                await ensure_index(col, index_spec)

            unique_spec = UNIQUE_INDEXES.get(collection_name)
            if unique_spec:
                index_options = {
                    key: value for key, value in unique_spec.items() if key != "keys"
                }
                await ensure_index(
                    col,
                    unique_spec["keys"],
                    unique=True,
                    **index_options,
                )

            geo_field = GEOSPATIAL_INDEXES.get(collection_name)
            if geo_field:
                await ensure_index(col, [(geo_field, "2dsphere")])

            ttl_spec = TTL_INDEXES.get(collection_name)
            if ttl_spec:
                ttl_field, ttl_seconds = ttl_spec
                await col.create_index(
                    [(ttl_field, 1)],
                    name=f"{ttl_field}_ttl",
                    expireAfterSeconds=ttl_seconds,
                )

            print(f"  OK  {collection_name}")

        print("\n  Collection initialization complete.\n")
        return True
    except Exception as exc:
        print(f"\n  ERROR: {exc}\n")
        return False
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Initialize eRx Platform MongoDB collections and indexes."
    )
    parser.add_argument(
        "--uri", default="mongodb://localhost:27017", help="MongoDB connection URI"
    )
    parser.add_argument(
        "--db", default="erx_platform", help="Database name"
    )
    args = parser.parse_args()

    ok = asyncio.run(init_all(args.uri, args.db))
    sys.exit(0 if ok else 1)
