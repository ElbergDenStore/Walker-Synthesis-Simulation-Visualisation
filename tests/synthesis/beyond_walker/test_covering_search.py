import math
import multiprocessing
import os
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from walkersim.exact_coverage.exact_check import ZoneRequirement, check_exactly
from walkersim.exact_coverage.locked_shells import TrackShell, locked_partner_deg
from walkersim.exact_coverage.region_check import Region, worst_point_of_region
from walkersim.geometry.repeating_track import RepeatingTrack
from walkersim.synthesis.beyond_walker import smallest_irregular
from walkersim.synthesis.beyond_walker.bands_and_tracks import band_problem, shortest_shifts, track_problem
from walkersim.synthesis.beyond_walker.check_and_repair import closed
from walkersim.synthesis.beyond_walker.choose_copies import CopyChooser
from walkersim.synthesis.beyond_walker.covering_problem import Copies, CoveringProblem
from walkersim.synthesis.beyond_walker.descent import minimize
from walkersim.synthesis.beyond_walker.flown_check import uncovered_samples_of
from walkersim.synthesis.beyond_walker.irregular_search import Effort, search_on_track
from walkersim.synthesis.beyond_walker.push_apart import push_apart
from walkersim.synthesis.regional.designs import RegionalWalker

TRACK = RepeatingTrack(12)
PLACE = Region((55.0, 55.0), (10.0, 10.0), 20.0)
BOX = Region((-45.0, -36.0), (166.0, 172.0), 20.0)


def two_shells(sats_per_train: int) -> CoveringProblem:
    lower = TrackShell(RepeatingTrack(13), 55.0)
    higher = TrackShell(TRACK, locked_partner_deg(lower, TRACK))
    return track_problem(BOX, [lower, higher], sats_per_train, 3.0)


PROBLEMS = {
    "band": band_problem(Region((54.6, 57.8), (0.0, 0.0), 25.0), 1217e3, 64.0, (4, 3, 3), 3.0),
    "track": track_problem(BOX, [TrackShell(TRACK, 50.0)], 4, 3.0),
    "two shells": two_shells(5),
}


@pytest.mark.parametrize("name", PROBLEMS)
def test_a_shifted_copy_serves_a_place_when_the_sets_say_so(name):
    """The sets are calculated for the first moment. Here a copy is really moved and looked at later."""
    problem = PROBLEMS[name]
    _, num_places, num_rows, num_steps = problem.is_covered.shape
    random = np.random.default_rng(0)
    for _ in range(40):
        kind, place, row, step = (int(random.integers(count)) for count in problem.is_covered.shape)
        later_row, later_step = int(random.integers(num_rows)), int(random.integers(num_steps))
        nodes, phases = problem.shift(np.array([later_row / num_rows]), np.array([later_step / num_steps]))
        latitude, longitude = problem.places[place]
        pattern = problem.pattern(problem.orbits(problem.copies_at([(kind, row, step)])))
        margin = problem.margins(pattern, np.array([[latitude, longitude - nodes[0], phases[0]]]))[0]
        if abs(margin) > 1e-6:
            expected = problem.is_covered[
                kind, place, (row + later_row) % num_rows, (step + later_step) % num_steps
            ]
            assert (margin >= 0) == expected


def test_one_copy_of_a_walker_delta_is_that_delta():
    problem = band_problem(Region((54.6, 57.8), (0.0, 0.0), 25.0), 1217e3, 64.69, (37, 1, 34), 3.0)
    orbits = problem.orbits(Copies(np.array([0]), np.array([0.3]), np.array([1.1])))
    walker = RegionalWalker(RepeatingTrack(13), 37, 1, 34, 64.69, 0.0)
    exact = check_exactly(walker.as_band_design(), ZoneRequirement((54.6, 57.8), 25.0))
    assert math.degrees(problem.proof(orbits).lower_bound) == pytest.approx(
        exact.margin_lower_bound_deg, abs=0.02
    )


def test_the_shortest_shifts_lead_to_the_same_places_as_the_first_ones():
    first, second = (18.0, 162.0), (0.0, 360.0)
    short, long = shortest_shifts(first, second)
    assert abs(short[0] * long[1] - short[1] * long[0]) == pytest.approx(18 * 360)
    assert math.hypot(*long) < 130
    for shift in (short, long):
        number = shift[0] / first[0]
        assert number == pytest.approx(round(number))
        rest = (shift[1] - number * first[1]) / second[1]
        assert rest == pytest.approx(round(rest), abs=1e-9)


def test_the_choice_covers_as_much_of_the_grid_as_it_says():
    problem = PROBLEMS["two shells"]
    choice = CopyChooser(problem).choose([0, 0, 1, 1], 50, np.random.default_rng(1))
    assert sorted(problem.copies_at(choice.copies).shells) == [0, 0, 1, 1]
    covered = np.zeros(problem.is_covered.shape[1:], dtype=bool)
    for kind, row, step in choice.copies:
        covered |= np.roll(problem.is_covered[kind], (-row, -step), axis=(1, 2))
    assert 1 - covered.mean() == pytest.approx(choice.share_open)


