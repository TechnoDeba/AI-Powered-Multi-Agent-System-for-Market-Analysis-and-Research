"""
Module 6: Risk Analysis Agent — Step 2 Risk Scoring & Classification Tests.
"""

from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from app.agents.risk_analysis.metrics_engine import compute_quantitative_risk_metrics
from app.agents.risk_analysis.schemas import (
    MetricStatus,
    QualitativeRiskContext,
    RiskClassification,
)
from app.agents.risk_analysis.scoring_engine import (
    BASE_PILLAR_WEIGHTS,
    build_qualitative_context,
    classify_risk_score,
    piecewise_linear_score,
    score_risk_profile,
)


def _bday_dates(count: int, start: date = date(2025, 1, 1)) -> list[str]:
    out = []
    cur = start
    while len(out) < count:
        if cur.weekday() < 5:
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def _prices_from_returns(rets: list[float], p0: float = 100.0) -> list[float]:
    p = [p0]
    for r in rets:
        p.append(p[-1] * (1.0 + r))
    return p


def _sample_metrics(vol_scale: float = 0.015, drift: float = 0.0005, n: int = 80, seed: int = 42):
    rng = np.random.default_rng(seed)
    bench_rets = rng.normal(0.0003, 0.01, size=n).tolist()
    stock_rets = [drift + 1.1 * br + float(rng.normal(0.0, vol_scale)) for br in bench_rets]
    dates = _bday_dates(n + 1)
    return compute_quantitative_risk_metrics(
        ticker="TEST",
        stock_prices=_prices_from_returns(stock_rets, 100.0),
        stock_dates=dates,
        benchmark_prices=_prices_from_returns(bench_rets, 100.0),
        benchmark_dates=dates,
        benchmark_ticker="^GSPC",
        risk_free_rate_annual=0.04,
    )


def test_classification_exact_boundaries():
    assert classify_risk_score(0.0) == RiskClassification.VERY_LOW
    assert classify_risk_score(20.0) == RiskClassification.VERY_LOW
    assert classify_risk_score(20.01) == RiskClassification.LOW
    assert classify_risk_score(40.0) == RiskClassification.LOW
    assert classify_risk_score(40.01) == RiskClassification.MODERATE
    assert classify_risk_score(60.0) == RiskClassification.MODERATE
    assert classify_risk_score(60.01) == RiskClassification.HIGH
    assert classify_risk_score(80.0) == RiskClassification.HIGH
    assert classify_risk_score(80.01) == RiskClassification.VERY_HIGH
    assert classify_risk_score(100.0) == RiskClassification.VERY_HIGH
    # Clamping and invalid inputs
    assert classify_risk_score(-5.0) == RiskClassification.VERY_LOW
    assert classify_risk_score(150.0) == RiskClassification.VERY_HIGH
    assert classify_risk_score(None) == RiskClassification.UNAVAILABLE
    assert classify_risk_score(float("nan")) == RiskClassification.UNAVAILABLE


def test_all_six_pillars_available():
    metrics = _sample_metrics()
    ctx = QualitativeRiskContext(
        fundamental_available=True,
        debt_to_equity=0.45,
        current_ratio=1.8,
        interest_coverage=6.0,
        stability_rating="Strong",
        sentiment_available=True,
        positive_count=6,
        negative_count=2,
        neutral_count=2,
        conflicts_count=0,
    )

    res = score_risk_profile(metrics, qualitative_context=ctx)
    assert res.status == MetricStatus.AVAILABLE
    assert res.coverage_pct == 100.0
    assert res.reduced_coverage is False
    assert res.coverage_disclosure is None
    assert len(res.available_factors) == 6
    assert len(res.unavailable_factors) == 0
    assert 0.0 <= res.overall_risk_score <= 100.0
    assert res.risk_classification != RiskClassification.UNAVAILABLE
    assert sum(res.applied_weights.values()) == pytest.approx(1.0, abs=1e-4)
    for k, w in BASE_PILLAR_WEIGHTS.items():
        assert res.applied_weights[k] == pytest.approx(w, abs=1e-5)


def test_missing_optional_pillars_and_dynamic_weight_normalization():
    metrics = _sample_metrics()
    # Case 1: Omit Qualitative context (10% missing -> 90% coverage)
    res_no_qual = score_risk_profile(metrics, qualitative_context=None)
    assert res_no_qual.status == MetricStatus.AVAILABLE
    assert res_no_qual.coverage_pct == pytest.approx(90.0, abs=1e-2)
    assert res_no_qual.reduced_coverage is True
    assert "Fundamental & Qualitative Stress" in res_no_qual.unavailable_factors
    assert res_no_qual.applied_weights["fundamental_qualitative"] == 0.0
    assert res_no_qual.applied_weights["historical_volatility"] == pytest.approx(0.25 / 0.90, abs=1e-4)
    assert sum(res_no_qual.applied_weights.values()) == pytest.approx(1.0, abs=1e-4)
    qual_pillar = next(p for p in res_no_qual.pillars if p.pillar_id == "fundamental_qualitative")
    assert qual_pillar.raw_score is None
    assert qual_pillar.weighted_contribution is None

    # Case 2: Omit Benchmark (15%) AND Qualitative (10%) -> 75% coverage remaining
    dates = _bday_dates(81)
    rng = np.random.default_rng(5)
    rets = rng.normal(0.0005, 0.015, size=80).tolist()
    m_stock_only = compute_quantitative_risk_metrics(
        ticker="NOBENCH",
        stock_prices=_prices_from_returns(rets, 100.0),
        stock_dates=dates,
    )
    res_75 = score_risk_profile(m_stock_only, qualitative_context=None)
    assert res_75.status == MetricStatus.AVAILABLE
    assert res_75.coverage_pct == pytest.approx(75.0, abs=1e-2)
    assert res_75.applied_weights["market_sensitivity"] == 0.0
    assert res_75.applied_weights["fundamental_qualitative"] == 0.0
    assert res_75.applied_weights["historical_volatility"] == pytest.approx(0.25 / 0.75, abs=1e-4)
    assert sum(res_75.applied_weights.values()) == pytest.approx(1.0, abs=1e-4)


