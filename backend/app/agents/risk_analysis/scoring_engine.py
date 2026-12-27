"""
Module 6: Risk Analysis Agent — Step 2 Deterministic Risk Scoring & Classification Engine.

Computes a transparent 0–100 composite risk score from verified Step-1 quantitative
risk metrics and optional qualitative/fundamental context. Higher score strictly
represents higher financial risk.

Initial Pillar Weights:
- historical_volatility:   25%
- tail_loss:               20%
- maximum_drawdown:        20%
- market_sensitivity:      15%
- risk_adjusted:           10%
- fundamental_qualitative: 10%
Total:                    100%

Missing pillars are NEVER replaced with 0; unavailable pillars are excluded and
remaining weights are dynamically re-normalized to sum to 1.0 with full disclosure.
"""

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.agents.risk_analysis.schemas import (
    MetricStatus,
    QualitativeRiskContext,
    QuantitativeRiskMetricsBundle,
    RiskClassification,
    RiskPillarScore,
    RiskScoreResult,
)

PILLAR_ORDER: Tuple[str, ...] = (
    "historical_volatility",
    "tail_loss",
    "maximum_drawdown",
    "market_sensitivity",
    "risk_adjusted",
    "fundamental_qualitative",
)

BASE_PILLAR_WEIGHTS: Dict[str, float] = {
    "historical_volatility": 0.25,
    "tail_loss": 0.20,
    "maximum_drawdown": 0.20,
    "market_sensitivity": 0.15,
    "risk_adjusted": 0.10,
    "fundamental_qualitative": 0.10,
}

PILLAR_NAMES: Dict[str, str] = {
    "historical_volatility": "Historical Volatility",
    "tail_loss": "Tail Loss (VaR / CVaR)",
    "maximum_drawdown": "Maximum Drawdown",
    "market_sensitivity": "Market Sensitivity (Beta / Downside Capture)",
    "risk_adjusted": "Risk-Adjusted Performance (Sharpe / Sortino)",
    "fundamental_qualitative": "Fundamental & Qualitative Stress",
}

MIN_COVERAGE_PCT_FOR_SCORE: float = 50.0
MIN_AVAILABLE_QUANT_PILLARS: int = 2


def _finite_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return f


def _clamp_score(val: float) -> float:
    return round(max(0.0, min(100.0, float(val))), 2)


def piecewise_linear_score(
    value: Optional[float],
    knots: Sequence[Tuple[float, float]],
) -> Optional[float]:
    """
    Deterministic bounded piecewise-linear scoring function.
    Handles increasing OR decreasing score curves transparently.
    Clamps outside endpoint knots to [0, 100].
    """
    v = _finite_float(value)
    if v is None or len(knots) < 2:
        return None

    sorted_knots = sorted(knots, key=lambda kv: kv[0])
    if v <= sorted_knots[0][0]:
        return _clamp_score(sorted_knots[0][1])
    if v >= sorted_knots[-1][0]:
        return _clamp_score(sorted_knots[-1][1])

    for i in range(1, len(sorted_knots)):
        x0, y0 = sorted_knots[i - 1]
        x1, y1 = sorted_knots[i]
        if x0 <= v <= x1:
            if abs(x1 - x0) <= 1e-12:
                return _clamp_score(y1)
            frac = (v - x0) / (x1 - x0)
            return _clamp_score(y0 + frac * (y1 - y0))
    return _clamp_score(sorted_knots[-1][1])


def classify_risk_score(score: Optional[float]) -> RiskClassification:
    """
    5-tier deterministic risk classification:
    0–20    : Very Low Risk
    >20–40  : Low Risk
    >40–60  : Moderate Risk
    >60–80  : High Risk
    >80–100 : Very High Risk
    """
    s = _finite_float(score)
    if s is None:
        return RiskClassification.UNAVAILABLE
    s = max(0.0, min(100.0, s))
    if s <= 20.0:
        return RiskClassification.VERY_LOW
    if s <= 40.0:
        return RiskClassification.LOW
    if s <= 60.0:
        return RiskClassification.MODERATE
    if s <= 80.0:
        return RiskClassification.HIGH
    return RiskClassification.VERY_HIGH


