"""
Module 6: Risk Analysis Agent — Step 1 Financial Risk Metrics Engine Unit Tests.

Tests deterministic calculations, statistical sample-size guards, date alignment,
hygiene rules, and edge-case stability using pure synthetic series.
"""

import math
from datetime import date, timedelta
from statistics import NormalDist

import numpy as np
import pytest

from app.agents.risk_analysis.metrics_engine import (
    MIN_RETURN_OBSERVATIONS,
    TRADING_DAYS_PER_YEAR,
    compute_quantitative_risk_metrics,
    sanitize_and_build_returns,
)
from app.agents.risk_analysis.schemas import MetricStatus


def _bday_dates(count: int, start: date = date(2025, 1, 1)) -> list[str]:
    out = []
    cur = start
    while len(out) < count:
        if cur.weekday() < 5:
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _prices_from_simple_returns(returns: list[float], p0: float = 100.0) -> list[float]:
    prices = [p0]
    for r in returns:
        prices.append(prices[-1] * (1.0 + r))
    return prices


def test_constant_prices_edge_case():
    dates = _bday_dates(45)
    prices = [150.0] * 45

    res = compute_quantitative_risk_metrics(
        ticker="CONST",
        stock_prices=prices,
        stock_dates=dates,
        benchmark_prices=[100.0 + i * 0.5 for i in range(45)],
        benchmark_dates=dates,
        benchmark_ticker="BENCH",
        risk_free_rate_annual=0.04,
    )

    assert res.is_historical_only is True
    assert res.hygiene.valid_return_observations == 44
    assert res.volatility.status == MetricStatus.AVAILABLE
    assert res.volatility.daily_volatility_pct == 0.0
    assert res.volatility.annualized_volatility_pct == 0.0

    assert res.drawdown.status == MetricStatus.AVAILABLE
    assert res.drawdown.max_drawdown_pct == 0.0
    assert res.drawdown.recovered is True

    assert res.var_and_cvar.status == MetricStatus.AVAILABLE
    assert res.var_and_cvar.var_95.historical_var_pct == 0.0
    assert res.var_and_cvar.var_95.parametric_var_pct == 0.0
    assert res.var_and_cvar.var_95.cvar_expected_shortfall_pct == 0.0

    # Zero variance with positive rf -> Sharpe undefined; daily shortfall RMS = rf/252 -> ann shortfall = rf/sqrt(252) -> Sortino = -sqrt(252)
    assert res.risk_adjusted.sharpe_status == MetricStatus.UNAVAILABLE
    assert res.risk_adjusted.sharpe_ratio is None
    assert res.risk_adjusted.sortino_status == MetricStatus.AVAILABLE
    assert res.risk_adjusted.sortino_ratio == pytest.approx(-math.sqrt(TRADING_DAYS_PER_YEAR), abs=1e-3)

    # Constant prices with zero risk-free rate (MAR = 0%) -> 0 downside deviation -> Sortino undefined
    res_rf0 = compute_quantitative_risk_metrics(
        ticker="CONST0",
        stock_prices=prices,
        stock_dates=dates,
        risk_free_rate_annual=0.0,
    )
    assert res_rf0.risk_adjusted.sortino_status == MetricStatus.UNAVAILABLE
    assert res_rf0.risk_adjusted.sortino_ratio is None

    # Constant stock vs rising benchmark -> Beta = 0.0, correlation undefined
    assert res.beta_and_correlation.beta == 0.0
    assert res.beta_and_correlation.pearson_correlation is None


