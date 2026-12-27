"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 4 Live Agent Integrations.

Connects SupervisorAgent's injectable handler slots directly to existing
Modules 1–6 Python entry points without duplicating business logic or
modifying Modules 1–6 implementations.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
import pandas as pd

from app.agents.dataset_validation.agent import synthesize_validation_narrative
from app.agents.dataset_validation.cleaning import validate_and_process_dataset
from app.agents.fundamental_analysis.agent import run_fundamental_analysis
from app.agents.fundamental_analysis.schemas import FundamentalAnalysisResponse
from app.agents.news_sentiment.agent import NewsSentimentAgent
from app.agents.news_sentiment.providers import NewsProviderError
from app.agents.news_sentiment.schemas import (
    ConflictsUncertaintyResponse,
    FinancialDevelopmentsResponse,
    NewsSentimentClassificationResponse,
)
from app.agents.risk_analysis.agent import RiskAnalysisAgent
from app.agents.risk_analysis.schemas import MetricStatus, RiskAnalysisResponse, StressTestResponse
from app.agents.supervisor.orchestrator import (
    AgentHandler,
    InsufficientDataAgentError,
    InvalidInputAgentError,
    TransientAgentError,
)
from app.agents.supervisor.schemas import AgentExecutionStatus
from app.agents.supervisor.state import SupervisorState
from app.agents.technical_analysis.agent import TechnicalAnalysisAgent
from app.agents.technical_analysis.ml_pipeline import run_ml_price_forecast
from app.agents.technical_analysis.schemas import (
    MLSummaryResponse,
    TechnicalConditionsResponse,
    TrendClassification,
)
from app.shared.schemas.stock import (
    FinancialStatementsResponse,
    HistoricalDataResponse,
    StockOverviewResponse,
)
from app.shared.services.stock_data_service import (
    get_company_overview,
    get_financial_statements,
    get_historical_ohlcv,
)

logger = logging.getLogger("uvicorn.error")


def _classify_http_exception(exc: HTTPException) -> None:
    """Re-raises HTTPException as typed Supervisor failure category."""
    if exc.status_code in (400, 404, 422):
        raise InvalidInputAgentError(str(exc.detail)) from exc
    raise TransientAgentError(str(exc.detail)) from exc


# ── Module 1 & 2: Market Data + Dataset Validation ───────────────────────────
def handle_market_data_validation(state: SupervisorState) -> Dict[str, Any]:
    ticker = state["ticker"]
    period = state.get("period", "1y")
    market = state.get("market", "NASDAQ")

    overview: Optional[StockOverviewResponse] = None
    history: Optional[HistoricalDataResponse] = None
    financials: Optional[FinancialStatementsResponse] = None
    warnings: List[str] = []

    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            fut_ov = pool.submit(get_company_overview, ticker)
            fut_hist = pool.submit(get_historical_ohlcv, ticker, period)
            fut_fin = pool.submit(get_financial_statements, ticker)

            history = fut_hist.result(timeout=25.0)
            try:
                overview = fut_ov.result(timeout=25.0)
            except Exception as exc:
                warnings.append(f"Company overview partially unavailable: {exc}")
            try:
                financials = fut_fin.result(timeout=25.0)
            except Exception as exc:
                warnings.append(f"Financial statements partially unavailable: {exc}")
    except HTTPException as exc:
        _classify_http_exception(exc)
    except (TimeoutError, ConnectionError) as exc:
        raise TransientAgentError(f"Market data provider timeout/connection error: {exc}") from exc
    except Exception as exc:
        raise TransientAgentError(f"Market data retrieval error: {exc}") from exc

    if history is None or not history.candles:
        raise InsufficientDataAgentError(f"No historical OHLCV candles returned for '{ticker}' ({period}).")

    # Run deterministic dataset validation over retrieved candles
    raw_df = pd.DataFrame(
        [
            {
                "Date": c.date,
                "Open": c.open,
                "High": c.high,
                "Low": c.low,
                "Close": c.close,
                "Volume": c.volume,
            }
            for c in history.candles
        ]
    )
    retrieved_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    company_name = (overview.company_name if overview else None) or ticker
    data_source = history.data_source or "yfinance"

    raw_snap, val_summary, quality_metrics, issues = validate_and_process_dataset(
        raw_input_df=raw_df,
        ticker=ticker,
        data_source=data_source,
        retrieval_timestamp=retrieved_at,
    )
    narrative = synthesize_validation_narrative(
        ticker=ticker,
        company_name=company_name,
        market=market,
        active_provider=data_source,
        quality=quality_metrics,
        val_summary=val_summary,
        raw_snap=raw_snap,
        issues=issues,
    )

    return {
        "status": AgentExecutionStatus.COMPLETED.value,
        "summary": narrative.executive_summary,
        "company_name": company_name,
        "shared_overview": overview.model_dump() if overview else None,
        "shared_history": history.model_dump(),
        "shared_financials": financials.model_dump() if financials else None,
        "data": {
            "ticker": ticker,
            "period": period,
            "data_source": data_source,
            "candles_count": len(history.candles),
            "validation_status": quality_metrics.validation_status,
            "data_quality_score": quality_metrics.data_quality_score,
            "issues_count": len(issues),
            "executive_summary": narrative.executive_summary,
        },
        "warnings": warnings,
    }


