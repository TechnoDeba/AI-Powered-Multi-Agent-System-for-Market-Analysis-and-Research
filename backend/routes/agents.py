import os
import time
import threading
import psutil
import json

from sqlalchemy import text
from functools import wraps
from contextlib import contextmanager
from sqlalchemy.orm import Session

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
)

from database import get_db, SessionLocal, engine

from models import ResearchTask, AgentTask, User

from routes.authentication import get_current_user

from services.stock_data_service import collect_stock_data
from services.company_profile_service import get_company_profile

from agents.technical_agent import run_technical_agent
from agents.fundamental_agent import run_fundamental_agent
from agents.news_agent import run_news_agent
from agents.risk_agent import run_risk_agent

from agents.execution_service import (
    execute_agent_with_persistence,
)

from agents.supervisor import run_supervisor
from services.research_report_service import (
    generate_research_report as generate_central_research_report,
)

from agents.schemas import (
    AgentExecutionRequest,
    AgentExecutionResponse,
    SupervisorExecutionRequest,
    SupervisorExecutionResponse,
    AgentResult,
    AgentTaskHistoryResponse,
    AgentAttemptResponse,
)

def monitor_process_memory(research_id: int, interval: int = 2):
    """
    Monitor current process RSS memory during research execution.
    """

    process = psutil.Process(os.getpid())
    stop_event = threading.Event()

    start_time = time.time()
    initial_memory = process.memory_info().rss
    peak_memory = [initial_memory]

    print(
        f"[MEMORY] Research #{research_id} START | "
        f"PID={process.pid} | "
        f"RSS={initial_memory / (1024 ** 2):.2f} MB"
    )

    def sample_memory():
        while not stop_event.wait(interval):
            try:
                current_memory = process.memory_info().rss

                peak_memory[0] = max(
                    peak_memory[0],
                    current_memory,
                )

                print(
                    f"[MEMORY] Research #{research_id} SAMPLE | "
                    f"RSS={current_memory / (1024 ** 2):.2f} MB | "
                    f"PEAK={peak_memory[0] / (1024 ** 2):.2f} MB"
                )

            except psutil.Error as error:
                print(
                    f"[MEMORY] Research #{research_id} "
                    f"MONITOR ERROR: {error}"
                )
                break

    monitor_thread = threading.Thread(
        target=sample_memory,
        daemon=True,
        name=f"memory-monitor-{research_id}",
    )

    monitor_thread.start()

    return stop_event, monitor_thread, peak_memory, start_time

router = APIRouter(
    prefix="/agents",
    tags=["Specialist Agents"],
)


# Shared lock namespace for both execution modes.
EXECUTION_LOCK_NAMESPACE = 71001
# Global lock for limiting concurrent supervisor workflows.
GLOBAL_SUPERVISOR_LOCK_NAMESPACE = 71002
GLOBAL_SUPERVISOR_LOCK_ID = 1


AGENT_FUNCTIONS = {
    "technical": run_technical_agent,
    "fundamental": run_fundamental_agent,
    "news": run_news_agent,
    "risk": run_risk_agent,
}


SPECIALIST_AGENTS = [
    "technical",
    "fundamental",
    "news",
    "risk",
]




