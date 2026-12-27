"""
Module 6: Risk Analysis Agent — Step 3 FastAPI Routes.
Protected via existing JWT get_current_user dependency.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.dependencies import get_current_user
from app.models.user import User
from app.agents.risk_analysis.agent import RiskAnalysisAgent
from app.agents.risk_analysis.schemas import RiskAnalysisResponse, StressTestResponse

logger = logging.getLogger("uvicorn.error")

router = APIRouter(
    prefix="/risk",
    tags=["Module 6 - Risk Analysis Agent"],
    dependencies=[Depends(get_current_user)],
)

risk_agent = RiskAnalysisAgent()


@router.get(
    "/{ticker}/analyze",
    response_model=RiskAnalysisResponse,
    summary="Comprehensive Historical Equity Risk Analysis",
    description=(
        "Module 6: Evaluates historical volatility, VaR/CVaR (95% & 99%), maximum drawdown, "
        "aligned benchmark Beta & correlation, Sharpe/Sortino ratios, downside risk, rule-based "
        "risk score/classification, evidence-grounded explanations, and optional Modules 2–5 context."
    ),
)
def analyze_stock_risk(
    ticker: str,
    period: str = Query("1y", description="Historical lookback period: 1mo, 3mo, 6mo, 1y, 2y, 5y, max"),
    benchmark: Optional[str] = Query(None, description="Optional benchmark ticker override (e.g. ^NSEI, ^GSPC, SPY)"),
    confidence: int = Query(95, description="Primary VaR/CVaR confidence display level: 95 or 99"),
    risk_free_rate: Optional[float] = Query(None, description="Optional annualized risk-free rate decimal (0.0 to 0.25)"),
    include_context: bool = Query(True, description="Include optional read-only context from Modules 2–5"),
    current_user: User = Depends(get_current_user),
) -> RiskAnalysisResponse:
    try:
        return risk_agent.analyze_risk(
            ticker=ticker,
            period=period,
            benchmark=benchmark,
            confidence=confidence,
            risk_free_rate=risk_free_rate,
            include_context=include_context,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Unexpected risk analysis error for '{ticker}': {type(exc).__name__}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to complete risk analysis due to an upstream data or calculation error.",
        )


@router.get(
    "/{ticker}/stress-test",
    response_model=StressTestResponse,
    summary="Deterministic Hypothetical Shock & Historical Stress Test",
    description=(
        "Module 6: Evaluates hypothetical linear Beta-implied market shock scenarios (-5%, -10%, -20%) "
        "alongside observed historical 1-day, 5-day, and peak-to-trough drawdown extremes."
    ),
)
def run_stock_stress_test(
    ticker: str,
    period: str = Query("1y", description="Historical lookback period: 1mo, 3mo, 6mo, 1y, 2y, 5y, max"),
    benchmark: Optional[str] = Query(None, description="Optional benchmark ticker override (e.g. ^NSEI, ^GSPC, SPY)"),
    risk_free_rate: Optional[float] = Query(None, description="Optional annualized risk-free rate decimal (0.0 to 0.25)"),
    current_user: User = Depends(get_current_user),
) -> StressTestResponse:
    try:
        return risk_agent.run_stress_test(
            ticker=ticker,
            period=period,
            benchmark=benchmark,
            risk_free_rate=risk_free_rate,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Unexpected risk stress-test error for '{ticker}': {type(exc).__name__}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to complete risk stress test due to an upstream data or calculation error.",
        )
