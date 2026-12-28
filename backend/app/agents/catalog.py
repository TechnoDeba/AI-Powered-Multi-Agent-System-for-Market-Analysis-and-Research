"""Who is who: the display name and the role name of every agent (and the Supervisor).

The same names appear on the report's "Prepared by" lines, the web report's "by ..." badges, the research page's agent map and
the landing page's "Meet the agents" cards (frontend/src/agents.js mirrors this table; a test keeps the two in step).
"""

from typing import NamedTuple


class AgentInfo(NamedTuple):
    name: str
    role_name: str
    does: str


SUPERVISOR = "supervisor"
AGENTS: dict[str, AgentInfo] = {
    SUPERVISOR: AgentInfo("Supervisor", "The manager",
                          "Reads your request, plans the steps, sends each to the right agent, checks results and retries failures."),
    "market_data": AgentInfo("Market data agent", "The data collector",
                             "Prices, company profile and statements from Yahoo Finance, with data checks and recorded sources."),
    "fundamental_analysis": AgentInfo("Fundamental analysis agent", "The accountant",
                                      "Revenue, profit, debt and stability ratios, peers, and a financial-stability model."),
    "technical_analysis": AgentInfo("Technical analysis agent", "The chart reader",
                                    "SMA, EMA, RSI, MACD, volatility and a trend model."),
    "news_analysis": AgentInfo("News & sentiment agent", "The journalist",
                               "Recent news and press releases, sentiment, events and conflicting reports."),
    "risk_analysis": AgentInfo("Risk analysis agent", "The risk officer",
                               "Volatility, drawdown, financial and sector risks, and where the other agents disagree."),
    "comparison_agent": AgentInfo("Comparison agent", "The referee", "Puts two or more companies side by side."),
    "report_agent": AgentInfo("Report generation agent", "The writer", "One cited report with PDF, Markdown and Excel downloads."),
}


def info(agent: str) -> AgentInfo:
    """'market_data:INFY' (per-company market data in a comparison) is the market data agent."""
    return AGENTS.get("market_data" if agent.startswith("market_data:") else agent) or AgentInfo(agent, "", "")
