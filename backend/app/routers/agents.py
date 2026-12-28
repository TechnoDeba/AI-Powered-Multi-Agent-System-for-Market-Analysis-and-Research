from fastapi import APIRouter, Depends, Query, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from typing import Optional
from app.database import get_db
from app.models import User, ResearchTask
from app.auth import get_current_user
from app.agents.orchestrator import MultiAgentOrchestrator
from app.agents.fundamental_agent import FundamentalAnalysisAgent
from app.agents.technical_agent import TechnicalAnalysisAgent
from app.agents.news_agent import NewsSentimentAgent
from app.agents.risk_agent import RiskAnalysisAgent
from app.agents.report_agent import ReportGenerationAgent
from app.schemas import (
    FundamentalAnalysisOutput,
    TechnicalAnalysisOutput,
    NewsSentimentOutput,
    RiskAnalysisOutput,
    MultiAgentAnalysisResponse,
    ConsolidatedReportOutput,
)

router = APIRouter(prefix="/agents", tags=["Specialized Agents (Module 2 / Milestone 2)"])

orchestrator = MultiAgentOrchestrator()
fundamental_agent = FundamentalAnalysisAgent()
technical_agent = TechnicalAnalysisAgent()
news_agent = NewsSentimentAgent()
risk_agent = RiskAnalysisAgent()
report_agent = ReportGenerationAgent(orchestrator=orchestrator)


@router.get("/fundamental", response_model=FundamentalAnalysisOutput)
def run_fundamental_agent(
    ticker: str = Query(..., description="Stock symbol, e.g. INFY, RELIANCE, AAPL"),
    market: str = Query("NSE", description="Exchange: NSE, BSE, NASDAQ, NYSE"),
    period: str = Query("1 Year", description="Analysis period")
):
    """
    Executes the Fundamental Analysis Agent.
    Computes valuation multiples (PE, PB), profitability margins (ROE, ROA),
    debt/equity stability, peer comparisons, and flags missing financial metrics.
    """
    return fundamental_agent.analyze(ticker=ticker, market=market, period=period)


@router.get("/technical", response_model=TechnicalAnalysisOutput)
def run_technical_agent(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period")
):
    """
    Executes the Technical Analysis Agent.
    Calculates SMA 20/50/200, EMA 12/26, Golden/Death Crossover, RSI 14,
    MACD, Bollinger Bands, and determines the price trend verdict.
    """
    return technical_agent.analyze(ticker=ticker, market=market, period=period)


@router.get("/news", response_model=NewsSentimentOutput)
def run_news_sentiment_agent(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period")
):
    """
    Executes the News & Sentiment Analysis Agent.
    Retrieves live articles, categorizes corporate events, classifies sentiment
    (Positive/Negative/Neutral with polarity score), and outputs source citations.
    """
    return news_agent.analyze(ticker=ticker, market=market, period=period)


@router.get("/risk", response_model=RiskAnalysisOutput)
def run_risk_analysis_agent(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period")
):
    """
    Executes the Risk Analysis Agent.
    Calculates Max Drawdown, Annualized Volatility, detects conflicting evidence,
    and models Bull/Base/Bear scenario targets.
    """
    # Fetch partial context from other agents to enable conflict cross-correlation
    fund = fundamental_agent.analyze(ticker=ticker, market=market, period=period)
    tech = technical_agent.analyze(ticker=ticker, market=market, period=period)
    sent = news_agent.analyze(ticker=ticker, market=market, period=period)

    return risk_agent.analyze(
        ticker=ticker,
        market=market,
        period=period,
        fundamental_data=fund,
        technical_data=tech,
        sentiment_data=sent
    )


@router.get("/analyze-all", response_model=MultiAgentAnalysisResponse)
def run_all_agents(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period"),
    task_id: Optional[int] = Query(None, description="Optional Research Task ID for DB persistence"),
    research_goal: Optional[str] = Query(None, description="Optional research focus for Supervisor Agent"),
    db: Session = Depends(get_db)
):
    """
    Executes the LangGraph Supervisor Agent pipeline across all 4 specialized agents,
    validates structured outputs, handles bounded retries, detects conflicts, and
    optionally stores structured JSON outputs in PostgreSQL.
    """
    return orchestrator.run_all_agents(
        ticker=ticker,
        market=market,
        period=period,
        task_id=task_id,
        db=db,
        research_goal=research_goal,
    )


@router.get("/report", response_model=ConsolidatedReportOutput)
def generate_research_report(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period"),
    task_id: Optional[int] = Query(None, description="Optional Research Task ID for DB persistence"),
    research_goal: Optional[str] = Query(None, description="Optional research focus"),
    db: Session = Depends(get_db),
):
    """
    Module 8: AI-Powered Research Report Generation.
    Combines all 4 agent findings into a structured consolidated report distinguishing
    factual data, calculated metrics, and AI interpretations.
    """
    return report_agent.analyze(
        ticker=ticker,
        market=market,
        period=period,
        task_id=task_id,
        db=db,
        research_goal=research_goal,
    )


@router.get("/report/export/markdown")
def export_report_markdown(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period"),
):
    """
    Downloads the consolidated stock research report as a Markdown (.md) file.
    """
    report = report_agent.analyze(ticker=ticker, market=market, period=period)
    filename = f"{ticker.strip().upper()}_Research_Report.md"
    return Response(
        content=report["markdown_content"].encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/report/export/pdf")
def export_report_pdf(
    ticker: str = Query(..., description="Stock symbol"),
    market: str = Query("NSE", description="Exchange"),
    period: str = Query("1 Year", description="Analysis period"),
):
    """
    Downloads the consolidated stock research report as a styled A4 PDF (.pdf) file.
    """
    report = report_agent.analyze(ticker=ticker, market=market, period=period)
    pdf_bytes = report_agent.generate_pdf_bytes(report)
    filename = f"{ticker.strip().upper()}_Research_Report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
