"""
Module 7: Supervisor Agent & Multi-Agent Orchestration — Step 5 Authenticated API Routes.
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.supervisor.schemas import (
    SupervisorProgressResponse,
    SupervisorResearchRequest,
    SupervisorResearchResponse,
)
from app.agents.supervisor.service import (
    execute_supervisor_research,
    get_user_supervisor_progress,
    get_user_supervisor_report,
    list_user_supervisor_tasks,
)
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User

logger = logging.getLogger("uvicorn.error")

router = APIRouter(
    prefix="/supervisor",
    tags=["Module 7 - Supervisor Agent & Multi-Agent Orchestration"],
    dependencies=[Depends(get_current_user)],
)


@router.post(
    "/research",
    response_model=SupervisorResearchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute supervised multi-agent stock research",
    description=(
        "Initiates a SupervisorAgent LangGraph workflow across selected Modules 1–6, "
        "tracks bounded retries and conflicts, and persists the task and report for the authenticated user."
    ),
)
def run_supervisor_research(
    payload: SupervisorResearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupervisorResearchResponse:
    try:
        return execute_supervisor_research(db=db, user=current_user, request=payload)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Unexpected supervisor research error for '{payload.ticker}': {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred while executing supervised research.",
        )


@router.get(
    "/tasks",
    response_model=List[SupervisorProgressResponse],
    status_code=status.HTTP_200_OK,
    summary="List authenticated user's supervisor research tasks",
)
def list_supervisor_tasks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[SupervisorProgressResponse]:
    return list_user_supervisor_tasks(db=db, user_id=current_user.user_id)


@router.get(
    "/tasks/{task_id}",
    response_model=SupervisorProgressResponse,
    status_code=status.HTTP_200_OK,
    summary="Get supervisor task progress and agent statuses",
)
def get_supervisor_task_status(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupervisorProgressResponse:
    return get_user_supervisor_progress(db=db, task_id=task_id, user_id=current_user.user_id)


@router.get(
    "/tasks/{task_id}/report",
    response_model=SupervisorResearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Get full persisted supervisor research report",
)
def get_supervisor_task_report(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupervisorResearchResponse:
    return get_user_supervisor_report(db=db, task_id=task_id, user_id=current_user.user_id)