def test_pushing_closes_gaps_and_the_margin_is_that_of_the_exact_check():
    problem = track_problem(PLACE, [TrackShell(TRACK, 68.0)], 6, 1.5)
    choice = CopyChooser(problem).choose([0] * 4, 50, np.random.default_rng(0))
    before = problem.copies_at(choice.copies)
    pushed = push_apart(problem, before)
    after = worst_point_of_region(
        pushed.problem.orbits(pushed.copies), TRACK, PLACE, sats_per_track=6, tolerance_deg=1e-3
    )
    first = worst_point_of_region(problem.orbits(before), TRACK, PLACE, sats_per_track=6)
    assert pushed.is_finished
    assert after.margin > max(first.margin, 0)
    assert math.radians(pushed.margin_deg) == pytest.approx(after.margin, abs=math.radians(0.1))


def test_an_irregular_design_is_found_for_a_place_and_covers_it():
    """22 satellites are the smallest Walker constellation for the band of this place at this height."""
    search = search_on_track(TRACK, PLACE, [64.0, 66.0, 68.0, 70.0], Effort(num_choices=60))
    design, margin_deg = search.with_sats(20)
    assert design.num_sats == 20
    assert design.margin_deg == margin_deg > 0
    worst = worst_point_of_region(design.orbits, TRACK, PLACE)
    assert math.degrees(worst.margin) >= margin_deg
    assert uncovered_samples_of(design.orbits, [TRACK.days_per_turn] * 20, TRACK.turns, PLACE) == 0


def test_a_search_that_fails_says_how_deep_the_gap_of_its_best_try_is():
    """18 satellites are the lower bound of this place, and 19 were never found."""
    search = search_on_track(TRACK, PLACE, [68.0], Effort(num_choices=8, num_pushed=3, num_kicks=2))
    design, margin_deg = search.with_sats(18)
    assert design is None
    assert -10 < margin_deg < 0


def test_the_exact_check_repairs_a_small_gap_and_gives_up_a_large_one():
    problem = track_problem(PLACE, [TrackShell(TRACK, 68.0)], 6, 1.5)
    choice = CopyChooser(problem).choose([0] * 4, 50, np.random.default_rng(0))
    pushed = push_apart(problem, problem.copies_at(choice.copies))
    found = closed(pushed)
    assert found.covers
    assert found.margin == pytest.approx(
        problem.proof(found.pushed.problem.orbits(found.pushed.copies)).lower_bound, abs=math.radians(0.01)
    )
    answers = []

    def doubtful_at_first(orbits):
        worst = problem.proof(orbits)
        answers.append(worst if answers else replace(worst, lower_bound=-1e-4, margin=-1e-4))
        return answers[-1]

    doubted = closed(pushed._replace(problem=replace(pushed.problem, proof=doubtful_at_first)))
    assert len(answers) == 2  # asked again after a repair
    assert doubted.margin == answers[1].lower_bound >= 0
    too_few = track_problem(PLACE, [TrackShell(TRACK, 68.0)], 15, 1.5)
    bad = push_apart(too_few, too_few.copies_at([(0, 0, 0)]))._replace(margin_deg=0.0, is_finished=True)
    assert not closed(bad).covers


def test_sizes_are_tried_downwards_until_the_lower_bound():
    asked = []

    class Search:
        def with_sats(self, num_sats, seed=0):
            asked.append((num_sats, seed))
            design = SimpleNamespace(way="", margin_deg=0.1) if num_sats == 8 else None
            return design, 0.1 if design else -0.2

    design, gaps_deg = smallest_irregular._downwards(Search(), 10, 7, lambda text: None)
    assert design is not None
    assert gaps_deg == {9: -0.2, 7: -0.2}
    assert asked == [(9, 0), (9, 1), (9, 2), (8, 0), (7, 0), (7, 1), (7, 2)]


def test_the_optimiser_finds_the_bottom_of_a_bent_valley():
    def rosenbrock(at):
        x, y = at
        value = (1 - x) ** 2 + 100 * (y - x * x) ** 2
        return value, np.array([-2 * (1 - x) - 400 * x * (y - x * x), 200 * (y - x * x)])

    assert minimize(rosenbrock, np.array([-1.2, 1.0]), 200) == pytest.approx([1, 1], abs=1e-3)


def _num_threads_after_a_search(queue) -> None:
    before = len(os.listdir("/proc/self/task"))
    search_on_track(TRACK, PLACE, [68.0], Effort(num_choices=5, num_pushed=2)).with_sats(20)
    queue.put(len(os.listdir("/proc/self/task")) - before)


def test_the_search_leaves_no_threads_running():
    context = multiprocessing.get_context("spawn")
    queue = context.Queue()
    process = context.Process(target=_num_threads_after_a_search, args=(queue,))
    process.start()
    num_more = queue.get(timeout=120)
    process.join()
    assert num_more == 0
