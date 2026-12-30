
from bisect import bisect_left
from typing import Any
import math
import re

import yfinance as yf
from yfinance import EquityQuery

from services.company_universe_service import get_company_universe

from services.company_profile_service import (
    get_company_profile,
    get_cached_company_profiles,
    are_profiles_compatible,
    normalize_exchange_name,
)


# =====================================================
# CONFIGURATION
# =====================================================

MAX_NEW_PROFILE_LOOKUPS = 100
MINIMUM_PEER_COUNT = 3
NEARBY_CANDIDATE_LOOKUPS = 25

MAX_INTERNATIONAL_PROFILE_LOOKUPS = 30
MAX_INTERNATIONAL_SCREEN_BATCH_SIZE = 250
MAX_INTERNATIONAL_SCREEN_MAX_CANDIDATES = 500

SUPPORTED_EXCHANGES = {
    "NSE",
    "BSE",
    "NASDAQ",
    "NYSE",
}

MAX_DYNAMIC_INTERNATIONAL_QUERIES = 5

INTERNATIONAL_QUERY_SUFFIXES = (
    "companies",
    "global companies",
    "public companies",
    "international competitors",
    "industry leaders",
)

# =====================================================
# INDUSTRY CLASSIFICATION
# =====================================================

INDUSTRY_FAMILIES = {
    "internet retail": "digital_marketplace",
    "travel services": "digital_marketplace",
}


# Controlled company-name searches.
# These are search seeds, not automatically accepted peers.

# =====================================================
# INDUSTRY NORMALIZATION
# =====================================================

def normalize_industry(industry: Any) -> str | None:

    if not isinstance(industry, str):
        return None

    industry = " ".join(
        industry.strip().lower().split()
    )

    return industry or None

def normalize_yahoo_industry(
    industry: Any,
) -> str | None:
    """
    Convert company profile industry labels into
    Yahoo Finance screener-compatible industry values.
    """

    if not isinstance(industry, str):
        return None

    normalized = " ".join(
        industry.strip().split()
    )

    if not normalized:
        return None

    # Yahoo uses em dashes instead of regular hyphens.
    normalized = normalized.replace(" - ", "—")

    return normalized

def get_industry_family(industry: Any) -> str | None:

    normalized = normalize_industry(industry)

    if normalized is None:
        return None

    return INDUSTRY_FAMILIES.get(normalized)

# =====================================================
# DYNAMIC INTERNATIONAL SEARCH QUERIES
# =====================================================

def generate_international_search_queries(
    target_profile: dict,
) -> list[str]:
    """
    Generate balanced international search queries from
    industry, sector and business description.
    """

    if not isinstance(target_profile, dict):
        return []

    industry = normalize_industry(
        target_profile.get("industry")
    )

    sector = normalize_industry(
        target_profile.get("sector")
    )

    business_summary = target_profile.get(
        "business_summary"
    )

    query_topics = []

    if industry:
        query_topics.append(industry)

    if sector and sector != industry:
        query_topics.append(sector)

    if isinstance(business_summary, str):

        words = re.findall(
            r"[a-zA-Z][a-zA-Z-]{2,}",
            business_summary.lower(),
        )

        stop_words = {
            "the", "and", "for", "with", "from",
            "that", "this", "their", "they", "are",
            "was", "were", "has", "have", "its",
            "our", "into", "over", "under", "which",
            "company", "companies", "business",
            "businesses", "leading", "global",
            "international", "provides", "provider",
            "providing", "services", "service",
            "products", "product", "solutions",
            "solution", "technology", "technologies",
        }

        meaningful_words = [
            word for word in words
            if word not in stop_words
        ]

        if meaningful_words:

            description_topic = " ".join(
                meaningful_words[:5]
            )

            if description_topic not in query_topics:
                query_topics.append(description_topic)

    query_patterns = (
        "companies",
        "international competitors",
    )

    queries = []

    for topic in query_topics:

        for pattern in query_patterns:

            queries.append(
                f"{topic} {pattern}"
            )

            if len(queries) >= MAX_DYNAMIC_INTERNATIONAL_QUERIES:
                return queries

    return queries
