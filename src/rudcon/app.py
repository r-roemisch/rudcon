"""The web app: the API under /api, and the screens everywhere else."""

from __future__ import annotations

from fastapi import FastAPI
from starlette.exceptions import HTTPException

from rudcon import __version__, errors, frontend, logs
from rudcon.api import archive, ideas, knowledge, models, pieces, subjects, system, workshop
from rudcon.api import settings as settings_routes
from rudcon.config import Settings, get_settings
from rudcon.security import LocalOnly, allowed_origins

_API_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logs.setup(settings)

    # No interactive API pages: Rudcon's screens are its interface.
    app = FastAPI(
        title="Rudcon", version=__version__, docs_url=None, redoc_url=None, openapi_url=None
    )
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

    @app.api_route("/api/{rest:path}", methods=_API_METHODS, include_in_schema=False)
    def no_such_api(rest: str) -> None:
        raise HTTPException(status_code=404)

    frontend.install(app, settings.dist_dir)
    app.add_middleware(LocalOnly, origins=allowed_origins(settings.port, dev=settings.dev))
    return app
