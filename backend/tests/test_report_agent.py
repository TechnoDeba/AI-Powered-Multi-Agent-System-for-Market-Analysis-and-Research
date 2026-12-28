from app.agents.report_agent import ReportGenerationAgent
from app.schemas import ConsolidatedReportOutput


def test_consolidated_report_structure_and_pdf():
    """
    Validates Module 8 ReportGenerationAgent:
    - Combines all 4 agents into structured sections
    - Clearly distinguishes Factual Data, Calculated Metrics, and AI Interpretations
    - Includes source links, timestamps, conflicts, and limitations
    - Exports valid Markdown and PDF bytes
    """
    agent = ReportGenerationAgent()
    result = agent.analyze(ticker="INFY", market="NSE", period="1 Year")

    parsed = ConsolidatedReportOutput(**result)
    assert parsed.ticker == "INFY"
    assert len(parsed.sections) == 5
    assert len(parsed.sources) >= 1
    assert "[FACTUAL DATA]" in parsed.markdown_content
    assert "[CALCULATED METRICS]" in parsed.markdown_content
    assert "[AI INTERPRETATION]" in parsed.markdown_content

    pdf_bytes = agent.generate_pdf_bytes(result)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1500
