
from typing import Any
import math

from services.fundamental_analysis_service import (
    generate_fundamental_report
)

from services.peer_discovery_service import (
    discover_peer_candidates,
    discover_international_peers
)

from services.currency_conversion_service import (
    normalize_market_cap_to_usd
)

# =====================================================
# CONFIGURATION
# =====================================================

MAX_FINAL_PEERS = 5
MINIMUM_VALID_PEERS = 3

# A peer must have at least 0.1% of the target's
# market capitalization.
MINIMUM_MARKET_CAP_RATIO = 0.001

# Minimum number of comparable financial metrics.
MINIMUM_COMPARABLE_METRICS = 5


# =====================================================
# DISCOVERY STATISTICS
# =====================================================

def build_discovery_details(
    discovery: dict,
    candidates: list[dict],
    ranked_candidates: list[dict]
) -> dict:
    """
    Build consistent peer discovery statistics.

    Counts are calculated from the actual candidate list
    returned by peer discovery.
    """

    direct_count = sum(
        1 for candidate in candidates
        if candidate.get("peer_tier") == "direct"
    )

    extended_count = sum(
        1 for candidate in candidates
        if candidate.get("peer_tier") == "extended"
    )

    return {
        "sector": discovery.get("sector"),
        "industry": discovery.get("industry"),
        "exchange": discovery.get("exchange"),
        "currency": discovery.get("currency"),

        "candidates_discovered": len(candidates),

        "direct_candidates_discovered": direct_count,

        "extended_candidates_discovered": extended_count,

        "discovery_reported_peer_count": discovery.get(
            "peer_count"
        ),

        "eligible_candidates": len(ranked_candidates),

        "new_profiles_checked": discovery.get(
            "new_profiles_checked"
        ),

        "cached_profiles_available": discovery.get(
            "cached_profiles_available"
        ),

        "international_candidates_discovered": discovery.get(
            "international_peer_count",
            0
        ),

        "international_profiles_checked": discovery.get(
            "international_profiles_checked",
            0
        ),

        "international_searches_performed": discovery.get(
            "international_searches_performed",
            0
        ),

        "international_fallback_profiles_checked": 0
    }

# =====================================================
# FINANCIAL RECORD EXTRACTION
# =====================================================

def get_latest_record(records):
    """
    Return the latest valid financial record.

    Safely handles missing sections, error dictionaries,
    empty lists and invalid financial records.
    """

    if not isinstance(records, list):
        return {}

    valid_records = [
        record
        for record in records
        if isinstance(record, dict)
        and record.get("year") is not None
    ]

    if not valid_records:
        return {}

    return max(
        valid_records,
        key=lambda record: record.get("year", 0)
    )


def extract_comparison_metrics(report):
    """
    Extract important financial metrics
    from a company's fundamental report.
    """

    revenue = get_latest_record(
        report.get("revenue_analysis", [])
    )

    profitability = get_latest_record(
        report.get("profitability_analysis", [])
    )

    stability = get_latest_record(
        report.get("financial_stability", [])
    )

    valuation = report.get("valuation_analysis", {})

    if not isinstance(valuation, dict):
        valuation = {}

    return {
        "revenue_growth": revenue.get("revenue_growth"),

        "gross_profit_margin": profitability.get(
            "gross_profit_margin"
        ),

        "net_profit_margin": profitability.get(
            "net_profit_margin"
        ),

        "ebitda_margin": profitability.get(
            "ebitda_margin"
        ),

        "debt_to_equity_ratio": stability.get(
            "debt_to_equity_ratio"
        ),

        "current_ratio": stability.get(
            "current_ratio"
        ),

        "pe_ratio": valuation.get("pe_ratio"),

        "pb_ratio": valuation.get("pb_ratio"),

        "roe_percentage": valuation.get(
            "roe_percentage"
        )
    }


# =====================================================
# FINANCIAL SIMILARITY
# =====================================================

SIMILARITY_WEIGHTS = {
    "revenue_growth": 1.0,
    "gross_profit_margin": 1.0,
    "net_profit_margin": 1.5,
    "ebitda_margin": 1.0,
    "debt_to_equity_ratio": 1.0,
    "current_ratio": 0.5,
    "roe_percentage": 1.5,
}


