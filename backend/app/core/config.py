from pathlib import Path
from typing import List
from urllib.parse import urlparse
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolves to project root (2 levels up from core/ -> app/ -> backend/ or root)
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Multi-Agent Stock Research Analyst"
    APP_ENV: str = "development"
    DEBUG: bool = True
    PORT: int = 8000
    HOST: str = "127.0.0.1"

    # PostgreSQL URL configured via DATABASE_URL environment variable
    # Target: PostgreSQL 18 'stock_research_db' on localhost:5432
    DATABASE_URL: str = "postgresql://postgres:YOUR_PASSWORD_HERE@localhost:5432/stock_research_db"

    # CORS origins for React frontend integration
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # JWT & Authentication Configuration
    JWT_SECRET_KEY: str = "default_secret_key_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Cookie & Security Configuration
    AUTH_COOKIE_NAME: str = "access_token"
    CSRF_COOKIE_NAME: str = "csrf_token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"
    HSTS_MAX_AGE: int = 31536000

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


_PLACEHOLDER_JWT_SECRETS = {
    "",
    "default_secret_key_change_in_production",
    "replace_with_a_secure_random_32_byte_secret_key",
    "changeme",
    "change-me",
    "secret",
    "your-secret-key",
}


_ACCEPTED_PG_SCHEMES = {"postgresql", "postgresql+psycopg"}
_ACCEPTED_SAMESITE_VALUES = {"lax", "strict", "none"}
_PLACEHOLDER_DB_PASSWORDS = {
    "",
    "password",
    "your_password",
    "your_password_here",
    "changeme",
    "change-me",
    "secret",
    "example",
    "<password>",
    "local-dev-only",
}
_PLACEHOLDER_DB_HOSTS = {
    "",
    "host",
    "hostname",
    "your-host",
    "your_host",
    "placeholder",
    "<host>",
    "example.com",
    "db.example.com",
}


def validate_production_security(cfg: Settings) -> None:
    """
    Fails fast with a safe, non-secret error message if APP_ENV=production
    is configured with insecure defaults or placeholder credentials.
    No-op in non-production environments so local development keeps working.
    """
    if not cfg.is_production:
        return

    issues: List[str] = []

    jwt_secret = (cfg.JWT_SECRET_KEY or "").strip()
    if jwt_secret.lower() in _PLACEHOLDER_JWT_SECRETS or len(jwt_secret) < 32:
        issues.append(
            "JWT_SECRET_KEY must be set to a non-placeholder secret of at least 32 characters."
        )

    db_url = (cfg.DATABASE_URL or "").strip()
    db_url_lower = db_url.lower()
    if not db_url:
        issues.append("DATABASE_URL must be set to a valid non-placeholder PostgreSQL URL.")
    else:
        parsed_db = urlparse(db_url)
        scheme = (parsed_db.scheme or "").lower()
        hostname = (parsed_db.hostname or "").lower()
        password = (parsed_db.password or "").strip().lower()
        db_name = (parsed_db.path or "").lstrip("/").strip()

        if scheme not in _ACCEPTED_PG_SCHEMES:
            issues.append(
                "DATABASE_URL must use an accepted PostgreSQL scheme ('postgresql://' or 'postgresql+psycopg://')."
            )
        if (
            "your_password_here" in db_url_lower
            or "replace_with" in db_url_lower
            or "<password>" in db_url_lower
            or "<host>" in db_url_lower
            or password in _PLACEHOLDER_DB_PASSWORDS
        ):
            issues.append("DATABASE_URL must not contain missing or placeholder credentials.")
        if (
            hostname in _PLACEHOLDER_DB_HOSTS
            or "replace_with" in hostname
            or "placeholder" in hostname
            or hostname.endswith(".example")
        ):
            issues.append("DATABASE_URL must specify a valid non-placeholder host.")
        if not db_name:
            issues.append("DATABASE_URL must include a database name.")

    samesite = (cfg.COOKIE_SAMESITE or "").strip().lower()
    if samesite not in _ACCEPTED_SAMESITE_VALUES:
        issues.append("COOKIE_SAMESITE must be one of 'lax', 'strict', or 'none'.")

    if not cfg.COOKIE_SECURE:
        if samesite == "none":
            issues.append(
                "COOKIE_SECURE must be True when COOKIE_SAMESITE='none' in production."
            )
        else:
            issues.append("COOKIE_SECURE must be True in production.")

    if cfg.DEBUG:
        issues.append("DEBUG must be False in production.")

    origins = cfg.cors_origins_list
    if not origins:
        issues.append("CORS_ORIGINS must specify at least one explicit trusted origin.")
    if any(origin == "*" for origin in origins):
        issues.append("CORS_ORIGINS must not contain wildcard '*' when credentials are enabled.")

    if issues:
        raise RuntimeError(
            "Production security configuration check failed: " + " ".join(issues)
        )


settings = Settings()
