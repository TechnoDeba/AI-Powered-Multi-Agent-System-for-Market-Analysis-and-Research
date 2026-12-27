"""
Module 8: AI-Powered Research Report Generation — Step 2 Persistence & Retrieval Service.

Loads persisted Module 7 Supervisor results from ResearchTask/ResearchReport,
generates the three-tier StructuredResearchReport via Step 1 formatter without
rerunning Modules 1–7, caches it under report_content["module8_report"], and
enforces strict user ownership isolation.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Tuple

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agents.research_report.formatter import (
    build_structured_report,
    render_report_markdown,
)
from app.agents.research_report.schemas import (
    RefreshMissingAnalysesResponse,
    StructuredResearchReport,
)
from app.agents.supervisor.integrations import build_live_agent_handlers
from app.agents.supervisor.orchestrator import SupervisorAgent
from app.agents.supervisor.planner import AGENT_CATALOG
from app.agents.supervisor.schemas import (
    AgentExecutionStatus,
    AgentOutput,
    AgentTaskStatus,
    MissingInformation,
    ReportLifecycleStatus,
    ResearchConflict,
    ResearchIntent,
    SupervisorResearchResponse,
)
from app.agents.supervisor.service import SUPERVISOR_AGENT_TYPE
from app.models.research_task import ResearchReport, ResearchTask

logger = logging.getLogger("uvicorn.error")

_IN_PROGRESS_TASK_STATUSES = {"Pending", "Processing"}
_IN_PROGRESS_REPORT_STATUSES = {
    ReportLifecycleStatus.PENDING.value,
    ReportLifecycleStatus.RUNNING.value,
}


def get_or_build_structured_report(
    db: Session,
    *,
    task_id: int,
    user_id: int,
) -> StructuredResearchReport:
    """
    Retrieves a user-owned ResearchTask/ResearchReport, returns the cached
    `module8_report` if already persisted, or builds and caches it from the
    persisted Supervisor payload without rerunning Modules 1–7.
    """
    task = db.query(ResearchTask).filter(ResearchTask.task_id == task_id).first()
    if not task or task.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )

    if task.status in _IN_PROGRESS_TASK_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Research report is not ready yet (task status: {task.status}).",
        )

    report = db.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
    if not report:
        if task.status == "Failed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Research task failed before a report could be generated.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research report is not ready yet.",
        )

    content = report.report_content
    if not isinstance(content, dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Structured research report is not available for this task.",
        )

    # Return cached Module 8 report without unnecessary DB writes when valid & current version
    cached_module8 = content.get("module8_report")
    if isinstance(cached_module8, dict) and cached_module8.get("report_version") == "1.5":
        try:
            return StructuredResearchReport.model_validate(cached_module8)
        except ValidationError:
            logger.warning(
                "Cached module8_report for task #%s failed validation; regenerating from persisted output.",
                task_id,
            )

    if content.get("agent_type") == SUPERVISOR_AGENT_TYPE:
        sup_payload = content.get("supervisor")
        if not isinstance(sup_payload, dict):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Persisted supervisor report payload is not ready.",
            )

        if sup_payload.get("report_status") in _IN_PROGRESS_REPORT_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Research report is still in progress.",
            )
        supervisor_resp = SupervisorResearchResponse.model_validate(sup_payload)
    else:
        # Support completed Research Archive tasks created via Module 1–3 workflow
        # without rerunning any agents or inventing missing Technical/News/Risk outputs.
        ov = report.overview_data if isinstance(report.overview_data, dict) else {}
        hist = report.history_data if isinstance(report.history_data, dict) else {}
        fund_data = content.get("fundamental_analysis") if isinstance(content.get("fundamental_analysis"), dict) else None
        val = hist.get("validation") or {}
        candles_count = len(hist.get("candles") or []) if isinstance(hist.get("candles"), list) else hist.get("count")

        md_ts = ov.get("retrieved_at") or hist.get("retrieved_at")
        fund_ts = (fund_data or {}).get("retrieval_timestamp")
        agent_outputs: Dict[str, AgentOutput] = {
            "market_data": AgentOutput(
                agent_id="market_data",
                status=AgentExecutionStatus.COMPLETED,
                summary=report.summary or f"Persisted market telemetry for {task.ticker}.",
                data={
                    "ticker": task.ticker,
                    "period": task.requested_period,
                    "data_source": ov.get("data_source") or hist.get("data_source") or "yfinance",
                    "candles_count": candles_count,
                    "validation_status": "PASSED" if val.get("is_chronological", True) else "WARNING",
                    "data_quality_score": 100.0 if val.get("cleaned_records") else None,
                    "executive_summary": report.summary or "",
                },
                **({"retrieved_at": str(md_ts)} if md_ts else {}),
            ),
            "fundamental": AgentOutput(
                agent_id="fundamental",
                status=AgentExecutionStatus.COMPLETED if fund_data else AgentExecutionStatus.UNAVAILABLE,
                summary=(fund_data or {}).get("executive_summary") or "Fundamental analysis unavailable in this archive record.",
                data=fund_data,
                **({"retrieved_at": str(fund_ts)} if fund_ts else {}),
            ),
        }
        statuses = [
            AgentTaskStatus(agent_id="market_data", module_name="M1/2 Market Data", status=AgentExecutionStatus.COMPLETED, is_available=True),
            AgentTaskStatus(
                agent_id="fundamental",
                module_name="M3 Fundamental",
                status=AgentExecutionStatus.COMPLETED if fund_data else AgentExecutionStatus.UNAVAILABLE,
                is_available=bool(fund_data),
            ),
            AgentTaskStatus(agent_id="technical_ml", module_name="M4 Technical & ML", status=AgentExecutionStatus.UNAVAILABLE, is_available=False),
            AgentTaskStatus(agent_id="news_sentiment", module_name="M5 News & Sentiment", status=AgentExecutionStatus.UNAVAILABLE, is_available=False),
            AgentTaskStatus(agent_id="risk", module_name="M6 Risk", status=AgentExecutionStatus.UNAVAILABLE, is_available=False),
        ]
        missing = [
            MissingInformation(
                agent_id=aid,
                section=label,
                status=AgentExecutionStatus.UNAVAILABLE,
                reason="This archived task was executed with Module 1–3 only; run Supervisor Agent for full multi-agent coverage.",
            )
            for aid, label in (
                ("technical_ml", "Technical Analysis & ML Forecast"),
                ("news_sentiment", "News & Sentiment Analysis"),
                ("risk", "Quantitative Risk Assessment"),
            )
        ]
        if not fund_data:
            missing.insert(
                0,
                MissingInformation(
                    agent_id="fundamental",
                    section="Fundamental Analysis",
                    status=AgentExecutionStatus.UNAVAILABLE,
                    reason="Fundamental analysis payload was not persisted for this archive record.",
                ),
            )
        supervisor_resp = SupervisorResearchResponse(
            task_id=task.task_id,
            user_id=task.user_id,
            ticker=task.ticker,
            company_name=task.company_name or task.ticker,
            market=task.market,
            period=task.requested_period,
            research_intent=ResearchIntent.COMPREHENSIVE,
            report_status=ReportLifecycleStatus.COMPLETED_WITH_GAPS,
            agent_statuses=statuses,
            agent_outputs=agent_outputs,
            missing_information=missing,
            warnings=["Archive record executed via standard research workflow; Modules 4–6 were not executed."],
            final_report={"research_limitations": [report.limitations] if report.limitations else []},
        )
    structured = build_structured_report(
        supervisor_output=supervisor_resp,
        overview_data=report.overview_data if isinstance(report.overview_data, dict) else None,
        history_data=report.history_data if isinstance(report.history_data, dict) else None,
    )

    # Cache inside existing report_content JSON while preserving 'supervisor' and other keys
    updated_content: Dict[str, Any] = dict(content)
    updated_content["module8_report"] = structured.model_dump(mode="json")
    report.report_content = updated_content
    db.add(report)
    db.commit()
    db.refresh(report)

    return structured


def get_structured_report_markdown(
    db: Session,
    *,
    task_id: int,
    user_id: int,
) -> Tuple[StructuredResearchReport, str]:
    """
    Loads or builds the structured report for `task_id` and renders Markdown.
    """
    structured = get_or_build_structured_report(db, task_id=task_id, user_id=user_id)
    markdown_text = render_report_markdown(structured)
    return structured, markdown_text


_CANONICAL_PIPELINE_AGENTS = (
    "market_data",
    "fundamental",
    "technical_ml",
    "news_sentiment",
    "risk",
)


def refresh_missing_analyses(
    db: Session,
    *,
    task_id: int,
    user_id: int,
) -> RefreshMissingAnalysesResponse:
    """
    Controlled recovery for incomplete historical research records:
    1. Identifies which Modules 1–6 already have valid persisted outputs.
    2. Executes ONLY missing or failed agents (reusing all already-successful outputs).
    3. Merges outputs, detects conflicts, persists updated Supervisor & Module 8 payloads.
    """
    task = db.query(ResearchTask).filter(ResearchTask.task_id == task_id).first()
    if not task or task.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )

    if task.status in _IN_PROGRESS_TASK_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot refresh analyses while task is in status '{task.status}'.",
        )

    report = db.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
    content = dict(report.report_content) if (report and isinstance(report.report_content, dict)) else {}

    ov_data = dict(report.overview_data) if (report and isinstance(report.overview_data, dict)) else {}
    hist_data = dict(report.history_data) if (report and isinstance(report.history_data, dict)) else {}
    candles = hist_data.get("candles") if isinstance(hist_data.get("candles"), list) else []

    existing_sup = (
        content.get("supervisor")
        if content.get("agent_type") == SUPERVISOR_AGENT_TYPE and isinstance(content.get("supervisor"), dict)
        else None
    )

    reused_outputs: Dict[str, AgentOutput] = {}
    reused_agents: List[str] = []
    warnings: List[str] = []

    if existing_sup:
        warnings.extend(existing_sup.get("warnings") or [])
        raw_outs = existing_sup.get("agent_outputs") or {}
        for aid in _CANONICAL_PIPELINE_AGENTS:
            ao = raw_outs.get(aid)
            if (
                isinstance(ao, dict)
                and ao.get("status") == AgentExecutionStatus.COMPLETED.value
                and isinstance(ao.get("data"), dict)
            ):
                if aid == "market_data" and len(candles) < 30:
                    continue
                reused_outputs[aid] = AgentOutput.model_validate(ao)
                reused_agents.append(aid)
    else:
        # Legacy archive / validation_report record inspection
        if len(candles) >= 30 and ov_data:
            val = hist_data.get("validation") or {}
            ov_ts = ov_data.get("retrieved_at") or hist_data.get("retrieved_at")
            reused_outputs["market_data"] = AgentOutput(
                agent_id="market_data",
                status=AgentExecutionStatus.COMPLETED,
                summary=(report.summary if report else None) or f"Persisted market telemetry for {task.ticker}.",
                data={
                    "ticker": task.ticker,
                    "period": task.requested_period,
                    "data_source": ov_data.get("data_source") or hist_data.get("data_source") or "yfinance",
                    "candles_count": len(candles),
                    "validation_status": "PASSED" if val.get("is_chronological", True) else "WARNING",
                    "data_quality_score": 100.0 if val.get("cleaned_records") else None,
                    "executive_summary": (report.summary if report else None) or "",
                },
                **({"retrieved_at": str(ov_ts)} if ov_ts else {}),
            )
            reused_agents.append("market_data")

        fund_dict = content.get("fundamental_analysis")
        if isinstance(fund_dict, dict) and fund_dict.get("executive_summary"):
            fund_ts = fund_dict.get("retrieval_timestamp")
            reused_outputs["fundamental"] = AgentOutput(
                agent_id="fundamental",
                status=AgentExecutionStatus.COMPLETED,
                summary=fund_dict.get("executive_summary"),
                data=fund_dict,
                **({"retrieved_at": str(fund_ts)} if fund_ts else {}),
            )
            reused_agents.append("fundamental")

    missing_agents = [aid for aid in _CANONICAL_PIPELINE_AGENTS if aid not in reused_outputs]
    if not missing_agents:
        structured = get_or_build_structured_report(db, task_id=task_id, user_id=user_id)
        return RefreshMissingAnalysesResponse(
            task_id=task_id,
            reused_agents=reused_agents,
            refreshed_agents=[],
            still_unavailable_agents=[],
            report=structured,
        )

    handlers = build_live_agent_handlers()
    state: Dict[str, Any] = {
        "task_id": task.task_id,
        "user_id": user_id,
        "ticker": task.ticker,
        "company_name": task.company_name or task.ticker,
        "market": task.market,
        "period": task.requested_period,
        "shared_overview": ov_data if ov_data else None,
        "shared_history": hist_data if len(candles) >= 30 else None,
        "shared_financials": content.get("financial_statements") if isinstance(content.get("financial_statements"), dict) else None,
    }

    refreshed_agents: List[str] = []
    still_unavailable: List[str] = []

    def _run_handler(aid: str) -> Tuple[str, AgentOutput, Dict[str, Any]]:
        try:
            raw_res = handlers[aid](state)
            st_val = raw_res.get("status", AgentExecutionStatus.FAILED.value)
            try:
                st_enum = AgentExecutionStatus(st_val)
            except ValueError:
                st_enum = AgentExecutionStatus.FAILED
            out = AgentOutput(
                agent_id=aid,
                status=st_enum,
                summary=raw_res.get("summary") or "",
                data=raw_res.get("data"),
                warnings=list(raw_res.get("warnings") or []),
                error_message=raw_res.get("error_message"),
            )
            return aid, out, raw_res
        except Exception as exc:
            logger.warning("Recovery handler '%s' failed for task #%s (%s): %s", aid, task_id, task.ticker, exc)
            out = AgentOutput(
                agent_id=aid,
                status=AgentExecutionStatus.UNAVAILABLE,
                summary=f"Recovery unavailable: {exc}",
                data=None,
                error_message=str(exc),
            )
            return aid, out, {}

    merged_outputs: Dict[str, AgentOutput] = dict(reused_outputs)

    # Run market_data first ONLY if missing or insufficient candles
    if "market_data" in missing_agents:
        _, md_out, md_raw = _run_handler("market_data")
        merged_outputs["market_data"] = md_out
        if md_raw.get("shared_overview"):
            state["shared_overview"] = md_raw["shared_overview"]
            ov_data = md_raw["shared_overview"]
        if md_raw.get("shared_history"):
            state["shared_history"] = md_raw["shared_history"]
            hist_data = md_raw["shared_history"]
        if md_raw.get("shared_financials"):
            state["shared_financials"] = md_raw["shared_financials"]
        if md_raw.get("company_name"):
            task.company_name = md_raw["company_name"]
        if md_out.status == AgentExecutionStatus.COMPLETED and isinstance(md_out.data, dict):
            refreshed_agents.append("market_data")
        else:
            still_unavailable.append("market_data")

    remaining = [aid for aid in missing_agents if aid != "market_data"]
    if remaining:
        with ThreadPoolExecutor(max_workers=len(remaining)) as pool:
            for aid, out, _ in pool.map(_run_handler, remaining):
                merged_outputs[aid] = out
                warnings.extend(out.warnings or [])
                if out.status == AgentExecutionStatus.COMPLETED and isinstance(out.data, dict):
                    refreshed_agents.append(aid)
                else:
                    still_unavailable.append(aid)

    agent_statuses: List[AgentTaskStatus] = []
    missing_info: List[MissingInformation] = []
    for aid in _CANONICAL_PIPELINE_AGENTS:
        out = merged_outputs.get(aid)
        mod_name = AGENT_CATALOG.get(aid, (aid,))[0]
        if out and out.status == AgentExecutionStatus.COMPLETED and isinstance(out.data, dict):
            agent_statuses.append(
                AgentTaskStatus(
                    agent_id=aid,
                    module_name=mod_name,
                    status=AgentExecutionStatus.COMPLETED,
                    is_available=True,
                )
            )
        else:
            st = out.status if out else AgentExecutionStatus.UNAVAILABLE
            reason = (out.error_message or out.summary) if out else "Module output unavailable."
            agent_statuses.append(
                AgentTaskStatus(
                    agent_id=aid,
                    module_name=mod_name,
                    status=st,
                    error_message=reason,
                    is_available=False,
                )
            )
            missing_info.append(
                MissingInformation(
                    agent_id=aid,
                    section=mod_name,
                    status=st,
                    reason=reason,
                )
            )

    conflicts_raw = (
        SupervisorAgent()
        .detect_conflicts({"agent_outputs": {k: v.model_dump(mode="json") for k, v in merged_outputs.items()}})
        .get("conflicts")
        or []
    )
    conflicts = [ResearchConflict.model_validate(c) for c in conflicts_raw]

    completed_count = sum(1 for a in agent_statuses if a.status == AgentExecutionStatus.COMPLETED)
    if completed_count == len(_CANONICAL_PIPELINE_AGENTS):
        rep_status = ReportLifecycleStatus.COMPLETED
    elif completed_count > 0:
        rep_status = ReportLifecycleStatus.COMPLETED_WITH_GAPS
    else:
        rep_status = ReportLifecycleStatus.FAILED

    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat().replace("+00:00", "Z")
    supervisor_resp = SupervisorResearchResponse(
        task_id=task.task_id,
        user_id=user_id,
        ticker=task.ticker,
        company_name=task.company_name or ov_data.get("company_name") or task.ticker,
        market=task.market,
        period=task.requested_period,
        research_intent=ResearchIntent.COMPREHENSIVE,
        report_status=rep_status,
        agent_statuses=agent_statuses,
        agent_outputs=merged_outputs,
        conflicts=conflicts,
        missing_information=missing_info,
        warnings=list(dict.fromkeys(w for w in warnings if w)),
        final_report={
            "research_limitations": [
                "Missing or statistically insufficient modules are disclosed explicitly without fabrication."
            ]
        },
        generated_at=now_iso,
    )

    structured = build_structured_report(
        supervisor_output=supervisor_resp,
        overview_data=ov_data if ov_data else None,
        history_data=hist_data if hist_data else None,
    )

    task.status = "Completed" if completed_count > 0 else "Failed"
    task.completed_at = now_dt

    updated_content = dict(content)
    updated_content["agent_type"] = SUPERVISOR_AGENT_TYPE
    updated_content["supervisor"] = supervisor_resp.model_dump(mode="json")
    updated_content["module8_report"] = structured.model_dump(mode="json")

    if report is None:
        report = ResearchReport(
            task_id=task.task_id,
            report_content=updated_content,
            overview_data=ov_data or {"ticker": task.ticker, "company_name": task.company_name},
            history_data=hist_data or {"ticker": task.ticker, "candles": []},
            summary=f"Refreshed multi-agent report for {task.ticker}.",
            limitations="Missing modules disclosed explicitly without fabrication.",
        )
        db.add(report)
    else:
        report.report_content = updated_content
        if ov_data:
            report.overview_data = ov_data
        if hist_data:
            report.history_data = hist_data
        db.add(report)

    db.commit()
    db.refresh(task)
    db.refresh(report)

    return RefreshMissingAnalysesResponse(
        task_id=task.task_id,
        reused_agents=reused_agents,
        refreshed_agents=refreshed_agents,
        still_unavailable_agents=still_unavailable,
        report=structured,
    )