@contextmanager
def supervisor_execution_locks(research_id: int):
    """
    Hold global and per-research session-level advisory locks
    throughout Supervisor execution.
    """

    lock_connection = engine.connect()

    global_lock_acquired = False
    research_lock_acquired = False

    try:
        global_lock_acquired = bool(
            lock_connection.execute(
                text(
                    "SELECT pg_try_advisory_lock("
                    ":lock_namespace, :lock_id)"
                ),
                {
                    "lock_namespace": GLOBAL_SUPERVISOR_LOCK_NAMESPACE,
                    "lock_id": GLOBAL_SUPERVISOR_LOCK_ID,
                },
            ).scalar()
        )

        lock_connection.commit()

        if not global_lock_acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Another Supervisor workflow is currently "
                    "running. Please try again later."
                ),
            )

        research_lock_acquired = bool(
            lock_connection.execute(
                text(
                    "SELECT pg_try_advisory_lock("
                    ":lock_namespace, :research_id)"
                ),
                {
                    "lock_namespace": EXECUTION_LOCK_NAMESPACE,
                    "research_id": research_id,
                },
            ).scalar()
        )

        lock_connection.commit()

        if not research_lock_acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Another agent or Supervisor workflow "
                    "is already running for this research."
                ),
            )

        yield

    finally:
        try:
            if research_lock_acquired:
                lock_connection.execute(
                    text(
                        "SELECT pg_advisory_unlock("
                        ":lock_namespace, :research_id)"
                    ),
                    {
                        "lock_namespace": EXECUTION_LOCK_NAMESPACE,
                        "research_id": research_id,
                    },
                )
                lock_connection.commit()

            if global_lock_acquired:
                lock_connection.execute(
                    text(
                        "SELECT pg_advisory_unlock("
                        ":lock_namespace, :lock_id)"
                    ),
                    {
                        "lock_namespace": GLOBAL_SUPERVISOR_LOCK_NAMESPACE,
                        "lock_id": GLOBAL_SUPERVISOR_LOCK_ID,
                    },
                )
                lock_connection.commit()

        except Exception:
            # Never return a connection with an uncertain
            # advisory-lock state to the connection pool.
            lock_connection.invalidate()
            raise

        finally:
            lock_connection.close()


def with_supervisor_locks(func):
    @wraps(func)
    def wrapper(research_id: int, *args, **kwargs):
        with supervisor_execution_locks(research_id):
            return func(research_id, *args, **kwargs)
    return wrapper



# =====================================================
# 1. EXECUTE ONE INDEPENDENT AGENT
# =====================================================

