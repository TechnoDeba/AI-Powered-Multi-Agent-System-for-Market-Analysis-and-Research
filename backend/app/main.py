import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings, validate_production_security
from app.core.database import init_db, verify_connection
from app.routes.auth import router as auth_router
from app.routes.stocks import router as stocks_router
from app.routes.research import router as research_router
from app.routes.watchlist import router as watchlist_router
from app.routes.preference import router as preference_router
from app.agents.dataset_validation.routes import router as dataset_router
from app.agents.fundamental_analysis.routes import router as fundamental_router
from app.agents.technical_analysis.routes import router as technical_router
from app.agents.news_sentiment.routes import router as news_router
from app.agents.risk_analysis.routes import router as risk_router
from app.agents.supervisor.routes import router as supervisor_router
from app.agents.research_report.routes import router as research_report_router

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan context manager:
    Validates production security settings, then initializes and verifies DB schema.
    """
    validate_production_security(settings)
    logger.info("Initializing database connection and schema...")
    init_db()
    diag = verify_connection()
    logger.info(
        f"Database connected successfully ({diag['dialect']}://{diag['host']}:{diag['port']}/{diag['database']}). "
        f"Verified tables: {diag['tables']}"
    )
    yield
    logger.info("Application shutting down.")


app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for Multi-Agent Stock Research Analyst (Infosys Internship Project)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── Security Constants & CORS Middleware ─────────────────────────────────────
ALLOWED_CORS_METHODS = ["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"]
ALLOWED_CORS_HEADERS = ["Accept", "Authorization", "Content-Type", "X-CSRF-Token"]
_EXPLICIT_CORS_ORIGINS = [o for o in settings.cors_origins_list if o != "*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_EXPLICIT_CORS_ORIGINS,
    allow_origin_regex=(
        None
        if settings.is_production
        else r"^https?://(localhost|127\.0\.0\.1)(:[0-9]+)?$"
    ),
    allow_credentials=True,
    allow_methods=ALLOWED_CORS_METHODS,
    allow_headers=ALLOWED_CORS_HEADERS,
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """
    Applies baseline security headers. HSTS is emitted only in production so
    local HTTP development is unaffected. TLS termination and HTTP->HTTPS
    redirects must be handled by a trusted reverse proxy (never trusting
    arbitrary X-Forwarded-Proto headers from untrusted clients).
    """
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if settings.is_production:
        response.headers.setdefault(
            "Strict-Transport-Security",
            f"max-age={int(settings.HSTS_MAX_AGE)}; includeSubDomains",
        )
    return response


# ── Global Exception Handlers ────────────────────────────────────────────────
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "status_code": exc.status_code,
            "detail": exc.detail,
            "path": str(request.url.path),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Extracts friendly error messages from Pydantic validation failures.
    """
    errors = []
    for err in exc.errors():
        field = " -> ".join(str(loc) for loc in err.get("loc", []) if loc != "body")
        msg = err.get("msg", "Invalid value")
        # Strip internal Pydantic prefix if present
        if msg.startswith("Value error, "):
            msg = msg.replace("Value error, ", "")
        errors.append({"field": field or "payload", "message": msg})

    first_msg = errors[0]["message"] if errors else "Invalid request data."

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "status": "validation_error",
            "detail": first_msg,
            "errors": errors,
            "path": str(request.url.path),
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
    # Security: Never expose internal server traces or database credentials to the client
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status": "server_error",
            "detail": "An internal server error occurred. Please try again later.",
            "path": str(request.url.path),
        },
    )


# ── Include Routers ──────────────────────────────────────────────────────────
app.include_router(auth_router, prefix="/api")
app.include_router(stocks_router, prefix="/api")
app.include_router(research_router, prefix="/api")
app.include_router(watchlist_router, prefix="/api")
app.include_router(preference_router, prefix="/api")
app.include_router(dataset_router, prefix="/api")
app.include_router(fundamental_router, prefix="/api")
app.include_router(technical_router, prefix="/api")
app.include_router(news_router, prefix="/api")
app.include_router(risk_router, prefix="/api")
app.include_router(supervisor_router, prefix="/api")
app.include_router(research_report_router, prefix="/api")


# ── Diagnostics & Root Endpoints ─────────────────────────────────────────────
@app.get("/", tags=["Root"])
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "version": "1.0.0",
        "docs_url": "/docs",
        "redoc_url": "/redoc",
    }


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }

