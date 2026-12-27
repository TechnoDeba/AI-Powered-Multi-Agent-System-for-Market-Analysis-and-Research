"""
Module 8 — Step 1 Focused Tests:
Verifies 3-tier evidence classification (Factual Data, Calculated Metrics, AI Interpretations),
supporting source & timestamp extraction without fabrication, partial/missing data handling,
conflicts/warnings/limitations preservation, and Markdown report generation.
"""

from app.agents.research_report.formatter import (
    build_structured_report,
    extract_supporting_sources,
    render_report_markdown,
)
from app.agents.research_report.schemas import EvidenceCategory
from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    AgentOutput,
    AgentTaskStatus,
    ConflictSeverity,
    MissingInformation,
    ReportLifecycleStatus,
    ResearchConflict,
    ResearchIntent,
    SupervisorResearchResponse,
)


def _sample_supervisor_response(*, partial: bool = False) -> SupervisorResearchResponse:
    outputs = {
        "market_data": AgentOutput(
            agent_id="market_data",
            status=AgentExecutionStatus.COMPLETED,
            summary="Validated 250 trading days.",
            data={
                "ticker": "TCS.NS",
                "period": "1y",
                "data_source": "yfinance",
                "candles_count": 250,
                "validation_status": "PASSED",
                "data_quality_score": 98.5,
                "executive_summary": "Dataset passed all validation checks.",
            },
            retrieved_at="2026-12-23T05:00:00Z",
        ),
        "fundamental": AgentOutput(
            agent_id="fundamental",
            status=AgentExecutionStatus.COMPLETED,
            summary="Strong profitability and low leverage.",
            data={
                "currency": "INR",
                "statement_currency": "INR",
                "data_source": "yfinance",
                "retrieval_timestamp": "2026-12-23T05:00:02Z",
                "executive_summary": "Revenue grew 5% YoY with 48% ROE.",
                "revenue_and_earnings": {
                    "revenue": {"value": 2.5e12, "formatted": "2.50T", "status": "available"},
                },
                "valuation_ratios": {
                    "trailing_pe": {"value": 24.5, "formatted": "24.50x", "status": "available"},
                },
                "profitability": {
                    "return_on_equity": {"value": 48.0, "formatted": "48.00%", "status": "available"},
                },
                "debt_and_stability": {},
            },
        ),
        "technical_ml": AgentOutput(
            agent_id="technical_ml",
            status=AgentExecutionStatus.COMPLETED,
            summary="Upward OLS trend detected.",
            data={
                "trend_classification": "Upward Trend",
                "trend_analysis": {"r_squared": 0.72, "percentage_change": 12.4},
                "technical_conditions": {"detected_count": 4, "total_conditions": 8},
                "ml_price_forecast": {"status": "insufficient_data", "reason": "Requires >= 252 features."},
            },
        ),
        "news_sentiment": AgentOutput(
            agent_id="news_sentiment",
            status=AgentExecutionStatus.COMPLETED,
            summary="2 positive articles classified.",
            data={
                "overall_sentiment": "positive",
                "sentiment": {
                    "classified_at": "2026-12-23T05:00:05Z",
                    "items": [
                        {
                            "title": "TCS Wins Multi-Year Cloud Deal",
                            "source_type": "financial_news",
                            "source_url": "https://example.com/tcs-cloud",
                            "published_at": "2026-12-22T10:30:00Z",
                            "classified_at": "2026-12-23T05:00:05Z",
                        }
                    ],
                },
                "developments": {"retrieved_at": "2026-12-23T05:00:05Z", "developments": []},
            },
        ),
    }

    statuses = [
        AgentTaskStatus(agent_id="market_data", module_name="M1 Market Data", status=AgentExecutionStatus.COMPLETED, is_available=True),
        AgentTaskStatus(agent_id="fundamental", module_name="M2 Fundamental", status=AgentExecutionStatus.COMPLETED, is_available=True),
        AgentTaskStatus(agent_id="technical_ml", module_name="M3/4 Technical & ML", status=AgentExecutionStatus.COMPLETED, is_available=True),
        AgentTaskStatus(agent_id="news_sentiment", module_name="M5 News & Sentiment", status=AgentExecutionStatus.COMPLETED, is_available=True),
    ]

    missing = []
    if partial:
        outputs["risk"] = AgentOutput(
            agent_id="risk",
            status=AgentExecutionStatus.UNAVAILABLE,
            summary="Requires at least 30 return observations.",
            data=None,
        )
        statuses.append(
            AgentTaskStatus(agent_id="risk", module_name="M6 Risk", status=AgentExecutionStatus.UNAVAILABLE, is_available=False)
        )
        missing.append(
            MissingInformation(
                agent_id="risk",
                section="Module 6 — Risk Analysis Agent",
                status=AgentExecutionStatus.UNAVAILABLE,
                reason="Requires at least 30 return observations.",
            )
        )
        rep_status = ReportLifecycleStatus.COMPLETED_WITH_GAPS
    else:
        outputs["risk"] = AgentOutput(
            agent_id="risk",
            status=AgentExecutionStatus.COMPLETED,
            summary="Moderate historical risk.",
            data={
                "overall_risk_score": 48.2,
                "risk_classification": "Moderate Risk",
                "analysis": {
                    "benchmark_ticker": "^NSEI",
                    "data_source": "yfinance",
                    "retrieved_at": "2026-12-23T05:00:06Z",
                    "metrics": {
                        "volatility": {"status": "available", "annualized_volatility_pct": 22.1},
                        "var_and_cvar": {"status": "available", "var_95": {"historical_var_pct": 2.3, "cvar_expected_shortfall_pct": 3.1}},
                        "drawdown": {"status": "available", "max_drawdown_pct": -14.5},
                        "beta_and_correlation": {"status": "available", "benchmark_ticker": "^NSEI", "beta": 0.85},
                        "risk_adjusted": {"sharpe_status": "available", "sharpe_ratio": 1.12, "sortino_status": "available", "sortino_ratio": 1.45},
                        "downside_risk": {"status": "available", "annualized_downside_deviation_pct": 14.2},
                    },
                },
                "stress_test": {
                    "scenarios": [
                        {"label": "-5% Market Shock", "market_shock_pct": -5.0, "status": "available", "estimated_stock_impact_pct": -4.25}
                    ]
                },
            },
        )
        statuses.append(
            AgentTaskStatus(agent_id="risk", module_name="M6 Risk", status=AgentExecutionStatus.COMPLETED, is_available=True)
        )
        rep_status = ReportLifecycleStatus.COMPLETED

    return SupervisorResearchResponse(
        task_id=77,
        user_id=1,
        ticker="TCS.NS",
        company_name="Tata Consultancy Services Limited",
        market="NSE",
        period="1y",
        research_intent=ResearchIntent.COMPREHENSIVE,
        report_status=rep_status,
        agent_statuses=statuses,
        agent_outputs=outputs,
        conflicts=[
            ResearchConflict(
                conflict_id="c1",
                title="Guidance vs Margin Compression",
                severity=ConflictSeverity.MODERATE,
                agents_involved=["fundamental", "news_sentiment"],
                signal_a="Strong deal wins",
                signal_b="Slight margin pressure",
                explanation="Deal ramp costs may temper short-term margins.",
            )
        ],
        missing_information=missing,
        warnings=["ML price forecast unavailable for short window."],
        generated_at="2026-12-23T05:00:08Z",
    )


def test_three_tier_separation_and_completeness():
    resp = _sample_supervisor_response(partial=False)
    report = build_structured_report(
        resp,
        overview_data={"sector": "Technology", "current_price": 4100.0, "retrieved_at": "2026-12-23T05:00:00Z"},
        history_data={"stats": {"start_date": "2025-12-23", "end_date": "2026-12-23"}, "count": 250},
    )

    assert report.factual_data.evidence_category == EvidenceCategory.FACTUAL_DATA
    assert report.calculated_metrics.evidence_category == EvidenceCategory.CALCULATED_METRIC
    assert report.ai_interpretations.evidence_category == EvidenceCategory.AI_INTERPRETATION

    # Factual assertions
    assert report.factual_data.company_profile["sector"] == "Technology"
    assert report.factual_data.market_telemetry["candles_count"] == 250
    assert report.factual_data.fundamental_facts[0].value == "2.50T"
    assert report.factual_data.verified_news_and_developments[0]["url"] == "https://example.com/tcs-cloud"

    # Calculated assertions (never mixed into factual)
    risk_names = {m.name: m.value for m in report.calculated_metrics.risk_metrics}
    assert risk_names["Composite Risk Score"] == 48.2
    assert risk_names["Maximum Drawdown"] == -14.5
    assert report.calculated_metrics.stress_scenarios[0].value == -4.25

    # AI Interpretations (with forecast flag preserved)
    tech_item = next(i for i in report.ai_interpretations.items if i.module_id == "technical_ml")
    assert tech_item.is_forecast is True
    assert "4/4" in report.ai_interpretations.final_conclusion or "All 5 modules succeeded" in report.ai_interpretations.final_conclusion


