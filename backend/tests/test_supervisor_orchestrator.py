"""
Module 7 — Step 3 Focused Tests:
Validates deterministic ResearchPlanner, 13-node LangGraph SupervisorAgent graph,
prerequisite routing, parallel fan-out/merging, bounded retries, conflict detection,
and final report synthesis without invoking live Modules 1–6 providers.
"""

import pytest

from app.agents.supervisor.orchestrator import (
    InsufficientDataAgentError,
    InvalidInputAgentError,
    SupervisorAgent,
    TransientAgentError,
)
from app.agents.supervisor.planner import build_research_plan
from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    ReportLifecycleStatus,
    ResearchIntent,
    SUPPORTED_AGENT_IDS,
)


def _ok_handlers(order_log=None):
    def _make(agent_id, data, extra=None):
        def _fn(state):
            if order_log is not None:
                order_log.append(agent_id)
            out = {
                "status": "completed",
                "summary": f"{agent_id} ok",
                "data": data,
                "warnings": [],
            }
            if extra:
                out.update(extra)
            return out
        return _fn

    return {
        "market_data": _make(
            "market_data",
            {"quality_score": 98},
            extra={"company_name": "Infosys Limited", "shared_overview": {"ticker": "INFY.NS"}},
        ),
        "fundamental": _make("fundamental", {"pe_ratio": 24.5}),
        "technical_ml": _make("technical_ml", {"trend_classification": "Upward Trend"}),
        "news_sentiment": _make("news_sentiment", {"overall_sentiment": "positive"}),
        "risk": _make("risk", {"overall_risk_score": 45.2, "risk_classification": "Moderate Risk"}),
    }


def test_graph_compilation_contains_all_13_nodes():
    agent = SupervisorAgent()
    nodes = set(agent.graph.get_graph().nodes.keys())
    expected = {
        "understand_request",
        "plan_research",
        "initialize_agent_status",
        "run_market_data_validation",
        "prepare_parallel_execution",
        "run_fundamental",
        "run_technical_ml",
        "run_news_sentiment",
        "run_risk_analysis",
        "validate_agent_results",
        "detect_conflicts",
        "synthesize_report",
        "finalize_workflow",
    }
    assert expected.issubset(nodes)


def test_comprehensive_and_focused_research_planning():
    comp = build_research_plan(ticker="infy.ns", period="1y", research_intent=ResearchIntent.COMPREHENSIVE)
    assert comp.ticker == "INFY.NS"
    assert comp.selected_agents == list(SUPPORTED_AGENT_IDS)
    assert comp.steps[0].agent_id == "market_data"
    assert any("market_data" in s.depends_on for s in comp.steps if s.agent_id == "risk")

    sent_only = build_research_plan(ticker="AAPL", research_intent=ResearchIntent.SENTIMENT)
    assert sent_only.selected_agents == ["news_sentiment"]

    risk_focused = build_research_plan(ticker="AAPL", selected_agents=["risk"])
    assert risk_focused.selected_agents == ["market_data", "risk"]
    assert risk_focused.research_intent == ResearchIntent.CUSTOM

    with pytest.raises(ValueError):
        build_research_plan(ticker="AAPL", selected_agents=["nonexistent_agent"])


def test_market_data_prerequisite_routing_and_parallel_execution():
    order_log = []
    agent = SupervisorAgent(handlers=_ok_handlers(order_log))
    final = agent.run(user_id=1, ticker="infy.ns", period="1y")

    assert order_log[0] == "market_data"
    assert set(order_log[1:]) == {"fundamental", "technical_ml", "news_sentiment", "risk"}
    assert final["company_name"] == "Infosys Limited"
    assert final["shared_overview"] == {"ticker": "INFY.NS"}
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED.value
    assert all(
        final["agent_status"][a] == AgentExecutionStatus.COMPLETED.value
        for a in SUPPORTED_AGENT_IDS
    )
    assert len(final["agent_outputs"]) == 5


def test_market_data_failure_skips_dependent_agents_but_runs_news():
    handlers = _ok_handlers()

    def _fail_md(state):
        raise InvalidInputAgentError("Delisted ticker cannot be fetched.")

    handlers["market_data"] = _fail_md
    agent = SupervisorAgent(handlers=handlers)
    final = agent.run(user_id=1, ticker="AAPL", period="1y")

    assert final["agent_status"]["market_data"] == AgentExecutionStatus.FAILED.value
    assert final["agent_status"]["fundamental"] == AgentExecutionStatus.SKIPPED.value
    assert final["agent_status"]["technical_ml"] == AgentExecutionStatus.SKIPPED.value
    assert final["agent_status"]["risk"] == AgentExecutionStatus.SKIPPED.value
    assert final["agent_status"]["news_sentiment"] == AgentExecutionStatus.COMPLETED.value
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED_WITH_GAPS.value


