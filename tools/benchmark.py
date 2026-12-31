"""Measure how fast the simulation and the search are, and check that their results are still right.

    make benchmark                                          every case: a table, a file in runs/benchmarks/
    python -m tools.benchmark run search-1040km coverage    only these cases
    python -m tools.benchmark run --against ../other        this checkout and another one, in turns
    python -m tools.benchmark compare before.json after.json
    python -m tools.benchmark list

(Put `uv run --no-sync` before `python`.) docs/performance.md explains how to read the output. The cases are
in tools/benchmarking/cases.py, the expected results in tools/benchmarking/expected/.

    python -m tools.benchmark write-expected CASE

stores the present result of a case as the right one. That is allowed for a new case, and after a change of
the results that has its row in PLAN.md or docs/deviations.md. It is never allowed as part of making something
faster: if a faster version fails the check, the faster version is wrong.
"""

import argparse
import os
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tools.benchmarking.cases import CASES, Case
from tools.benchmarking.checks import write_expected
from tools.benchmarking.machine import only_benchmark_running
from tools.benchmarking.measure import Patience, measure
from tools.benchmarking.report import comparison, read_record, run_record, timing_table, write_record
from tools.benchmarking.worker import Worker

CHECKOUT = Path(__file__).parents[1]
RECORD_FOLDER = CHECKOUT / "runs/benchmarks"


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command; return 1 if a result was wrong."""
    options = build_parser().parse_args(arguments)
    if options.command == "compare":
        print(comparison(read_record(options.before), read_record(options.after)))
    elif options.command == "list":
        print("\n".join(f"{case.name:20}{case.what}" for case in CASES))
    elif options.command == "write-expected":
        for case in options.cases:
            print(f"wrote {write_expected(case.name, case.describe(case.prepare()(1)))}")
    else:
        checkouts = [CHECKOUT] if options.against is None else [options.against, CHECKOUT]
        cases = options.cases or CASES
        records = run(checkouts, cases, options.repeats, options.patience_s, options.output)
        return int(any(result["problems"] for record in records for result in record["results"]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Return the parser of the command line."""
    parser = argparse.ArgumentParser(prog="python -m tools.benchmark", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    run_command = commands.add_parser("run", help="measure and check cases")
    run_command.add_argument("cases", nargs="*", type=case_named, help="default: all")
    run_command.add_argument("--against", type=Path, metavar="CHECKOUT", help="another one, already built")
    run_command.add_argument("--repeats", type=int, default=10)
    run_command.add_argument(
        "--patience-s", type=float, default=120, help="longest wait for a quiet machine, over the whole run"
    )
    run_command.add_argument("--output", type=Path, metavar="FILE", help="the JSON file of this checkout")

    compare_command = commands.add_parser("compare", help="compare the JSON files of two runs")
    compare_command.add_argument("before", type=Path)
    compare_command.add_argument("after", type=Path)

    commands.add_parser("list", help="name the cases")
    expected_command = commands.add_parser("write-expected", help="see the top of tools/benchmark.py first")
    expected_command.add_argument("cases", nargs="+", type=case_named)
    return parser


def case_named(name: str) -> Case:
    """Return a case by its name, for the command line."""
    for case in CASES:
        if case.name == name:
            return case
    raise argparse.ArgumentTypeError(f"no case {name!r}; `python -m tools.benchmark list` names them")


def run(
    checkouts: Sequence[Path], cases: Sequence[Case], num_repeats: int, patience_s: float, output: Path | None
) -> list[dict[str, Any]]:
    """Measure the cases for every checkout, print the tables and write one JSON file per checkout.

    `output` is the file of the last checkout; by default all get a name from the date and the commit.
    """
    workers = [Worker(checkout) for checkout in checkouts]
    timings_of_worker = [[] for _ in workers]
    with only_benchmark_running():
        started = datetime.now(UTC)
        patience = Patience(patience_s)
        for case in cases:
            for num_threads in thread_counts(case):
                print(f"measuring {case.name}, {num_threads} thread(s)", file=sys.stderr, flush=True)
                measured = measure(workers, case, num_threads, num_repeats, patience)
                for timings, timing in zip(timings_of_worker, measured, strict=True):
                    timings.append(timing)
    for worker in workers:
        worker.close()

    records = []
    for worker, timings in zip(workers, timings_of_worker, strict=True):
        record = run_record(worker.code, timings, started)
        records.append(record)
        commit = (record["git"]["commit"] or "unknown")[:10]
        path = RECORD_FOLDER / f"{started:%Y%m%d-%H%M%S}-{len(records)}-{commit}.json"
        if output is not None and len(records) == len(checkouts):
            path = output
        write_record(record, path)
        print(f"\n{record['checkout']}\n\n{timing_table(timings)}\n\nwritten to {path}")
    if len(records) == 2:
        print(f"\n{comparison(*records)}")
    return records


def thread_counts(case: Case) -> list[int]:
    """Return the numbers of threads to measure a case with: one, and as many as there are processors."""
    num_cpus = os.cpu_count() or 1
    return [1, num_cpus] if case.uses_threads and num_cpus > 1 else [1]


if __name__ == "__main__":
    sys.exit(main())
