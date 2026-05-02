"""
Seed data for Domain 7: Pharmacies.

7 pharmacies — 6 retail + 1 mail-order — whose NCPDP IDs match those
referenced in seed_orders.py (LOCAL_PHARMACIES + MAIL_ORDER_NCPDP).

NCPDP IDs used in seed_orders.py:
    LOCAL_PHARMACIES  = ["1234567", "2345678", "3456789", "4567890", "5678901", "6789012"]
    MAIL_ORDER_NCPDP  = "7654321"

One retail pharmacy (ncpdp_id "3456789", CA) is intentionally NOT enrolled
in the iPLEDGE REMS program, which is the trigger for edge case EC-07.
"""

from __future__ import annotations

from datetime import datetime, timezone


# ── Helpers ───────────────────────────────────────────────────────────────

def _oid(suffix: str) -> dict[str, str]:
    """Deterministic ObjectId — prefix matches pharmacy domain convention."""
    return {"$oid": f"507f1f77bcf86cd7994390{suffix}"}


def _address(line1: str, city: str, state: str, zip_code: str,
             phone: str, fax: str) -> dict:
    return {
        "line1": line1,
        "line2": None,
        "city": city,
        "state": state,
        "zip": zip_code,
        "country": "US",
        "phone": phone,
        "fax": fax,
        "address_type": "practice",
    }


def _hours(open_time: str = "0800", close_time: str = "2100",
           open_sat: bool = True, open_sun: bool = True) -> list[dict]:
    """Standard pharmacy hours; weekends may close earlier."""
    days = [
        ("MON", open_time, close_time, False, False),
        ("TUE", open_time, close_time, False, False),
        ("WED", open_time, close_time, False, False),
        ("THU", open_time, close_time, False, False),
        ("FRI", open_time, close_time, False, False),
        ("SAT", "0900" if open_sat else None, "1800" if open_sat else None, not open_sat, False),
        ("SUN", "1000" if open_sun else None, "1700" if open_sun else None, not open_sun, False),
    ]
    return [
        {
            "day": day,
            "open_time": ot,
            "close_time": ct,
            "is_closed": closed,
            "is_24hr": hr24,
        }
        for day, ot, ct, closed, hr24 in days
    ]


ALL_PBM_NETWORKS = [
    "CVS01",   # CVS Caremark
    "ESI01",   # Express Scripts
    "OPT01",   # OptumRx
    "CMSD01",  # SilverScript Medicare Part D
    "TXMCD",   # Texas Medicaid Vendor Drug
    "DOD01",   # TRICARE Pharmacy
]


# ── Retail pharmacies ─────────────────────────────────────────────────────

