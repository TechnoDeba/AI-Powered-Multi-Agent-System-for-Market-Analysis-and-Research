"""
Module 8: AI-Powered Research Report Generation — Package Exports.
"""

from app.agents.research_report.formatter import (
    build_structured_report,
    extract_supporting_sources,
    render_report_markdown,
)
from app.agents.research_report.schemas import (
    AIInterpretationItem,
    AIInterpretationsSection,
    CalculatedMetricItem,
    CalculatedMetricsSection,
    EvidenceCategory,
    FactualDataSection,
    FactualRecordItem,
    SourceAttributionItem,
    StructuredResearchReport,
)

__all__ = [
    "AIInterpretationItem",
    "AIInterpretationsSection",
    "CalculatedMetricItem",
    "CalculatedMetricsSection",
    "EvidenceCategory",
    "FactualDataSection",
    "FactualRecordItem",
    "SourceAttributionItem",
    "StructuredResearchReport",
    "build_structured_report",
    "extract_supporting_sources",
    "render_report_markdown",
]