def test_known_daily_returns_volatility_sharpe_and_sortino():
    # Alternating known simple returns (+2.0%, -1.0%) repeated 20 times -> 40 returns
    returns = [0.02 if i % 2 == 0 else -0.01 for i in range(40)]
    prices = _prices_from_simple_returns(returns, p0=100.0)
    dates = _bday_dates(41)
    rf = 0.05

    res = compute_quantitative_risk_metrics(
        ticker="KNOWN",
        stock_prices=prices,
        stock_dates=dates,
        risk_free_rate_annual=rf,
    )

    # Expected exact calculations
    log_rets = np.array([math.log(1.0 + r) for r in returns])
    simp_rets = np.array(returns)
    exp_daily_vol_pct = round(float(np.std(log_rets, ddof=1)) * 100.0, 4)
    exp_ann_vol_pct = round(float(np.std(log_rets, ddof=1)) * math.sqrt(TRADING_DAYS_PER_YEAR) * 100.0, 4)

    assert res.volatility.daily_volatility_pct == pytest.approx(exp_daily_vol_pct, abs=1e-3)
    assert res.volatility.annualized_volatility_pct == pytest.approx(exp_ann_vol_pct, abs=1e-3)
    assert res.volatility.annualized_volatility_pct > res.volatility.daily_volatility_pct

    mean_d = float(np.mean(simp_rets))
    ann_ret = mean_d * TRADING_DAYS_PER_YEAR
    ann_sig = float(np.std(simp_rets, ddof=1)) * math.sqrt(TRADING_DAYS_PER_YEAR)
    exp_sharpe = round((ann_ret - rf) / ann_sig, 4)

    mar_d = rf / TRADING_DAYS_PER_YEAR
    shortfall = np.minimum(0.0, simp_rets - mar_d)
    ann_down = math.sqrt(float(np.mean(shortfall * shortfall))) * math.sqrt(TRADING_DAYS_PER_YEAR)
    exp_sortino = round((ann_ret - rf) / ann_down, 4)

    assert res.risk_adjusted.sharpe_status == MetricStatus.AVAILABLE
    assert res.risk_adjusted.sharpe_ratio == pytest.approx(exp_sharpe, abs=1e-3)
    assert res.risk_adjusted.sortino_status == MetricStatus.AVAILABLE
    assert res.risk_adjusted.sortino_ratio == pytest.approx(exp_sortino, abs=1e-3)


def test_known_historical_parametric_var_and_cvar_plus_tail_warning():
    # Construct 40 known returns from -0.05 to +0.028
    rng = np.linspace(-0.05, 0.028, 40).tolist()
    prices = _prices_from_simple_returns(rng, p0=100.0)
    dates = _bday_dates(41)

    res = compute_quantitative_risk_metrics(
        ticker="VAREX",
        stock_prices=prices,
        stock_dates=dates,
    )

    arr = np.array(rng)
    q95 = float(np.quantile(arr, 0.05, method="linear"))
    q99 = float(np.quantile(arr, 0.01, method="linear"))
    mean_r = float(np.mean(arr))
    std_r = float(np.std(arr, ddof=1))
    nd = NormalDist(0.0, 1.0)

    exp_hist_95 = round(-q95 * 100.0, 4)
    exp_hist_99 = round(-q99 * 100.0, 4)
    exp_param_95 = round(-(mean_r - nd.inv_cdf(0.95) * std_r) * 100.0, 4)
    exp_param_99 = round(-(mean_r - nd.inv_cdf(0.99) * std_r) * 100.0, 4)
    exp_cvar_95 = round(-float(np.mean(arr[arr <= q95])) * 100.0, 4)
    exp_cvar_99 = round(-float(np.mean(arr[arr <= q99])) * 100.0, 4)

    assert res.var_and_cvar.var_95.historical_var_pct == pytest.approx(exp_hist_95, abs=1e-3)
    assert res.var_and_cvar.var_99.historical_var_pct == pytest.approx(exp_hist_99, abs=1e-3)
    assert res.var_and_cvar.var_95.parametric_var_pct == pytest.approx(exp_param_95, abs=1e-3)
    assert res.var_and_cvar.var_99.parametric_var_pct == pytest.approx(exp_param_99, abs=1e-3)
    assert res.var_and_cvar.var_95.cvar_expected_shortfall_pct == pytest.approx(exp_cvar_95, abs=1e-3)
    assert res.var_and_cvar.var_99.cvar_expected_shortfall_pct == pytest.approx(exp_cvar_99, abs=1e-3)

    # Fewer than 100 observations -> must disclose limited tail reliability warning on 99% VaR/CVaR
    assert res.var_and_cvar.var_99.tail_reliability_warning is not None
    assert "99%" in res.var_and_cvar.var_99.tail_reliability_warning
    assert len(res.var_and_cvar.reliability_warnings) >= 1


