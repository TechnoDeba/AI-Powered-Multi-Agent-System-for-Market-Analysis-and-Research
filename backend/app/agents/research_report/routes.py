"""
Module 8: AI-Powered Research Report Generation — Step 2 Authenticated API Routes.
"""

import re

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.agents.research_report.schemas import (
    RefreshMissingAnalysesResponse,
    StructuredResearchReport,
)
from app.agents.research_report.service import (
    get_or_build_structured_report,
    get_structured_report_markdown,
    refresh_missing_analyses,
)
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User

router = APIRouter(
    prefix="/reports",
    tags=["Module 8 - AI-Powered Research Report Generation"],
    dependencies=[Depends(get_current_user)],
)


def _safe_filename_ticker(ticker: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", (ticker or "report").strip())
    return cleaned or "report"


@router.get(
    "/{task_id}",
    response_model=StructuredResearchReport,
    status_code=status.HTTP_200_OK,
    summary="Get structured three-tier research report",
    description=(
        "Returns the Module 8 structured research report (Factual Data, Calculated Metrics, "
        "AI-Generated Interpretations, supporting sources, conflicts, and limitations) built from "
        "persisted Module 7 Supervisor results without rerunning Modules 1–7."
    ),
)
def get_research_report(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StructuredResearchReport:
    return get_or_build_structured_report(
        db=db,
        task_id=task_id,
        user_id=current_user.user_id,
    )


@router.get(
    "/{task_id}/markdown",
    status_code=status.HTTP_200_OK,
    summary="Download structured research report as Markdown",
    description=(
        "Renders the Module 8 structured research report as a downloadable .md file "
        "from persisted research results without rerunning Modules 1–7."
    ),
)
def download_research_report_markdown(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    structured, markdown_text = get_structured_report_markdown(
        db=db,
        task_id=task_id,
        user_id=current_user.user_id,
    )
    filename = f"{_safe_filename_ticker(structured.ticker)}_research_report_{task_id}.md"
    return Response(
        content=markdown_text,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.post(
    "/{task_id}/refresh-missing",
    response_model=RefreshMissingAnalysesResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh only missing or failed analyses for an existing research record",
    description=(
        "Inspects persisted module outputs for the owned ResearchTask, reuses already-successful "
        "module outputs without rerunning them, executes only missing/failed modules, updates persistence, "
        "and returns the rebuilt Module 8 structured report."
    ),
)
def refresh_missing_report_analyses(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RefreshMissingAnalysesResponse:
    return refresh_missing_analyses(
        db=db,
        task_id=task_id,
        user_id=current_user.user_id,
    )
