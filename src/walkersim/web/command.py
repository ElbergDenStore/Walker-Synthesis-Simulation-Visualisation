"""The command `walkersim serve`: run the website on this machine."""

import argparse
import fcntl
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import IO

from walkersim.web.settings import load_settings

MAX_CONNECTIONS = 200
"""More visitors at the same moment are told to come back."""
HOW_TO_INSTALL = (
    "walkersim serve needs FastAPI, Jinja2 and uvicorn. Install them with: uv sync --extra web, or "
    "pip install 'walkersim[web]'"
)


def main(arguments: Sequence[str] | None = None) -> int:
    """Run `walkersim serve` with the arguments after that word, until it is stopped with Ctrl+C."""
    options = _parser().parse_args(arguments)
    try:
        import uvicorn

        from walkersim.web.app import create_app
    except ModuleNotFoundError as error:
        if (error.name or "").startswith("walkersim"):
            raise
        print(f"{HOW_TO_INSTALL} (missing: {error.name})", file=sys.stderr)
        return 1
    try:
        settings = load_settings(options.settings)
        if options.workers is not None:
            settings = replace(settings, num_workers=options.workers)
        options.data.mkdir(parents=True, exist_ok=True)
        lock = _lock(options.data)
    except (ValueError, OSError) as error:
        print(f"walkersim serve: {error}", file=sys.stderr)
        return 1
    print(f"The website is at http://{options.host}:{options.port}  Stop it with Ctrl+C.", flush=True)
    with lock:
        uvicorn.run(
            create_app(options.data.resolve(), settings),
            host=options.host,
            port=options.port,
            log_level="warning",
            server_header=False,
            limit_concurrency=MAX_CONNECTIONS,
        )
    return 0


def _lock(data: Path) -> IO[str]:
    """Make sure that no other server works with the same folder: both would run the same jobs."""
    lock = open(data / "server.lock", "w", encoding="utf-8")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        lock.close()
        raise ValueError(f"another server uses {data}. Give this one its own with --data DIR") from error
    return lock


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="walkersim serve",
        description="Run the website: searches for the smallest constellation from a browser, with a queue "
        "(docs/server.md).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="address to listen on; the default is reached from this machine only",
    )
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--data",
        type=Path,
        default=Path("runs/website"),
        metavar="DIR",
        help="folder for the jobs and their results (default: runs/website)",
    )
    parser.add_argument(
        "--workers", type=int, metavar="N", help="jobs that run at the same time (default: from the settings)"
    )
    parser.add_argument(
        "--settings", type=Path, metavar="FILE", help="TOML file with the limits of this server"
    )
    return parser
