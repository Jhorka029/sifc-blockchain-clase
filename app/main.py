from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import router
from app.core.config import Settings, get_settings
from app.core.errors import ServiceError
from app.db.database import Database
from app.repositories.issuance import IssuanceRepository
from app.services.worker import IssuanceWorker


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    database = Database(settings.sqlite_path.resolve())
    repository = IssuanceRepository(database)
    worker = IssuanceWorker(repository, settings)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        database.initialize()
        worker.start()
        try:
            yield
        finally:
            worker.stop()

    application = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        debug=settings.app_debug,
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.state.database = database
    application.state.repository = repository
    application.state.worker = worker

    @application.exception_handler(ServiceError)
    async def handle_service_error(request: Request, error: ServiceError):
        return JSONResponse(
            status_code=error.status_code,
            content={"detail": {"code": error.code, "message": error.message}},
            headers={"Cache-Control": "no-store"},
        )

    @application.middleware("http")
    async def protect_responses(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    application.include_router(router)
    evidence = Path(__file__).resolve().parents[1] / "data" / "classroom-evidence"
    if evidence.is_dir():
        application.mount("/evidence", StaticFiles(directory=evidence, html=True), name="classroom-evidence")
    application.mount("/", StaticFiles(directory=Path(__file__).parent / "frontend", html=True), name="frontend")
    return application


app = create_app()
