#!/usr/bin/env python3
"""
eRx Platform -- demo order controller.

Submit named prescription scenarios one at a time for live demos.
Each scenario uses real seed data IDs so the orchestrator can find
all referenced records (patient, drug, prescriber, pharmacy).

Usage:
    python scripts/demo.py list
    python scripts/demo.py submit <scenario>
    python scripts/demo.py submit <scenario> --count 3
    python scripts/demo.py clear                  # wipe all orders from DB

Scenarios:
    routine          Standard oral opioid -- FL patient, CII, 30-day supply
    controlled-tx    Cross-state CII (prescriber in FL, patient in TX)
    rems             REMS-required fentanyl buccal (Fentora)
    prior-auth       High-tier specialty drug requiring PA (Revlimid)
    clozapine        Clozaril REMS + antipsychotic monitoring
    routine-non-cs   Non-controlled statin (Zocor) -- straightforward approval
    denial-candidate Expired DEA scenario (uses excluded prescriber NPI)
    bulk             Submit one of each above in sequence
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timezone
from typing import Any

# Allow running from the repo root
sys.path.insert(0, ".")

# ──────────────────────────────────────────────────────────────────────────────
# Scenario definitions — all IDs match seed data
# ──────────────────────────────────────────────────────────────────────────────

SCENARIOS: dict[str, dict[str, Any]] = {
    "routine": {
        "label":           "Routine CII — OxyContin FL patient",
        "description":     "Standard opioid Rx. FL prescriber + FL patient. Expect APPROVED.",
        "patient_id":      "6650f1a9d2c4b7e8a9000000",   # Johnson, Mary — FL
        "drug_ndc":        "00590030010",                 # OxyContin CII
        "prescriber_npi":  "1234567893",                  # FL MD, active DEA
        "provider_npi":    "1234567893",
        "pharmacy_ncpdp_id": "1234567",                   # SunState FL
        "patient_state":   "FL",
        "days_supply":     30,
        "quantity":        60.0,
        "refills_requested": 0,
        "sig_text":        "Take 1 tablet by mouth every 12 hours for pain",
    },
    "controlled-tx": {
        "label":           "Cross-state CII — FL prescriber, TX patient",
        "description":     "FL-licensed prescriber writing for a TX patient. Triggers state SOP checks.",
        "patient_id":      "6650f1a9d2c4b7e8a900000a",   # Thomas, Ruth — TX
        "drug_ndc":        "00406052301",                 # Norco CII
        "prescriber_npi":  "1234567893",                  # FL MD
        "provider_npi":    "1234567893",
        "pharmacy_ncpdp_id": "2345678",                   # Lone Star TX
        "patient_state":   "TX",
        "days_supply":     30,
        "quantity":        60.0,
        "refills_requested": 0,
        "sig_text":        "Take 1 tablet by mouth every 6 hours as needed for pain",
    },
    "rems": {
        "label":           "REMS Drug — Fentora (fentanyl buccal CII)",
        "description":     "CII + REMS flag. Prescriber must be REMS-enrolled. Expect PA/review.",
        "patient_id":      "6650f1a9d2c4b7e8a9000000",   # Johnson, Mary — FL
        "drug_ndc":        "63459054130",                 # Fentora REMS
        "prescriber_npi":  "1234567893",
        "provider_npi":    "1234567893",
        "pharmacy_ncpdp_id": "1234567",
        "patient_state":   "FL",
        "days_supply":     30,
        "quantity":        30.0,
        "refills_requested": 0,
        "sig_text":        "Apply 1 buccal film every 4 hours as needed for breakthrough cancer pain",
    },
    "prior-auth": {
        "label":           "Prior Auth Required — Revlimid (lenalidomide)",
        "description":     "Tier-5 specialty drug. REMS + PA required. Expect REVIEWING state.",
        "patient_id":      "6650f1a9d2c4b7e8a9000001",   # Williams, Robert — FL
        "drug_ndc":        "59572041028",                 # Revlimid
        "prescriber_npi":  "1234567893",
        "provider_npi":    "1234567893",
        "pharmacy_ncpdp_id": "7654321",                   # ClearPath Mail Order
        "patient_state":   "FL",
        "days_supply":     28,
        "quantity":        28.0,
        "refills_requested": 0,
        "sig_text":        "Take 25 mg by mouth once daily on days 1-21 of each 28-day cycle",
    },
    "clozapine": {
        "label":           "Clozaril REMS — antipsychotic monitoring",
        "description":     "Clozapine requires ANC monitoring. Complex REMS workflow.",
        "patient_id":      "6650f1a9d2c4b7e8a9000002",   # Martinez, Gloria — FL
        "drug_ndc":        "00093085601",                 # Clozaril
        "prescriber_npi":  "1831192848",                  # FL MD, different prescriber
        "provider_npi":    "1831192848",
        "pharmacy_ncpdp_id": "7654321",                   # ClearPath Mail Order
        "patient_state":   "FL",
        "days_supply":     30,
        "quantity":        30.0,
        "refills_requested": 2,
        "sig_text":        "Take 200 mg by mouth twice daily with food",
    },
    "routine-non-cs": {
        "label":           "Routine Non-Controlled — Zocor (simvastatin)",
        "description":     "Standard statin Rx, no DEA schedule. Fastest path to APPROVED.",
        "patient_id":      "6650f1a9d2c4b7e8a9000003",   # Brown, James — FL
        "drug_ndc":        "00006075331",                 # Zocor
        "prescriber_npi":  "1234567893",
        "provider_npi":    "1234567893",
        "pharmacy_ncpdp_id": "1234567",
        "patient_state":   "FL",
        "days_supply":     90,
        "quantity":        90.0,
        "refills_requested": 3,
        "sig_text":        "Take 40 mg by mouth once daily at bedtime",
    },
    "denial-candidate": {
        "label":           "Denial Candidate — excluded prescriber NPI",
        "description":     "Uses an OIG-excluded prescriber. Expect DENIED at prescriber check.",
        "patient_id":      "6650f1a9d2c4b7e8a9000004",   # Davis, Patricia — FL
        "drug_ndc":        "00590030010",                 # OxyContin
        "prescriber_npi":  "1900000047",                  # Shah, Nisha — EXCLUDED status
        "provider_npi":    "1900000047",
        "pharmacy_ncpdp_id": "1234567",
        "patient_state":   "FL",
        "days_supply":     30,
        "quantity":        60.0,
        "refills_requested": 0,
        "sig_text":        "Take 1 tablet by mouth every 12 hours for pain",
    },
}

SCENARIO_ORDER = [
    "routine-non-cs", "routine", "controlled-tx", "rems", "prior-auth", "clozapine", "denial-candidate"
]


# ──────────────────────────────────────────────────────────────────────────────
# MongoDB helper (direct insert — no JWT needed)
# ──────────────────────────────────────────────────────────────────────────────

async def submit_order(scenario_key: str, uri: str, db_name: str) -> str:
    from motor.motor_asyncio import AsyncIOMotorClient
    from bson import ObjectId

    sc = SCENARIOS[scenario_key]
    client = AsyncIOMotorClient(uri)
    db = client[db_name]

    doc = {
        "patient_id":        sc["patient_id"],
        "drug_ndc":          sc["drug_ndc"],
        "prescriber_npi":    sc["prescriber_npi"],
        "provider_npi":      sc.get("provider_npi"),
        "pharmacy_ncpdp_id": sc["pharmacy_ncpdp_id"],
        "patient_state":     sc["patient_state"],
        "days_supply":       sc["days_supply"],
        "quantity":          sc["quantity"],
        "refills_requested": sc.get("refills_requested", 0),
        "sig_text":          sc.get("sig_text"),
        "status":            "PENDING",
        "orchestration_status": None,
        "pipeline_state":    {},
        "errors":            [],
        "created_at":        datetime.now(timezone.utc),
        "_scenario":         scenario_key,
    }

    result = await db["orders"].insert_one(doc)
    client.close()
    return str(result.inserted_id)


async def clear_orders(uri: str, db_name: str) -> int:
    from motor.motor_asyncio import AsyncIOMotorClient
    client = AsyncIOMotorClient(uri)
    db = client[db_name]
    result = await db["orders"].delete_many({})
    # Also clear downstream collections that reference orders
    await db["eligibility_checks"].delete_many({})
    await db["prior_auths"].delete_many({})
    await db["sigs"].delete_many({})
    await db["audit_log"].delete_many({})
    client.close()
    return result.deleted_count


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def cmd_list(_args) -> None:
    print()
    print("  Available demo scenarios:")
    print("  " + "─" * 56)
    for key in SCENARIO_ORDER:
        sc = SCENARIOS[key]
        print(f"  {key:<22}  {sc['label']}")
        print(f"  {'':<22}  {sc['description']}")
        print()


def cmd_submit(args) -> None:
    key = args.scenario
    if key == "bulk":
        keys = SCENARIO_ORDER
    elif key not in SCENARIOS:
        print(f"Unknown scenario '{key}'. Run: python scripts/demo.py list")
        sys.exit(1)
    else:
        keys = [key] * args.count

    uri = args.uri

    async def run():
        for k in keys:
            sc = SCENARIOS[k]
            print(f"  Submitting: {sc['label']}")
            order_id = await submit_order(k, uri, args.db)
            print(f"  Order ID:   {order_id}")
            print(f"  Watch at:   http://localhost/orders/{order_id}")
            print()

    asyncio.run(run())


def cmd_clear(args) -> None:
    async def run():
        n = await clear_orders(args.uri, args.db)
        print(f"  Cleared {n} orders (and linked sigs, eligibility, prior_auths, audit_log)")
    asyncio.run(run())


def main():
    parser = argparse.ArgumentParser(
        description="eRx Platform demo order controller",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--uri", default="mongodb://localhost:27017", help="MongoDB URI")
    parser.add_argument("--db",  default="erx_platform",             help="Database name")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List available scenarios")

    p_submit = sub.add_parser("submit", help="Submit a demo order")
    p_submit.add_argument("scenario",
        help="Scenario name (or 'bulk' to submit all). Run list to see options.")
    p_submit.add_argument("--count", type=int, default=1,
        help="Number of times to submit the scenario (default: 1)")

    sub.add_parser("clear", help="Remove all orders from the database")

    args = parser.parse_args()

    if args.cmd == "list":   cmd_list(args)
    elif args.cmd == "submit": cmd_submit(args)
    elif args.cmd == "clear":  cmd_clear(args)


if __name__ == "__main__":
    main()
