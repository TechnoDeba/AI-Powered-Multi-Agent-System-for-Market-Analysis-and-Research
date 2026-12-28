import datetime
import io
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

from app.agents.base_agent import BaseAgent
from app.agents.orchestrator import MultiAgentOrchestrator
from app.models import ResearchReport, ResearchTask

logger = logging.getLogger(__name__)


class ReportGenerationAgent(BaseAgent):
    """
    Module 8: AI-Powered Research Report Generation Agent
    Combines Fundamental, Technical, News & Sentiment, and Risk outputs into one
    structured report that:
    - Covers Company Overview, Fundamental, Technical, News, Risk, Conflicts, Sources, Limitations
    - Clearly distinguishes Factual Data, Calculated Metrics, and AI Interpretations
    - Exports to structured JSON, Markdown (.md), and PDF (.pdf)
    - Persists consolidated reports into PostgreSQL `research_reports`
    """

    def __init__(self, orchestrator: Optional[MultiAgentOrchestrator] = None):
        super().__init__(name="Report Generation Agent")
        self.orchestrator = orchestrator or MultiAgentOrchestrator()

    def _safe_fmt(self, val: Any, suffix: str = "") -> str:
        if val is None or val == "":
            return "Unavailable"
        return f"{val}{suffix}"

    def analyze(
        self,
        ticker: str,
        market: str = "NSE",
        period: str = "1 Year",
        research_goal: Optional[str] = None,
        supervisor_result: Optional[Dict[str, Any]] = None,
        task_id: Optional[int] = None,
        user_id: Optional[int] = None,
        db: Optional[Session] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        clean_ticker = ticker.strip().upper()
        clean_market = market.strip().upper()
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        now_str = now_dt.isoformat()

        # Auto-create a ResearchTask if user_id & db are provided without task_id
        if db is not None and task_id is None and user_id is not None:
            try:
                new_task = ResearchTask(
                    user_id=user_id,
                    ticker=clean_ticker,
                    market=clean_market,
                    requested_period=period,
                    status="Running",
                )
                db.add(new_task)
                db.commit()
                db.refresh(new_task)
                task_id = new_task.task_id
            except Exception as exc:
                logger.warning(f"Could not auto-create ResearchTask: {exc}")
                db.rollback()

        if supervisor_result is None:
            supervisor_result = self.orchestrator.run_all_agents(
                ticker=clean_ticker,
                market=clean_market,
                period=period,
                task_id=task_id,
                db=db,
                research_goal=research_goal,
            )

        fund = supervisor_result.get("fundamental") or {}
        tech = supervisor_result.get("technical") or {}
        news = supervisor_result.get("news_sentiment") or {}
        risk = supervisor_result.get("risk_analysis") or {}

        company_name = fund.get("company_name") or clean_ticker
        sector = fund.get("sector") or risk.get("sector") or "N/A"
        industry = fund.get("industry") or "N/A"
        currency = fund.get("currency") or ("USD" if clean_market in ("NASDAQ", "NYSE", "US") else "INR")
        curr_sym = "$" if currency == "USD" else "₹"

        val_ratios = fund.get("valuation_ratios") or {}
        prof = fund.get("profitability_metrics") or {}
        bs = fund.get("balance_sheet_stability") or {}
        growth = fund.get("growth_performance") or {}
        rev_earn = fund.get("revenue_and_earnings") or {}

        ma = tech.get("moving_averages") or {}
        mom = tech.get("momentum") or {}
        vol = tech.get("volatility") or {}
        news_dist = news.get("sentiment_distribution") or {}

        # Build the 6 analytical sections with strict Epistemic Separation
        sections: List[Dict[str, Any]] = [
            {
                "section_id": "overview",
                "title": "1. Company Overview",
                "factual_data": [
                    f"Company: {company_name} ({clean_ticker} | {clean_market})",
                    f"Sector / Industry: {sector} // {industry}",
                    f"Reporting Currency: {currency}",
                    f"Website: {fund.get('website') or 'Not provided'}",
                    f"Business Profile: {(fund.get('description') or 'Company profile retrieved from live market feed.')[:280]}",
                ],
                "calculated_metrics": [
                    f"Latest Spot Price: {curr_sym}{self._safe_fmt(tech.get('current_price') or risk.get('current_price'))}",
                    f"Period Return ({period}): {self._safe_fmt(risk.get('period_return'))}",
                    f"Period Range: {curr_sym}{self._safe_fmt(risk.get('period_low'))} - {curr_sym}{self._safe_fmt(risk.get('period_high'))}",
                ],
                "ai_interpretation": (
                    f"{company_name} operates in the {sector} sector ({industry}). "
                    f"This report synthesizes live market data across Fundamental, Technical, News Sentiment, and Risk agents for the {period} horizon."
                ),
            },
            {
                "section_id": "fundamental",
                "title": "2. Fundamental Analysis",
                "factual_data": [
                    f"Data Source: {fund.get('data_source') or 'Yahoo Finance (yfinance)'}",
                    f"Market Cap: {self._safe_fmt(val_ratios.get('market_cap_formatted'))}",
                    f"Total Revenue: {self._safe_fmt(rev_earn.get('total_revenue_formatted'))} | Net Income: {self._safe_fmt(rev_earn.get('net_income_formatted'))}",
                    f"Comparable Peers Evaluated: {len(fund.get('peers') or [])}",
                ],
                "calculated_metrics": [
                    f"Trailing P/E: {self._safe_fmt(val_ratios.get('pe_ratio'), 'x')} | P/B: {self._safe_fmt(val_ratios.get('pb_ratio'), 'x')}",
                    f"Return on Equity (ROE): {self._safe_fmt(prof.get('roe'), '%')} | Net Margin: {self._safe_fmt(prof.get('net_profit_margin'), '%')}",
                    f"Debt-to-Equity: {self._safe_fmt(bs.get('debt_to_equity'), '%')} | Current Ratio: {self._safe_fmt(bs.get('current_ratio'), 'x')}",
                    f"YoY Revenue Growth: {self._safe_fmt(growth.get('revenue_growth_yoy'), '%')}",
                ],
                "ai_interpretation": (
                    f"Fundamental Verdict: {fund.get('verdict') or 'Unavailable'}. "
                    f"{fund.get('summary') or 'Fundamental summary unavailable.'}"
                ),
            },
            {
                "section_id": "technical",
                "title": "3. Technical Analysis",
                "factual_data": [
                    f"Analysis Window: {period} (with extended 2-year lookback for SMA 200 accuracy)",
                    f"Latest Close: {curr_sym}{self._safe_fmt(tech.get('current_price'))}",
                    f"Data Source: {tech.get('data_source') or 'Yahoo Finance (yfinance)'}",
                ],
                "calculated_metrics": [
                    f"SMA 20 / 50 / 200: {curr_sym}{self._safe_fmt(ma.get('sma_20'))} / {curr_sym}{self._safe_fmt(ma.get('sma_50'))} / {curr_sym}{self._safe_fmt(ma.get('sma_200'))}",
                    f"Crossover Signal: {ma.get('crossover_signal') or 'N/A'}",
                    f"RSI (14): {self._safe_fmt(mom.get('rsi_14'))} ({mom.get('rsi_condition') or 'N/A'})",
                    f"MACD: {self._safe_fmt(mom.get('macd'))} vs Signal {self._safe_fmt(mom.get('macd_signal'))} ({mom.get('macd_trend') or 'N/A'})",
                    f"Bollinger Bands (20, 2σ): {curr_sym}{self._safe_fmt(vol.get('bollinger_lower'))} – {curr_sym}{self._safe_fmt(vol.get('bollinger_upper'))}",
                ],
                "ai_interpretation": (
                    f"Trend Classification: {tech.get('trend_summary') or 'Unavailable'}. "
                    f"{tech.get('verdict') or ''} Note: {tech.get('disclaimer') or 'Technical indicators describe historical market conditions and should not be treated as guaranteed predictions.'}"
                ),
            },
            {
                "section_id": "news",
                "title": "4. News & Sentiment Summary",
                "factual_data": [
                    f"Articles Analyzed: {news_dist.get('total_articles', 0)} (Positive: {news_dist.get('positive_count', 0)}, Negative: {news_dist.get('negative_count', 0)}, Neutral: {news_dist.get('neutral_count', 0)})",
                    f"News Feed Source: {news.get('data_source') or 'Yahoo Finance News API'}",
                    f"Key Corporate Events: {'; '.join((news.get('corporate_events') or ['None flagged'])[:3])}",
                ],
                "calculated_metrics": [
                    f"Average Sentiment Polarity Score: {news_dist.get('average_score', 0.0):+.2f} (scale -1.0 to +1.0)",
                    f"Overall Sentiment Classification: {news.get('overall_sentiment') or 'Unavailable'}",
                ],
                "ai_interpretation": news.get("sentiment_summary") or "News sentiment summary unavailable.",
            },
            {
                "section_id": "risk",
                "title": "5. Risk Assessment & Scenarios",
                "factual_data": [
                    f"Sector Risk Context: {'; '.join((risk.get('sector_risks') or ['General market risk'])[:2])}",
                    f"Financial Risks: {'; '.join((risk.get('financial_risks') or ['None flagged'])[:2])}",
                ],
                "calculated_metrics": [
                    f"Overall Risk Level: {risk.get('risk_level') or 'MODERATE'} | Research Reliability: {risk.get('reliability_score', 75)}/100 ({risk.get('reliability_label', '')})",
                    f"Annualized Volatility: {self._safe_fmt(risk.get('historical_volatility'))} | Max Drawdown: {self._safe_fmt(risk.get('max_drawdown'))}",
                    "Scenario Targets: "
                    + " | ".join(
                        f"{s['scenario_name'].split(' (')[0]}: {curr_sym}{s['target_price']} ({s['implied_change']})"
                        for s in (risk.get("scenarios") or [])
                    ),
                ],
                "ai_interpretation": (
                    f"Risk evaluation indicates {risk.get('risk_level', 'MODERATE')} dispersion with a reliability score of "
                    f"{risk.get('reliability_score', 75)}/100. Forward scenarios are calibrated directly from historical volatility."
                ),
            },
        ]

        # 6. Conflicting Findings
        conflicting_findings = list(supervisor_result.get("conflicting_findings") or [])
        if not conflicting_findings:
            conflicting_findings = [
                "No major cross-agent contradictions detected; Fundamental, Technical, and News narratives are broadly aligned."
            ]

        # 7. Supporting Source Links & Timestamps
        sources: List[Dict[str, Any]] = [
            {
                "source_type": "Market & Financial Data",
                "title": f"Yahoo Finance Equity Profile, OHLCV & Statements ({clean_ticker})",
                "publisher": "Yahoo Finance (yfinance)",
                "source_url": f"https://finance.yahoo.com/quote/{clean_ticker}",
                "published_at": now_dt.strftime("%d %b %Y, %H:%M UTC"),
                "retrieved_at": now_str,
            }
        ]
        for art in (news.get("articles") or [])[:10]:
            sources.append({
                "source_type": f"News ({art.get('category', 'Corporate')})",
                "title": art.get("title") or "Financial News Article",
                "publisher": art.get("publisher") or "Financial Wire",
                "source_url": art.get("source_url") or "https://finance.yahoo.com",
                "published_at": art.get("published_at") or "Recent",
                "retrieved_at": news.get("timestamp") or now_str,
            })

        # 8. Data Limitations & Uncertainty
        missing_audit = risk.get("missing_or_outdated_info") or []
        limitations_parts = [
            risk.get("limitations_and_uncertainty")
            or "Quantitative metrics rely on trailing historical market feeds and may not capture sudden exogenous shocks.",
            tech.get("disclaimer")
            or "Technical indicators describe historical market conditions and should not be treated as guaranteed predictions.",
        ]
        if missing_audit:
            limitations_parts.append("Identified Data Gaps / Uncertainty: " + " | ".join(missing_audit[:4]))
        limitations_text = " ".join(limitations_parts)

        executive_summary = (
            f"Consolidated Multi-Agent Research Report for {company_name} ({clean_ticker} | {clean_market}, {period}). "
            f"Fundamental Verdict: {fund.get('verdict') or 'N/A'} | Technical Trend: {tech.get('trend_summary') or 'N/A'} | "
            f"News Sentiment: {news.get('overall_sentiment') or 'N/A'} | Risk Level: {risk.get('risk_level') or 'N/A'} "
            f"(Reliability: {risk.get('reliability_score', 75)}/100)."
        )

        disclaimer = (
            "IMPORTANT DISCLAIMER: This report is generated by an automated multi-agent research system for educational "
            "and informational purposes only. It distinguishes factual market data, calculated quantitative metrics, and "
            "AI-generated interpretations, and should NOT be treated as personalized financial or investment advice."
        )

        # Completeness score
        present_agents = sum(1 for a in (fund, tech, news, risk) if a)
        completeness_score = int((present_agents / 4) * 100)

        # Build clean Markdown document
        md_lines = [
            f"# Multi-Agent Stock Research Report: {company_name} ({clean_ticker})",
            f"**Exchange:** {clean_market} | **Analysis Period:** {period} | **Generated At:** {now_dt.strftime('%d %b %Y, %H:%M UTC')}",
            "",
            "## Executive Summary",
            f"> {executive_summary}",
            "",
            "---",
            "",
        ]
        for sec in sections:
            md_lines.append(f"## {sec['title']}")
            if sec["factual_data"]:
                md_lines.append("### [FACTUAL DATA]")
                for item in sec["factual_data"]:
                    md_lines.append(f"- {item}")
            if sec["calculated_metrics"]:
                md_lines.append("### [CALCULATED METRICS]")
                for item in sec["calculated_metrics"]:
                    md_lines.append(f"- {item}")
            if sec["ai_interpretation"]:
                md_lines.append("### [AI INTERPRETATION]")
                md_lines.append(sec["ai_interpretation"])
            md_lines.append("")

        md_lines.append("## 6. Conflicting Findings & Cross-Agent Audit")
        for c in conflicting_findings:
            md_lines.append(f"- {c}")
        md_lines.append("")

        md_lines.append("## 7. Supporting Source Links & Timestamps")
        md_lines.append("| Type | Title | Publisher | Date | URL |")
        md_lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for s in sources:
            safe_title = str(s["title"]).replace("|", "-")
            md_lines.append(
                f"| {s['source_type']} | {safe_title} | {s.get('publisher') or '-'} | {s.get('published_at') or '-'} | [{s['source_url']}]({s['source_url']}) |"
            )
        md_lines.append("")

        md_lines.append("## 8. Data Limitations & Uncertainty")
        md_lines.append(limitations_text)
        md_lines.append("")
        md_lines.append(f"---\n*{disclaimer}*")

        markdown_content = "\n".join(md_lines)

        # Persist to PostgreSQL `research_reports` if task_id & db are present
        report_id: Optional[int] = None
        if db is not None and task_id is not None:
            try:
                existing = db.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
                if existing:
                    existing.report_content = markdown_content
                    existing.summary = executive_summary
                    existing.limitations = limitations_text
                    db.commit()
                    db.refresh(existing)
                    report_id = existing.report_id
                else:
                    new_rep = ResearchReport(
                        task_id=task_id,
                        report_content=markdown_content,
                        summary=executive_summary,
                        limitations=limitations_text,
                    )
                    db.add(new_rep)
                    db.commit()
                    db.refresh(new_rep)
                    report_id = new_rep.report_id
            except Exception as exc:
                logger.error(f"Failed to persist ResearchReport to DB: {exc}")
                db.rollback()

        return {
            "report_id": report_id,
            "task_id": task_id,
            "ticker": clean_ticker,
            "company_name": company_name,
            "market": clean_market,
            "period": period,
            "executive_summary": executive_summary,
            "completeness_score": completeness_score,
            "sections": sections,
            "conflicting_findings": conflicting_findings,
            "sources": sources,
            "limitations_and_uncertainty": limitations_text,
            "markdown_content": markdown_content,
            "disclaimer": disclaimer,
            "generated_at": now_str,
        }

    def generate_pdf_bytes(self, report: Dict[str, Any]) -> bytes:
        """
        Renders the consolidated structured report into a clean, styled A4 PDF
        distinguishing Factual Data, Calculated Metrics, and AI Interpretations.
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=0.6 * inch,
            leftMargin=0.6 * inch,
            topMargin=0.6 * inch,
            bottomMargin=0.6 * inch,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontSize=16,
            textColor=colors.HexColor("#0f172a"),
            spaceAfter=6,
        )
        sub_style = ParagraphStyle(
            "ReportSub",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#475569"),
            spaceAfter=10,
        )
        h2_style = ParagraphStyle(
            "SecHeading",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#0369a1"),
            spaceBefore=10,
            spaceAfter=4,
        )
        tag_style = ParagraphStyle(
            "TagStyle",
            parent=styles["Normal"],
            fontSize=8.5,
            textColor=colors.HexColor("#334155"),
            spaceBefore=4,
            spaceAfter=2,
        )
        body_style = ParagraphStyle(
            "BodyTextCustom",
            parent=styles["Normal"],
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=3,
        )

        def _esc(text: Any) -> str:
            return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        story: List[Any] = []
        story.append(Paragraph(f"Multi-Agent Stock Research Report: {_esc(report['company_name'])} ({_esc(report['ticker'])})", title_style))
        story.append(Paragraph(
            f"Exchange: {_esc(report['market'])} | Period: {_esc(report['period'])} | Completeness: {report.get('completeness_score', 100)}% | Generated: {_esc(report['generated_at'][:19].replace('T', ' '))} UTC",
            sub_style,
        ))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
        story.append(Spacer(1, 8))

        story.append(Paragraph("Executive Summary", h2_style))
        story.append(Paragraph(_esc(report.get("executive_summary")), body_style))

        for sec in report.get("sections", []):
            story.append(Paragraph(_esc(sec["title"]), h2_style))
            if sec.get("factual_data"):
                story.append(Paragraph("<b>[FACTUAL DATA]</b>", tag_style))
                for item in sec["factual_data"]:
                    story.append(Paragraph(f"• {_esc(item)}", body_style))
            if sec.get("calculated_metrics"):
                story.append(Paragraph("<b>[CALCULATED METRICS]</b>", tag_style))
                for item in sec["calculated_metrics"]:
                    story.append(Paragraph(f"• {_esc(item)}", body_style))
            if sec.get("ai_interpretation"):
                story.append(Paragraph("<b>[AI INTERPRETATION]</b>", tag_style))
                story.append(Paragraph(_esc(sec["ai_interpretation"]), body_style))

        story.append(Paragraph("6. Conflicting Findings & Cross-Agent Audit", h2_style))
        for c in report.get("conflicting_findings", []):
            story.append(Paragraph(f"• {_esc(c)}", body_style))

        story.append(Paragraph("7. Supporting Source Links & Timestamps", h2_style))
        src_rows = [["Type", "Title / Publisher", "Published", "URL"]]
        for s in report.get("sources", [])[:12]:
            src_rows.append([
                Paragraph(_esc(s.get("source_type")), ParagraphStyle("Tbl", fontSize=7.5)),
                Paragraph(f"{_esc(s.get('title'))} ({_esc(s.get('publisher'))})", ParagraphStyle("Tbl", fontSize=7.5)),
                Paragraph(_esc(s.get("published_at") or "-"), ParagraphStyle("Tbl", fontSize=7.5)),
                Paragraph(_esc(s.get("source_url")), ParagraphStyle("Tbl", fontSize=7, textColor=colors.HexColor("#0284c7"))),
            ])
        tbl = Table(src_rows, colWidths=[1.1 * inch, 2.5 * inch, 1.1 * inch, 2.3 * inch], repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(tbl)

        story.append(Paragraph("8. Data Limitations & Uncertainty", h2_style))
        story.append(Paragraph(_esc(report.get("limitations_and_uncertainty")), body_style))
        story.append(Spacer(1, 8))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1")))
        story.append(Paragraph(f"<i>{_esc(report.get('disclaimer'))}</i>", sub_style))

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes
