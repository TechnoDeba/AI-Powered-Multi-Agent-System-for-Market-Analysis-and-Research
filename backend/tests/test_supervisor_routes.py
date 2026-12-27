"""
Module 7 — Step 5 API & Persistence Tests:
Verifies authenticated /api/supervisor endpoints, PostgreSQL/SQLite ResearchTask
and ResearchReport persistence, ownership isolation, error sanitization, and
partial/failed research handling.
"""

from fastapi.testclient import TestClient

from app.main import app
from app.agents.news_sentiment.providers import NewsProviderError
from app.agents.supervisor.schemas import ReportLifecycleStatus
from app.models.research_task import ResearchReport, ResearchTask
from tests.test_supervisor_integrations import _patch_upstream_providers


def _register_and_login(client, email: str, name: str = "Supervisor Tester"):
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


def test_supervisor_routes_require_authentication(client):
    assert client.post("/api/supervisor/research", json={"ticker": "AAPL"}).status_code == 401
    assert client.get("/api/supervisor/tasks").status_code == 401
    assert client.get("/api/supervisor/tasks/1").status_code == 401
    assert client.get("/api/supervisor/tasks/1/report").status_code == 401


def test_supervisor_research_persistence_listing_and_report_retrieval(client, db_session, monkeypatch):
    _patch_upstream_providers(monkeypatch, candles_days=80)
    hdrs = _register_and_login(client, "sup_user_a@example.com", "User A")

    res = client.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y", "raw_query": "Full analysis"},
        headers=hdrs,
    )
    assert res.status_code == 201
    body = res.json()
    task_id = body["task_id"]
    assert task_id is not None
    assert body["ticker"] == "AAPL"
    assert body["report_status"] == ReportLifecycleStatus.COMPLETED.value
    assert body["final_report"] is not None
    assert len(body["agent_statuses"]) == 5

    # Verify DB models ResearchTask and ResearchReport persisted
    task_row = db_session.query(ResearchTask).filter(ResearchTask.task_id == task_id).first()
    report_row = db_session.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
    assert task_row is not None and task_row.status == "Completed"
    assert task_row.completed_at is not None
    assert report_row is not None
    assert report_row.report_content["agent_type"] == "supervisor"

    # List tasks
    list_res = client.get("/api/supervisor/tasks", headers=hdrs)
    assert list_res.status_code == 200
    assert any(item["task_id"] == task_id and item["progress_pct"] == 100.0 for item in list_res.json())

    # Get single task progress
    prog_res = client.get(f"/api/supervisor/tasks/{task_id}", headers=hdrs)
    assert prog_res.status_code == 200
    assert prog_res.json()["completed_agents"] == 5

    # Get full report
    rep_res = client.get(f"/api/supervisor/tasks/{task_id}/report", headers=hdrs)
    assert rep_res.status_code == 200
    assert rep_res.json()["ticker"] == "AAPL"
    assert rep_res.json()["final_report"]["ticker"] == "AAPL"


def test_supervisor_task_ownership_isolation(monkeypatch):
    _patch_upstream_providers(monkeypatch, candles_days=80)
    client_a = TestClient(app)
    client_b = TestClient(app)
    hdrs_a = _register_and_login(client_a, "sup_owner_a@example.com", "Owner A")
    hdrs_b = _register_and_login(client_b, "sup_other_b@example.com", "Other B")

    created = client_a.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y"},
        headers=hdrs_a,
    )
    assert created.status_code == 201
    task_id = created.json()["task_id"]

    # User B must not see User A's task in listing or detail/report endpoints (404)
    list_b = client_b.get("/api/supervisor/tasks", headers=hdrs_b)
    assert list_b.status_code == 200
    assert all(item["task_id"] != task_id for item in list_b.json())

    assert client_b.get(f"/api/supervisor/tasks/{task_id}", headers=hdrs_b).status_code == 404
    assert client_b.get(f"/api/supervisor/tasks/{task_id}/report", headers=hdrs_b).status_code == 404


def test_supervisor_partial_completion_persisted_honestly(client, db_session, monkeypatch):
    _patch_upstream_providers(
        monkeypatch,
        candles_days=80,
        news_side_effect=lambda: NewsProviderError("Upstream news 503"),
    )
    hdrs = _register_and_login(client, "sup_partial@example.com", "Partial Tester")

    res = client.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y", "max_retries": 1},
        headers=hdrs,
    )
    assert res.status_code == 201
    body = res.json()
    assert body["report_status"] == ReportLifecycleStatus.COMPLETED_WITH_GAPS.value
    assert any(m["agent_id"] == "news_sentiment" for m in body["missing_information"])
    news_status = next(a for a in body["agent_statuses"] if a["agent_id"] == "news_sentiment")
    assert news_status["status"] == "failed"
    assert news_status["retry_count"] == 1


def test_supervisor_invalid_request_and_failed_run_never_completed(client, db_session, monkeypatch):
    hdrs = _register_and_login(client, "sup_invalid@example.com", "Invalid Tester")

    # 1. Pydantic 422 on invalid ticker/period
    bad = client.post(
        "/api/supervisor/research",
        json={"ticker": "BAD$$$", "period": "10y"},
        headers=hdrs,
    )
    assert bad.status_code == 422

    # 2. All agents fail -> ResearchTask must be recorded as Failed (never Completed)
    def _all_fail(*args, **kwargs):
        return {
            "ticker": "AAPL",
            "company_name": "AAPL",
            "market": "NASDAQ",
            "period": "1y",
            "research_intent": "risk",
            "selected_agents": ["market_data", "risk"],
            "research_plan": [],
            "agent_status": {"market_data": "failed", "risk": "skipped"},
            "retry_counts": {"market_data": 0, "risk": 0},
            "max_retries": 2,
            "agent_outputs": {},
            "validation_errors": {},
            "conflicts": [],
            "missing_information": [],
            "warnings": ["Critical failure"],
            "final_report": {"ticker": "AAPL"},
            "report_status": "failed",
        }

    monkeypatch.setattr("app.agents.supervisor.service._default_supervisor_agent.run", _all_fail)
    res = client.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y", "research_intent": "risk"},
        headers=hdrs,
    )
    assert res.status_code == 201
    assert res.json()["report_status"] == "failed"
    task_row = db_session.query(ResearchTask).filter(ResearchTask.task_id == res.json()["task_id"]).first()
    assert task_row.status == "Failed"


def test_supervisor_persistence_failure_returns_sanitized_500(client, monkeypatch):
    hdrs = _register_and_login(client, "sup_dbfail@example.com", "DB Fail Tester")

    def _boom(*args, **kwargs):
        raise RuntimeError("SECRET_DB_CONNECTION_STRING_LEAK")

    monkeypatch.setattr("app.agents.supervisor.service._default_supervisor_agent.run", _boom)
    res = client.post(
        "/api/supervisor/research",
        json={"ticker": "AAPL", "period": "1y"},
        headers=hdrs,
    )
    assert res.status_code == 500
    assert "SECRET_DB_CONNECTION_STRING_LEAK" not in res.text
    assert res.json()["detail"] == "Failed to execute or persist supervisor research task."
