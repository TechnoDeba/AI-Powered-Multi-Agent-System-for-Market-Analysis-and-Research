import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db


@pytest.fixture(scope="module")
def client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_url = f"sqlite:///{db_path}"
    engine = create_engine(test_url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    engine.dispose()
    if os.path.exists(db_path):
        os.remove(db_path)


def test_health_and_evaluation_metrics_endpoints(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    metrics = client.get("/api/agents/evaluation-metrics")
    assert metrics.status_code == 200
    body = metrics.json()
    assert "task_completion_rate_pct" in body
    assert "agent_completion_rate_pct" in body
    assert "citation_coverage_pct" in body
    assert body["operational_cost_per_report_usd"] == 0.0


def test_auth_watchlist_preferences_and_research_history_flow(client):
    # 1. Register user
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Integration Test User",
            "email": "integration_test@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201

    # 2. Login & receive JWT
    login = client.post(
        "/api/auth/login",
        json={
            "email": "integration_test@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Preferences update & read
    pref_put = client.put(
        "/api/preferences",
        json={"market": "NASDAQ", "analysis_period": "6 Months"},
        headers=headers,
    )
    assert pref_put.status_code == 200
    assert pref_put.json()["market"] == "NASDAQ"

    # 4. Watchlist add, list, and delete
    wl_add = client.post(
        "/api/watchlist",
        json={"ticker": "AAPL", "company_name": "Apple Inc.", "market": "NASDAQ"},
        headers=headers,
    )
    assert wl_add.status_code == 201
    wl_list = client.get("/api/watchlist", headers=headers)
    assert wl_list.status_code == 200
    assert any(item["ticker"] == "AAPL" for item in wl_list.json())

    # 5. Start research task & fetch history + saved reports
    task_res = client.post(
        "/api/research/start",
        json={"ticker": "AAPL", "market": "NASDAQ", "requested_period": "6 Months"},
        headers=headers,
    )
    assert task_res.status_code == 201
    assert task_res.json()["ticker"] == "AAPL"

    hist_res = client.get("/api/research/history", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 1

    rep_res = client.get("/api/research/reports", headers=headers)
    assert rep_res.status_code == 200
    assert isinstance(rep_res.json(), list)