def test_large_sample_clears_99pct_tail_warning():
    rng = np.random.default_rng(42)
    rets = rng.normal(loc=0.0004, scale=0.015, size=300).tolist()
    prices = _prices_from_simple_returns(rets, p0=100.0)
    dates = _bday_dates(301)

    res = compute_quantitative_risk_metrics(ticker="BIGSAMPLE", stock_prices=prices, stock_dates=dates)
    assert res.var_and_cvar.observations_used == 300
    assert res.var_and_cvar.var_99.tail_observations_count >= 3
    assert res.var_and_cvar.var_99.tail_reliability_warning is None


def test_known_maximum_drawdown_and_recovery():
    # Build 35 days: climbs to peak 120 on Day 10, drops 25% to 90 on Day 15, recovers to 125 on Day 25
    prices = (
        [100.0 + i * 2.0 for i in range(10)]      # idx 0..9 -> 100..118
        + [120.0]                                  # idx 10 -> peak = 120.0
        + [114.0, 108.0, 102.0, 96.0, 90.0]       # idx 11..15 -> trough = 90.0 (-25.0%)
        + [95.0, 100.0, 105.0, 110.0, 115.0]      # idx 16..20
        + [118.0, 119.0, 125.0]                   # idx 21..23 -> recovery = 125.0 >= 120.0
        + [126.0 + i * 0.2 for i in range(12)]    # idx 24..35
    )
    dates = _bday_dates(len(prices))

    res = compute_quantitative_risk_metrics(ticker="MDD", stock_prices=prices, stock_dates=dates)

    assert res.drawdown.status == MetricStatus.AVAILABLE
    assert res.drawdown.max_drawdown_pct == pytest.approx(-25.0, abs=1e-4)
    assert res.drawdown.max_drawdown_magnitude_pct == pytest.approx(25.0, abs=1e-4)
    assert res.drawdown.peak_date == dates[10]
    assert res.drawdown.peak_price == 120.0
    assert res.drawdown.trough_date == dates[15]
    assert res.drawdown.trough_price == 90.0
    assert res.drawdown.recovered is True
    assert res.drawdown.recovery_date == dates[23]
    assert res.drawdown.drawdown_duration_days == 5
    assert res.drawdown.recovery_duration_days == 8
    assert res.drawdown.current_drawdown_pct == 0.0


def test_identical_stock_and_benchmark_yields_beta_one_corr_one():
    rng = np.random.default_rng(7)
    rets = rng.normal(loc=0.0005, scale=0.018, size=50).tolist()
    prices = _prices_from_simple_returns(rets, p0=200.0)
    dates = _bday_dates(51)

    res = compute_quantitative_risk_metrics(
        ticker="SPYCLONE",
        stock_prices=prices,
        stock_dates=dates,
        benchmark_prices=prices,
        benchmark_dates=dates,
        benchmark_ticker="^GSPC",
    )

    bc = res.beta_and_correlation
    assert bc.status == MetricStatus.AVAILABLE
    assert bc.aligned_return_observations == 50
    assert bc.beta == pytest.approx(1.0, abs=1e-4)
    assert bc.pearson_correlation == pytest.approx(1.0, abs=1e-4)
    assert bc.r_squared == pytest.approx(1.0, abs=1e-4)
    assert bc.latest_rolling_correlation == pytest.approx(1.0, abs=1e-4)
    assert bc.latest_rolling_beta == pytest.approx(1.0, abs=1e-4)
    assert res.downside_risk.downside_capture_status == MetricStatus.AVAILABLE
    assert res.downside_risk.downside_capture_ratio_pct == pytest.approx(100.0, abs=1e-2)


