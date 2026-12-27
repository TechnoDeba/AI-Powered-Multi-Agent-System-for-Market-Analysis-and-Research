"""
Module 7 — Step 2 Focused Tests:
Validates LangGraph/langchain-core compatibility, Supervisor Pydantic v2 schemas,
and SupervisorState parallel reducer isolation.
"""

import pytest
from pydantic import ValidationError
from langgraph.graph import StateGraph, START, END

from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    AgentOutput,
    AgentTaskStatus,
    ConflictSeverity,
    DEFAULT_MAX_RETRIES,
    MAX_ALLOWED_RETRIES,
    MissingInformation,
    ReportLifecycleStatus,
    ResearchConflict,
    ResearchIntent,
    ResearchPlan,
    ResearchPlanStep,
    SUPPORTED_AGENT_IDS,
    SupervisorProgressResponse,
    SupervisorResearchRequest,
    SupervisorResearchResponse,
    ValidationIssue,
)
from app.agents.supervisor.state import SupervisorState, create_initial_supervisor_state


def test_request_schema_validation_and_defaults():
    req = SupervisorResearchRequest(ticker=" infy.ns ", raw_query="Full risk & fundamental check")
    assert req.ticker == "INFY.NS"
    assert req.period == "1y"
    assert req.research_intent == ResearchIntent.COMPREHENSIVE
    assert req.max_retries == DEFAULT_MAX_RETRIES == 2
    assert req.confidence == 95
    assert req.selected_agents is None

    custom_req = SupervisorResearchRequest(
        ticker="aapl",
        period="6mo",
        market="nasdaq",
        selected_agents=["market_data", "risk", "risk"],
        confidence=99,
        max_retries=3,
    )
    assert custom_req.ticker == "AAPL"
    assert custom_req.market == "NASDAQ"
    assert custom_req.selected_agents == ["market_data", "risk"]
    assert custom_req.research_intent == ResearchIntent.CUSTOM
    assert custom_req.confidence == 99
    assert custom_req.max_retries == 3


@pytest.mark.parametrize(
    "kwargs",
    [
        {"ticker": ""},
        {"ticker": "INVALID$$$"},
        {"ticker": "TOO_LONG_TICKER_SYMBOL_123"},
        {"ticker": "AAPL", "period": "10y"},
        {"ticker": "AAPL", "period": "daily"},
        {"ticker": "AAPL", "market": "LSE"},
        {"ticker": "AAPL", "confidence": 90},
        {"ticker": "AAPL", "selected_agents": []},
        {"ticker": "AAPL", "selected_agents": ["unknown_agent"]},
        {"ticker": "AAPL", "max_retries": -1},
        {"ticker": "AAPL", "max_retries": MAX_ALLOWED_RETRIES + 1},
    ],
)
def test_invalid_ticker_period_and_request_bounds_rejected(kwargs):
    with pytest.raises(ValidationError):
        SupervisorResearchRequest(**kwargs)


def test_agent_status_enum_and_task_progress_validation():
    expected_statuses = {
        "pending",
        "running",
        "completed",
        "retrying",
        "failed",
        "unavailable",
        "skipped",
    }
    assert {s.value for s in AgentExecutionStatus} == expected_statuses

    task_status = AgentTaskStatus(
        agent_id="risk",
        module_name="Module 6 — Risk Analysis",
        status=AgentExecutionStatus.RETRYING,
        retry_count=1,
        max_retries=DEFAULT_MAX_RETRIES,
    )
    assert task_status.status == AgentExecutionStatus.RETRYING
    assert task_status.retry_count == 1
    assert task_status.max_retries == 2

    progress = SupervisorProgressResponse(
        task_id=42,
        ticker="TCS.NS",
        report_status=ReportLifecycleStatus.RUNNING,
        current_step="risk",
        completed_agents=3,
        total_agents=5,
        progress_pct=60.0,
        agent_statuses=[task_status],
    )
    assert progress.progress_pct == 60.0
    assert progress.agent_statuses[0].status == AgentExecutionStatus.RETRYING


