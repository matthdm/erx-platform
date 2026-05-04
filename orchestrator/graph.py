"""
eRx Platform - LangGraph StateGraph definition.

Graph topology:
  START -> gather -> planner -> provider -> prescriber -> [supervisor_review] -> eligibility
  eligibility -> [prior_auth] -> pharmacy -> END

Hard stops route directly to END with status=DENIED.
Human-in-the-loop: interrupt_before=["supervisor_review"].
Checkpointing: MongoDBSaver persists every superstep.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.mongodb import MongoDBSaver

from orchestrator.nodes.gather import gather_node
from orchestrator.nodes.planner import planner_node
from orchestrator.nodes.provider import provider_node
from orchestrator.nodes.prescriber import prescriber_node
from orchestrator.nodes.supervisor_review import supervisor_review_node
from orchestrator.nodes.eligibility import eligibility_node
from orchestrator.nodes.prior_auth import prior_auth_node
from orchestrator.nodes.pharmacy import pharmacy_node


# ---------------------------------------------------------------------------
# Shared workflow state
# ---------------------------------------------------------------------------

class ErxState(TypedDict, total=False):
    """Shared state passed between all LangGraph nodes."""

    order_id: str
    raw_event: dict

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
    audit_trail: Annotated[list[dict], operator.add]
    sop_flags: Annotated[list[dict], operator.add]

    requires_pa: bool
    requires_supervisor: bool
    status: str

    requires_human: bool
    human_context: dict | None
    human_decision: str | None
    human_input: dict | None
    human_override: dict | None

    agent_confidences: dict

    # Planner outputs - populated after gather, consumed by domain agents
    sop_context: dict           # {domain: system_prompt_str} pre-fetched by planner
    plan: dict                  # {risk_level, domains_needing_llm, edge_cases, ...}
    order_classification: dict  # raw LLM classification output


# ---------------------------------------------------------------------------
# Routing functions
# ---------------------------------------------------------------------------

def route_after_gather(state: ErxState) -> str:
    """Hard stop if patient or drug lookup failed."""
    if state.get("status") == "ERROR" or _has_hard_stop(state):
        return END
    return "planner"


def route_after_planner(state: ErxState) -> str:
    """Hard stop if planner encountered a fatal error, otherwise continue."""
    if state.get("status") in ("ERROR", "DENIED") or _has_hard_stop(state):
        return END
    return "provider"


def route_after_provider(state: ErxState) -> str:
    """Hard stop on OIG exclusion."""
    if state.get("status") in ("DENIED", "ERROR") or _has_hard_stop(state):
        return END
    return "prescriber"


def route_after_prescriber(state: ErxState) -> str:
    """Route to supervisor_review if NP/PA needs co-sign, otherwise eligibility."""
    if state.get("status") in ("DENIED", "ERROR"):
        return END
    if _has_hard_stop(state):
        return END
    if state.get("requires_supervisor"):
        return "supervisor_review"
    return "eligibility"


def route_after_supervisor(state: ErxState) -> str:
    """DENIED -> END; APPROVED/OVERRIDDEN -> eligibility; still pending -> END."""
    if state.get("status") == "DENIED":
        return END
    if state.get("requires_human"):
        return END
    return "eligibility"


def route_after_eligibility(state: ErxState) -> str:
    """PA required -> prior_auth; otherwise -> pharmacy."""
    if state.get("status") in ("DENIED", "ERROR"):
        return END
    if _has_hard_stop(state):
        return END
    if state.get("requires_pa"):
        return "prior_auth"
    return "pharmacy"


def route_after_prior_auth(state: ErxState) -> str:
    """PA approved -> pharmacy; denied/pending -> END."""
    pa = state.get("prior_auth") or {}
    if pa.get("status") == "APPROVED":
        return "pharmacy"
    return END


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _has_hard_stop(state: ErxState) -> bool:
    """Return True if any accumulated error contains 'HARD STOP'."""
    return any("HARD STOP" in e for e in (state.get("errors") or []))


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build_graph(checkpointer: MongoDBSaver | None = None):
    """
    Compile and return the eRx StateGraph.

    Pass checkpointer=None in unit tests that don't need persistence.
    """
    workflow = StateGraph(ErxState)

    workflow.add_node("gather",            gather_node)
    workflow.add_node("planner",           planner_node)
    workflow.add_node("provider",          provider_node)
    workflow.add_node("prescriber",        prescriber_node)
    workflow.add_node("supervisor_review", supervisor_review_node)
    workflow.add_node("eligibility",       eligibility_node)
    workflow.add_node("prior_auth",        prior_auth_node)
    workflow.add_node("pharmacy",          pharmacy_node)

    workflow.add_edge(START, "gather")

    workflow.add_conditional_edges(
        "gather",
        route_after_gather,
        {"planner": "planner", END: END},
    )
    workflow.add_conditional_edges(
        "planner",
        route_after_planner,
        {"provider": "provider", END: END},
    )
    workflow.add_conditional_edges(
        "provider",
        route_after_provider,
        {"prescriber": "prescriber", END: END},
    )
    workflow.add_conditional_edges(
        "prescriber",
        route_after_prescriber,
        {
            "supervisor_review": "supervisor_review",
            "eligibility": "eligibility",
            END: END,
        },
    )
    workflow.add_conditional_edges(
        "supervisor_review",
        route_after_supervisor,
        {"eligibility": "eligibility", END: END},
    )
    workflow.add_conditional_edges(
        "eligibility",
        route_after_eligibility,
        {"prior_auth": "prior_auth", "pharmacy": "pharmacy", END: END},
    )
    workflow.add_conditional_edges(
        "prior_auth",
        route_after_prior_auth,
        {"pharmacy": "pharmacy", END: END},
    )
    workflow.add_edge("pharmacy", END)

    compile_kwargs: dict[str, Any] = {
        "interrupt_before": ["supervisor_review"],
    }
    if checkpointer is not None:
        compile_kwargs["checkpointer"] = checkpointer

    return workflow.compile(**compile_kwargs)


# ---------------------------------------------------------------------------
# Async factory for production use
# ---------------------------------------------------------------------------

async def create_app(mongodb_uri: str, db_name: str = "erx_platform"):
    """
    Create and return a compiled graph with a live MongoDB checkpointer.

    Call once at orchestrator startup and cache the result.
    """
    from pymongo import MongoClient
    client = MongoClient(mongodb_uri)
    checkpointer = MongoDBSaver(client, db_name=db_name)
    return build_graph(checkpointer=checkpointer)
