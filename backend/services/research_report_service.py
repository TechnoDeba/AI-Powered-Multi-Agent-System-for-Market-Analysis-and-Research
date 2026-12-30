
from datetime import datetime, timezone
from typing import Any, Optional


# ============================================================
# MARKETMIND AI - CENTRAL RESEARCH REPORT SERVICE
# ============================================================

REPORT_VERSION = "1.0"


# ------------------------------------------------------------
# 1. SAFE VALUE HELPERS
# ------------------------------------------------------------

def _as_dict(value: Any) -> dict:
    """Return a dictionary or an empty dictionary."""

    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list:
    """Return a list or an empty list."""

    return value if isinstance(value, list) else []


def _available(value: Any) -> bool:
    """Check whether a value is meaningfully available."""

    return value is not None and value != ""


def _metadata_value(value: Any) -> str:
    """Represent missing metadata explicitly."""

    return str(value) if _available(value) else "Unavailable"


def generate_technical_analysis_section(report: dict) -> dict:
    """
    Build a structured technical-analysis section.

    Preserve the original technical report, all historical
    chart records, and source provenance.
    """

    technical = _as_dict(
        report.get("technical_analysis_data")
    )

    technical_report = report.get("technical_analysis")

    return {
        "market_overview": {
            "ticker": technical.get("ticker"),
            "company_name": technical.get("company_name"),
            "currency": technical.get("currency"),
            "current_price": technical.get("current_price"),
            "period_return": technical.get("period_return"),
            "average_price": technical.get("average_price"),
            "highest_price": technical.get("highest_price"),
            "lowest_price": technical.get("lowest_price")
        },

        "trend_indicators": {
            "sma_20": technical.get("sma_20"),
            "sma_50": technical.get("sma_50"),
            "ema_20": technical.get("ema_20"),
            "ema_50": technical.get("ema_50"),
            "trend": technical.get("trend")
        },

        "momentum_indicators": {
            "rsi_14": technical.get("rsi_14"),
            "macd": technical.get("macd"),
            "macd_signal": technical.get("macd_signal"),
            "macd_histogram": technical.get("macd_histogram")
        },

        "technical_conditions": _as_list(
            technical.get("technical_conditions")
        ),

        "technical_signal": {
            "signal": technical.get("signal"),
            "interpretation": technical.get("interpretation"),
            "bullish_conditions": technical.get(
                "bullish_conditions"
            ),
            "bearish_conditions": technical.get(
                "bearish_conditions"
            )
        },

        "risk_and_trading_activity": {
            "volatility": technical.get("volatility"),
            "risk_level": technical.get("risk_level"),
            "average_volume": technical.get("average_volume")
        },

        "historical_chart_data": _as_list(
            technical.get("chart_data")
        ),

        "data_summary": {
            "total_records": technical.get("total_records")
        },

        "data_provenance": {
            "data_source": technical.get("data_source"),
            "retrieval_timestamp_utc": technical.get(
                "retrieval_timestamp_utc"
            )
        },

        "original_report": technical_report
    }



# ------------------------------------------------------------
# 2. NEWS CLASSIFICATION FOR CENTRAL RESEARCH REPORT
# ------------------------------------------------------------