@router.post(
    "/{research_id}/execute",
    response_model=AgentExecutionResponse,
)
def execute_independent_agent(
    research_id: int,
    request: AgentExecutionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    # -------------------------------------------------
    # VERIFY RESEARCH TASK OWNERSHIP
    # -------------------------------------------------

    research_task = db.query(ResearchTask).filter(
        ResearchTask.research_id == research_id,
        ResearchTask.user_id == current_user.id,
    ).first()

    if research_task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )

    # Preserve values before releasing the DB transaction.
    company_name = research_task.company_name
    ticker = research_task.ticker
    market = research_task.market
    analysis_period = research_task.analysis_period
    user_id = current_user.id

    # -------------------------------------------------
    # VERIFY REQUEST DETAILS
    # -------------------------------------------------

    if (
        request.company_name.strip().lower()
        != company_name.strip().lower()
        or request.ticker.strip().upper()
        != ticker.strip().upper()
        or request.market.strip().upper()
        != market.strip().upper()
        or request.analysis_period.strip()
        != analysis_period.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Request details do not match "
                "the selected research task."
            ),
        )

    # -------------------------------------------------
    # VALIDATE AGENT
    # -------------------------------------------------

    agent_name = request.agent_name
    agent_function = AGENT_FUNCTIONS.get(agent_name)

    if agent_function is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported specialist agent.",
        )

    # -------------------------------------------------
    # RELEASE INITIAL DATABASE TRANSACTION
    # -------------------------------------------------

    db.rollback()

    # -------------------------------------------------
    # ACQUIRE SHARED EXECUTION LOCK
    # -------------------------------------------------

    lock_connection = engine.connect()

    global_lock_acquired = False
    lock_acquired = False

    try:

        # -------------------------------------------------
        # ACQUIRE GLOBAL LOCK
        # -------------------------------------------------

        global_lock_acquired = bool(
            lock_connection.execute(
                text(
                    "SELECT pg_try_advisory_lock("
                    ":lock_namespace, :lock_id)"
                ),
                {
                    "lock_namespace": GLOBAL_SUPERVISOR_LOCK_NAMESPACE,
                    "lock_id": GLOBAL_SUPERVISOR_LOCK_ID,
                },
            ).scalar()
        )

        # Close transaction; session-level lock remains held.
        lock_connection.commit()

        if not global_lock_acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Another research workflow is running. "
                    "Please try again later."
                ),
            )

        # -------------------------------------------------
        # ACQUIRE RESEARCH-SPECIFIC LOCK
        # -------------------------------------------------

        lock_acquired = bool(
            lock_connection.execute(
                text(
                    "SELECT pg_try_advisory_lock("
                    ":lock_namespace, :research_id)"
                ),
                {
                    "lock_namespace": EXECUTION_LOCK_NAMESPACE,
                    "research_id": research_id,
                },
            ).scalar()
        )

        # Close transaction; both locks remain held.
        lock_connection.commit()

        if not lock_acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Another agent or Supervisor workflow "
                    "is already running for this research."
                ),
            )

        # -------------------------------------------------
        # COLLECT STOCK DATA
        # -------------------------------------------------

        try:

            stock_data = collect_stock_data(
                ticker=ticker,
                market=market,
                period=analysis_period,
            )

            if not isinstance(stock_data, dict) or not stock_data:
                raise ValueError(
                    "Stock data collection returned no usable data."
                )

        except ValueError as error:

            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(error),
            ) from error

        except Exception as error:

            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to collect stock market data.",
            ) from error

        # -------------------------------------------------
        # PREPARE AGENT STATE
        # -------------------------------------------------

        agent_state = {
            "research_id": research_id,
            "user_id": user_id,

            "company_name": company_name,
            "ticker": ticker,
            "market": market,
            "analysis_period": analysis_period,

            "execution_mode": "independent",
            "selected_agent": agent_name,

            "stock_data": stock_data,

            "historical_data": stock_data.get(
                "historical_data",
                [],
            ),

            "agent_statuses": {},
            "agent_errors": {},
            "retry_counts": {},
        }

        # -------------------------------------------------
        # EXECUTE AND PERSIST AGENT
        # -------------------------------------------------

        try:

            result = execute_agent_with_persistence(
                db=db,
                research_id=research_id,
                user_id=user_id,
                agent_name=agent_name,
                agent_function=agent_function,
                agent_state=agent_state,
            )

        except ValueError as error:

            db.rollback()

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(error),
            ) from error

        except Exception as error:

            db.rollback()

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to execute the specialist agent.",
            ) from error

        # -------------------------------------------------
        # RETURN AGENT RESPONSE
        # -------------------------------------------------

        return {
            "agent_task_id": result["agent_task_id"],
            "research_id": research_id,

            "company_name": company_name,
            "ticker": ticker,
            "market": market,

            "agent_name": agent_name,
            "status": result["status"],

            "result": result["result"],
            "error": result["error"],

            "retry_count": result["retry_count"],
        }

    finally:

        try:

            if lock_acquired:
                unlocked = lock_connection.execute(
                    text(
                        "SELECT pg_advisory_unlock("
                        ":lock_namespace, :research_id)"
                    ),
                    {
                        "lock_namespace": EXECUTION_LOCK_NAMESPACE,
                        "research_id": research_id,
                    },
                ).scalar()

                if not unlocked:
                    raise RuntimeError(
                        "Failed to release research advisory lock."
                    )

            if global_lock_acquired:
                unlocked = lock_connection.execute(
                    text(
                        "SELECT pg_advisory_unlock("
                        ":lock_namespace, :lock_id)"
                    ),
                    {
                        "lock_namespace": GLOBAL_SUPERVISOR_LOCK_NAMESPACE,
                        "lock_id": GLOBAL_SUPERVISOR_LOCK_ID,
                    },
                ).scalar()

                if not unlocked:
                    raise RuntimeError(
                        "Failed to release global advisory lock."
                    )

            lock_connection.commit()

        except Exception:
            lock_connection.invalidate()

        finally:
            lock_connection.close()

# =====================================================
# 2. EXECUTE COMPLETE SUPERVISOR WORKFLOW
# =====================================================

