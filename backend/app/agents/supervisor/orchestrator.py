"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 3 LangGraph Orchestrator.

Implements the deterministic LangGraph StateGraph workflow over SupervisorState:
- 13 workflow nodes covering request understanding, planning, prerequisite execution,
  parallel fan-out, schema validation, bounded retry routing, conflict detection,
  report synthesis, and workflow finalization.
- Uses injectable execution handlers for Modules 1–6 (real wiring follows in Step 4).
"""

from enum import Enum
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from app.agents.supervisor.planner import AGENT_CATALOG, build_research_plan
from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    AgentOutput,
    ConflictSeverity,
    DEFAULT_MAX_RETRIES,
    ReportLifecycleStatus,
    ResearchIntent,
    SUPPORTED_AGENT_IDS,
    TICKER_PATTERN,
    VALID_SUPERVISOR_MARKETS,
    VALID_SUPERVISOR_PERIODS,
)
from app.agents.supervisor.state import SupervisorState, create_initial_supervisor_state

logger = logging.getLogger("uvicorn.error")

AgentHandler = Callable[[SupervisorState], Dict[str, Any]]

DEPENDENT_AGENTS = {"fundamental", "technical_ml", "risk"}
ANALYTICAL_NODE_MAP = {
    "fundamental": "run_fundamental",
    "technical_ml": "run_technical_ml",
    "news_sentiment": "run_news_sentiment",
    "risk": "run_risk_analysis",
}


class FailureCategory(str, Enum):
    """Reusable error classification for bounded retry routing."""

    TRANSIENT = "transient"
    INVALID_INPUT = "invalid_input"
    INSUFFICIENT_DATA = "insufficient_data"
    FATAL = "fatal"


class TransientAgentError(RuntimeError):
    """Recoverable upstream/provider failure eligible for bounded retry."""


class InvalidInputAgentError(ValueError):
    """Non-retryable input validation error."""


class InsufficientDataAgentError(RuntimeError):
    """Non-retryable statistical insufficiency (< required observations)."""


def classify_agent_exception(exc: Exception) -> FailureCategory:
    """Classifies raised exceptions into retryable vs non-retryable categories."""
    if isinstance(exc, InvalidInputAgentError):
        return FailureCategory.INVALID_INPUT
    if isinstance(exc, InsufficientDataAgentError):
        return FailureCategory.INSUFFICIENT_DATA
    if isinstance(exc, (TransientAgentError, TimeoutError, ConnectionError)):
        return FailureCategory.TRANSIENT
    return FailureCategory.FATAL


def _default_placeholder_handler(agent_id: str) -> AgentHandler:
    """Step 3 default injectable handler returning explicit unavailable placeholder."""

    def _handler(state: SupervisorState) -> Dict[str, Any]:
        module_name = AGENT_CATALOG[agent_id][0]
        return {
            "status": AgentExecutionStatus.UNAVAILABLE.value,
            "summary": f"{module_name} handler not wired yet (Step 3 orchestration foundation).",
            "data": None,
            "warnings": [f"{agent_id}: awaiting Step 4 live module integration."],
        }

    return _handler


def _infer_market(ticker: str, explicit_market: str) -> str:
    clean_m = (explicit_market or "").strip().upper()
    if clean_m in VALID_SUPERVISOR_MARKETS:
        return clean_m
    upper = ticker.upper()
    if upper.endswith(".NS"):
        return "NSE"
    if upper.endswith(".BO"):
        return "BSE"
    return "NASDAQ"


class SupervisorAgent:
    """
    LangGraph-based Module 7 Supervisor Agent & Multi-Agent Orchestrator.
    """

    def __init__(
        self,
        handlers: Optional[Dict[str, AgentHandler]] = None,
        use_live_handlers: bool = True,
    ) -> None:
        if handlers is not None:
            self.handlers: Dict[str, AgentHandler] = {
                agent_id: _default_placeholder_handler(agent_id)
                for agent_id in SUPPORTED_AGENT_IDS
            }
            for agent_id, fn in handlers.items():
                if agent_id in SUPPORTED_AGENT_IDS and callable(fn):
                    self.handlers[agent_id] = fn
        elif use_live_handlers:
            from app.agents.supervisor.integrations import build_live_agent_handlers

            self.handlers = build_live_agent_handlers()
        else:
            self.handlers = {
                agent_id: _default_placeholder_handler(agent_id)
                for agent_id in SUPPORTED_AGENT_IDS
            }
        self.graph = self._build_graph()

    # ── Node 1: understand_request ───────────────────────────────────────────
    def understand_request(self, state: SupervisorState) -> Dict[str, Any]:
        ticker = (state.get("ticker") or "").strip().upper()
        period = (state.get("period") or "1y").strip().lower()
        market = (state.get("market") or "").strip().upper()

        errors: List[Dict[str, Any]] = []
        if not ticker or not TICKER_PATTERN.match(ticker):
            errors.append(
                {
                    "agent_id": "supervisor",
                    "field": "ticker",
                    "code": FailureCategory.INVALID_INPUT.value,
                    "message": f"Invalid ticker symbol '{state.get('ticker')}'.",
                    "recoverable": False,
                }
            )
        if period not in VALID_SUPERVISOR_PERIODS:
            errors.append(
                {
                    "agent_id": "supervisor",
                    "field": "period",
                    "code": FailureCategory.INVALID_INPUT.value,
                    "message": f"Unsupported historical period '{state.get('period')}'.",
                    "recoverable": False,
                }
            )
        if market and market not in VALID_SUPERVISOR_MARKETS:
            errors.append(
                {
                    "agent_id": "supervisor",
                    "field": "market",
                    "code": FailureCategory.INVALID_INPUT.value,
                    "message": f"Unsupported market '{state.get('market')}'.",
                    "recoverable": False,
                }
            )

        if errors:
            return {
                "ticker": ticker,
                "period": period,
                "validation_errors": {"supervisor": errors},
                "report_status": ReportLifecycleStatus.FAILED.value,
                "warnings": [err["message"] for err in errors],
            }

        return {
            "ticker": ticker,
            "period": period,
            "market": _infer_market(ticker, market),
            "report_status": ReportLifecycleStatus.RUNNING.value,
        }

    # ── Node 2: plan_research ────────────────────────────────────────────────
    def plan_research(self, state: SupervisorState) -> Dict[str, Any]:
        raw_intent = state.get("research_intent") or ResearchIntent.COMPREHENSIVE.value
        try:
            intent = ResearchIntent(raw_intent)
        except ValueError:
            intent = ResearchIntent.COMPREHENSIVE

        explicit = state.get("selected_agents")
        try:
            plan = build_research_plan(
                ticker=state["ticker"],
                period=state["period"],
                research_intent=intent,
                selected_agents=explicit if explicit else None,
                raw_query=state.get("raw_query", ""),
                max_retries=state.get("max_retries", DEFAULT_MAX_RETRIES),
            )
        except ValueError as exc:
            return {
                "validation_errors": {
                    "supervisor": [
                        {
                            "agent_id": "supervisor",
                            "field": "selected_agents",
                            "code": FailureCategory.INVALID_INPUT.value,
                            "message": str(exc),
                            "recoverable": False,
                        }
                    ]
                },
                "report_status": ReportLifecycleStatus.FAILED.value,
            }

        return {
            "research_intent": plan.research_intent.value,
            "selected_agents": list(plan.selected_agents),
            "research_plan": [s.model_dump() for s in plan.steps],
        }

    # ── Node 3: initialize_agent_status ──────────────────────────────────────
    def initialize_agent_status(self, state: SupervisorState) -> Dict[str, Any]:
        selected = state.get("selected_agents", [])
        existing_retries = state.get("retry_counts") or {}
        return {
            "agent_status": {a: AgentExecutionStatus.PENDING.value for a in selected},
            "retry_counts": {a: int(existing_retries.get(a, 0)) for a in selected},
        }

    # ── Shared Agent Runner Helper ───────────────────────────────────────────
    def _invoke_agent_handler(self, agent_id: str, state: SupervisorState) -> Dict[str, Any]:
        handler = self.handlers[agent_id]
        try:
            raw = handler(state)
            if not isinstance(raw, dict):
                raise ValueError(f"Agent '{agent_id}' returned non-dict output ({type(raw).__name__}).")

            status_str = str(raw.get("status") or AgentExecutionStatus.COMPLETED.value).lower()
            if status_str not in {s.value for s in AgentExecutionStatus}:
                status_str = AgentExecutionStatus.FAILED.value

            # Enforce rule: unavailable/failed data must never masquerade as completed
            if status_str == AgentExecutionStatus.COMPLETED.value and raw.get("data") is None and not raw.get("allow_empty_data"):
                status_str = AgentExecutionStatus.UNAVAILABLE.value

            output_record = {
                "agent_id": agent_id,
                "status": status_str,
                "schema_valid": True,
                "summary": raw.get("summary"),
                "data": raw.get("data"),
                "warnings": list(raw.get("warnings") or []),
            }

            updates: Dict[str, Any] = {
                "agent_status": {agent_id: status_str},
                "agent_outputs": {agent_id: output_record},
            }
            if raw.get("error_category") or raw.get("error_message"):
                cat = str(raw.get("error_category") or FailureCategory.FATAL.value)
                updates["validation_errors"] = {
                    agent_id: [
                        {
                            "agent_id": agent_id,
                            "code": cat,
                            "message": raw.get("error_message") or "Agent reported an error.",
                            "recoverable": cat == FailureCategory.TRANSIENT.value,
                        }
                    ]
                }
            if raw.get("warnings"):
                updates["warnings"] = list(raw["warnings"])

            # Optional shared telemetry propagation from Market Data
            if agent_id == "market_data":
                if raw.get("shared_overview") is not None:
                    updates["shared_overview"] = raw["shared_overview"]
                if raw.get("shared_history") is not None:
                    updates["shared_history"] = raw["shared_history"]
                if raw.get("shared_financials") is not None:
                    updates["shared_financials"] = raw["shared_financials"]
                if raw.get("company_name"):
                    updates["company_name"] = raw["company_name"]

            return updates

        except Exception as exc:
            cat = classify_agent_exception(exc)
            logger.warning(f"Supervisor caught {cat.value} in '{agent_id}': {exc}")
            return {
                "agent_status": {agent_id: AgentExecutionStatus.FAILED.value},
                "agent_outputs": {
                    agent_id: {
                        "agent_id": agent_id,
                        "status": AgentExecutionStatus.FAILED.value,
                        "schema_valid": False,
                        "summary": str(exc),
                        "data": None,
                        "warnings": [],
                    }
                },
                "validation_errors": {
                    agent_id: [
                        {
                            "agent_id": agent_id,
                            "code": cat.value,
                            "message": str(exc),
                            "recoverable": cat == FailureCategory.TRANSIENT,
                        }
                    ]
                },
            }

    # ── Node 4: run_market_data_validation ───────────────────────────────────
    def run_market_data_validation(self, state: SupervisorState) -> Dict[str, Any]:
        if "market_data" not in state.get("selected_agents", []):
            return {}
        return self._invoke_agent_handler("market_data", state)

    # ── Node 5: prepare_parallel_execution ───────────────────────────────────
    def prepare_parallel_execution(self, state: SupervisorState) -> Dict[str, Any]:
        selected = state.get("selected_agents", [])
        statuses = state.get("agent_status", {})
        md_selected = "market_data" in selected
        md_status = statuses.get("market_data")

        if md_selected and md_status in {
            AgentExecutionStatus.FAILED.value,
            AgentExecutionStatus.UNAVAILABLE.value,
        }:
            skipped_updates: Dict[str, str] = {}
            missing: List[Dict[str, Any]] = []
            for agent_id in selected:
                if agent_id in DEPENDENT_AGENTS and statuses.get(agent_id) == AgentExecutionStatus.PENDING.value:
                    skipped_updates[agent_id] = AgentExecutionStatus.SKIPPED.value
                    missing.append(
                        {
                            "agent_id": agent_id,
                            "section": AGENT_CATALOG[agent_id][0],
                            "status": AgentExecutionStatus.SKIPPED.value,
                            "reason": f"Skipped because prerequisite 'market_data' ended with status '{md_status}'.",
                        }
                    )
            if skipped_updates:
                return {"agent_status": skipped_updates, "missing_information": missing}
        return {}

    # ── Nodes 6–9: Parallel Analytical Agent Nodes ───────────────────────────
    def run_fundamental(self, state: SupervisorState) -> Dict[str, Any]:
        return self._invoke_agent_handler("fundamental", state)

    def run_technical_ml(self, state: SupervisorState) -> Dict[str, Any]:
        return self._invoke_agent_handler("technical_ml", state)

    def run_news_sentiment(self, state: SupervisorState) -> Dict[str, Any]:
        return self._invoke_agent_handler("news_sentiment", state)

    def run_risk_analysis(self, state: SupervisorState) -> Dict[str, Any]:
        return self._invoke_agent_handler("risk", state)

    # ── Node 10: validate_agent_results ──────────────────────────────────────
    def validate_agent_results(self, state: SupervisorState) -> Dict[str, Any]:
        selected = state.get("selected_agents", [])
        statuses = dict(state.get("agent_status") or {})
        outputs = dict(state.get("agent_outputs") or {})
        retries = dict(state.get("retry_counts") or {})
        max_retries = int(state.get("max_retries", DEFAULT_MAX_RETRIES))
        val_errors = dict(state.get("validation_errors") or {})

        status_updates: Dict[str, str] = {}
        retry_updates: Dict[str, int] = {}
        missing_updates: List[Dict[str, Any]] = []
        warning_updates: List[str] = []

        for agent_id in selected:
            cur_status = statuses.get(agent_id, AgentExecutionStatus.PENDING.value)
            out_raw = outputs.get(agent_id)
            agent_errs = val_errors.get(agent_id, [])

            # Validate structured output using Pydantic AgentOutput
            if out_raw is not None:
                try:
                    AgentOutput.model_validate(out_raw)
                except Exception as exc:
                    cur_status = AgentExecutionStatus.FAILED.value
                    status_updates[agent_id] = cur_status
                    val_errors.setdefault(agent_id, []).append(
                        {
                            "agent_id": agent_id,
                            "code": FailureCategory.FATAL.value,
                            "message": f"Output schema validation failed: {exc}",
                            "recoverable": False,
                        }
                    )

            # Bounded retry routing ONLY for transient recoverable errors
            if cur_status == AgentExecutionStatus.FAILED.value:
                is_transient = any(
                    err.get("code") == FailureCategory.TRANSIENT.value and err.get("recoverable")
                    for err in agent_errs
                )
                cur_retry = int(retries.get(agent_id, 0))
                if is_transient and cur_retry < max_retries:
                    status_updates[agent_id] = AgentExecutionStatus.RETRYING.value
                    retry_updates[agent_id] = cur_retry + 1
                    warning_updates.append(
                        f"Retrying '{agent_id}' after transient failure (attempt {cur_retry + 1}/{max_retries})."
                    )
                else:
                    # Exhausted retries or non-retryable failure -> record missing analysis
                    reason = (
                        agent_errs[-1]["message"]
                        if agent_errs
                        else f"Agent '{agent_id}' failed without recoverable output."
                    )
                    missing_updates.append(
                        {
                            "agent_id": agent_id,
                            "section": AGENT_CATALOG[agent_id][0],
                            "status": AgentExecutionStatus.FAILED.value,
                            "reason": reason,
                        }
                    )

            elif cur_status == AgentExecutionStatus.UNAVAILABLE.value:
                summary = (out_raw or {}).get("summary") or "Analysis marked unavailable."
                missing_updates.append(
                    {
                        "agent_id": agent_id,
                        "section": AGENT_CATALOG[agent_id][0],
                        "status": AgentExecutionStatus.UNAVAILABLE.value,
                        "reason": summary,
                    }
                )

        updates: Dict[str, Any] = {}
        if status_updates:
            updates["agent_status"] = status_updates
        if retry_updates:
            updates["retry_counts"] = retry_updates
        if missing_updates:
            updates["missing_information"] = missing_updates
        if warning_updates:
            updates["warnings"] = warning_updates
        if val_errors:
            updates["validation_errors"] = val_errors
        return updates

    # ── Node 11: detect_conflicts ────────────────────────────────────────────
    def detect_conflicts(self, state: SupervisorState) -> Dict[str, Any]:
        outputs = state.get("agent_outputs") or {}
        detected: List[Dict[str, Any]] = []

        tech_data = (outputs.get("technical_ml") or {}).get("data") or {}
        sent_data = (outputs.get("news_sentiment") or {}).get("data") or {}
        risk_data = (outputs.get("risk") or {}).get("data") or {}

        trend = str(tech_data.get("trend_classification") or "").lower()
        sent_label = str(sent_data.get("overall_sentiment") or "").lower()
        risk_tier = str(risk_data.get("risk_classification") or "").lower()

        if "upward" in trend and sent_label == "negative":
            detected.append(
                {
                    "conflict_id": "tech_vs_sentiment",
                    "title": "Upward Technical Trend vs Negative News Sentiment",
                    "severity": ConflictSeverity.MODERATE.value,
                    "agents_involved": ["technical_ml", "news_sentiment"],
                    "signal_a": f"Technical trend: {tech_data.get('trend_classification')}",
                    "signal_b": "News sentiment: Negative",
                    "explanation": "Historical price trend remains upward despite negative recent news sentiment.",
                }
            )

        if ("upward" in trend or sent_label == "positive") and risk_tier in {"high risk", "very high risk"}:
            detected.append(
                {
                    "conflict_id": "signal_vs_risk",
                    "title": "Constructive Signal vs Elevated Historical Risk",
                    "severity": ConflictSeverity.HIGH.value,
                    "agents_involved": ["risk", "technical_ml" if "upward" in trend else "news_sentiment"],
                    "signal_a": f"Positive/upward indicator ({trend or sent_label})",
                    "signal_b": f"Risk tier: {risk_data.get('risk_classification')}",
                    "explanation": "Elevated realized volatility, drawdown, or tail risk warrants caution despite constructive signals.",
                }
            )

        # Ingest intra-module conflicts from Module 5 if present
        for idx, c in enumerate(sent_data.get("conflicts") or [], start=1):
            detected.append(
                {
                    "conflict_id": f"news_conflict_{idx}",
                    "title": c.get("title") or "News / Filing Conflict",
                    "severity": str(c.get("severity") or ConflictSeverity.MODERATE.value).lower(),
                    "agents_involved": ["news_sentiment"],
                    "signal_a": c.get("claim_a") or "Source A",
                    "signal_b": c.get("claim_b") or "Source B",
                    "explanation": c.get("explanation") or "Conflicting coverage identified across news/filings.",
                }
            )

        return {"conflicts": detected} if detected else {}

    # ── Node 12: synthesize_report ───────────────────────────────────────────
    def synthesize_report(self, state: SupervisorState) -> Dict[str, Any]:
        selected = state.get("selected_agents", [])
        statuses = state.get("agent_status", {})
        outputs = state.get("agent_outputs", {})

        available_results = {
            aid: outputs[aid]
            for aid in selected
            if statuses.get(aid) == AgentExecutionStatus.COMPLETED.value and aid in outputs
        }
        incomplete_or_failed = {
            aid: {
                "status": statuses.get(aid, AgentExecutionStatus.UNAVAILABLE.value),
                "summary": (outputs.get(aid) or {}).get("summary"),
            }
            for aid in selected
            if statuses.get(aid) != AgentExecutionStatus.COMPLETED.value
        }

        limitations = [
            "Missing, failed, or statistically insufficient modules are explicitly marked unavailable and never fabricated.",
        ]
        if state.get("validation_errors", {}).get("supervisor"):
            limitations.append("Workflow halted during request validation due to invalid input parameters.")

        report = {
            "research_request": {
                "raw_query": state.get("raw_query", ""),
                "research_intent": state.get("research_intent"),
                "period": state.get("period"),
                "max_retries": state.get("max_retries"),
            },
            "ticker": state.get("ticker"),
            "company_name": state.get("company_name") or state.get("ticker"),
            "market": state.get("market"),
            "research_plan": state.get("research_plan", []),
            "selected_agents": selected,
            "agent_execution_statuses": statuses,
            "retry_counts": state.get("retry_counts", {}),
            "available_results": available_results,
            "failed_or_unavailable_analyses": incomplete_or_failed,
            "missing_information": state.get("missing_information", []),
            "validation_warnings": state.get("warnings", []),
            "conflicting_findings": state.get("conflicts", []),
            "research_limitations": limitations,
        }
        return {"final_report": report}

    # ── Node 13: finalize_workflow ───────────────────────────────────────────
    def finalize_workflow(self, state: SupervisorState) -> Dict[str, Any]:
        if state.get("validation_errors", {}).get("supervisor"):
            return {"report_status": ReportLifecycleStatus.FAILED.value}

        selected = state.get("selected_agents", [])
        statuses = state.get("agent_status", {})
        if not selected:
            return {"report_status": ReportLifecycleStatus.FAILED.value}

        completed_count = sum(
            1 for a in selected if statuses.get(a) == AgentExecutionStatus.COMPLETED.value
        )
        if completed_count == len(selected):
            return {"report_status": ReportLifecycleStatus.COMPLETED.value}
        if completed_count > 0:
            return {"report_status": ReportLifecycleStatus.COMPLETED_WITH_GAPS.value}
        return {"report_status": ReportLifecycleStatus.FAILED.value}

    # ── Conditional Routers ──────────────────────────────────────────────────
    def _route_after_understand(self, state: SupervisorState) -> str:
        if state.get("report_status") == ReportLifecycleStatus.FAILED.value:
            return "synthesize_report"
        return "plan_research"

    def _route_after_plan(self, state: SupervisorState) -> str:
        if state.get("report_status") == ReportLifecycleStatus.FAILED.value:
            return "synthesize_report"
        return "initialize_agent_status"

    def _route_after_init(self, state: SupervisorState) -> str:
        if "market_data" in state.get("selected_agents", []):
            return "run_market_data_validation"
        return "prepare_parallel_execution"

    def _route_parallel_fanout(self, state: SupervisorState) -> Union[str, List[Send]]:
        selected = state.get("selected_agents", [])
        statuses = state.get("agent_status", {})
        runnable = [
            agent_id
            for agent_id in selected
            if agent_id in ANALYTICAL_NODE_MAP
            and statuses.get(agent_id) in {AgentExecutionStatus.PENDING.value, AgentExecutionStatus.RETRYING.value}
        ]
        if not runnable:
            return "validate_agent_results"
        return [Send(ANALYTICAL_NODE_MAP[agent_id], state) for agent_id in runnable]

    def _route_after_validation(self, state: SupervisorState) -> str:
        statuses = state.get("agent_status", {})
        if statuses.get("market_data") == AgentExecutionStatus.RETRYING.value:
            return "run_market_data_validation"
        if any(
            statuses.get(a) == AgentExecutionStatus.RETRYING.value
            for a in ANALYTICAL_NODE_MAP
        ):
            return "prepare_parallel_execution"
        return "detect_conflicts"

    # ── Graph Construction ───────────────────────────────────────────────────
    def _build_graph(self):
        builder = StateGraph(SupervisorState)

        builder.add_node("understand_request", self.understand_request)
        builder.add_node("plan_research", self.plan_research)
        builder.add_node("initialize_agent_status", self.initialize_agent_status)
        builder.add_node("run_market_data_validation", self.run_market_data_validation)
        builder.add_node("prepare_parallel_execution", self.prepare_parallel_execution)
        builder.add_node("run_fundamental", self.run_fundamental)
        builder.add_node("run_technical_ml", self.run_technical_ml)
        builder.add_node("run_news_sentiment", self.run_news_sentiment)
        builder.add_node("run_risk_analysis", self.run_risk_analysis)
        builder.add_node("validate_agent_results", self.validate_agent_results)
        builder.add_node("detect_conflicts", self.detect_conflicts)
        builder.add_node("synthesize_report", self.synthesize_report)
        builder.add_node("finalize_workflow", self.finalize_workflow)

        builder.add_edge(START, "understand_request")
        builder.add_conditional_edges(
            "understand_request",
            self._route_after_understand,
            {"plan_research": "plan_research", "synthesize_report": "synthesize_report"},
        )
        builder.add_conditional_edges(
            "plan_research",
            self._route_after_plan,
            {"initialize_agent_status": "initialize_agent_status", "synthesize_report": "synthesize_report"},
        )
        builder.add_conditional_edges(
            "initialize_agent_status",
            self._route_after_init,
            {
                "run_market_data_validation": "run_market_data_validation",
                "prepare_parallel_execution": "prepare_parallel_execution",
            },
        )
        builder.add_edge("run_market_data_validation", "prepare_parallel_execution")
        builder.add_conditional_edges(
            "prepare_parallel_execution",
            self._route_parallel_fanout,
            [
                "run_fundamental",
                "run_technical_ml",
                "run_news_sentiment",
                "run_risk_analysis",
                "validate_agent_results",
            ],
        )
        for node_name in ANALYTICAL_NODE_MAP.values():
            builder.add_edge(node_name, "validate_agent_results")

        builder.add_conditional_edges(
            "validate_agent_results",
            self._route_after_validation,
            {
                "run_market_data_validation": "run_market_data_validation",
                "prepare_parallel_execution": "prepare_parallel_execution",
                "detect_conflicts": "detect_conflicts",
            },
        )
        builder.add_edge("detect_conflicts", "synthesize_report")
        builder.add_edge("synthesize_report", "finalize_workflow")
        builder.add_edge("finalize_workflow", END)

        return builder.compile()

    def run(
        self,
        *,
        user_id: int,
        ticker: str,
        market: str = "",
        period: str = "1y",
        raw_query: str = "",
        research_intent: Union[str, ResearchIntent] = ResearchIntent.COMPREHENSIVE,
        selected_agents: Optional[List[str]] = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        task_id: Optional[int] = None,
    ) -> SupervisorState:
        """Executes the compiled LangGraph workflow on a fresh isolated state."""
        intent_str = (
            research_intent.value
            if isinstance(research_intent, ResearchIntent)
            else str(research_intent)
        )
        initial_state = create_initial_supervisor_state(
            task_id=task_id,
            user_id=user_id,
            ticker=ticker,
            market=market,
            period=period,
            raw_query=raw_query,
            research_intent=intent_str,
            selected_agents=selected_agents,
            max_retries=max_retries,
        )
        return self.graph.invoke(initial_state)