def test_supervisor_state_initialization_and_isolation():
    s1 = create_initial_supervisor_state(user_id=1, ticker="aapl", market="nasdaq", period="1y")
    s2 = create_initial_supervisor_state(user_id=2, ticker="tcs.ns", market="nse", period="6mo")

    assert s1["ticker"] == "AAPL"
    assert s1["market"] == "NASDAQ"
    assert s1["max_retries"] == DEFAULT_MAX_RETRIES
    assert s1["report_status"] == ReportLifecycleStatus.PENDING.value
    assert list(s1["selected_agents"]) == list(SUPPORTED_AGENT_IDS)
    assert all(st == AgentExecutionStatus.PENDING.value for st in s1["agent_status"].values())
    assert all(cnt == 0 for cnt in s1["retry_counts"].values())

    # Mutating s1 must never affect s2
    s1["agent_status"]["risk"] = AgentExecutionStatus.FAILED.value
    s1["retry_counts"]["risk"] = 2
    s1["warnings"].append("Test warning")
    assert s2["agent_status"]["risk"] == AgentExecutionStatus.PENDING.value
    assert s2["retry_counts"]["risk"] == 0
    assert s2["warnings"] == []


def test_langgraph_state_graph_parallel_fanout_compatibility():
    def branch_a(state: SupervisorState):
        return {
            "agent_status": {"fundamental": AgentExecutionStatus.COMPLETED.value},
            "agent_outputs": {"fundamental": {"status": "ok"}},
            "warnings": ["warn_a"],
        }

    def branch_b(state: SupervisorState):
        return {
            "agent_status": {"risk": AgentExecutionStatus.UNAVAILABLE.value},
            "missing_information": [{"agent_id": "risk", "reason": "< 30 observations"}],
            "warnings": ["warn_b"],
        }

    graph = StateGraph(SupervisorState)
    graph.add_node("branch_a", branch_a)
    graph.add_node("branch_b", branch_b)
    graph.add_edge(START, "branch_a")
    graph.add_edge(START, "branch_b")
    graph.add_edge("branch_a", END)
    graph.add_edge("branch_b", END)
    compiled = graph.compile()

    initial = create_initial_supervisor_state(user_id=7, ticker="INFY.NS", market="NSE")
    final = compiled.invoke(initial)

    assert final["agent_status"]["fundamental"] == "completed"
    assert final["agent_status"]["risk"] == "unavailable"
    assert final["agent_outputs"]["fundamental"] == {"status": "ok"}
    assert len(final["missing_information"]) == 1
    assert set(final["warnings"]) == {"warn_a", "warn_b"}


def test_missing_unavailable_conflict_and_response_representation():
    unavailable_out = AgentOutput(
        agent_id="risk",
        status=AgentExecutionStatus.UNAVAILABLE,
        schema_valid=True,
        summary="Insufficient observations (< 30 trading days) for 1mo lookback.",
        data=None,
        warnings=["Statistical reliability floor not met."],
    )
    missing_item = MissingInformation(
        agent_id="risk",
        section="Historical VaR & Composite Risk Score",
        status=AgentExecutionStatus.UNAVAILABLE,
        reason="1mo window returned 21 trading sessions (< 30 required).",
    )
    issue = ValidationIssue(
        agent_id="news_sentiment",
        field="articles",
        code="provider_timeout",
        message="Upstream provider timed out.",
        recoverable=True,
    )
    conflict = ResearchConflict(
        conflict_id="c1",
        title="Bullish Technical Momentum vs Negative Earnings Sentiment",
        severity=ConflictSeverity.HIGH,
        agents_involved=["technical_ml", "news_sentiment"],
        signal_a="Upward OLS trend",
        signal_b="Negative sentiment (-0.42)",
        explanation="Price trend diverges from recent news coverage.",
    )
    plan = ResearchPlan(
        ticker="TCS.NS",
        period="1y",
        research_intent=ResearchIntent.COMPREHENSIVE,
        selected_agents=list(SUPPORTED_AGENT_IDS),
        steps=[
            ResearchPlanStep(
                step_order=1,
                agent_id="market_data",
                module_name="Module 1 — Market Data",
                objective="Fetch validated OHLCV & overview",
            )
        ],
    )

    resp = SupervisorResearchResponse(
        task_id=101,
        user_id=1,
        ticker="TCS.NS",
        company_name="Tata Consultancy Services Limited",
        market="NSE",
        period="1y",
        research_intent=ResearchIntent.COMPREHENSIVE,
        research_plan=plan,
        report_status=ReportLifecycleStatus.COMPLETED_WITH_GAPS,
        agent_outputs={"risk": unavailable_out},
        validation_errors=[issue],
        conflicts=[conflict],
        missing_information=[missing_item],
        warnings=["Risk section unavailable for 1mo lookback."],
    )
    assert resp.report_status == ReportLifecycleStatus.COMPLETED_WITH_GAPS
    assert resp.agent_outputs["risk"].data is None
    assert resp.missing_information[0].status == AgentExecutionStatus.UNAVAILABLE
    assert resp.conflicts[0].severity == ConflictSeverity.HIGH
