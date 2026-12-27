"""PDF export of the structured report (reportlab for layout, matplotlib for the charts)."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

KIND = {"fact": ("FACT", "#2430D6"), "metric": ("CALCULATED", "#1E7F55"), "ai": ("AI INTERPRETATION", "#B26A00")}
SWAP = {"−": "-", "→": "->", "≥": ">=", "≤": "<=", "…": "...", "·": "|", "×": "x", "÷": "/", "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "•": "-", "≈": "~", " ": " "}


def clean(s) -> str:
    """Helvetica only has Latin-1 glyphs, so map the few typographic characters we use and drop the rest."""
    s = "".join(SWAP.get(c, c) for c in str(s))
    return s.encode("cp1252", "replace").decode("cp1252").replace("?", "?") if s else ""


def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    buf.seek(0)
    return buf


def charts_png(ch: dict) -> list[tuple[str, io.BytesIO]]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = []

    def fig():
        f, ax = plt.subplots(figsize=(7.2, 2.5))
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        ax.grid(alpha=0.2)
        return f, ax
    if ch.get("technical"):
        c = ch["technical"]
        f, ax = fig()
        x = range(len(c["dates"]))
        ax.plot(x, c["close"], color="#0C1030", lw=1.6, label="Close")
        for k, col, lab in (("sma50", "#E08A00", "SMA 50"), ("sma200", "#C0392B", "SMA 200")):
            ax.plot(x, [v if v is not None else float("nan") for v in c[k]], color=col, lw=1.1, label=lab)
        ax.set_xticks([0, len(c["dates"]) // 2, len(c["dates"]) - 1]); ax.set_xticklabels([c["dates"][0], c["dates"][len(c["dates"]) // 2], c["dates"][-1]], fontsize=8)
        ax.legend(fontsize=8, frameon=False, ncol=3); ax.set_title("Price and moving averages (calculated from daily prices)", fontsize=9, loc="left")
        out.append(("Price and moving averages", _png(f))); plt.close(f)
    if ch.get("risk"):
        r = ch["risk"]
        f, ax = fig()
        ax.fill_between(range(len(r["dates"])), [v * 100 for v in r["drawdown"]], 0, color="#C0392B", alpha=0.3); ax.plot([v * 100 for v in r["drawdown"]], color="#C0392B", lw=1.2)
        ax.set_xticks([0, len(r["dates"]) // 2, len(r["dates"]) - 1]); ax.set_xticklabels([r["dates"][0], r["dates"][len(r["dates"]) // 2], r["dates"][-1]], fontsize=8)
        ax.set_ylabel("% below peak", fontsize=8); ax.set_title("Drawdown from the previous peak, 1 year (calculated)", fontsize=9, loc="left")
        out.append(("Drawdown", _png(f))); plt.close(f)
    if ch.get("fan"):
        fa = ch["fan"]
        f, ax = fig()
        ax.fill_between(fa["days"], fa["p5"], fa["p95"], color="#2430D6", alpha=0.12); ax.fill_between(fa["days"], fa["p25"], fa["p75"], color="#2430D6", alpha=0.22)
        ax.plot(fa["days"], fa["p50"], color="#2430D6", lw=1.8); ax.axhline(fa["price"], color="#8A90B0", ls=":")
        ax.set_xlabel("trading days ahead", fontsize=8); ax.set_title("Simulated price range, base case: median, 25-75% and 5-95% bands (simulation, not a forecast)", fontsize=9, loc="left")
        out.append(("Scenario range", _png(f))); plt.close(f)
    if ch.get("sentiment"):
        t = ch["sentiment"]
        f, ax = fig()
        ax.bar(range(len(t)), [d["score"] for d in t], color=["#2E9E6B" if d["score"] >= .15 else "#C0392B" if d["score"] <= -.15 else "#8A90B0" for d in t]); ax.axhline(0, color="#0C1030", lw=0.8)
        ax.set_xticks(range(len(t))); ax.set_xticklabels([d["date"][5:] for d in t], fontsize=6, rotation=60); ax.set_ylim(-1, 1)
        ax.set_title("News sentiment by day, -1 negative to +1 positive (AI interpretation of headlines)", fontsize=9, loc="left")
        out.append(("News sentiment", _png(f))); plt.close(f)
    return out


def to_pdf(rep: dict) -> bytes:
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12, alignment=TA_LEFT)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, leading=10, textColor=colors.HexColor("#5B6180"))
    h1, h2 = ParagraphStyle("h1", parent=ss["Title"], fontSize=18, leading=22, alignment=TA_LEFT), ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, spaceBefore=12, spaceAfter=4)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm, title=clean(rep["title"]), author="Research assistant")
    P = lambda t, st=body: Paragraph(t, st)  # noqa: E731
    story = [P(escape(clean(rep["title"])), h1), P(escape(f"Status: {rep['status']}  |  generated {rep['generated_at']}  |  data up to {rep['data_as_of']}"), small),
             P(escape(clean('Request: "' + rep["request"] + '"')), small), Spacer(1, 6)]
    legend = [[P(f'<font color="{c}"><b>{n}</b></font>', body), P(escape(clean(rep["legend"][k])), small)] for k, (n, c) in KIND.items()]
    t = Table(legend, colWidths=[3.6 * cm, 13.7 * cm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C9CCDD")), ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E3E5EF"))]))
    story += [P("How to read this report", h2), t]
    pics = dict(charts_png(rep.get("charts") or {}))
    after = {"technical": ["Price and moving averages"], "risk": ["Drawdown", "Scenario range"], "news": ["News sentiment"]}
    for s in rep["sections"]:
        story.append(P(escape(clean(s["title"])), h2))
        for it in s["items"]:
            if it["kind"] == "note":
                story.append(P(escape(clean(it["text"])), small)); continue
            lab, col = KIND[it["kind"]]
            txt = f'<font color="{col}" size="7"><b>[{lab}]</b></font> {escape(clean(it["text"]))}'
            if it.get("basis") and it["basis"] != "calculated from the data above":
                txt += f' <font color="#5B6180" size="7">(basis: {escape(clean(it["basis"]))})</font>'
            src = it.get("source")
            if src:
                nm = escape(clean(src.get("name") or ""))
                link = f'<a href="{escape(src["url"])}" color="#2430D6">{nm}</a>' if src.get("url") else nm
                txt += f' <font color="#5B6180" size="7">source: {link}{", " + escape(clean(src["timestamp"])) if src.get("timestamp") else ""}</font>'
            story.append(P(txt))
            story.append(Spacer(1, 2.5))
        for name in after.get(s["id"], []):
            if name in pics:
                im = Image(pics[name], width=17 * cm, height=17 * cm * 0.36)
                story += [Spacer(1, 4), KeepTogether([im])]
    def footer(c, d):
        c.saveState(); c.setFont("Helvetica", 7); c.setFillColor(colors.HexColor("#5B6180"))
        c.drawString(1.8 * cm, 0.9 * cm, clean(rep["title"])[:90]); c.drawRightString(A4[0] - 1.8 * cm, 0.9 * cm, f"Page {d.page}"); c.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