def test_non_overlapping_benchmark_dates_and_zero_var_benchmark():
    dates_stock = _bday_dates(45, start=date(2025, 1, 1))
    dates_bench = _bday_dates(45, start=date(2025, 9, 1))  # Completely disjoint calendar window
    rng = np.random.default_rng(11)
    p_stock = _prices_from_simple_returns(rng.normal(0.001, 0.015, 44).tolist(), 100.0)
    p_bench = _prices_from_simple_returns(rng.normal(0.0005, 0.01, 44).tolist(), 100.0)

    res = compute_quantitative_risk_metrics(
        ticker="DISJOINT",
        stock_prices=p_stock,
        stock_dates=dates_stock,
        benchmark_prices=p_bench,
        benchmark_dates=dates_bench,
        benchmark_ticker="^NSEI",
    )

    # Stock-only metrics succeed while benchmark metrics report insufficient overlapping dates
    assert res.volatility.status == MetricStatus.AVAILABLE
    assert res.beta_and_correlation.status == MetricStatus.INSUFFICIENT_DATA
    assert res.beta_and_correlation.aligned_return_observations == 0
    assert res.beta_and_correlation.beta is None
    assert res.beta_and_correlation.pearson_correlation is None
    assert res.downside_risk.downside_capture_status == MetricStatus.INSUFFICIENT_DATA

    # Zero-variance benchmark on overlapping dates -> UNAVAILABLE
    res_flat_bench = compute_quantitative_risk_metrics(
        ticker="DISJOINT",
        stock_prices=p_stock,
        stock_dates=dates_stock,
        benchmark_prices=[100.0] * 45,
        benchmark_dates=dates_stock,
        benchmark_ticker="FLAT",
    )
    assert res_flat_bench.beta_and_correlation.status == MetricStatus.UNAVAILABLE
    assert res_flat_bench.beta_and_correlation.beta is None


def test_insufficient_observations_enforces_30_day_floor():
    dates = _bday_dates(25)  # 24 returns < 30 required
    prices = [100.0 + i * 0.8 for i in range(25)]

    res = compute_quantitative_risk_metrics(
        ticker="SHORT",
        stock_prices=prices,
        stock_dates=dates,
        benchmark_prices=prices,
        benchmark_dates=dates,
        benchmark_ticker="^GSPC",
    )

    assert MIN_RETURN_OBSERVATIONS == 30
    assert res.hygiene.valid_return_observations == 24
    assert res.volatility.status == MetricStatus.INSUFFICIENT_DATA
    assert res.var_and_cvar.status == MetricStatus.INSUFFICIENT_DATA
    assert res.drawdown.status == MetricStatus.INSUFFICIENT_DATA
    assert res.beta_and_correlation.status == MetricStatus.INSUFFICIENT_DATA
    assert res.risk_adjusted.sharpe_status == MetricStatus.INSUFFICIENT_DATA
    assert res.risk_adjusted.sortino_status == MetricStatus.INSUFFICIENT_DATA
    assert res.downside_risk.status == MetricStatus.INSUFFICIENT_DATA


def test_zero_downside_deviation_sortino_safe():
    # Strictly rising daily returns (+0.4%, +0.8%, alternating) strictly above daily MAR -> 0 downside days
    rets = [0.004 if i % 2 == 0 else 0.008 for i in range(40)]
    prices = _prices_from_simple_returns(rets, 100.0)
    dates = _bday_dates(41)

    res = compute_quantitative_risk_metrics(
        ticker="BULLONLY",
        stock_prices=prices,
        stock_dates=dates,
        risk_free_rate_annual=0.04,
    )

    assert res.risk_adjusted.downside_observations_count == 0
    assert res.risk_adjusted.annualized_downside_deviation_pct == 0.0
    assert res.risk_adjusted.sortino_status == MetricStatus.UNAVAILABLE
    assert res.risk_adjusted.sortino_ratio is None
    assert res.risk_adjusted.sharpe_status == MetricStatus.AVAILABLE
    assert res.risk_adjusted.sharpe_ratio is not None


def test_hygiene_unsorted_duplicates_invalid_and_unbridged_prices():
    base_dates = _bday_dates(45)
    base_prices = [100.0 * (1.005 ** i) for i in range(45)]

    # Inject duplicate date, invalid NaN, Inf, non-positive (-10, 0), and None mid-series
    raw_dates = list(base_dates) + [base_dates[5]]
    raw_prices = list(base_prices) + [999.0]
    raw_prices[10] = None
    raw_prices[20] = float("nan")
    raw_prices[25] = float("inf")
    raw_prices[30] = -10.0

    # Shuffle order intentionally
    paired = list(zip(raw_dates, raw_prices))[::-1]
    shuffled_dates = [d for d, _ in paired]
    shuffled_prices = [p for _, p in paired]

    prices_df, returns_df, hygiene = sanitize_and_build_returns(shuffled_prices, shuffled_dates)

    assert hygiene.duplicate_dates_removed == 1
    assert hygiene.invalid_observations_removed == 4
    assert hygiene.unbridged_return_breaks == 4
    assert hygiene.valid_price_observations == 41
    # 45 unique slots with 4 missing middle points removes adjacent pairs without bridging -> 36 returns
    assert len(returns_df) == 36
    assert prices_df["date"].tolist() == sorted(prices_df["date"].tolist())