@router.post(
    "/{research_id}/supervisor",
    response_model=SupervisorExecutionResponse,
)
@with_supervisor_locks
def execute_supervisor(
    research_id: int,
    request: SupervisorExecutionRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    # -------------------------------------------------
    # VERIFY RESEARCH TASK OWNERSHIP
    # -------------------------------------------------

    research_task = db.query(ResearchTask).filter(
        ResearchTask.research_id == research_id,
        ResearchTask.user_id == current_user.id,
    ).first()

    if research_task is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )

    # -------------------------------------------------
    # VERIFY REQUEST DETAILS
    # -------------------------------------------------

    if (
        request.company_name.strip().lower()
        != research_task.company_name.strip().lower()
        or request.ticker.strip().upper()
        != research_task.ticker.strip().upper()
        or request.market.strip().upper()
        != research_task.market.strip().upper()
        or request.analysis_period.strip()
        != research_task.analysis_period.strip()
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Request details do not match "
                "the selected research task."
            ),
        )

    # -------------------------------------------------
    # -------------------------------------------------
    # CHECK FOR AN ALREADY PROCESSING AGENT
    # -------------------------------------------------

    try:

        processing_task = db.query(AgentTask).filter(
            AgentTask.research_id == research_id,
            AgentTask.status == "Processing",
        ).first()

        if processing_task is not None:

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"The {processing_task.agent_name} agent "
                    "is already processing this research."
                ),
            )

    except HTTPException:
        raise

    except Exception as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to check the research execution status.",
        ) from error

    # PREPARE SUPERVISOR REQUEST
    # -------------------------------------------------

    supervisor_request = {

        "research_id": research_id,
        "user_id": current_user.id,

        "company_name": research_task.company_name,
        "ticker": research_task.ticker,
        "market": research_task.market,
        "analysis_period": research_task.analysis_period,

        "execution_mode": "supervisor",
    }

    # -------------------------------------------------

    # Release the request DB transaction before the long workflow.
    db.rollback()

    # EXECUTE SUPERVISOR
    # -------------------------------------------------

    try:

        result = run_supervisor(
            supervisor_request
        )

        if not isinstance(result, dict):

            raise ValueError(
                "Supervisor returned an invalid response."
            )

    except Exception as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to execute the Supervisor workflow.",
        ) from error

    # -------------------------------------------------
    # RETRIEVE PERSISTED AGENT TASKS
    # -------------------------------------------------

    db.expire_all()

    agent_tasks = db.query(AgentTask).filter(
        AgentTask.research_id == research_id,
        AgentTask.agent_name.in_(SPECIALIST_AGENTS),
    ).all()

    task_lookup = {
        task.agent_name: task
        for task in agent_tasks
    }

    state_statuses = result.get(
        "agent_statuses",
        {},
    ) or {}

    state_errors = result.get(
        "agent_errors",
        {},
    ) or {}

    state_retry_counts = result.get(
        "retry_counts",
        {},
    ) or {}

    agent_results = []

    # -------------------------------------------------
    # BUILD SPECIALIST AGENT RESPONSES
    # -------------------------------------------------

    for agent_name in SPECIALIST_AGENTS:

        agent_task = task_lookup.get(agent_name)

        if agent_task is not None:

            agent_results.append(
                AgentResult(
                    agent_name=agent_name,
                    status=agent_task.status,
                    result=agent_task.result,
                    error=agent_task.error,
                    started_at=agent_task.started_at,
                    completed_at=agent_task.completed_at,
                    retry_count=agent_task.retry_count,
                )
            )

        else:

            agent_results.append(
                AgentResult(
                    agent_name=agent_name,
                    status=state_statuses.get(
                        agent_name,
                        "Skipped",
                    ),
                    result=None,
                    error=state_errors.get(agent_name),
                    retry_count=state_retry_counts.get(
                        agent_name,
                        0,
                    ),
                )
            )

    # -------------------------------------------------
    # BUILD SUPERVISOR RESPONSE
    # -------------------------------------------------

    overall_status = result.get(
        "overall_status",
        "Failed",
    )

    allowed_statuses = {
        "Pending",
        "Processing",
        "Completed",
        "Completed with warnings",
        "Failed",
        "Skipped",
    }

    if overall_status not in allowed_statuses:

        overall_status = "Failed"

    final_report = result.get("final_report")

    # -------------------------------------------------
    # VALIDATE FINAL REPORT
    # -------------------------------------------------

    if not isinstance(final_report, dict):

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Supervisor did not produce "
                "a valid final report."
            ),
        )

    # -------------------------------------------------
    # GENERATE CENTRAL RESEARCH REPORT
    # -------------------------------------------------
    # -------------------------------------------------
    # ATTACH COMPANY PROFILE METADATA
    # -------------------------------------------------

    try:

        company_profile = get_company_profile(
            research_task.ticker
        )

        if isinstance(company_profile, dict):

            final_report["company_profile"] = (
                company_profile.copy()
            )

            print(
                f"[REPORT_PROFILE_DIAGNOSTIC] "
                f"{research_task.ticker}: "
                "Company profile attached successfully."
            )

        else:

            print(
                f"[REPORT_PROFILE_DIAGNOSTIC] "
                f"{research_task.ticker}: "
                "Company profile unavailable."
            )

    except Exception as error:

        print(
            f"[REPORT_PROFILE_DIAGNOSTIC] "
            f"{research_task.ticker}: "
            f"Profile lookup failed: {error}"
        )

    try:

        final_report["generated_research_report"] = (
            generate_central_research_report(
                final_report
            )
        )

        print(
            f"Central Research Report generated "
            f"for research ID {research_id}."
        )

    except Exception as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Unable to generate the central "
                "research report."
            ),
        ) from error

    # -------------------------------------------------
    # SAVE COMPLETE SUPERVISOR REPORT
    # -------------------------------------------------

    try:

        report_json = json.dumps(
            final_report,
            indent=4,
            allow_nan=False,
            default=str,
        )

        research_task.report_content = report_json

        # Preserve compatibility with existing
        # ResearchTask status values.

        if overall_status in {
            "Completed",
            "Completed with warnings",
        }:

            research_task.status = "Completed"

        else:

            research_task.status = "Failed"

        # Persist the final report. Supervisor advisory locks are released separately by the lock context manager.

        db.commit()

        db.refresh(research_task)

    except Exception as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Supervisor completed, but the final "
                "research report could not be saved."
            ),
        ) from error

    # -------------------------------------------------
    # RETURN SUPERVISOR RESPONSE
    # -------------------------------------------------

    return SupervisorExecutionResponse(

        research_id=research_id,

        company_name=research_task.company_name,

        ticker=research_task.ticker,

        market=research_task.market,

        status=overall_status,

        agent_results=agent_results,

        conflicts=(
            result.get("conflicts")
            or final_report.get("conflicts", [])
        ),

        missing_information=(
            result.get("missing_information")
            or final_report.get("missing_information", [])
        ),

        final_report=final_report,

        error=result.get("error_message"),
    )