def test_all_pillars_unavailable_and_insufficient_core_metrics():
    # Insufficient < 30 days -> all quantitative pillars INSUFFICIENT_DATA
    dates = _bday_dates(20)
    prices = [100.0 + i for i in range(20)]
    m_short = compute_quantitative_risk_metrics(ticker="TINY", stock_prices=prices, stock_dates=dates)

    res_all_unavail = score_risk_profile(m_short, qualitative_context=None)
    assert res_all_unavail.status == MetricStatus.INSUFFICIENT_DATA
    assert res_all_unavail.overall_risk_score is None
    assert res_all_unavail.risk_classification == RiskClassification.UNAVAILABLE
    assert res_all_unavail.coverage_pct == 0.0
    assert sum(res_all_unavail.applied_weights.values()) == 0.0

    # Even if Qualitative (10%) is present, only 10% coverage (<50% and 0 quant pillars) -> still UNAVAILABLE
    ctx = QualitativeRiskContext(fundamental_available=True, debt_to_equity=0.5, stability_rating="Strong")
    res_qual_only = score_risk_profile(m_short, qualitative_context=ctx)
    assert res_qual_only.overall_risk_score is None
    assert res_qual_only.risk_classification == RiskClassification.UNAVAILABLE

    # Force only 1 quantitative pillar (Volatility=25%) available -> < 50% and < 2 quant pillars -> UNAVAILABLE
    m_one = _sample_metrics()
    m_one.var_and_cvar.status = MetricStatus.UNAVAILABLE
    m_one.drawdown.status = MetricStatus.UNAVAILABLE
    m_one.beta_and_correlation.status = MetricStatus.UNAVAILABLE
    m_one.risk_adjusted.sharpe_status = MetricStatus.UNAVAILABLE
    m_one.risk_adjusted.sortino_status = MetricStatus.UNAVAILABLE
    res_one = score_risk_profile(m_one, qualitative_context=None)
    assert res_one.overall_risk_score is None
    assert res_one.risk_classification == RiskClassification.UNAVAILABLE


def test_missing_metrics_never_become_zero_scores():
    # Constant price series has Sharpe=UNAVAILABLE and Sortino=UNAVAILABLE (with rf=0.0)
    dates = _bday_dates(45)
    m_const = compute_quantitative_risk_metrics(
        ticker="FLAT",
        stock_prices=[100.0] * 45,
        stock_dates=dates,
        risk_free_rate_annual=0.0,
    )
    res = score_risk_profile(m_const, qualitative_context=None)
    ra_pillar = next(p for p in res.pillars if p.pillar_id == "risk_adjusted")
    assert ra_pillar.status == MetricStatus.UNAVAILABLE
    assert ra_pillar.raw_score is None
    assert ra_pillar.applied_weight == 0.0


def test_higher_risk_inputs_yield_higher_scores_and_bounds():
    low_risk_m = _sample_metrics(vol_scale=0.004, drift=0.0018, n=90, seed=1)
    high_risk_m = _sample_metrics(vol_scale=0.045, drift=-0.0025, n=90, seed=2)

    low_ctx = QualitativeRiskContext(fundamental_available=True, debt_to_equity=0.1, current_ratio=2.5, stability_rating="Strong")
    high_ctx = QualitativeRiskContext(
        fundamental_available=True,
        debt_to_equity=3.8,
        current_ratio=0.5,
        stability_rating="High Risk",
        sentiment_available=True,
        positive_count=1,
        negative_count=9,
        conflicts_count=2,
    )

    s_low = score_risk_profile(low_risk_m, qualitative_context=low_ctx)
    s_high = score_risk_profile(high_risk_m, qualitative_context=high_ctx)

    assert s_low.overall_risk_score is not None and s_high.overall_risk_score is not None
    assert s_high.overall_risk_score > s_low.overall_risk_score
    assert 0.0 <= s_low.overall_risk_score <= 100.0
    assert 0.0 <= s_high.overall_risk_score <= 100.0

    # Extreme numerical & invalid NaN/Inf resilience in scoring helpers
    assert piecewise_linear_score(float("nan"), [(0.0, 0.0), (10.0, 100.0)]) is None
    assert piecewise_linear_score(float("inf"), [(0.0, 0.0), (10.0, 100.0)]) is None
    assert piecewise_linear_score(9999.0, [(0.0, 0.0), (10.0, 100.0)]) == 100.0
    assert piecewise_linear_score(-9999.0, [(0.0, 0.0), (10.0, 100.0)]) == 0.0


def test_determinism_and_cross_module_context_builder():
    m = _sample_metrics()
    ctx = build_qualitative_context(
        fundamental=SimpleNamespace(
            debt_and_stability=SimpleNamespace(
                debt_to_equity=SimpleNamespace(value=1.2),
                current_ratio=SimpleNamespace(value=1.4),
                interest_coverage=SimpleNamespace(value=5.0),
                stability_rating="Moderate",
            ),
            data_integrity_audit=SimpleNamespace(data_quality_score=92.0),
        ),
        sentiment=SimpleNamespace(positive_count=4, negative_count=3, neutral_count=3),
        conflicts=SimpleNamespace(conflicts_count=1, uncertainties_count=1),
    )
    r1 = score_risk_profile(m, qualitative_context=ctx)
    r2 = score_risk_profile(m, qualitative_context=ctx)
    assert r1.model_dump() == r2.model_dump()
