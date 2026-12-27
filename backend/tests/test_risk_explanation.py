"""
Module 6: Risk Analysis Agent — Step 2 Explanation Engine Tests.
"""

from datetime import date, timedelta
import numpy as np

from app.agents.risk_analysis.explanation_engine import generate_risk_explanation
from app.agents.risk_analysis.metrics_engine import compute_quantitative_risk_metrics
from app.agents.risk_analysis.schemas import QualitativeRiskContext
from app.agents.risk_analysis.scoring_engine import score_risk_profile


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


def test_explanation_reflects_metrics_disclosures_and_disclaimers():
    rng = np.random.default_rng(19)
    bench_rets = rng.normal(0.0002, 0.011, size=70).tolist()
    stock_rets = [1.4 * b + float(rng.normal(0.0, 0.022)) for b in bench_rets]
    dates = _bday_dates(71)

    metrics = compute_quantitative_risk_metrics(
        ticker="EXPLAIN",
        stock_prices=_prices_from_returns(stock_rets, 100.0),
        stock_dates=dates,
        benchmark_prices=_prices_from_returns(bench_rets, 100.0),
        benchmark_dates=dates,
        benchmark_ticker="^NSEI",
        risk_free_rate_annual=0.06,
    )
    score = score_risk_profile(metrics, qualitative_context=None)
    exp = generate_risk_explanation(metrics, score, qualitative_context=None)

    assert "EXPLAIN" in exp.executive_summary
    assert f"{score.overall_risk_score:.2f}" in exp.executive_summary
    assert score.risk_classification.value in exp.executive_summary
    assert len(exp.primary_risk_drivers) >= 1

    # Missing qualitative disclosure & 99% tail notice (< 100 obs) present
    disclosures_joined = " ".join(exp.missing_data_disclosures).lower()
    assert "fundamental" in disclosures_joined
    assert "99%" in disclosures_joined

    # Required statistical disclaimers and assumptions present
    lim_joined = " ".join(exp.limitations + exp.assumptions + [exp.financial_disclaimer]).lower()
    assert "backward-looking" in lim_joined
    assert "not the maximum possible loss" in lim_joined
    assert "cvar" in lim_joined
    assert "^nsei" in lim_joined
    assert "6.00%" in lim_joined
    assert "ml" in lim_joined
    assert "investment advice" in lim_joined

    # Zero unsupported trading or guarantee claims
    all_text = (
        exp.executive_summary
        + " "
        + exp.overall_risk_interpretation
        + " ".join(exp.pillar_explanations.values())
    ).lower()
    for forbidden in ("guaranteed profit", "guaranteed return", "buy now", "zero risk", "safe investment"):
        assert forbidden not in all_text


def test_explanation_unavailable_metrics_and_determinism():
    dates = _bday_dates(15)
    metrics = compute_quantitative_risk_metrics(
        ticker="TINY",
        stock_prices=[100.0 + i for i in range(15)],
        stock_dates=dates,
    )
    ctx = QualitativeRiskContext(fundamental_available=False, sentiment_available=False)
    score = score_risk_profile(metrics, qualitative_context=ctx)

    e1 = generate_risk_explanation(metrics, score, qualitative_context=ctx)
    e2 = generate_risk_explanation(metrics, score, qualitative_context=ctx)

    assert "Unavailable" in e1.executive_summary
    assert len(e1.missing_data_disclosures) >= 4
    assert e1.model_dump() == e2.model_dump()