def test_downside_risk_worst_1day_and_5day_losses():
    # Craft 40-day series with a sharp -8% 1-day drop and a -15% 5-day plunge
    rets = [0.002] * 39
    rets[10] = -0.08
    # Consecutive 5-day drop around index 20..24 (~ -3.2% per day)
    for k in range(20, 25):
        rets[k] = -0.032

    prices = _prices_from_simple_returns(rets, 100.0)
    dates = _bday_dates(40)

    res = compute_quantitative_risk_metrics(ticker="CRASH", stock_prices=prices, stock_dates=dates)
    dr = res.downside_risk
    assert dr.status == MetricStatus.AVAILABLE
    assert dr.negative_return_days == 6
    assert dr.worst_1day_loss_pct == pytest.approx(-8.0, abs=1e-3)
    assert dr.worst_1day_date == dates[11]
    expected_5d = ((1.0 - 0.032) ** 5 - 1.0) * 100.0
    assert dr.worst_5day_loss_pct == pytest.approx(expected_5d, abs=1e-2)
    assert dr.worst_5day_end_date == dates[25]


# ── Step 3: Agent Orchestration, Benchmark, Context Isolation, Stress Test & FastAPI Tests ──

def _make_mock_history(ticker: str, dates: list[str], closes: list[float], period: str = "1y"):
    from app.shared.schemas.stock import HistoricalDataResponse, OHLCVCandle, StockSummaryStats, ValidationReport

    candles = [
        OHLCVCandle(
            date=d,
            open=round(c * 0.995, 2),
            high=round(c * 1.01, 2),
            low=round(c * 0.99, 2),
            close=round(c, 2),
            volume=100000,
        )
        for d, c in zip(dates, closes)
    ]
    pct_chg = round(((closes[-1] - closes[0]) / closes[0]) * 100.0, 2) if closes and closes[0] else 0.0
    stats = StockSummaryStats(
        start_date=dates[0],
        end_date=dates[-1],
        highest_price=round(max(closes) * 1.01, 2),
        lowest_price=round(min(closes) * 0.99, 2),
        average_volume=100000.0,
        total_trading_days=len(candles),
        period_change_pct=pct_chg,
    )
    return HistoricalDataResponse(
        ticker=ticker,
        period=period,
        interval="1d",
        count=len(candles),
        data_source="yfinance",
        retrieved_at="2026-01-01T00:00:00Z",
        stats=stats,
        validation=ValidationReport(
            ticker=ticker,
            total_raw_records=len(candles),
            cleaned_records=len(candles),
            validation_status="PASSED",
        ),
        candles=candles,
    )


def _make_mock_overview(ticker: str, exchange: str = "NMS", currency: str = "USD"):
    from app.shared.schemas.stock import StockOverviewResponse

    return StockOverviewResponse(
        ticker=ticker,
        company_name=f"{ticker} Corp",
        exchange=exchange,
        currency=currency,
        sector="Technology",
        industry="Software",
        retrieved_at="2026-01-01T00:00:00Z",
    )


def test_agent_benchmark_selection_and_override():
    from app.agents.risk_analysis.agent import RiskAnalysisAgent

    agent = RiskAnalysisAgent()
    b_in, _ = agent.select_benchmark("INFY.NS", _make_mock_overview("INFY.NS", "NSI", "INR"))
    b_bo, _ = agent.select_benchmark("TCS.BO", _make_mock_overview("TCS.BO", "BSE", "INR"))
    b_us, _ = agent.select_benchmark("AAPL", _make_mock_overview("AAPL", "NMS", "USD"))
    b_ov, reason_ov = agent.select_benchmark("INFY.NS", _make_mock_overview("INFY.NS", "NSI", "INR"), "SPY")

    assert b_in == "^NSEI"
    assert b_bo == "^NSEI"
    assert b_us == "^GSPC"
    assert b_ov == "SPY"
    assert "Explicit" in reason_ov


