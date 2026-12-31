
import json
import os
import sys
import threading
import time
from typing import Any

import yfinance as yf
from datetime import datetime, timezone

from database import SessionLocal
from models import CompanyProfile

# =====================================================
# CONFIGURATION
# =====================================================

CACHE_DURATION = 7 * 24 * 60 * 60

CACHE_DIRECTORY = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data",
    "cache",
)

CACHE_FILE = os.path.join(
    CACHE_DIRECTORY,
    "company_profiles.json",
)

CACHE_LOCK = threading.Lock()


# =====================================================
# EXCHANGE NORMALIZATION
# =====================================================

YAHOO_EXCHANGE_MAP = {
    # NASDAQ
    "NMS": "NASDAQ",
    "NGM": "NASDAQ",
    "NCM": "NASDAQ",
    "NASDAQ": "NASDAQ",

    # NYSE
    "NYQ": "NYSE",
    "NYSE": "NYSE",

    # India
    "NSI": "NSE",
    "NSE": "NSE",
    "BSE": "BSE",

    # International exchanges
    "MEX": "MEXICO",
    "LSE": "LONDON",
    "JPX": "TOKYO",
    "HKG": "HONG_KONG",
    "ASX": "AUSTRALIA",
    "TOR": "TORONTO",
    "VAN": "TSX_VENTURE",
    "GER": "GERMANY",
    "FRA": "FRANKFURT",
    "PAR": "PARIS",
    "AMS": "AMSTERDAM",
    "MIL": "MILAN",
    "SWX": "SWITZERLAND",
    "STO": "STOCKHOLM",
    "HEL": "HELSINKI",
    "CPH": "COPENHAGEN",
    "OSL": "OSLO",
    "SES": "SINGAPORE",
}


def normalize_exchange_name(
    exchange: Any,
) -> str | None:
    """
    Standardize Yahoo Finance exchange codes.

    Unknown exchange codes are preserved rather than
    incorrectly assigning them to another exchange.
    """

    if not isinstance(exchange, str):
        return None

    exchange = exchange.strip().upper()

    if not exchange:
        return None

    return YAHOO_EXCHANGE_MAP.get(
        exchange,
        exchange,
    )


def normalize_cached_profile(
    profile: dict[str, Any],
) -> dict[str, Any]:
    """
    Normalize exchange information in cached profiles.
    """

    normalized_profile = profile.copy()

    normalized_profile["exchange"] = normalize_exchange_name(
        normalized_profile.get("exchange")
    )

    return normalized_profile


# =====================================================
# CACHE MANAGEMENT
# =====================================================

def load_profile_cache() -> dict:
    """
    Load previously cached company profiles.
    """

    os.makedirs(
        CACHE_DIRECTORY,
        exist_ok=True,
    )

    if not os.path.exists(CACHE_FILE):
        return {}

    try:

        with open(
            CACHE_FILE,
            "r",
            encoding="utf-8",
        ) as file:

            data = json.load(file)

        return data if isinstance(data, dict) else {}

    except (OSError, json.JSONDecodeError) as error:

        print(
            f"Company profile cache loading failed: {error}"
        )

        return {}


def save_profile_cache(cache: dict) -> None:
    """
    Save company profiles using atomic file replacement.
    """

    os.makedirs(
        CACHE_DIRECTORY,
        exist_ok=True,
    )

    temporary_file = CACHE_FILE + ".tmp"

    try:

        with open(
            temporary_file,
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                cache,
                file,
                indent=2,
            )

        os.replace(
            temporary_file,
            CACHE_FILE,
        )

    except Exception:

        # Remove an incomplete temporary file if possible.
        try:

            if os.path.exists(temporary_file):
                os.remove(temporary_file)

        except OSError:
            pass

        raise


# Load cache when the service module is initialized.
_PROFILE_CACHE = load_profile_cache()

# =====================================================
# POSTGRESQL PROFILE CACHE
# =====================================================

def get_db_profile(
    ticker: str,
) -> dict[str, Any] | None:
    """
    Retrieve a company profile from PostgreSQL.

    Returns the existing cache-entry structure so that
    existing cache validation can be reused.
    """

    try:

        with SessionLocal() as db:

            record = (
                db.query(CompanyProfile)
                .filter(
                    CompanyProfile.ticker == ticker
                )
                .first()
            )

            if record is None:
                return None

            profile = {
                "ticker": record.ticker,
                "company_name": record.company_name,
                "exchange": record.exchange,
                "quote_type": record.quote_type,
                "sector": record.sector,
                "industry": record.industry,
                "business_summary": record.business_summary,
                "currency": record.currency,
                "market_cap": record.market_cap,
            }

            cached_at = record.cached_at

            if cached_at is None:
                return None

            if cached_at.tzinfo is None:
                cached_at = cached_at.replace(
                    tzinfo=timezone.utc
                )

            return {
                "cached_at": cached_at.timestamp(),
                "profile": normalize_cached_profile(profile),
            }

    except Exception as error:

        print(
            f"[PROFILE_DB_DIAGNOSTIC] "
            f"Database profile read failed for "
            f"{ticker}: {type(error).__name__}: {error}"
        )

        return None


