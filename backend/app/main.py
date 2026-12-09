import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import AppError, error_response_body
from app.core.logging import request_id_ctx, setup_logging
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
from app.models import Collaboration, FollowUp, Payment, User  # noqa: F401

settings = get_settings()
setup_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure tables exist in local SQLite dev mode automatically
    if settings.DATABASE_URL.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_ctx.reset(token)


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response_body(exc.error_code, exc.message, exc.errors),
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    raw_errors = exc.errors()
    is_bad_input = any(
        err.get("type") == "json_invalid" or (err.get("loc") and err["loc"][0] in ("query", "path"))
        for err in raw_errors
    )

    field_errors: list[dict[str, str]] = []
    for err in raw_errors:
        loc = [str(part) for part in err.get("loc", []) if part not in ("body", "query", "path")]
        field_name = ".".join(loc) if loc else "request"
        msg = str(err.get("msg", "Invalid value.")).replace("Value error, ", "")
        field_errors.append({"field": field_name, "message": msg})

    if is_bad_input:
        return JSONResponse(
            status_code=400,
            content=error_response_body("INVALID_INPUT", "Malformed request or invalid parameter.", field_errors),
        )

    return JSONResponse(
        status_code=422,
        content=error_response_body("VALIDATION_ERROR", "One or more fields are invalid.", field_errors),
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code_map = {
        404: ("NOT_FOUND", "Resource or route not found."),
        405: ("METHOD_NOT_ALLOWED", "HTTP method not allowed for this route."),
        401: ("UNAUTHORIZED", "Authentication required."),
        403: ("FORBIDDEN", "Access denied."),
    }
    error_code, default_msg = code_map.get(exc.status_code, ("INVALID_INPUT", str(exc.detail)))
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response_body(error_code, default_msg),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content=error_response_body("INTERNAL_SERVER_ERROR", "An unexpected error occurred."),
    )


@app.get("/", tags=["Health"])
async def root():
    return {
        "success": True,
        "message": "CreatorPay AI Backend API is running. Open http://localhost:3000 for the web app or /docs for Swagger UI.",
        "data": {
            "app": settings.APP_NAME,
            "docs": "/docs",
            "health": "/health",
            "api_base": "/api/v1",
        },
    }


@app.get("/health", tags=["Health"])
async def health_check():
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {"success": True, "message": "Service healthy.", "data": {"status": "ok"}}
    except Exception:
        logger.exception("Health check failed")
        return JSONResponse(
            status_code=503,
            content=error_response_body("INTERNAL_SERVER_ERROR", "Database health check failed."),
        )


app.include_router(api_router, prefix="/api/v1")