def classify_report_news(news: dict) -> dict:
    """
    Classify news by its primary subject.

    Direct company announcements and stock-specific coverage
    take priority over broad sector indicators.

    The original news-agent payload is never modified.
    """

    import re

    raw_articles = _as_list(news.get("articles"))

    # ------------------------------------------------
    # DEDUPLICATE ARTICLES BEFORE CLASSIFICATION
    # Keep the strongest company-relevance record.
    # ------------------------------------------------

    unique_articles = {}

    for raw_article in raw_articles:

        article = _as_dict(raw_article)

        headline = re.sub(
            r"\s+",
            " ",
            str(article.get("headline") or "").strip().lower()
        )

        published = str(
            article.get("published_datetime_utc")
            or article.get("published_date")
            or ""
        ).strip()

        article_url = str(
            article.get("url")
            or article.get("source_url")
            or ""
        ).strip().lower()

        if published:
            duplicate_key = f"{headline}|{published}"
        elif headline:
            duplicate_key = headline
        else:
            duplicate_key = article_url

        if not duplicate_key:
            continue

        relevance = _as_dict(
            article.get("company_relevance")
        )

        # Score the quality of company identification.
        score = (
            (2 if relevance.get("relevance") == "relevant" else 0)
            + (3 if relevance.get("company_specific") is True else 0)
            + (1 if relevance.get("company_mentioned") is True else 0)
            + len(_as_list(relevance.get("matched_terms")))
            + min(
                len(str(article.get("summary") or "")) / 1000,
                1
            )
        )

        existing = unique_articles.get(duplicate_key)

        if (
            existing is None
            or score > existing["_dedup_score"]
        ):
            article["_dedup_score"] = score
            unique_articles[duplicate_key] = article

    articles = []

    for article in unique_articles.values():
        article.pop("_dedup_score", None)
        articles.append(article)

    direct_company_news = []
    sector_context = []
    excluded_articles = []

    sector_indicators = (
        "market forecast",
        "market size",
        "market growth",
        "market outlook",
        "market trends",
        "market research",
        "industry report",
        "industry forecast",
        "industry analysis",
        "industry outlook",
        "industry trends",
        "sector outlook",
        "it giants",
        "indian it stocks",
        "outsourcing market",
        "it services sector",
        "it services market",
        "dividend anchors",
        "key players",
        "profiling ",
    )

    direct_event_indicators = (
        "partnership",
        "partnered",
        "join forces",
        "joint offering",
        "shares rise",
        "shares fall",
        "stock rises",
        "stock falls",
        "to acquire",
        "acquires ",
        "acquisition",
        "takeover",
        "sale to",
        "sells ",
        "sold ",
        "wins ",
        "award",
        "honored",
        "honoured",
        "recognized",
        "recognised",
        "goit",
        "digital opportunity",
        "leaders with purpose",
        "corporate citizenship",
    )



    for raw_article in articles:

        article = _as_dict(raw_article)

        relevance = _as_dict(
            article.get("company_relevance")
        )

        relevance_status = str(
            relevance.get("relevance") or ""
        ).strip().lower()

        company_specific = (
            relevance.get("company_specific") is True
        )

        headline = str(
            article.get("headline") or ""
        ).strip()

        summary = str(
            article.get("summary") or ""
        ).strip()

        headline_lower = headline.lower()
        summary_lower = summary.lower()

        article_text = (
            f"{headline_lower} {summary_lower}"
        )

        matching_method = str(
            relevance.get("matching_method") or ""
        ).strip().lower()

        matched_terms = _as_list(
            relevance.get("matched_terms")
        )

        matched_context = _as_list(
            relevance.get("matched_context")
        )

        # ------------------------------------------------
        # 1. IDENTIFY TCS
        # ------------------------------------------------

        full_company_match = (
            "tata consultancy services" in article_text
        )

        ticker_match = any(
            str(term).strip().lower() in (
                "tcs",
                "explicit ticker: tcs"
            )
            for term in matched_terms
        )

        tcs_in_headline = bool(
            re.search(r"\btcs\b", headline_lower)
        )

        other_company_match = (
            "transconnect services" in article_text
            and not full_company_match
        )

        if other_company_match:
            excluded_articles.append(article)
            continue


        # ------------------------------------------------
        # 3. IDENTIFY COMPANY-SPECIFIC CONTEXT
        # ------------------------------------------------

        context_text = " ".join(
            str(item).lower()
            for item in matched_context
        )

        # Convert escaped regex whitespace into normal
        # whitespace so metadata patterns can be recognized.
        normalized_context = re.sub(
            r"\\s\+",
            " ",
            context_text
        )

        verified_context_indicators = (
            "corporate citizenship",
            "quarterly results",
            "annual report",
            "investor relations",
            "acquisition",
            "takeover",
        )

        verified_context = any(
            phrase in normalized_context
            for phrase in verified_context_indicators
        )

        is_sector_article = any(
            phrase in headline_lower
            for phrase in sector_indicators
        )

        # ------------------------------------------------
        # 4. IDENTIFY DIRECT COMPANY EVENTS FIRST
        # ------------------------------------------------

        explicit_company_event = any(
            phrase in headline_lower
            for phrase in direct_event_indicators
        )

        # Full company name plus a clear company event.
        if (
            full_company_match
            and explicit_company_event
        ):
            direct_company_news.append(article)
            continue

        # Explicit TCS headline plus a matching company
        # relevance record and a clear event.
        if (
            tcs_in_headline
            and ticker_match
            and explicit_company_event
        ):
            direct_company_news.append(article)
            continue

        # TCS-branded initiatives and programmes.
        if (
            tcs_in_headline
            and ticker_match
            and any(
                phrase in headline_lower
                for phrase in (
                    "goit",
                    "leaders with purpose",
                    "digital opportunity",
                )
            )
        ):
            direct_company_news.append(article)
            continue

        # Generic headline supported by verified TCS
        # corporate context.
        if (
            verified_context
            and not is_sector_article
            and (full_company_match or ticker_match)
        ):
            direct_company_news.append(article)
            continue

        # ------------------------------------------------
        # 5. IDENTIFY BROAD SECTOR COVERAGE
        # ------------------------------------------------

        credible_company_reference = (
            relevance_status == "relevant"
            and (
                company_specific
                or full_company_match
                or ticker_match
            )
        )

        is_sector_article = any(
            phrase in headline_lower
            for phrase in sector_indicators
        )

        if (
            is_sector_article
            and credible_company_reference
        ):
            sector_context.append(article)
            continue

        # ------------------------------------------------
        # 6. EXCLUDE UNCERTAIN OR IRRELEVANT ARTICLES
        # ------------------------------------------------

        if (
            relevance_status != "relevant"
            or not company_specific
        ):
            excluded_articles.append(article)
            continue

        # ------------------------------------------------
        # 7. PREVENT INCIDENTAL COMPANY ALIAS MATCHES
        # ------------------------------------------------

        if matching_method in (
            "company_alias",
            "alias_with_context",
        ):
            excluded_articles.append(article)
            continue

        # Explicit ticker identification is sufficient
        # for company-specific news.
        if (
            matching_method == "explicit_ticker"
            and ticker_match
        ):
            direct_company_news.append(article)
            continue

        excluded_articles.append(article)

    return {
        "direct_company_news": direct_company_news,
        "sector_context": sector_context,
        "excluded_articles": excluded_articles,
        "classification_summary": {
            "total_articles": len(articles),
            "direct_company_news_count": len(
                direct_company_news
            ),
            "sector_context_count": len(
                sector_context
            ),
            "excluded_articles_count": len(
                excluded_articles
            ),
        },
    }



