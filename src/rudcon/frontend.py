"""The screens: building them when needed, and serving them.

The screens are a React app in frontend/. `rudcon serve` builds it when the build is
missing or older than its sources, so starting Rudcon stays one command. The server then
hands out the built files, and index.html for every other address, so that the browser's
own address bar works on every screen.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, Response

from rudcon.config import PROJECT_ROOT

FRONTEND_DIR = PROJECT_ROOT / "frontend"
_SOURCES = (
    "src",
    "public",
    "index.html",
    "package.json",
    "package-lock.json",
    "vite.config.ts",
    "tsconfig.json",
)

NOT_BUILT = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Rudcon</title></head>
<body style="font: 16px/1.5 system-ui, sans-serif; max-width: 36rem; margin: 4rem auto;
padding: 0 1rem">
<h1 style="font-size: 1.5rem">Rudcon's screens are not built</h1>
<p>Stop this server and start Rudcon with <code>uv run rudcon serve</code>, which builds
the screens before it starts.</p>
</body></html>
"""


class BuildFailed(Exception):
    """The screens could not be built. The message is for the Author."""


def _files(paths: Iterable[Path]) -> Iterable[Path]:
    for path in paths:
        if path.is_dir():
            yield from (p for p in path.rglob("*") if p.is_file())
        elif path.is_file():
            yield path


def needs_build(frontend_dir: Path = FRONTEND_DIR) -> bool:
    """Whether the built screens are missing or older than anything they are built from."""
    built = frontend_dir / "dist" / "index.html"
    if not built.is_file():
        return True
    newest = max(
        (p.stat().st_mtime for p in _files(frontend_dir / name for name in _SOURCES)),
        default=0.0,
    )
    return newest > built.stat().st_mtime


def build(
    frontend_dir: Path = FRONTEND_DIR,
    *,
    say: Callable[[str], None] | None = None,
    run: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> None:
    """Build the screens with npm. Raises BuildFailed with what to do."""
    say = say or (lambda message: print(message, flush=True))
    npm = shutil.which("npm")
    if npm is None:
        raise BuildFailed(
            "Rudcon's screens need building, and that needs Node.js, which was not found. "
            "Install Node.js 22 (or 20.19 and newer), then start Rudcon again."
        )
    installed = frontend_dir / "node_modules" / ".package-lock.json"
    lock = frontend_dir / "package-lock.json"
    outdated = (
        lock.is_file()
        and installed.is_file()
        and (lock.stat().st_mtime > installed.stat().st_mtime)
    )
    if not installed.is_file() or outdated:
        say("Installing what the screens are built with (first start only)...")
        if run([npm, "ci" if lock.is_file() else "install"], cwd=frontend_dir).returncode:
            raise BuildFailed("Installing the screens' packages failed. The reason is above.")
    say("Building the screens...")
    if run([npm, "run", "build"], cwd=frontend_dir).returncode:
        raise BuildFailed("Building the screens failed. The reason is above.")


def install(app: FastAPI, dist: Path) -> None:
    """Serve the built screens. Must be added after every API route."""
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def screen(path: str) -> Response:
        index = root / "index.html"
        if not index.is_file():
            return HTMLResponse(NOT_BUILT, status_code=503)
        if path:
            candidate = (root / path).resolve()
            if candidate.is_relative_to(root) and candidate.is_file():
                cache = (
                    "public, max-age=31536000, immutable"
                    if path.startswith("assets/")
                    else "no-cache"
                )
                return FileResponse(candidate, headers={"Cache-Control": cache})
            if path.startswith("assets/"):
                # A missing script or style must fail as one, not arrive as a page.
                return Response(status_code=404)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