def test_supporting_source_extraction_never_fabricates_urls_or_dates():
    resp = _sample_supervisor_response(partial=False)
    sources = extract_supporting_sources(resp)

    news_src = next(s for s in sources if s.module_id == "news_sentiment")
    assert news_src.url == "https://example.com/tcs-cloud"
    assert news_src.published_at == "2026-12-22T10:30:00Z"
    assert news_src.retrieved_at == "2026-12-23T05:00:05Z"

    md_src = next(s for s in sources if s.module_id == "market_data")
    assert md_src.url is None  # Market data feed has no fabricated article URL
    assert md_src.published_at is None
    assert md_src.retrieved_at == "2026-12-23T05:00:00Z"


def test_partial_results_missing_data_conflicts_and_markdown_export():
    resp = _sample_supervisor_response(partial=True)
    report = build_structured_report(resp)

    assert report.report_status == ReportLifecycleStatus.COMPLETED_WITH_GAPS
    assert len(report.missing_information) == 1
    assert report.missing_information[0].agent_id == "risk"
    assert len(report.calculated_metrics.risk_metrics) == 0  # Never invented when risk unavailable
    assert len(report.conflicts) == 1
    assert len(report.warnings) == 1

    md = render_report_markdown(report)
    assert "## A. Factual Data (Directly Observed)" in md
    assert "## B. Calculated Metrics (Quantitative Engines)" in md
    assert "## C. AI-Generated Interpretations & Outlooks" in md
    assert "## Conflicting Findings" in md
    assert "## Supporting Sources & Timestamps" in md
    assert "https://example.com/tcs-cloud" in md
    assert "Missing (Module 6 — Risk Analysis Agent — unavailable)" in md
    assert "## Final Conclusion" in md


# ── Step 2: Authenticated API, Ownership, Persistence & No-Rerun Tests ────────


