"""
Module 6: Risk Analysis Agent — Step 1 Deterministic Financial Risk Metrics Engine.

Computes backward-looking historical risk metrics strictly from realized closing prices
using NumPy, Pandas, and Python's standard library statistics.NormalDist:
1. Daily & annualized historical volatility (log returns, ddof=1, 252 trading days)
2. Historical Value at Risk (VaR) at 95% & 99%
3. Parametric (Gaussian) VaR at 95% & 99%
4. Conditional Value at Risk (CVaR / Expected Shortfall) at 95% & 99%
5. Maximum Drawdown, peak/trough dates, and recovery telemetry
6. Beta vs. aligned market benchmark (inner-joined by trading date)
7. Annualized Sharpe ratio
8. Annualized Sortino ratio
9. Pearson correlation & rolling correlation vs. aligned market benchmark
10. Downside deviation, downside capture ratio, and worst 1-day / 5-day losses

Never fabricates missing values or bridges invalid trading-day gaps into fake returns.
"""

import math
from statistics import NormalDist
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from app.agents.risk_analysis.schemas import (
    BetaCorrelationMetrics,
    DownsideRiskMetrics,
    DrawdownMetrics,
    DrawdownPoint,
    MetricStatus,
    QuantitativeRiskMetricsBundle,
    RiskAdjustedReturnMetrics,
    RollingMetricPoint,
    SeriesHygieneReport,
    VaRAndCVaRMetrics,
    VaRHorizonEstimate,
    VolatilityMetrics,
)

TRADING_DAYS_PER_YEAR: int = 252
MIN_RETURN_OBSERVATIONS: int = 30
MIN_TAIL_RELIABLE_OBSERVATIONS: int = 100
DEFAULT_ROLLING_VOL_WINDOW: int = 20
DEFAULT_ROLLING_CORR_WINDOW: int = 30
MIN_DOWNSIDE_CAPTURE_BENCHMARK_DAYS: int = 5
_STANDARD_NORMAL = NormalDist(mu=0.0, sigma=1.0)


def _is_valid_positive_number(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f) or f <= 0.0:
        return None
    return f


def _extract_prices_and_dates(
    prices_or_candles: Sequence[Any],
    dates: Optional[Sequence[Any]] = None,
) -> Tuple[List[Any], List[Any]]:
    items = list(prices_or_candles) if prices_or_candles is not None else []
    if not items:
        return [], []

    first = items[0]
    if hasattr(first, "close") or (isinstance(first, dict) and "close" in first):
        raw_prices = [
            item.close if hasattr(item, "close") else item.get("close")
            for item in items
        ]
        raw_dates = (
            list(dates)
            if dates is not None and len(dates) == len(items)
            else [
                item.date if hasattr(item, "date") else item.get("date", f"Idx-{i}")
                for i, item in enumerate(items)
            ]
        )
        return raw_prices, raw_dates

    raw_prices = items
    if dates is not None and len(dates) == len(items):
        raw_dates = list(dates)
    else:
        raw_dates = [f"Day-{i + 1:04d}" for i in range(len(items))]
    return raw_prices, raw_dates


