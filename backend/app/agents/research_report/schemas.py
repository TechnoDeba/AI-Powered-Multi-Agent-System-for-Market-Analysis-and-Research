"""
Module 8: AI-Powered Research Report Generation — Step 1 Pydantic v2 Schemas.

Enforces strict separation between:
- A. Factual Data (directly observed market, company, financial, and source records)
- B. Calculated Metrics (deterministic outputs from Modules 1–6 engines)
- C. AI-Generated Interpretations (synthesized summaries, sentiment, ML outlooks, conclusions)
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.agents.supervisor.schemas import (
    AgentTaskStatus,
    MissingInformation,
    ReportLifecycleStatus,
    ResearchConflict,
    ResearchIntent,
    ResearchPlan,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class EvidenceCategory(str, Enum):
    """Strict provenance classification preventing mixing of facts, math, and interpretations."""

    FACTUAL_DATA = "factual_data"
    CALCULATED_METRIC = "calculated_metric"
    AI_INTERPRETATION = "ai_interpretation"


class SourceAttributionItem(BaseModel):
    """Traceable source reference with provider, URL, publication, and retrieval timestamps."""

    source_id: str
    module_id: str
    title: str
    provider_or_organization: str
    source_type: str = "market_data"
    url: Optional[str] = None
    source_quality: str = "provided_url_unvalidated"
    published_at: Optional[str] = None
    retrieved_at: Optional[str] = None


class FactualRecordItem(BaseModel):
    """Directly observed fact without analytical transformation."""

    label: str
    value: Any
    unit: Optional[str] = None
    module_id: str
    source_provider: Optional[str] = None
    observed_at: Optional[str] = None
    evidence_category: EvidenceCategory = EvidenceCategory.FACTUAL_DATA


class FactualDataSection(BaseModel):
    """Section A: Directly observed company, market, financial, and verified news/filing facts."""

    evidence_category: EvidenceCategory = EvidenceCategory.FACTUAL_DATA
    company_profile: Dict[str, Any] = Field(default_factory=dict)
    market_telemetry: Dict[str, Any] = Field(default_factory=dict)
    fundamental_facts: List[FactualRecordItem] = Field(default_factory=list)
    verified_news_and_developments: List[Dict[str, Any]] = Field(default_factory=list)
    raw_observations: List[FactualRecordItem] = Field(default_factory=list)


class CalculatedMetricItem(BaseModel):
    """Deterministic quantitative metric computed by Modules 1–6."""

    name: str
    value: Any
    unit: Optional[str] = None
    module_id: str
    status: str = "available"
    notes: Optional[str] = None
    evidence_category: EvidenceCategory = EvidenceCategory.CALCULATED_METRIC


class CalculatedMetricsSection(BaseModel):
    """Section B: Calculated quantitative metrics across all analytical engines."""

    evidence_category: EvidenceCategory = EvidenceCategory.CALCULATED_METRIC
    dataset_quality: List[CalculatedMetricItem] = Field(default_factory=list)
    fundamental_metrics: List[CalculatedMetricItem] = Field(default_factory=list)
    technical_metrics: List[CalculatedMetricItem] = Field(default_factory=list)
    risk_metrics: List[CalculatedMetricItem] = Field(default_factory=list)
    stress_scenarios: List[CalculatedMetricItem] = Field(default_factory=list)


class AIInterpretationItem(BaseModel):
    """Single synthesized interpretation, sentiment classification, or forecast outlook."""

    topic: str
    module_id: str
    classification_or_tier: Optional[str] = None
    interpretation: str
    is_forecast: bool = False
    limitations: List[str] = Field(default_factory=list)
    evidence_category: EvidenceCategory = EvidenceCategory.AI_INTERPRETATION


class AIInterpretationsSection(BaseModel):
    """Section C: AI-generated & rule-synthesized narratives strictly separated from raw facts."""

    evidence_category: EvidenceCategory = EvidenceCategory.AI_INTERPRETATION
    executive_summary: str
    fundamental_narrative: Optional[str] = None
    technical_and_ml_outlook: Optional[str] = None
    news_sentiment_interpretation: Optional[str] = None
    risk_interpretation: Optional[str] = None
    final_conclusion: str
    items: List[AIInterpretationItem] = Field(default_factory=list)


class StructuredResearchReport(BaseModel):
    """Complete Module 8 structured report combining Modules 1–7 outputs."""

    report_version: str = "1.5"
    task_id: Optional[int] = None
    user_id: int
    ticker: str
    company_name: str
    market: str
    period: str
    research_intent: ResearchIntent
    report_status: ReportLifecycleStatus
    generated_at: str = Field(default_factory=_now_iso)

    factual_data: FactualDataSection
    calculated_metrics: CalculatedMetricsSection
    ai_interpretations: AIInterpretationsSection

    chart_data: Dict[str, Any] = Field(default_factory=dict)
    supporting_sources: List[SourceAttributionItem] = Field(default_factory=list)
    conflicts: List[ResearchConflict] = Field(default_factory=list)
    missing_information: List[MissingInformation] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    data_limitations: List[str] = Field(default_factory=list)
    agent_statuses: List[AgentTaskStatus] = Field(default_factory=list)
    research_plan: Optional[ResearchPlan] = None


class RefreshMissingAnalysesResponse(BaseModel):
    """Result of controlled recovery for incomplete historical research records."""

    task_id: int
    reused_agents: List[str] = Field(default_factory=list)
    refreshed_agents: List[str] = Field(default_factory=list)
    still_unavailable_agents: List[str] = Field(default_factory=list)
    report: StructuredResearchReport
