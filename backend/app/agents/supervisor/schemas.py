"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 2 Schemas.

Defines Pydantic v2 request/response models, execution-status enums,
validation records, conflict representations, and progress/report contracts.
"""

from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

VALID_SUPERVISOR_PERIODS = ("1mo", "3mo", "6mo", "1y", "2y", "5y", "max")
VALID_SUPERVISOR_MARKETS = ("NSE", "BSE", "NASDAQ", "NYSE")
SUPPORTED_AGENT_IDS = (
    "market_data",
    "fundamental",
    "technical_ml",
    "news_sentiment",
    "risk",
)
TICKER_PATTERN = re.compile(r"^[A-Z0-9]{1,10}(\.[A-Z]{1,4}|-[A-Z]{1,2})?$")
DEFAULT_MAX_RETRIES = 2
MAX_ALLOWED_RETRIES = 5


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class AgentExecutionStatus(str, Enum):
    """Canonical lifecycle states for an individual supervised agent node."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    RETRYING = "retrying"
    FAILED = "failed"
    UNAVAILABLE = "unavailable"
    SKIPPED = "skipped"


class ReportLifecycleStatus(str, Enum):
    """Overall status of the Supervisor orchestration and synthesized report."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_GAPS = "completed_with_gaps"
    FAILED = "failed"


class ResearchIntent(str, Enum):
    """Supported high-level research focus modes for planning."""

    COMPREHENSIVE = "comprehensive"
    FUNDAMENTAL = "fundamental"
    TECHNICAL = "technical"
    SENTIMENT = "sentiment"
    RISK = "risk"
    CUSTOM = "custom"


class ConflictSeverity(str, Enum):
    """Severity classification for cross-module or intra-module conflicts."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class SupervisorPlaceholder(BaseModel):
    """Legacy placeholder preserved for backward import compatibility during Step 2."""

    task_id: Optional[str] = None
    status: str = "planned"
    message: str = "Supervisor Agent is scheduled for Module 7 implementation."


