"""
Module 6: Risk Analysis Agent — Step 2 Evidence-Grounded Explanation Engine.

Generates deterministic, transparent narratives, ranked risk drivers, positive signals,
missing-data disclosures, and statistical disclaimers strictly from verified Step-1
metrics and Step-2 scoring outputs. Zero LLM dependencies; zero fabricated claims.
"""

from typing import Dict, List, Optional

from app.agents.risk_analysis.schemas import (
    MetricStatus,
    QualitativeRiskContext,
    QuantitativeRiskMetricsBundle,
    RiskClassification,
    RiskDriverItem,
    RiskExplanationResult,
    RiskScoreResult,
)

FINANCIAL_DISCLAIMER = (
    "DISCLAIMER: This risk assessment is an objective historical statistical and rule-based "
    "research summary provided solely for educational and analytical informational purposes. "
    "It does not constitute investment advice, buy/sell recommendations, or guarantees of future performance."
)


def _severity_label(score: Optional[float]) -> str:
    if score is None:
        return "Moderate"
    if score >= 70.0:
        return "High"
    if score >= 50.0:
        return "Elevated"
    if score <= 30.0:
        return "Favorable"
    return "Moderate"


def generate_risk_explanation(
    metrics: QuantitativeRiskMetricsBundle,
    score_result: RiskScoreResult,
    qualitative_context: Optional[QualitativeRiskContext] = None,
) -> RiskExplanationResult:
    """
    Produces complete frontend-ready explanations grounded in verified risk metrics and pillar scores.
    """
    ticker = metrics.ticker
    drivers: List[RiskDriverItem] = []
    positives: List[RiskDriverItem] = []
    pillar_explanations: Dict[str, str] = {}
    missing_disclosures: List[str] = []

    pillar_map = {p.pillar_id: p for p in score_result.pillars}

    # 1. Historical Volatility
    vol = metrics.volatility
    vol_p = pillar_map.get("historical_volatility")
    if vol.status == MetricStatus.AVAILABLE and vol.annualized_volatility_pct is not None:
        ann_v = vol.annualized_volatility_pct
        day_v = vol.daily_volatility_pct
        pillar_explanations["historical_volatility"] = (
            f"Annualized volatility is {ann_v:.2f}% ({day_v:.2f}% daily over {vol.observations_used} sessions), "
            f"yielding a pillar risk score of {vol_p.raw_score:.1f}/100."
        )
        if vol_p and vol_p.raw_score is not None:
            item = RiskDriverItem(
                factor="Historical Volatility",
                category="risk_driver" if vol_p.raw_score >= 45.0 else "positive_signal",
                severity=_severity_label(vol_p.raw_score),
                metric_value=f"{ann_v:.2f}% ann. ({day_v:.2f}% daily)",
                pillar_score=vol_p.raw_score,
                explanation=(
                    f"Realized price dispersion of {ann_v:.2f}% annualized reflects "
                    f"{'wide' if vol_p.raw_score >= 45.0 else 'contained'} daily return swings."
                ),
            )
            (drivers if vol_p.raw_score >= 45.0 else positives).append(item)
    else:
        reason = vol.status_reason or "Insufficient return observations."
        pillar_explanations["historical_volatility"] = f"Unavailable: {reason}"
        missing_disclosures.append(f"Historical Volatility unavailable: {reason}")

    # 2. VaR & CVaR
    vc = metrics.var_and_cvar
    tail_p = pillar_map.get("tail_loss")
    if vc.status == MetricStatus.AVAILABLE and vc.var_95.historical_var_pct is not None:
        h95 = vc.var_95.historical_var_pct
        c95 = vc.var_95.cvar_expected_shortfall_pct
        p95 = vc.var_95.parametric_var_pct
        h99 = vc.var_99.historical_var_pct
        c99 = vc.var_99.cvar_expected_shortfall_pct
        pillar_explanations["tail_loss"] = (
            f"1-day 95% Historical VaR is {h95:.2f}% (Parametric: {p95:.2f}%) with CVaR (Expected Shortfall) "
            f"of {c95:.2f}% (99% Hist VaR: {h99:.2f}%, 99% CVaR: {c99:.2f}%)."
        )
        if tail_p and tail_p.raw_score is not None:
            item = RiskDriverItem(
                factor="Tail Loss (VaR & CVaR)",
                category="risk_driver" if tail_p.raw_score >= 45.0 else "positive_signal",
                severity=_severity_label(tail_p.raw_score),
                metric_value=f"95% VaR {h95:.2f}% / CVaR {c95:.2f}%",
                pillar_score=tail_p.raw_score,
                explanation=(
                    f"Worst 5% daily losses averaged {c95:.2f}% (CVaR), indicating "
                    f"{'elevated' if tail_p.raw_score >= 45.0 else 'controlled'} single-session downside tail exposure."
                ),
            )
            (drivers if tail_p.raw_score >= 45.0 else positives).append(item)
        for warn in vc.reliability_warnings:
            missing_disclosures.append(f"Tail reliability notice: {warn}")
    else:
        reason = vc.status_reason or "Insufficient observations for VaR/CVaR."
        pillar_explanations["tail_loss"] = f"Unavailable: {reason}"
        missing_disclosures.append(f"VaR & CVaR unavailable: {reason}")

    # 3. Maximum Drawdown
    dd = metrics.drawdown
    dd_p = pillar_map.get("maximum_drawdown")
    if dd.status == MetricStatus.AVAILABLE and dd.max_drawdown_pct is not None:
        rec_note = (
            f"recovered on {dd.recovery_date}"
            if dd.recovered and dd.recovery_date
            else "has not yet recovered to the prior peak"
        )
        pillar_explanations["maximum_drawdown"] = (
            f"Maximum peak-to-trough decline was {dd.max_drawdown_pct:.2f}% ({dd.peak_date} to {dd.trough_date}); "
            f"the drawdown {rec_note}."
        )
        if dd_p and dd_p.raw_score is not None:
            item = RiskDriverItem(
                factor="Maximum Drawdown",
                category="risk_driver" if dd_p.raw_score >= 45.0 else "positive_signal",
                severity=_severity_label(dd_p.raw_score),
                metric_value=f"{dd.max_drawdown_pct:.2f}%",
                pillar_score=dd_p.raw_score,
                explanation=(
                    f"Peak-to-trough decline reached {abs(dd.max_drawdown_pct):.2f}% and {rec_note}."
                ),
            )
            (drivers if dd_p.raw_score >= 45.0 else positives).append(item)
    else:
        reason = dd.status_reason or "Insufficient price observations."
        pillar_explanations["maximum_drawdown"] = f"Unavailable: {reason}"
        missing_disclosures.append(f"Maximum Drawdown unavailable: {reason}")

    # 4. Market Sensitivity (Beta, Correlation, Downside Capture)
    bc = metrics.beta_and_correlation
    dr = metrics.downside_risk
    ms_p = pillar_map.get("market_sensitivity")
    if bc.status == MetricStatus.AVAILABLE and bc.beta is not None:
        corr_txt = f"{bc.pearson_correlation:.2f}" if bc.pearson_correlation is not None else "N/A"
        dc_txt = (
            f"; downside capture is {dr.downside_capture_ratio_pct:.1f}%"
            if dr.downside_capture_status == MetricStatus.AVAILABLE and dr.downside_capture_ratio_pct is not None
            else ""
        )
        pillar_explanations["market_sensitivity"] = (
            f"Beta against benchmark '{bc.benchmark_ticker or 'N/A'}' is {bc.beta:.2f} "
            f"with Pearson correlation {corr_txt} over {bc.aligned_return_observations} aligned sessions{dc_txt}."
        )
        if ms_p and ms_p.raw_score is not None:
            item = RiskDriverItem(
                factor="Market Sensitivity (Beta & Correlation)",
                category="risk_driver" if ms_p.raw_score >= 45.0 else "positive_signal",
                severity=_severity_label(ms_p.raw_score),
                metric_value=f"Beta {bc.beta:.2f} / Corr {corr_txt}",
                pillar_score=ms_p.raw_score,
                explanation=(
                    f"Co-movement against '{bc.benchmark_ticker or 'benchmark'}' shows Beta {bc.beta:.2f}{dc_txt}."
                ),
            )
            (drivers if ms_p.raw_score >= 45.0 else positives).append(item)
    else:
        reason = bc.status_reason or "Benchmark series missing or non-overlapping."
        pillar_explanations["market_sensitivity"] = f"Unavailable: {reason}"
        missing_disclosures.append(f"Beta & Correlation vs. benchmark unavailable: {reason}")

    # 5. Risk-Adjusted Performance (Sharpe / Sortino)
    ra = metrics.risk_adjusted
    ra_p = pillar_map.get("risk_adjusted")
    if ra_p and ra_p.status == MetricStatus.AVAILABLE and ra_p.raw_score is not None:
        sh_txt = f"{ra.sharpe_ratio:.2f}" if ra.sharpe_ratio is not None else "Unavailable"
        so_txt = f"{ra.sortino_ratio:.2f}" if ra.sortino_ratio is not None else "Unavailable"
        pillar_explanations["risk_adjusted"] = (
            f"Annualized Sharpe ratio is {sh_txt} and Sortino ratio is {so_txt} "
            f"(evaluated against {ra.risk_free_rate_annual_pct:.2f}% annualized risk-free rate/MAR)."
        )
        item = RiskDriverItem(
            factor="Risk-Adjusted Returns (Sharpe / Sortino)",
            category="risk_driver" if ra_p.raw_score >= 50.0 else "positive_signal",
            severity=_severity_label(ra_p.raw_score),
            metric_value=f"Sharpe {sh_txt} / Sortino {so_txt}",
            pillar_score=ra_p.raw_score,
            explanation=(
                f"Historical return compensation relative to volatility ({sh_txt}) and downside deviation ({so_txt})."
            ),
        )
        (drivers if ra_p.raw_score >= 50.0 else positives).append(item)
        if ra.sortino_status != MetricStatus.AVAILABLE and ra.sortino_status_reason:
            missing_disclosures.append(f"Sortino Ratio disclosure: {ra.sortino_status_reason}")
    else:
        reason = ra.sharpe_status_reason or ra.sortino_status_reason or "Risk-adjusted ratios unavailable."
        pillar_explanations["risk_adjusted"] = f"Unavailable: {reason}"
        missing_disclosures.append(f"Sharpe & Sortino Ratios unavailable: {reason}")

    # 6. Downside Extremes context
    if dr.status == MetricStatus.AVAILABLE and dr.worst_1day_loss_pct is not None:
        w5_txt = f", worst 5-day loss {dr.worst_5day_loss_pct:.2f}%" if dr.worst_5day_loss_pct is not None else ""
        if dr.worst_1day_loss_pct <= -4.0 or (dr.worst_5day_loss_pct is not None and dr.worst_5day_loss_pct <= -8.0):
            drivers.append(
                RiskDriverItem(
                    factor="Downside Shock Extremes",
                    category="risk_driver",
                    severity="Elevated" if dr.worst_1day_loss_pct > -7.0 else "High",
                    metric_value=f"1D {dr.worst_1day_loss_pct:.2f}%{w5_txt}",
                    pillar_score=None,
                    explanation=(
                        f"Worst observed single-day drop was {dr.worst_1day_loss_pct:.2f}% on {dr.worst_1day_date}"
                        f"{w5_txt} across {dr.negative_return_days}/{dr.total_return_days} down sessions."
                    ),
                )
            )
    elif dr.status_reason:
        missing_disclosures.append(f"Downside risk profile unavailable: {dr.status_reason}")

    # 7. Fundamental & Qualitative Stress
    fq_p = pillar_map.get("fundamental_qualitative")
    if fq_p and fq_p.status == MetricStatus.AVAILABLE and fq_p.raw_score is not None:
        pillar_explanations["fundamental_qualitative"] = (
            f"Fundamental and qualitative stress inputs scored {fq_p.raw_score:.1f}/100 "
            f"({', '.join(f'{k}={v}' for k, v in fq_p.metrics_used.items())})."
        )
        item = RiskDriverItem(
            factor="Fundamental & Qualitative Context",
            category="risk_driver" if fq_p.raw_score >= 50.0 else "positive_signal",
            severity=_severity_label(fq_p.raw_score),
            metric_value=f"Pillar Score {fq_p.raw_score:.1f}/100",
            pillar_score=fq_p.raw_score,
            explanation="Derived from supplied financial leverage, liquidity, sentiment polarity, and source conflict checks.",
        )
        (drivers if fq_p.raw_score >= 50.0 else positives).append(item)
    else:
        pillar_explanations["fundamental_qualitative"] = (
            f"Unavailable: {fq_p.status_reason if fq_p and fq_p.status_reason else 'Fundamental/news context not supplied.'}"
        )
        missing_disclosures.append(
            "Fundamental and/or News & Sentiment qualitative context unavailable or omitted; "
            "scoring weights were dynamically re-normalized across available pillars."
        )

    if qualitative_context and not qualitative_context.fundamental_available:
        msg = "Fundamental balance-sheet leverage/liquidity metrics were unavailable or omitted."
        if msg not in missing_disclosures:
            missing_disclosures.append(msg)
    if qualitative_context and not qualitative_context.sentiment_available:
        msg = "News sentiment and source-conflict findings were unavailable or omitted."
        if msg not in missing_disclosures:
            missing_disclosures.append(msg)

    # Sort drivers descending by pillar risk score (tie-break by High > Elevated > Moderate)
    sev_rank = {"High": 3, "Elevated": 2, "Moderate": 1, "Favorable": 0}
    drivers.sort(
        key=lambda d: (
            d.pillar_score if d.pillar_score is not None else -1.0,
            sev_rank.get(d.severity, 0),
        ),
        reverse=True,
    )
    positives.sort(key=lambda d: d.pillar_score if d.pillar_score is not None else 100.0)

    # Executive Summary & Overall Interpretation
    if score_result.status != MetricStatus.AVAILABLE or score_result.overall_risk_score is None:
        exec_summary = (
            f"Comprehensive risk assessment for {ticker} is currently {RiskClassification.UNAVAILABLE.value}: "
            f"{score_result.status_reason or 'insufficient historical observations'}."
        )
        overall_interp = (
            f"Only {score_result.coverage_pct:.1f}% of base pillar weight had sufficient data. "
            "No composite numeric score or classification has been fabricated."
        )
    else:
        sc = score_result.overall_risk_score
        cls_label = score_result.risk_classification.value
        top_names = ", ".join(d.factor for d in drivers[:2]) if drivers else "balanced empirical indicators"
        cov_note = (
            f" (computed with {score_result.coverage_pct:.1f}% base weight coverage due to unavailable optional inputs)"
            if score_result.reduced_coverage
            else f" across all {len(score_result.available_factors)} risk pillars ({score_result.coverage_pct:.1f}% coverage)"
        )
        exec_summary = (
            f"{ticker} carries a composite historical risk score of {sc:.2f}/100, classified as {cls_label}"
            f"{cov_note}. Primary risk contributors: {top_names}."
        )
        if positives and drivers:
            overall_interp = (
                f"While {positives[0].factor} ({positives[0].metric_value}) reflects comparatively moderate/favorable risk "
                f"in isolation, it does not eliminate downside exposure given {drivers[0].factor} ({drivers[0].metric_value})."
            )
        elif positives:
            overall_interp = (
                f"Observed historical dispersion remained moderate across available metrics, led by "
                f"{positives[0].factor} ({positives[0].metric_value}); investors should still account for tail events outside the sample."
            )
        else:
            overall_interp = (
                f"Elevated risk pressures dominate the historical window, particularly "
                f"{drivers[0].factor if drivers else 'realized volatility'}."
            )

    assumptions = [
        f"Risk metrics use {metrics.trading_days_per_year} trading days/year over chronologically aligned daily closing prices.",
        f"Sharpe and Sortino ratios assume an annualized risk-free rate / MAR of {metrics.risk_adjusted.risk_free_rate_annual_pct:.2f}%.",
        f"Beta and correlation depend strictly on overlapping sessions with benchmark '{bc.benchmark_ticker or 'N/A'}'.",
        "Composite score combines normalized empirical pillars without black-box AI score generation.",
    ]

    limitations = [
        "All quantitative risk measurements are strictly backward-looking and do not guarantee future risk levels.",
        "Value at Risk (VaR) estimates a quantile threshold, NOT the maximum possible loss in an extreme market crash.",
        "Conditional VaR (CVaR) measures expected average loss conditional on returns breaching the VaR threshold.",
        "Any ML volatility or trend forecasts from Module 4 represent predictive context and are excluded from realized historical risk scores.",
    ]

    return RiskExplanationResult(
        ticker=ticker,
        executive_summary=exec_summary,
        overall_risk_interpretation=overall_interp,
        primary_risk_drivers=drivers,
        positive_signals=positives,
        pillar_explanations=pillar_explanations,
        missing_data_disclosures=missing_disclosures,
        assumptions=assumptions,
        limitations=limitations,
        financial_disclaimer=FINANCIAL_DISCLAIMER,
    )