# =====================================================
# COMPANY IDENTITY NORMALIZATION
# =====================================================

def normalize_company_identity(
    company_name: Any,
) -> str | None:
    """
    Normalize company names to help identify duplicate
    listings across different exchanges.

    Examples:
        Booking Holdings Inc.
        Booking Holdings, Inc.

    Both become:
        booking holdings
    """

    if not isinstance(company_name, str):
        return None

    name = company_name.strip().casefold()

    if not name:
        return None

    name = re.sub(r"[^a-z0-9]+", " ", name)
    name = " ".join(name.split())

    legal_suffixes = {
        "inc",
        "incorporated",
        "limited",
        "ltd",
        "plc",
        "corp",
        "corporation",
        "company",
        "co",
        "llc",
        "lp",
        "ag",
        "sa",
        "nv",
        "se",
        "spa",
    }

    parts = name.split()

    while parts and parts[-1] in legal_suffixes:
        parts.pop()

    normalized = " ".join(parts)

    return normalized or None


# =====================================================
# PROFILE COMPATIBILITY
# =====================================================

def are_extended_profiles_compatible(
    target_profile: dict,
    candidate_profile: dict,
) -> bool:
    """
    Tier 2 compatibility.

    Requirements:
    - Same normalized exchange.
    - Same sector.
    - Same currency.
    - Different industries belonging to the same
      explicitly approved industry family.
    """

    if not isinstance(target_profile, dict):
        return False

    if not isinstance(candidate_profile, dict):
        return False

    target_exchange = normalize_exchange_name(
        target_profile.get("exchange")
    )

    candidate_exchange = normalize_exchange_name(
        candidate_profile.get("exchange")
    )

    if (
        not target_exchange
        or target_exchange != candidate_exchange
    ):
        return False

    target_sector = target_profile.get("sector")
    candidate_sector = candidate_profile.get("sector")

    if not target_sector or not candidate_sector:
        return False

    if str(target_sector).strip().casefold() != str(
        candidate_sector
    ).strip().casefold():
        return False

    target_currency = target_profile.get("currency")
    candidate_currency = candidate_profile.get("currency")

    if not target_currency or not candidate_currency:
        return False

    if str(target_currency).strip().casefold() != str(
        candidate_currency
    ).strip().casefold():
        return False

    target_industry = normalize_industry(
        target_profile.get("industry")
    )

    candidate_industry = normalize_industry(
        candidate_profile.get("industry")
    )

    if (
        not target_industry
        or not candidate_industry
        or target_industry == candidate_industry
    ):
        return False

    target_family = get_industry_family(
        target_industry
    )

    candidate_family = get_industry_family(
        candidate_industry
    )

    return (
        target_family is not None
        and target_family == candidate_family
    )


def classify_peer_tier(
    target_profile: dict,
    candidate_profile: dict,
) -> str | None:
    """
    Tier 1:
        Exact exchange, sector, industry and currency.

    Tier 2:
        Approved industry-family relationship on the
        same exchange.
    """

    try:
        if are_profiles_compatible(
            target_profile,
            candidate_profile,
        ):
            return "direct"

    except Exception:
        pass

    try:
        if are_extended_profiles_compatible(
            target_profile,
            candidate_profile,
        ):
            return "extended"

    except Exception:
        pass

    return None


# =====================================================
# TIER 3 INTERNATIONAL COMPATIBILITY
# =====================================================