# ── Module 2/3: Fundamental Analysis ─────────────────────────────────────────
def handle_fundamental_analysis(state: SupervisorState) -> Dict[str, Any]:
    ticker = state["ticker"]

    shared_ov = state.get("shared_overview")
    shared_fin = state.get("shared_financials")

    overview = StockOverviewResponse.model_validate(shared_ov) if shared_ov else None
    financials = FinancialStatementsResponse.model_validate(shared_fin) if shared_fin else None

    if overview is None:
        try:
            overview = get_company_overview(ticker)
        except HTTPException as exc:
            _classify_http_exception(exc)
        except Exception as exc:
            logger.warning(f"Fundamental fallback overview failed for '{ticker}': {exc}")

    if financials is None:
        try:
            financials = get_financial_statements(ticker)
        except HTTPException as exc:
            _classify_http_exception(exc)
        except (TimeoutError, ConnectionError) as exc:
            raise TransientAgentError(f"Financial statements fetch failed: {exc}") from exc
        except Exception:
            financials = None

    if financials is None:
        return {
            "status": AgentExecutionStatus.UNAVAILABLE.value,
            "summary": f"Financial statements unavailable for {ticker}; fundamental analysis skipped.",
            "data": None,
            "warnings": ["Fundamental analysis unavailable due to missing financial statements."],
        }

    result: FundamentalAnalysisResponse = run_fundamental_analysis(
        ticker=ticker,
        financials=financials,
        overview=overview,
    )
    validated = FundamentalAnalysisResponse.model_validate(result.model_dump())

    return {
        "status": AgentExecutionStatus.COMPLETED.value,
        "summary": validated.executive_summary,
        "data": validated.model_dump(),
        "warnings": list(validated.data_integrity_audit.audit_warnings or []),
    }


# ── Module 3 & 4: Technical Analysis + ML Forecast ───────────────────────────
def handle_technical_ml(state: SupervisorState) -> Dict[str, Any]:
    ticker = state["ticker"]
    period = state.get("period", "1y")
    shared_hist = state.get("shared_history")

    if shared_hist:
        history = HistoricalDataResponse.model_validate(shared_hist)
    else:
        try:
            history = get_historical_ohlcv(ticker, period=period)
        except HTTPException as exc:
            _classify_http_exception(exc)
        except (TimeoutError, ConnectionError) as exc:
            raise TransientAgentError(f"Technical OHLCV retrieval error: {exc}") from exc

    tech_agent = TechnicalAnalysisAgent()
    trend_res = tech_agent.analyze_historical_price_trend(
        ticker=ticker,
        period=period,
        historical_data=history,
    )
    conditions: TechnicalConditionsResponse = tech_agent.identify_technical_conditions(
        ticker=ticker,
        period=period,
        historical_data=history,
    )
    validated_cond = TechnicalConditionsResponse.model_validate(conditions.model_dump())

    warnings: List[str] = []
    ml_summary_dict: Optional[Dict[str, Any]] = None
    ml_forecast_dict: Optional[Dict[str, Any]] = None

    try:
        raw_ml = tech_agent.predict_ml_summary(ticker=ticker, period=period, historical_data=history)
        ml_summary = MLSummaryResponse.model_validate(raw_ml)
        ml_summary_dict = ml_summary.model_dump()
        non_avail = [k for k, t in ml_summary.tasks.items() if t.model_status != "trained_and_evaluated"]
        if non_avail:
            warnings.append(f"ML summary tasks with limited/unavailable edge: {', '.join(non_avail)}.")
    except Exception as exc:
        warnings.append(f"ML summary unavailable: {exc}")

    try:
        ml_forecast_dict = run_ml_price_forecast(ticker=ticker, period=period, historical_data=history)
        if (
            ml_forecast_dict
            and ml_forecast_dict.get("model_status") != "trained_and_evaluated"
            and ml_forecast_dict.get("status") != "available"
        ):
            warnings.append(
                ml_forecast_dict.get("reason")
                or ml_forecast_dict.get("message")
                or f"ML price forecast status: {ml_forecast_dict.get('model_status') or ml_forecast_dict.get('status', 'unavailable')}."
            )
    except Exception as exc:
        warnings.append(f"ML price forecast unavailable: {exc}")

    trend_cls = trend_res.trend_classification
    is_insufficient = trend_cls == TrendClassification.INSUFFICIENT_DATA and len(validated_cond.conditions) == 0

    return {
        "status": AgentExecutionStatus.UNAVAILABLE.value if is_insufficient else AgentExecutionStatus.COMPLETED.value,
        "summary": validated_cond.summary_explanation,
        "data": None
        if is_insufficient
        else {
            "trend_classification": trend_cls.value if hasattr(trend_cls, "value") else str(trend_cls),
            "trend_analysis": trend_res.model_dump(),
            "technical_conditions": validated_cond.model_dump(),
            "ml_summary": ml_summary_dict,
            "ml_price_forecast": ml_forecast_dict,
        },
        "warnings": warnings,
    }


