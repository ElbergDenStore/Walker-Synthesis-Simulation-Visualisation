"""The load test measures what a visitor meets: a result, a refusal, or an error, each told apart."""

import random
import subprocess
import sys
from pathlib import Path

import pytest

from tests.web.conftest import running_server
from tools import load_test
from tools.load_testing import visitors
from tools.load_testing.browser import Answer
from tools.load_testing.report import report
from tools.load_testing.searches import HEAVIEST, random_answers
from tools.load_testing.server_use import ServerUse, ServerWatch
from tools.load_testing.visitors import Visit, visit_together
from walkersim.web.choices import HEIGHT_CHOICES, PLANES_CHOICES, VIEW_CHOICES
from walkersim.web.form import read_answers

QUICK = {
    "places": "",
    "south_deg": "54",
    "north_deg": "57",
    "view": "open",
    "height": "higher",
    "arrangement": "delta",
    "planes": "own",
    "most_planes": "4",
    "lowest_inclination_deg": "60",
    "highest_inclination_deg": "70",
}


@pytest.fixture
def quick_visitors(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the visitors ask at once, for a search of a few seconds, and stay until the last picture."""
    monkeypatch.setattr(visitors, "SECONDS_TO_CHOOSE", (0.0, 0.1))
    monkeypatch.setattr(visitors, "SHARE_THAT_WAITS_FOR_PICTURES", 1.0)
    monkeypatch.setattr(visitors, "random_answers", lambda chance: QUICK)


def test_visitors_get_their_results(
    quick_visitors: None, tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    with running_server(tmp_path) as (port, server):
        options = ["--visitors", "2", "--arrive-within", "0", "--minutes", "2", "--process", str(server.pid)]
        assert load_test.main([f"http://127.0.0.1:{port}", *options]) == 0
    printed = capsys.readouterr().out
    assert "2 got a result" in printed
    assert "from 1 jobs" in printed  # both asked the same
    assert "nobody" not in printed  # there are times for the number and for the pictures


def test_a_visitor_sees_the_number_and_then_loads_the_pictures(quick_visitors: None, tmp_path: Path) -> None:
    with running_server(tmp_path) as (port, _):
        (visit,) = visit_together(f"http://127.0.0.1:{port}", 1, arrive_within_s=0, max_s=120, seed=1)
    assert visit.ending == "answered", visit.reason
    assert 0 < visit.number_after_s < visit.pictures_after_s
    loaded = [answer.address for answer in visit.answers if answer.address.endswith(".png")]
    assert len(loaded) == len(set(loaded)) >= 2


def test_a_refusal_is_no_error_and_an_unfinished_visit_is_told(quick_visitors: None, tmp_path: Path) -> None:
    full = tmp_path / "settings.toml"
    full.write_text("max_waiting = 0\n", encoding="utf-8")
    with running_server(tmp_path / "full", "--settings", str(full)) as (port, _):
        (visit,) = visit_together(f"http://127.0.0.1:{port}", 1, arrive_within_s=0, max_s=60, seed=1)
    assert visit.ending == "refused"
    assert visit.reason == "429: The queue is full: N jobs are waiting. Please try again later."
    with running_server(tmp_path / "slow") as (port, _):
        (visit,) = visit_together(f"http://127.0.0.1:{port}", 1, arrive_within_s=0, max_s=0, seed=1)
    assert (visit.ending, visit.job[:6]) == ("unfinished", "/jobs/")


def test_no_website_is_an_error(quick_visitors: None) -> None:
    (visit,) = visit_together("http://127.0.0.1:1", 1, arrive_within_s=0, max_s=0, seed=1)
    assert visit.ending == "error" and "refused" in visit.reason


def test_the_visitors_use_every_choice_of_the_first_page() -> None:
    chance = random.Random(1)
    asked = [random_answers(chance) for _ in range(500)]
    for fields in asked:
        read_answers(fields)  # which refuses what the page does not offer
    assert {fields["view"] for fields in asked} == {choice.key for choice in VIEW_CHOICES}
    assert {fields["height"] for fields in asked} == {choice.key for choice in HEIGHT_CHOICES}
    assert {fields["planes"] for fields in asked} == {choice.key for choice in PLANES_CHOICES}
    assert 0 < sum(fields["in_view"] == "two" for fields in asked) < 100
    assert 0 < sum(fields["question"] == "elevation" for fields in asked) < 200
    assert any(fields.items() >= HEAVIEST.items() for fields in asked)


def test_what_a_job_used_counts_also_after_its_end() -> None:
    use_both = "x = bytearray(b'x' * 200_000_000)\nimport time\nwhile time.process_time() < 2.5: pass"
    website = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {use_both!r}]); input()"
    process = subprocess.Popen([sys.executable, "-c", website], stdin=subprocess.PIPE)
    try:
        watch = ServerWatch(process.pid)
        watch.start()
        with pytest.raises(subprocess.TimeoutExpired):
            process.wait(8)
        use = watch.stop()
    finally:
        process.kill()
        process.wait()
    assert use.jobs_cpu_s > 1.5 and use.website_cpu_s < 0.5
    assert 0.2 <= use.memory_GB < 0.4 and use.website_memory_GB < 0.1


def test_the_report_counts_each_kind_of_end() -> None:
    page = [Answer("/", 200, "", "", 0.010), Answer("/jobs/a", 429, "", "", 0.030)]
    visits = [
        Visit("answered", number_after_s=number_s, pictures_after_s=pictures_s, job="/jobs/a", answers=page)
        for number_s, pictures_s in ((10.0, 15.0), (20.0, None), (90.0, 99.0))
    ]
    visits += [Visit("refused", "429: full"), Visit("refused", "429: full"), Visit("unfinished")]
    text = report(visits, ServerUse(60.0, 0.6, 119.4, 0.1, 1.5), num_processors=4)
    for expected in (
        "3 got a result",
        "2 were refused",
        "2 x 429: full",
        "1 were still waiting",
        "3.0 a minute, from 1 jobs",
        "number: median 20, 90 % below 90, longest 90 s",
        "picture: median 99, 90 % below 99, longest 99 s",
        "3 got 429, 0 no answer",
        "2.00 of 4, the website itself 0.01 (100.0 ms",
    ):
        assert expected in text, text
