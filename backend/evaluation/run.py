"""Module 10 evaluation: real stocks through the real API, measured with the project's eight metrics.

    cd backend
    python -m evaluation.run            (about a minute, needs internet)

It uses a temporary in-memory database, so your own data is not touched, and
writes the tables to docs/evaluation/results.md.

    1 calculation accuracy    every number recalculated in reference.py from the raw data
    2 citation coverage       share of facts and calculations with a source
    3 citation correctness    does the cited source really contain the number or headline?
    4 agent completion rate   share of agents that delivered
    5 error recovery          failures are caused on purpose
    6 response time
    7 operational cost
    8 report completeness     sections present
"""

import os

os.environ.setdefault("JWT_SECRET_KEY", "evaluation-only-key-that-is-at-least-32-characters")
os.environ.setdefault("SUPERVISOR_RETRY_SECONDS", "0.5")

import logging
import math
import re
import statistics
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db, get_session_factory
from app.main import app
from app.services.filings import get_filings_source
from app.services.llm import get_language_model
from app.services.market_data import MarketDataService, ProviderUnavailableError, get_market_data_service
from app.services.market_data.provider import YahooFinanceProvider
from evaluation import reference

API = "/api/v1"
PERIOD = "1Y"
STOCKS = [("INFY", "NSE"), ("RELIANCE", "NSE"), ("HDFCBANK", "NSE"), ("TCS", "BSE"),
          ("AAPL", "NASDAQ"), ("MSFT", "NASDAQ"), ("JPM", "NYSE"), ("KO", "NYSE")]
SUFFIX = {"NSE": ".NS", "BSE": ".BO"}
INDEX = {"NSE": "^NSEI", "BSE": "^NSEI", "NYSE": "^GSPC", "NASDAQ": "^GSPC"}
CURRENCY = {"NSE": "INR", "BSE": "INR", "NYSE": "USD", "NASDAQ": "USD"}
RISK_FREE = {"INR": 0.065, "USD": 0.04}
RESULTS = Path(__file__).resolve().parents[2] / "docs" / "evaluation" / "results.md"


class RecordingProvider:
    """Yahoo Finance, but it remembers the raw answers and can be told to fail."""

    def __init__(self):
        self.yahoo = YahooFinanceProvider()
        self.name = self.yahoo.name
        self.raw = {}
        self.failures = {}  # kind of data -> how many of the next requests fail
        self.replay = False

    def _get(self, kind, *args):
        if self.failures.get(kind, 0) > 0:
            self.failures[kind] -= 1
            raise ProviderUnavailableError(f"{kind} switched off for the evaluation")
        if not (self.replay and (kind, *args) in self.raw):
            self.raw[(kind, *args)] = getattr(self.yahoo, kind)(*args)
        return self.raw[(kind, *args)]

    def search(self, query, limit):
        return self._get("search", query, limit)

    def history(self, symbol, period):
        return self._get("history", symbol, period)

    def info(self, symbol):
        return self._get("info", symbol)

    def statements(self, symbol):
        return self._get("statements", symbol)

    def news(self, symbol, limit):
        return self._get("news", symbol, limit)

    # ---------- the raw data again, for the checks ----------

    def closes(self, symbol) -> dict:
        frames = [f for (kind, *args), f in self.raw.items() if kind == "history" and args[0] == symbol]
        longest = max(frames, key=len)
        return {day.date(): float(c) for day, c in longest["close"].items() if not math.isnan(c) and c > 0}

    def headlines(self, symbol) -> dict[str, str]:
        return {item.url: item.title for (kind, *args), items in self.raw.items()
                if kind == "news" and args[0] == symbol for item in items}


class CountingModel:
    """Stands in for a language model, only to measure how much text one report would send."""

    name = "none (counting only)"
    characters = 0

    def complete(self, system, user):
        self.characters = self.characters or len(system) + len(user)
        return "not used"