PHARMACIES: list[dict] = [
    # ── 1  cvs-style retail, FL (Orlando) ─────────────────────────────
    {
        "_id": _oid("01"),
        "ncpdp_id": "1234567",
        "npi": "1700000001",
        "nabp": "1234567",
        "dea_number": "BC1234567",
        "name": "SunState Pharmacy #1 — Orlando",
        "pharmacy_type": "RETAIL",
        "address": _address(
            "800 Orange Blossom Trail",
            "Orlando", "FL", "32801",
            "4075550101", "4075550102",
        ),
        "location": {"type": "Point", "coordinates": [-81.3792, 28.5383]},
        "hours": _hours(),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": False,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        "rems_programs": ["iPLEDGE", "TIRF_REMS", "CLOZAPINE_REMS"],
        "mail_order_capable": False,
        "languages_spoken": ["en", "es"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "FL-PH-001234",
        "state_licensed_in": ["FL"],
        "updated_at": "2026-01-15T08:00:00Z",
    },

    # ── 2  retail, TX (Austin) ──────────────────────────────────────
    {
        "_id": _oid("02"),
        "ncpdp_id": "2345678",
        "npi": "1700000002",
        "nabp": "2345678",
        "dea_number": "BC2345678",
        "name": "Lone Star Pharmacy — Austin",
        "pharmacy_type": "RETAIL",
        "address": _address(
            "1204 Congress Avenue",
            "Austin", "TX", "78701",
            "5125550201", "5125550202",
        ),
        "location": {"type": "Point", "coordinates": [-97.7405, 30.2672]},
        "hours": _hours(),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": False,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        "rems_programs": ["iPLEDGE", "TIRF_REMS", "CLOZAPINE_REMS"],
        "mail_order_capable": False,
        "languages_spoken": ["en", "es"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "TX-PH-002345",
        "state_licensed_in": ["TX"],
        "updated_at": "2026-01-15T08:00:00Z",
    },

    # ── 3  retail, CA (Los Angeles) — NOT iPLEDGE enrolled (EC-07 trigger) ──
    {
        "_id": _oid("03"),
        "ncpdp_id": "3456789",
        "npi": "1700000003",
        "nabp": "3456789",
        "dea_number": "BC3456789",
        "name": "Pacific Pharmacy — Los Angeles",
        "pharmacy_type": "RETAIL",
        "address": _address(
            "5000 Wilshire Boulevard",
            "Los Angeles", "CA", "90036",
            "3235550301", "3235550302",
        ),
        "location": {"type": "Point", "coordinates": [-118.3647, 34.0622]},
        "hours": _hours(open_sun=False),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": False,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        # Intentionally missing iPLEDGE — triggers EC-07 "iPLEDGE To Non-Enrolled Pharmacy"
        "rems_programs": ["TIRF_REMS"],
        "mail_order_capable": False,
        "languages_spoken": ["en", "es", "zh"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "CA-PH-003456",
        "state_licensed_in": ["CA"],
        "updated_at": "2026-01-15T08:00:00Z",
    },

    # ── 4  retail, NY (Albany) ────────────────────────────────────────
    {
        "_id": _oid("04"),
        "ncpdp_id": "4567890",
        "npi": "1700000004",
        "nabp": "4567890",
        "dea_number": "BC4567890",
        "name": "Hudson Valley Pharmacy — Albany",
        "pharmacy_type": "RETAIL",
        "address": _address(
            "100 State Street",
            "Albany", "NY", "12207",
            "5185550401", "5185550402",
        ),
        "location": {"type": "Point", "coordinates": [-73.7572, 42.6526]},
        "hours": _hours(open_sun=False),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": True,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        "rems_programs": ["iPLEDGE", "TIRF_REMS", "CLOZAPINE_REMS"],
        "mail_order_capable": False,
        "languages_spoken": ["en"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "NY-PH-004567",
        "state_licensed_in": ["NY"],
        "updated_at": "2026-01-15T08:00:00Z",
    },

    # ── 5  retail, OH (Columbus) ──────────────────────────────────────
    {
        "_id": _oid("05"),
        "ncpdp_id": "5678901",
        "npi": "1700000005",
        "nabp": "5678901",
        "dea_number": "BC5678901",
        "name": "Buckeye Pharmacy — Columbus",
        "pharmacy_type": "RETAIL",
        "address": _address(
            "250 South High Street",
            "Columbus", "OH", "43215",
            "6145550501", "6145550502",
        ),
        "location": {"type": "Point", "coordinates": [-82.9988, 39.9612]},
        "hours": _hours(),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": False,
        "compounding_capable": True,
        "accepts_eprescribing": True,
        "rems_programs": ["iPLEDGE", "CLOZAPINE_REMS"],
        "mail_order_capable": False,
        "languages_spoken": ["en"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "OH-PH-005678",
        "state_licensed_in": ["OH"],
        "updated_at": "2026-01-15T08:00:00Z",
    },

    # ── 6  retail, AZ (Phoenix) ───────────────────────────────────────
    {
        "_id": _oid("06"),
        "ncpdp_id": "6789012",
        "npi": "1700000006",
        "nabp": "6789012",
        "dea_number": "BC6789012",
        "name": "Desert Rx Pharmacy — Phoenix",
        "pharmacy_type": "RETAIL",
        "address": _address(
            "1 East Washington Street",
            "Phoenix", "AZ", "85004",
            "6025550601", "6025550602",
        ),
        "location": {"type": "Point", "coordinates": [-112.0740, 33.4484]},
        "hours": _hours(),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": False,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        "rems_programs": ["iPLEDGE", "TIRF_REMS", "CLOZAPINE_REMS"],
        "mail_order_capable": False,
        "languages_spoken": ["en", "es"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "AZ-PH-006789",
        "state_licensed_in": ["AZ"],
        "updated_at": "2026-01-15T08:00:00Z",
    },

    # ── 7  mail-order, TX (Dallas) — 90-day supply, multi-state ─────
    {
        "_id": _oid("07"),
        "ncpdp_id": "7654321",
        "npi": "1700000007",
        "nabp": "7654321",
        "dea_number": "BC7654321",
        "name": "ClearPath Mail Order Pharmacy",
        "pharmacy_type": "MAIL_ORDER",
        "address": _address(
            "8900 Freeport Parkway",
            "Dallas", "TX", "75063",
            "9725550701", "9725550702",
        ),
        "location": {"type": "Point", "coordinates": [-97.0641, 32.9180]},
        "hours": _hours(open_time="0700", close_time="2200", open_sat=True, open_sun=False),
        "is_24hr": False,
        "dispenses_cii": True,
        "specialty_capable": True,
        "compounding_capable": False,
        "accepts_eprescribing": True,
        "rems_programs": ["iPLEDGE", "TIRF_REMS", "CLOZAPINE_REMS"],
        "mail_order_capable": True,
        "languages_spoken": ["en", "es"],
        "surescripts_active": True,
        "payer_networks": ALL_PBM_NETWORKS,
        "state_license": "TX-PH-007654",
        # Licensed in all states served by patients in the seed data
        "state_licensed_in": ["AL", "AZ", "CA", "CO", "FL", "GA", "IL", "MI",
                               "NC", "NJ", "NY", "OH", "OR", "PA", "TX", "VA", "WA"],
        "updated_at": "2026-01-15T08:00:00Z",
    },
]


def _validate() -> None:
    ncpdp_ids = [p["ncpdp_id"] for p in PHARMACIES]
    expected_retail = {"1234567", "2345678", "3456789", "4567890", "5678901", "6789012"}
    expected_mail   = {"7654321"}

    assert set(ncpdp_ids) == expected_retail | expected_mail, \
        f"NCPDP IDs mismatch: {set(ncpdp_ids)}"
    assert len(PHARMACIES) == 7
    assert sum(p["pharmacy_type"] == "MAIL_ORDER" for p in PHARMACIES) == 1
    assert sum(p["pharmacy_type"] == "RETAIL" for p in PHARMACIES) == 6
    # EC-07: CA retail must not have iPLEDGE
    ca_pharmacy = next(p for p in PHARMACIES if p["ncpdp_id"] == "3456789")
    assert "iPLEDGE" not in ca_pharmacy["rems_programs"], \
        "ncpdp_id 3456789 must remain non-enrolled in iPLEDGE for EC-07"
    # Mail-order must be multi-state licensed and 90-day capable
    mail_pharmacy = next(p for p in PHARMACIES if p["ncpdp_id"] == "7654321")
    assert mail_pharmacy["mail_order_capable"]
    assert len(mail_pharmacy["state_licensed_in"]) >= 10
    # All pharmacies must accept e-prescribing and be Surescripts-active
    assert all(p["accepts_eprescribing"] and p["surescripts_active"] for p in PHARMACIES)
    # All 10-digit NPIs unique
    npis = [p["npi"] for p in PHARMACIES]
    assert len(set(npis)) == len(npis)
    assert all(len(n) == 10 for n in npis)


_validate()
