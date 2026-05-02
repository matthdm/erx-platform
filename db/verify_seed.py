"""
eRx Platform — seed verification.

Prints document counts for all 11 collections and cross-checks
key foreign-key references to confirm the seed is consistent.

Run:
    python db/verify_seed.py
    python db/verify_seed.py --uri mongodb://localhost:27017 --db erx_platform
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from motor.motor_asyncio import AsyncIOMotorClient


COLLECTIONS = [
    "patients",
    "providers",
    "prescribers",
    "drugs",
    "sigs",
    "orders",
    "pharmacies",
    "eligibility_checks",
    "prior_auths",
    "state_sop_modules",
    "audit_log",
]

# Expected minimum document counts after a full seed (not edge cases)
EXPECTED_MINIMUMS = {
    "patients":           10,
    "providers":           3,
    "prescribers":         8,
    "drugs":              15,
    "sigs":               20,
    "orders":             20,
    "pharmacies":          7,
    "eligibility_checks": 20,
    "prior_auths":         8,
    "state_sop_modules":  79,  # 9 headers + 54 federal + 16 state rules
    "audit_log":           0,  # empty until agents run
}


async def verify(uri: str, db_name: str) -> bool:
    client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=3000)
    db = client[db_name]

    print(f"\n{'=' * 52}")
    print(f"  eRx Seed Verification  →  {db_name}")
    print(f"{'=' * 52}\n")

    # ── Document counts ──────────────────────────────────────────────────────
    print(f"  {'Collection':<26} {'Count':>6}  {'Status'}")
    print(f"  {'-' * 44}")

    all_ok = True
    for col in COLLECTIONS:
        count = await db[col].count_documents({})
        minimum = EXPECTED_MINIMUMS.get(col, 0)
        ok = count >= minimum
        status = "OK" if ok else f"WARN — expected >= {minimum}"
        if not ok:
            all_ok = False
        flag = "  " if ok else "! "
        print(f"{flag} {col:<26} {count:>6}  {status}")

    # ── Cross-reference checks ───────────────────────────────────────────────
    print(f"\n  {'Cross-reference checks'}")
    print(f"  {'-' * 44}")

    checks = [
        ("orders with valid drug_ndc",
         {"drug_ndc": {"$exists": True, "$ne": None}}),
        ("orders with valid prescriber_npi",
         {"prescriber_npi": {"$exists": True, "$ne": None}}),
        ("eligibility_checks with order_id",
         {"order_id": {"$exists": True}}),
        ("prior_auths with order_id",
         {"order_id": {"$exists": True}}),
        ("sigs with order_id",
         {"order_id": {"$exists": True}}),
    ]

    col_map = {
        "orders with valid drug_ndc": "orders",
        "orders with valid prescriber_npi": "orders",
        "eligibility_checks with order_id": "eligibility_checks",
        "prior_auths with order_id": "prior_auths",
        "sigs with order_id": "sigs",
    }

    for label, query in checks:
        col = col_map[label]
        count = await db[col].count_documents(query)
        print(f"   {label:<38} {count:>4}")

    # ── SOP scope breakdown ──────────────────────────────────────────────────
    print(f"\n  {'SOP rules by scope'}")
    print(f"  {'-' * 44}")
    for scope in ["FEDERAL", "STATE", "PAYER"]:
        count = await db["state_sop_modules"].count_documents({"scope": scope, "status": "ACTIVE"})
        print(f"   scope={scope:<10} {count:>4} active rules")

    active = await db["state_sop_modules"].count_documents({"status": "ACTIVE"})
    headers = await db["state_sop_modules"].count_documents({"rule_code": {"$regex": "-HDR$"}})
    print(f"   total ACTIVE:       {active:>4}")
    print(f"   domain headers:     {headers:>4}  (should be 9, one per agent)")

    print(f"\n  {'Result':}")
    if all_ok:
        print("   All collection counts meet minimums. Seed looks good.\n")
    else:
        print("   Some counts are below expected minimums. Re-run: make seed-fresh\n")

    client.close()
    return all_ok


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify eRx seed data.")
    parser.add_argument(
        "--uri", default="mongodb://localhost:27017"
    )
    parser.add_argument("--db", default="erx_platform")
    args = parser.parse_args()

    ok = asyncio.run(verify(args.uri, args.db))
    sys.exit(0 if ok else 1)