class Evaluation:
    def __init__(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        self.sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        self.provider = RecordingProvider()
        self.fresh_cache()

        def database():
            with self.sessions() as session:
                yield session

        app.dependency_overrides.update({
            get_db: database,
            get_session_factory: lambda: self.sessions,
            get_market_data_service: lambda: self.market_data,
            get_language_model: lambda: None,
        })
        self.client = TestClient(app)
        account = {"email": "evaluation@example.com", "password": "Evaluat1on-only"}
        self.client.post(f"{API}/auth/register", json=account)
        token = self.client.post(f"{API}/auth/login", data={"username": account["email"], "password": account["password"]})
        self.headers = {"Authorization": f"Bearer {token.json()['access_token']}"}

    def fresh_cache(self):
        self.market_data = MarketDataService(self.provider, cache_seconds=900, attempts=2)  # as in the app

    def get(self, path, **params):
        response = self.client.get(API + path, headers=self.headers, params=params)
        return response.json() if response.status_code == 200 else None

    def research(self, ticker, market) -> dict:
        self.fresh_cache()  # so every run has to download its data
        started = self.client.post(f"{API}/research", headers=self.headers,
                                   json={"ticker": ticker, "market": market, "period": PERIOD})
        if started.status_code != 202:
            return {"task": {"status": "not started", "agents": []}, "report": None, "answer": started.json()["detail"]}
        task_id = started.json()["task_id"]
        history = next(i for i in self.get("/research/history", limit=100)["items"] if i["task_id"] == task_id)
        task = self.get(f"/research/{task_id}")
        return {
            "ticker": ticker, "market": market, "task": task, "seconds": history["total_seconds"],
            "report": self.get(f"/research/{task_id}/report"),
            "agents": {a["agent"]: self.get(f"/research/{task_id}/agents/{a['agent']}") for a in task["agents"]},
        }


def close_enough(a, b) -> bool:
    if a is None or b is None:
        return a is b
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)


def reference_values(provider, run) -> dict[str, dict]:
    symbol = run["ticker"] + SUFFIX.get(run["market"], "")
    closes = provider.closes(symbol)
    traded = CURRENCY[run["market"]]
    reported = provider.raw[("info", symbol)].get("financialCurrency") or traded
    rate = 1.0 if reported == traded else list(provider.closes(f"{reported}{traded}=X").values())[-1]
    last = closes[max(closes)]
    return {
        "fundamental": reference.fundamentals(provider.raw[("statements", symbol)], rate, last),
        "technical": reference.indicators(list(closes.values())),
        "risk": reference.risk(closes, provider.closes(INDEX[run["market"]]), PERIOD, RISK_FREE[traded]),
        "price": {"last": last, "day": max(closes)},
    }


def check_calculations(run, expected) -> list[tuple[str, str, bool]]:
    result = []
    for agent, field in (("fundamental", "metrics"), ("technical", "indicators"), ("risk", "metrics")):
        for item in (run["agents"].get(agent) or {field: []})[field]:
            result.append((agent, item["key"], close_enough(item["value"], expected[agent][item["key"]])))
    return result


def shown(text: str) -> tuple[float, float] | None:
    """'48.8%' -> (0.488, rounding error allowed)."""
    found = re.fullmatch(r"([-+]?[\d,]*\.?(\d*))([%xTBMK]?)", text.strip())
    if not found or not found[1]:
        return None
    scale = {"%": 0.01, "T": 1e12, "B": 1e9, "M": 1e6, "K": 1e3}.get(found[3], 1)
    return float(found[1].replace(",", "")) * scale, 0.5001 * 10 ** -len(found[2]) * scale