def build_qualitative_context(
    fundamental: Any = None,
    sentiment: Any = None,
    conflicts: Any = None,
    ml_forecast_note: Optional[str] = None,
) -> Optional[QualitativeRiskContext]:
    """
    Optional adapter converting Module 3 / Module 5 responses into QualitativeRiskContext.
    """
    has_any = any(x is not None for x in (fundamental, sentiment, conflicts)) or bool(ml_forecast_note)
    if not has_any:
        return None

    dte = None
    curr_ratio = None
    int_cov = None
    stability = None
    dq_score = None
    fund_ok = False

    if fundamental is not None:
        debt = getattr(fundamental, "debt_and_stability", None)
        audit = getattr(fundamental, "data_integrity_audit", None)
        if debt is not None:
            dte = _finite_float(getattr(getattr(debt, "debt_to_equity", None), "value", None))
            curr_ratio = _finite_float(getattr(getattr(debt, "current_ratio", None), "value", None))
            int_cov = _finite_float(getattr(getattr(debt, "interest_coverage", None), "value", None))
            stability = getattr(debt, "stability_rating", None)
            fund_ok = any(x is not None for x in (dte, curr_ratio, int_cov)) or (
                isinstance(stability, str) and stability != "Insufficient Data"
            )
        if audit is not None:
            dq_score = _finite_float(getattr(audit, "data_quality_score", None))
            if dq_score is not None:
                fund_ok = True

    pos_c = int(getattr(sentiment, "positive_count", 0) or 0) if sentiment is not None else 0
    neg_c = int(getattr(sentiment, "negative_count", 0) or 0) if sentiment is not None else 0
    neu_c = int(getattr(sentiment, "neutral_count", 0) or 0) if sentiment is not None else 0
    sent_ok = sentiment is not None and (pos_c + neg_c + neu_c) > 0

    conf_c = int(getattr(conflicts, "conflicts_count", 0) or 0) if conflicts is not None else 0
    unc_c = int(getattr(conflicts, "uncertainties_count", 0) or 0) if conflicts is not None else 0
    if conflicts is not None:
        sent_ok = True

    return QualitativeRiskContext(
        fundamental_available=fund_ok,
        debt_to_equity=dte,
        current_ratio=curr_ratio,
        interest_coverage=int_cov,
        stability_rating=stability if isinstance(stability, str) else None,
        data_quality_score=dq_score,
        sentiment_available=sent_ok,
        positive_count=pos_c,
        negative_count=neg_c,
        neutral_count=neu_c,
        conflicts_count=conf_c,
        uncertainties_count=unc_c,
        ml_forecast_context_note=ml_forecast_note,
    )


