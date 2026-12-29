from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models import User, ResearchTask, ResearchReport
from app.schemas import ResearchTaskCreate, ResearchTaskResponse
from app.auth import get_current_user

router = APIRouter(prefix="/research", tags=["Research Tasks & Reports (Module 1 & 9)"])


@router.get("/history", response_model=List[ResearchTaskResponse])
def get_user_research_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns only the authenticated user's research history tasks
    ordered by creation date descending.
    """
    tasks = db.query(ResearchTask).filter(
        ResearchTask.user_id == current_user.user_id
    ).order_by(ResearchTask.created_at.desc()).all()
    return tasks


@router.post("/start", response_model=ResearchTaskResponse, status_code=status.HTTP_201_CREATED)
def start_research_task(
    request: ResearchTaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Creates a new research task for the authenticated user.
    """
    ticker_clean = request.ticker.strip().upper()
    new_task = ResearchTask(
        user_id=current_user.user_id,
        ticker=ticker_clean,
        market=request.market,
        requested_period=request.requested_period,
        status="Pending"
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task


@router.get("/reports")
def get_saved_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Module 9: Lists all consolidated research reports persisted in PostgreSQL
    for the authenticated user.
    """
    rows = (
        db.query(ResearchReport, ResearchTask)
        .join(ResearchTask, ResearchReport.task_id == ResearchTask.task_id)
        .filter(ResearchTask.user_id == current_user.user_id)
        .order_by(ResearchReport.created_at.desc())
        .all()
    )
    return [
        {
            "report_id": rep.report_id,
            "task_id": rep.task_id,
            "ticker": task.ticker,
            "market": task.market,
            "requested_period": task.requested_period,
            "status": task.status,
            "summary": rep.summary,
            "limitations": rep.limitations,
            "report_content": rep.report_content,
            "created_at": rep.created_at.isoformat() if rep.created_at else None,
        }
        for rep, task in rows
    ]


@router.get("/reports/{report_id}/markdown")
def download_saved_report_markdown(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Downloads a previously persisted research report as Markdown (.md).
    """
    row = (
        db.query(ResearchReport, ResearchTask)
        .join(ResearchTask, ResearchReport.task_id == ResearchTask.task_id)
        .filter(
            ResearchReport.report_id == report_id,
            ResearchTask.user_id == current_user.user_id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Saved report not found")
    rep, task = row
    filename = f"{task.ticker}_Saved_Report_{rep.report_id}.md"
    return Response(
        content=(rep.report_content or "").encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
