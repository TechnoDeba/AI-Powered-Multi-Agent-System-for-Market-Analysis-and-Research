"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 5 Persistence & Execution Service.

Coordinates synchronous LangGraph Supervisor execution with existing PostgreSQL
ResearchTask and ResearchReport models, enforcing strict user ownership isolation.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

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
    ResearchPlan,
    ResearchPlanStep,
    SupervisorProgressResponse,
    SupervisorResearchRequest,
    SupervisorResearchResponse,
    ValidationIssue,
)
from app.models.research_task import ResearchReport, ResearchTask
from app.models.user import User
from app.services.research_service import determine_market_from_ticker

logger = logging.getLogger("uvicorn.error")

SUPERVISOR_AGENT_TYPE = "supervisor"
_default_supervisor_agent = SupervisorAgent()


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_utc().isoformat().replace("+00:00", "Z")


def _build_response_from_state(
    *,
    task_id: int,
    user_id: int,
    request: SupervisorResearchRequest,
    market: str,
    final_state: Dict[str, Any],
) -> SupervisorResearchResponse:
    selected = list(final_state.get("selected_agents") or [])
    statuses_map = dict(final_state.get("agent_status") or {})
    retries_map = dict(final_state.get("retry_counts") or {})
    val_errors_map = dict(final_state.get("validation_errors") or {})
    max_retries = int(final_state.get("max_retries", request.max_retries))

    agent_statuses: List[AgentTaskStatus] = []
    for aid in selected:
        st_val = statuses_map.get(aid, AgentExecutionStatus.PENDING.value)
        try:
            st_enum = AgentExecutionStatus(st_val)
        except ValueError:
            st_enum = AgentExecutionStatus.FAILED
        errs = val_errors_map.get(aid, [])
        err_msg = errs[-1].get("message") if errs else None
        agent_statuses.append(
            AgentTaskStatus(
                agent_id=aid,
                module_name=AGENT_CATALOG.get(aid, (aid,))[0],
                status=st_enum,
                retry_count=int(retries_map.get(aid, 0)),
                max_retries=max_retries,
                error_message=err_msg,
                is_available=(st_enum == AgentExecutionStatus.COMPLETED),
            )
        )

    raw_outputs = dict(final_state.get("agent_outputs") or {})
    agent_outputs: Dict[str, AgentOutput] = {}
    for aid, out_dict in raw_outputs.items():
        if isinstance(out_dict, dict):
            agent_outputs[aid] = AgentOutput.model_validate(out_dict)

    validation_issues: List[ValidationIssue] = []
    for aid, err_list in val_errors_map.items():
        for err in err_list or []:
            validation_issues.append(
                ValidationIssue(
                    agent_id=err.get("agent_id", aid),
                    field=err.get("field"),
                    code=err.get("code", "validation_error"),
                    message=err.get("message", "Validation error"),
                    recoverable=bool(err.get("recoverable", False)),
                )
            )

    conflicts = [ResearchConflict.model_validate(c) for c in (final_state.get("conflicts") or [])]
    missing_info = [MissingInformation.model_validate(m) for m in (final_state.get("missing_information") or [])]

    raw_plan = final_state.get("research_plan") or []
    plan_obj: Optional[ResearchPlan] = None
    if raw_plan:
        plan_obj = ResearchPlan(
            ticker=final_state.get("ticker", request.ticker),
            period=final_state.get("period", request.period),
            research_intent=ResearchIntent(final_state.get("research_intent", request.research_intent.value)),
            selected_agents=selected,
            steps=[ResearchPlanStep.model_validate(s) for s in raw_plan],
            max_retries=max_retries,
        )

    rep_status_raw = final_state.get("report_status", ReportLifecycleStatus.FAILED.value)
    try:
        rep_status = ReportLifecycleStatus(rep_status_raw)
    except ValueError:
        rep_status = ReportLifecycleStatus.FAILED

    return SupervisorResearchResponse(
        task_id=task_id,
        user_id=user_id,
        ticker=final_state.get("ticker", request.ticker),
        company_name=final_state.get("company_name") or final_state.get("ticker", request.ticker),
        market=final_state.get("market", market),
        period=final_state.get("period", request.period),
        raw_query=request.raw_query,
        research_intent=ResearchIntent(final_state.get("research_intent", request.research_intent.value)),
        research_plan=plan_obj,
        report_status=rep_status,
        agent_statuses=agent_statuses,
        agent_outputs=agent_outputs,
        validation_errors=validation_issues,
        conflicts=conflicts,
        missing_information=missing_info,
        warnings=list(final_state.get("warnings") or []),
        final_report=final_state.get("final_report"),
        generated_at=_now_iso(),
    )


def _response_to_progress(resp: SupervisorResearchResponse) -> SupervisorProgressResponse:
    total = len(resp.agent_statuses)
    completed = sum(1 for a in resp.agent_statuses if a.status == AgentExecutionStatus.COMPLETED)
    terminal = sum(
        1
        for a in resp.agent_statuses
        if a.status
        in {
            AgentExecutionStatus.COMPLETED,
            AgentExecutionStatus.FAILED,
            AgentExecutionStatus.UNAVAILABLE,
            AgentExecutionStatus.SKIPPED,
        }
    )
    pct = round((terminal / total) * 100.0, 1) if total > 0 else (100.0 if resp.report_status == ReportLifecycleStatus.FAILED else 0.0)
    active = next(
        (a.agent_id for a in resp.agent_statuses if a.status in {AgentExecutionStatus.RUNNING, AgentExecutionStatus.RETRYING}),
        None,
    )
    return SupervisorProgressResponse(
        task_id=resp.task_id,
        ticker=resp.ticker,
        report_status=resp.report_status,
        current_step=active,
        completed_agents=completed,
        total_agents=total,
        progress_pct=pct,
        agent_statuses=resp.agent_statuses,
        updated_at=resp.generated_at,
    )