def _format_fundamental_interpretation(value: Any) -> str:
    """
    Generate a concise fundamental assessment for the Executive Summary.
    Preserve category-level conclusions without flattening detailed findings.
    """

    if not isinstance(value, dict) or not value:
        return "Unavailable"

    summary_parts = []

    preferred_categories = [
        "revenue",
        "profitability",
        "financial_stability",
        "cash_flow",
        "valuation",
    ]

    for category in preferred_categories:
        category_value = value.get(category)

        if category_value is None:
            continue

        if isinstance(category_value, str):
            conclusion = category_value.strip()

        elif isinstance(category_value, dict):
            # Prefer an existing concise assessment field.
            conclusion = (
                category_value.get("assessment")
                or category_value.get("summary")
                or category_value.get("overall_assessment")
            )

            if not isinstance(conclusion, str):
                conclusion = None

            if not conclusion:
                # Do not flatten every detailed metric.
                conclusion = next(
                    (
                        str(v).strip()
                        for k, v in category_value.items()
                        if k.lower() in {
                            "conclusion",
                            "interpretation",
                            "overall",
                        }
                        and isinstance(v, str)
                        and v.strip()
                    ),
                    None,
                )

        else:
            conclusion = None

        if conclusion:
            label = category.replace("_", " ").title()
            summary_parts.append(f"{label}: {conclusion}")

    return (
        "; ".join(summary_parts)
        if summary_parts
        else "Assessment unavailable"
    )

