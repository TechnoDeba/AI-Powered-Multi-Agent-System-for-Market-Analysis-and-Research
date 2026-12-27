"""
Module 6: Risk Analysis Agent — Step 1 Quantitative Risk Metric Schemas.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RiskAnalysisPlaceholder(BaseModel):
    ticker: str
    status: str = "planned"
    message: str = "Risk Analysis Agent is scheduled for Module 6 implementation."


class MetricStatus(str, Enum):
    AVAILABLE = "available"
    INSUFFICIENT_DATA = "insufficient_data"
    UNAVAILABLE = "unavailable"


class SeriesHygieneReport(BaseModel):
    raw_observations: int = 0
    valid_price_observations: int = 0
    valid_return_observations: int = 0
    invalid_observations_removed: int = 0
    duplicate_dates_removed: int = 0
    unbridged_return_breaks: int = 0
    chronologically_sorted: bool = True
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class RollingMetricPoint(BaseModel):
    date: str
    value: Optional[float] = None


class DrawdownPoint(BaseModel):
    date: str
    close: float
    peak_close: float
    drawdown_pct: float


class VolatilityMetrics(BaseModel):
    status: MetricStatus = MetricStatus.AVAILABLE
    daily_volatility_pct: Optional[float] = None
    annualized_volatility_pct: Optional[float] = None
    rolling_window_days: int = 20
    latest_rolling_annualized_pct: Optional[float] = None
    rolling_series: List[RollingMetricPoint] = Field(default_factory=list)
    observations_used: int = 0
    trading_days_per_year: int = 252
    return_basis: str = "daily_log_returns"
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    status_reason: Optional[str] = None


class VaRHorizonEstimate(BaseModel):
    confidence_level: float
    horizon_days: int = 1
    historical_var_pct: Optional[float] = None
    parametric_var_pct: Optional[float] = None
    cvar_expected_shortfall_pct: Optional[float] = None
    tail_observations_count: int = 0
    tail_reliability_warning: Optional[str] = None


class VaRAndCVaRMetrics(BaseModel):
    status: MetricStatus = MetricStatus.AVAILABLE
    horizon: str = "1-day"
    daily_mean_return_pct: Optional[float] = None
    daily_return_std_pct: Optional[float] = None
    observations_used: int = 0
    var_95: VaRHorizonEstimate = Field(
        default_factory=lambda: VaRHorizonEstimate(confidence_level=0.95)
    )
    var_99: VaRHorizonEstimate = Field(
        default_factory=lambda: VaRHorizonEstimate(confidence_level=0.99)
    )
    reliability_warnings: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    status_reason: Optional[str] = None


class DrawdownMetrics(BaseModel):
    status: MetricStatus = MetricStatus.AVAILABLE
    max_drawdown_pct: Optional[float] = None
    max_drawdown_magnitude_pct: Optional[float] = None
    current_drawdown_pct: Optional[float] = None
    peak_date: Optional[str] = None
    peak_price: Optional[float] = None
    trough_date: Optional[str] = None
    trough_price: Optional[float] = None
    recovered: Optional[bool] = None
    recovery_date: Optional[str] = None
    drawdown_duration_days: Optional[int] = None
    recovery_duration_days: Optional[int] = None
    observations_used: int = 0
    underwater_series: List[DrawdownPoint] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    status_reason: Optional[str] = None


class BetaCorrelationMetrics(BaseModel):
    status: MetricStatus = MetricStatus.AVAILABLE
    benchmark_ticker: Optional[str] = None
    aligned_return_observations: int = 0
    beta: Optional[float] = None
    pearson_correlation: Optional[float] = None
    r_squared: Optional[float] = None
    rolling_window_days: int = 30
    latest_rolling_correlation: Optional[float] = None
    latest_rolling_beta: Optional[float] = None
    rolling_correlation_series: List[RollingMetricPoint] = Field(default_factory=list)
    rolling_beta_series: List[RollingMetricPoint] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    status_reason: Optional[str] = None


class RiskAdjustedReturnMetrics(BaseModel):
    sharpe_status: MetricStatus = MetricStatus.AVAILABLE
    sortino_status: MetricStatus = MetricStatus.AVAILABLE
    daily_mean_return_pct: Optional[float] = None
    annualized_return_pct: Optional[float] = None
    annualized_volatility_pct: Optional[float] = None
    annualized_downside_deviation_pct: Optional[float] = None
    risk_free_rate_annual_pct: float = 0.0
    sharpe_ratio: Optional[float] = None
    sortino_ratio: Optional[float] = None
    downside_observations_count: int = 0
    observations_used: int = 0
    trading_days_per_year: int = 252
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    sharpe_status_reason: Optional[str] = None
    sortino_status_reason: Optional[str] = None


class DownsideRiskMetrics(BaseModel):
    status: MetricStatus = MetricStatus.AVAILABLE
    daily_downside_deviation_pct: Optional[float] = None
    annualized_downside_deviation_pct: Optional[float] = None
    negative_return_days: int = 0
    total_return_days: int = 0
    negative_day_ratio_pct: Optional[float] = None
    worst_1day_loss_pct: Optional[float] = None
    worst_1day_date: Optional[str] = None
    worst_5day_loss_pct: Optional[float] = None
    worst_5day_end_date: Optional[str] = None
    downside_capture_ratio_pct: Optional[float] = None
    downside_capture_status: MetricStatus = MetricStatus.UNAVAILABLE
    downside_capture_reason: Optional[str] = None
    observations_used: int = 0
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    status_reason: Optional[str] = None


class QuantitativeRiskMetricsBundle(BaseModel):
    ticker: str
    benchmark_ticker: Optional[str] = None
    is_historical_only: bool = True
    methodology_notice: str = (
        "All metrics in this bundle are strictly backward-looking historical statistical "
        "measurements computed from realized prices; ML forecasts are excluded."
    )
    minimum_required_observations: int = 30
    trading_days_per_year: int = 252
    hygiene: SeriesHygieneReport
    volatility: VolatilityMetrics
    var_and_cvar: VaRAndCVaRMetrics
    drawdown: DrawdownMetrics
    beta_and_correlation: BetaCorrelationMetrics
    risk_adjusted: RiskAdjustedReturnMetrics
    downside_risk: DownsideRiskMetrics


class RiskClassification(str, Enum):
    VERY_LOW = "Very Low Risk"
    LOW = "Low Risk"
    MODERATE = "Moderate Risk"
    HIGH = "High Risk"
    VERY_HIGH = "Very High Risk"
    UNAVAILABLE = "Unavailable"


class QualitativeRiskContext(BaseModel):
    fundamental_available: bool = False
    debt_to_equity: Optional[float] = None
    current_ratio: Optional[float] = None
    interest_coverage: Optional[float] = None
    stability_rating: Optional[str] = None
    data_quality_score: Optional[float] = None
    sentiment_available: bool = False
    positive_count: int = 0
    negative_count: int = 0
    neutral_count: int = 0
    conflicts_count: int = 0
    uncertainties_count: int = 0
    ml_forecast_context_note: Optional[str] = None


class RiskPillarScore(BaseModel):
    pillar_id: str
    pillar_name: str
    status: MetricStatus = MetricStatus.AVAILABLE
    raw_score: Optional[float] = None
    base_weight: float
    applied_weight: float
    weighted_contribution: Optional[float] = None
    metrics_used: Dict[str, Any] = Field(default_factory=dict)
    normalization_rule: str
    status_reason: Optional[str] = None


class RiskScoreResult(BaseModel):
    ticker: str
    status: MetricStatus = MetricStatus.AVAILABLE
    overall_risk_score: Optional[float] = None
    risk_classification: RiskClassification = RiskClassification.UNAVAILABLE
    coverage_pct: float = 0.0
    reduced_coverage: bool = False
    coverage_disclosure: Optional[str] = None
    available_factors: List[str] = Field(default_factory=list)
    unavailable_factors: List[str] = Field(default_factory=list)
    base_weights: Dict[str, float] = Field(default_factory=dict)
    applied_weights: Dict[str, float] = Field(default_factory=dict)
    pillars: List[RiskPillarScore] = Field(default_factory=list)
    scoring_methodology: List[str] = Field(default_factory=list)
    status_reason: Optional[str] = None


class RiskDriverItem(BaseModel):
    factor: str
    category: str  # risk_driver | positive_signal
    severity: str  # High | Elevated | Moderate | Favorable
    metric_value: str
    pillar_score: Optional[float] = None
    explanation: str


class RiskExplanationResult(BaseModel):
    ticker: str
    executive_summary: str
    overall_risk_interpretation: str
    primary_risk_drivers: List[RiskDriverItem] = Field(default_factory=list)
    positive_signals: List[RiskDriverItem] = Field(default_factory=list)
    pillar_explanations: Dict[str, str] = Field(default_factory=dict)
    missing_data_disclosures: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    financial_disclaimer: str


class CrossModuleContextStatus(BaseModel):
    module_id: str
    module_name: str
    status: str = "unavailable"  # available | unavailable | degraded | skipped
    is_forecast: bool = False
    excluded_from_historical_risk: bool = True
    summary: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    warning: Optional[str] = None


class RiskCrossModuleContext(BaseModel):
    context_included: bool = True
    historical_vs_forecast_notice: str = (
        "Optional cross-module context (including Module 4 ML forecasts) is presented separately "
        "and is never blended into realized historical return calculations."
    )
    dataset_validation: CrossModuleContextStatus
    fundamental_analysis: CrossModuleContextStatus
    technical_indicators: CrossModuleContextStatus
    ml_forecast_context: CrossModuleContextStatus
    news_and_sentiment: CrossModuleContextStatus
    degraded_warnings: List[str] = Field(default_factory=list)


class RiskAnalysisResponse(BaseModel):
    status: str = "success"
    ticker: str
    company_name: str
    exchange: str
    currency: str = "USD"
    sector: Optional[str] = None
    industry: Optional[str] = None
    period: str
    benchmark_ticker: str
    benchmark_selection_reason: str
    primary_confidence_level: int = 95
    risk_free_rate_annual_pct: float
    retrieved_at: str
    data_source: str = "yfinance"
    metrics: QuantitativeRiskMetricsBundle
    score: RiskScoreResult
    explanation: RiskExplanationResult
    cross_module_context: RiskCrossModuleContext
    warnings: List[str] = Field(default_factory=list)


class StressScenarioItem(BaseModel):
    scenario_id: str
    label: str
    market_shock_pct: float
    status: MetricStatus = MetricStatus.AVAILABLE
    beta_used: Optional[float] = None
    estimated_stock_impact_pct: Optional[float] = None
    is_hypothetical: bool = True
    methodology: str
    status_reason: Optional[str] = None


class HistoricalStressExtremes(BaseModel):
    worst_1day_loss_pct: Optional[float] = None
    worst_1day_date: Optional[str] = None
    worst_5day_loss_pct: Optional[float] = None
    worst_5day_end_date: Optional[str] = None
    max_drawdown_pct: Optional[float] = None
    peak_date: Optional[str] = None
    trough_date: Optional[str] = None


class StressTestResponse(BaseModel):
    status: str = "success"
    ticker: str
    company_name: str
    exchange: str
    period: str
    benchmark_ticker: str
    benchmark_selection_reason: str
    risk_free_rate_annual_pct: float
    aligned_observations: int = 0
    beta: Optional[float] = None
    beta_status: MetricStatus = MetricStatus.UNAVAILABLE
    is_hypothetical_warning: str = (
        "All stress scenarios represent hypothetical linear Beta-implied market shocks and "
        "realized historical extremes; they are NOT price forecasts or predictions."
    )
    scenarios: List[StressScenarioItem] = Field(default_factory=list)
    historical_extremes: HistoricalStressExtremes
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    retrieved_at: str
    data_source: str = "yfinance"