def check_citations(provider, run, expected) -> list[tuple[str, bool]]:
    """For what the report states as a fact or a calculation: is it in the source it cites?"""
    report = run["report"]
    symbol = run["ticker"] + SUFFIX.get(run["market"], "")
    sources = {s["id"]: s for s in report["sources"]}
    headlines = provider.headlines(symbol)
    raw = provider.raw[("statements", symbol)]["income"]
    checks = []

    def number(what, text, value):
        parsed = shown(text)
        checks.append((what, (value is None) if parsed is None else value is not None and abs(parsed[0] - value) <= parsed[1]))

    for section in report["sections"]:
        if section["status"] != "complete":
            continue  # only says why the analysis is missing, there is nothing to cite
        for item in [*section["claims"], *section["tables"]]:
            if item["kind"] != "interpretation":
                checks.append(("source numbers exist", bool(item["sources"]) and all(i in sources for i in item["sources"])))
        for claim in section["claims"]:
            if claim["text"].startswith("The last closing price was"):
                price, day = re.search(r"was ([\d,.]+) \w+ on ([\d-]+)", claim["text"]).groups()
                number("closing price", price, expected["price"]["last"])
                checks.append(("closing price", day == str(expected["price"]["day"])))
        for table in section["tables"]:
            if table["title"] == "Key ratios":
                labels = {m["label"]: m["key"] for m in run["agents"]["fundamental"]["metrics"]}
                for row in table["rows"]:
                    number("ratios", row[1], expected["fundamental"][labels[row[0]]])
            elif table["title"].startswith("Indicators on"):
                labels = {m["label"]: m["key"] for m in run["agents"]["technical"]["indicators"]}
                for row in table["rows"]:
                    number("indicators", row[1], expected["technical"][labels[row[0]]])
            elif table["title"] == "Risk measures":
                labels = {m["label"]: m["key"] for m in run["agents"]["risk"]["metrics"]}
                for row in table["rows"]:
                    number("risk measures", row[1], expected["risk"][labels[row[0]]])
            elif table["title"].startswith("Reported figures by year"):
                by_year = {f"FY{c.year}": c for c in raw.columns}
                for row in table["rows"]:
                    for cell, names in ((1, ("Total Revenue", "Operating Revenue")),
                                        (2, ("Operating Income", "Total Operating Income As Reported")), (3, ("Net Income",))):
                        values = [raw.at[n, by_year[row[0]]] for n in names if row[0] in by_year and n in raw.index]
                        values = [float(v) for v in values if not math.isnan(v)]
                        number("reported figures", row[cell], values[0] if values else None)
            elif table["title"].startswith("Latest"):
                for row in table["rows"]:
                    title, cited = re.match(r"(.*?) \[(\d+)\]", row[1]).groups()
                    source = sources[int(cited)]
                    if source["kind"] == "news":
                        original = headlines.get(source["url"], "")
                        checks.append(("headlines", bool(original) and original.split()[:6] == title.split()[:6]))
    return checks


