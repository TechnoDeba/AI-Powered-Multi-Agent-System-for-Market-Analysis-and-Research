"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 2 LangGraph State.

Defines SupervisorState (TypedDict) with deterministic reducers for safe
parallel agent fan-out/fan-in without cross-request state leakage.
"""

from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict

from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    DEFAULT_MAX_RETRIES,
    ReportLifecycleStatus,
    ResearchIntent,
    SUPPORTED_AGENT_IDS,
)


def _merge_dicts(left: Optional[Dict[str, Any]], right: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Non-mutating shallow dict merge reducer for parallel LangGraph nodes."""
    merged: Dict[str, Any] = dict(left or {})
    if right:
        merged.update(right)
    return merged


def _append_lists(left: Optional[List[Any]], right: Optional[List[Any]]) -> List[Any]:
    """Non-mutating list append reducer for parallel LangGraph nodes."""
    combined: List[Any] = list(left or [])
    if right:
        combined.extend(right)
    return combined


class SupervisorState(TypedDict):
    """LangGraph-compatible state container for a single supervised research run."""

    # Request identity & target metadata
    task_id: Optional[int]
    user_id: int
    raw_query: str
    ticker: str
    company_name: Optional[str]
    market: str
    period: str

    # Planning & execution tracking
    research_intent: str
    selected_agents: List[str]
    research_plan: List[Dict[str, Any]]
    agent_status: Annotated[Dict[str, str], _merge_dicts]

    # Shared Market Data telemetry (fetched once in prerequisite node)
    shared_overview: Optional[Dict[str, Any]]
    shared_history: Optional[Dict[str, Any]]
    shared_financials: Optional[Dict[str, Any]]

    # Validated outputs, errors & bounded retries
    agent_outputs: Annotated[Dict[str, Any], _merge_dicts]
    validation_errors: Annotated[Dict[str, List[Dict[str, Any]]], _merge_dicts]
    retry_counts: Annotated[Dict[str, int], _merge_dicts]
    max_retries: int

    # Cross-module synthesis & final report
    conflicts: Annotated[List[Dict[str, Any]], _append_lists]
    missing_information: Annotated[List[Dict[str, Any]], _append_lists]
    warnings: Annotated[List[str], _append_lists]
    final_report: Optional[Dict[str, Any]]
    report_status: str


def create_initial_supervisor_state(
    *,
    user_id: int,
    ticker: str,
    market: str = "NASDAQ",
    period: str = "1y",
    raw_query: str = "",
    company_name: Optional[str] = None,
    task_id: Optional[int] = None,
    research_intent: str = ResearchIntent.COMPREHENSIVE.value,
    selected_agents: Optional[List[str]] = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> SupervisorState:
    """
    Factory creating a fresh, isolated SupervisorState per research request.
    Ensures every mutable container is newly instantiated (no cross-request leakage).
    """
    agents = list(selected_agents) if selected_agents is not None else list(SUPPORTED_AGENT_IDS)
    return {
        "task_id": task_id,
        "user_id": user_id,
        "raw_query": raw_query,
        "ticker": ticker.strip().upper(),
        "company_name": company_name,
        "market": market.strip().upper(),
        "period": period.strip().lower(),
        "research_intent": research_intent,
        "selected_agents": agents,
        "research_plan": [],
        "agent_status": {agent_id: AgentExecutionStatus.PENDING.value for agent_id in agents},
        "shared_overview": None,
        "shared_history": None,
        "shared_financials": None,
        "agent_outputs": {},
        "validation_errors": {},
        "retry_counts": {agent_id: 0 for agent_id in agents},
        "max_retries": max_retries,
        "conflicts": [],
        "missing_information": [],
        "warnings": [],
        "final_report": None,
        "report_status": ReportLifecycleStatus.PENDING.value,
    }