# ------------------------------------------------------------
# 3. SOURCE AND TIMESTAMP COLLECTION
# ------------------------------------------------------------

def collect_report_sources(report: dict) -> dict:
    """
    Collect provenance for data sources and articles represented
    in the generated report.

    No URL or timestamp is invented. News article provenance is
    collected for direct company news and sector context only.
    Source metadata remains mandatory and cannot be disabled.
    """

    stock_data = _as_dict(report.get("stock_data"))
    fundamental = _as_dict(report.get("fundamental_analysis"))
    technical = _as_dict(report.get("technical_analysis_data"))
    news = _as_dict(report.get("news_sentiment_analysis"))

    classified_news = classify_report_news(news)

    sources = [
        {
            "section": "Market Data",
            "source": _metadata_value(stock_data.get("data_source")),
            "url": None,
            "retrieval_timestamp_utc": _metadata_value(
                stock_data.get("retrieval_timestamp_utc")
            ),
            "publication_timestamp_utc": "Not applicable",
        },
        {
            "section": "Technical Analysis",
            "source": _metadata_value(technical.get("data_source")),
            "url": None,
            "retrieval_timestamp_utc": _metadata_value(
                technical.get("retrieval_timestamp_utc")
            ),
            "publication_timestamp_utc": "Not applicable",
        },
        {
            "section": "Fundamental Analysis",
            "source": _metadata_value(fundamental.get("data_source")),
            "url": None,
            "retrieval_timestamp_utc": _metadata_value(
                fundamental.get("retrieval_timestamp_utc")
            ),
            "publication_timestamp_utc": "Not applicable",
        },
    ]

    # Keep provenance for articles actually represented in the
    # report, while clearly labelling sector-level coverage.
    article_groups = (
        ("News and Sentiment", classified_news["direct_company_news"]),
        ("Sector Context", classified_news["sector_context"]),
    )

    for section_name, section_articles in article_groups:
        for article in section_articles:
            sources.append(
                {
                    "section": section_name,
                    "source": _metadata_value(article.get("publisher")),
                    "url": article.get("source_url"),
                    "retrieval_timestamp_utc": _metadata_value(
                        news.get("collection_timestamp_utc")
                    ),
                    "publication_timestamp_utc": _metadata_value(
                        article.get("published_datetime_utc")
                        or article.get("published_date")
                    ),
                    "headline": article.get("headline"),
                }
            )

    # Explicitly report metadata availability for every source.
    for source in sources:
        source["source_link_status"] = (
            "available"
            if _available(source.get("url"))
            else "unavailable"
        )

        source["retrieval_timestamp_status"] = (
            "available"
            if source.get("retrieval_timestamp_utc")
            not in (None, "", "Unavailable")
            else "unavailable"
        )

        source["publication_timestamp_status"] = (
            "available"
            if source.get("publication_timestamp_utc")
            not in (None, "", "Unavailable", "Not applicable")
            else "unavailable_or_not_applicable"
        )

    return {
        "mandatory": True,
        "user_selectable": False,
        "source_count": len(sources),
        "sources": sources,
        "news_classification_summary": (
            classified_news["classification_summary"]
        ),
    }


# ------------------------------------------------------------
# 3. EXECUTIVE SUMMARY
# ------------------------------------------------------------

