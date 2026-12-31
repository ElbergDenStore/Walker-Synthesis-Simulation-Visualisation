"""The command `walkersim serve`: run the website on this machine."""

import argparse
import fcntl
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import IO

from walkersim import gpu
from walkersim.web.job_log import show_log
from walkersim.web.settings import ServerSettings, load_settings

MAX_CONNECTIONS = 200
"""More visitors at the same moment are told to come back."""
SECONDS_TO_FINISH = 5
"""When the server stops, requests that take longer are cut off. Otherwise one slow visitor could keep it
running."""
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
        settings = load_settings(options.settings, is_public=options.public)
        if settings.device:
            gpu.device_index(settings.device)  # raises LookupError now, and not in every job
        if options.workers is not None:
            settings = replace(settings, num_workers=options.workers)
        options.data.mkdir(parents=True, exist_ok=True)
        lock = _lock(options.data)
    except (ValueError, LookupError, OSError) as error:
        print(f"walkersim serve: {error}", file=sys.stderr)
        return 1
    print(f"The website is at http://{options.host}:{options.port}  Stop it with Ctrl+C.", flush=True)
    _say_what_is_unusual(options, settings)
    show_log()
    with lock:
        uvicorn.run(
            create_app(options.data.resolve(), settings),
            host=options.host,
            port=options.port,
            log_level="warning",
            server_header=False,
            limit_concurrency=MAX_CONNECTIONS,
            timeout_graceful_shutdown=SECONDS_TO_FINISH,
            proxy_headers=False,  # `create_app` believes the one proxy that the settings name, and no other
        )
    return 0


def _say_what_is_unusual(options: argparse.Namespace, settings: ServerSettings) -> None:
    """Point out a combination of options that is probably a mistake."""
    if options.public and not settings.proxy_address:
        print(
            "No proxy_address is set, so a visitor is where the connection comes from. Behind a proxy that "
            "is the same for everybody, and they would share the limits of one (docs/server.md)."
        )
    if options.host not in ("127.0.0.1", "localhost", "::1") and not options.public:
        print(
            "Others can reach this server, and its limits are those of a laptop. For a public site: --public"
        )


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
        "--public", action="store_true", help="the limits of a site for everybody, in place of a laptop's"
    )
    parser.add_argument(
        "--settings", type=Path, metavar="FILE", help="TOML file with limits that differ from these"
    )
    return parser