class SupervisorResearchRequest(BaseModel):
    """Validated user request to initiate a supervised multi-agent research run."""

    model_config = ConfigDict(str_strip_whitespace=True)

    ticker: str = Field(..., min_length=1, max_length=20, description="Target equity ticker (e.g. AAPL, INFY.NS)")
    raw_query: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Optional natural-language research prompt or question",
    )
    market: Optional[str] = Field(
        default=None,
        description="Optional exchange market override (NSE, BSE, NASDAQ, NYSE)",
    )
    period: str = Field(
        default="1y",
        description="Historical lookback period: 1mo, 3mo, 6mo, 1y, 2y, 5y, max",
    )
    research_intent: ResearchIntent = Field(
        default=ResearchIntent.COMPREHENSIVE,
        description="Desired research focus",
    )
    selected_agents: Optional[List[str]] = Field(
        default=None,
        description="Optional explicit subset of specialized agents to invoke",
    )
    max_retries: int = Field(
        default=DEFAULT_MAX_RETRIES,
        ge=0,
        le=MAX_ALLOWED_RETRIES,
        description="Maximum bounded retry attempts per failed transient agent step",
    )
    confidence: int = Field(
        default=95,
        description="VaR/CVaR confidence level for Module 6 Risk Analysis (95 or 99)",
    )
    benchmark: Optional[str] = Field(
        default=None,
        max_length=20,
        description="Optional benchmark override for Risk Analysis (e.g. ^NSEI, ^GSPC)",
    )
    risk_free_rate: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=0.25,
        description="Optional annualized risk-free rate decimal (0.0 to 0.25)",
    )

    @field_validator("ticker")
    @classmethod
    def validate_ticker(cls, v: str) -> str:
        clean = (v or "").strip().upper()
        if not clean or not TICKER_PATTERN.match(clean):
            raise ValueError(
                f"Invalid stock ticker symbol '{v}'. Expected formats: 'AAPL', 'INFY.NS', 'TCS.BO'."
            )
        return clean

    @field_validator("period")
    @classmethod
    def validate_period(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        if clean not in VALID_SUPERVISOR_PERIODS:
            raise ValueError(
                f"Invalid historical period '{v}'. Supported: {', '.join(VALID_SUPERVISOR_PERIODS)}."
            )
        return clean

    @field_validator("market")
    @classmethod
    def validate_market(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        clean = v.strip().upper()
        if clean not in VALID_SUPERVISOR_MARKETS:
            raise ValueError(
                f"Unsupported market '{v}'. Supported: {', '.join(VALID_SUPERVISOR_MARKETS)}."
            )
        return clean

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, v: int) -> int:
        if v not in (95, 99):
            raise ValueError(f"Invalid confidence level '{v}'. Supported values: 95 or 99.")
        return v

    @field_validator("selected_agents")
    @classmethod
    def validate_selected_agents(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        if len(v) == 0:
            raise ValueError("selected_agents cannot be an empty list when explicitly provided.")
        cleaned: List[str] = []
        for agent_id in v:
            norm = (agent_id or "").strip().lower()
            if norm not in SUPPORTED_AGENT_IDS:
                raise ValueError(
                    f"Unsupported agent '{agent_id}'. Supported: {', '.join(SUPPORTED_AGENT_IDS)}."
                )
            if norm not in cleaned:
                cleaned.append(norm)
        return cleaned

    @model_validator(mode="after")
    def sync_custom_intent(self) -> "SupervisorResearchRequest":
        if self.selected_agents and self.research_intent == ResearchIntent.COMPREHENSIVE:
            if set(self.selected_agents) != set(SUPPORTED_AGENT_IDS):
                self.research_intent = ResearchIntent.CUSTOM
        return self


class ResearchPlanStep(BaseModel):
    """Single planned orchestration step assigned to a specialized module."""

    step_order: int = Field(..., ge=1)
    agent_id: str
    module_name: str
    objective: str
    depends_on: List[str] = Field(default_factory=list)
    required: bool = True


class ResearchPlan(BaseModel):
    """Ordered, deterministic multi-agent execution plan."""

    ticker: str
    period: str
    research_intent: ResearchIntent
    selected_agents: List[str] = Field(default_factory=list)
    steps: List[ResearchPlanStep] = Field(default_factory=list)
    max_retries: int = Field(default=DEFAULT_MAX_RETRIES, ge=0, le=MAX_ALLOWED_RETRIES)
    created_at: str = Field(default_factory=_now_iso)


class AgentTaskStatus(BaseModel):
    """Execution status, retry counter, and diagnostics for a single agent."""

    agent_id: str
    module_name: str
    status: AgentExecutionStatus = AgentExecutionStatus.PENDING
    retry_count: int = Field(default=0, ge=0)
    max_retries: int = Field(default=DEFAULT_MAX_RETRIES, ge=0)
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error_message: Optional[str] = None
    is_available: bool = False


class AgentOutput(BaseModel):
    """Validated structured wrapper around an individual agent's output."""

    agent_id: str
    status: AgentExecutionStatus
    schema_valid: bool = True
    summary: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    warnings: List[str] = Field(default_factory=list)
    retrieved_at: str = Field(default_factory=_now_iso)


class ValidationIssue(BaseModel):
    """Structured schema or completeness validation error produced during supervision."""

    agent_id: str
    field: Optional[str] = None
    code: str = "validation_error"
    message: str
    recoverable: bool = False
    detected_at: str = Field(default_factory=_now_iso)


class ResearchConflict(BaseModel):
    """Cross-module or intra-module analytical conflict surfaced by the Supervisor."""

    conflict_id: str
    title: str
    severity: ConflictSeverity = ConflictSeverity.MODERATE
    agents_involved: List[str] = Field(default_factory=list)
    signal_a: str
    signal_b: str
    explanation: str


class MissingInformation(BaseModel):
    """Explicit disclosure of missing, failed, or statistically unavailable analysis."""

    agent_id: str
    section: str
    status: AgentExecutionStatus = AgentExecutionStatus.UNAVAILABLE
    reason: str
    impact_on_report: str = "Section omitted from quantitative synthesis; no placeholder values generated."


class SupervisorProgressResponse(BaseModel):
    """Lightweight status snapshot for polling active orchestration tasks."""

    task_id: Optional[int] = None
    ticker: str
    report_status: ReportLifecycleStatus
    current_step: Optional[str] = None
    completed_agents: int = Field(default=0, ge=0)
    total_agents: int = Field(default=0, ge=0)
    progress_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    agent_statuses: List[AgentTaskStatus] = Field(default_factory=list)
    updated_at: str = Field(default_factory=_now_iso)


class SupervisorResearchResponse(BaseModel):
    """Complete Supervisor orchestration result and consolidated multi-agent report."""

    task_id: Optional[int] = None
    user_id: int
    ticker: str
    company_name: Optional[str] = None
    market: str
    period: str
    raw_query: Optional[str] = None
    research_intent: ResearchIntent
    research_plan: Optional[ResearchPlan] = None
    report_status: ReportLifecycleStatus
    agent_statuses: List[AgentTaskStatus] = Field(default_factory=list)
    agent_outputs: Dict[str, AgentOutput] = Field(default_factory=dict)
    validation_errors: List[ValidationIssue] = Field(default_factory=list)
    conflicts: List[ResearchConflict] = Field(default_factory=list)
    missing_information: List[MissingInformation] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    final_report: Optional[Dict[str, Any]] = None
    generated_at: str = Field(default_factory=_now_iso)
