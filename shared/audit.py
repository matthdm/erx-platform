"""
eRx Platform — HIPAA audit log writer.

Writes to the audit_log MongoDB collection (insert-only, append-only).
Never update or delete from this collection.

Usage:
    from shared.audit import write_audit
    await write_audit(
        domain="patient",
        action="patient.lookup",
        actor="agent:patient",
        outcome="PASS",
        order_id="...",           # optional
        patient_id="...",         # optional — stored as one-way hash
        input_summary="...",      # optional — must NEVER contain PHI
        sop_references=["SOP-PAT-001"],
        phi_accessed=True,
    )
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from shared.security import hash_for_audit

sys.path.insert(0, str(Path(__file__).parent.parent / "schemas"))
from canonical_schemas import AuditLog  # noqa: E402


async def write_audit(
    *,
    domain: str,
    action: str,
    actor: str,
    outcome: str,
    order_id: str | None = None,
    patient_id: str | None = None,
    input_summary: str | None = None,
    sop_references: list[str] | None = None,
    state_rules_applied: list[str] | None = None,
    duration_ms: int | None = None,
    phi_accessed: bool = False,
) -> None:
    """
    Append an immutable HIPAA audit record.

    Args:
        domain:               Domain agent name (e.g. "patient", "drug").
        action:               Dot-notation event (e.g. "patient.lookup", "drug.interaction.check").
        actor:                "agent:{domain}" or "human:{email}" or "system".
        outcome:              "PASS" | "FAIL" | "ESCALATE" | "APPROVED" | "REJECTED".
        order_id:             eRx order being processed (if any).
        patient_id:           If provided, stored as one-way SHA-256 hash — NEVER raw PHI.
        input_summary:        Brief plain-text description — MUST NOT contain PHI.
        sop_references:       SOP rule codes applied (e.g. ["SOP-PAT-001", "SOP-PAT-006"]).
        state_rules_applied:  State-specific rule codes applied.
        duration_ms:          Tool execution time in milliseconds.
        phi_accessed:         True if the tool read or wrote PHI fields.
    """
    entry = AuditLog(
        timestamp=datetime.now(timezone.utc),
        domain=domain,
        action=action,
        actor=actor,
        outcome=outcome,
        order_id=order_id,
        patient_id_hash=hash_for_audit(patient_id) if patient_id else None,
        input_summary=input_summary,
        sop_references=sop_references or [],
        state_rules_applied=state_rules_applied or [],
        duration_ms=duration_ms,
        phi_accessed=phi_accessed,
    )
    await entry.insert()
