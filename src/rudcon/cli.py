"""The `rudcon` command."""

from __future__ import annotations

import argparse
import ipaddress
import os
import socket
import sys
from pathlib import Path

from rudcon import archive, backup, db, frontend, logs, runs
from rudcon.chat import service as chat_service
from rudcon.config import get_settings
from rudcon.council import flow as council_flow
from rudcon.errors import RudconError
from rudcon.llm import catalogue
from rudcon.suggest import service as suggest_service

SRC_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET) as probe:
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def serve(port: int | None, dev: bool) -> int:
    if port is not None:
        os.environ["RUDCON_PORT"] = str(port)
    if dev:
        os.environ["RUDCON_DEV"] = "1"
    get_settings.cache_clear()
    settings = get_settings()

    if not is_loopback(settings.host):
        print(
            f"Rudcon will not listen on {settings.host}. It has no login, so it only listens "
            "on this machine. Remove RUDCON_HOST from .env.",
            file=sys.stderr,
            flush=True,
        )
        return 2
    if not port_free(settings.host, settings.port):
        print(
            f"Port {settings.port} is already in use. Rudcon may already be running: try "
            f"http://127.0.0.1:{settings.port}. To start a second one, use "
            f"`uv run rudcon serve --port {settings.port + 1}`.",
            file=sys.stderr,
            flush=True,
        )
        return 1

    try:
        catalogue.load()
    except catalogue.CatalogueError as exc:
        print(exc.message, file=sys.stderr, flush=True)
        return 1

    log_path = logs.setup(settings)
    db.migrate()
    backup.make_if_due()
    archive.index_missing()
    chat_service.recover_interrupted()
    council_flow.recover_interrupted()
    suggest_service.recover_interrupted()
    runs.forget_finished()
    if not dev and frontend.FRONTEND_DIR.is_dir() and frontend.needs_build():
        try:
            frontend.build()
        except frontend.BuildFailed as exc:
            print(str(exc), file=sys.stderr, flush=True)
            return 1

    import uvicorn

    address = f"http://127.0.0.1:{settings.port}"
    print(f"\nRudcon is running at {address}", flush=True)
    if dev:
        print(
            "Dev mode: screens at http://127.0.0.1:5173 after `npm run dev` in frontend/",
            flush=True,
        )
    print(f"Your data is kept in {settings.data_dir.resolve()}", flush=True)
    print(f"Its log is {log_path.resolve()}", flush=True)
    print("Stop it with Ctrl+C.\n", flush=True)
    uvicorn.run(
        "rudcon.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        reload=dev,
        reload_dirs=[SRC_DIR] if dev else None,
        log_level="warning",
        access_log=False,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rudcon", description="Rudcon: your command center for content creation."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("serve", help="Start Rudcon on this machine.")
    start.add_argument("--port", type=int, help="The port to listen on (default 8000).")
    start.add_argument(
        "--dev",
        action="store_true",
        help="For working on Rudcon itself: reload on code changes, accept the Vite dev server.",
    )
    commands.add_parser("backup", help="Back up your data now.")
    put_back = commands.add_parser(
        "restore", help="Put a backup back, with Rudcon stopped. What it replaces is kept."
    )
    put_back.add_argument("file", help="The backup, a rudcon-….zip file.")
    args = parser.parse_args(argv)
    if args.command == "serve":
        return serve(args.port, args.dev)
    if args.command == "backup":
        return back_up()
    if args.command == "restore":
        return restore(args.file)
    return 2


def back_up() -> int:
    try:
        made = backup.make()
    except RudconError as failure:
        print(failure.message, file=sys.stderr, flush=True)
        return 1
    print(f"Backed up to {made.path.resolve()}", flush=True)
    return 0


def restore(file: str) -> int:
    settings = get_settings()
    if not port_free(settings.host, settings.port):
        print("Stop Rudcon first (Ctrl+C where it runs), then restore.", file=sys.stderr,
              flush=True)  # fmt: skip
        return 1
    try:
        aside = backup.restore(Path(file))
    except RudconError as failure:
        print(failure.message, file=sys.stderr, flush=True)
        return 1
    print(f"Restored {file}. The data it replaced is in {aside.resolve()}.", flush=True)
    return 0


def run() -> None:
    sys.exit(main())