def save_db_profile(
    profile: dict[str, Any],
) -> bool:
    """
    Store a validated company profile in PostgreSQL.

    Incomplete profiles are rejected. Existing records
    are not overwritten with invalid data.
    """

    ticker = profile.get("ticker")

    if not isinstance(ticker, str) or not ticker.strip():
        return False

    required_fields = [
        "company_name",
        "exchange",
        "quote_type",
        "sector",
        "industry",
        "currency",
    ]

    if profile.get("quote_type") != "EQUITY":
        return False

    for field in required_fields:

        value = profile.get(field)

        if not isinstance(value, str) or not value.strip():
            return False

    try:

        with SessionLocal() as db:

            record = (
                db.query(CompanyProfile)
                .filter(
                    CompanyProfile.ticker == ticker
                )
                .first()
            )

            if record is None:

                record = CompanyProfile(
                    ticker=ticker
                )

                db.add(record)

            record.company_name = profile["company_name"]
            record.exchange = normalize_exchange_name(
                profile["exchange"]
            )
            record.quote_type = profile["quote_type"]
            record.sector = profile["sector"]
            record.industry = profile["industry"]
            record.business_summary = profile.get(
                "business_summary"
            )
            record.currency = profile["currency"]
            record.market_cap = profile.get("market_cap")
            record.cached_at = datetime.now(timezone.utc)

            db.commit()

            return True

    except Exception as error:

        print(
            f"[PROFILE_DB_DIAGNOSTIC] "
            f"Database profile save failed for "
            f"{ticker}: {type(error).__name__}: {error}"
        )

        return False


def profile_to_cache_entry(
    profile: dict[str, Any],
) -> dict[str, Any]:
    """
    Convert a profile dictionary into the existing
    JSON cache-entry structure.
    """

    return {
        "cached_at": time.time(),
        "profile": normalize_cached_profile(profile),
    }

# =====================================================
# CACHE VALIDATION
# =====================================================

def is_cache_entry_valid(
    entry: Any,
    current_time: float | None = None,
) -> bool:
    """
    Check whether a cached profile is structurally valid
    and has not exceeded the cache duration.
    """

    if not isinstance(entry, dict):
        return False

    cached_time = entry.get("cached_at")
    profile = entry.get("profile")

    if not isinstance(cached_time, (int, float)):
        return False

    if not isinstance(profile, dict):
        return False

    if current_time is None:
        current_time = time.time()

    age = current_time - cached_time

    # Reject future timestamps and expired profiles.
    if age < 0 or age >= CACHE_DURATION:
        return False

    return True


# =====================================================
# PROFILE RETRIEVAL
# =====================================================

