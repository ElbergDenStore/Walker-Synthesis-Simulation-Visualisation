"""The benchmark refuses a wrong result, whatever its speed, and says when a time cannot be trusted."""

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from tools import benchmark
from tools.benchmarking import checks, machine, worker
from tools.benchmarking.cases import CASES, Case
from tools.benchmarking.checks import EXPECTED_FOLDER, Near, Same, counts, differences, measurements
from tools.benchmarking.measure import Patience, Timing, measure
from tools.benchmarking.report import comparison, milliseconds, timing_table


class WorkerInThisProcess:
    """Stands in for a worker process, so that a test can hand it a case that is not in the registry."""

    def __init__(self, case: Case) -> None:
        self.case = case

    def ask(self, case: str, num_threads: int, num_calls: int = 1) -> dict[str, Any]:
        assert case == self.case.name
        return worker.run_case(self.case, num_threads, num_calls)


def fake_case(counted: int, measured: float) -> Case:
    """A case that returns the two numbers at once. The right ones are 42 and 1.5."""
    return Case(
        name="fake",
        what="two numbers",
        prepare=lambda: lambda num_threads: (counted, measured),
        describe=lambda result: {"counted": Same(result[0]), "measured": Near([result[1]], 1e-3)},
    )


def measure_fake(case: Case, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Timing:
    monkeypatch.setattr(checks, "EXPECTED_FOLDER", tmp_path)
    monkeypatch.setattr("tools.benchmarking.measure.MIN_REPEAT_s", 1e-4)
    checks.write_expected("fake", {"counted": Same(42), "measured": Near([1.5], 1e-3)})
    (timing,) = measure([WorkerInThisProcess(case)], case, 1, num_repeats=3, patience=Patience(0))
    return timing


def test_a_right_result_is_timed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    timing = measure_fake(fake_case(42, 1.5005), monkeypatch, tmp_path)

    assert timing.problems == []
    assert len(timing.seconds) == 3


@pytest.mark.parametrize(("counted", "measured"), [(41, 1.5), (42, 1.502), (42, math.nan)])
def test_a_wrong_result_gets_no_time(
    counted: int, measured: float, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    timing = measure_fake(fake_case(counted, measured), monkeypatch, tmp_path)

    assert len(timing.problems) == 1
    assert timing.seconds == []
    assert "WRONG RESULT" in timing_table([timing])


def test_a_case_without_stored_numbers_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(checks, "EXPECTED_FOLDER", tmp_path)

    assert differences({"counted": Same(42)}, checks.read_expected("new"))


def test_every_case_has_stored_numbers_and_every_file_a_case() -> None:
    assert {path.stem for path in EXPECTED_FOLDER.iterdir()} == {case.name for case in CASES}


def expected_from(description: checks.Description) -> dict[str, Any]:
    return json.loads(json.dumps({name: quantity.value for name, quantity in description.items()}))


def test_a_change_of_one_count_shows() -> None:
    right = np.arange(1000)
    wrong = right.copy()
    wrong[[3, 4]] = wrong[[4, 3]]

    assert not differences(counts("n", right), expected_from(counts("n", right)))
    assert differences(counts("n", wrong), expected_from(counts("n", right)))


def test_one_wrong_measurement_among_many_shows() -> None:
    right = np.random.default_rng(1).uniform(0, 7e6, 100_000)
    rounded_otherwise = right + 1e-6
    one_is_wrong = right.copy()
    one_is_wrong[777] += 10
    one_is_missing = right.copy()
    one_is_missing[777] = np.nan

    expected = expected_from(measurements("x", right, 1e-5))
    assert not differences(measurements("x", rounded_otherwise, 1e-5), expected)
    assert differences(measurements("x", one_is_wrong, 1e-5), expected)
    assert differences(measurements("x", one_is_missing, 1e-5), expected)


def test_disturbed_repeats_are_ignored_if_enough_were_quiet() -> None:
    timing = Timing("x", 1, seconds=[1.0, 1.01, 1.02, 3.0], other_cpus=[0, 0.1, 0, 2.5])
    assert timing.median_s == 1.01
    assert timing.verdict == "ok"

    timing = Timing("x", 1, seconds=[1.0, 1.01, 1.02], other_cpus=[0, 2, 2])
    assert timing.verdict == "machine busy"

    timing = Timing("x", 1, seconds=[1.0, 1.5, 1.6], other_cpus=[0, 0, 0])
    assert timing.verdict == "unsteady"


def test_a_time_is_written_with_three_digits() -> None:
    assert [milliseconds(s) for s in (4.3904, 0.0274, 1.573e-3, 3.21e-5)] == [
        "4390 ms",
        "27.4 ms",
        "1.57 ms",
        "0.0321 ms",
    ]


def record(best_s: float, median_s: float, problems: list[str], verdict: str = "ok") -> dict[str, Any]:
    """The parts of a JSON file that a comparison reads."""
    result = {"case": "x", "num_threads": 1, "best_s": best_s, "median_s": median_s}
    return {
        "started_utc": "2026-12-31T00:00:00+00:00",
        "machine": {"cpu": "a"},
        "git": {"commit": "abc", "dirty": False},
        "checkout": "/somewhere",
        "build": {"module_sha256": "1", "flags": "-O3"},
        "results": [result | {"problems": problems, "verdict": verdict}],
    }


@pytest.mark.parametrize(
    ("after", "verdict"),
    [
        (record(0.5, 0.51, []), "2.00x  faster"),
        (record(2.0, 2.02, []), "0.50x  SLOWER"),
        (record(0.97, 0.98, []), "no clear change"),
        (record(0.8, 1.2, []), "no clear change"),  # the spread is larger than the gain
        (record(0.5, 0.51, [], "machine busy"), "cannot tell"),
        (record(0.1, 0.1, ["the gap is another one"]), "WRONG RESULT after"),
    ],
)
def test_comparison_names_only_clear_changes(after: dict[str, Any], verdict: str) -> None:
    assert verdict in comparison(record(1.0, 1.02, []), after)


def test_the_command_measures_a_real_case_and_writes_its_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    lock = machine.only_benchmark_running
    monkeypatch.setattr(benchmark, "only_benchmark_running", lambda: lock(tmp_path / "lock"))
    output = tmp_path / "run.json"

    exit_code = benchmark.main(
        ["run", "stage-1-fail", "--repeats", "2", "--patience-s", "0", "--output", str(output)]
    )

    assert exit_code == 0
    assert "stage-1-fail" in capsys.readouterr().out
    written = json.loads(output.read_text())
    assert written["results"][0]["best_s"] > 0
    assert written["build"]["flags"] != "unknown"
    assert Path(written["checkout"]) == benchmark.CHECKOUT
