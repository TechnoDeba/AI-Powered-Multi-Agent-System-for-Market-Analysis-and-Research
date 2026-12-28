"""API tests for research history and the dashboard figures.

Most tests insert tasks directly into the database, because only ownership,
ordering, filters and counts matter. The last group uses real runs.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import ResearchTask, User
from tests.conftest import API, auth_headers_for

URL = f"{API}/research/history"


def create_tasks(db_session, email, tickers):
    user = db_session.scalar(select(User).where(User.email == email))
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for index, ticker in enumerate(tickers):
        db_session.add(
            ResearchTask(
                user_id=user.user_id,
                ticker=ticker,
                market="NSE",
                requested_period="1Y",
                created_at=start + timedelta(hours=index),
            )
        )
    db_session.commit()


def test_history_is_empty_for_new_user(client, auth_headers):
    response = client.get(URL, headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_history_lists_own_tasks_newest_first(client, auth_headers, db_session):
    create_tasks(db_session, "alice@example.com", ["INFY", "TCS", "WIPRO"])
    body = client.get(URL, headers=auth_headers).json()
    assert body["total"] == 3
    assert [t["ticker"] for t in body["items"]] == ["WIPRO", "TCS", "INFY"]
    assert body["items"][0]["status"] == "pending"
    assert body["items"][0]["completed_at"] is None


def test_history_pagination(client, auth_headers, db_session):
    create_tasks(db_session, "alice@example.com", [f"T{i}" for i in range(5)])
    body = client.get(URL, headers=auth_headers, params={"limit": 2, "offset": 2}).json()
    assert body["total"] == 5
    assert [t["ticker"] for t in body["items"]] == ["T2", "T1"]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_history_rejects_invalid_pagination(client, auth_headers, params):
    assert client.get(URL, headers=auth_headers, params=params).status_code == 422


def test_history_is_private_to_each_user(client, auth_headers, db_session):
    auth_headers_for(client, email="bob@example.com")
    create_tasks(db_session, "bob@example.com", ["AAPL"])
    assert client.get(URL, headers=auth_headers).json()["total"] == 0


def test_deleting_user_deletes_their_tasks(client, auth_headers, db_session):
    create_tasks(db_session, "alice@example.com", ["INFY"])
    user = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    db_session.delete(user)
    db_session.commit()
    assert db_session.scalars(select(ResearchTask)).all() == []


# ---------- Module 9: filters, main results and dashboard figures ----------


def run(client, headers, ticker="INFY", **more):
    return client.post(f"{API}/research", headers=headers, json={"ticker": ticker, "market": "NSE", **more}).json()["task_id"]


def test_a_finished_run_shows_its_main_results(client, auth_headers):
    task_id = run(client, auth_headers)
    item = client.get(URL, headers=auth_headers).json()["items"][0]
    assert item["company_name"] == "Infosys Limited" and item["has_report"] is True and item["total_seconds"] >= 0

    saved = {a: client.get(f"{API}/research/{task_id}/agents/{a}", headers=auth_headers).json()
             for a in ("fundamental", "technical", "news", "risk")}
    assert item["fundamental"] == saved["fundamental"]["overall"]
    assert item["technical"] == saved["technical"]["verdict"]
    assert item["news"] == saved["news"]["overall_sentiment"]
    assert (item["risk_level"], item["risk_score"]) == (saved["risk"]["risk_level"], saved["risk"]["risk_score"])

    # The page of one run shows the same verdicts as the list.
    detail = client.get(f"{API}/research/{task_id}", headers=auth_headers).json()
    assert detail["company_name"] == "Infosys Limited"
    assert detail["verdicts"] == {name: item[name] for name in ("fundamental", "technical", "news", "risk_level", "risk_score")}


def test_missing_analyses_stay_empty(client, auth_headers, fake_market):
    run(client, auth_headers, agents=["technical"])
    fake_market.unavailable = True
    run(client, auth_headers)
    failed, partial_request = client.get(URL, headers=auth_headers).json()["items"]
    assert partial_request["technical"] and partial_request["news"] is None and partial_request["risk_score"] is None
    assert failed["status"] == "failed" and failed["has_report"] is False and failed["fundamental"] is None


def test_history_filters(client, auth_headers, db_session):
    run(client, auth_headers, "INFY")
    create_tasks(db_session, "alice@example.com", ["TCS", "INFY"])  # pending, without a report

    def tickers(**params):
        return [(i["ticker"], i["status"]) for i in client.get(URL, headers=auth_headers, params=params).json()["items"]]

    assert tickers(ticker="nf") == [("INFY", "completed"), ("INFY", "pending")]
    assert tickers(status="completed") == tickers(with_report=True) == [("INFY", "completed")]
    assert tickers(ticker="nf", status="pending") == [("INFY", "pending")]
    assert tickers(ticker="%") == []  # a wildcard is an ordinary character
    assert client.get(URL, headers=auth_headers, params={"status": "done"}).status_code == 422


def test_overview_counts_only_own_runs(client, auth_headers, db_session, fake_market):
    overview = f"{API}/research/overview"
    empty = client.get(overview, headers=auth_headers).json()
    assert set(empty.values()) == {0}

    run(client, auth_headers)
    run(client, auth_headers)
    fake_market.unavailable = True
    run(client, auth_headers, "WIPRO")
    create_tasks(db_session, "alice@example.com", ["TCS"])  # last, because a new run closes old unfinished ones
    bob = auth_headers_for(client, email="bob@example.com")
    assert client.get(overview, headers=auth_headers).json() == {
        "total": 4, "active": 1, "completed": 2, "partial": 0, "failed": 1, "reports": 2, "stocks": 3}
    assert client.get(overview, headers=bob).json()["total"] == 0
    assert client.get(overview).status_code == 401