def sanitize_and_build_returns(
    prices_or_candles: Sequence[Any],
    dates: Optional[Sequence[Any]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, SeriesHygieneReport]:
    """
    Sanitizes prices, deduplicates dates, sorts chronologically, and builds unbridged
    daily simple & log return series without interpolating missing sessions.

    Returns:
        valid_prices_df: DataFrame indexed by slot with columns ['date', 'close']
        returns_df: DataFrame with columns ['date', 'simple_return', 'log_return', 'contiguous_5d_return']
        hygiene: SeriesHygieneReport
    """
    raw_prices, raw_dates = _extract_prices_and_dates(prices_or_candles, dates)
    total_raw = len(raw_prices)
    if total_raw == 0:
        return (
            pd.DataFrame(columns=["date", "close"]),
            pd.DataFrame(columns=["date", "simple_return", "log_return"]),
            SeriesHygieneReport(),
        )

    records = []
    invalid_removed = 0
    for idx, (raw_p, raw_d) in enumerate(zip(raw_prices, raw_dates)):
        date_str = str(raw_d).strip() if raw_d is not None else ""
        if not date_str or date_str.lower() in {"none", "nan", "nat"}:
            invalid_removed += 1
            continue
        parsed_ts = pd.to_datetime(date_str, errors="coerce")
        valid_p = _is_valid_positive_number(raw_p)
        records.append({
            "orig_order": idx,
            "date": date_str,
            "sort_ts": parsed_ts,
            "close": valid_p,  # None marks an invalid slot so neighboring days are not bridged
        })

    if not records:
        return (
            pd.DataFrame(columns=["date", "close"]),
            pd.DataFrame(columns=["date", "simple_return", "log_return"]),
            SeriesHygieneReport(
                raw_observations=total_raw,
                invalid_observations_removed=invalid_removed,
            ),
        )

    all_parseable = all(pd.notna(r["sort_ts"]) for r in records)
    is_already_sorted = True
    if all_parseable:
        timestamps = [r["sort_ts"] for r in records]
        is_already_sorted = timestamps == sorted(timestamps)
        records.sort(key=lambda r: (r["sort_ts"], r["orig_order"]))

    # Deduplicate by date string keeping the latest valid observation (or latest record)
    deduped = []
    seen_dates: dict[str, int] = {}
    duplicates_removed = 0
    for r in records:
        key = r["date"]
        if key in seen_dates:
            duplicates_removed += 1
            prev_idx = seen_dates[key]
            # Prefer valid observation if duplicate contains one valid and one invalid
            if r["close"] is not None or deduped[prev_idx]["close"] is None:
                deduped[prev_idx] = r
        else:
            seen_dates[key] = len(deduped)
            deduped.append(r)

    valid_price_rows = []
    return_rows = []
    unbridged_breaks = 0
    segment_id = 0

    for i, r in enumerate(deduped):
        if r["close"] is None:
            invalid_removed += 1
            segment_id += 1
            continue
        valid_price_rows.append({"date": r["date"], "close": float(r["close"])})

        if i > 0:
            prev = deduped[i - 1]
            if prev["close"] is None:
                unbridged_breaks += 1
            else:
                p_prev = float(prev["close"])
                p_curr = float(r["close"])
                simple_r = (p_curr - p_prev) / p_prev
                log_r = math.log(p_curr / p_prev)
                if math.isfinite(simple_r) and math.isfinite(log_r):
                    return_rows.append({
                        "date": r["date"],
                        "simple_return": simple_r,
                        "log_return": log_r,
                        "segment_id": segment_id,
                    })

    valid_prices_df = pd.DataFrame(valid_price_rows, columns=["date", "close"])
    returns_df = pd.DataFrame(return_rows, columns=["date", "simple_return", "log_return", "segment_id"])

    hygiene = SeriesHygieneReport(
        raw_observations=total_raw,
        valid_price_observations=len(valid_prices_df),
        valid_return_observations=len(returns_df),
        invalid_observations_removed=invalid_removed,
        duplicate_dates_removed=duplicates_removed,
        unbridged_return_breaks=unbridged_breaks,
        chronologically_sorted=True if not all_parseable else is_already_sorted,
        start_date=valid_prices_df["date"].iloc[0] if len(valid_prices_df) > 0 else None,
        end_date=valid_prices_df["date"].iloc[-1] if len(valid_prices_df) > 0 else None,
    )
    return valid_prices_df, returns_df, hygiene


def calculate_historical_volatility_metrics(
    returns_df: pd.DataFrame,
    rolling_window: int = DEFAULT_ROLLING_VOL_WINDOW,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> VolatilityMetrics:
    n = len(returns_df)
    assumptions = [
        f"Uses {TRADING_DAYS_PER_YEAR} trading days per year.",
        "Computed from daily logarithmic returns ln(P_t / P_{t-1}) with sample standard deviation (ddof=1).",
    ]
    limitations = [
        "Backward-looking realized metric; does not weight recent shocks more heavily or predict future volatility."
    ]
    if n < min_observations or n < 2:
        return VolatilityMetrics(
            status=MetricStatus.INSUFFICIENT_DATA,
            rolling_window_days=rolling_window,
            observations_used=n,
            assumptions=assumptions,
            limitations=limitations,
            status_reason=f"Requires at least {max(min_observations, 2)} valid return observations; received {n}.",
        )

    log_ret = returns_df["log_return"].to_numpy(dtype=float)
    daily_std = float(np.std(log_ret, ddof=1))
    ann_std = daily_std * math.sqrt(TRADING_DAYS_PER_YEAR)

    rolling_series: List[RollingMetricPoint] = []
    if n >= rolling_window and rolling_window >= 2:
        roll_s = returns_df["log_return"].rolling(window=rolling_window, min_periods=rolling_window).std(ddof=1)
        for d, val in zip(returns_df["date"], roll_s):
            ann_val = round(float(val) * math.sqrt(TRADING_DAYS_PER_YEAR) * 100.0, 4) if pd.notna(val) else None
            rolling_series.append(RollingMetricPoint(date=str(d), value=ann_val))

    latest_rolling = next((pt.value for pt in reversed(rolling_series) if pt.value is not None), None)

    return VolatilityMetrics(
        status=MetricStatus.AVAILABLE,
        daily_volatility_pct=round(daily_std * 100.0, 4),
        annualized_volatility_pct=round(ann_std * 100.0, 4),
        rolling_window_days=rolling_window,
        latest_rolling_annualized_pct=latest_rolling,
        rolling_series=rolling_series,
        observations_used=n,
        assumptions=assumptions,
        limitations=limitations,
    )


def _compute_var_estimate(
    simple_returns: np.ndarray,
    mean_r: float,
    std_r: float,
    confidence: float,
) -> VaRHorizonEstimate:
    n = len(simple_returns)
    tail_alpha = 1.0 - confidence
    q_ret = float(np.quantile(simple_returns, tail_alpha, method="linear"))
    hist_var_pct = round(-q_ret * 100.0, 4)

    z = _STANDARD_NORMAL.inv_cdf(confidence)
    param_ret = mean_r - z * std_r
    param_var_pct = round(-param_ret * 100.0, 4)

    tail_mask = simple_returns <= q_ret
    tail_returns = simple_returns[tail_mask]
    tail_count = int(len(tail_returns))
    cvar_pct = round(-float(np.mean(tail_returns)) * 100.0, 4) if tail_count > 0 else hist_var_pct

    warning = None
    if confidence >= 0.99 and n < MIN_TAIL_RELIABLE_OBSERVATIONS:
        warning = (
            f"Historical 99% VaR and CVaR tail estimates rely on only {tail_count} tail observation(s) "
            f"from {n} total days (< {MIN_TAIL_RELIABLE_OBSERVATIONS}); extreme tail severity may be understated or unstable."
        )
    elif tail_count < 3:
        warning = f"Tail average relies on only {tail_count} observation(s); CVaR estimate has high sampling variance."

    return VaRHorizonEstimate(
        confidence_level=confidence,
        horizon_days=1,
        historical_var_pct=hist_var_pct,
        parametric_var_pct=param_var_pct,
        cvar_expected_shortfall_pct=cvar_pct,
        tail_observations_count=tail_count,
        tail_reliability_warning=warning,
    )


def calculate_var_and_cvar_metrics(
    returns_df: pd.DataFrame,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> VaRAndCVaRMetrics:
    n = len(returns_df)
    assumptions = [
        "1-day holding period VaR and CVaR computed from daily simple returns (positive percentage = expected loss magnitude).",
        "Historical VaR uses linear quantile interpolation (numpy.quantile); CVaR averages returns <= historical VaR threshold.",
        "Parametric VaR assumes i.i.d. normally distributed daily returns using statistics.NormalDist quantiles and sample std (ddof=1).",
    ]
    limitations = [
        "Parametric Gaussian VaR can underestimate fat tails and skewness present in equity returns.",
        "Historical VaR/CVaR strictly reflects the selected sample period and cannot foresee unprecedented tail shocks.",
    ]

    if n < min_observations or n < 2:
        return VaRAndCVaRMetrics(
            status=MetricStatus.INSUFFICIENT_DATA,
            observations_used=n,
            assumptions=assumptions,
            limitations=limitations,
            status_reason=f"Requires at least {max(min_observations, 2)} valid return observations for VaR/CVaR; received {n}.",
        )

    simple_ret = returns_df["simple_return"].to_numpy(dtype=float)
    mean_r = float(np.mean(simple_ret))
    std_r = float(np.std(simple_ret, ddof=1))

    est_95 = _compute_var_estimate(simple_ret, mean_r, std_r, 0.95)
    est_99 = _compute_var_estimate(simple_ret, mean_r, std_r, 0.99)

    warnings = [w for w in (est_95.tail_reliability_warning, est_99.tail_reliability_warning) if w]

    return VaRAndCVaRMetrics(
        status=MetricStatus.AVAILABLE,
        horizon="1-day",
        daily_mean_return_pct=round(mean_r * 100.0, 4),
        daily_return_std_pct=round(std_r * 100.0, 4),
        observations_used=n,
        var_95=est_95,
        var_99=est_99,
        reliability_warnings=warnings,
        assumptions=assumptions,
        limitations=limitations,
    )


def calculate_maximum_drawdown_metrics(
    valid_prices_df: pd.DataFrame,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> DrawdownMetrics:
    n_prices = len(valid_prices_df)
    assumptions = [
        "Computed sequentially on chronologically ordered closing prices: DD_t = (P_t - running_max(P)) / running_max(P).",
        "Recovery is recorded on the first trading session where closing price reaches or exceeds the prior peak price.",
    ]
    limitations = [
        "Based on daily closing prices rather than intraday high/low wicks, and bounded by the selected lookback window."
    ]
    # min_observations refers to return observations, requiring >= min_observations + 1 prices
    required_prices = max(2, min_observations + 1) if min_observations >= 2 else 2
    if n_prices < required_prices:
        return DrawdownMetrics(
            status=MetricStatus.INSUFFICIENT_DATA,
            observations_used=n_prices,
            assumptions=assumptions,
            limitations=limitations,
            status_reason=f"Requires at least {required_prices} valid closing prices; received {n_prices}.",
        )

    closes = valid_prices_df["close"].to_numpy(dtype=float)
    dates = valid_prices_df["date"].astype(str).tolist()

    running_peaks = np.maximum.accumulate(closes)
    drawdowns = (closes - running_peaks) / running_peaks

    trough_idx = int(np.argmin(drawdowns))
    trough_price = float(closes[trough_idx])
    trough_date = dates[trough_idx]

    peak_slice = closes[: trough_idx + 1]
    peak_idx = int(np.argmax(peak_slice))
    peak_price = float(closes[peak_idx])
    peak_date = dates[peak_idx]

    max_dd_pct = round(float(drawdowns[trough_idx]) * 100.0, 4)
    current_dd_pct = round(float(drawdowns[-1]) * 100.0, 4)

    # Recovery tracking after the maximum drawdown trough
    recovered = False
    recovery_date: Optional[str] = None
    recovery_days: Optional[int] = None
    if max_dd_pct == 0.0:
        recovered = True
        recovery_date = trough_date
        recovery_days = 0
    else:
        for idx in range(trough_idx + 1, n_prices):
            if closes[idx] >= peak_price:
                recovered = True
                recovery_date = dates[idx]
                recovery_days = idx - trough_idx
                break

    underwater = [
        DrawdownPoint(
            date=dates[i],
            close=round(float(closes[i]), 4),
            peak_close=round(float(running_peaks[i]), 4),
            drawdown_pct=round(float(drawdowns[i]) * 100.0, 4),
        )
        for i in range(n_prices)
    ]

    return DrawdownMetrics(
        status=MetricStatus.AVAILABLE,
        max_drawdown_pct=max_dd_pct,
        max_drawdown_magnitude_pct=round(abs(max_dd_pct), 4),
        current_drawdown_pct=current_dd_pct,
        peak_date=peak_date,
        peak_price=round(peak_price, 4),
        trough_date=trough_date,
        trough_price=round(trough_price, 4),
        recovered=recovered,
        recovery_date=recovery_date,
        drawdown_duration_days=trough_idx - peak_idx,
        recovery_duration_days=recovery_days,
        observations_used=n_prices,
        underwater_series=underwater,
        assumptions=assumptions,
        limitations=limitations,
    )


def calculate_beta_and_correlation_metrics(
    stock_returns_df: pd.DataFrame,
    benchmark_returns_df: Optional[pd.DataFrame],
    benchmark_ticker: Optional[str] = None,
    rolling_window: int = DEFAULT_ROLLING_CORR_WINDOW,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> BetaCorrelationMetrics:
    assumptions = [
        "Stock and benchmark daily simple returns are inner-joined strictly on matching trading dates.",
        "Beta = Cov(r_stock, r_benchmark) / Var(r_benchmark) using sample covariance/variance (ddof=1).",
        f"Rolling correlation and rolling beta use a {rolling_window}-session sliding window over aligned dates.",
    ]
    limitations = [
        "Measures linear sensitivity only; market crashes can produce non-linear tail correlation spikes.",
        "Differing exchange holiday calendars reduce the aligned sample intersection.",
    ]

    if benchmark_returns_df is None or benchmark_returns_df.empty or stock_returns_df.empty:
        return BetaCorrelationMetrics(
            status=MetricStatus.UNAVAILABLE if benchmark_returns_df is None else MetricStatus.INSUFFICIENT_DATA,
            benchmark_ticker=benchmark_ticker,
            aligned_return_observations=0,
            rolling_window_days=rolling_window,
            assumptions=assumptions,
            limitations=limitations,
            status_reason="Benchmark return series unavailable or empty; cannot align dates.",
        )

    merged = pd.merge(
        stock_returns_df[["date", "simple_return"]].rename(columns={"simple_return": "r_stock"}),
        benchmark_returns_df[["date", "simple_return"]].rename(columns={"simple_return": "r_bench"}),
        on="date",
        how="inner",
    )
    n_aligned = len(merged)

    if n_aligned < min_observations or n_aligned < 2:
        return BetaCorrelationMetrics(
            status=MetricStatus.INSUFFICIENT_DATA,
            benchmark_ticker=benchmark_ticker,
            aligned_return_observations=n_aligned,
            rolling_window_days=rolling_window,
            assumptions=assumptions,
            limitations=limitations,
            status_reason=(
                f"Requires at least {max(min_observations, 2)} overlapping trading days with benchmark "
                f"'{benchmark_ticker or 'UNKNOWN'}'; found {n_aligned}."
            ),
        )

    r_s = merged["r_stock"].to_numpy(dtype=float)
    r_m = merged["r_bench"].to_numpy(dtype=float)

    std_s = float(np.std(r_s, ddof=1))
    std_m = float(np.std(r_m, ddof=1))

    if std_m <= 1e-12:
        return BetaCorrelationMetrics(
            status=MetricStatus.UNAVAILABLE,
            benchmark_ticker=benchmark_ticker,
            aligned_return_observations=n_aligned,
            rolling_window_days=rolling_window,
            assumptions=assumptions,
            limitations=limitations,
            status_reason="Benchmark variance is zero over the aligned window; Beta and correlation are undefined.",
        )

    cov_sm = float(np.cov(r_s, r_m, ddof=1)[0, 1])
    var_m = std_m * std_m
    beta_val = round(cov_sm / var_m, 4)

    if std_s <= 1e-12:
        return BetaCorrelationMetrics(
            status=MetricStatus.AVAILABLE,
            benchmark_ticker=benchmark_ticker,
            aligned_return_observations=n_aligned,
            beta=beta_val,
            pearson_correlation=None,
            r_squared=None,
            rolling_window_days=rolling_window,
            assumptions=assumptions,
            limitations=limitations,
            status_reason="Stock return variance is zero; Pearson correlation is undefined while Beta equals 0.",
        )

    corr_raw = max(-1.0, min(1.0, cov_sm / (std_s * std_m)))
    corr_val = round(corr_raw, 4)
    r_sq = round(corr_raw * corr_raw, 4)

    rolling_corr_series: List[RollingMetricPoint] = []
    rolling_beta_series: List[RollingMetricPoint] = []
    if n_aligned >= rolling_window and rolling_window >= 2:
        dates_aligned = merged["date"].astype(str).tolist()
        for idx in range(n_aligned):
            if idx + 1 < rolling_window:
                rolling_corr_series.append(RollingMetricPoint(date=dates_aligned[idx], value=None))
                rolling_beta_series.append(RollingMetricPoint(date=dates_aligned[idx], value=None))
                continue
            win_s = r_s[idx - rolling_window + 1 : idx + 1]
            win_m = r_m[idx - rolling_window + 1 : idx + 1]
            w_std_s = float(np.std(win_s, ddof=1))
            w_std_m = float(np.std(win_m, ddof=1))
            if w_std_m <= 1e-12:
                rolling_beta_series.append(RollingMetricPoint(date=dates_aligned[idx], value=None))
                rolling_corr_series.append(RollingMetricPoint(date=dates_aligned[idx], value=None))
                continue
            w_cov = float(np.cov(win_s, win_m, ddof=1)[0, 1])
            rolling_beta_series.append(
                RollingMetricPoint(date=dates_aligned[idx], value=round(w_cov / (w_std_m * w_std_m), 4))
            )
            if w_std_s <= 1e-12:
                rolling_corr_series.append(RollingMetricPoint(date=dates_aligned[idx], value=None))
            else:
                w_corr = max(-1.0, min(1.0, w_cov / (w_std_s * w_std_m)))
                rolling_corr_series.append(RollingMetricPoint(date=dates_aligned[idx], value=round(w_corr, 4)))

    latest_roll_corr = next((p.value for p in reversed(rolling_corr_series) if p.value is not None), None)
    latest_roll_beta = next((p.value for p in reversed(rolling_beta_series) if p.value is not None), None)

    return BetaCorrelationMetrics(
        status=MetricStatus.AVAILABLE,
        benchmark_ticker=benchmark_ticker,
        aligned_return_observations=n_aligned,
        beta=beta_val,
        pearson_correlation=corr_val,
        r_squared=r_sq,
        rolling_window_days=rolling_window,
        latest_rolling_correlation=latest_roll_corr,
        latest_rolling_beta=latest_roll_beta,
        rolling_correlation_series=rolling_corr_series,
        rolling_beta_series=rolling_beta_series,
        assumptions=assumptions,
        limitations=limitations,
    )


def calculate_risk_adjusted_metrics(
    returns_df: pd.DataFrame,
    risk_free_rate_annual: float = 0.04,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> RiskAdjustedReturnMetrics:
    n = len(returns_df)
    rf = max(0.0, float(risk_free_rate_annual))
    rf_pct = round(rf * 100.0, 4)

    assumptions = [
        f"Annualized using {TRADING_DAYS_PER_YEAR} trading days/year; annualized return = mean(r_daily) * 252.",
        f"Assumed annualized risk-free rate (and Sortino MAR): {rf_pct:.2f}% ({rf / TRADING_DAYS_PER_YEAR * 100:.4f}% daily).",
        "Sharpe uses sample total volatility (ddof=1); Sortino uses full-sample downside deviation below daily MAR.",
    ]
    limitations = [
        "Sharpe penalizes upside volatility identically to downside losses.",
        "Annualized returns projected from short windows can amplify temporary momentum into negative or inflated ratios.",
    ]

    if n < min_observations or n < 2:
        msg = f"Requires at least {max(min_observations, 2)} valid return observations; received {n}."
        return RiskAdjustedReturnMetrics(
            sharpe_status=MetricStatus.INSUFFICIENT_DATA,
            sortino_status=MetricStatus.INSUFFICIENT_DATA,
            risk_free_rate_annual_pct=rf_pct,
            observations_used=n,
            assumptions=assumptions,
            limitations=limitations,
            sharpe_status_reason=msg,
            sortino_status_reason=msg,
        )

    simple_ret = returns_df["simple_return"].to_numpy(dtype=float)
    mean_daily = float(np.mean(simple_ret))
    ann_return = mean_daily * TRADING_DAYS_PER_YEAR

    daily_std = float(np.std(simple_ret, ddof=1))
    ann_vol = daily_std * math.sqrt(TRADING_DAYS_PER_YEAR)

    mar_daily = rf / float(TRADING_DAYS_PER_YEAR)
    shortfall = np.minimum(0.0, simple_ret - mar_daily)
    downside_days = int(np.sum(simple_ret < mar_daily))
    downside_dev_daily = math.sqrt(float(np.mean(shortfall * shortfall)))
    ann_downside_dev = downside_dev_daily * math.sqrt(TRADING_DAYS_PER_YEAR)

    if ann_vol <= 1e-12:
        sharpe_status = MetricStatus.UNAVAILABLE
        sharpe_val = None
        sharpe_reason = "Sharpe ratio is undefined when annualized return volatility is zero."
    else:
        sharpe_status = MetricStatus.AVAILABLE
        sharpe_val = round((ann_return - rf) / ann_vol, 4)
        sharpe_reason = None

    if downside_days == 0 or ann_downside_dev <= 1e-12:
        sortino_status = MetricStatus.UNAVAILABLE
        sortino_val = None
        sortino_reason = "Sortino ratio is undefined because zero returns fell below the daily MAR target (zero downside deviation)."
    else:
        sortino_status = MetricStatus.AVAILABLE
        sortino_val = round((ann_return - rf) / ann_downside_dev, 4)
        sortino_reason = None

    return RiskAdjustedReturnMetrics(
        sharpe_status=sharpe_status,
        sortino_status=sortino_status,
        daily_mean_return_pct=round(mean_daily * 100.0, 4),
        annualized_return_pct=round(ann_return * 100.0, 4),
        annualized_volatility_pct=round(ann_vol * 100.0, 4),
        annualized_downside_deviation_pct=round(ann_downside_dev * 100.0, 4),
        risk_free_rate_annual_pct=rf_pct,
        sharpe_ratio=sharpe_val,
        sortino_ratio=sortino_val,
        downside_observations_count=downside_days,
        observations_used=n,
        assumptions=assumptions,
        limitations=limitations,
        sharpe_status_reason=sharpe_reason,
        sortino_status_reason=sortino_reason,
    )


def calculate_downside_risk_metrics(
    returns_df: pd.DataFrame,
    valid_prices_df: pd.DataFrame,
    benchmark_returns_df: Optional[pd.DataFrame] = None,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> DownsideRiskMetrics:
    n = len(returns_df)
    assumptions = [
        "Downside deviation measures root-mean-square magnitude of negative daily returns relative to 0%.",
        "Downside capture compares average stock return against average benchmark return on dates where benchmark return < 0%.",
        "Worst 5-day loss uses sequential 5-day cumulative close ratios across valid prices.",
    ]
    limitations = [
        "Downside capture ratio is reliable only when the benchmark exhibits sufficient negative trading sessions (>= 5)."
    ]

    if n < min_observations or n < 2:
        return DownsideRiskMetrics(
            status=MetricStatus.INSUFFICIENT_DATA,
            observations_used=n,
            assumptions=assumptions,
            limitations=limitations,
            status_reason=f"Requires at least {max(min_observations, 2)} valid return observations; received {n}.",
        )

    simple_ret = returns_df["simple_return"].to_numpy(dtype=float)
    dates = returns_df["date"].astype(str).tolist()

    neg_mask = simple_ret < 0.0
    neg_count = int(np.sum(neg_mask))
    neg_ratio_pct = round((neg_count / float(n)) * 100.0, 2)

    shortfall_zero = np.minimum(0.0, simple_ret)
    daily_down_dev = math.sqrt(float(np.mean(shortfall_zero * shortfall_zero)))
    ann_down_dev = daily_down_dev * math.sqrt(TRADING_DAYS_PER_YEAR)

    worst_idx = int(np.argmin(simple_ret))
    worst_1d_pct = round(float(simple_ret[worst_idx]) * 100.0, 4)
    worst_1d_date = dates[worst_idx]

    worst_5d_pct: Optional[float] = None
    worst_5d_date: Optional[str] = None
    if "segment_id" in returns_df.columns and n >= 5:
        seg_ids = returns_df["segment_id"].to_numpy()
        best_worst_5d = None
        best_worst_5d_date = None
        for idx in range(4, n):
            if seg_ids[idx] == seg_ids[idx - 4]:
                cum = float(np.prod(1.0 + simple_ret[idx - 4 : idx + 1]) - 1.0)
                if best_worst_5d is None or cum < best_worst_5d:
                    best_worst_5d = cum
                    best_worst_5d_date = dates[idx]
        if best_worst_5d is not None:
            worst_5d_pct = round(best_worst_5d * 100.0, 4)
            worst_5d_date = best_worst_5d_date
    elif len(valid_prices_df) >= 6:
        closes = valid_prices_df["close"].to_numpy(dtype=float)
        p_dates = valid_prices_df["date"].astype(str).tolist()
        five_day_rets = (closes[5:] - closes[:-5]) / closes[:-5]
        w5_idx = int(np.argmin(five_day_rets))
        worst_5d_pct = round(float(five_day_rets[w5_idx]) * 100.0, 4)
        worst_5d_date = p_dates[w5_idx + 5]

    dc_ratio: Optional[float] = None
    dc_status = MetricStatus.UNAVAILABLE
    dc_reason: Optional[str] = "Benchmark returns not provided."

    if benchmark_returns_df is not None and not benchmark_returns_df.empty:
        merged = pd.merge(
            returns_df[["date", "simple_return"]].rename(columns={"simple_return": "r_stock"}),
            benchmark_returns_df[["date", "simple_return"]].rename(columns={"simple_return": "r_bench"}),
            on="date",
            how="inner",
        )
        bench_down = merged[merged["r_bench"] < 0.0]
        if len(merged) < min_observations:
            dc_status = MetricStatus.INSUFFICIENT_DATA
            dc_reason = f"Fewer than {min_observations} overlapping return observations for downside capture ({len(merged)})."
        elif len(bench_down) < MIN_DOWNSIDE_CAPTURE_BENCHMARK_DAYS:
            dc_status = MetricStatus.INSUFFICIENT_DATA
            dc_reason = (
                f"Requires at least {MIN_DOWNSIDE_CAPTURE_BENCHMARK_DAYS} negative benchmark days; "
                f"found {len(bench_down)}."
            )
        else:
            mean_bench_down = float(bench_down["r_bench"].mean())
            if abs(mean_bench_down) <= 1e-12:
                dc_status = MetricStatus.UNAVAILABLE
                dc_reason = "Benchmark down-day mean return is near zero."
            else:
                mean_stock_down = float(bench_down["r_stock"].mean())
                dc_ratio = round((mean_stock_down / mean_bench_down) * 100.0, 2)
                dc_status = MetricStatus.AVAILABLE
                dc_reason = None

    return DownsideRiskMetrics(
        status=MetricStatus.AVAILABLE,
        daily_downside_deviation_pct=round(daily_down_dev * 100.0, 4),
        annualized_downside_deviation_pct=round(ann_down_dev * 100.0, 4),
        negative_return_days=neg_count,
        total_return_days=n,
        negative_day_ratio_pct=neg_ratio_pct,
        worst_1day_loss_pct=worst_1d_pct,
        worst_1day_date=worst_1d_date,
        worst_5day_loss_pct=worst_5d_pct,
        worst_5day_end_date=worst_5d_date,
        downside_capture_ratio_pct=dc_ratio,
        downside_capture_status=dc_status,
        downside_capture_reason=dc_reason,
        observations_used=n,
        assumptions=assumptions,
        limitations=limitations,
    )


def compute_quantitative_risk_metrics(
    ticker: str,
    stock_prices: Sequence[Any],
    stock_dates: Optional[Sequence[Any]] = None,
    benchmark_prices: Optional[Sequence[Any]] = None,
    benchmark_dates: Optional[Sequence[Any]] = None,
    benchmark_ticker: Optional[str] = None,
    risk_free_rate_annual: float = 0.04,
    min_observations: int = MIN_RETURN_OBSERVATIONS,
) -> QuantitativeRiskMetricsBundle:
    """
    Deterministic entrypoint computing all 10 Step-1 risk metrics cleanly.
    Enforces a minimum of 30 valid return observations by default.
    """
    clean_ticker = (ticker or "UNKNOWN").strip().upper()
    clean_bench = benchmark_ticker.strip().upper() if benchmark_ticker else None

    prices_df, returns_df, hygiene = sanitize_and_build_returns(stock_prices, stock_dates)

    bench_returns_df: Optional[pd.DataFrame] = None
    if benchmark_prices is not None and len(benchmark_prices) > 0:
        _, bench_returns_df, _ = sanitize_and_build_returns(benchmark_prices, benchmark_dates)

    return QuantitativeRiskMetricsBundle(
        ticker=clean_ticker,
        benchmark_ticker=clean_bench,
        minimum_required_observations=min_observations,
        hygiene=hygiene,
        volatility=calculate_historical_volatility_metrics(
            returns_df, min_observations=min_observations
        ),
        var_and_cvar=calculate_var_and_cvar_metrics(
            returns_df, min_observations=min_observations
        ),
        drawdown=calculate_maximum_drawdown_metrics(
            prices_df, min_observations=min_observations
        ),
        beta_and_correlation=calculate_beta_and_correlation_metrics(
            returns_df,
            bench_returns_df,
            benchmark_ticker=clean_bench,
            min_observations=min_observations,
        ),
        risk_adjusted=calculate_risk_adjusted_metrics(
            returns_df,
            risk_free_rate_annual=risk_free_rate_annual,
            min_observations=min_observations,
        ),
        downside_risk=calculate_downside_risk_metrics(
            returns_df,
            prices_df,
            benchmark_returns_df=bench_returns_df,
            min_observations=min_observations,
        ),
    )