def execute_supervisor_research(
    *,
    db: Session,
    user: User,
    request: SupervisorResearchRequest,
    agent: Optional[SupervisorAgent] = None,
) -> SupervisorResearchResponse:
    """
    Creates a ResearchTask, executes the LangGraph SupervisorAgent synchronously,
    and persists the full structured result into ResearchReport.
    """
    market = determine_market_from_ticker(request.ticker, request.market)

    task = ResearchTask(
        user_id=user.user_id,
        ticker=request.ticker,
        company_name=request.ticker,
        market=market,
        requested_period=request.period,
        status="Pending",
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    task.status = "Processing"
    db.commit()
    db.refresh(task)

    supervisor = agent or _default_supervisor_agent
    try:
        final_state = supervisor.run(
            task_id=task.task_id,
            user_id=user.user_id,
            ticker=request.ticker,
            market=market,
            period=request.period,
            raw_query=request.raw_query or "",
            research_intent=request.research_intent,
            selected_agents=request.selected_agents,
            max_retries=request.max_retries,
        )

        resp = _build_response_from_state(
            task_id=task.task_id,
            user_id=user.user_id,
            request=request,
            market=market,
            final_state=final_state,
        )

        is_failed = resp.report_status == ReportLifecycleStatus.FAILED
        task.company_name = resp.company_name or request.ticker
        task.market = resp.market
        task.status = "Failed" if is_failed else "Completed"
        task.completed_at = _now_utc()

        overview_data = final_state.get("shared_overview") or {
            "ticker": resp.ticker,
            "company_name": resp.company_name,
            "market": resp.market,
        }
        history_data = final_state.get("shared_history") or {
            "ticker": resp.ticker,
            "period": resp.period,
            "candles": [],
        }

        summary_text = (
            f"Supervisor {resp.report_status.value} for {resp.company_name} ({resp.ticker}) "
            f"[{len([a for a in resp.agent_statuses if a.status == AgentExecutionStatus.COMPLETED])}/{len(resp.agent_statuses)} modules]."
        )
        limitations_text = "; ".join(
            (resp.final_report or {}).get("research_limitations")
            or ["Missing or failed modules are marked unavailable without fabrication."]
        )

        report = ResearchReport(
            task_id=task.task_id,
            report_content={
                "agent_type": SUPERVISOR_AGENT_TYPE,
                "supervisor": resp.model_dump(mode="json"),
            },
            overview_data=overview_data,
            history_data=history_data,
            summary=summary_text,
            limitations=limitations_text,
        )
        db.add(report)
        db.commit()
        db.refresh(task)
        db.refresh(report)
        return resp

    except HTTPException:
        task.status = "Failed"
        task.completed_at = _now_utc()
        db.commit()
        raise
    except Exception as exc:
        logger.error(f"Supervisor persistence/execution failed for task #{task.task_id}: {exc}", exc_info=True)
        try:
            task.status = "Failed"
            task.completed_at = _now_utc()
            db.commit()
        except Exception:
            db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute or persist supervisor research task.",
        )


def _load_owned_supervisor_report(db: Session, task_id: int, user_id: int) -> SupervisorResearchResponse:
    task = db.query(ResearchTask).filter(ResearchTask.task_id == task_id).first()
    if not task or task.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supervisor research task not found.",
        )

    report = db.query(ResearchReport).filter(ResearchReport.task_id == task_id).first()
    if not report or not isinstance(report.report_content, dict):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supervisor research report not found.",
        )

    if report.report_content.get("agent_type") != SUPERVISOR_AGENT_TYPE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supervisor research task not found.",
        )

    sup_payload = report.report_content.get("supervisor")
    if not sup_payload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supervisor research report payload unavailable.",
        )
    return SupervisorResearchResponse.model_validate(sup_payload)


def list_user_supervisor_tasks(db: Session, user_id: int) -> List[SupervisorProgressResponse]:
    tasks = (
        db.query(ResearchTask)
        .filter(ResearchTask.user_id == user_id)
        .order_by(ResearchTask.created_at.desc(), ResearchTask.task_id.desc())
        .all()
    )
    items: List[SupervisorProgressResponse] = []
    for t in tasks:
        if t.report and isinstance(t.report.report_content, dict):
            if t.report.report_content.get("agent_type") == SUPERVISOR_AGENT_TYPE:
                sup_payload = t.report.report_content.get("supervisor")
                if sup_payload:
                    resp = SupervisorResearchResponse.model_validate(sup_payload)
                    items.append(_response_to_progress(resp))
    return items


def get_user_supervisor_progress(db: Session, task_id: int, user_id: int) -> SupervisorProgressResponse:
    resp = _load_owned_supervisor_report(db, task_id=task_id, user_id=user_id)
    return _response_to_progress(resp)


def get_user_supervisor_report(db: Session, task_id: int, user_id: int) -> SupervisorResearchResponse:
    return _load_owned_supervisor_report(db, task_id=task_id, user_id=user_id)