def link_status(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"})
    try:
        with urllib.request.urlopen(request, timeout=10):
            return "opens"
    except urllib.error.HTTPError as exc:
        return "broken" if exc.code in (404, 410) else "refuses programs"
    except Exception:
        return "no answer"


def recovery_scenarios(evaluation) -> list[tuple[str, str, str, bool]]:
    """Uses the data already downloaded, so only the failures themselves are tested."""
    provider = evaluation.provider
    provider.replay = True
    forever = 10**6
    everything = ("statements", "news", "history", "info", "search")
    markets = dict(STOCKS)
    scenarios = [
        ("Every kind of request fails once", "AAPL", dict.fromkeys(everything, 1), "completed", 6),
        ("Statements fail three times", "AAPL", {"statements": 3}, "completed", 6),
        ("Prices fail five times", "AAPL", {"history": 5}, "completed", 6),
        ("Statements stay unavailable", "AAPL", {"statements": forever}, "partial", 5),
        ("News stays unavailable, SEC filings still work", "AAPL", {"news": forever}, "completed", 6),
        ("News stays unavailable, no second source", "INFY", {"news": forever}, "partial", 5),
        ("Yahoo is down, SEC filings still work", "AAPL", dict.fromkeys(everything, forever), "partial", 1),
        ("Yahoo is down, no second source", "INFY", dict.fromkeys(everything, forever), "failed", 0),
    ]
    rows = []
    for name, ticker, failures, wanted, wanted_sections in scenarios:
        provider.failures = dict(failures)
        run = evaluation.research(ticker, markets[ticker])
        status = run["task"]["status"]
        if status == "not started" and wanted == "failed":
            wanted, sections, detail = status, 0, f"refused with the message: {run['answer']}"
        else:
            tries = ", ".join(f"{a['agent']} {a['attempts']}" for a in run["task"]["agents"] if a.get("attempts", 1) > 1)
            sections = run["report"]["quality"]["sections_complete"] if run["report"] else 0
            detail = f"agent attempts: {tries or 'one each'}; report with {sections} of 6 sections"
        rows.append((f"{name} ({ticker})", status, detail, (status, sections) == (wanted, wanted_sections)))
    provider.failures = {}
    return rows


def share(good, total) -> str:
    return f"{good / total:.1%} ({good} of {total})" if total else "n/a"


def main() -> None:
    evaluation = Evaluation()
    provider = evaluation.provider
    runs, calculations, citations, lines = [], [], [], []
    for ticker, market in STOCKS:
        run = evaluation.research(ticker, market)
        print(f"{ticker:9} {market:7} {run['task']['status']}", flush=True)
        runs.append(run)
        if not run["report"]:
            lines.append(f"| {ticker} | {market} | {run['task']['status']} | - | - | - | - |")
            continue
        expected = reference_values(provider, run)
        calculated, cited = check_calculations(run, expected), check_citations(provider, run, expected)
        calculations += calculated
        citations += cited
        for agent, key, right in calculated:
            if not right:
                print("   differs:", agent, key)
        for what, right in cited:
            if not right:
                print("   not supported:", what)
        quality = run["report"]["quality"]
        lines.append(f"| {ticker} | {market} | {run['task']['status']} | {run['seconds']:.1f} s | {sum(c[2] for c in calculated)}/{len(calculated)} | "
                     f"{sum(c[1] for c in cited)}/{len(cited)} | {quality['sections_complete']}/{quality['sections_required']} |")

    reports = [r["report"] for r in runs if r.get("report")]
    agent_runs = [a for r in runs for a in r["task"]["agents"]]
    urls = sorted({s["url"] for r in reports for s in r["sources"] if s["url"]})
    with ThreadPoolExecutor(max_workers=12) as pool:
        links = list(pool.map(link_status, urls))
    recovery = recovery_scenarios(evaluation)

    counter = CountingModel()
    app.dependency_overrides[get_language_model] = lambda: counter
    evaluation.research("AAPL", "NASDAQ")

    seconds = [r["seconds"] for r in runs if r.get("seconds")]
    to_cite = sum(r["quality"]["statements_to_cite"] for r in reports)
    completed = sum(r["task"]["status"] == "completed" for r in runs)
    delivered = sum(a["status"] == "success" for a in agent_runs)
    metrics = [
        ("1 Calculation accuracy", share(sum(c[2] for c in calculations), len(calculations)), "recalculated from the raw data, equal to 6 digits"),
        ("2 Citation coverage", share(sum(r["quality"]["statements_cited"] for r in reports), to_cite), "facts and calculations with a source"),
        ("3 Citation correctness", share(sum(c[1] for c in citations), len(citations)), "numbers and headlines found in the cited source"),
        ("4 Agent completion rate", share(delivered, len(agent_runs)), f"{completed} of {len(runs)} research tasks completed"),
        ("5 Error recovery", share(sum(r[3] for r in recovery), len(recovery)), "failures caused on purpose, handled as designed"),
        ("6 Response time", f"median {statistics.median(seconds):.1f} s, slowest {max(seconds):.1f} s", "whole research task, nothing cached"),
        ("7 Operational cost", "0.00 per report", "no paid service; see below"),
        ("8 Report completeness", share(sum(r["quality"]["sections_complete"] for r in reports), sum(r["quality"]["sections_required"] for r in reports)), "required sections present"),
    ]
    kinds = sorted({c[0] for c in citations})
    text = "\n".join([
        "# Evaluation results", "",
        f"Written by `python -m evaluation.run` on {datetime.now(UTC):%Y-%m-%d %H:%M} UTC. {len(STOCKS)} real stocks, period {PERIOD}.", "",
        "| Metric | Result | Meaning |", "|---|---|---|", *(f"| {a} | {b} | {c} |" for a, b, c in metrics), "",
        "## Per stock", "", "| Stock | Market | Status | Time | Numbers equal | Citations supported | Sections |",
        "|---|---|---|---|---|---|---|", *lines, "",
        "## Citation checks", "", "| What was compared with the source | Supported |", "|---|---|",
        *(f"| {k} | {share(sum(c[1] for c in citations if c[0] == k), sum(c[0] == k for c in citations))} |" for k in kinds), "",
        f"Source links ({len(urls)} different): " + ", ".join(f"{links.count(k)} {k}" for k in sorted(set(links))) + ".", "",
        "## Failures caused on purpose", "",
        "Every download is tried twice, and the Supervisor runs a failed agent up to three times.", "", "| Failure | Result | What happened | As designed |", "|---|---|---|---|",
        *(f"| {a} | {b} | {c} | {'yes' if d else 'NO'} |" for a, b, c, d in recovery), "",
        "## Cost", "",
        "Yahoo Finance and SEC EDGAR are free and the summary is written by rules, so a report costs nothing per run. "
        f"With a language model switched on, the summary request would send about {counter.characters // 4:,} tokens "
        f"({counter.characters:,} characters, 4 per token) and receive about 200, once or twice per report. "
        "This is an estimate; no real model was used.", "",
    ])
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(text, encoding="utf-8", newline="\n")
    print("\n" + text)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # company names on a Windows console
    logging.disable(logging.CRITICAL)  # the failures below are intended
    main()
