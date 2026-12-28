"""Module 10: login protection, security headers, request log, error answers and production settings."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.middleware import RequestMiddleware
from app.core.rate_limit import AttemptLimiter, failed_logins_per_address, registrations_per_address
from tests.conftest import API, login, register


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


# ---------- password guessing ----------


def test_limiter_counts_a_sliding_window():
    clock = Clock()
    limiter = AttemptLimiter(limit=2, window_seconds=60, clock=clock)
    limiter.add("a")
    clock.now += 30
    limiter.add("a")
    assert limiter.seconds_to_wait("a") == 30  # until the first attempt is a minute old
    assert limiter.seconds_to_wait("b") == 0
    clock.now += 30
    assert limiter.seconds_to_wait("a") == 0
    clock.now += 100
    assert limiter.seconds_to_wait("a") == 0 and limiter._attempts == {}  # nothing is kept for ever


def test_guessing_one_password_is_stopped(client):
    register(client)
    for _ in range(8):
        assert login(client, password="Wr0ngpass").status_code == 401
    blocked = login(client)  # even the right password has to wait now
    assert blocked.status_code == 429
    assert "Too many attempts" in blocked.json()["detail"] and 0 < int(blocked.headers["Retry-After"]) <= 300
    assert login(client, email="ALICE@example.com ").status_code == 429  # same account, written differently

    register(client, email="bob@example.com")
    assert login(client, email="bob@example.com").status_code == 200  # others are not affected


def test_a_successful_login_resets_the_count(client):
    register(client)
    for _ in range(3):
        for _ in range(7):
            login(client, password="Wr0ngpass")
        assert login(client).status_code == 200


def test_guessing_across_accounts_and_mass_registration_are_stopped(client):
    for i in range(failed_logins_per_address.limit):
        assert login(client, email=f"user{i}@example.com").status_code == 401
    assert login(client, email="another@example.com").status_code == 429

    for i in range(registrations_per_address.limit):
        registrations_per_address.add("testclient")
    assert register(client, email="new@example.com").status_code == 429


# ---------- headers, log and errors ----------


def test_every_answer_has_security_headers(client):
    for path in ("/health", f"{API}/watchlist", "/nothing-here"):
        headers = client.get(path).headers
        assert headers["X-Content-Type-Options"] == "nosniff" and headers["X-Frame-Options"] == "DENY"
        assert "default-src 'none'" in headers["Content-Security-Policy"] and headers["X-Request-ID"]
        assert "Strict-Transport-Security" not in headers  # only in production, where HTTPS exists
    assert "Content-Security-Policy" not in client.get("/docs").headers


def small_app(**options):
    app = FastAPI()
    app.add_middleware(RequestMiddleware, **options)

    @app.get("/broken")
    def broken():
        raise ValueError("database password is hunter2")

    @app.get("/fine")
    def fine():
        return {}

    return TestClient(app)


def test_unexpected_errors_reveal_nothing(caplog):
    answer = small_app().get("/broken")
    assert answer.status_code == 500
    assert "hunter2" not in answer.text and answer.headers["X-Request-ID"] in answer.json()["detail"]
    assert answer.headers["X-Request-ID"] in caplog.text and "hunter2" in caplog.text  # the log has the details


def test_requests_are_logged_without_personal_data(caplog):
    with caplog.at_level(logging.INFO, logger="app.requests"):
        small_app(https_only=True).get("/fine?email=alice@example.com", headers={"Authorization": "Bearer secret-token"})
    line = next(r.getMessage() for r in caplog.records if r.name == "app.requests")
    assert line.startswith("GET /fine -> 200 in ")
    assert "alice" not in line and "secret" not in line


def test_https_is_enforced_in_production():
    assert small_app(https_only=True).get("/fine").headers["Strict-Transport-Security"] == "max-age=31536000"


# ---------- production settings ----------


@pytest.mark.parametrize("given, used", [
    ("postgres://u:p@db.example.com/app?sslmode=require", "postgresql+psycopg://u:p@db.example.com/app?sslmode=require"),
    ("postgresql://u:p@db/app", "postgresql+psycopg://u:p@db/app"),
    ("postgresql+psycopg://u:p@db/app", "postgresql+psycopg://u:p@db/app"),
    ("sqlite:///./x.db", "sqlite:///./x.db"),
])
def test_database_addresses_of_hosting_providers_work(given, used):
    assert Settings(jwt_secret_key="x" * 48, database_url=given).database_url == used


def test_production_refuses_open_cors():
    with pytest.raises(RuntimeError, match="CORS"):
        Settings(environment="production", jwt_secret_key="x" * 48, cors_origins="*").assert_safe_for_production()


def test_research_can_finish_before_the_reply(client, auth_headers, monkeypatch):
    monkeypatch.setattr(get_settings(), "research_in_background", False)
    body = client.post(f"{API}/research", headers=auth_headers, json={"ticker": "INFY", "market": "NSE"}).json()
    assert body["status"] == "completed" and body["has_report"] and len(body["agents"]) == 4


def test_visitors_behind_a_proxy_are_told_apart(client, monkeypatch):
    def failed_login(address):
        return client.post(f"{API}/auth/login", data={"username": "x@example.com", "password": "Wr0ngpass"},
                           headers={"X-Forwarded-For": address}).status_code

    failed_login("1.1.1.1")
    assert failed_logins_per_address.seconds_to_wait("1.1.1.1") == 0 and "testclient" in failed_logins_per_address._attempts
    monkeypatch.setattr(get_settings(), "trust_proxy", True)
    failed_login("2.2.2.2, 10.0.0.1")
    assert "2.2.2.2" in failed_logins_per_address._attempts
    assert "1.1.1.1" not in failed_logins_per_address._attempts  # the header was ignored without the setting
