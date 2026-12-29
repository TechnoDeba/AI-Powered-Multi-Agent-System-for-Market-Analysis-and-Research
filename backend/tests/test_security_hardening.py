"""
P1 Production Security Hardening tests.
Covers production secret validation, secure cookie & debug enforcement,
restricted CORS configuration, security/HSTS headers, and auth/CSRF compatibility.
"""

import pytest

from app.core.config import Settings, validate_production_security
from app.main import ALLOWED_CORS_HEADERS, ALLOWED_CORS_METHODS, app


def _valid_prod_settings(**overrides) -> Settings:
    base = {
        "APP_ENV": "production",
        "DEBUG": False,
        "COOKIE_SECURE": True,
        "JWT_SECRET_KEY": "A" * 40 + "_valid_random_production_key",
        "DATABASE_URL": "postgresql://app_user:strong_pass@db.internal:5432/stock_research_db",
        "CORS_ORIGINS": "https://app.sai-analysis.example",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_production_rejects_placeholder_jwt_secret():
    secret = "default_secret_key_change_in_production"
    cfg = _valid_prod_settings(JWT_SECRET_KEY=secret)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    msg = str(exc.value)
    assert "JWT_SECRET_KEY" in msg
    assert secret not in msg


def test_production_rejects_short_jwt_secret():
    short_secret = "too-short-secret"
    cfg = _valid_prod_settings(JWT_SECRET_KEY=short_secret)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    msg = str(exc.value)
    assert "32 characters" in msg
    assert short_secret not in msg


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "postgresql://postgres:YOUR_PASSWORD_HERE@localhost:5432/stock_research_db",
    ],
)
def test_production_rejects_missing_or_placeholder_database_url(bad_url):
    cfg = _valid_prod_settings(DATABASE_URL=bad_url)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    msg = str(exc.value)
    assert "DATABASE_URL" in msg
    if bad_url:
        assert "YOUR_PASSWORD_HERE" not in msg


def test_production_requires_cookie_secure_and_debug_false():
    cfg = _valid_prod_settings(COOKIE_SECURE=False, DEBUG=True)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    msg = str(exc.value)
    assert "COOKIE_SECURE" in msg
    assert "DEBUG" in msg


def test_production_rejects_wildcard_cors_origin():
    cfg = _valid_prod_settings(CORS_ORIGINS="*")
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    assert "wildcard" in str(exc.value).lower()


def test_valid_production_configuration_passes():
    cfg = _valid_prod_settings()
    validate_production_security(cfg)  # Should not raise


def test_development_configuration_remains_compatible():
    cfg = Settings(
        _env_file=None,
        APP_ENV="development",
        DEBUG=True,
        COOKIE_SECURE=False,
        JWT_SECRET_KEY="default_secret_key_change_in_production",
        DATABASE_URL="sqlite:///./test.db",
    )
    validate_production_security(cfg)  # No-op in development


def test_cors_methods_and_headers_are_restricted():
    assert "*" not in ALLOWED_CORS_METHODS
    assert "*" not in ALLOWED_CORS_HEADERS
    assert set(ALLOWED_CORS_METHODS) == {"GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"}
    assert "Authorization" in ALLOWED_CORS_HEADERS
    assert "Content-Type" in ALLOWED_CORS_HEADERS
    assert "X-CSRF-Token" in ALLOWED_CORS_HEADERS


def test_security_headers_and_hsts_behavior(client, monkeypatch):
    # Development mode: baseline headers present, HSTS omitted
    res_dev = client.get("/api/health")
    assert res_dev.status_code == 200
    assert res_dev.headers.get("x-content-type-options") == "nosniff"
    assert res_dev.headers.get("x-frame-options") == "DENY"
    assert res_dev.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "strict-transport-security" not in res_dev.headers

    # Production mode: HSTS header emitted
    from app import main as main_module
    monkeypatch.setattr(main_module.settings, "APP_ENV", "production")
    res_prod = client.get("/api/health")
    assert res_prod.status_code == 200
    assert "max-age=" in res_prod.headers.get("strict-transport-security", "")
    assert "includeSubDomains" in res_prod.headers.get("strict-transport-security", "")


def test_cors_rejects_untrusted_origin_preflight(client):
    res = client.options(
        "/api/health",
        headers={
            "Origin": "https://evil.attacker.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.headers.get("access-control-allow-origin") != "https://evil.attacker.example"


def test_auth_and_csrf_middleware_preserved(client):
    # Unauthenticated protected route still returns 401
    assert client.get("/api/auth/me").status_code == 401
    assert app.title


@pytest.mark.parametrize(
    "valid_url",
    [
        "postgresql://app_user:s3cr3t_pr0d_pw@db.internal:5432/stock_research_db",
        "postgresql+psycopg://app_user:s3cr3t_pr0d_pw@db.internal:5432/stock_research_db",
    ],
)
def test_production_accepts_supported_postgresql_schemes(valid_url):
    cfg = _valid_prod_settings(DATABASE_URL=valid_url)
    validate_production_security(cfg)  # Should not raise


@pytest.mark.parametrize(
    "bad_url,secret_fragment",
    [
        ("sqlite:///./prod.db", "sqlite"),
        ("mysql://app_user:realpass@db.internal:3306/stock_research_db", "realpass"),
        ("postgresql+psycopg2://app_user:realpass@db.internal:5432/stock_research_db", "realpass"),
        ("postgresql://app_user:password@db.internal:5432/stock_research_db", "password@"),
        ("postgresql://app_user:changeme@db.internal:5432/stock_research_db", "changeme"),
        ("postgresql://app_user:replace_with_pw@db.internal:5432/stock_research_db", "replace_with_pw"),
        ("postgresql://app_user@db.internal:5432/stock_research_db", "app_user@"),
        ("postgresql://app_user:realpass@example.com:5432/stock_research_db", "realpass"),
        ("postgresql://app_user:realpass@your-host:5432/stock_research_db", "realpass"),
        ("postgresql://app_user:realpass@db.placeholder:5432/stock_research_db", "realpass"),
        ("postgresql://app_user:realpass@db.internal:5432/", "realpass"),
    ],
)
def test_production_rejects_invalid_scheme_or_placeholder_database_url(bad_url, secret_fragment):
    cfg = _valid_prod_settings(DATABASE_URL=bad_url)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    msg = str(exc.value)
    assert "DATABASE_URL" in msg
    assert secret_fragment not in msg


@pytest.mark.parametrize("samesite", ["lax", "strict", "none", "Lax", "STRICT"])
def test_production_accepts_valid_cookie_samesite_values(samesite):
    cfg = _valid_prod_settings(COOKIE_SAMESITE=samesite, COOKIE_SECURE=True)
    validate_production_security(cfg)  # Should not raise


@pytest.mark.parametrize("bad_samesite", ["", "invalid", "cross-site"])
def test_production_rejects_invalid_cookie_samesite(bad_samesite):
    cfg = _valid_prod_settings(COOKIE_SAMESITE=bad_samesite, COOKIE_SECURE=True)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    assert "COOKIE_SAMESITE" in str(exc.value)


def test_production_requires_cookie_secure_when_samesite_none():
    cfg = _valid_prod_settings(COOKIE_SAMESITE="none", COOKIE_SECURE=False)
    with pytest.raises(RuntimeError) as exc:
        validate_production_security(cfg)
    msg = str(exc.value)
    assert "COOKIE_SECURE" in msg
    assert "COOKIE_SAMESITE='none'" in msg
