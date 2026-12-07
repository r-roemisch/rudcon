"""The web app: the API under /api, and the screens everywhere else."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.exceptions import HTTPException

from rudcon import __version__, backup, errors, frontend, logs, tracing
from rudcon.api import (
    archive,
    chat,
    council,
    feedback,
    ideas,
    judge,
    knowledge,
    lessons,
    models,
    pieces,
    start,
    stats,
    subjects,
    suggest,
    system,
    workshop,
)  # fmt: skip
from rudcon.api import settings as settings_routes
from rudcon.config import Settings, get_settings
from rudcon.request_id import RequestId
from rudcon.running import CountWork
from rudcon.security import LocalOnly, allowed_origins
from rudcon.stats import service as stats_service

_API_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logs.setup(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # Once a day while Rudcon runs: the Connections' numbers are read, and a backup made.
        tasks = (
            [
                asyncio.create_task(stats_service.daily_loop()),
                asyncio.create_task(backup.daily_loop()),
            ]
            if settings.background_jobs
            else []
        )
        yield
        for task in tasks:
            task.cancel()
        tracing.flush()

    # No interactive API pages: Rudcon's screens are its interface.
    app = FastAPI(
        title="Rudcon", version=__version__, docs_url=None, redoc_url=None, openapi_url=None,
        lifespan=lifespan,
    )  # fmt: skip
    errors.install(app, log_file=str(settings.log_path.resolve()))
    app.include_router(system.router)
    app.include_router(subjects.router)
    app.include_router(knowledge.router)
    app.include_router(models.router)
    app.include_router(ideas.router)
    app.include_router(workshop.router)
    app.include_router(pieces.router)
    app.include_router(archive.router)
    app.include_router(settings_routes.router)
    app.include_router(stats.router)
    app.include_router(start.router)
    app.include_router(judge.router)
    app.include_router(chat.router)
    app.include_router(council.router)
    app.include_router(suggest.router)
    app.include_router(feedback.router)
    app.include_router(lessons.router)
    app.include_router(stats.pages)

    @app.api_route("/api/{rest:path}", methods=_API_METHODS, include_in_schema=False)
    def no_such_api(rest: str) -> None:
        raise HTTPException(status_code=404)

    frontend.install(app, settings.dist_dir)
    # Inside LocalOnly, which runs first: a request it refuses is never counted as work.
    app.add_middleware(CountWork)
    app.add_middleware(LocalOnly, origins=allowed_origins(settings.port, dev=settings.dev))
    # Outermost, so a refusal carries the request's id too.
    app.add_middleware(RequestId)
    return app