def test_agent_orchestration_date_alignment_missing_benchmark_and_context_failure():
    from types import SimpleNamespace
    from unittest.mock import patch
    from app.core.cache import market_cache
    from app.agents.risk_analysis.agent import RiskAnalysisAgent

    market_cache.clear()
    agent = RiskAnalysisAgent()

    dates_all = _bday_dates(65)
    # Remove 2 dates differently in stock vs benchmark to verify strict inner alignment
    stock_dates = [d for i, d in enumerate(dates_all) if i not in (10, 20)]
    bench_dates = [d for i, d in enumerate(dates_all) if i not in (15, 25)]

    rng = np.random.default_rng(101)
    s_closes = _prices_from_simple_returns(rng.normal(0.001, 0.016, len(stock_dates) - 1).tolist(), 100.0)
    b_closes = _prices_from_simple_returns(rng.normal(0.0005, 0.011, len(bench_dates) - 1).tolist(), 200.0)

    stock_hist = _make_mock_history("AAPL", stock_dates, s_closes)
    bench_hist = _make_mock_history("^GSPC", bench_dates, b_closes)
    overview = _make_mock_overview("AAPL", "NMS", "USD")

    # Case 1: Benchmark works, optional Fundamental/News context raise exceptions (failure isolation!)
    with (
        patch("app.agents.risk_analysis.agent.get_historical_ohlcv", return_value=stock_hist),
        patch("app.agents.risk_analysis.agent.get_company_overview", return_value=overview),
        patch.object(agent, "_fetch_benchmark_history", return_value=(bench_hist, None)),
        patch("app.agents.fundamental_analysis.agent.run_fundamental_analysis", side_effect=RuntimeError("fund down")),
        patch("app.agents.news_sentiment.agent.NewsSentimentAgent.classify_news_sentiment", side_effect=RuntimeError("news down")),
    ):
        res = agent.analyze_risk("AAPL", period="1y", confidence=95, include_context=True)

    assert res.ticker == "AAPL"
    assert res.benchmark_ticker == "^GSPC"
    assert res.metrics.beta_and_correlation.status == MetricStatus.AVAILABLE
    assert res.metrics.beta_and_correlation.aligned_return_observations < len(stock_dates) - 1
    assert res.score.overall_risk_score is not None
    assert res.cross_module_context.fundamental_analysis.status == "degraded"
    assert res.cross_module_context.news_and_sentiment.status == "degraded"
    assert len(res.cross_module_context.degraded_warnings) >= 2
    assert res.cross_module_context.ml_forecast_context.excluded_from_historical_risk is True

    # Case 2: Missing benchmark -> stock analysis still succeeds cleanly with unavailable Beta
    market_cache.clear()
    with (
        patch("app.agents.risk_analysis.agent.get_historical_ohlcv", return_value=stock_hist),
        patch("app.agents.risk_analysis.agent.get_company_overview", return_value=overview),
        patch.object(agent, "_fetch_benchmark_history", return_value=(None, "Benchmark missing.")),
    ):
        res_no_bench = agent.analyze_risk("AAPL", period="1y", include_context=False)

    assert res_no_bench.metrics.volatility.status == MetricStatus.AVAILABLE
    assert res_no_bench.metrics.beta_and_correlation.status == MetricStatus.UNAVAILABLE
    assert res_no_bench.metrics.beta_and_correlation.beta is None
    assert res_no_bench.cross_module_context.fundamental_analysis.status == "skipped"
    assert res_no_bench.score.overall_risk_score is not None
    assert "Benchmark missing." in res_no_bench.warnings

    # Verify Fundamental & News integration happy path with SimpleNamespace mock
    market_cache.clear()
    mock_fund = SimpleNamespace(
        debt_and_stability=SimpleNamespace(
            debt_to_equity=SimpleNamespace(value=0.4),
            current_ratio=SimpleNamespace(value=2.1),
            interest_coverage=SimpleNamespace(value=9.0),
            stability_rating="Strong",
        ),
        data_integrity_audit=SimpleNamespace(data_quality_score=95.0),
    )
    mock_sent = SimpleNamespace(positive_count=5, negative_count=1, neutral_count=2)
    mock_devs = SimpleNamespace(total_developments=2)
    mock_conf = SimpleNamespace(conflicts_count=0, uncertainties_count=0)
    with (
        patch("app.agents.risk_analysis.agent.get_historical_ohlcv", return_value=stock_hist),
        patch("app.agents.risk_analysis.agent.get_company_overview", return_value=overview),
        patch("app.shared.services.stock_data_service.get_financial_statements", return_value=None),
        patch.object(agent, "_fetch_benchmark_history", return_value=(bench_hist, None)),
        patch("app.agents.fundamental_analysis.agent.run_fundamental_analysis", return_value=mock_fund),
        patch("app.agents.technical_analysis.agent.TechnicalAnalysisAgent.identify_technical_conditions", return_value=SimpleNamespace(detected_count=2, total_conditions=20, conditions=[])),
        patch("app.agents.technical_analysis.agent.TechnicalAnalysisAgent.predict_ml_task", return_value={"task_name": "Volatility", "prediction": "Moderate", "status": "trained_and_evaluated"}),
        patch("app.agents.news_sentiment.agent.NewsSentimentAgent.classify_news_sentiment", return_value=mock_sent),
        patch("app.agents.news_sentiment.agent.NewsSentimentAgent.identify_financial_developments", return_value=mock_devs),
        patch("app.agents.news_sentiment.agent.NewsSentimentAgent.analyze_conflicts_and_uncertainty", return_value=mock_conf),
    ):
        res_full = agent.analyze_risk("AAPL", period="1y", include_context=True)

    assert res_full.score.coverage_pct == 100.0
    assert res_full.cross_module_context.fundamental_analysis.status == "available"
    assert res_full.cross_module_context.ml_forecast_context.status == "available"
    assert res_full.cross_module_context.news_and_sentiment.status == "available"


