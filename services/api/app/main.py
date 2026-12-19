"""FastAPI application entrypoint and AWS Lambda Mangum handler."""

import asyncio
import logging
from contextlib import asynccontextmanager
import time
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.dynamodb import ensure_local_table_exists, get_table
from app.modules.aasra.services.dispatch import tick_deadlines as aasra_tick
from app.modules.saathi.services.incident_service import tick_escalations as saathi_tick
from app.schemas.system import HealthResponse

settings = get_settings()
configure_logging(log_level=settings.log_level, log_format=settings.log_format)
logger = logging.getLogger("saathi.api")


DEADLINE_TICKS = (aasra_tick, saathi_tick)


async def _deadline_loop() -> None:
    while True:
        await asyncio.sleep(5)
        for tick in DEADLINE_TICKS:
            try:
                await asyncio.to_thread(tick, get_table(settings), settings)
            except Exception:
                logger.exception("Deadline tick failed")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    local = settings.app_env.lower() == "development" and settings.dynamodb_endpoint_url
    task = asyncio.create_task(_deadline_loop()) if local else None
    yield
    if task:
        task.cancel()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="SAATHI Elderly Safety & Emergency Response Platform — Phase 1 API",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    ensure_local_table_exists(settings)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def log_requests(request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id

        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    @application.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check() -> HealthResponse:
        """Liveness probe endpoint."""
        return HealthResponse(
            status="ok",
            service=f"{settings.app_name.lower()}-api",
            version=settings.app_version,
            environment=settings.app_env,
            timestamp=datetime.now(timezone.utc),
        )

    application.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
_api_gateway_base_path = (
    f"/{settings.app_env}" if settings.app_env in ("dev", "staging", "prod") else "/"
)
handler = Mangum(app, lifespan="off", api_gateway_base_path=_api_gateway_base_path)
