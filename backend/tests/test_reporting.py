import sys

sys.path.insert(0, "tests")
import test_supervisor as ts  # noqa: E402
from app.reporting.pdf import to_pdf  # noqa: E402

SECTIONS = ["Company overview", "Fundamental analysis", "Technical analysis", "News and sentiment summary", "Risk assessment", "Conflicting findings",
            "Supporting sources and timestamps", "Data limitations and uncertainty", "How to read this report"]


def full():
    return ts.run()["report"]


def test_report_has_every_required_section_and_labels():
    rep = full()
    assert [s["title"] for s in rep["sections"]] == SECTIONS and rep["version"] == 2
    kinds = {i["kind"] for s in rep["sections"] for i in s["items"]}
    assert {"fact", "metric", "ai"} <= kinds
    md = rep["markdown"]
    assert "**[Fact]**" in md and "**[Calculated]**" in md and "**[AI interpretation]**" in md


def test_kinds_are_assigned_correctly():
    rep = full()
    sec = {s["id"]: s["items"] for s in rep["sections"]}
    fund = sec["fundamental"]
    assert any(i["kind"] == "fact" and i["text"].startswith("Revenue:") for i in fund)          # reported figure
    assert any(i["kind"] == "metric" and i["text"].startswith("Net margin") for i in fund)      # ratio computed here
    assert any(i["kind"] == "ai" and i["text"].startswith("Growth (") for i in fund)            # interpretation
    assert all(i["kind"] == "fact" for i in sec["news"] if i["text"][:4].isdigit())             # headlines are facts
    assert all(i["kind"] in ("ai", "note") for i in sec["conflicts"])


def test_sources_have_links_or_timestamps():
    rep = full()
    items = [i for s in rep["sections"] if s["id"] == "sources" for i in s["items"] if i["kind"] == "fact"]
    assert items and all(i["source"].get("timestamp") for i in items)
    assert any(i["source"].get("url") for i in items)


def test_unavailable_news_is_stated_not_invented():
    rep = ts.run(news=ts.flaky(99, ts.ProviderError("offline")))["report"]
    sec = {s["id"]: s["items"] for s in rep["sections"]}
    assert [i["kind"] for i in sec["news"]] == ["note"] and "unavailable" in sec["news"][0]["text"]
    assert any("News analysis unavailable" in i["text"] for i in sec["limitations"])
    assert "news" not in rep["charts"] and "sentiment" not in rep["charts"]


def test_pdf_is_valid_and_contains_content():
    pdf = to_pdf(full())
    assert pdf[:5] == b"%PDF-" and len(pdf) > 20000 and pdf.count(b"/Type /Page") >= 3
