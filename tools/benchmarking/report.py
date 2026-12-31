"""What a benchmark leaves behind: a table for the reader, a JSON file for the archive, and the comparison of
two such files.
"""

import json
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tools.benchmarking.machine import describe_machine
from tools.benchmarking.measure import Timing

SMALLEST_REAL_CHANGE = 0.05
"""Two runs of the same code differ by up to this much even when the spread is small."""


def timing_table(timings: Sequence[Timing]) -> str:
    """Return the times as text, one line per case and number of threads."""
    lines = [f"{'case':20}{'threads':>7}{'best':>12}{'median':>12}{'spread':>8}{'quiet':>7}  verdict"]
    for timing in timings:
        start = f"{timing.case:20}{timing.num_threads:7}"
        if timing.problems:
            lines.append(f"{start}{'-':>12}{'-':>12}{'-':>8}{'-':>7}  {timing.verdict}")
            lines += [f"    {problem}" for problem in timing.problems]
            continue
        lines.append(
            f"{start}{milliseconds(timing.best_s):>12}{milliseconds(timing.median_s):>12}"
            f"{timing.spread:8.0%}{timing.num_quiet:4}/{len(timing.seconds):<2}  {timing.verdict}"
        )
    return "\n".join(lines)


def milliseconds(seconds: float) -> str:
    """Return a time in milliseconds with three significant digits, or as a whole number from 100 ms."""
    value = 1e3 * seconds
    return f"{value:.0f} ms" if value >= 100 else f"{value:.3g} ms"


def run_record(code: dict[str, Any], timings: Sequence[Timing], started: datetime) -> dict[str, Any]:
    """Return everything about one run of one checkout, for JSON. Runs with the same `started_utc` were
    measured in turns."""
    results = []
    for timing in timings:
        numbers = {} if timing.problems else {"best_s": timing.best_s, "median_s": timing.median_s}
        results.append({"verdict": timing.verdict} | numbers | asdict(timing))
    return {
        "started_utc": started.astimezone(UTC).isoformat(timespec="seconds"),
        "machine": describe_machine(),
        **code,
        "results": results,
    }


def write_record(record: dict[str, Any], path: Path) -> None:
    """Write the JSON file of a run."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def read_record(path: Path) -> dict[str, Any]:
    """Read it back."""
    return json.loads(path.read_text(encoding="utf-8"))


def comparison(before: dict[str, Any], after: dict[str, Any]) -> str:
    """Return a table of how much faster `after` is than `before`, case by case.

    A change is only called one if it is larger than the spread of both times and than 5 %, and if the machine
    was quiet: beside other programs, equal code has differed by a factor of 1.5 and more.
    """
    lines = [f"before: {_code(before)}", f"after:  {_code(after)}"]
    if before["started_utc"] != after["started_utc"]:
        lines.append("Not measured in turns: a change of the machine's own speed shows as a difference.")
    if before["machine"]["cpu"] != after["machine"]["cpu"]:
        lines.append("DIFFERENT MACHINES: the times cannot be compared.")
    if before["build"]["module_sha256"] == after["build"]["module_sha256"]:
        lines.append("Both used the same compiled module; only Python code can differ.")

    lines += ["", f"{'case':20}{'threads':>7}{'before':>12}{'after':>12}{'speed-up':>10}  verdict"]
    before_of = {(r["case"], r["num_threads"]): r for r in before["results"]}
    for new in after["results"]:
        old = before_of.get((new["case"], new["num_threads"]))
        if old is None:
            continue
        start = f"{new['case']:20}{new['num_threads']:7}"
        if old["problems"] or new["problems"]:
            wrong = " and ".join(name for name, r in (("before", old), ("after", new)) if r["problems"])
            lines.append(f"{start}{'-':>12}{'-':>12}{'-':>10}  WRONG RESULT {wrong}")
            continue
        speed_up = old["best_s"] / new["best_s"]
        lines.append(
            f"{start}{milliseconds(old['best_s']):>12}{milliseconds(new['best_s']):>12}{speed_up:9.2f}x"
            f"  {_change(old, new)}"
        )
    return "\n".join(lines)


def _change(old: dict[str, Any], new: dict[str, Any]) -> str:
    """Say in words whether two times differ."""
    if "machine busy" in (old["verdict"], new["verdict"]):
        return "cannot tell: machine busy"
    spread = max(result["median_s"] / result["best_s"] - 1 for result in (old, new))
    slower_s, faster_s = max(old["best_s"], new["best_s"]), min(old["best_s"], new["best_s"])
    if slower_s / faster_s - 1 <= max(spread, SMALLEST_REAL_CHANGE):
        return "no clear change"
    return "faster" if new["best_s"] < old["best_s"] else "SLOWER"


def _code(record: dict[str, Any]) -> str:
    """Say in one line which code a record measured."""
    commit = (record["git"]["commit"] or "unknown")[:10]
    changed = " with uncommitted changes" if record["git"]["dirty"] else ""
    return f"{commit}{changed}, {record['checkout']}, {record['build']['flags']}"
