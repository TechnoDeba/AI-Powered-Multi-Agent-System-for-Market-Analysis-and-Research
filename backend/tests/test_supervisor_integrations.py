"""
Module 7 — Step 4 Live Agent Integration Tests:
Tests real SupervisorAgent live handlers wired to Modules 1–6 using deterministic
mocked external providers (zero live network calls).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import math
from types import SimpleNamespace

from fastapi import HTTPException

from app.agents.news_sentiment.providers import NewsProviderError
from app.agents.news_sentiment.schemas import (
    ConflictsUncertaintyResponse,
    FinancialDevelopmentsResponse,
    NewsSentimentClassificationResponse,
)
from app.agents.risk_analysis.agent import RiskAnalysisAgent
from app.agents.supervisor.orchestrator import SupervisorAgent
from app.agents.supervisor.schemas import AgentExecutionStatus, ReportLifecycleStatus
from app.shared.schemas.stock import (
    FinancialSection,
    FinancialStatementItem,
    FinancialStatementsResponse,
    HistoricalDataResponse,
    OHLCVCandle,
    StatementData,
    StockOverviewResponse,
    StockSummaryStats,
    ValidationReport,
)


def _synthetic_candles(days: int = 80, start_price: float = 100.0):
    base = date(2025, 1, 2)
    candles = []
    p = start_price
    for i in range(days):
        d = (base + timedelta(days=i)).isoformat()
        # Deterministic oscillation + upward drift
        p = round(p * (1.001 + 0.008 * math.sin(i / 4.0)), 4)
        candles.append(
            OHLCVCandle(
                date=d,
                open=round(p * 0.995, 4),
                high=round(p * 1.01, 4),
                low=round(p * 0.99, 4),
                close=p,
                volume=1_000_000 + i * 5000,
            )
        )
    return candles


def _mock_overview(ticker: str = "AAPL") -> StockOverviewResponse:
    return StockOverviewResponse(
        ticker=ticker,
        company_name="Apple Inc." if ticker == "AAPL" else f"{ticker} Corp",
        exchange="NMS",
        currency="USD",
        sector="Technology",
        industry="Consumer Electronics",
        current_price=150.0,
        market_cap=2_500_000_000_000,
        pe_ratio=28.0,
        forward_pe=25.0,
        pb_ratio=40.0,
        roe=1.2,
        retrieved_at="2026-01-01T00:00:00Z",
    )


def _mock_financials(ticker: str = "AAPL") -> FinancialStatementsResponse:
    periods = ["2024-09-30", "2023-09-30"]
    inc_annual = StatementData(
        statement_type="income_statement",
        periods=periods,
        line_items=[
            FinancialStatementItem(line_item="Total Revenue", values={"2024-09-30": 391e9, "2023-09-30": 383e9}),
            FinancialStatementItem(line_item="Gross Profit", values={"2024-09-30": 180e9, "2023-09-30": 169e9}),
            FinancialStatementItem(line_item="Operating Income", values={"2024-09-30": 123e9, "2023-09-30": 114e9}),
            FinancialStatementItem(line_item="Net Income", values={"2024-09-30": 93.7e9, "2023-09-30": 97e9}),
        ],
    )
    bs_annual = StatementData(
        statement_type="balance_sheet",
        periods=periods,
        line_items=[
            FinancialStatementItem(line_item="Total Assets", values={"2024-09-30": 364e9, "2023-09-30": 352e9}),
            FinancialStatementItem(line_item="Total Liabilities Net Minority Interest", values={"2024-09-30": 308e9, "2023-09-30": 290e9}),
            FinancialStatementItem(line_item="Stockholders Equity", values={"2024-09-30": 56e9, "2023-09-30": 62e9}),
            FinancialStatementItem(line_item="Current Assets", values={"2024-09-30": 152e9, "2023-09-30": 143e9}),
            FinancialStatementItem(line_item="Current Liabilities", values={"2024-09-30": 176e9, "2023-09-30": 145e9}),
            FinancialStatementItem(line_item="Total Debt", values={"2024-09-30": 106e9, "2023-09-30": 111e9}),
            FinancialStatementItem(line_item="Cash And Cash Equivalents", values={"2024-09-30": 30e9, "2023-09-30": 29e9}),
        ],
    )
    cf_annual = StatementData(
        statement_type="cash_flow",
        periods=periods,
        line_items=[
            FinancialStatementItem(line_item="Operating Cash Flow", values={"2024-09-30": 118e9, "2023-09-30": 110e9}),
            FinancialStatementItem(line_item="Free Cash Flow", values={"2024-09-30": 108e9, "2023-09-30": 99e9}),
        ],
    )
    empty_q = lambda st: StatementData(statement_type=st, available=False, periods=[], line_items=[])
    return FinancialStatementsResponse(
        ticker=ticker,
        currency="USD",
        retrieved_at="2026-01-01T00:00:00Z",
        income_statement=FinancialSection(annual=inc_annual, quarterly=empty_q("income_statement")),
        balance_sheet=FinancialSection(annual=bs_annual, quarterly=empty_q("balance_sheet")),
        cash_flow_statement=FinancialSection(annual=cf_annual, quarterly=empty_q("cash_flow")),
    )


def _build_hist_resp(ticker: str, period: str, candles):
    closes = [c.close for c in candles]
    return HistoricalDataResponse(
        ticker=ticker,
        period=period,
        data_source="yfinance",
        retrieved_at="2026-01-01T00:00:00Z",
        count=len(candles),
        candles=candles,
        stats=StockSummaryStats(
            start_date=candles[0].date,
            end_date=candles[-1].date,
            highest_price=max(closes),
            lowest_price=min(closes),
            average_volume=float(sum(c.volume for c in candles) / len(candles)),
            total_trading_days=len(candles),
            period_change_pct=round(((closes[-1] - closes[0]) / closes[0]) * 100.0, 2),
        ),
        validation=ValidationReport(
            ticker=ticker,
            total_raw_records=len(candles),
            cleaned_records=len(candles),
            validation_status="PASSED",
        ),
    )


def _patch_upstream_providers(monkeypatch, *, candles_days=80, news_side_effect=None):
    calls = {"overview": 0, "history": [], "financials": 0, "risk_analyze_kwargs": []}

    def fake_overview(ticker: str):
        calls["overview"] += 1
        return _mock_overview(ticker)

    def fake_history(ticker: str, period: str = "1y"):
        calls["history"].append((ticker, period))
        candles = _synthetic_candles(days=candles_days, start_price=100.0 if ticker != "^GSPC" else 4000.0)
        return _build_hist_resp(ticker, period, candles)

    def fake_financials(ticker: str):
        calls["financials"] += 1
        return _mock_financials(ticker)

    monkeypatch.setattr("app.agents.supervisor.integrations.get_company_overview", fake_overview)
    monkeypatch.setattr("app.agents.supervisor.integrations.get_historical_ohlcv", fake_history)
    monkeypatch.setattr("app.agents.supervisor.integrations.get_financial_statements", fake_financials)
    monkeypatch.setattr("app.agents.risk_analysis.agent.get_company_overview", fake_overview)
    monkeypatch.setattr("app.agents.risk_analysis.agent.get_historical_ohlcv", fake_history)
    monkeypatch.setattr(
        "app.agents.risk_analysis.agent.RiskAnalysisAgent._fetch_benchmark_history",
        lambda self, bench, period: (
            _build_hist_resp(bench, period, _synthetic_candles(days=candles_days, start_price=4000.0)),
            None,
        ),
    )

    orig_analyze_risk = RiskAnalysisAgent.analyze_risk

    def wrapped_analyze_risk(self, *args, **kwargs):
        calls["risk_analyze_kwargs"].append(dict(kwargs))
        return orig_analyze_risk(self, *args, **kwargs)

    monkeypatch.setattr(RiskAnalysisAgent, "analyze_risk", wrapped_analyze_risk)

    # Patch NewsSentimentAgent methods
    def fake_classify(self, ticker, days=30, limit=20):
        if news_side_effect:
            res = news_side_effect()
            if isinstance(res, Exception):
                raise res
        return NewsSentimentClassificationResponse(
            ticker=ticker,
            company_name="Apple Inc.",
            days=days,
            limit=limit,
            total_classified=2,
            positive_count=2,
            negative_count=0,
            neutral_count=0,
            classified_at="2026-01-01T00:00:00Z",
            items=[],
            message="Classified 2 items.",
        )

    def fake_devs(self, ticker, days=30, limit=20):
        return FinancialDevelopmentsResponse(
            ticker=ticker,
            company_name="Apple Inc.",
            days=days,
            limit=limit,
            total_developments=0,
            duplicates_merged=0,
            retrieved_at="2026-01-01T00:00:00Z",
            developments=[],
            message="No developments.",
        )

    def fake_confs(self, ticker, days=30, limit=20):
        return ConflictsUncertaintyResponse(
            ticker=ticker,
            company_name="Apple Inc.",
            days=days,
            limit=limit,
            total_findings=0,
            conflicts_count=0,
            uncertainties_count=0,
            analyzed_at="2026-01-01T00:00:00Z",
            findings=[],
            message="No conflicts.",
        )

    monkeypatch.setattr("app.agents.news_sentiment.agent.NewsSentimentAgent.classify_news_sentiment", fake_classify)
    monkeypatch.setattr("app.agents.news_sentiment.agent.NewsSentimentAgent.identify_financial_developments", fake_devs)
    monkeypatch.setattr("app.agents.news_sentiment.agent.NewsSentimentAgent.analyze_conflicts_and_uncertainty", fake_confs)
    from app.agents.fundamental_analysis.schemas import PeerComparisonSection
    monkeypatch.setattr(
        "app.agents.fundamental_analysis.agent.benchmark_peers",
        lambda **kw: PeerComparisonSection(
            target_ticker=kw["target_ticker"],
            peers=[],
            summary_narrative="Peer check skipped in test.",
        ),
    )

    return calls


def test_full_six_module_live_integration_and_data_reuse(monkeypatch):
    calls = _patch_upstream_providers(monkeypatch, candles_days=80)

    agent = SupervisorAgent()  # use_live_handlers=True by default
    final = agent.run(user_id=1, ticker="AAPL", period="1y")

    assert final["report_status"] == ReportLifecycleStatus.COMPLETED.value
    for aid in ("market_data", "fundamental", "technical_ml", "news_sentiment", "risk"):
        assert final["agent_status"][aid] == AgentExecutionStatus.COMPLETED.value
        assert final["agent_outputs"][aid]["schema_valid"] is True

    # Verify Market Data fetched financials only once (Fundamental reused shared_financials)
    assert calls["financials"] == 1
    # Verify Risk Analysis ran with include_context=False
    assert len(calls["risk_analyze_kwargs"]) == 1
    assert calls["risk_analyze_kwargs"][0]["include_context"] is False
    # Verify ML Forecast preserved insufficient/unavailable state cleanly on 80-day window
    tech_data = final["agent_outputs"]["technical_ml"]["data"]
    assert tech_data["ml_summary"] is not None
    assert "tasks" in tech_data["ml_summary"]
    assert any(
        t.get("model_status")
        in {
            "trained_and_evaluated",
            "no_predictive_edge_over_baseline",
            "insufficient_data",
            "training_failed",
            "model_unavailable",
        }
        for t in tech_data["ml_summary"]["tasks"].values()
    )


def test_news_transient_failure_retries_and_recovers(monkeypatch):
    from app.agents.fundamental_analysis.schemas import PeerComparisonSection
    monkeypatch.setattr(
        "app.agents.fundamental_analysis.agent.benchmark_peers",
        lambda **kw: PeerComparisonSection(target_ticker=kw["target_ticker"], peers=[], summary_narrative="Peer check skipped."),
    )
    attempts = {"n": 0}

    def flaky_news():
        attempts["n"] += 1
        if attempts["n"] == 1:
            return NewsProviderError("Transient 503")
        return None

    _patch_upstream_providers(monkeypatch, candles_days=80, news_side_effect=flaky_news)
    agent = SupervisorAgent()
    final = agent.run(user_id=2, ticker="AAPL", period="1y", max_retries=2)

    assert attempts["n"] == 2
    assert final["retry_counts"]["news_sentiment"] == 1
    assert final["agent_status"]["news_sentiment"] == AgentExecutionStatus.COMPLETED.value
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED.value


def test_insufficient_data_1mo_risk_marked_unavailable_honestly(monkeypatch):
    from app.agents.fundamental_analysis.schemas import PeerComparisonSection
    monkeypatch.setattr(
        "app.agents.fundamental_analysis.agent.benchmark_peers",
        lambda **kw: PeerComparisonSection(target_ticker=kw["target_ticker"], peers=[], summary_narrative="Peer check skipped."),
    )
    _patch_upstream_providers(monkeypatch, candles_days=20)
    agent = SupervisorAgent()
    final = agent.run(user_id=3, ticker="AAPL", period="1mo", max_retries=2)

    # Risk requires >= 30 observations -> marked unavailable (never retried, never completed)
    assert final["retry_counts"]["risk"] == 0
    assert final["agent_status"]["risk"] == AgentExecutionStatus.UNAVAILABLE.value
    assert final["agent_status"]["fundamental"] == AgentExecutionStatus.COMPLETED.value
    assert final["report_status"] == ReportLifecycleStatus.COMPLETED_WITH_GAPS.value
    assert any(m["agent_id"] == "risk" for m in final["missing_information"])


def test_invalid_ticker_and_concurrent_state_isolation(monkeypatch):
    from app.agents.fundamental_analysis.schemas import PeerComparisonSection
    monkeypatch.setattr(
        "app.agents.fundamental_analysis.agent.benchmark_peers",
        lambda **kw: PeerComparisonSection(target_ticker=kw["target_ticker"], peers=[], summary_narrative="Peer check skipped."),
    )
    _patch_upstream_providers(monkeypatch, candles_days=80)
    agent = SupervisorAgent()

    # Invalid input rejected cleanly without retry
    bad = agent.run(user_id=1, ticker="INVALID$$$", period="1y")
    assert bad["report_status"] == ReportLifecycleStatus.FAILED.value

    # Concurrent runs stay isolated per user & ticker
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(agent.run, user_id=10, ticker="AAPL", period="1y")
        f2 = pool.submit(agent.run, user_id=20, ticker="MSFT", period="1y")
        r1 = f1.result(timeout=30)
        r2 = f2.result(timeout=30)

    assert r1["user_id"] == 10 and r1["ticker"] == "AAPL"
    assert r2["user_id"] == 20 and r2["ticker"] == "MSFT"
    assert r1["report_status"] == ReportLifecycleStatus.COMPLETED.value
    assert r2["report_status"] == ReportLifecycleStatus.COMPLETED.value