def are_international_profiles_compatible(
    target_profile: dict,
    candidate_profile: dict,
) -> bool:
    """
    Tier 3 compatibility.

    Requirements:
    - Different exchanges.
    - Same normalized sector.
    - Same normalized industry.
    - Valid company identity.
    - Valid currency.
    - Positive market capitalization.

    Financial similarity and USD market-cap eligibility
    are evaluated later by peer_comparison_service.py.
    """

    if not isinstance(target_profile, dict):
        return False

    if not isinstance(candidate_profile, dict):
        return False

    target_exchange = normalize_exchange_name(
        target_profile.get("exchange")
    )

    candidate_exchange = normalize_exchange_name(
        candidate_profile.get("exchange")
    )

    if not target_exchange or not candidate_exchange:
        return False

    if target_exchange == candidate_exchange:
        return False

    target_sector = target_profile.get("sector")
    candidate_sector = candidate_profile.get("sector")

    if not target_sector or not candidate_sector:
        return False

    if str(target_sector).strip().casefold() != str(
        candidate_sector
    ).strip().casefold():
        return False

    target_industry = normalize_industry(
        target_profile.get("industry")
    )

    candidate_industry = normalize_industry(
        candidate_profile.get("industry")
    )

    if (
        not target_industry
        or not candidate_industry
        or target_industry != candidate_industry
    ):
        return False

    company_name = candidate_profile.get("company_name")

    if not normalize_company_identity(company_name):
        return False

    currency = candidate_profile.get("currency")

    if not isinstance(currency, str) or len(
        currency.strip()
    ) != 3:
        return False

    try:
        market_cap = float(
            candidate_profile.get("market_cap")
        )

        if not math.isfinite(market_cap) or market_cap <= 0:
            return False

    except (TypeError, ValueError, OverflowError):
        return False

    quote_type = candidate_profile.get("quote_type")

    if quote_type and str(quote_type).upper() != "EQUITY":
        return False

    return True


# =====================================================
# EXCHANGE DETECTION
# =====================================================

def get_exchange_from_ticker(
    ticker: str,
) -> str | None:

    if not isinstance(ticker, str):
        return None

    ticker = ticker.strip().upper()

    if ticker.endswith(".NS"):
        return "NSE"

    if ticker.endswith(".BO"):
        return "BSE"

    return None


# =====================================================
# NORMALIZE TICKERS
# =====================================================


def normalize_company_ticker(
    symbol: Any,
    exchange: str,
) -> str | None:

    if symbol is None:
        return None

    symbol = str(symbol).strip().upper()
    exchange = normalize_exchange_name(exchange)

    if not symbol:
        return None

    # NSE
    if exchange == "NSE":

        if symbol.endswith(".NS"):
            return symbol

        if symbol.endswith(".BO"):
            return None

        return f"{symbol}.NS"

    # BSE
    if exchange == "BSE":

        if symbol.endswith(".BO"):
            return symbol

        if symbol.endswith(".NS"):
            return None

        return f"{symbol}.BO"

    # NASDAQ / NYSE
    if exchange in ("NASDAQ", "NYSE"):

        if symbol.endswith((".NS", ".BO")):
            return None

        return symbol

    return None


# =====================================================
# BIDIRECTIONAL CANDIDATE ORDERING
# =====================================================

def order_candidate_tickers(
    universe,
    target_ticker: str,
    exchange: str = "NSE",
) -> list[str]:

    if universe is None or not hasattr(
        universe,
        "columns",
    ):
        return []

    if "symbol" not in universe.columns:
        return []

    target_ticker = str(
        target_ticker
    ).strip().upper()

    exchange = normalize_exchange_name(exchange)

    if exchange not in SUPPORTED_EXCHANGES:
        return []

    symbols = (
        universe["symbol"]
        .dropna()
        .astype(str)
        .str.strip()
        .str.upper()
    )

    symbols = sorted({
        symbol for symbol in symbols if symbol
    })

    candidates = []

    for symbol in symbols:

        candidate = normalize_company_ticker(
            symbol,
            exchange,
        )

        if candidate is None or candidate == target_ticker:
            continue

        candidates.append(candidate)

    candidates = sorted(set(candidates))

    if not candidates:
        return []

    insertion_index = bisect_left(
        candidates,
        target_ticker,
    )

    left_index = insertion_index - 1
    right_index = insertion_index

    ordered_candidates = []

    while (
        left_index >= 0
        or right_index < len(candidates)
    ):

        if right_index < len(candidates):
            ordered_candidates.append(
                candidates[right_index]
            )
            right_index += 1

        if left_index >= 0:
            ordered_candidates.append(
                candidates[left_index]
            )
            left_index -= 1

    return ordered_candidates