def _score_volatility_pillar(metrics: QuantitativeRiskMetricsBundle) -> RiskPillarScore:
    vol = metrics.volatility
    rule = (
        "Annualized log-return volatility (%): "
        "0%->0, 10%->15, 20%->35, 35%->62, 55%->85, >=80%->100 (piecewise linear)."
    )
    if vol.status != MetricStatus.AVAILABLE:
        return RiskPillarScore(
            pillar_id="historical_volatility",
            pillar_name=PILLAR_NAMES["historical_volatility"],
            status=vol.status,
            base_weight=BASE_PILLAR_WEIGHTS["historical_volatility"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason=vol.status_reason or "Volatility metrics unavailable.",
        )

    ann_vol = _finite_float(vol.annualized_volatility_pct)
    score = piecewise_linear_score(
        ann_vol,
        [(0.0, 0.0), (10.0, 15.0), (20.0, 35.0), (35.0, 62.0), (55.0, 85.0), (80.0, 100.0)],
    )
    if score is None:
        return RiskPillarScore(
            pillar_id="historical_volatility",
            pillar_name=PILLAR_NAMES["historical_volatility"],
            status=MetricStatus.UNAVAILABLE,
            base_weight=BASE_PILLAR_WEIGHTS["historical_volatility"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason="Annualized volatility value is missing or non-finite.",
        )

    return RiskPillarScore(
        pillar_id="historical_volatility",
        pillar_name=PILLAR_NAMES["historical_volatility"],
        status=MetricStatus.AVAILABLE,
        raw_score=score,
        base_weight=BASE_PILLAR_WEIGHTS["historical_volatility"],
        applied_weight=BASE_PILLAR_WEIGHTS["historical_volatility"],
        metrics_used={"annualized_volatility_pct": ann_vol},
        normalization_rule=rule,
    )


def _score_tail_loss_pillar(metrics: QuantitativeRiskMetricsBundle) -> RiskPillarScore:
    vc = metrics.var_and_cvar
    rule = (
        "60% CVaR 95% (0%->0, 1.5%->20, 3%->45, 5%->72, 7.5%->90, >=11%->100) + "
        "40% Historical VaR 95% (0%->0, 1%->18, 2%->40, 3.5%->68, 5%->88, >=8%->100)."
    )
    if vc.status != MetricStatus.AVAILABLE:
        return RiskPillarScore(
            pillar_id="tail_loss",
            pillar_name=PILLAR_NAMES["tail_loss"],
            status=vc.status,
            base_weight=BASE_PILLAR_WEIGHTS["tail_loss"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason=vc.status_reason or "VaR/CVaR metrics unavailable.",
        )

    hvar95 = _finite_float(vc.var_95.historical_var_pct)
    cvar95 = _finite_float(vc.var_95.cvar_expected_shortfall_pct)
    s_var = piecewise_linear_score(
        hvar95, [(0.0, 0.0), (1.0, 18.0), (2.0, 40.0), (3.5, 68.0), (5.0, 88.0), (8.0, 100.0)]
    )
    s_cvar = piecewise_linear_score(
        cvar95, [(0.0, 0.0), (1.5, 20.0), (3.0, 45.0), (5.0, 72.0), (7.5, 90.0), (11.0, 100.0)]
    )

    if s_cvar is not None and s_var is not None:
        raw = _clamp_score(0.60 * s_cvar + 0.40 * s_var)
    elif s_cvar is not None:
        raw = s_cvar
    elif s_var is not None:
        raw = s_var
    else:
        return RiskPillarScore(
            pillar_id="tail_loss",
            pillar_name=PILLAR_NAMES["tail_loss"],
            status=MetricStatus.UNAVAILABLE,
            base_weight=BASE_PILLAR_WEIGHTS["tail_loss"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason="Both 95% Historical VaR and CVaR are non-finite or missing.",
        )

    return RiskPillarScore(
        pillar_id="tail_loss",
        pillar_name=PILLAR_NAMES["tail_loss"],
        status=MetricStatus.AVAILABLE,
        raw_score=raw,
        base_weight=BASE_PILLAR_WEIGHTS["tail_loss"],
        applied_weight=BASE_PILLAR_WEIGHTS["tail_loss"],
        metrics_used={"historical_var_95_pct": hvar95, "cvar_95_pct": cvar95},
        normalization_rule=rule,
    )


def _score_drawdown_pillar(metrics: QuantitativeRiskMetricsBundle) -> RiskPillarScore:
    dd = metrics.drawdown
    rule = (
        "90% Max Drawdown magnitude (0%->0, 5%->12, 15%->35, 25%->58, 40%->82, >=60%->100) + "
        "10% unrecovered-trough penalty (base + 15 capped at 100 if not yet recovered)."
    )
    if dd.status != MetricStatus.AVAILABLE:
        return RiskPillarScore(
            pillar_id="maximum_drawdown",
            pillar_name=PILLAR_NAMES["maximum_drawdown"],
            status=dd.status,
            base_weight=BASE_PILLAR_WEIGHTS["maximum_drawdown"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason=dd.status_reason or "Drawdown metrics unavailable.",
        )

    mag = _finite_float(dd.max_drawdown_magnitude_pct)
    if mag is None and _finite_float(dd.max_drawdown_pct) is not None:
        mag = abs(float(dd.max_drawdown_pct))

    base = piecewise_linear_score(
        mag, [(0.0, 0.0), (5.0, 12.0), (15.0, 35.0), (25.0, 58.0), (40.0, 82.0), (60.0, 100.0)]
    )
    if base is None:
        return RiskPillarScore(
            pillar_id="maximum_drawdown",
            pillar_name=PILLAR_NAMES["maximum_drawdown"],
            status=MetricStatus.UNAVAILABLE,
            base_weight=BASE_PILLAR_WEIGHTS["maximum_drawdown"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason="Maximum drawdown magnitude missing.",
        )

    if dd.recovered is False and mag is not None and mag > 0.0:
        raw = _clamp_score(0.90 * base + 0.10 * min(100.0, base + 15.0))
    else:
        raw = base

    return RiskPillarScore(
        pillar_id="maximum_drawdown",
        pillar_name=PILLAR_NAMES["maximum_drawdown"],
        status=MetricStatus.AVAILABLE,
        raw_score=raw,
        base_weight=BASE_PILLAR_WEIGHTS["maximum_drawdown"],
        applied_weight=BASE_PILLAR_WEIGHTS["maximum_drawdown"],
        metrics_used={"max_drawdown_magnitude_pct": mag, "recovered": dd.recovered},
        normalization_rule=rule,
    )


def _score_market_sensitivity_pillar(metrics: QuantitativeRiskMetricsBundle) -> RiskPillarScore:
    bc = metrics.beta_and_correlation
    dr = metrics.downside_risk
    rule = (
        "Abs(Beta) (0.0->10, 0.8->28, 1.0->40, 1.3->62, 1.8->86, >=2.5->100), "
        "blended 65/35 with Downside Capture (%) when >=5 down benchmark sessions exist."
    )
    if bc.status != MetricStatus.AVAILABLE or _finite_float(bc.beta) is None:
        return RiskPillarScore(
            pillar_id="market_sensitivity",
            pillar_name=PILLAR_NAMES["market_sensitivity"],
            status=bc.status if bc.status != MetricStatus.AVAILABLE else MetricStatus.UNAVAILABLE,
            base_weight=BASE_PILLAR_WEIGHTS["market_sensitivity"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason=bc.status_reason or "Aligned benchmark Beta unavailable.",
        )

    abs_beta = abs(float(bc.beta))
    s_beta = piecewise_linear_score(
        abs_beta, [(0.0, 10.0), (0.8, 28.0), (1.0, 40.0), (1.3, 62.0), (1.8, 86.0), (2.5, 100.0)]
    )

    dc = (
        _finite_float(dr.downside_capture_ratio_pct)
        if dr.downside_capture_status == MetricStatus.AVAILABLE
        else None
    )
    if dc is not None and s_beta is not None:
        s_dc = piecewise_linear_score(
            max(0.0, dc),
            [(0.0, 5.0), (50.0, 15.0), (100.0, 45.0), (130.0, 72.0), (175.0, 95.0), (200.0, 100.0)],
        )
        raw = _clamp_score(0.65 * s_beta + 0.35 * s_dc) if s_dc is not None else s_beta
    else:
        raw = s_beta

    return RiskPillarScore(
        pillar_id="market_sensitivity",
        pillar_name=PILLAR_NAMES["market_sensitivity"],
        status=MetricStatus.AVAILABLE,
        raw_score=raw,
        base_weight=BASE_PILLAR_WEIGHTS["market_sensitivity"],
        applied_weight=BASE_PILLAR_WEIGHTS["market_sensitivity"],
        metrics_used={"beta": _finite_float(bc.beta), "downside_capture_ratio_pct": dc},
        normalization_rule=rule,
    )


def _score_risk_adjusted_pillar(metrics: QuantitativeRiskMetricsBundle) -> RiskPillarScore:
    ra = metrics.risk_adjusted
    rule = (
        "Inverse performance risk: Sharpe (>=2.5->5, 1.5->20, 0.8->40, 0->62, -1->86, <=-2->100) "
        "and Sortino (>=3.5->5, 2.0->20, 1.0->40, 0->62, -1.5->86, <=-3->100), averaged across available ratios."
    )
    sharpe = _finite_float(ra.sharpe_ratio) if ra.sharpe_status == MetricStatus.AVAILABLE else None
    sortino = _finite_float(ra.sortino_ratio) if ra.sortino_status == MetricStatus.AVAILABLE else None

    s_sharpe = piecewise_linear_score(
        sharpe, [(-2.0, 100.0), (-1.0, 86.0), (0.0, 62.0), (0.8, 40.0), (1.5, 20.0), (2.5, 5.0)]
    )
    s_sortino = piecewise_linear_score(
        sortino, [(-3.0, 100.0), (-1.5, 86.0), (0.0, 62.0), (1.0, 40.0), (2.0, 20.0), (3.5, 5.0)]
    )

    if s_sharpe is not None and s_sortino is not None:
        raw = _clamp_score(0.50 * s_sharpe + 0.50 * s_sortino)
    elif s_sharpe is not None:
        raw = s_sharpe
    elif s_sortino is not None:
        raw = s_sortino
    else:
        reason = ra.sharpe_status_reason or ra.sortino_status_reason or "Sharpe and Sortino ratios unavailable."
        st = (
            MetricStatus.INSUFFICIENT_DATA
            if ra.sharpe_status == MetricStatus.INSUFFICIENT_DATA
            else MetricStatus.UNAVAILABLE
        )
        return RiskPillarScore(
            pillar_id="risk_adjusted",
            pillar_name=PILLAR_NAMES["risk_adjusted"],
            status=st,
            base_weight=BASE_PILLAR_WEIGHTS["risk_adjusted"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason=reason,
        )

    return RiskPillarScore(
        pillar_id="risk_adjusted",
        pillar_name=PILLAR_NAMES["risk_adjusted"],
        status=MetricStatus.AVAILABLE,
        raw_score=raw,
        base_weight=BASE_PILLAR_WEIGHTS["risk_adjusted"],
        applied_weight=BASE_PILLAR_WEIGHTS["risk_adjusted"],
        metrics_used={"sharpe_ratio": sharpe, "sortino_ratio": sortino},
        normalization_rule=rule,
    )


def _score_qualitative_pillar(context: Optional[QualitativeRiskContext]) -> RiskPillarScore:
    rule = (
        "Equal average of available Fundamental signals (Debt/Equity, Current Ratio, Interest Coverage, "
        "Stability Rating) and News/Conflict signals (Negative sentiment share + conflict penalties); never defaults to 0."
    )
    if context is None:
        return RiskPillarScore(
            pillar_id="fundamental_qualitative",
            pillar_name=PILLAR_NAMES["fundamental_qualitative"],
            status=MetricStatus.UNAVAILABLE,
            base_weight=BASE_PILLAR_WEIGHTS["fundamental_qualitative"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason="Fundamental and qualitative context not supplied.",
        )

    sub_scores: List[float] = []
    used: Dict[str, Any] = {}

    if context.fundamental_available:
        dte = _finite_float(context.debt_to_equity)
        if dte is not None:
            if dte < 0.0:
                sub_scores.append(95.0)
            else:
                s_dte = piecewise_linear_score(dte, [(0.0, 10.0), (0.5, 22.0), (1.0, 42.0), (2.0, 70.0), (4.0, 95.0)])
                if s_dte is not None:
                    sub_scores.append(s_dte)
            used["debt_to_equity"] = dte

        cr = _finite_float(context.current_ratio)
        if cr is not None:
            s_cr = piecewise_linear_score(max(0.0, cr), [(0.5, 95.0), (1.0, 62.0), (1.5, 34.0), (2.5, 12.0)])
            if s_cr is not None:
                sub_scores.append(s_cr)
            used["current_ratio"] = cr

        ic = _finite_float(context.interest_coverage)
        if ic is not None:
            s_ic = piecewise_linear_score(ic, [(0.5, 95.0), (1.5, 70.0), (3.0, 42.0), (8.0, 15.0)])
            if s_ic is not None:
                sub_scores.append(s_ic)
            used["interest_coverage"] = ic

        rating_map = {
            "Strong": 15.0,
            "Moderate": 40.0,
            "Elevated Risk": 70.0,
            "High Risk": 90.0,
        }
        if context.stability_rating in rating_map:
            sub_scores.append(rating_map[context.stability_rating])
            used["stability_rating"] = context.stability_rating

        dq = _finite_float(context.data_quality_score)
        if dq is not None and dq < 70.0:
            # Low accounting data quality elevates structural uncertainty
            s_dq = piecewise_linear_score(dq, [(20.0, 85.0), (50.0, 60.0), (70.0, 35.0)])
            if s_dq is not None:
                sub_scores.append(s_dq)
            used["data_quality_score"] = dq

    total_sent = max(0, context.positive_count) + max(0, context.negative_count) + max(0, context.neutral_count)
    if context.sentiment_available or total_sent > 0 or context.conflicts_count > 0 or context.uncertainties_count > 0:
        neg_share = (max(0, context.negative_count) / float(total_sent)) if total_sent > 0 else None
        sent_risk = None
        if neg_share is not None:
            sent_risk = 15.0 + neg_share * 70.0  # 0% neg -> 15, 50% neg -> 50, 100% neg -> 85
            used["negative_sentiment_share_pct"] = round(neg_share * 100.0, 2)
        conflict_penalty = min(25.0, max(0, context.conflicts_count) * 8.0 + max(0, context.uncertainties_count) * 4.0)
        if conflict_penalty > 0 or context.conflicts_count > 0 or context.uncertainties_count > 0:
            used["conflicts_count"] = max(0, context.conflicts_count)
            used["uncertainties_count"] = max(0, context.uncertainties_count)

        if sent_risk is not None:
            sub_scores.append(_clamp_score(sent_risk + conflict_penalty))
        elif conflict_penalty > 0:
            sub_scores.append(_clamp_score(25.0 + conflict_penalty))

    if not sub_scores:
        return RiskPillarScore(
            pillar_id="fundamental_qualitative",
            pillar_name=PILLAR_NAMES["fundamental_qualitative"],
            status=MetricStatus.UNAVAILABLE,
            base_weight=BASE_PILLAR_WEIGHTS["fundamental_qualitative"],
            applied_weight=0.0,
            normalization_rule=rule,
            status_reason="No valid fundamental or sentiment indicators available for scoring.",
        )

    raw = _clamp_score(sum(sub_scores) / float(len(sub_scores)))
    return RiskPillarScore(
        pillar_id="fundamental_qualitative",
        pillar_name=PILLAR_NAMES["fundamental_qualitative"],
        status=MetricStatus.AVAILABLE,
        raw_score=raw,
        base_weight=BASE_PILLAR_WEIGHTS["fundamental_qualitative"],
        applied_weight=BASE_PILLAR_WEIGHTS["fundamental_qualitative"],
        metrics_used=used,
        normalization_rule=rule,
    )


def score_risk_profile(
    metrics: QuantitativeRiskMetricsBundle,
    qualitative_context: Optional[QualitativeRiskContext] = None,
) -> RiskScoreResult:
    """
    Computes deterministic composite risk score [0, 100], 5-tier classification,
    and dynamically re-normalized weights across available risk pillars.
    """
    raw_pillars = [
        _score_volatility_pillar(metrics),
        _score_tail_loss_pillar(metrics),
        _score_drawdown_pillar(metrics),
        _score_market_sensitivity_pillar(metrics),
        _score_risk_adjusted_pillar(metrics),
        _score_qualitative_pillar(qualitative_context),
    ]

    available_pillars = [p for p in raw_pillars if p.status == MetricStatus.AVAILABLE and p.raw_score is not None]
    quant_available_count = sum(1 for p in available_pillars if p.pillar_id != "fundamental_qualitative")

    total_available_base_weight = sum(p.base_weight for p in available_pillars)
    coverage_pct = round(total_available_base_weight * 100.0, 2)
    available_names = [p.pillar_name for p in available_pillars]
    unavailable_names = [p.pillar_name for p in raw_pillars if p not in available_pillars]
    reduced_coverage = len(unavailable_names) > 0

    methodology = [
        "All six pillars use deterministic, monotonic piecewise-linear normalization mapped onto [0, 100] (higher = higher risk).",
        "Unavailable pillars are strictly excluded (never imputed as 0); remaining weights are normalized proportionally to sum to 1.0.",
        f"Composite scoring requires >= {MIN_AVAILABLE_QUANT_PILLARS} quantitative pillars and >= {MIN_COVERAGE_PCT_FOR_SCORE:.0f}% base weight coverage.",
        "Classification tiers: 0–20 Very Low Risk | >20–40 Low Risk | >40–60 Moderate Risk | >60–80 High Risk | >80–100 Very High Risk.",
    ]

    applied_weights: Dict[str, float] = {p.pillar_id: 0.0 for p in raw_pillars}

    if (
        total_available_base_weight <= 1e-9
        or coverage_pct < MIN_COVERAGE_PCT_FOR_SCORE
        or quant_available_count < MIN_AVAILABLE_QUANT_PILLARS
    ):
        final_pillars = [
            p.model_copy(update={"applied_weight": 0.0, "weighted_contribution": None})
            for p in raw_pillars
        ]
        overall_status = (
            MetricStatus.INSUFFICIENT_DATA
            if any(p.status == MetricStatus.INSUFFICIENT_DATA for p in raw_pillars)
            else MetricStatus.UNAVAILABLE
        )
        return RiskScoreResult(
            ticker=metrics.ticker,
            status=overall_status,
            overall_risk_score=None,
            risk_classification=RiskClassification.UNAVAILABLE,
            coverage_pct=coverage_pct,
            reduced_coverage=True,
            coverage_disclosure=(
                f"Composite risk score cannot be calculated reliably: only {quant_available_count} quantitative "
                f"pillar(s) and {coverage_pct:.1f}% base weight available (requires >= {MIN_AVAILABLE_QUANT_PILLARS} "
                f"quantitative pillars and >= {MIN_COVERAGE_PCT_FOR_SCORE:.0f}% coverage)."
            ),
            available_factors=available_names,
            unavailable_factors=unavailable_names,
            base_weights=dict(BASE_PILLAR_WEIGHTS),
            applied_weights=applied_weights,
            pillars=final_pillars,
            scoring_methodology=methodology,
            status_reason="Insufficient core metrics to produce a defensible composite risk score.",
        )

    final_pillars: List[RiskPillarScore] = []
    weighted_sum = 0.0

    for p in raw_pillars:
        if p in available_pillars and p.raw_score is not None:
            norm_w = p.base_weight / total_available_base_weight
            contrib = p.raw_score * norm_w
            weighted_sum += contrib
            applied_weights[p.pillar_id] = round(norm_w, 6)
            final_pillars.append(
                p.model_copy(
                    update={
                        "applied_weight": round(norm_w, 4),
                        "weighted_contribution": round(contrib, 2),
                    }
                )
            )
        else:
            applied_weights[p.pillar_id] = 0.0
            final_pillars.append(
                p.model_copy(update={"applied_weight": 0.0, "weighted_contribution": None})
            )

    overall_score = _clamp_score(weighted_sum)
    classification = classify_risk_score(overall_score)

    disclosure = None
    if reduced_coverage:
        disclosure = (
            f"Reduced coverage ({coverage_pct:.1f}% of base weight): excluded {', '.join(unavailable_names)} "
            "and re-normalized remaining pillar weights proportionally to 100%."
        )

    return RiskScoreResult(
        ticker=metrics.ticker,
        status=MetricStatus.AVAILABLE,
        overall_risk_score=overall_score,
        risk_classification=classification,
        coverage_pct=coverage_pct,
        reduced_coverage=reduced_coverage,
        coverage_disclosure=disclosure,
        available_factors=available_names,
        unavailable_factors=unavailable_names,
        base_weights=dict(BASE_PILLAR_WEIGHTS),
        applied_weights=applied_weights,
        pillars=final_pillars,
        scoring_methodology=methodology,
    )
