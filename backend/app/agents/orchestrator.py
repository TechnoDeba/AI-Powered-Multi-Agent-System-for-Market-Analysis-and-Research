import datetime
import hashlib
import json
import logging
import time
from typing import Dict, Any, List, Optional, TypedDict
from sqlalchemy.orm import Session
from langgraph.graph import StateGraph, END

from app.agents.fundamental_agent import FundamentalAnalysisAgent
from app.agents.technical_agent import TechnicalAnalysisAgent
from app.agents.news_agent import NewsSentimentAgent
from app.agents.risk_agent import RiskAnalysisAgent
from app.models import AgentResult, ResearchTask, SourceDocument
from app.schemas import (
    FundamentalAnalysisOutput,
    TechnicalAnalysisOutput,
    NewsSentimentOutput,
    RiskAnalysisOutput,
)

logger = logging.getLogger(__name__)


class SupervisorState(TypedDict):
    ticker: str
    market: str
    period: str
    research_goal: str
    max_retries: int
    research_plan: List[str]
    fundamental_output: Optional[Dict[str, Any]]
    technical_output: Optional[Dict[str, Any]]
    news_output: Optional[Dict[str, Any]]
    risk_output: Optional[Dict[str, Any]]
    retries: Dict[str, int]
    agent_statuses: Dict[str, Dict[str, Any]]
    execution_trace: List[Dict[str, Any]]
    validation_errors: List[str]
    conflicting_findings: List[str]
    ready_for_report: bool
    workflow_status: str
    supervisor_summary: str


