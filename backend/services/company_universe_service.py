
import io
import time
import threading

import pandas as pd
import requests

from services.company_profile_service import (
    get_cached_company_profiles,
    normalize_exchange_name,
)

# =====================================================
# CONFIGURATION
# =====================================================

NSE_URL = (
    "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
)

NASDAQ_URL = (
    "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt"
)

NYSE_URL = (
    "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt"
)

CACHE_DURATION = 24 * 60 * 60

REQUEST_TIMEOUT = 30

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

EXPECTED_COLUMNS = [
    "symbol",
    "company_name",
    "exchange",
]

SUPPORTED_EXCHANGES = {
    "NSE",
    "BSE",
    "NASDAQ",
    "NYSE",
}


# =====================================================
# IN-MEMORY CACHE
# =====================================================

_CACHE = {}
_CACHE_TIMESTAMPS = {}

_CACHE_LOCK = threading.Lock()


# =====================================================
# DOWNLOAD CSV
# =====================================================

def download_csv(url: str) -> str:
    """
    Download a CSV or pipe-delimited listing file.
    """

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    if not response.text.strip():
        raise ValueError(
            f"Downloaded file is empty: {url}"
        )

    return response.text


# =====================================================
# STANDARDIZE COMPANY DATA
# =====================================================

def standardize_company_dataframe(
    dataframe: pd.DataFrame,
    exchange: str,
) -> pd.DataFrame:
    """
    Standardize the company universe structure.
    """

    dataframe = dataframe.copy()

    dataframe["symbol"] = (
        dataframe["symbol"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    dataframe["company_name"] = (
        dataframe["company_name"]
        .astype("string")
        .str.strip()
    )

    dataframe["exchange"] = exchange

    dataframe = dataframe.dropna(
        subset=["symbol", "company_name"]
    )

    dataframe = dataframe[
        (dataframe["symbol"] != "")
        & (dataframe["company_name"] != "")
    ]

    return (
        dataframe[EXPECTED_COLUMNS]
        .drop_duplicates(subset=["symbol"])
        .sort_values("symbol")
        .reset_index(drop=True)
    )


# =====================================================
# NSE COMPANY UNIVERSE
# =====================================================

def get_nse_companies() -> pd.DataFrame:
    """
    Retrieve NSE-listed equity companies.
    """

    content = download_csv(NSE_URL)

    dataframe = pd.read_csv(
        io.StringIO(content)
    )

    dataframe.columns = (
        dataframe.columns
        .astype(str)
        .str.strip()
        .str.upper()
    )

    required_columns = {
        "SYMBOL",
        "NAME OF COMPANY",
        "SERIES",
    }

    missing_columns = (
        required_columns - set(dataframe.columns)
    )

    if missing_columns:
        raise ValueError(
            "NSE listing is missing required columns: "
            f"{sorted(missing_columns)}"
        )

    dataframe["SERIES"] = (
        dataframe["SERIES"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    dataframe = dataframe[
        dataframe["SERIES"] == "EQ"
    ].copy()

    dataframe["symbol"] = (
        dataframe["SYMBOL"]
        .astype("string")
        .str.strip()
        .str.upper()
        + ".NS"
    )

    dataframe["company_name"] = (
        dataframe["NAME OF COMPANY"]
        .astype("string")
        .str.strip()
    )

    result = standardize_company_dataframe(
        dataframe,
        "NSE",
    )

    if result.empty:
        raise ValueError(
            "NSE listing returned no valid equity companies."
        )

    return result


# =====================================================
# NASDAQ COMPANY UNIVERSE
# =====================================================

def get_nasdaq_companies() -> pd.DataFrame:
    """
    Retrieve NASDAQ-listed companies.

    Excludes test securities, ETFs and special symbols.
    """

    content = download_csv(NASDAQ_URL)

    dataframe = pd.read_csv(
        io.StringIO(content),
        sep="|",
        dtype=str,
    )

    dataframe.columns = (
        dataframe.columns
        .astype(str)
        .str.strip()
    )

    required_columns = {
        "Symbol",
        "Security Name",
        "Test Issue",
        "ETF",
    }

    missing_columns = (
        required_columns - set(dataframe.columns)
    )

    if missing_columns:
        raise ValueError(
            "NASDAQ listing is missing required columns: "
            f"{sorted(missing_columns)}"
        )

    for column in required_columns:
        dataframe[column] = (
            dataframe[column]
            .astype("string")
            .str.strip()
        )

    dataframe = dataframe[
        (dataframe["Test Issue"] == "N")
        & (dataframe["ETF"] == "N")
    ].copy()

    dataframe = dataframe[
        ~dataframe["Symbol"].str.contains(
            r"\$|\^",
            regex=True,
            na=False,
        )
    ]

    dataframe["symbol"] = (
        dataframe["Symbol"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    dataframe["company_name"] = (
        dataframe["Security Name"]
        .astype("string")
        .str.strip()
    )

    result = standardize_company_dataframe(
        dataframe,
        "NASDAQ",
    )

    if result.empty:
        raise ValueError(
            "NASDAQ listing returned no valid companies."
        )

    return result


# =====================================================
# NYSE COMPANY UNIVERSE
# =====================================================

def get_nyse_companies() -> pd.DataFrame:
    """
    Retrieve NYSE-listed securities.

    Source:
    Nasdaq Trader other-listed securities directory.

    Exchange code N identifies NYSE.

    Excludes:
    - Test issues
    - ETFs
    """

    content = download_csv(NYSE_URL)

    dataframe = pd.read_csv(
        io.StringIO(content),
        sep="|",
        dtype=str,
    )

    dataframe.columns = (
        dataframe.columns
        .astype(str)
        .str.strip()
    )

    required_columns = {
        "ACT Symbol",
        "Security Name",
        "Exchange",
        "Test Issue",
        "ETF",
    }

    missing_columns = (
        required_columns - set(dataframe.columns)
    )

    if missing_columns:
        raise ValueError(
            "NYSE listing is missing required columns: "
            f"{sorted(missing_columns)}"
        )

    for column in required_columns:
        dataframe[column] = (
            dataframe[column]
            .astype("string")
            .str.strip()
        )

    dataframe = dataframe[
        (dataframe["Exchange"] == "N")
        & (dataframe["Test Issue"] == "N")
        & (dataframe["ETF"] == "N")
    ].copy()

    dataframe = dataframe[
        ~dataframe["ACT Symbol"].str.contains(
            r"\$|\^",
            regex=True,
            na=False,
        )
    ]

    dataframe["symbol"] = (
        dataframe["ACT Symbol"]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    dataframe["company_name"] = (
        dataframe["Security Name"]
        .astype("string")
        .str.strip()
    )

    result = standardize_company_dataframe(
        dataframe,
        "NYSE",
    )

    if result.empty:
        raise ValueError(
            "NYSE listing returned no valid companies."
        )

    return result

# =====================================================
# POSTGRESQL COMPANY UNIVERSE
# =====================================================

def get_database_company_universe(
    exchange: str,
) -> pd.DataFrame:
    """
    Build an exchange-specific company universe
    from fresh PostgreSQL and JSON cached profiles.
    """

    profiles = get_cached_company_profiles()

    if not isinstance(profiles, list):
        return pd.DataFrame(columns=EXPECTED_COLUMNS)

    records = []

    for profile in profiles:

        if not isinstance(profile, dict):
            continue

        profile_exchange = normalize_exchange_name(
            profile.get("exchange")
        )

        if profile_exchange != exchange:
            continue

        if str(
            profile.get("quote_type") or ""
        ).strip().upper() != "EQUITY":
            continue

        ticker = profile.get("ticker")
        company_name = profile.get("company_name")

        if not isinstance(ticker, str):
            continue

        if not isinstance(company_name, str):
            continue

        ticker = ticker.strip().upper()
        company_name = company_name.strip()

        if not ticker or not company_name:
            continue

        records.append({
            "symbol": ticker,
            "company_name": company_name,
            "exchange": exchange,
        })

    if not records:
        return pd.DataFrame(columns=EXPECTED_COLUMNS)

    dataframe = pd.DataFrame(records)

    return standardize_company_dataframe(
        dataframe,
        exchange,
    )

# =====================================================
# CACHED COMPANY UNIVERSE
# =====================================================


def get_company_universe(
    exchange: str,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """
    Return an exchange-specific company universe.

    Retrieval priority:
    1. PostgreSQL-backed cached company profiles.
    2. Legacy JSON cache through the profile service.
    3. External exchange listing downloads (where supported).

    Successful results are cached in memory for 24 hours.
    """

    if (
        not isinstance(exchange, str)
        or not exchange.strip()
    ):
        raise ValueError(
            "Exchange must be a non-empty string."
        )

    exchange = normalize_exchange_name(
        exchange.strip()
    )

    if exchange not in SUPPORTED_EXCHANGES:
        raise ValueError(
            f"Unsupported exchange: {exchange}. "
            f"Supported exchanges: "
            f"{sorted(SUPPORTED_EXCHANGES)}"
        )

    current_time = time.time()

    with _CACHE_LOCK:

        cache_exists = exchange in _CACHE

        cache_valid = (
            cache_exists
            and current_time
            - _CACHE_TIMESTAMPS.get(exchange, 0)
            < CACHE_DURATION
        )

        if cache_valid and not force_refresh:
            return _CACHE[exchange].copy()

        # --------------------------------------------------
        # 1. TRY DATABASE / PROFILE CACHE FIRST
        # --------------------------------------------------

        try:

            dataframe = get_database_company_universe(
                exchange
            )

            if not dataframe.empty:

                print(
                    f"[COMPANY_UNIVERSE] "
                    f"{exchange}: Loaded "
                    f"{len(dataframe)} cached company profiles."
                )

        except Exception as error:

            print(
                f"[COMPANY_UNIVERSE_DIAGNOSTIC] "
                f"Cached {exchange} lookup failed: "
                f"{type(error).__name__}: {error}"
            )

            dataframe = pd.DataFrame(
                columns=EXPECTED_COLUMNS
            )

        # --------------------------------------------------
        # 2. FALL BACK TO EXTERNAL EXCHANGE LISTINGS
        # --------------------------------------------------

        if dataframe.empty:

            print(
                f"[COMPANY_UNIVERSE] "
                f"{exchange}: No cached profiles available. "
                f"Trying external listing source."
            )

            if exchange == "NSE":

                dataframe = get_nse_companies()

            elif exchange == "NASDAQ":

                dataframe = get_nasdaq_companies()

            elif exchange == "NYSE":

                dataframe = get_nyse_companies()

            elif exchange == "BSE":

                raise ValueError(
                    "No cached BSE company profiles are "
                    "available and no BSE listing fallback "
                    "is configured."
                )

        if dataframe.empty:

            raise ValueError(
                f"No companies found for {exchange}."
            )

        # --------------------------------------------------
        # 3. UPDATE IN-MEMORY CACHE
        # --------------------------------------------------

        _CACHE[exchange] = dataframe.copy()

        _CACHE_TIMESTAMPS[exchange] = time.time()

        return dataframe.copy()