def run_supervisor_background(
    research_id: int,
    user_id: int,
):
    """
    Execute the Supervisor workflow in the background
    using an independent database session.
    """

    db = SessionLocal()
    monitor_stop = None
    monitor_thread = None
    peak_memory = None
    start_time = None

    try:

        (
            monitor_stop,
            monitor_thread,
            peak_memory,
            start_time,
        ) = monitor_process_memory(research_id)

        # -------------------------------------------------
        # LOAD RESEARCH TASK
        # -------------------------------------------------

        research_task = db.query(ResearchTask).filter(
            ResearchTask.research_id == research_id,
            ResearchTask.user_id == user_id,
        ).first()

        if research_task is None:
            return

        # -------------------------------------------------
        # LOAD USER
        # -------------------------------------------------

        current_user = db.query(User).filter(
            User.id == user_id,
        ).first()

        if current_user is None:

            research_task.status = "Failed"
            db.commit()
            return

        # -------------------------------------------------
        # MARK RESEARCH AS PROCESSING
        # -------------------------------------------------

        research_task.status = "Processing"
        db.commit()

        # -------------------------------------------------
        # PREPARE SUPERVISOR REQUEST
        # -------------------------------------------------

        request = SupervisorExecutionRequest(
            company_name=research_task.company_name,
            ticker=research_task.ticker,
            market=research_task.market,
            analysis_period=research_task.analysis_period,
        )

        # -------------------------------------------------
        # REUSE EXISTING SUPERVISOR ENDPOINT LOGIC
        # -------------------------------------------------

        execute_supervisor(
            research_id=research_id,
            request=request,
            db=db,
            current_user=current_user,
        )

    except Exception as error:

        db.rollback()

        try:

            research_task = db.query(ResearchTask).filter(
                ResearchTask.research_id == research_id,
                ResearchTask.user_id == user_id,
            ).first()

            if research_task is not None:

                research_task.status = "Failed"
                db.commit()

        except Exception:

            db.rollback()

        print(
            f"Background Supervisor execution failed "
            f"for research {research_id}: {error}"
        )

    finally:

        # -------------------------------------------------
        # FINALIZE MEMORY MONITORING
        # -------------------------------------------------

        if monitor_stop is not None:
            monitor_stop.set()

        if monitor_thread is not None:
            monitor_thread.join(timeout=3)

        if peak_memory is not None and start_time is not None:

            try:
                final_memory = psutil.Process(
                    os.getpid()
                ).memory_info().rss

                peak_memory[0] = max(
                    peak_memory[0],
                    final_memory,
                )

                elapsed_time = time.time() - start_time

                print(
                    f"[MEMORY] Research #{research_id} FINAL | "
                    f"PID={os.getpid()} | "
                    f"FINAL_RSS={final_memory / (1024 ** 2):.2f} MB | "
                    f"OBSERVED_PEAK={peak_memory[0] / (1024 ** 2):.2f} MB | "
                    f"DURATION={elapsed_time:.2f} seconds"
                )

            except psutil.Error as error:

                print(
                    f"[MEMORY] Research #{research_id} "
                    f"FINAL MONITOR ERROR: {error}"
                )

        # -------------------------------------------------
        # CLOSE DATABASE SESSION
        # -------------------------------------------------

        db.close()
    