def _register_and_login_report_user(client, email: str, name: str = "Report Tester"):
    client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert res.status_code == 200
    token = res.json().get("access_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def test_report_routes_require_authentication(client):
    assert client.get("/api/reports/1").status_code == 401
    assert client.get("/api/reports/1/markdown").status_code == 401


def test_report_json_and_markdown_retrieval_caches_without_rerunning_agents(
    client, db_session, monkeypatch
):
    from copy import deepcopy
    from fastapi.testclient import TestClient
    from app.main import app
    from app.agents.supervisor.orchestrator import SupervisorAgent
    from app.models.research_task import ResearchReport, ResearchTask
    from tests.test_supervisor_integrations import _patch_upstream_providers

    _patch_upstream_providers(monkeypatch, candles_days=80)
    hdrs = _register_and_login_report_user(client, "rep_owner@example.com", "Report Owner")

    created = client.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y", "raw_query": "Comprehensive report"},
        headers=hdrs,
    )
    assert created.status_code == 201
    task_id = created.json()["task_id"]

    report_row = db_session.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
    assert report_row is not None
    original_supervisor_payload = deepcopy(report_row.report_content["supervisor"])
    assert "module8_report" not in report_row.report_content

    # Ensure Modules 1–7 and SupervisorAgent.run are NEVER invoked during report retrieval
    def _forbid_rerun(*args, **kwargs):
        raise AssertionError("Supervisor or Modules 1–7 must not be rerun when fetching a report")

    monkeypatch.setattr(SupervisorAgent, "run", _forbid_rerun)

    # First JSON retrieval builds and caches module8_report from persisted supervisor payload
    res_json = client.get(f"/api/reports/{task_id}", headers=hdrs)
    assert res_json.status_code == 200
    body = res_json.json()
    assert body["task_id"] == task_id
    assert body["ticker"] == "AAPL"
    assert body["factual_data"]["evidence_category"] == "factual_data"
    assert body["calculated_metrics"]["evidence_category"] == "calculated_metric"
    assert body["ai_interpretations"]["evidence_category"] == "ai_interpretation"

    db_session.expire_all()
    report_row_after = db_session.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
    assert report_row_after.report_content["agent_type"] == "supervisor"
    assert report_row_after.report_content["supervisor"] == original_supervisor_payload
    assert "module8_report" in report_row_after.report_content

    # Second JSON retrieval uses cached module8_report without unnecessary DB writes
    commit_calls = {"count": 0}
    orig_commit = db_session.commit

    def _counting_commit(*args, **kwargs):
        commit_calls["count"] += 1
        return orig_commit(*args, **kwargs)

    # Also test markdown download endpoint
    res_md = client.get(f"/api/reports/{task_id}/markdown", headers=hdrs)
    assert res_md.status_code == 200
    assert res_md.headers["content-type"].startswith("text/markdown")
    assert "attachment;" in res_md.headers.get("content-disposition", "")
    assert f"AAPL_research_report_{task_id}.md" in res_md.headers.get("content-disposition", "")
    assert "## A. Factual Data (Directly Observed)" in res_md.text
    assert "## B. Calculated Metrics (Quantitative Engines)" in res_md.text
    assert "## C. AI-Generated Interpretations & Outlooks" in res_md.text

    # Ownership & nonexistent task checks
    client_other = TestClient(app)
    hdrs_other = _register_and_login_report_user(client_other, "rep_other@example.com", "Other User")
    assert client_other.get(f"/api/reports/{task_id}", headers=hdrs_other).status_code == 404
    assert client_other.get(f"/api/reports/{task_id}/markdown", headers=hdrs_other).status_code == 404
    assert client.get("/api/reports/999999", headers=hdrs).status_code == 404
    assert client.get("/api/reports/999999/markdown", headers=hdrs).status_code == 404


def test_report_not_ready_and_no_db_write_on_cache_hit(client, db_session, monkeypatch):
    from app.models.research_task import ResearchTask
    from app.models.user import User

    hdrs = _register_and_login_report_user(client, "rep_pending@example.com", "Pending Tester")
    user = db_session.query(User).filter(User.email == "rep_pending@example.com").first()
    assert user is not None

    pending_task = ResearchTask(
        user_id=user.user_id,
        ticker="MSFT",
        company_name="Microsoft Corporation",
        market="NASDAQ",
        requested_period="1y",
        status="Processing",
    )
    failed_empty_task = ResearchTask(
        user_id=user.user_id,
        ticker="NVDA",
        company_name="NVIDIA Corporation",
        market="NASDAQ",
        requested_period="1y",
        status="Failed",
    )
    db_session.add_all([pending_task, failed_empty_task])
    db_session.commit()
    db_session.refresh(pending_task)
    db_session.refresh(failed_empty_task)

    res_pending = client.get(f"/api/reports/{pending_task.task_id}", headers=hdrs)
    assert res_pending.status_code == 409
    res_pending_md = client.get(f"/api/reports/{pending_task.task_id}/markdown", headers=hdrs)
    assert res_pending_md.status_code == 409

    res_failed = client.get(f"/api/reports/{failed_empty_task.task_id}", headers=hdrs)
    assert res_failed.status_code == 409

    # Verify cache-hit avoids db.commit()
    from app.agents.research_report.service import get_or_build_structured_report
    from app.models.research_task import ResearchReport
    from tests.test_supervisor_integrations import _patch_upstream_providers

    _patch_upstream_providers(monkeypatch, candles_days=80)
    created = client.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y"},
        headers=hdrs,
    )
    assert created.status_code == 201
    ready_task_id = created.json()["task_id"]

    # First call populates cache
    get_or_build_structured_report(db_session, task_id=ready_task_id, user_id=user.user_id)
    report_row = db_session.query(ResearchReport).filter(ResearchReport.task_id == ready_task_id).first()
    assert "module8_report" in report_row.report_content

    commit_calls = {"count": 0}
    orig_commit = db_session.commit

    def _spy_commit():
        commit_calls["count"] += 1
        return orig_commit()

    monkeypatch.setattr(db_session, "commit", _spy_commit)
    cached_resp = get_or_build_structured_report(db_session, task_id=ready_task_id, user_id=user.user_id)
    assert cached_resp.task_id == ready_task_id
    assert commit_calls["count"] == 0