def test_agent_cache_key_separation_and_stress_test():
    from unittest.mock import patch
    from app.core.cache import market_cache
    from app.agents.risk_analysis.agent import RiskAnalysisAgent

    market_cache.clear()
    agent = RiskAnalysisAgent()
    dates = _bday_dates(55)
    rng = np.random.default_rng(77)
    b_rets = rng.normal(0.0002, 0.01, 54).tolist()
    s_rets = [1.5 * r for r in b_rets]
    s_hist = _make_mock_history("MSFT", dates, _prices_from_simple_returns(s_rets, 100.0))
    b_hist = _make_mock_history("^GSPC", dates, _prices_from_simple_returns(b_rets, 100.0))
    overview = _make_mock_overview("MSFT", "NMS", "USD")

    with (
        patch("app.agents.risk_analysis.agent.get_historical_ohlcv", return_value=s_hist),
        patch("app.agents.risk_analysis.agent.get_company_overview", return_value=overview),
        patch.object(agent, "_fetch_benchmark_history", return_value=(b_hist, None)),
    ):
        r_95 = agent.analyze_risk("MSFT", period="1y", confidence=95, risk_free_rate=0.04, include_context=False)
        r_99 = agent.analyze_risk("MSFT", period="1y", confidence=99, risk_free_rate=0.07, include_context=False)
        stress = agent.run_stress_test("MSFT", period="1y")

    assert r_95.primary_confidence_level == 95
    assert r_99.primary_confidence_level == 99
    assert r_95.risk_free_rate_annual_pct == 4.0
    assert r_99.risk_free_rate_annual_pct == 7.0
    assert r_95.metrics.risk_adjusted.sharpe_ratio != r_99.metrics.risk_adjusted.sharpe_ratio

    # Stress test exact linear Beta shock estimates (Beta == 1.5)
    assert stress.beta == pytest.approx(1.5, abs=1e-2)
    assert len(stress.scenarios) == 3
    shocks = {sc.market_shock_pct: sc.estimated_stock_impact_pct for sc in stress.scenarios}
    assert shocks[-5.0] == pytest.approx(-7.5, abs=0.2)
    assert shocks[-10.0] == pytest.approx(-15.0, abs=0.4)
    assert shocks[-20.0] == pytest.approx(-30.0, abs=0.8)

    # Stress test when benchmark/Beta unavailable -> UNAVAILABLE scenarios (no invented impact)
    market_cache.clear()
    with (
        patch("app.agents.risk_analysis.agent.get_historical_ohlcv", return_value=s_hist),
        patch("app.agents.risk_analysis.agent.get_company_overview", return_value=overview),
        patch.object(agent, "_fetch_benchmark_history", return_value=(None, "Benchmark down")),
    ):
        stress_unavail = agent.run_stress_test("MSFT", period="1y")
    assert stress_unavail.beta is None
    assert all(sc.status == MetricStatus.UNAVAILABLE and sc.estimated_stock_impact_pct is None for sc in stress_unavail.scenarios)