def test_transient_retry_routing_succeeds_before_limit():
    attempts = {"risk": 0}
    handlers = _ok_handlers()

    def _flaky_risk(state):
        attempts["risk"] += 1
        if attempts["risk"] == 1:
            raise TransientAgentError("Temporary upstream timeout")
        return {
            "status": "completed",
            "summary": "Recovered on retry",
            "data": {"overall_risk_score": 42.0, "risk_classification": "Moderate Risk"},
        }

    handlers["risk"] = _flaky_risk
    agent = SupervisorAgent(handlers=handlers)
    final = agent.run(user_id=2, ticker="TCS.NS", max_retries=2)

    assert attempts["risk"] == 2
    assert final["retry_counts"]["risk"] == 1
    assert final["agent_status"]["risk"] == AgentExecutionStatus.COMPLETED.value
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED.value


def test_retry_exhaustion_marks_failed_and_completed_with_gaps():
    attempts = {"news_sentiment": 0}
    handlers = _ok_handlers()

    def _always_timeout(state):
        attempts["news_sentiment"] += 1
        raise TransientAgentError("News provider 503")

    handlers["news_sentiment"] = _always_timeout
    agent = SupervisorAgent(handlers=handlers)
    final = agent.run(user_id=3, ticker="AAPL", max_retries=2)

    assert attempts["news_sentiment"] == 3  # initial + 2 bounded retries
    assert final["retry_counts"]["news_sentiment"] == 2
    assert final["agent_status"]["news_sentiment"] == AgentExecutionStatus.FAILED.value
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED_WITH_GAPS.value
    assert any(m["agent_id"] == "news_sentiment" for m in final["missing_information"])


def test_non_retryable_invalid_input_and_insufficient_data_handling():
    # 1. Invalid ticker halted at understand_request
    agent = SupervisorAgent(handlers=_ok_handlers())
    bad = agent.run(user_id=1, ticker="BAD$$$", period="10y")
    assert bad["report_status"] == ReportLifecycleStatus.FAILED.value
    assert "supervisor" in bad["validation_errors"]
    assert bad["final_report"]["ticker"] == "BAD$$$"

    # 2. Insufficient data is NOT retried and stays failed/unavailable honestly
    attempts = {"risk": 0}
    handlers = _ok_handlers()

    def _insufficient_risk(state):
        attempts["risk"] += 1
        raise InsufficientDataAgentError("1mo window has < 30 observations")

    handlers["risk"] = _insufficient_risk
    agent2 = SupervisorAgent(handlers=handlers)
    res = agent2.run(user_id=1, ticker="AAPL", period="1mo", max_retries=2)

    assert attempts["risk"] == 1
    assert res["retry_counts"]["risk"] == 0
    assert res["agent_status"]["risk"] == AgentExecutionStatus.FAILED.value
    assert res["report_status"] == ReportLifecycleStatus.COMPLETED_WITH_GAPS.value


def test_unavailable_output_never_marked_completed_and_conflict_synthesized():
    handlers = _ok_handlers()
    handlers["risk"] = lambda state: {
        "status": "completed",  # Even if a handler claims completed with data=None
        "summary": "No risk metrics",
        "data": None,
    }
    handlers["news_sentiment"] = lambda state: {
        "status": "completed",
        "summary": "Negative news coverage",
        "data": {"overall_sentiment": "negative"},
    }
    agent = SupervisorAgent(handlers=handlers)
    final = agent.run(user_id=5, ticker="MSFT", period="1y")

    assert final["agent_status"]["risk"] == AgentExecutionStatus.UNAVAILABLE.value
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED_WITH_GAPS.value
    assert any(c["conflict_id"] == "tech_vs_sentiment" for c in final["conflicts"])

    report = final["final_report"]
    for key in (
        "research_request",
        "ticker",
        "company_name",
        "market",
        "research_plan",
        "selected_agents",
        "agent_execution_statuses",
        "available_results",
        "failed_or_unavailable_analyses",
        "missing_information",
        "validation_warnings",
        "conflicting_findings",
        "research_limitations",
    ):
        assert key in report
    assert "risk" not in report["available_results"]
    assert "risk" in report["failed_or_unavailable_analyses"]
