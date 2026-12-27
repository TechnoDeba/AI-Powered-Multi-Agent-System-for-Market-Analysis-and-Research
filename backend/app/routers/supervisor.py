from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..marketdata import get_provider
from ..models import SupervisorRun, User, UserPreference
from ..schemas import SupervisorDetail, SupervisorIn, SupervisorOut
from ..reporting.pdf import to_pdf
from ..supervisor import service

router = APIRouter(prefix="/supervisor", tags=["supervisor"])


@router.post("/run", response_model=SupervisorDetail, status_code=201)
def run_research(data: SupervisorIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.get(UserPreference, user.user_id)
    try:
        return service.run(db, get_provider(), user.user_id, request=data.request, ticker=data.ticker, market=data.market,
                           default_market=pref.market if pref else "NASDAQ")
    except ValueError as e:  # the request could not be understood (no ticker)
        raise HTTPException(422, str(e))


@router.get("", response_model=list[SupervisorOut])
def list_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(SupervisorRun).where(SupervisorRun.user_id == user.user_id).order_by(SupervisorRun.created_at.desc())).all()


@router.get("/{run_id}", response_model=SupervisorDetail)
def get_run(run_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(SupervisorRun).where(SupervisorRun.run_id == run_id, SupervisorRun.user_id == user.user_id))
    if not row:
        raise HTTPException(404, "Run not found")
    return row


def _report(run_id, user, db):
    row = db.scalar(select(SupervisorRun).where(SupervisorRun.run_id == run_id, SupervisorRun.user_id == user.user_id))
    rep = row.result.get("report") if row else None
    if not row:
        raise HTTPException(404, "Run not found")
    if not rep or rep.get("version") != 2:
        raise HTTPException(404, "This run has no downloadable report (it failed, or was created before reports were added)")
    return row, rep


@router.get("/{run_id}/report.md")
def report_markdown(run_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row, rep = _report(run_id, user, db)
    return Response(rep["markdown"], media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{row.ticker}-research-report.md"'})


@router.get("/{run_id}/report.pdf")
def report_pdf(run_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row, rep = _report(run_id, user, db)
    return Response(to_pdf(rep), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{row.ticker}-research-report.pdf"'})