# =====================================================
# DISTRIBUTED CANDIDATE SELECTION
# =====================================================

def select_distributed_candidate_tickers(
    candidate_tickers: list[str],
    max_candidates: int,
    nearby_count: int = NEARBY_CANDIDATE_LOOKUPS,
) -> list[str]:

    if not candidate_tickers:
        return []

    if (
        isinstance(max_candidates, bool)
        or not isinstance(max_candidates, int)
        or max_candidates <= 0
    ):
        return []

    if len(candidate_tickers) <= max_candidates:
        return list(candidate_tickers)

    nearby_count = max(
        0,
        min(
            nearby_count,
            max_candidates,
            len(candidate_tickers),
        ),
    )

    selected = list(
        candidate_tickers[:nearby_count]
    )

    remaining = candidate_tickers[nearby_count:]

    remaining_slots = max_candidates - len(selected)

    if remaining_slots <= 0:
        return selected

    if remaining_slots >= len(remaining):
        selected.extend(remaining)
        return selected

    if remaining_slots == 1:
        selected.append(
            remaining[len(remaining) // 2]
        )
        return selected

    selected_indices = [
        round(
            index * (len(remaining) - 1)
            / (remaining_slots - 1)
        )
        for index in range(remaining_slots)
    ]

    for index in selected_indices:
        selected.append(remaining[index])

    return selected


# =====================================================
# STANDARD UNAVAILABLE RESPONSE
# =====================================================

def build_unavailable_response(
    ticker: str,
    exchange: str | None,
    message: str,
    target_profile: dict | None = None,
) -> dict[str, Any]:

    target_profile = target_profile or {}

    return {
        "available": False,
        "ticker": ticker,
        "target_profile": target_profile or None,
        "industry": target_profile.get("industry"),
        "sector": target_profile.get("sector"),
        "exchange": (
            target_profile.get("exchange") or exchange
        ),
        "currency": target_profile.get("currency"),
        "new_profiles_checked": 0,
        "international_profiles_checked": 0,
        "international_searches_performed": 0,
        "cached_profiles_available": 0,
        "peer_count": 0,
        "direct_peer_count": 0,
        "extended_peer_count": 0,
        "international_peer_count": 0,
        "peers": [],
        "message": message,
    }


# =====================================================
# INDEX CACHED PROFILES
# =====================================================

def index_cached_profiles(
    cached_profiles: list,
    candidate_set: set[str],
) -> dict[str, dict]:

    profiles_by_ticker = {}

    if not isinstance(cached_profiles, list):
        return profiles_by_ticker

    for profile in cached_profiles:

        if not isinstance(profile, dict):
            continue

        candidate_ticker = str(
            profile.get("ticker", "")
        ).strip().upper()

        if not candidate_ticker:
            continue

        if candidate_ticker not in candidate_set:
            continue

        profiles_by_ticker[candidate_ticker] = profile

    return profiles_by_ticker


# =====================================================
# INTERNATIONAL CANDIDATE SEARCH
# =====================================================

def search_international_candidate_tickers(
    target_profile: dict,
) -> list[str]:
    """
    Discover international equity candidates dynamically
    using Yahoo Finance industry screening.
    """

    if not isinstance(target_profile, dict):
        return []

    industry = normalize_yahoo_industry(
        target_profile.get("industry")
    )

    if not industry:
        return []

    candidate_tickers = []
    seen_tickers = set()

    total_candidates = 0

    try:

        query = EquityQuery(
            "eq",
            ["industry", industry],
        )

        while (
            len(candidate_tickers)
            < MAX_INTERNATIONAL_SCREEN_MAX_CANDIDATES
        ):

            remaining = (
                MAX_INTERNATIONAL_SCREEN_MAX_CANDIDATES
                - len(candidate_tickers)
            )

            batch_size = min(
                MAX_INTERNATIONAL_SCREEN_BATCH_SIZE,
                remaining,
            )

            result = yf.screen(
                query,
                offset=total_candidates,
                size=batch_size,
            )

            quotes = result.get("quotes", [])

            if not quotes:
                break

            for quote in quotes:

                if not isinstance(quote, dict):
                    continue

                symbol = quote.get("symbol")

                if not isinstance(symbol, str):
                    continue

                symbol = symbol.strip().upper()

                if not symbol or symbol in seen_tickers:
                    continue

                seen_tickers.add(symbol)
                candidate_tickers.append(symbol)

            total_candidates += len(quotes)

            total_available = result.get("total")

            if (
                total_available is not None
                and total_candidates >= total_available
            ):
                break

    except Exception as error:

        print(
            f"International industry screening failed: {error}"
        )

    return candidate_tickers

# =====================================================
# INTERNATIONAL PEER DISCOVERY
# =====================================================


def discover_international_peers(
    target_profile: dict,
    existing_peers: list[dict],
    max_profile_lookups: int = MAX_INTERNATIONAL_PROFILE_LOOKUPS,
) -> tuple[list[dict], int, int]:
    """
    Discover Tier 3 international peers using Yahoo's
    dynamic industry screener.

    Returns:
        international_peers
        profiles_checked
        searches_performed
    """

    if not isinstance(target_profile, dict):
        return [], 0, 0

    if (
        isinstance(max_profile_lookups, bool)
        or not isinstance(max_profile_lookups, int)
        or max_profile_lookups <= 0
    ):
        return [], 0, 0

    target_identity = normalize_company_identity(
        target_profile.get("company_name")
    )

    if not target_identity:
        return [], 0, 0

    seen_company_identities = {target_identity}

    for peer in existing_peers:

        if not isinstance(peer, dict):
            continue

        identity = normalize_company_identity(
            peer.get("company_name")
        )

        if identity:
            seen_company_identities.add(identity)

    # -------------------------------------------------
    # STEP 1: DYNAMIC INDUSTRY SCREENING
    # -------------------------------------------------

    candidate_tickers = search_international_candidate_tickers(
        target_profile
    )

    searches_performed = (
        1
        if normalize_yahoo_industry(
            target_profile.get("industry")
        )
        else 0
    )

    # -------------------------------------------------
    # STEP 2: RETRIEVE AND VALIDATE COMPANY PROFILES
    # -------------------------------------------------

    international_peers = []
    profiles_checked = 0

    for candidate_ticker in candidate_tickers:

        if profiles_checked >= max_profile_lookups:
            break

        profiles_checked += 1

        try:

            candidate_profile = get_company_profile(
                candidate_ticker
            )

        except Exception as error:

            print(
                f"International profile retrieval failed "
                f"for {candidate_ticker}: {error}"
            )

            continue

        if not isinstance(candidate_profile, dict):
            continue

        if not are_international_profiles_compatible(
            target_profile,
            candidate_profile,
        ):
            continue

        company_identity = normalize_company_identity(
            candidate_profile.get("company_name")
        )

        if not company_identity:
            continue

        if company_identity in seen_company_identities:
            continue

        seen_company_identities.add(company_identity)

        peer_record = dict(candidate_profile)
        peer_record["peer_tier"] = "international"

        international_peers.append(peer_record)

    return (
        international_peers,
        profiles_checked,
        searches_performed,
    )

# =====================================================
# DISCOVER PEER CANDIDATES
# =====================================================

def discover_peer_candidates(
    ticker: str,
    max_new_lookups: int = MAX_NEW_PROFILE_LOOKUPS,
) -> dict[str, Any]:
    """
    Discover peers using three compatibility tiers.

    Tier 1:
        Exact exchange, sector, industry and currency.

    Tier 2:
        Same exchange, sector and currency, with an
        explicitly approved industry-family relationship.

    Tier 3:
        Different exchange, same sector and industry,
        with USD-normalized market-cap comparison later.

    International discovery is a fallback when fewer
    than the minimum required domestic peers are found.

    Financial quality and market-cap eligibility are
    evaluated later by peer_comparison_service.py.
    """

    # -------------------------------------------------
    # Validate input
    # -------------------------------------------------

    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError(
            "A valid stock ticker must be provided."
        )

    ticker = ticker.strip().upper()

    if (
        isinstance(max_new_lookups, bool)
        or not isinstance(max_new_lookups, int)
        or max_new_lookups < 0
    ):
        raise ValueError(
            "max_new_lookups must be a non-negative integer."
        )

    ticker_exchange = get_exchange_from_ticker(ticker)

    # -------------------------------------------------
    # Fetch target profile
    # -------------------------------------------------

    try:

        target_profile = get_company_profile(ticker)

    except Exception as error:

        return build_unavailable_response(
            ticker,
            ticker_exchange,
            f"Unable to retrieve the target company profile: {error}",
        )

    if not isinstance(target_profile, dict) or not target_profile:

        return build_unavailable_response(
            ticker,
            ticker_exchange,
            "Target company profile is unavailable.",
        )

    # -------------------------------------------------
    # Determine exchange
    # -------------------------------------------------

    exchange = normalize_exchange_name(
        target_profile.get("exchange")
    )

    if ticker_exchange is not None and ticker_exchange != exchange:

        return build_unavailable_response(
            ticker,
            exchange,
            "The ticker exchange does not match the exchange "
            "reported by the company profile.",
            target_profile,
        )

    if exchange not in SUPPORTED_EXCHANGES:

        return build_unavailable_response(
            ticker,
            exchange,
            (
                "Dynamic peer discovery does not currently "
                f"support {exchange or 'this'} exchange. "
                "Supported exchanges: "
                f"{', '.join(sorted(SUPPORTED_EXCHANGES))}."
            ),
            target_profile,
        )

    # -------------------------------------------------
    # Load company universe
    # -------------------------------------------------

    try:

        universe = get_company_universe(exchange)

    except Exception as error:

        return build_unavailable_response(
            ticker,
            exchange,
            f"Unable to load the {exchange} company universe: {error}",
            target_profile,
        )

    if (
        universe is None
        or not hasattr(universe, "empty")
        or universe.empty
    ):

        return build_unavailable_response(
            ticker,
            exchange,
            f"The {exchange} company universe is empty.",
            target_profile,
        )

    # -------------------------------------------------
    # Order candidates
    # -------------------------------------------------

    candidate_tickers = order_candidate_tickers(
        universe=universe,
        target_ticker=ticker,
        exchange=exchange,
    )

    if not candidate_tickers:

        return build_unavailable_response(
            ticker,
            exchange,
            f"No candidate companies were found in the {exchange} universe.",
            target_profile,
        )

    candidate_set = set(candidate_tickers)

    # -------------------------------------------------
    # Load cached profiles
    # -------------------------------------------------

    try:

        cached_profiles = get_cached_company_profiles()

    except Exception as error:

        print(
            f"Cached company profile retrieval failed: {error}"
        )

        cached_profiles = []

    cached_profiles_by_ticker = index_cached_profiles(
        cached_profiles,
        candidate_set,
    )

    cached_profiles_available = len(
        cached_profiles_by_ticker
    )

    discovered_peers = {}

    # -------------------------------------------------
    # Evaluate cached profiles
    # -------------------------------------------------

    for candidate_ticker, profile in (
        cached_profiles_by_ticker.items()
    ):

        peer_tier = classify_peer_tier(
            target_profile,
            profile,
        )

        if peer_tier is None:
            continue

        peer_record = dict(profile)
        peer_record["peer_tier"] = peer_tier

        discovered_peers[candidate_ticker] = peer_record

    # -------------------------------------------------
    # Prepare uncached candidates
    # -------------------------------------------------

    uncached_candidates = [
        candidate_ticker
        for candidate_ticker in candidate_tickers
        if candidate_ticker not in cached_profiles_by_ticker
    ]

    lookup_candidates = select_distributed_candidate_tickers(
        candidate_tickers=uncached_candidates,
        max_candidates=max_new_lookups,
    )

    # -------------------------------------------------
    # Fetch new domestic profiles
    # -------------------------------------------------

    new_profiles_checked = 0

    for candidate_ticker in lookup_candidates:

        if new_profiles_checked >= max_new_lookups:
            break

        new_profiles_checked += 1

        try:

            candidate_profile = get_company_profile(
                candidate_ticker
            )

        except Exception as error:

            print(
                f"Peer profile retrieval failed for "
                f"{candidate_ticker}: {error}"
            )

            continue

        if not isinstance(candidate_profile, dict):
            continue

        peer_tier = classify_peer_tier(
            target_profile,
            candidate_profile,
        )

        if peer_tier is None:
            continue

        peer_record = dict(candidate_profile)
        peer_record["peer_tier"] = peer_tier

        discovered_peers[candidate_ticker] = peer_record

    # -------------------------------------------------
    # Tier 3: International fallback
    # -------------------------------------------------

    international_profiles_checked = 0
    international_searches_performed = 0

    if len(discovered_peers) < MINIMUM_PEER_COUNT:

        (
            international_peers,
            international_profiles_checked,
            international_searches_performed,
        ) = discover_international_peers(
            target_profile=target_profile,
            existing_peers=list(discovered_peers.values()),
        )

        for peer in international_peers:

            candidate_ticker = str(
                peer.get("ticker", "")
            ).strip().upper()

            if not candidate_ticker:
                continue

            if candidate_ticker in discovered_peers:
                continue

            discovered_peers[candidate_ticker] = peer

    # -------------------------------------------------
    # Sort by market capitalization
    # -------------------------------------------------

    peers = list(discovered_peers.values())

    def get_market_cap_sort_value(profile):

        try:

            market_cap = float(
                profile.get("market_cap")
            )

            if math.isfinite(market_cap) and market_cap >= 0:
                return market_cap

        except (TypeError, ValueError, OverflowError):
            pass

        return 0

    peers.sort(
        key=get_market_cap_sort_value,
        reverse=True,
    )

    # -------------------------------------------------
    # Tier counts
    # -------------------------------------------------

    direct_peer_count = sum(
        peer.get("peer_tier") == "direct"
        for peer in peers
    )

    extended_peer_count = sum(
        peer.get("peer_tier") == "extended"
        for peer in peers
    )

    international_peer_count = sum(
        peer.get("peer_tier") == "international"
        for peer in peers
    )

    peer_count = len(peers)

    available = peer_count >= MINIMUM_PEER_COUNT

    # -------------------------------------------------
    # Status message
    # -------------------------------------------------

    if available:

        message = (
            f"Successfully discovered {peer_count} peer companies: "
            f"{direct_peer_count} direct, "
            f"{extended_peer_count} extended and "
            f"{international_peer_count} international."
        )

    else:

        message = (
            f"Only {peer_count} compatible peer companies "
            f"were found ({direct_peer_count} direct, "
            f"{extended_peer_count} extended and "
            f"{international_peer_count} international). "
            f"At least {MINIMUM_PEER_COUNT} are required."
        )

    # -------------------------------------------------
    # Return results
    # -------------------------------------------------

    return {
        "available": available,
        "ticker": ticker,
        "target_profile": target_profile,
        "industry": target_profile.get("industry"),
        "sector": target_profile.get("sector"),
        "exchange": exchange,
        "currency": target_profile.get("currency"),

        "new_profiles_checked": new_profiles_checked,

        "international_profiles_checked": (
            international_profiles_checked
        ),

        "international_searches_performed": (
            international_searches_performed
        ),

        "cached_profiles_available": (
            cached_profiles_available
        ),

        "peer_count": peer_count,

        "direct_peer_count": direct_peer_count,

        "extended_peer_count": extended_peer_count,

        "international_peer_count": (
            international_peer_count
        ),

        "peers": peers,

        "message": message,
    }