# =====================================================
# 3. GET AGENT EXECUTION HISTORY
# =====================================================

@router.get(
    "/{research_id}/history",
    response_model=list[AgentTaskHistoryResponse],
)
def get_agent_execution_history(
    research_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):

    # -------------------------------------------------
    # VERIFY RESEARCH TASK OWNERSHIP
    # -------------------------------------------------

    research_task = db.query(ResearchTask).filter(
        ResearchTask.research_id == research_id,
        ResearchTask.user_id == current_user.id,
    ).first()

    if research_task is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research task not found.",
        )

    # -------------------------------------------------
    # RETRIEVE AGENT TASKS
    # -------------------------------------------------

    agent_tasks = db.query(AgentTask).filter(
        AgentTask.research_id == research_id,
    ).order_by(
        AgentTask.agent_task_id.asc()
    ).all()

    history = []

    # -------------------------------------------------
    # BUILD EXECUTION HISTORY
    # -------------------------------------------------

    for agent_task in agent_tasks:

        attempts = [
            AgentAttemptResponse(
                attempt_id=attempt.attempt_id,
                agent_task_id=attempt.agent_task_id,
                attempt_number=attempt.attempt_number,
                status=attempt.status,
                error=attempt.error,
                started_at=attempt.started_at,
                completed_at=attempt.completed_at,
            )
            for attempt in sorted(
                agent_task.attempts,
                key=lambda item: item.attempt_number,
            )
        ]

        history.append(
            AgentTaskHistoryResponse(
                agent_task_id=agent_task.agent_task_id,
                research_id=agent_task.research_id,
                agent_name=agent_task.agent_name,
                status=agent_task.status,
                result=agent_task.result,
                error=agent_task.error,
                retry_count=agent_task.retry_count,
                started_at=agent_task.started_at,
                completed_at=agent_task.completed_at,
                attempts=attempts,
            )
        )

    return history
