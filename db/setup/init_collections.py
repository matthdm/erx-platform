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
        [("mbi", 1)],
        [("insurance.member_id", 1), ("insurance.payer_id", 1)],
        [("state_of_residence", 1)],
    ],
    "providers": [
        [("npi", 1)],
        [("organization_name", 1)],
    ],
    "prescribers": [
        [("npi", 1)],
        [("dea_registrations.dea_number", 1)],
        [("state_licenses.state", 1), ("state_licenses.license_type", 1)],
        [("oig_status", 1)],
    ],
    "drugs": [
        [("ndc", 1)],
        [("rxcui", 1)],
        [("dea_schedule", 1)],
        [("rems_required", 1)],
    ],
    "sigs": [
        [("order_id", 1)],
        [("route_code", 1), ("dose_form_code", 1)],
    ],
    "orders": [
        [("patient_id", 1), ("status", 1), ("created_at", -1)],
        [("prescriber_npi", 1), ("created_at", -1)],
        [("drug_ndc", 1), ("status", 1)],
        [("patient_state", 1)],
        [("status", 1), ("created_at", -1)],
    ],
    "pharmacies": [
        [("ncpdp_id", 1)],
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
        [("rule_code", 1)],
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
}

UNIQUE_INDEXES: dict[str, list] = {
    "patients":          [("mbi", 1)],
    "providers":         [("npi", 1)],
    "prescribers":       [("npi", 1)],
    "drugs":             [("ndc", 1)],
    "pharmacies":        [("ncpdp_id", 1)],
    "state_sop_modules": [("rule_code", 1)],
}

GEOSPATIAL_INDEXES: dict[str, str] = {
    "pharmacies": "location",
}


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
                await col.create_index(index_spec)

            unique_spec = UNIQUE_INDEXES.get(collection_name)
            if unique_spec:
                await col.create_index([unique_spec], unique=True, sparse=True)

            geo_field = GEOSPATIAL_INDEXES.get(collection_name)
            if geo_field:
                await col.create_index([(geo_field, "2dsphere")])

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
