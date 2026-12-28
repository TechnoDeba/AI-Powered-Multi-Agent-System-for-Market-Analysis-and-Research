"""A second, separate calculation of the numbers the agents report.

Nothing here imports the agents' formulas. It starts from the provider's raw
tables and uses only the standard library, so a mistake in ratios.py,
indicators.py or metrics.py cannot hide in its own check.
"""

import math
import statistics
from datetime import timedelta

DAYS = {"1M": 31, "3M": 92, "6M": 183, "1Y": 366, "2Y": 731, "5Y": 1827}


def _divide(a, b):
    return None if a is None or b is None or b <= 0 else a / b


def _change(new, old):
    return None if new is None or old is None or old <= 0 else new / old - 1


def _mean_of(new, old):
    return new if old is None else (None if new is None else (new + old) / 2)


def fundamentals(raw: dict, currency_rate: float, price: float) -> dict[str, float | None]:
    """`raw` holds the provider's three tables, `currency_rate` = trading currency per reporting currency."""
    years = sorted(set(raw["income"].columns) | set(raw["balance"].columns), reverse=True)

    def get(table, *names, year=0):
        if year >= len(years) or years[year] not in raw[table].columns:
            return None
        for name in names:
            if name in raw[table].index:
                number = float(raw[table].at[name, years[year]])
                if not math.isnan(number):
                    return number
        return None

    def revenue(year=0):
        return get("income", "Total Revenue", "Operating Revenue", year=year)

    def profit(year=0):
        return get("income", "Net Income", "Net Income Common Stockholders", year=year)

    def equity(year=0):
        return get("balance", "Stockholders Equity", "Common Stock Equity", year=year)

    def assets(year=0):
        return get("balance", "Total Assets", year=year)

    operating = get("income", "Operating Income", "Total Operating Income As Reported")
    shares = get("balance", "Ordinary Shares Number", "Share Issued")
    eps = get("income", "Diluted EPS", "Basic EPS")
    price = price / currency_rate
    oldest = max((y for y in range(len(years)) if revenue(y) is not None), default=0)
    first = revenue(oldest)
    return {
        "revenue_growth": _change(revenue(), revenue(1)),
        "revenue_cagr": (revenue() / first) ** (1 / oldest) - 1 if oldest >= 2 and first and first > 0 else None,
        "net_income_growth": _change(profit(), profit(1)),
        "gross_margin": _divide(get("income", "Gross Profit"), revenue()),
        "operating_margin": _divide(operating, revenue()),
        "net_margin": _divide(profit(), revenue()),
        "roe": _divide(profit(), _mean_of(equity(), equity(1))),
        "roa": _divide(profit(), _mean_of(assets(), assets(1))),
        "debt_to_equity": _divide(get("balance", "Total Debt"), equity()),
        "current_ratio": _divide(get("balance", "Current Assets"), get("balance", "Current Liabilities")),
        "interest_coverage": _divide(operating, get("income", "Interest Expense", "Interest Expense Non Operating")),
        "fcf_margin": _divide(get("cashflow", "Free Cash Flow"), revenue()),
        "pe": _divide(price, eps if eps is not None else _divide(profit(), shares)),  # as documented in the app
        "pb": _divide(price * shares, equity()) if shares else None,
        "ps": _divide(price * shares, revenue()) if shares else None,
    }


def _ema(values: list[float], n: int) -> list[float]:
    """Starts with a plain average; the result is n - 1 values shorter."""
    average = sum(values[:n]) / n
    result = [average]
    for value in values[n:]:
        average += (value - average) * 2 / (n + 1)
        result.append(average)
    return result


def _yearly(deviation: float) -> float:
    return deviation * math.sqrt(252)


def indicators(closes: list[float]) -> dict[str, float | None]:
    ups = [max(b - a, 0) for a, b in zip(closes, closes[1:], strict=False)]
    downs = [max(a - b, 0) for a, b in zip(closes, closes[1:], strict=False)]
    up, down = sum(ups[:14]) / 14, sum(downs[:14]) / 14
    for u, d in zip(ups[14:], downs[14:], strict=True):
        up, down = (13 * up + u) / 14, (13 * down + d) / 14
    fast, slow = _ema(closes, 12), _ema(closes, 26)
    line = [f - s for f, s in zip(fast[len(fast) - len(slow):], slow, strict=True)]
    signal = _ema(line, 9)[-1]
    logs = [math.log(b / a) for a, b in zip(closes[-21:], closes[-20:], strict=False)]
    return {
        "sma20": sum(closes[-20:]) / 20,
        "sma50": sum(closes[-50:]) / 50,
        "sma200": sum(closes[-200:]) / 200 if len(closes) >= 200 else None,
        "ema20": _ema(closes, 20)[-1],
        "ema50": _ema(closes, 50)[-1],
        "rsi14": 100 * up / (up + down),
        "macd": line[-1],
        "macd_signal": signal,
        "macd_histogram": line[-1] - signal,
        "volatility20": _yearly(statistics.stdev(logs)),
    }


def risk(stock: dict, index: dict, period: str, risk_free: float) -> dict[str, float]:
    """`stock` and `index` map a day to its closing price."""
    def window(series):
        start = max(series) - timedelta(days=DAYS[period])
        return {day: series[day] for day in sorted(series) if day >= start}

    def returns(series):
        days = sorted(series)
        return {day: series[day] / series[before] - 1 for before, day in zip(days, days[1:], strict=False)}

    stock = window(stock)
    prices, by_day = list(stock.values()), returns(stock)
    daily = list(by_day.values())
    mean, deviation = statistics.fmean(daily), statistics.stdev(daily)
    downside = _yearly(math.sqrt(sum(min(r, 0) ** 2 for r in daily) / len(daily)))

    peak, falls = prices[0], []
    for price in prices:
        peak = max(peak, price)
        falls.append(1 - price / peak)

    ordered = sorted(daily)
    position = 0.05 * (len(ordered) - 1)
    low = int(position)
    limit = ordered[low] + (ordered[low + 1] - ordered[low]) * (position - low)

    index_by_day = returns(window(index))
    both = sorted(by_day.keys() & index_by_day.keys())
    xs, ys = [index_by_day[d] for d in both], [by_day[d] for d in both]
    return {
        "volatility": _yearly(deviation),
        "downside_deviation": downside,
        "max_drawdown": max(falls),
        "current_drawdown": falls[-1],
        "var_95": -limit,
        "var_95_normal": statistics.NormalDist().inv_cdf(0.95) * deviation - mean,
        "expected_shortfall": -statistics.fmean(r for r in daily if r <= limit),
        "sharpe": (mean * 252 - risk_free) / _yearly(deviation),
        "sortino": (mean * 252 - risk_free) / downside,
        "period_return": prices[-1] / prices[0] - 1,
        "beta": statistics.covariance(xs, ys) / statistics.variance(xs),
        "correlation": statistics.correlation(xs, ys),
    }