def test_api_risk_endpoints_auth_validation_and_provider_errors(client):
    from unittest.mock import patch
    from fastapi import HTTPException
    from app.core.cache import market_cache

    market_cache.clear()

    # 1. Authentication required -> 401
    assert client.get("/api/risk/AAPL/analyze").status_code == 401
    assert client.get("/api/risk/AAPL/stress-test").status_code == 401

    client.post(
        "/api/auth/register",
        json={
            "full_name": "Risk API Tester",
            "email": "risk_api_tester@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    login_res = client.post(
        "/api/auth/login",
        json={"email": "risk_api_tester@example.com", "password": "Password123!"},
    )
    assert login_res.status_code == 200

    # 2. Invalid input validation -> 400
    assert client.get("/api/risk/INVALID!$/analyze").status_code == 400
    assert client.get("/api/risk/AAPL/analyze?period=10y").status_code == 400
    assert client.get("/api/risk/AAPL/analyze?confidence=90").status_code == 400
    assert client.get("/api/risk/AAPL/analyze?benchmark=BAD!SYM").status_code == 400
    assert client.get("/api/risk/AAPL/analyze?risk_free_rate=0.9").status_code == 400
    assert client.get("/api/risk/AAPL/stress-test?period=bad").status_code == 400

    # 3. Provider failure -> 502 without leaking tracebacks
    with patch(
        "app.agents.risk_analysis.agent.get_historical_ohlcv",
        side_effect=HTTPException(status_code=502, detail="Upstream timeout"),
    ):
        err_res = client.get("/api/risk/AAPL/analyze?include_context=false")
        assert err_res.status_code == 502
        assert "Traceback" not in err_res.text

    # 4. Successful authenticated API responses for /analyze and /stress-test
    market_cache.clear()
    dates = _bday_dates(50)
    rng = np.random.default_rng(9)
    b_rets = rng.normal(0.0003, 0.01, 49).tolist()
    s_rets = [1.2 * r for r in b_rets]
    s_hist = _make_mock_history("AAPL", dates, _prices_from_simple_returns(s_rets, 150.0))
    b_hist = _make_mock_history("^GSPC", dates, _prices_from_simple_returns(b_rets, 400.0))
    ov = _make_mock_overview("AAPL", "NMS", "USD")

    with (
        patch("app.agents.risk_analysis.agent.get_historical_ohlcv", return_value=s_hist),
        patch("app.agents.risk_analysis.agent.get_company_overview", return_value=ov),
        patch("app.agents.risk_analysis.agent.RiskAnalysisAgent._fetch_benchmark_history", return_value=(b_hist, None)),
    ):
        ok_analyze = client.get("/api/risk/AAPL/analyze?period=1y&confidence=99&include_context=false")
        ok_stress = client.get("/api/risk/AAPL/stress-test?period=1y")

    assert ok_analyze.status_code == 200
    body_a = ok_analyze.json()
    assert body_a["ticker"] == "AAPL"
    assert body_a["benchmark_ticker"] == "^GSPC"
    assert body_a["primary_confidence_level"] == 99
    assert body_a["score"]["overall_risk_score"] is not None
    assert body_a["metrics"]["is_historical_only"] is True

    assert ok_stress.status_code == 200
    body_s = ok_stress.json()
    assert body_s["ticker"] == "AAPL"
    assert len(body_s["scenarios"]) == 3
    assert body_s["historical_extremes"]["max_drawdown_pct"] is not None