# ── Module 5: News & Sentiment Analysis ──────────────────────────────────────
def handle_news_sentiment(state: SupervisorState) -> Dict[str, Any]:
    ticker = state["ticker"]
    news_agent = NewsSentimentAgent()

    try:
        sentiment_res: NewsSentimentClassificationResponse = news_agent.classify_news_sentiment(
            ticker=ticker, days=30, limit=20
        )
        dev_res: FinancialDevelopmentsResponse = news_agent.identify_financial_developments(
            ticker=ticker, days=30, limit=20
        )
        conf_res: ConflictsUncertaintyResponse = news_agent.analyze_conflicts_and_uncertainty(
            ticker=ticker, days=30, limit=20
        )
    except HTTPException as exc:
        _classify_http_exception(exc)
    except (NewsProviderError, TimeoutError, ConnectionError) as exc:
        raise TransientAgentError(f"News & Sentiment provider failure: {exc}") from exc
    except Exception as exc:
        raise TransientAgentError(f"News & Sentiment execution error: {exc}") from exc

    val_sent = NewsSentimentClassificationResponse.model_validate(sentiment_res.model_dump())
    val_dev = FinancialDevelopmentsResponse.model_validate(dev_res.model_dump())
    val_conf = ConflictsUncertaintyResponse.model_validate(conf_res.model_dump())

    if val_sent.positive_count > val_sent.negative_count:
        overall = "positive"
    elif val_sent.negative_count > val_sent.positive_count:
        overall = "negative"
    else:
        overall = "neutral"

    normalized_conflicts = [
        {
            "title": f.title,
            "severity": f.severity,
            "claim_a": f.claim_a,
            "claim_b": f.claim_b,
            "explanation": f.description,
        }
        for f in val_conf.findings
        if f.finding_type == "conflict"
    ]

    warnings: List[str] = []
    if val_sent.total_classified == 0:
        warnings.append(f"No news or official announcements returned for {ticker} in the last 30 days.")

    return {
        "status": AgentExecutionStatus.COMPLETED.value,
        "summary": val_sent.message,
        "data": {
            "overall_sentiment": overall,
            "sentiment": val_sent.model_dump(),
            "developments": val_dev.model_dump(),
            "conflicts_and_uncertainty": val_conf.model_dump(),
            "conflicts": normalized_conflicts,
        },
        "warnings": warnings,
    }


# ── Module 6: Risk Analysis Agent (include_context=False) ────────────────────
def handle_risk_analysis(state: SupervisorState) -> Dict[str, Any]:
    ticker = state["ticker"]
    period = state.get("period", "1y")
    risk_agent = RiskAnalysisAgent()

    try:
        analysis: RiskAnalysisResponse = risk_agent.analyze_risk(
            ticker=ticker,
            period=period,
            include_context=False,
        )
        stress: Optional[StressTestResponse] = None
        try:
            stress = risk_agent.run_stress_test(ticker=ticker, period=period)
        except Exception as exc:
            logger.warning(f"Stress test unavailable for '{ticker}': {exc}")
    except HTTPException as exc:
        _classify_http_exception(exc)
    except (TimeoutError, ConnectionError) as exc:
        raise TransientAgentError(f"Risk analysis upstream timeout: {exc}") from exc
    except Exception as exc:
        raise TransientAgentError(f"Risk analysis error: {exc}") from exc

    val_analysis = RiskAnalysisResponse.model_validate(analysis.model_dump())
    score_status = val_analysis.score.status

    if score_status in {MetricStatus.INSUFFICIENT_DATA, MetricStatus.UNAVAILABLE}:
        return {
            "status": AgentExecutionStatus.UNAVAILABLE.value,
            "summary": val_analysis.score.status_reason
            or val_analysis.explanation.executive_summary,
            "data": None,
            "warnings": list(val_analysis.warnings or []),
        }

    return {
        "status": AgentExecutionStatus.COMPLETED.value,
        "summary": val_analysis.explanation.executive_summary,
        "data": {
            "overall_risk_score": val_analysis.score.overall_risk_score,
            "risk_classification": val_analysis.score.risk_classification.value,
            "analysis": val_analysis.model_dump(),
            "stress_test": stress.model_dump() if stress else None,
        },
        "warnings": list(val_analysis.warnings or []),
    }


def build_live_agent_handlers() -> Dict[str, AgentHandler]:
    """Returns the production handler mapping for Modules 1–6."""
    return {
        "market_data": handle_market_data_validation,
        "fundamental": handle_fundamental_analysis,
        "technical_ml": handle_technical_ml,
        "news_sentiment": handle_news_sentiment,
        "risk": handle_risk_analysis,
    }
