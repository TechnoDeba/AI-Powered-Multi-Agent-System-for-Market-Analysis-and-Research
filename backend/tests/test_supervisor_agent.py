from unittest.mock import patch
from app.agents.orchestrator import MultiAgentOrchestrator
from app.schemas import MultiAgentAnalysisResponse


def test_supervisor_bounded_retry_and_unavailable_news():
    """
    Validates PDF Page 4 Example:
    If the News Agent fails to retrieve relevant information, the LangGraph Supervisor
    retries within bounded limits (max_retries=2) and marks news as Unavailable/Failed
    without inventing fake news to fill the gap.
    """
    orch = MultiAgentOrchestrator(max_retries=2)

    empty_news = {
        "ticker": "INFY",
        "overall_sentiment": "No Recent Coverage",
        "sentiment_distribution": {
            "total_articles": 0,
            "positive_count": 0,
            "negative_count": 0,
            "neutral_count": 0,
            "average_score": 0.0,
        },
        "articles": [],
        "corporate_events": ["No major announcements flagged."],
        "corporate_event_details": [],
        "conflicting_reports": [],
        "uncertain_information": ["No live news articles returned."],
        "category_breakdown": {},
        "timeline_points": [],
        "sentiment_summary": "No live articles.",
        "data_source": "Yahoo Finance News API (yfinance)",
        "disclaimer": "News sentiment reflects automated analysis.",
        "timestamp": "2026-01-01T00:00:00+00:00",
    }

    with patch.object(orch.news_agent, "analyze", return_value=empty_news) as mock_news:
        result = orch.run_all_agents(
            ticker="INFY",
            market="NSE",
            period="1 Year",
            research_goal="Check bounded retry behavior",
        )

    # Initial attempt + 2 bounded retries = 3 calls
    assert mock_news.call_count == 3
    assert result["agent_statuses"]["news"]["status"] == "Unavailable"
    assert result["status"] == "Completed with Partial Data"
    assert result["ready_for_report"] is True
    assert len(result["research_plan"]) >= 5
    assert len(result["execution_trace"]) >= 6

    parsed = MultiAgentAnalysisResponse(**result)
    assert parsed.ticker == "INFY"
    assert parsed.news_sentiment.articles == []
