"""
Module 6: Risk Analysis Agent — Step 3 Orchestrator & Stress Testing.

Coordinates historical market-data retrieval, currency/exchange benchmark selection,
chronological alignment, quantitative metrics computation, scoring, evidence-grounded
explanation, optional cross-module enrichment, and deterministic stress testing.
"""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from datetime import datetime, timezone
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
import pandas as pd
import yfinance as yf

from app.core.cache import market_cache
from app.shared.schemas.stock import (
    HistoricalDataResponse,
    OHLCVCandle,
    StockOverviewResponse,
    StockSummaryStats,
    ValidationReport,
)
from app.shared.services.stock_data_service import get_company_overview, get_historical_ohlcv
from app.shared.services.validation_service import validate_and_clean_market_data, validate_ticker_symbol
from app.agents.risk_analysis.explanation_engine import generate_risk_explanation
from app.agents.risk_analysis.metrics_engine import compute_quantitative_risk_metrics
from app.agents.risk_analysis.schemas import (
    CrossModuleContextStatus,
    HistoricalStressExtremes,
    MetricStatus,
    QualitativeRiskContext,
    RiskAnalysisResponse,
    RiskCrossModuleContext,
    StressScenarioItem,
    StressTestResponse,
)
from app.agents.risk_analysis.scoring_engine import build_qualitative_context, score_risk_profile

logger = logging.getLogger("uvicorn.error")

VALID_PERIODS = {"1mo", "3mo", "6mo", "1y", "2y", "5y", "max"}
VALID_CONFIDENCE_LEVELS = {95, 99}
HYPOTHETICAL_SHOCKS: Tuple[Tuple[str, str, float], ...] = (
    ("market_shock_-5", "Moderate Market Pullback (-5% Benchmark Shock)", -5.0),
    ("market_shock_-10", "Severe Market Correction (-10% Benchmark Shock)", -10.0),
    ("market_shock_-20", "Systemic Market Crash (-20% Benchmark Shock)", -20.0),
)
INDIAN_EXCHANGES = {"NSE", "NSI", "BSE", "BOM"}
INDIAN_BENCHMARK = "^NSEI"
US_BENCHMARK = "^GSPC"
CONTEXT_TIMEOUT_SECONDS = 6.0
RISK_CACHE_TTL_SECONDS = 120.0


def validate_period(period: str) -> str:
    clean = (period or "").strip().lower()
    if clean not in VALID_PERIODS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid historical period '{period}'. Supported: {', '.join(sorted(VALID_PERIODS))}.",
        )
    return clean


def validate_confidence(confidence: int) -> int:
    if confidence not in VALID_CONFIDENCE_LEVELS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid confidence level '{confidence}'. Supported values: 95 or 99.",
        )
    return confidence


def validate_risk_free_rate(risk_free_rate: Optional[float]) -> Optional[float]:
    if risk_free_rate is None:
        return None
    val = float(risk_free_rate)
    if val < 0.0 or val > 0.25:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid risk_free_rate '{risk_free_rate}'. Expected annualized decimal between 0.0 and 0.25.",
        )
    return val


def validate_benchmark_symbol(symbol: str) -> str:
    if not symbol or not isinstance(symbol, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Benchmark symbol cannot be empty when specified.",
        )
    clean = symbol.strip().upper()
    if not re.match(r"^\^?[A-Z0-9]{1,10}(\.[A-Z]{1,4}|-[A-Z]{1,2})?$", clean):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid benchmark symbol format: '{symbol}'. Examples: '^NSEI', '^GSPC', 'SPY'.",
        )
    return clean


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _default_risk_free_rate(currency: str) -> float:
    return 0.06 if (currency or "").upper() == "INR" else 0.04