def calculate_metric_similarity(
    company_metrics: dict,
    peer_metrics: dict
) -> tuple[float, int]:
    """
    Calculate financial similarity using available metrics.

    Returns:
        Similarity score between 0 and 100.
        Number of comparable metrics.
    """

    weighted_similarity = 0.0
    total_weight = 0.0
    comparable_metrics = 0

    for metric, weight in SIMILARITY_WEIGHTS.items():

        company_value = company_metrics.get(metric)
        peer_value = peer_metrics.get(metric)

        if company_value is None or peer_value is None:
            continue

        try:
            company_value = float(company_value)
            peer_value = float(peer_value)

        except (TypeError, ValueError):
            continue

        if (
            not math.isfinite(company_value)
            or not math.isfinite(peer_value)
        ):
            continue

        denominator = max(
            abs(company_value),
            abs(peer_value),
            1.0
        )

        difference = abs(
            company_value - peer_value
        ) / denominator

        similarity = 1.0 / (1.0 + difference)

        weighted_similarity += similarity * weight
        total_weight += weight
        comparable_metrics += 1

    if total_weight == 0:
        return 0.0, 0

    score = (
        weighted_similarity / total_weight
    ) * 100

    return round(score, 2), comparable_metrics


# =====================================================
# MARKET CAPITALIZATION SIMILARITY
# =====================================================

def calculate_market_cap_similarity(
    company_market_cap: Any,
    peer_market_cap: Any
) -> float:
    """
    Compare market capitalizations on a logarithmic scale.
    """

    try:
        company_market_cap = float(company_market_cap)
        peer_market_cap = float(peer_market_cap)

    except (TypeError, ValueError):
        return 0.0

    if (
        not math.isfinite(company_market_cap)
        or not math.isfinite(peer_market_cap)
        or company_market_cap <= 0
        or peer_market_cap <= 0
    ):
        return 0.0

    difference = abs(
        math.log(company_market_cap)
        - math.log(peer_market_cap)
    )

    return 1.0 / (1.0 + difference)


# =====================================================
# MARKET CAPITALIZATION ELIGIBILITY
# =====================================================

def is_market_cap_eligible(
    company_market_cap: Any,
    peer_market_cap: Any
) -> bool:
    """
    Check whether a candidate is sufficiently large
    relative to the target company.
    """

    try:
        company_market_cap = float(company_market_cap)
        peer_market_cap = float(peer_market_cap)

    except (TypeError, ValueError):
        return False

    if (
        not math.isfinite(company_market_cap)
        or not math.isfinite(peer_market_cap)
        or company_market_cap <= 0
        or peer_market_cap <= 0
    ):
        return False

    market_cap_ratio = (
        peer_market_cap / company_market_cap
    )

    return market_cap_ratio >= MINIMUM_MARKET_CAP_RATIO


# =====================================================
# PEER RANKING
# =====================================================

def rank_peer_candidates(
    target_profile: dict,
    company_metrics: dict,
    candidates: list[dict]
) -> list[dict]:
    """
    Filter and rank peer candidates using USD-normalized
    market capitalization.

    Candidates with missing currencies or failed currency
    conversions are rejected.
    """

    ranked = []

    target_market_cap = target_profile.get("market_cap")
    target_currency = target_profile.get("currency")

    # -------------------------------------------------
    # NORMALIZE TARGET MARKET CAP TO USD
    # -------------------------------------------------

    target_market_cap_usd = normalize_market_cap_to_usd(
        target_market_cap,
        target_currency
    )

    if target_market_cap_usd is None:
        return []

    for candidate in candidates:

        peer_market_cap = candidate.get("market_cap")
        peer_currency = candidate.get("currency")

        # ---------------------------------------------
        # NORMALIZE PEER MARKET CAP TO USD
        # ---------------------------------------------

        peer_market_cap_usd = normalize_market_cap_to_usd(
            peer_market_cap,
            peer_currency
        )

        # Reject if conversion is unavailable.
        if peer_market_cap_usd is None:
            continue

        # ---------------------------------------------
        # MARKET CAP ELIGIBILITY
        # ---------------------------------------------

        if not is_market_cap_eligible(
            target_market_cap_usd,
            peer_market_cap_usd
        ):
            continue

        # ---------------------------------------------
        # MARKET CAP SIMILARITY
        # ---------------------------------------------

        market_similarity = calculate_market_cap_similarity(
            target_market_cap_usd,
            peer_market_cap_usd
        )

        ranked.append({
            **candidate,

            "market_cap_usd": round(
                peer_market_cap_usd,
                2
            ),

            "market_cap_original_currency": peer_currency,

            "market_cap_similarity": round(
                market_similarity * 100,
                2
            )
        })

    ranked.sort(
        key=lambda item: item["market_cap_similarity"],
        reverse=True
    )

    return ranked