def generate_executive_summary(report: dict) -> dict:
    """Create a structured summary from existing findings."""

    technical = _as_dict(
        report.get("technical_analysis_data")
    )

    prediction = _as_dict(
        report.get("prediction_analysis")
    )

    risk = _as_dict(
        report.get("risk_analysis")
    )

    ml_risk = _as_dict(
        _as_dict(risk.get("analyses")).get(
            "ml_risk_prediction"
        )
    )

    fundamental = _as_dict(
        report.get("fundamental_analysis")
    )

    company = _as_dict(
        fundamental.get("company")
    )

    return {
        "company_name": (
            company.get("company_name")
            or technical.get("company_name")
            or prediction.get("company_name")
            or "Unavailable"
        ),
        "ticker": (
            technical.get("ticker")
            or prediction.get("ticker")
            or "Unavailable"
        ),
        "technical_signal": _metadata_value(
            technical.get("signal")
        ),
        "forecast_direction": _metadata_value(
            prediction.get("forecast_direction")
        ),
        "predicted_return_percentage": prediction.get(
            "predicted_return_percentage"
        ),
        "fundamental_assessment": _format_fundamental_interpretation(
            fundamental.get("interpretation")
        ),
        "ml_predicted_risk": _metadata_value(
            ml_risk.get("predicted_risk")
        ),
        "risk_analysis_status": _metadata_value(
            risk.get("analysis_status")
        )
    }


# ------------------------------------------------------------
# 4. COMPANY OVERVIEW
# ------------------------------------------------------------

def generate_company_overview(report: dict) -> dict:

    fundamental = _as_dict(
        report.get("fundamental_analysis")
    )

    company = _as_dict(
        fundamental.get("company")
    )

    technical = _as_dict(
        report.get("technical_analysis_data")
    )

    profile = _as_dict(
        report.get("company_profile")
    )

    return {
        "company_name": (
            company.get("company_name")
            or profile.get("company_name")
            or technical.get("company_name")
        ),

        "ticker": (
            company.get("ticker")
            or profile.get("ticker")
            or technical.get("ticker")
        ),

        "sector": (
            company.get("sector")
            or profile.get("sector")
        ),

        "industry": (
            company.get("industry")
            or profile.get("industry")
        ),

        "currency": (
            company.get("currency")
            or profile.get("currency")
        ),

        "market_cap": (
            company.get("market_cap")
            or profile.get("market_cap")
        ),
    }

# ------------------------------------------------------------
# 5. DATA LIMITATIONS AND UNCERTAINTY
# ------------------------------------------------------------

def generate_data_limitations(report: dict) -> dict:

    limitations = []

    prediction = _as_dict(
        report.get("prediction_analysis")
    )

    risk = _as_dict(
        report.get("risk_analysis")
    )

    volatility = _as_dict(
        report.get("volatility_forecast")
    )

    news = _as_dict(
        report.get("news_sentiment_analysis")
    )

    if not prediction:

        limitations.append(
            "Stock prediction analysis is unavailable."
        )

    else:

        limitations.append(
            "Stock-price forecasts are experimental model "
            "estimates and are not guarantees of future prices."
        )

        uncertainty = _as_dict(
            prediction.get("uncertainty")
        )

        if uncertainty:

            limitations.append(
                uncertainty.get("interpretation")
                or "Prediction uncertainty details are limited."
            )

    if prediction.get("model_beats_baseline") is False:

            limitations.append(
                "The selected prediction model did not outperform "
                "every baseline on both MAE and RMSE during the "
                "final chronological holdout. Forecast reliability "
                "is therefore limited."
            )
    if not risk.get("risk_analysis_available", False):

        limitations.append(
            "Risk analysis is unavailable or incomplete."
        )

    if not volatility.get("deployment_ready", False):

        limitations.append(
            "The ML volatility forecast is experimental "
            "and is not marked deployment-ready."
        )

    if not _available(
        news.get("collection_timestamp_utc")
    ):

        limitations.append(
            "News collection timestamp is unavailable."
        )

    return {
        "limitations": limitations,
        "uncertainty_note": (
            "Historical observations, statistical indicators, "
            "and machine-learning forecasts describe different "
            "types of evidence. None guarantees future market "
            "performance."
        )
    }


# ------------------------------------------------------------
# 6. RESEARCH CONCLUSION
# ------------------------------------------------------------

