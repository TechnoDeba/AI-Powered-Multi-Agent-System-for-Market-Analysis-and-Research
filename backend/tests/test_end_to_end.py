"""Module 10: the whole application through its API.

1. Every endpoint is closed without a login, checked against the list of routes,
   so a new endpoint that forgets the login fails here.
2. One user's complete journey, including a data source that fails for a moment.
3. Everything a user owns is invisible to somebody else.
"""

import io

import pytest
from pypdf import PdfReader

from app.main import app
from app.services.market_data import ProviderUnavailableError
from tests.conftest import API, auth_headers_for, login, register

OPEN_ENDPOINTS = {("POST", f"{API}/auth/register"), ("POST", f"{API}/auth/login"), ("GET", "/health")}
SAMPLE = {"task_id": "1", "saved_stock_id": "1", "market": "NSE", "ticker": "INFY", "agent": "news"}


def all_endpoints():
    """From the API description, which lists what is really served."""
    return sorted((method.upper(), path) for path, item in app.openapi()["paths"].items() for method in item)


def test_the_api_has_the_expected_size():
    assert len(all_endpoints()) == 26
    assert OPEN_ENDPOINTS <= set(all_endpoints())


@pytest.mark.parametrize("method, path", [e for e in all_endpoints() if e not in OPEN_ENDPOINTS])
def test_every_other_endpoint_needs_a_login(client, method, path):
    url = path.format(**SAMPLE)
    assert client.request(method, url).status_code == 401
    assert client.request(method, url, headers={"Authorization": "Bearer forged.token.here"}).status_code == 401


def test_complete_journey(client, fake_market, monkeypatch):
    # account
    assert register(client).status_code == 201
    headers = {"Authorization": f"Bearer {login(client).json()['access_token']}"}

    def get(path, **params):
        response = client.get(f"{API}{path}", headers=headers, params=params)
        assert response.status_code == 200, response.text
        return response

    client.put(f"{API}/users/me/preferences", headers=headers, json={"analysis_period": "6M"})

    # find a stock, look at it, save it
    found = get("/stocks/search", q="infosys").json()[0]
    assert (found["ticker"], found["market"]) == ("INFY", "NSE")
    assert get("/stocks/NSE/INFY/history", period="6M").json()["bars"]
    assert get("/stocks/NSE/INFY/profile").json()["name"] == "Infosys Limited"
    assert get("/stocks/NSE/INFY/financials").json()["income_statement"]["items"]
    assert client.post(f"{API}/watchlist", headers=headers, json={"ticker": "INFY", "market": "NSE"}).status_code == 201

    # research it, while the statements fail once
    original, failures = fake_market.statements, []

    def fails_once(symbol):
        if symbol == "INFY.NS" and not failures:
            failures.append(symbol)
            raise ProviderUnavailableError("temporarily down")
        return original(symbol)

    monkeypatch.setattr(fake_market, "statements", fails_once)
    started = client.post(f"{API}/research", headers=headers, json={"ticker": "INFY", "market": "NSE"})
    assert started.status_code == 202 and started.json()["requested_period"] == "6M"  # the saved preference
    task_id = started.json()["task_id"]

    task = get(f"/research/{task_id}").json()
    assert task["status"] == "completed" and failures == ["INFY.NS"]
    assert next(a for a in task["agents"] if a["agent"] == "fundamental")["attempts"] == 2

    # read it as a page, a text file and a PDF
    report = get(f"/research/{task_id}/report").json()
    assert report["quality"]["sections_complete"] == 6 and report["quality"]["citation_coverage"] == 1.0
    assert report["title"] in get(f"/research/{task_id}/report.md").text
    pdf = PdfReader(io.BytesIO(get(f"/research/{task_id}/report.pdf").content))
    assert "Infosys Limited" in pdf.pages[0].extract_text()

    # find it again later, then remove it
    assert get("/research/overview").json()["reports"] == 1
    assert get("/research/history", ticker="INFY", with_report=True).json()["items"][0]["task_id"] == task_id
    assert client.delete(f"{API}/research/{task_id}", headers=headers).status_code == 204
    assert get("/research/history").json()["total"] == 0
    assert client.get(f"{API}/research/{task_id}/report", headers=headers).status_code == 404


def test_other_users_see_nothing(client, auth_headers):
    task_id = client.post(f"{API}/research", headers=auth_headers, json={"ticker": "INFY", "market": "NSE"}).json()["task_id"]
    saved = client.post(f"{API}/watchlist", headers=auth_headers, json={"ticker": "INFY", "market": "NSE"}).json()
    bob = auth_headers_for(client, email="bob@example.com")
    for path in ("", "/agents/news", "/report", "/report.md", "/report.pdf"):
        assert client.get(f"{API}/research/{task_id}{path}", headers=bob).status_code == 404
    assert client.delete(f"{API}/research/{task_id}", headers=bob).status_code == 404
    assert client.delete(f"{API}/watchlist/{saved['saved_stock_id']}", headers=bob).status_code == 404
    assert client.get(f"{API}/research/{task_id}", headers=auth_headers).status_code == 200