class RiskAnalysisAgent:
    """
    Orchestrates Module 6 Risk Analysis and Stress Testing across historical data,
    benchmark alignment, and optional read-only cross-module evidence.
    """

    def select_benchmark(
        self,
        clean_ticker: str,
        overview: Optional[StockOverviewResponse] = None,
        benchmark_override: Optional[str] = None,
    ) -> Tuple[str, str]:
        if benchmark_override is not None and benchmark_override.strip():
            clean_bench = validate_benchmark_symbol(benchmark_override)
            return clean_bench, f"Explicit benchmark override '{clean_bench}' selected."

        exch = (overview.exchange or "").upper() if overview else ""
        cur = (overview.currency or "").upper() if overview else ""
        if clean_ticker.endswith((".NS", ".BO")) or exch in INDIAN_EXCHANGES or cur == "INR":
            return INDIAN_BENCHMARK, f"Auto-selected Indian benchmark {INDIAN_BENCHMARK} (Nifty 50)."
        return US_BENCHMARK, f"Auto-selected US broad benchmark {US_BENCHMARK} (S&P 500)."

    def _fetch_target_history(self, clean_ticker: str, period: str) -> HistoricalDataResponse:
        try:
            return get_historical_ohlcv(clean_ticker, period=period)
        except HTTPException:
            raise
        except Exception as exc:
            logger.error(f"Market history error for '{clean_ticker}': {exc}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Unable to retrieve market data for '{clean_ticker}'.",
            )

    def _fetch_target_overview(self, clean_ticker: str) -> Tuple[Optional[StockOverviewResponse], Optional[str]]:
        try:
            return get_company_overview(clean_ticker), None
        except HTTPException as exc:
            return None, f"Company overview unavailable ({exc.detail})."
        except Exception as exc:
            logger.warning(f"Company overview fallback for '{clean_ticker}': {exc}")
            return None, "Company overview metadata temporarily unavailable."

    def _fetch_benchmark_history(
        self, benchmark_ticker: str, period: str
    ) -> Tuple[Optional[HistoricalDataResponse], Optional[str]]:
        try:
            if not benchmark_ticker.startswith("^"):
                return get_historical_ohlcv(benchmark_ticker, period=period), None

            def _load_index() -> HistoricalDataResponse:
                t = yf.Ticker(benchmark_ticker)
                raw_df = t.history(period=period, interval="1d")
                clean_df, telemetry = validate_and_clean_market_data(raw_df, benchmark_ticker)
                candles: List[OHLCVCandle] = []
                for idx, row in clean_df.iterrows():
                    d_str = idx.strftime("%Y-%m-%d") if isinstance(idx, pd.Timestamp) else str(idx).split(" ")[0]
                    candles.append(
                        OHLCVCandle(
                            date=d_str,
                            open=round(float(row["Open"]), 2),
                            high=round(float(row["High"]), 2),
                            low=round(float(row["Low"]), 2),
                            close=round(float(row["Close"]), 2),
                            volume=int(row["Volume"]),
                        )
                    )
                first_close = float(clean_df["Close"].iloc[0])
                last_close = float(clean_df["Close"].iloc[-1])
                pct_change = round(((last_close - first_close) / first_close) * 100, 2) if first_close else 0.0
                stats = StockSummaryStats(
                    start_date=candles[0].date,
                    end_date=candles[-1].date,
                    highest_price=round(float(clean_df["High"].max()), 2),
                    lowest_price=round(float(clean_df["Low"].min()), 2),
                    average_volume=round(float(clean_df["Volume"].mean()), 2),
                    total_trading_days=len(candles),
                    period_change_pct=pct_change,
                )
                return HistoricalDataResponse(
                    ticker=benchmark_ticker,
                    period=period,
                    interval="1d",
                    count=len(candles),
                    data_source="yfinance",
                    retrieved_at=_now_iso(),
                    stats=stats,
                    validation=ValidationReport(**telemetry),
                    candles=candles,
                )

            data = market_cache.get_or_compute(
                f"risk:bench:{benchmark_ticker}:{period}",
                RISK_CACHE_TTL_SECONDS,
                _load_index,
            )
            return data, None
        except HTTPException as exc:
            return None, f"Benchmark '{benchmark_ticker}' data unavailable ({exc.detail})."
        except Exception as exc:
            logger.warning(f"Benchmark '{benchmark_ticker}' fetch failed: {exc}")
            return None, f"Benchmark '{benchmark_ticker}' provider error; market-sensitivity metrics omitted."

    def _gather_cross_module_context(
        self,
        clean_ticker: str,
        period: str,
        history: HistoricalDataResponse,
        overview: Optional[StockOverviewResponse],
        include_context: bool,
    ) -> Tuple[Optional[QualitativeRiskContext], RiskCrossModuleContext]:
        val = getattr(history, "validation", None)
        val_status = CrossModuleContextStatus(
            module_id="module_2_dataset_validation",
            module_name="Module 2 — Market Data & Validation",
            status="available" if val is not None else "unavailable",
            is_forecast=False,
            excluded_from_historical_risk=False,
            summary=(
                f"Validation status: {val.validation_status} ({val.cleaned_records} clean records)"
                if val is not None
                else "Validation metadata unavailable."
            ),
            details=(
                {
                    "validation_status": val.validation_status,
                    "cleaned_records": val.cleaned_records,
                    "missing_values_handled": val.missing_values_handled,
                    "duplicates_removed": val.duplicates_removed,
                    "invalid_rows_removed": val.invalid_rows_removed,
                }
                if val is not None
                else {}
            ),
        )

        if not include_context:
            skipped = lambda mid, mname, forecast=False: CrossModuleContextStatus(
                module_id=mid,
                module_name=mname,
                status="skipped",
                is_forecast=forecast,
                summary="Skipped by request parameter (include_context=false).",
            )
            return None, RiskCrossModuleContext(
                context_included=False,
                dataset_validation=val_status,
                fundamental_analysis=skipped("module_2_3_fundamental", "Module 3 — Fundamental Analysis"),
                technical_indicators=skipped("module_3_technical", "Module 3/4 — Technical Indicators"),
                ml_forecast_context=skipped("module_4_ml_forecast", "Module 4 — ML Volatility Context", forecast=True),
                news_and_sentiment=skipped("module_5_news_sentiment", "Module 5 — News, Developments & Conflicts"),
            )

        degraded_warnings: List[str] = []

        def _fetch_fundamental():
            from app.agents.fundamental_analysis.agent import run_fundamental_analysis
            from app.shared.services.stock_data_service import get_financial_statements

            ov = overview or get_company_overview(clean_ticker)
            fin = get_financial_statements(clean_ticker)
            return run_fundamental_analysis(ticker=clean_ticker, financials=fin, overview=ov)

        def _fetch_technical_and_ml():
            from app.agents.technical_analysis.agent import TechnicalAnalysisAgent

            ta = TechnicalAnalysisAgent()
            cond = ta.identify_technical_conditions(
                ticker=clean_ticker, period=period, historical_data=history
            )
            ml_vol = None
            try:
                ml_vol = ta.predict_ml_task(
                    task_key="task6_volatility",
                    ticker=clean_ticker,
                    period=period,
                    historical_data=history,
                )
            except Exception as ml_exc:
                logger.debug(f"Optional ML context unavailable for '{clean_ticker}': {ml_exc}")
            return cond, ml_vol

        def _fetch_news_sentiment():
            from app.agents.news_sentiment.agent import NewsSentimentAgent

            na = NewsSentimentAgent()
            sent = na.classify_news_sentiment(ticker=clean_ticker, days=14, limit=15)
            devs = na.identify_financial_developments(ticker=clean_ticker, days=14, limit=15)
            conf = na.analyze_conflicts_and_uncertainty(ticker=clean_ticker, days=30, limit=15)
            return sent, devs, conf

        fund_res = None
        tech_cond = None
        ml_vol = None
        sent_res = None
        devs_res = None
        conf_res = None

        fund_status = CrossModuleContextStatus(
            module_id="module_2_3_fundamental",
            module_name="Module 3 — Fundamental Analysis",
            status="unavailable",
        )
        tech_status = CrossModuleContextStatus(
            module_id="module_3_technical",
            module_name="Module 3/4 — Technical Indicators",
            status="unavailable",
        )
        ml_status = CrossModuleContextStatus(
            module_id="module_4_ml_forecast",
            module_name="Module 4 — ML Volatility Context",
            status="unavailable",
            is_forecast=True,
        )
        news_status = CrossModuleContextStatus(
            module_id="module_5_news_sentiment",
            module_name="Module 5 — News, Developments & Conflicts",
            status="unavailable",
        )

        with ThreadPoolExecutor(max_workers=3) as executor:
            fut_fund = executor.submit(_fetch_fundamental)
            fut_tech = executor.submit(_fetch_technical_and_ml)
            fut_news = executor.submit(_fetch_news_sentiment)

            try:
                fund_res = fut_fund.result(timeout=CONTEXT_TIMEOUT_SECONDS)
                debt = getattr(fund_res, "debt_and_stability", None)
                audit = getattr(fund_res, "data_integrity_audit", None)
                fund_status = CrossModuleContextStatus(
                    module_id="module_2_3_fundamental",
                    module_name="Module 3 — Fundamental Analysis",
                    status="available",
                    summary=f"Stability: {getattr(debt, 'stability_rating', 'N/A')} | Data Quality: {getattr(audit, 'data_quality_score', 'N/A')}",
                    details={
                        "stability_rating": getattr(debt, "stability_rating", None),
                        "debt_to_equity": getattr(getattr(debt, "debt_to_equity", None), "value", None),
                        "current_ratio": getattr(getattr(debt, "current_ratio", None), "value", None),
                        "data_quality_score": getattr(audit, "data_quality_score", None),
                    },
                )
            except FuturesTimeout:
                msg = "Optional Fundamental Analysis context timed out."
                degraded_warnings.append(msg)
                fund_status.status = "degraded"
                fund_status.warning = msg
            except Exception as exc:
                msg = f"Optional Fundamental Analysis context unavailable ({type(exc).__name__})."
                degraded_warnings.append(msg)
                fund_status.status = "degraded"
                fund_status.warning = msg

            try:
                tech_cond, ml_vol = fut_tech.result(timeout=CONTEXT_TIMEOUT_SECONDS)
                detected_names = [
                    c.name for c in getattr(tech_cond, "conditions", []) if getattr(c, "is_detected", False)
                ]
                tech_status = CrossModuleContextStatus(
                    module_id="module_3_technical",
                    module_name="Module 3/4 — Technical Indicators",
                    status="available",
                    summary=f"Detected {getattr(tech_cond, 'detected_count', 0)}/{getattr(tech_cond, 'total_conditions', 0)} technical conditions.",
                    details={
                        "detected_count": getattr(tech_cond, "detected_count", 0),
                        "detected_conditions": detected_names[:6],
                    },
                )
                if isinstance(ml_vol, dict) and ml_vol.get("prediction") is not None:
                    ml_status = CrossModuleContextStatus(
                        module_id="module_4_ml_forecast",
                        module_name="Module 4 — ML Volatility Context",
                        status="available",
                        is_forecast=True,
                        summary=f"ML Outlook ({ml_vol.get('task_name', 'Volatility')}): {ml_vol.get('prediction')}",
                        details={
                            "task": ml_vol.get("task_name"),
                            "prediction": ml_vol.get("prediction"),
                            "status": ml_vol.get("status"),
                        },
                    )
                else:
                    ml_status.summary = "ML volatility forecast unavailable for the selected period."
            except FuturesTimeout:
                msg = "Optional Technical/ML context timed out."
                degraded_warnings.append(msg)
                tech_status.status = "degraded"
                tech_status.warning = msg
            except Exception as exc:
                msg = f"Optional Technical/ML context unavailable ({type(exc).__name__})."
                degraded_warnings.append(msg)
                tech_status.status = "degraded"
                tech_status.warning = msg

            try:
                sent_res, devs_res, conf_res = fut_news.result(timeout=CONTEXT_TIMEOUT_SECONDS)
                news_status = CrossModuleContextStatus(
                    module_id="module_5_news_sentiment",
                    module_name="Module 5 — News, Developments & Conflicts",
                    status="available",
                    summary=(
                        f"Sentiment (+{sent_res.positive_count}/~{sent_res.neutral_count}/-{sent_res.negative_count}) | "
                        f"Developments: {devs_res.total_developments} | Conflicts: {conf_res.conflicts_count}"
                    ),
                    details={
                        "positive_count": sent_res.positive_count,
                        "negative_count": sent_res.negative_count,
                        "neutral_count": sent_res.neutral_count,
                        "total_developments": devs_res.total_developments,
                        "conflicts_count": conf_res.conflicts_count,
                        "uncertainties_count": conf_res.uncertainties_count,
                    },
                )
            except FuturesTimeout:
                msg = "Optional News & Sentiment context timed out."
                degraded_warnings.append(msg)
                news_status.status = "degraded"
                news_status.warning = msg
            except Exception as exc:
                msg = f"Optional News & Sentiment context unavailable ({type(exc).__name__})."
                degraded_warnings.append(msg)
                news_status.status = "degraded"
                news_status.warning = msg

        qual_ctx = build_qualitative_context(
            fundamental=fund_res,
            sentiment=sent_res,
            conflicts=conf_res,
            ml_forecast_note=ml_status.summary if ml_status.status == "available" else None,
        )
        cross_ctx = RiskCrossModuleContext(
            context_included=True,
            dataset_validation=val_status,
            fundamental_analysis=fund_status,
            technical_indicators=tech_status,
            ml_forecast_context=ml_status,
            news_and_sentiment=news_status,
            degraded_warnings=degraded_warnings,
        )
        return qual_ctx, cross_ctx

    def analyze_risk(
        self,
        ticker: str,
        period: str = "1y",
        benchmark: Optional[str] = None,
        confidence: int = 95,
        risk_free_rate: Optional[float] = None,
        include_context: bool = True,
    ) -> RiskAnalysisResponse:
        clean_ticker = validate_ticker_symbol(ticker)
        clean_period = validate_period(period)
        clean_conf = validate_confidence(confidence)
        risk_free_rate = validate_risk_free_rate(risk_free_rate)
        bench_override_clean = validate_benchmark_symbol(benchmark) if benchmark and benchmark.strip() else None
        rf_key = f"{risk_free_rate:.4f}" if risk_free_rate is not None else "AUTO"
        bench_key = bench_override_clean or "AUTO"

        cache_key = (
            f"risk:analyze:{clean_ticker}:{clean_period}:{bench_key}:"
            f"c{clean_conf}:rf{rf_key}:ctx{int(include_context)}"
        )

        def _compute() -> RiskAnalysisResponse:
            history = self._fetch_target_history(clean_ticker, clean_period)
            overview, ov_warning = self._fetch_target_overview(clean_ticker)

            resolved_bench, bench_reason = self.select_benchmark(
                clean_ticker, overview=overview, benchmark_override=bench_override_clean
            )
            bench_history, bench_warning = self._fetch_benchmark_history(resolved_bench, clean_period)

            currency = (
                overview.currency
                if overview and overview.currency
                else ("INR" if clean_ticker.endswith((".NS", ".BO")) else "USD")
            )
            rf_annual = (
                float(risk_free_rate) if risk_free_rate is not None else _default_risk_free_rate(currency)
            )

            stock_dates = [c.date for c in history.candles]
            stock_closes = [c.close for c in history.candles]
            bench_dates = [c.date for c in bench_history.candles] if bench_history else None
            bench_closes = [c.close for c in bench_history.candles] if bench_history else None

            metrics = compute_quantitative_risk_metrics(
                ticker=clean_ticker,
                stock_prices=stock_closes,
                stock_dates=stock_dates,
                benchmark_prices=bench_closes,
                benchmark_dates=bench_dates,
                benchmark_ticker=resolved_bench,
                risk_free_rate_annual=rf_annual,
            )

            qual_ctx, cross_ctx = self._gather_cross_module_context(
                clean_ticker=clean_ticker,
                period=clean_period,
                history=history,
                overview=overview,
                include_context=include_context,
            )

            score = score_risk_profile(metrics, qualitative_context=qual_ctx)
            explanation = generate_risk_explanation(metrics, score, qualitative_context=qual_ctx)

            warnings: List[str] = []
            for w in (ov_warning, bench_warning):
                if w:
                    warnings.append(w)
            warnings.extend(metrics.var_and_cvar.reliability_warnings)
            warnings.extend(cross_ctx.degraded_warnings)

            return RiskAnalysisResponse(
                ticker=clean_ticker,
                company_name=overview.company_name if overview else clean_ticker,
                exchange=(
                    overview.exchange
                    if overview and overview.exchange
                    else ("NSE" if clean_ticker.endswith(".NS") else "BSE" if clean_ticker.endswith(".BO") else "US")
                ),
                currency=currency,
                sector=overview.sector if overview else None,
                industry=overview.industry if overview else None,
                period=clean_period,
                benchmark_ticker=resolved_bench,
                benchmark_selection_reason=bench_reason,
                primary_confidence_level=clean_conf,
                risk_free_rate_annual_pct=round(rf_annual * 100.0, 2),
                retrieved_at=_now_iso(),
                data_source=history.data_source or "yfinance",
                metrics=metrics,
                score=score,
                explanation=explanation,
                cross_module_context=cross_ctx,
                warnings=warnings,
            )

        return market_cache.get_or_compute(cache_key, RISK_CACHE_TTL_SECONDS, _compute)

    def run_stress_test(
        self,
        ticker: str,
        period: str = "1y",
        benchmark: Optional[str] = None,
        risk_free_rate: Optional[float] = None,
    ) -> StressTestResponse:
        clean_ticker = validate_ticker_symbol(ticker)
        clean_period = validate_period(period)
        risk_free_rate = validate_risk_free_rate(risk_free_rate)
        bench_override_clean = validate_benchmark_symbol(benchmark) if benchmark and benchmark.strip() else None
        rf_key = f"{risk_free_rate:.4f}" if risk_free_rate is not None else "AUTO"
        bench_key = bench_override_clean or "AUTO"

        cache_key = f"risk:stress:{clean_ticker}:{clean_period}:{bench_key}:rf{rf_key}"

        def _compute_stress() -> StressTestResponse:
            history = self._fetch_target_history(clean_ticker, clean_period)
            overview, ov_warning = self._fetch_target_overview(clean_ticker)

            resolved_bench, bench_reason = self.select_benchmark(
                clean_ticker, overview=overview, benchmark_override=bench_override_clean
            )
            bench_history, bench_warning = self._fetch_benchmark_history(resolved_bench, clean_period)

            currency = (
                overview.currency
                if overview and overview.currency
                else ("INR" if clean_ticker.endswith((".NS", ".BO")) else "USD")
            )
            rf_annual = (
                float(risk_free_rate) if risk_free_rate is not None else _default_risk_free_rate(currency)
            )

            metrics = compute_quantitative_risk_metrics(
                ticker=clean_ticker,
                stock_prices=[c.close for c in history.candles],
                stock_dates=[c.date for c in history.candles],
                benchmark_prices=[c.close for c in bench_history.candles] if bench_history else None,
                benchmark_dates=[c.date for c in bench_history.candles] if bench_history else None,
                benchmark_ticker=resolved_bench,
                risk_free_rate_annual=rf_annual,
            )

            bc = metrics.beta_and_correlation
            dr = metrics.downside_risk
            dd = metrics.drawdown
            beta_val = bc.beta if bc.status == MetricStatus.AVAILABLE else None

            scenarios: List[StressScenarioItem] = []
            for sid, label, shock_pct in HYPOTHETICAL_SHOCKS:
                if beta_val is None:
                    scenarios.append(
                        StressScenarioItem(
                            scenario_id=sid,
                            label=label,
                            market_shock_pct=shock_pct,
                            status=MetricStatus.UNAVAILABLE,
                            beta_used=None,
                            estimated_stock_impact_pct=None,
                            methodology="Linear Beta shock estimation unavailable without aligned benchmark Beta.",
                            status_reason=bc.status_reason or "Beta unavailable.",
                        )
                    )
                else:
                    scenarios.append(
                        StressScenarioItem(
                            scenario_id=sid,
                            label=label,
                            market_shock_pct=shock_pct,
                            status=MetricStatus.AVAILABLE,
                            beta_used=beta_val,
                            estimated_stock_impact_pct=round(beta_val * shock_pct, 2),
                            methodology=(
                                f"Hypothetical linear sensitivity: Beta ({beta_val:.2f}) × benchmark shock ({shock_pct:.1f}%)."
                            ),
                        )
                    )

            warnings = [w for w in (ov_warning, bench_warning) if w]
            if beta_val is None and bc.status_reason:
                warnings.append(bc.status_reason)

            return StressTestResponse(
                ticker=clean_ticker,
                company_name=overview.company_name if overview else clean_ticker,
                exchange=(
                    overview.exchange
                    if overview and overview.exchange
                    else ("NSE" if clean_ticker.endswith(".NS") else "BSE" if clean_ticker.endswith(".BO") else "US")
                ),
                period=clean_period,
                benchmark_ticker=resolved_bench,
                benchmark_selection_reason=bench_reason,
                risk_free_rate_annual_pct=round(rf_annual * 100.0, 2),
                aligned_observations=bc.aligned_return_observations,
                beta=beta_val,
                beta_status=bc.status,
                scenarios=scenarios,
                historical_extremes=HistoricalStressExtremes(
                    worst_1day_loss_pct=dr.worst_1day_loss_pct,
                    worst_1day_date=dr.worst_1day_date,
                    worst_5day_loss_pct=dr.worst_5day_loss_pct,
                    worst_5day_end_date=dr.worst_5day_end_date,
                    max_drawdown_pct=dd.max_drawdown_pct,
                    peak_date=dd.peak_date,
                    trough_date=dd.trough_date,
                ),
                assumptions=[
                    f"Beta estimated over {bc.aligned_return_observations} aligned sessions against '{resolved_bench}'.",
                    "Stress shocks assume linear first-order Beta sensitivity and constant correlation.",
                ],
                limitations=[
                    "Extreme crash regimes frequently exhibit non-linear correlation spikes exceeding historical Beta.",
                    "Hypothetical scenarios are sensitivity exercises, not forecasts or trading advice.",
                ],
                warnings=warnings,
                retrieved_at=_now_iso(),
                data_source=history.data_source or "yfinance",
            )

        return market_cache.get_or_compute(cache_key, RISK_CACHE_TTL_SECONDS, _compute_stress)