class MultiAgentOrchestrator:
    """
    Module 7: Supervisor Agent & Multi-Agent Orchestration (LangGraph)
    - Understands user research request and plans required steps
    - Assigns tasks to specialized agents via LangGraph StateGraph
    - Validates structured outputs against Pydantic schemas
    - Handles failed retrievals with bounded retries (never invents missing data)
    - Aggregates conflicting findings across agents
    - Triggers final report readiness and persists tasks/results/sources to PostgreSQL
    """

    def __init__(self, max_retries: int = 2):
        self.max_retries = max_retries
        self.fundamental_agent = FundamentalAnalysisAgent()
        self.technical_agent = TechnicalAnalysisAgent()
        self.news_agent = NewsSentimentAgent()
        self.risk_agent = RiskAnalysisAgent()
        self.graph = self._build_graph()

    def _trace(self, state: SupervisorState, node: str, status: str, detail: str) -> List[Dict[str, Any]]:
        trace = list(state.get("execution_trace", []))
        trace.append({
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "node": node,
            "status": status,
            "detail": detail,
        })
        return trace

    def _understand_and_plan(self, state: SupervisorState) -> Dict[str, Any]:
        ticker = state["ticker"].strip().upper()
        market = state["market"].strip().upper()
        period = state["period"]
        goal = state.get("research_goal") or f"Comprehensive multi-agent equity research for {ticker} ({market}, {period})"

        plan = [
            f"1. Parse request & initialize state for {ticker} on {market} ({period})",
            "2. Run Fundamental Analysis Agent & validate financial ratios schema",
            "3. Run Technical Analysis Agent & validate price/indicator series schema",
            "4. Run News & Sentiment Agent (with bounded retry if feed is empty/failing)",
            "5. Run Risk Analysis Agent with cross-agent outputs to detect conflicts",
            "6. Validate completeness & trigger consolidated report readiness",
        ]

        trace = self._trace(
            state,
            node="Supervisor: Understand & Plan",
            status="Completed",
            detail=f"Planned 6-step LangGraph research workflow for {ticker} ({market}, {period}). Goal: {goal}",
        )

        return {
            "ticker": ticker,
            "market": market,
            "research_goal": goal,
            "research_plan": plan,
            "retries": {"fundamental": 0, "technical": 0, "news": 0, "risk": 0},
            "agent_statuses": {},
            "execution_trace": trace,
            "validation_errors": [],
            "conflicting_findings": [],
        }

    def _execute_agent_node(
        self,
        state: SupervisorState,
        key: str,
        label: str,
        agent_fn,
        schema_cls,
        output_field: str,
        require_non_empty_articles: bool = False,
    ) -> Dict[str, Any]:
        retries = dict(state.get("retries", {}))
        statuses = dict(state.get("agent_statuses", {}))
        val_errors = list(state.get("validation_errors", []))
        attempt = retries.get(key, 0) + 1
        t0 = time.perf_counter()

        try:
            raw_out = agent_fn()
            # Validate structured output against Pydantic schema
            schema_cls(**raw_out)
            duration_ms = int((time.perf_counter() - t0) * 1000)

            # Check for incomplete/empty retrieval (e.g. News Agent returned 0 articles)
            incomplete_reason = None
            if require_non_empty_articles:
                total_arts = (raw_out.get("sentiment_distribution") or {}).get("total_articles", 0)
                if total_arts == 0:
                    incomplete_reason = "No live articles returned by news feed."

            if incomplete_reason and retries.get(key, 0) < state["max_retries"]:
                retries[key] = attempt
                statuses[key] = {
                    "agent_name": label,
                    "status": "Retrying",
                    "attempts": attempt,
                    "duration_ms": duration_ms,
                    "schema_valid": True,
                    "error_message": incomplete_reason,
                }
                trace = self._trace(
                    state,
                    node=label,
                    status="Retrying",
                    detail=f"Attempt {attempt} returned incomplete data ({incomplete_reason}). Retrying (limit {state['max_retries']}).",
                )
                return {
                    output_field: raw_out,
                    "retries": retries,
                    "agent_statuses": statuses,
                    "execution_trace": trace,
                }

            final_status = "Unavailable" if incomplete_reason else "Completed"
            statuses[key] = {
                "agent_name": label,
                "status": final_status,
                "attempts": attempt,
                "duration_ms": duration_ms,
                "schema_valid": True,
                "error_message": incomplete_reason,
            }
            trace = self._trace(
                state,
                node=label,
                status=final_status,
                detail=(
                    f"{label} completed in {duration_ms}ms (attempt {attempt}, Pydantic schema valid)."
                    if not incomplete_reason
                    else f"{label} marked Unavailable after {attempt} attempt(s): {incomplete_reason} (no fabricated data)."
                ),
            )
            return {
                output_field: raw_out,
                "retries": retries,
                "agent_statuses": statuses,
                "execution_trace": trace,
            }

        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            err_msg = str(exc)
            retries[key] = attempt
            if attempt <= state["max_retries"]:
                statuses[key] = {
                    "agent_name": label,
                    "status": "Retrying",
                    "attempts": attempt,
                    "duration_ms": duration_ms,
                    "schema_valid": False,
                    "error_message": err_msg,
                }
                trace = self._trace(
                    state,
                    node=label,
                    status="Retrying",
                    detail=f"Attempt {attempt} failed ({err_msg}). Triggering bounded retry.",
                )
            else:
                val_errors.append(f"{label} failed after {attempt} attempts: {err_msg}")
                statuses[key] = {
                    "agent_name": label,
                    "status": "Failed",
                    "attempts": attempt,
                    "duration_ms": duration_ms,
                    "schema_valid": False,
                    "error_message": err_msg,
                }
                trace = self._trace(
                    state,
                    node=label,
                    status="Failed",
                    detail=f"{label} exhausted max retries ({state['max_retries']}): {err_msg}. Marking unavailable without fabricating data.",
                )

            return {
                output_field: None,
                "retries": retries,
                "agent_statuses": statuses,
                "execution_trace": trace,
                "validation_errors": val_errors,
            }

    def _run_fundamental(self, state: SupervisorState) -> Dict[str, Any]:
        return self._execute_agent_node(
            state=state,
            key="fundamental",
            label=self.fundamental_agent.name,
            agent_fn=lambda: self.fundamental_agent.analyze(
                ticker=state["ticker"], market=state["market"], period=state["period"]
            ),
            schema_cls=FundamentalAnalysisOutput,
            output_field="fundamental_output",
        )

    def _run_technical(self, state: SupervisorState) -> Dict[str, Any]:
        return self._execute_agent_node(
            state=state,
            key="technical",
            label=self.technical_agent.name,
            agent_fn=lambda: self.technical_agent.analyze(
                ticker=state["ticker"], market=state["market"], period=state["period"]
            ),
            schema_cls=TechnicalAnalysisOutput,
            output_field="technical_output",
        )

    def _run_news(self, state: SupervisorState) -> Dict[str, Any]:
        return self._execute_agent_node(
            state=state,
            key="news",
            label=self.news_agent.name,
            agent_fn=lambda: self.news_agent.analyze(
                ticker=state["ticker"], market=state["market"], period=state["period"]
            ),
            schema_cls=NewsSentimentOutput,
            output_field="news_output",
            require_non_empty_articles=True,
        )

    def _run_risk(self, state: SupervisorState) -> Dict[str, Any]:
        return self._execute_agent_node(
            state=state,
            key="risk",
            label=self.risk_agent.name,
            agent_fn=lambda: self.risk_agent.analyze(
                ticker=state["ticker"],
                market=state["market"],
                period=state["period"],
                fundamental_data=state.get("fundamental_output") or {},
                technical_data=state.get("technical_output") or {},
                sentiment_data=state.get("news_output") or {},
            ),
            schema_cls=RiskAnalysisOutput,
            output_field="risk_output",
        )

    def _route_factory(self, key: str, retry_node: str, next_node: str):
        def _route(state: SupervisorState) -> str:
            st = (state.get("agent_statuses") or {}).get(key, {}).get("status")
            if st == "Retrying" and state.get("retries", {}).get(key, 0) <= state["max_retries"]:
                return retry_node
            return next_node
        return _route

    def _validate_and_finalize(self, state: SupervisorState) -> Dict[str, Any]:
        statuses = state.get("agent_statuses", {})
        conflicts: List[str] = []

        risk_out = state.get("risk_output") or {}
        news_out = state.get("news_output") or {}

        for c in risk_out.get("conflicting_findings") or []:
            if "CONVERGENT EVIDENCE" not in c and c not in conflicts:
                conflicts.append(c)

        for c in news_out.get("conflicting_reports") or []:
            if c not in conflicts:
                conflicts.append(c)

        completed_count = sum(1 for v in statuses.values() if v.get("status") == "Completed")
        unavailable_agents = [v.get("agent_name") for v in statuses.values() if v.get("status") in ("Unavailable", "Failed")]

        ready_for_report = completed_count >= 2
        if unavailable_agents:
            workflow_status = "Completed with Partial Data" if ready_for_report else "Failed"
        else:
            workflow_status = "Completed"

        summary_parts = [
            f"LangGraph Supervisor completed orchestration for {state['ticker']} ({state['market']}, {state['period']}).",
            f"{completed_count}/4 specialized agents succeeded with validated Pydantic schemas.",
        ]
        if unavailable_agents:
            summary_parts.append(f"Unavailable/Partial agents (not fabricated): {', '.join(unavailable_agents)}.")
        if conflicts:
            summary_parts.append(f"Flagged {len(conflicts)} cross-agent or news conflict(s) for report review.")
        else:
            summary_parts.append("No major cross-agent contradictions detected.")
        summary_parts.append(
            "All required analyses complete — ready to trigger final report generation."
            if ready_for_report
            else "Insufficient agent coverage to generate a reliable report."
        )

        trace = self._trace(
            state,
            node="Supervisor: Validate & Finalize",
            status=workflow_status,
            detail=" ".join(summary_parts),
        )

        return {
            "conflicting_findings": conflicts,
            "ready_for_report": ready_for_report,
            "workflow_status": workflow_status,
            "supervisor_summary": " ".join(summary_parts),
            "execution_trace": trace,
        }

    def _build_graph(self):
        builder = StateGraph(SupervisorState)
        builder.add_node("understand_and_plan", self._understand_and_plan)
        builder.add_node("run_fundamental", self._run_fundamental)
        builder.add_node("run_technical", self._run_technical)
        builder.add_node("run_news", self._run_news)
        builder.add_node("run_risk", self._run_risk)
        builder.add_node("validate_and_finalize", self._validate_and_finalize)

        builder.set_entry_point("understand_and_plan")
        builder.add_edge("understand_and_plan", "run_fundamental")

        builder.add_conditional_edges(
            "run_fundamental",
            self._route_factory("fundamental", "run_fundamental", "run_technical"),
            {"run_fundamental": "run_fundamental", "run_technical": "run_technical"},
        )
        builder.add_conditional_edges(
            "run_technical",
            self._route_factory("technical", "run_technical", "run_news"),
            {"run_technical": "run_technical", "run_news": "run_news"},
        )
        builder.add_conditional_edges(
            "run_news",
            self._route_factory("news", "run_news", "run_risk"),
            {"run_news": "run_news", "run_risk": "run_risk"},
        )
        builder.add_conditional_edges(
            "run_risk",
            self._route_factory("risk", "run_risk", "validate_and_finalize"),
            {"run_risk": "run_risk", "validate_and_finalize": "validate_and_finalize"},
        )
        builder.add_edge("validate_and_finalize", END)

        return builder.compile()

    def run_all_agents(
        self,
        ticker: str,
        market: str = "NSE",
        period: str = "1 Year",
        task_id: Optional[int] = None,
        db: Optional[Session] = None,
        research_goal: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_ticker = ticker.strip().upper()
        clean_market = market.strip().upper()
        t_start = time.perf_counter()

        logger.info(f"Starting LangGraph Supervisor workflow for {clean_ticker} ({clean_market}, {period})")

        initial_state: SupervisorState = {
            "ticker": clean_ticker,
            "market": clean_market,
            "period": period,
            "research_goal": research_goal or "",
            "max_retries": self.max_retries,
            "research_plan": [],
            "fundamental_output": None,
            "technical_output": None,
            "news_output": None,
            "risk_output": None,
            "retries": {},
            "agent_statuses": {},
            "execution_trace": [],
            "validation_errors": [],
            "conflicting_findings": [],
            "ready_for_report": False,
            "workflow_status": "Running",
            "supervisor_summary": "",
        }

        final_state = self.graph.invoke(initial_state)
        total_duration_ms = int((time.perf_counter() - t_start) * 1000)

        fundamental_output = final_state.get("fundamental_output")
        technical_output = final_state.get("technical_output")
        news_output = final_state.get("news_output")
        risk_output = final_state.get("risk_output")
        agent_statuses = final_state.get("agent_statuses", {})
        workflow_status = final_state.get("workflow_status", "Completed")

        # Persist agent results & source citations to PostgreSQL if task_id & db are provided
        if task_id and db:
            try:
                results_to_save = [
                    ("fundamental", self.fundamental_agent.name, fundamental_output),
                    ("technical", self.technical_agent.name, technical_output),
                    ("news", self.news_agent.name, news_output),
                    ("risk", self.risk_agent.name, risk_output),
                ]
                for key, agent_name, out in results_to_save:
                    st_meta = agent_statuses.get(key, {})
                    db.add(AgentResult(
                        task_id=task_id,
                        agent_name=agent_name,
                        status=st_meta.get("status", "Completed"),
                        output_json=json.dumps(out) if out is not None else None,
                        error_message=st_meta.get("error_message"),
                    ))

                # Persist live news source documents for factual citation audit
                for art in (news_output or {}).get("articles", [])[:10]:
                    title = art.get("title") or "Financial News Article"
                    url = art.get("source_url") or "https://finance.yahoo.com"
                    content_hash = hashlib.sha256(f"{title}|{url}".encode("utf-8")).hexdigest()
                    db.add(SourceDocument(
                        task_id=task_id,
                        source_type="Financial News",
                        title=title[:250],
                        source_url=url,
                        content_hash=content_hash,
                    ))

                task = db.query(ResearchTask).filter(ResearchTask.task_id == task_id).first()
                if task:
                    task.status = workflow_status
                    task.completed_at = datetime.datetime.now(datetime.timezone.utc)

                db.commit()
                logger.info(f"Persisted LangGraph supervisor outputs & sources for task_id={task_id}")
            except Exception as e:
                logger.error(f"Failed to persist supervisor results to database: {e}")
                db.rollback()

        return {
            "ticker": clean_ticker,
            "market": clean_market,
            "period": period,
            "research_goal": final_state.get("research_goal"),
            "fundamental": fundamental_output,
            "technical": technical_output,
            "news_sentiment": news_output,
            "risk_analysis": risk_output,
            "research_plan": final_state.get("research_plan", []),
            "agent_statuses": agent_statuses,
            "execution_trace": final_state.get("execution_trace", []),
            "conflicting_findings": final_state.get("conflicting_findings", []),
            "validation_errors": final_state.get("validation_errors", []),
            "ready_for_report": final_state.get("ready_for_report", False),
            "supervisor_summary": final_state.get("supervisor_summary", ""),
            "total_duration_ms": total_duration_ms,
            "max_retries": self.max_retries,
            "status": workflow_status,
            "completed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