def get_company_profile(
    ticker: str,
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """
    Retrieve a company's profile using PostgreSQL,
    the legacy JSON cache, and Yahoo Finance.

    Priority:
    1. Fresh PostgreSQL profile.
    2. Fresh JSON profile.
    3. Yahoo Finance refresh.
    4. Last known valid profile if refresh fails.

    Only validated Yahoo profiles are stored.
    Expired PostgreSQL profiles remain available as
    fallback but are not returned by peer-cache listing.
    """

    # -------------------------------------------------
    # Validate ticker
    # -------------------------------------------------

    if not isinstance(ticker, str) or not ticker.strip():
        return None

    ticker = ticker.strip().upper()
    current_time = time.time()

    # -------------------------------------------------
    # Retrieve PostgreSQL profile
    # -------------------------------------------------

    db_entry = get_db_profile(ticker)

    # -------------------------------------------------
    # Retrieve legacy JSON profile
    # -------------------------------------------------

    with CACHE_LOCK:
        json_entry = _PROFILE_CACHE.get(ticker)

        if isinstance(json_entry, dict):
            json_entry = {
                "cached_at": json_entry.get("cached_at"),
                "profile": (
                    json_entry.get("profile", {}).copy()
                    if isinstance(
                        json_entry.get("profile"),
                        dict,
                    )
                    else None
                ),
            }

    # -------------------------------------------------
    # Validate previously stored profiles
    # -------------------------------------------------

    def usable_profile(entry):

        if not isinstance(entry, dict):
            return None

        profile = entry.get("profile")

        if not isinstance(profile, dict):
            return None

        profile = normalize_cached_profile(profile)

        if profile.get("quote_type") != "EQUITY":
            return None

        required_fields = [
            "company_name",
            "exchange",
            "sector",
            "industry",
            "currency",
        ]

        for field in required_fields:

            value = profile.get(field)

            if not isinstance(value, str) or not value.strip():
                return None

        return profile

    db_profile = usable_profile(db_entry)
    json_profile = usable_profile(json_entry)

    # PostgreSQL is the preferred stale fallback.
    stale_profile = db_profile or json_profile

    # -------------------------------------------------
    # 1. Fresh PostgreSQL cache
    # -------------------------------------------------

    if (
        not force_refresh
        and db_profile is not None
        and is_cache_entry_valid(
            db_entry,
            current_time,
        )
    ):

        return db_profile.copy()

    # -------------------------------------------------
    # 2. Fresh legacy JSON cache
    # -------------------------------------------------

    if (
        not force_refresh
        and json_profile is not None
        and is_cache_entry_valid(
            json_entry,
            current_time,
        )
    ):

        # Migrate the existing JSON profile into PostgreSQL.
        save_db_profile(json_profile)

        return json_profile.copy()

    # -------------------------------------------------
    # 3. Fetch profile from Yahoo Finance
    # -------------------------------------------------

    try:

        yf.config.debug.hide_exceptions = False
        stock = yf.Ticker(ticker)

        print(
            f"[YAHOO_ENV_DIAGNOSTIC] "
            f"Python={sys.version.split()[0]} | "
            f"yfinance={yf.__version__} | "
            f"Ticker={ticker}"
        )

        info = stock.info or {}

        print(
            f"[YAHOO_RESPONSE_DIAGNOSTIC] "
            f"Ticker={ticker} | "
            f"Type={type(info).__name__} | "
            f"Keys={list(info.keys())[:20] if isinstance(info, dict) else 'Not a dictionary'} | "
            f"quoteType={info.get('quoteType') if isinstance(info, dict) else 'Unavailable'}"
        )

        if not isinstance(info, dict) or not info:

            print(
                f"[PEER_PROFILE_DIAGNOSTIC] {ticker}: "
                "Yahoo Finance returned empty or invalid "
                "profile data."
            )

            return (
                stale_profile.copy()
                if stale_profile is not None
                else None
            )

        profile = {
            "ticker": ticker,

            "company_name": (
                info.get("longName")
                or info.get("shortName")
                or ticker
            ),

            "exchange": normalize_exchange_name(
                info.get("exchange")
            ),

            "quote_type": info.get("quoteType"),

            "sector": info.get("sector"),

            "industry": info.get("industry"),

            "business_summary": info.get(
                "longBusinessSummary"
            ),

            "currency": info.get("currency"),

            "market_cap": info.get("marketCap"),
        }

        # -------------------------------------------------
        # Validate quote type
        # -------------------------------------------------

        if profile["quote_type"] != "EQUITY":

            print(
                f"[PEER_PROFILE_DIAGNOSTIC] {ticker}: "
                f"Unexpected quote type: "
                f"{profile['quote_type']!r}"
            )

            return (
                stale_profile.copy()
                if stale_profile is not None
                else None
            )

        # -------------------------------------------------
        # Validate required fields
        # -------------------------------------------------

        required_fields = [
            "exchange",
            "sector",
            "industry",
            "currency",
        ]

        for field in required_fields:

            value = profile.get(field)

            if (
                not isinstance(value, str)
                or not value.strip()
            ):

                print(
                    f"[PEER_PROFILE_DIAGNOSTIC] {ticker}: "
                    f"Required profile field '{field}' "
                    f"is missing or invalid. "
                    f"Received value: {value!r}"
                )

                return (
                    stale_profile.copy()
                    if stale_profile is not None
                    else None
                )

        # -------------------------------------------------
        # Validate market capitalization
        # -------------------------------------------------

        market_cap = profile.get("market_cap")

        if market_cap is not None:

            try:

                profile["market_cap"] = float(market_cap)

                if profile["market_cap"] < 0:
                    profile["market_cap"] = None

            except (TypeError, ValueError, OverflowError):

                profile["market_cap"] = None

        # -------------------------------------------------
        # Save validated profile to PostgreSQL
        # -------------------------------------------------

        save_db_profile(profile)

        # -------------------------------------------------
        # Update legacy JSON cache
        # -------------------------------------------------

        with CACHE_LOCK:

            previous_entry = _PROFILE_CACHE.get(ticker)

            _PROFILE_CACHE[ticker] = profile_to_cache_entry(
                profile
            )

            try:

                save_profile_cache(_PROFILE_CACHE)

            except Exception as error:

                if previous_entry is not None:
                    _PROFILE_CACHE[ticker] = previous_entry

                else:
                    _PROFILE_CACHE.pop(ticker, None)

                print(
                    f"[PROFILE_CACHE_DIAGNOSTIC] "
                    f"JSON cache update failed for "
                    f"{ticker}: {error}"
                )

        return profile.copy()

    except Exception as error:

        print(
            f"[PEER_PROFILE_DIAGNOSTIC] "
            f"Company profile retrieval failed "
            f"for {ticker}: "
            f"{type(error).__name__}: {error}"
        )

        # -------------------------------------------------
        # 4. Preserve last known valid profile
        # -------------------------------------------------

        if stale_profile is not None:

            print(
                f"[PROFILE_CACHE_DIAGNOSTIC] "
                f"Using previously stored profile "
                f"for {ticker}."
            )

            return stale_profile.copy()

        return None

# =====================================================
# GET NON-EXPIRED CACHED PROFILES
# =====================================================

def get_cached_company_profiles() -> list[dict[str, Any]]:
    """
    Return fresh company profiles from PostgreSQL and
    the legacy JSON cache.

    Expired and malformed profiles are excluded.
    PostgreSQL takes priority when duplicate tickers exist.
    """

    current_time = time.time()
    profiles_by_ticker = {}

    # -------------------------------------------------
    # 1. Retrieve fresh PostgreSQL profiles
    # -------------------------------------------------

    try:

        with SessionLocal() as db:

            records = (
                db.query(CompanyProfile)
                .all()
            )

            for record in records:

                entry = {
                    "cached_at": (
                        record.cached_at.replace(
                            tzinfo=timezone.utc
                        ).timestamp()
                        if record.cached_at
                        and record.cached_at.tzinfo is None
                        else record.cached_at.timestamp()
                        if record.cached_at
                        else None
                    ),
                    "profile": {
                        "ticker": record.ticker,
                        "company_name": record.company_name,
                        "exchange": record.exchange,
                        "quote_type": record.quote_type,
                        "sector": record.sector,
                        "industry": record.industry,
                        "business_summary": record.business_summary,
                        "currency": record.currency,
                        "market_cap": record.market_cap,
                    },
                }

                if not is_cache_entry_valid(
                    entry,
                    current_time,
                ):
                    continue

                profile = normalize_cached_profile(
                    entry["profile"]
                )

                if profile.get("quote_type") != "EQUITY":
                    continue

                profiles_by_ticker[record.ticker] = profile

    except Exception as error:

        print(
            f"[PROFILE_DB_DIAGNOSTIC] "
            f"Cached profile listing failed: "
            f"{type(error).__name__}: {error}"
        )

    # -------------------------------------------------
    # 2. Retrieve fresh legacy JSON profiles
    # -------------------------------------------------

    with CACHE_LOCK:

        for ticker, entry in _PROFILE_CACHE.items():

            if ticker in profiles_by_ticker:
                continue

            if not is_cache_entry_valid(
                entry,
                current_time,
            ):
                continue

            profile = entry.get("profile")

            if not isinstance(profile, dict):
                continue

            normalized_profile = normalize_cached_profile(
                profile
            )

            if normalized_profile.get("quote_type") != "EQUITY":
                continue

            profiles_by_ticker[ticker] = normalized_profile

    return list(profiles_by_ticker.values())

# =====================================================
# PROFILE COMPATIBILITY
# =====================================================

def are_profiles_compatible(
    target_profile: dict,
    candidate_profile: dict,
) -> bool:
    """
    Check whether two companies belong to the same:
    - Exchange
    - Sector
    - Industry
    - Currency

    The target company itself is excluded.
    """

    if not isinstance(target_profile, dict):
        return False

    if not isinstance(candidate_profile, dict):
        return False

    target_profile = normalize_cached_profile(
        target_profile
    )

    candidate_profile = normalize_cached_profile(
        candidate_profile
    )

    required_fields = [
        "exchange",
        "sector",
        "industry",
        "currency",
    ]

    for field in required_fields:

        target_value = target_profile.get(field)
        candidate_value = candidate_profile.get(field)

        if not target_value or not candidate_value:
            return False

        if str(target_value).strip().casefold() != str(
            candidate_value
        ).strip().casefold():
            return False

    target_ticker = str(
        target_profile.get("ticker", "")
    ).strip().upper()

    candidate_ticker = str(
        candidate_profile.get("ticker", "")
    ).strip().upper()

    if not target_ticker or not candidate_ticker:
        return False

    if target_ticker == candidate_ticker:
        return False

    return True