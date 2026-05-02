"""
eRx Platform — LangGraph StateGraph definition.

Defines ErxState, all node registrations, edges, and compiles
the graph with MongoDB checkpointing + human-in-the-loop interrupt.

See: eRx_Platform_Planning_v4.docx Section 1.2 for the full graph design.
"""

from __future__ import annotations

from typing import Annotated
import operator
from typing import TypedDict


class ErxState(TypedDict):
    """Shared state passed between all LangGraph nodes."""

    order_id: str
    raw_event: dict                              # incoming NCPDP/FHIR payload
    patient: dict | None
    provider: dict | None
    prescriber: dict | None
    drug: dict | None
    sig: dict | None
    eligibility: dict | None
    prior_auth: dict | None
    pharmacy: dict | None
    drug_interactions: list[dict]
    errors: Annotated[list[str], operator.add]
    requires_pa: bool
    requires_supervisor: bool                   # PA/NP ordering CII without MD co-sign
    status: str
    audit_trail: Annotated[list[dict], operator.add]
    # Human override fields
    requires_human: bool
    human_context: dict | None
    human_decision: str | None                  # APPROVED | REJECTED | OVERRIDDEN
    human_input: dict | None
    agent_confidences: dict                     # {domain: 0.0–1.0}
    sop_flags: Annotated[list[dict], operator.add]


# TODO: Build graph with StateGraph, nodes, conditional edges, checkpointer
# See planning doc Section 1.2 for the full topology.
