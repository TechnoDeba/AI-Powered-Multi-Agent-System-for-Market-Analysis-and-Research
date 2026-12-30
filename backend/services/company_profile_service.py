
import json
import os
import threading
import time
from typing import Any

import yfinance as yf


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
    Retrieve a company's profile from Yahoo Finance.

    Behaviour:

    1. Reuse a valid cached profile.
    2. Normalize cached exchange information.
    3. Fetch from Yahoo Finance when necessary.
    4. Reject invalid or incomplete profiles.
    5. Preserve existing cached data if refresh fails.
    6. Cache valid profiles for seven days.
    """

    # -------------------------------------------------
    # Validate ticker
    # -------------------------------------------------

    if not isinstance(ticker, str) or not ticker.strip():

        return None

    ticker = ticker.strip().upper()

    current_time = time.time()

    # -------------------------------------------------
    # Check existing cache
    # -------------------------------------------------

    with CACHE_LOCK:

        cached_entry = _PROFILE_CACHE.get(ticker)

        if (
            not force_refresh
            and is_cache_entry_valid(
                cached_entry,
                current_time,
            )
        ):

            cached_profile = normalize_cached_profile(
                cached_entry["profile"]
            )

            # Migrate old exchange codes in memory and disk.
            if (
                cached_profile
                != cached_entry["profile"]
            ):

                cached_entry["profile"] = cached_profile

                try:

                    save_profile_cache(_PROFILE_CACHE)

                except Exception as error:

                    print(
                        f"Company profile cache migration "
                        f"failed for {ticker}: {error}"
                    )

            return cached_profile.copy()

    # -------------------------------------------------
    # Fetch profile from Yahoo Finance
    # -------------------------------------------------

    try:

        stock = yf.Ticker(ticker)

        info = stock.info or {}

        # -------------------------------------------------
        # Validate Yahoo Finance response
        # -------------------------------------------------

        if not isinstance(info, dict) or not info:

            print(
                f"[PEER_PROFILE_DIAGNOSTIC] {ticker}: "
                "Yahoo Finance returned empty or invalid "
                "profile data."
            )

            return None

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

            "business_summary": info.get("longBusinessSummary"),

            "currency": info.get("currency"),

            "market_cap": info.get("marketCap"),
        }

        # -------------------------------------------------
        # Validate company profile
        # -------------------------------------------------

        if profile["quote_type"] != "EQUITY":

            print(
                f"[PEER_PROFILE_DIAGNOSTIC] {ticker}: "
                f"Unexpected quote type: "
                f"{profile['quote_type']!r}"
            )

            return None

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

                return None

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
        # Save valid profile
        # -------------------------------------------------

        with CACHE_LOCK:

            # Preserve the old entry if saving fails.
            previous_entry = _PROFILE_CACHE.get(ticker)

            _PROFILE_CACHE[ticker] = {
                "cached_at": time.time(),
                "profile": profile,
            }

            try:

                save_profile_cache(_PROFILE_CACHE)

            except Exception:

                if previous_entry is not None:

                    _PROFILE_CACHE[ticker] = previous_entry

                else:

                    _PROFILE_CACHE.pop(ticker, None)

                raise

        return profile.copy()

    except Exception as error:

        print(
            f"[PEER_PROFILE_DIAGNOSTIC] "
            f"Company profile retrieval failed "
            f"for {ticker}: {type(error).__name__}: {error}"
        )

        return None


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


# =====================================================
# GET NON-EXPIRED CACHED PROFILES
# =====================================================

def get_cached_company_profiles() -> list[dict[str, Any]]:
    """
    Return only valid, non-expired cached company profiles.

    Expired or malformed cache entries are excluded so
    peer discovery can retrieve updated information.

    Exchange codes are normalized before returning profiles.
    """

    current_time = time.time()

    with CACHE_LOCK:

        profiles = []

        for entry in _PROFILE_CACHE.values():

            if not is_cache_entry_valid(
                entry,
                current_time,
            ):
                continue

            profile = entry.get("profile")

            normalized_profile = normalize_cached_profile(
                profile
            )

            profiles.append(
                normalized_profile
            )

        return profiles
