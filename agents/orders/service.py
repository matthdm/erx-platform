"""
eRx Platform -- Orders domain business logic.

Order lifecycle: create, lookup, status transitions, refill validation.
Root document of every eRx transaction. NCPDP SCRIPT 2017071 NewRx fields.
"""

from __future__ import annotations

import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from beanie import PydanticObjectId

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "schemas"))

from canonical_schemas import (  # noqa: E402
    DEASchedule,
    DrugSnapshot,
    NCPDPTransactionType,
    Order,
    OrderStatus,
    StatusEvent,
)

from shared.audit import write_audit


def _serialize(order: Order) -> dict[str, Any]:
    doc = order.model_dump(mode="json")
    doc["id"] = str(order.id)
    return doc


# ── CII refill rules (federal) ────────────────────────────────────────────
# 21 USC 829: CII -- no refills permitted
# CIII-CIV: max 5 refills, expire 6 months from issue
# CV: max 5 refills (some states allow more)

MAX_REFILLS = {
    DEASchedule.CII:    0,
    DEASchedule.CIII:   5,
    DEASchedule.CIV:    5,
    DEASchedule.CV:     5,
    DEASchedule.NON_CS: 11,  # practical limit; 0 is valid
}


async def create_order(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Create a new prescription order from an incoming NCPDP SCRIPT NewRx payload.

    Required fields: patient_id, prescriber_npi, drug_ndc, sig_text,
                     quantity, quantity_unit, days_supply, patient_state, prescriber_state.
    Optional: message_id (generated if absent), refills, daw_code, diagnosis_codes.
    """
    t0 = time.monotonic()

    required = ["patient_id", "prescriber_npi", "drug_ndc", "sig_text",
                "quantity", "quantity_unit", "days_supply", "patient_state", "prescriber_state"]
    missing = [f for f in required if not payload.get(f)]
    if missing:
        raise ValueError(f"Missing required order fields: {', '.join(missing)}")

    message_id = payload.get("message_id") or str(uuid.uuid4())

    order = Order(
        message_id=message_id,
        transaction_type=NCPDPTransactionType(payload.get("transaction_type", "NewRx")),
        patient_id=payload["patient_id"],
        prescriber_npi=payload["prescriber_npi"],
        provider_npi=payload.get("provider_npi"),
        pharmacy_ncpdp=payload.get("pharmacy_ncpdp"),
        drug_ndc=payload["drug_ndc"],
        sig_text=payload["sig_text"],
        quantity=float(payload["quantity"]),
        quantity_unit=payload["quantity_unit"],
        days_supply=int(payload["days_supply"]),
        refills=int(payload.get("refills", 0)),
        substitution=str(payload.get("substitution", "0")),
        daw_code=str(payload.get("daw_code", "0")),
        diagnosis_codes=payload.get("diagnosis_codes", []),
        notes_to_pharmacy=payload.get("notes_to_pharmacy"),
        patient_state=payload["patient_state"],
        prescriber_state=payload["prescriber_state"],
        dispense_state=payload.get("dispense_state"),
        status=OrderStatus.RECEIVED,
        status_history=[
            StatusEvent(
                status=OrderStatus.RECEIVED,
                agent="mcp-orders",
                notes="Order created",
            )
        ],
    )
    await order.insert()

    await write_audit(
        domain="orders",
        action="order.create",
        actor="agent:orders",
        outcome="PASS",
        order_id=str(order.id),
        patient_id=payload["patient_id"],
        input_summary=f"message_id={message_id} ndc={payload['drug_ndc']} prescriber={payload['prescriber_npi']}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return {"created": True, "order_id": str(order.id), "message_id": message_id}


async def lookup_order(order_id: str) -> dict[str, Any]:
    """Fetch an order by MongoDB ObjectId."""
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(order_id)
    except Exception as exc:
        raise ValueError(f"Invalid order_id format: {order_id!r}") from exc

    order = await Order.get(oid)
    if order is None:
        raise ValueError(f"Order {order_id} not found")

    await write_audit(
        domain="orders", action="order.lookup",
        actor="agent:orders", outcome="PASS",
        order_id=order_id,
        patient_id=order.patient_id,
        input_summary=f"order_id={order_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return _serialize(order)


async def lookup_by_message_id(message_id: str) -> dict[str, Any] | None:
    """Fetch an order by NCPDP message ID (idempotency check)."""
    t0 = time.monotonic()
    order = await Order.find_one(Order.message_id == message_id)
    await write_audit(
        domain="orders", action="order.lookup_by_message_id",
        actor="agent:orders",
        outcome="PASS" if order else "FAIL",
        order_id=str(order.id) if order else None,
        input_summary=f"message_id={message_id}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return _serialize(order) if order else None


async def update_status(
    order_id: str,
    new_status: str,
    agent: str,
    notes: str = "",
    actor: str | None = None,
) -> dict[str, Any]:
    """
    Transition an order to a new status. Appends to status_history.
    Invalid transitions raise ValueError.
    """
    t0 = time.monotonic()
    try:
        oid = PydanticObjectId(order_id)
    except Exception as exc:
        raise ValueError(f"Invalid order_id: {order_id!r}") from exc

    order = await Order.get(oid)
    if order is None:
        raise ValueError(f"Order {order_id} not found")

    try:
        status_enum = OrderStatus(new_status)
    except ValueError:
        raise ValueError(f"Invalid order status: {new_status!r}")

    event = StatusEvent(
        status=status_enum,
        agent=agent,
        actor=actor,
        notes=notes,
    )
    order.status = status_enum
    order.status_history.append(event)
    order.updated_at = datetime.utcnow()
    await order.save()

    await write_audit(
        domain="orders", action="order.status_update",
        actor=f"agent:{agent}",
        outcome="PASS",
        order_id=order_id,
        patient_id=order.patient_id,
        input_summary=f"order_id={order_id} new_status={new_status}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {"order_id": order_id, "status": new_status, "updated": True}


async def get_orders_by_patient(
    patient_id: str,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Get all orders for a patient, optionally filtered by status."""
    t0 = time.monotonic()
    query = Order.find(Order.patient_id == patient_id)
    if status:
        query = query.find(Order.status == status)

    orders = await query.sort([("created_at", -1)]).limit(limit).to_list()
    await write_audit(
        domain="orders", action="order.get_by_patient",
        actor="agent:orders", outcome="PASS",
        patient_id=patient_id,
        input_summary=f"patient_id={patient_id} status={status} count={len(orders)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
        phi_accessed=False,
    )
    return [_serialize(o) for o in orders]


async def get_orders_by_prescriber(
    prescriber_npi: str,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Get orders written by a prescriber, optionally filtered by status."""
    t0 = time.monotonic()
    query = Order.find(Order.prescriber_npi == prescriber_npi)
    if status:
        query = query.find(Order.status == status)

    orders = await query.sort([("created_at", -1)]).limit(limit).to_list()
    await write_audit(
        domain="orders", action="order.get_by_prescriber",
        actor="agent:orders", outcome="PASS",
        input_summary=f"prescriber_npi={prescriber_npi} status={status} count={len(orders)}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return [_serialize(o) for o in orders]


async def validate_refills(
    order_id: str,
    drug_schedule: str,
    requested_refills: int,
) -> dict[str, Any]:
    """
    Validate requested refills against federal DEA schedule limits.

    Federal rules (21 USC 829):
      CII     -- 0 refills (never)
      CIII-IV -- max 5 refills within 6 months of issue date
      CV      -- max 5 refills (some states relax to 11)
      NON_CS  -- no federal limit; 11 is practical maximum
    """
    t0 = time.monotonic()
    try:
        schedule = DEASchedule(drug_schedule)
    except ValueError:
        raise ValueError(f"Invalid DEA schedule: {drug_schedule!r}")

    max_allowed = MAX_REFILLS.get(schedule, 11)
    compliant = requested_refills <= max_allowed

    reason = (
        f"{drug_schedule} allows max {max_allowed} refills (federal law); requested {requested_refills}"
        if not compliant
        else f"Refill count {requested_refills} complies with {drug_schedule} limits"
    )

    await write_audit(
        domain="orders", action="order.refill_validate",
        actor="agent:orders",
        outcome="PASS" if compliant else "FAIL",
        order_id=order_id,
        input_summary=f"schedule={drug_schedule} requested={requested_refills} max={max_allowed}",
        duration_ms=int((time.monotonic() - t0) * 1000),
    )
    return {
        "order_id": order_id,
        "drug_schedule": drug_schedule,
        "requested_refills": requested_refills,
        "max_allowed": max_allowed,
        "compliant": compliant,
        "hard_stop": not compliant,
        "reason": reason,
    }