# =====================================================
# MAIN PEER COMPARISON
# =====================================================

def compare_with_peers(ticker: str):
    """
    Dynamically discover, rank and compare peer companies.

    Existing Supervisor interface is preserved.
    """

    if not isinstance(ticker, str) or not ticker.strip():
        raise ValueError(
            "Ticker symbol cannot be empty."
        )

    ticker = ticker.strip().upper()

    # -------------------------------------------------
    # STEP 1: DISCOVER PEER CANDIDATES
    # -------------------------------------------------

    discovery = discover_peer_candidates(ticker)

    if not discovery.get("available"):

        return {
            "company": ticker,
            "category": discovery.get("industry"),
            "peer_comparison_available": False,
            "peer_discovery_method": "dynamic",
            "message": discovery.get(
                "message",
                "Unable to discover suitable peers."
            )
        }

    target_profile = discovery.get(
        "target_profile",
        {}
    )

    candidates = discovery.get("peers", [])

    # -------------------------------------------------
    # STEP 2: GENERATE TARGET FUNDAMENTAL REPORT
    # -------------------------------------------------

    try:

        company_report = generate_fundamental_report(
            ticker
        )

        company_metrics = extract_comparison_metrics(
            company_report
        )

    except Exception as error:

        print(
            f"Company fundamental report failed "
            f"for {ticker}: {error}"
        )

        return {
            "company": ticker,
            "category": discovery.get("industry"),
            "peer_comparison_available": False,
            "peer_discovery_method": "dynamic",
            "message": "Unable to generate company financial data."
        }

    # -------------------------------------------------
    # STEP 3: FILTER AND RANK CANDIDATES
    # -------------------------------------------------

    ranked_candidates = rank_peer_candidates(
        target_profile,
        company_metrics,
        candidates
    )

    discovery_details = build_discovery_details(
        discovery,
        candidates,
        ranked_candidates
    )

    # -------------------------------------------------
    # STEP 4: GENERATE PEER FINANCIAL REPORTS
    # -------------------------------------------------

    peer_results = []

    for candidate in ranked_candidates:

        if len(peer_results) >= MAX_FINAL_PEERS:
            break

        peer_ticker = candidate.get("ticker")

        if not peer_ticker or peer_ticker == ticker:
            continue

        try:

            peer_report = generate_fundamental_report(
                peer_ticker
            )

            peer_metrics = extract_comparison_metrics(
                peer_report
            )

            financial_similarity, comparable_metrics = (
                calculate_metric_similarity(
                    company_metrics,
                    peer_metrics
                )
            )

            # Reject peers with insufficient comparable data.
            if comparable_metrics < MINIMUM_COMPARABLE_METRICS:
                continue

            peer_company = peer_report.get("company", {})

            if not isinstance(peer_company, dict):
                peer_company = {}

            peer_results.append({
                "ticker": peer_ticker,

                "company_name": peer_company.get(
                    "company_name",
                    candidate.get("company_name")
                ),

                "peer_tier": candidate.get("peer_tier"),
                "exchange": candidate.get("exchange"),
                "currency": candidate.get("currency"),

                "metrics": peer_metrics,

                "market_cap": candidate.get(
                    "market_cap"
                ),

                "market_cap_similarity": candidate.get(
                    "market_cap_similarity"
                ),

                "financial_similarity": financial_similarity,

                "comparable_metrics": comparable_metrics
            })

        except Exception as error:

            print(
                f"Peer financial data unavailable for "
                f"{peer_ticker}: {error}"
            )

    # -------------------------------------------------
    # STEP 4B: INTERNATIONAL FALLBACK
    # -------------------------------------------------

    international_profiles_checked = 0
    international_searches_performed = 0
    international_candidates_discovered = 0
    international_fallback_profiles_checked = 0
    international_fallback_searches_performed = 0

    if len(peer_results) < MINIMUM_VALID_PEERS:

        existing_peers = list(candidates)

        try:

            (
                international_candidates,
                international_profiles_checked,
                international_searches_performed,
            ) = discover_international_peers(
                target_profile=target_profile,
                existing_peers=existing_peers,
            )

            international_candidates_discovered = len(
                international_candidates
            )

            international_ranked_candidates = (
                rank_peer_candidates(
                    target_profile,
                    company_metrics,
                    international_candidates,
                )
            )

            for candidate in international_ranked_candidates:

                if len(peer_results) >= MAX_FINAL_PEERS:
                    break

                peer_ticker = candidate.get("ticker")

                if not peer_ticker or peer_ticker == ticker:
                    continue

                # Avoid duplicate tickers.
                if any(
                    peer.get("ticker") == peer_ticker
                    for peer in peer_results
                ):
                    continue

                try:

                    peer_report = generate_fundamental_report(
                        peer_ticker
                    )

                    peer_metrics = extract_comparison_metrics(
                        peer_report
                    )

                    (
                        financial_similarity,
                        comparable_metrics,
                    ) = calculate_metric_similarity(
                        company_metrics,
                        peer_metrics,
                    )

                    if comparable_metrics < MINIMUM_COMPARABLE_METRICS:
                        continue

                    peer_company = peer_report.get(
                        "company",
                        {}
                    )

                    if not isinstance(peer_company, dict):
                        peer_company = {}

                    peer_results.append({
                        "ticker": peer_ticker,

                        "company_name": peer_company.get(
                            "company_name",
                            candidate.get("company_name")
                        ),

                        "peer_tier": "international",
                        "exchange": candidate.get("exchange"),
                        "currency": candidate.get("currency"),

                        "metrics": peer_metrics,

                        "market_cap": candidate.get(
                            "market_cap"
                        ),

                        "market_cap_similarity": candidate.get(
                            "market_cap_similarity"
                        ),

                        "financial_similarity": financial_similarity,

                        "comparable_metrics": comparable_metrics,
                    })

                except Exception as error:

                    print(
                        f"International peer financial data "
                        f"unavailable for {peer_ticker}: {error}"
                    )

        except Exception as error:

            print(
                f"International peer discovery failed for "
                f"{ticker}: {error}"
            )

    # -------------------------------------------------
    # UPDATE INTERNATIONAL DISCOVERY STATISTICS
    # -------------------------------------------------

    international_fallback_profiles_checked = (
        international_profiles_checked
    )

    international_fallback_searches_performed = (
        international_searches_performed
    )

    discovery_details[
        "international_fallback_profiles_checked"
    ] = international_fallback_profiles_checked

    discovery_details[
        "international_fallback_searches_performed"
    ] = international_fallback_searches_performed

    discovery_details[
        "international_fallback_candidates_discovered"
    ] = international_candidates_discovered

    discovery_details[
        "international_candidates_discovered"
    ] = (
        discovery_details.get(
            "international_candidates_discovered",
            0
        ) + international_candidates_discovered
    )

    # -------------------------------------------------
    # STEP 5: FINAL RANKING
    # -------------------------------------------------

    peer_results.sort(
        key=lambda peer: (
            peer["financial_similarity"],
            peer["market_cap_similarity"]
        ),
        reverse=True
    )

    # -------------------------------------------------
    # STEP 6: CHECK FINAL RESULTS
    # -------------------------------------------------

    if len(peer_results) < MINIMUM_VALID_PEERS:

        return {
            "company": {
                "ticker": ticker,
                "company_name": company_report.get(
                    "company", {}
                ).get("company_name"),
                "metrics": company_metrics
            },

            "category": discovery.get("industry"),

            "peer_comparison_available": False,

            "peer_discovery_method": "dynamic",

            "peer_discovery_details": discovery_details,

            "peer_count": len(peer_results),

            "peers": peer_results,

            "message": (
                "Insufficient suitable peer financial reports "
                "were available after market capitalization "
                "and financial data quality filtering."
            )
        }

    # -------------------------------------------------
    # STEP 7: FINAL REPORT
    # -------------------------------------------------

    return {
        "company": {
            "ticker": ticker,

            "company_name": company_report.get(
                "company", {}
            ).get("company_name"),

            "metrics": company_metrics
        },

        "category": discovery.get("industry"),

        "peer_comparison_available": True,

        "peer_discovery_method": "dynamic",

        "peer_discovery_details": discovery_details,

        "peer_count": len(peer_results),

        "peers": peer_results
    }
