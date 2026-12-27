"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 3 Deterministic Planner.

Selects specialized Modules 1–6 deterministically based on ResearchIntent and
explicit selected_agents, enforcing prerequisite ordering (Market Data before
dependent analytical modules) without using any LLM or paid API.
"""

from typing import Dict, List, Optional, Tuple

from app.agents.supervisor.schemas import (
    DEFAULT_MAX_RETRIES,
    ResearchIntent,
    ResearchPlan,
    ResearchPlanStep,
    SUPPORTED_AGENT_IDS,
)

# Canonical agent metadata: (module_name, objective, prerequisites)
AGENT_CATALOG: Dict[str, Tuple[str, str, Tuple[str, ...]]] = {
    "market_data": (
        "Module 1 & 2 — Market Data & Dataset Validation",
        "Retrieve validated historical OHLCV telemetry, company overview, and financial statements.",
        (),
    ),
    "fundamental": (
        "Module 3 — Fundamental Analysis Agent",
        "Evaluate revenue/earnings, profitability, financial stability, valuation ratios, and accounting integrity.",
        ("market_data",),
    ),
    "technical_ml": (
        "Module 4 — Technical Analysis & ML Forecast Agent",
        "Compute OLS trend, SMA/EMA/RSI/MACD/volatility, technical conditions, and ML forecast context.",
        ("market_data",),
    ),
    "news_sentiment": (
        "Module 5 — News & Sentiment Agent",
        "Aggregate financial news, official announcements, corporate events, developments, sentiment, and conflicts.",
        (),
    ),
    "risk": (
        "Module 6 — Risk Analysis Agent",
        "Compute historical volatility, VaR/CVaR, maximum drawdown, Beta, Sharpe/Sortino, stress tests, and risk score.",
        ("market_data",),
    ),
}

INTENT_DEFAULT_AGENTS: Dict[ResearchIntent, Tuple[str, ...]] = {
    ResearchIntent.COMPREHENSIVE: SUPPORTED_AGENT_IDS,
    ResearchIntent.FUNDAMENTAL: ("market_data", "fundamental"),
    ResearchIntent.TECHNICAL: ("market_data", "technical_ml"),
    ResearchIntent.SENTIMENT: ("news_sentiment",),
    ResearchIntent.RISK: ("market_data", "risk"),
    ResearchIntent.CUSTOM: SUPPORTED_AGENT_IDS,
}


def infer_intent_from_query(raw_query: str, requested_intent: ResearchIntent) -> ResearchIntent:
    """
    Deterministic keyword-based intent inference when caller keeps default COMPREHENSIVE
    but passes a focused single-domain query.
    """
    if requested_intent != ResearchIntent.COMPREHENSIVE or not raw_query:
        return requested_intent

    q = raw_query.lower()
    if any(p in q for p in ("risk only", "only risk", "var and drawdown", "stress test only")):
        return ResearchIntent.RISK
    if any(p in q for p in ("sentiment only", "only sentiment", "news only")):
        return ResearchIntent.SENTIMENT
    if any(p in q for p in ("technical only", "only technical", "indicators only")):
        return ResearchIntent.TECHNICAL
    if any(p in q for p in ("fundamental only", "only fundamental", "financial statements only")):
        return ResearchIntent.FUNDAMENTAL
    return requested_intent


def resolve_selected_agents(
    research_intent: ResearchIntent,
    explicit_agents: Optional[List[str]] = None,
) -> List[str]:
    """
    Resolves ordered agent IDs, rejecting unknown agents and automatically
    injecting required prerequisites (e.g., market_data).
    """
    if explicit_agents is not None:
        if not explicit_agents:
            raise ValueError("selected_agents cannot be empty when provided.")
        requested_set = set()
        for agent_id in explicit_agents:
            norm = (agent_id or "").strip().lower()
            if norm not in AGENT_CATALOG:
                raise ValueError(
                    f"Unsupported agent '{agent_id}'. Supported: {', '.join(SUPPORTED_AGENT_IDS)}."
                )
            requested_set.add(norm)
    else:
        requested_set = set(INTENT_DEFAULT_AGENTS.get(research_intent, SUPPORTED_AGENT_IDS))

    # Add transitive prerequisites (e.g. market_data before fundamental/technical_ml/risk)
    resolved_set = set(requested_set)
    for agent_id in list(requested_set):
        _, _, deps = AGENT_CATALOG[agent_id]
        resolved_set.update(deps)

    # Preserve canonical topological order (market_data first, then analytical agents)
    return [agent_id for agent_id in SUPPORTED_AGENT_IDS if agent_id in resolved_set]


def build_research_plan(
    *,
    ticker: str,
    period: str = "1y",
    research_intent: ResearchIntent = ResearchIntent.COMPREHENSIVE,
    selected_agents: Optional[List[str]] = None,
    raw_query: str = "",
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> ResearchPlan:
    """Builds a deterministic, dependency-ordered ResearchPlan."""
    effective_intent = (
        ResearchIntent.CUSTOM
        if selected_agents is not None and set(selected_agents) != set(SUPPORTED_AGENT_IDS)
        else infer_intent_from_query(raw_query, research_intent)
    )
    ordered_agents = resolve_selected_agents(effective_intent, selected_agents)

    steps: List[ResearchPlanStep] = []
    for idx, agent_id in enumerate(ordered_agents, start=1):
        module_name, objective, deps = AGENT_CATALOG[agent_id]
        active_deps = [d for d in deps if d in ordered_agents]
        steps.append(
            ResearchPlanStep(
                step_order=idx,
                agent_id=agent_id,
                module_name=module_name,
                objective=objective,
                depends_on=active_deps,
                required=True,
            )
        )

    return ResearchPlan(
        ticker=ticker.strip().upper(),
        period=period.strip().lower(),
        research_intent=effective_intent,
        selected_agents=ordered_agents,
        steps=steps,
        max_retries=max_retries,
    )
