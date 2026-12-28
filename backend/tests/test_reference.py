"""Module 10: the agents against the separate calculation in evaluation/reference.py.

The evaluation does this with live data. Here the same comparison runs offline,
so CI notices when a formula changes.
"""

import math

import pytest

from app.agents.fundamental import FundamentalAnalysisAgent
from app.agents.risk import RiskAnalysisAgent
from app.agents.technical import TechnicalAnalysisAgent
from app.models.enums import AnalysisPeriod, Market
from app.services.market_data import MarketDataService
from evaluation import reference
from evaluation.run import shown
from tests.fake_market import FakeFilings, FakeMarketProvider


def closes(provider, symbol, period):
    return {day.date(): float(c) for day, c in provider.history(symbol, period)["close"].items()}


def assert_same(items, expected):
    assert items
    for item in items:
        wanted = expected[item.key]
        assert (item.value is None) == (wanted is None), item.key
        if wanted is not None:
            assert math.isclose(item.value, wanted, rel_tol=1e-6, abs_tol=1e-9), item.key


@pytest.mark.parametrize("symbol, ticker, market, index, risk_free", [
    ("AAPL", "AAPL", Market.NASDAQ, "^GSPC", 0.04), ("INFY.NS", "INFY", Market.NSE, "^NSEI", 0.065)])
def test_agents_agree_with_the_separate_calculation(symbol, ticker, market, index, risk_free):
    provider = FakeMarketProvider()
    data = MarketDataService(provider)
    prices = closes(provider, symbol, "2y")

    technical = TechnicalAnalysisAgent(data).run(ticker, market, AnalysisPeriod.ONE_YEAR)
    assert_same(technical.indicators, reference.indicators(list(prices.values())))

    risk = RiskAnalysisAgent(data, FakeFilings()).run(ticker, market, AnalysisPeriod.ONE_YEAR)
    assert_same(risk.metrics, reference.risk(prices, closes(provider, index, "1y"), "1Y", risk_free))

    fundamental = FundamentalAnalysisAgent(data).run(ticker, market)
    price = next(m for m in fundamental.metrics if m.key == "pe").inputs["price"]  # already converted
    assert_same(fundamental.metrics, reference.fundamentals(provider.statements(symbol), 1.0, price))


def test_reading_numbers_from_the_report():
    assert shown("48.8%")[0] == pytest.approx(0.488)
    assert shown("478.83B")[0] == pytest.approx(478.83e9)
    assert shown("-2.01")[0] == pytest.approx(-2.01) and shown("38.01x")[0] == pytest.approx(38.01)
    assert shown("n/a") is None