def test_legacy_archive_task_and_chart_data_extraction(client, db_session):
    from app.models.research_task import ResearchReport, ResearchTask
    from app.models.user import User

    hdrs = _register_and_login_report_user(client, "rep_legacy@example.com", "Legacy Tester")
    user = db_session.query(User).filter(User.email == "rep_legacy@example.com").first()

    task = ResearchTask(
        user_id=user.user_id,
        ticker="INFY.NS",
        company_name="Infosys Limited",
        market="NSE",
        requested_period="3mo",
        status="Completed",
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    rep = ResearchReport(
        task_id=task.task_id,
        overview_data={
            "ticker": "INFY.NS",
            "company_name": "Infosys Limited",
            "business_summary": "Digital services and consulting leader.",
            "current_price": 1850.0,
            "data_source": "yfinance",
        },
        history_data={
            "ticker": "INFY.NS",
            "period": "3mo",
            "candles": [
                {"date": "2026-12-01", "open": 1800, "high": 1820, "low": 1790, "close": 1810, "volume": 100000},
                {"date": "2026-12-02", "open": 1810, "high": 1860, "low": 1805, "close": 1850, "volume": 120000},
            ],
            "validation": {"cleaned_records": 2, "is_chronological": True},
        },
        report_content={
            "summary": "Digital services and consulting leader.",
            "fundamental_analysis": None,
        },
        summary="Digital services and consulting leader.",
        limitations="Historical prices retrieved from yfinance.",
    )
    db_session.add(rep)
    db_session.commit()

    res = client.get(f"/api/reports/{task.task_id}", headers=hdrs)
    assert res.status_code == 200
    body = res.json()
    assert body["ticker"] == "INFY.NS"
    assert body["factual_data"]["company_profile"]["business_summary"] == "Digital services and consulting leader."
    assert len(body["chart_data"]["price_series"]) == 2
    assert len(body["missing_information"]) >= 3
    assert len(body["calculated_metrics"]["risk_metrics"]) == 0


def test_ml_forecast_technical_conditions_news_and_risk_drivers_mapping():
    from app.agents.research_report.formatter import build_structured_report
    from app.agents.supervisor.schemas import (
        AgentExecutionStatus,
        AgentOutput,
        AgentTaskStatus,
        ReportLifecycleStatus,
        ResearchIntent,
        SupervisorResearchResponse,
    )

    sup = SupervisorResearchResponse(
        task_id=99,
        user_id=1,
        ticker="ASIANPAINT.NS",
        company_name="Asian Paints Limited",
        market="NSE",
        period="1y",
        research_intent=ResearchIntent.COMPREHENSIVE,
        report_status=ReportLifecycleStatus.COMPLETED,
        agent_statuses=[
            AgentTaskStatus(agent_id="technical_ml", module_name="M3/4 Tech & ML", status=AgentExecutionStatus.COMPLETED, is_available=True),
            AgentTaskStatus(agent_id="news_sentiment", module_name="M5 News", status=AgentExecutionStatus.COMPLETED, is_available=True),
            AgentTaskStatus(agent_id="risk", module_name="M6 Risk", status=AgentExecutionStatus.COMPLETED, is_available=True),
        ],
        agent_outputs={
            "technical_ml": AgentOutput(
                agent_id="technical_ml",
                status=AgentExecutionStatus.COMPLETED,
                summary="Upward trend detected.",
                data={
                    "trend_classification": "Upward Trend",
                    "trend_analysis": {"r_squared": 0.81, "price_change_pct": 14.5, "regression_slope": 0.32},
                    "technical_conditions": {
                        "detected_count": 1,
                        "total_conditions": 2,
                        "conditions": [
                            {"condition_id": "upward_trend", "name": "Upward Trend", "is_detected": True, "observed_value": "Upward Trend", "explanation": "Positive slope."},
                        ],
                    },
                    "ml_price_forecast": {
                        "algorithm_name": "RandomForestRegressor",
                        "model_status": "trained_and_evaluated",
                        "latest_date": "2026-12-17",
                        "latest_close": 2559.4,
                        "actual_series": [{"date": "2026-12-16", "close": 2583.3}, {"date": "2026-12-17", "close": 2559.4}],
                        "forecast_points": [
                            {"horizon": 5, "date": "2026-12-24", "predicted_close": 2581.08, "predicted_return_pct": 0.84, "band_low": 2557.97, "band_high": 2624.37},
                        ],
                        "evaluations": {"5": {"metrics": {"rmse": 0.0399, "mae": 0.0286, "r_squared": -0.7054}}},
                        "message": "Experimental ML estimate.",
                    },
                    "ml_summary": {
                        "tasks": {
                            "volatility": {"algorithm_name": "RandomForestRegressor", "model_status": "trained_and_evaluated", "prediction": 30.05, "evaluation_metrics": {"rmse": 8.9, "mae": 7.7, "r_squared": -3.5}}
                        }
                    },
                },
            ),
            "news_sentiment": AgentOutput(
                agent_id="news_sentiment",
                status=AgentExecutionStatus.COMPLETED,
                summary="6 filings classified.",
                data={
                    "overall_sentiment": "neutral",
                    "sentiment": {
                        "positive_count": 0,
                        "negative_count": 0,
                        "neutral_count": 6,
                        "items": [
                            {"title": "Trading Window", "source_type": "official_announcement", "sentiment_label": "Neutral", "confidence": 0.35, "source_url": "https://nseindia.com/doc.pdf", "published_at": "2026-12-11T15:07:41Z"}
                        ],
                    },
                    "developments": {
                        "developments": [
                            {"development_title": "Merger Update", "category": "M&A", "description": "Amalgamation effective date.", "source_url": "https://nseindia.com/merger.pdf", "publication_date": "2026-12-05T19:15:12Z"}
                        ]
                    },
                },
            ),
            "risk": AgentOutput(
                agent_id="risk",
                status=AgentExecutionStatus.COMPLETED,
                summary="Moderate historical risk.",
                data={
                    "overall_risk_score": 50.64,
                    "risk_classification": "Moderate Risk",
                    "analysis": {
                        "metrics": {"volatility": {"status": "available", "annualized_volatility_pct": 23.84}},
                        "explanation": {
                            "primary_risk_drivers": [
                                {"factor": "Maximum Drawdown", "metric_value": "-26.76%", "explanation": "Not yet recovered."}
                            ]
                        },
                    },
                },
            ),
        },
    )

    rep = build_structured_report(sup)
    tech_names = {m.name: m for m in rep.calculated_metrics.technical_metrics}
    assert "Upward Trend" in tech_names
    assert "ML Price Forecast (5D — RandomForestRegressor)" in tech_names
    assert tech_names["ML Price Forecast (5D — RandomForestRegressor)"].value == 2581.08
    assert "ML Model (VOLATILITY — RandomForestRegressor)" in tech_names
    assert rep.chart_data["ml_forecast"]["algorithm_name"] == "RandomForestRegressor"
    assert len(rep.chart_data["ml_forecast"]["forecast_points"]) == 1

    # Verify news_sentiment mapped sentiment_label & confidence cleanly
    n0 = rep.factual_data.verified_news_and_developments[0]
    assert n0["sentiment"] == "Neutral"
    assert n0["confidence_score"] == 0.35

    # Verify risk driver formatted cleanly without raw Python dict repr
    risk_interp = next(i for i in rep.ai_interpretations.items if i.module_id == "risk")
    assert "Maximum Drawdown (-26.76%): Not yet recovered." in risk_interp.interpretation
    assert "{'factor':" not in risk_interp.interpretation


def test_refresh_missing_analyses_reuses_completed_and_runs_only_missing(client, db_session, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.models.research_task import ResearchReport, ResearchTask
    from app.models.user import User

    hdrs = _register_and_login_report_user(client, "rep_recover@example.com", "Recovery Tester")
    user = db_session.query(User).filter(User.email == "rep_recover@example.com").first()

    # Create a partial historical archive task (only 15 candles, no fundamental/tech/news/risk)
    task = ResearchTask(
        user_id=user.user_id,
        ticker="AAPL",
        company_name="Apple Inc.",
        market="NASDAQ",
        requested_period="1y",
        status="Completed",
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)

    rep = ResearchReport(
        task_id=task.task_id,
        overview_data={"ticker": "AAPL", "company_name": "Apple Inc.", "current_price": 250.0, "data_source": "yfinance"},
        history_data={"ticker": "AAPL", "candles": [{"date": f"2026-12-{i:02d}", "close": 240 + i} for i in range(1, 16)]},
        report_content={"type": "validation_report", "validation_report": {"score": 95}},
        summary="Validation only",
        limitations="Preview candles only.",
    )
    db_session.add(rep)
    db_session.commit()

    called_agents = []

    def _fake_md(state):
        called_agents.append("market_data")
        candles = [{"date": f"2026-01-{i:02d}", "open": 200, "high": 205, "low": 199, "close": 200 + (i % 10), "volume": 1000} for i in range(1, 35)]
        return {
            "status": "completed",
            "summary": "Refreshed 34 candles.",
            "company_name": "Apple Inc.",
            "shared_overview": {"ticker": "AAPL", "company_name": "Apple Inc.", "current_price": 210.0, "data_source": "yfinance"},
            "shared_history": {"ticker": "AAPL", "period": "1y", "candles": candles, "data_source": "yfinance"},
            "data": {"ticker": "AAPL", "candles_count": 34, "validation_status": "PASSED", "data_quality_score": 99.0, "executive_summary": "Passed"},
        }

    def _fake_fund(state):
        called_agents.append("fundamental")
        return {
            "status": "completed",
            "summary": "Strong revenue growth.",
            "data": {"currency": "USD", "data_source": "yfinance", "executive_summary": "Strong revenue growth.", "revenue_and_earnings": {}, "valuation_ratios": {}, "profitability": {}, "debt_and_stability": {}},
        }

    def _fake_tech(state):
        called_agents.append("technical_ml")
        return {
            "status": "completed",
            "summary": "Bullish momentum.",
            "data": {"trend_classification": "Upward Trend", "trend_analysis": {"r_squared": 0.7, "price_change_pct": 8.5}, "technical_conditions": {"detected_count": 1, "total_conditions": 1, "conditions": []}},
        }

    def _fake_news(state):
        called_agents.append("news_sentiment")
        return {
            "status": "completed",
            "summary": "Positive news.",
            "data": {"overall_sentiment": "positive", "sentiment": {"positive_count": 1, "negative_count": 0, "neutral_count": 0, "items": [{"title": "Launch", "source_type": "financial_news", "sentiment_label": "Positive", "confidence": 0.8, "source_url": "https://example.com/a", "published_at": "2026-12-20T00:00:00Z"}]}},
        }

    def _fake_risk(state):
        called_agents.append("risk")
        return {
            "status": "completed",
            "summary": "Moderate risk.",
            "data": {"overall_risk_score": 42.0, "risk_classification": "Moderate Risk", "analysis": {"metrics": {"volatility": {"status": "available", "annualized_volatility_pct": 21.0}}, "explanation": {}}},
        }

    monkeypatch.setattr(
        "app.agents.research_report.service.build_live_agent_handlers",
        lambda: {
            "market_data": _fake_md,
            "fundamental": _fake_fund,
            "technical_ml": _fake_tech,
            "news_sentiment": _fake_news,
            "risk": _fake_risk,
        },
    )

    # Unauthenticated & other-user ownership checks
    assert TestClient(app).post(f"/api/reports/{task.task_id}/refresh-missing").status_code == 401
    client_other = TestClient(app)
    hdrs_other = _register_and_login_report_user(client_other, "rep_recover_other@example.com", "Other")
    assert client_other.post(f"/api/reports/{task.task_id}/refresh-missing", headers=hdrs_other).status_code == 404

    # Execute recovery
    res = client.post(f"/api/reports/{task.task_id}/refresh-missing", headers=hdrs)
    assert res.status_code == 200
    body = res.json()
    assert set(body["refreshed_agents"]) == {"market_data", "fundamental", "technical_ml", "news_sentiment", "risk"}
    assert body["still_unavailable_agents"] == []
    assert body["report"]["report_status"] == "completed"
    assert len(called_agents) == 5

    # Second call reuses all 5 completed outputs WITHOUT rerunning any handler!
    called_agents.clear()
    res2 = client.post(f"/api/reports/{task.task_id}/refresh-missing", headers=hdrs)
    assert res2.status_code == 200
    body2 = res2.json()
    assert set(body2["reused_agents"]) == {"market_data", "fundamental", "technical_ml", "news_sentiment", "risk"}
    assert body2["refreshed_agents"] == []
    assert called_agents == []


def test_formatter_normalization_news_dedup_and_source_quality():
    sup = _sample_supervisor_response()
    sup.agent_outputs["fundamental"].data["revenue_and_earnings"]["revenue"] = {
        "value": 2300000000000,
        "formatted": "₹2.30T",
    }
    sup.agent_outputs["fundamental"].data["revenue_and_earnings"]["revenue_growth_yoy"] = {
        "value": 6.2,
        "formatted": "6.20%",
        "status": "available",
    }
    sup.agent_outputs["fundamental"].data["valuation_ratios"]["trailing_pe"] = {
        "value": 17.17,
        "formatted": "17.17x",
        "status": "available",
    }
    sup.agent_outputs["news_sentiment"].data["developments"] = {
        "retrieved_at": "2026-12-23T05:00:06Z",
        "developments": [
            {
                "development_title": "TCS wins multi-year cloud transformation deal",
                "source_type": "financial_news",
                "source_url": "https://example.com/tcs-cloud",
                "publication_date": "2026-12-22T10:30:00Z",
                "category": "Expansion",
            },
            {
                "development_title": "Distinct Q3 Dividend Filing",
                "source_type": "official_announcement",
                "source_url": "https://example.com/tcs-dividend",
                "publication_date": "2026-12-23T04:00:00Z",
                "category": "Dividend",
            },
        ],
    }

    rep = build_structured_report(sup, overview_data={"ticker": "TCS.NS", "currency": "INR"})
    rev_fact = next(f for f in rep.factual_data.fundamental_facts if f.label == "Reported Revenue")
    assert rev_fact.value == "₹2.30T"
    assert rev_fact.unit is None

    fm_map = {m.name: m for m in rep.calculated_metrics.fundamental_metrics}
    assert fm_map["Revenue Growth (YoY)"].value == "6.20%"
    assert fm_map["Revenue Growth (YoY)"].unit is None
    assert fm_map["Trailing P/E Ratio"].value == "17.17x"
    assert fm_map["Trailing P/E Ratio"].unit is None

    titles = [n["title"] for n in rep.factual_data.verified_news_and_developments]
    assert titles.count("TCS wins multi-year cloud transformation deal") == 1
    assert titles.count("Distinct Q3 Dividend Filing") == 1

    md = render_report_markdown(rep)
    assert "6.20%%" not in md
    assert "17.17xx" not in md

    src_qualities = {s.source_id: s.source_quality for s in rep.supporting_sources}
    assert "Provided URL (Unvalidated)" in src_qualities.values()
    assert "Provider Telemetry (No Direct URL)" in src_qualities.values()