def generate_research_conclusion(report: dict) -> dict:

    technical = _as_dict(
        report.get("technical_analysis_data")
    )

    prediction = _as_dict(
        report.get("prediction_analysis")
    )

    risk = _as_dict(
        report.get("risk_analysis")
    )

    technical_signal = technical.get("signal")

    forecast_direction = prediction.get(
        "forecast_direction"
    )

    if (
        technical_signal == "Buy"
        and forecast_direction == "Bullish"
    ):

        alignment = "Bullish alignment"

    elif (
        technical_signal == "Sell"
        and forecast_direction == "Bearish"
    ):

        alignment = "Bearish alignment"

    elif technical_signal and forecast_direction:

        alignment = "Mixed or conflicting signals"

    else:

        alignment = "Insufficient information"

    return {
        "signal_alignment": alignment,
        "risk_analysis_status": risk.get(
            "analysis_status",
            "Unavailable"
        ),
        "conclusion_note": (
            "This conclusion summarizes the available "
            "analytical findings. It is not a personalized "
            "investment recommendation."
        )
    }


# ------------------------------------------------------------
# 7. CENTRAL RESEARCH REPORT GENERATOR
# ------------------------------------------------------------

def generate_research_report(
    combined_report: dict
) -> dict:
    """
    Assemble the existing MarketMind AI agent outputs
    into a structured research report.

    Original report data is preserved.
    Existing agent calculations are not repeated.
    Mandatory source references cannot be disabled.
    """

    if not isinstance(combined_report, dict):

        raise ValueError(
            "A valid combined research report is required."
        )

    report = combined_report

    generated_timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    # --------------------------------------------------------
    # COLLECT EXISTING AGENT OUTPUTS
    # --------------------------------------------------------

    fundamental = _as_dict(
        report.get("fundamental_analysis")
    )

    technical = _as_dict(
        report.get("technical_analysis_data")
    )

    news = _as_dict(
        report.get("news_sentiment_analysis")
    )

    peers = _as_dict(
        report.get("peer_comparison")
    )

    prediction = _as_dict(
        report.get("prediction_analysis")
    )

    risk = _as_dict(
        report.get("risk_analysis")
    )

    volatility = _as_dict(
        report.get("volatility_forecast")
    )

    # --------------------------------------------------------
    # CLASSIFY NEWS FOR REPORT PRESENTATION
    # --------------------------------------------------------

    classified_news = classify_report_news(news)

    # Preserve the original sentiment metrics and other agent
    # fields, but expose only verified direct company articles in
    # the primary article list. Sector context is separate.
    report_news = dict(news)
    report_news["articles"] = (
        classified_news["direct_company_news"]
    )
    report_news["sector_context_articles"] = (
        classified_news["sector_context"]
    )
    report_news["article_classification"] = (
        classified_news["classification_summary"]
    )

    # --------------------------------------------------------
    # BUILD STRUCTURED REPORT
    # --------------------------------------------------------

    sources = collect_report_sources(report)

    generated_report = {

        "report_metadata": {
            "report_version": REPORT_VERSION,
            "generated_at_utc": generated_timestamp,
            "generation_status": "completed"
        },

        "executive_summary": (
            generate_executive_summary(report)
        ),

        "company_overview": (
            generate_company_overview(report)
        ),

        "fundamental_analysis": fundamental,

        "technical_analysis": (
    generate_technical_analysis_section(report)
),

        "news_and_sentiment": report_news,

        "peer_comparison": peers,

        "prediction_analysis": prediction,

        "risk_assessment": risk,

        "experimental_ml_volatility_forecast": volatility,

        "conflicting_findings": _as_dict(
            _as_dict(risk.get("analyses")).get(
                "agent_conflicts"
            )
        ),

        "data_limitations_and_uncertainty": (
            generate_data_limitations(report)
        ),

        "sources_and_references": sources,

        "research_conclusion": (
            generate_research_conclusion(report)
        ),

        "disclaimer": (
            "This research report is generated from "
            "historical market data, financial information, "
            "statistical analysis and experimental "
            "machine-learning models. It is not personalized "
            "investment advice or a guarantee of future "
            "market performance."
        )
    }

    return generated_report
