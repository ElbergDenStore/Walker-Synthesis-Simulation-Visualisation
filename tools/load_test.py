"""Find out how many visitors the website can take: let some come at once, and measure what they meet.

Run on the machine of the website, against a website of its own with an empty data folder (docs/server.md,
"What it can take"):

    uv run --no-sync python -m tools.load_test http://127.0.0.1:8080 --visitors 20

Each visitor opens the first page, chooses for some seconds, asks for a search, waits on the page of the job
as a browser does until it names a number that is enough, and most of them also for the pictures. All go
through the proxy, each from an address of their own on this machine (tools/load_testing/browser.py), so every
limit is that of the real website.

A website that has already answered the same questions gives them again at once. So use a new data folder for
every run, and never the website that is in use: its visitors would wait, and its results be replaced.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime

from tools.load_testing.report import report
from tools.load_testing.server_use import ServerWatch, process_of_website
from tools.load_testing.visitors import visit_together


def main(arguments: Sequence[str] | None = None) -> int:
    """Run one test and print its report. Return 1 if there is no website, or somebody met an error."""
    options = _parser().parse_args(arguments)
    try:
        watch = ServerWatch(options.process or process_of_website())
    except LookupError as error:
        print(f"load_test: {error}. Name one with --process", file=sys.stderr)
        return 1
    print(f"{datetime.now(UTC):%Y-%m-%d %H:%M} UTC, {_how_busy('before')}", flush=True)
    watch.start()
    visits = visit_together(
        options.website, options.visitors, options.arrive_within, 60 * options.minutes, options.seed
    )
    use = watch.stop()
    print(report(visits, use, os.cpu_count() or 1))
    print(_how_busy("after"))
    return int(any(visit.ending == "error" for visit in visits))


def _how_busy(when: str) -> str:
    """Say how many programs wanted a processor lately. This includes the test itself and the website."""
    load = os.getloadavg()[0]
    return f"load of the machine {when}: {load:.1f} in the last minute, {os.cpu_count()} processors"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m tools.load_test", description=__doc__.partition("\n")[0])
    parser.add_argument(
        "website", help="its address as in a browser: that of the proxy, not of walkersim serve"
    )
    parser.add_argument("--visitors", type=int, default=20)
    parser.add_argument(
        "--arrive-within", type=float, default=60, metavar="SECONDS", help="when they come (default: 60)"
    )
    parser.add_argument(
        "--minutes", type=float, default=9, help="who has no result after so long leaves (default: 9)"
    )
    parser.add_argument("--seed", type=int, default=1, help="for the same questions again")
    parser.add_argument(
        "--process", type=int, metavar="NUMBER", help="of `walkersim serve`, if several are running"
    )
    return parser


if __name__ == "__main__":
    sys.exit(main())
