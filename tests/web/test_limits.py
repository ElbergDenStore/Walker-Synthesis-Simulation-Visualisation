"""What a stranger may ask, and that whatever else they send is refused with a sentence."""

import dataclasses
import re
from pathlib import Path

import pytest

from tests.web.conftest import SMALL_SEARCH
from walkersim.config import SimulationConfig, SynthesisConfig, load_preset, preset_names, preset_path
from walkersim.config.toml_files import CONFIG_CLASSES
from walkersim.synthesis.candidates import candidate_grid
from walkersim.web.configuration_text import AnyConfig
from walkersim.web.field_notes import all_notes
from walkersim.web.limits import Refusal, check_configuration
from walkersim.web.search_cost import expected_seconds, num_designs_per_height
from walkersim.web.settings import ServerSettings, load_settings

SETTINGS = ServerSettings()
REPOSITORY = Path(__file__).parents[2]
SIMULATION = preset_path("default_walker_delta").read_text(encoding="utf-8")


def refusal_of(text: str, settings: ServerSettings = SETTINGS) -> str:
    with pytest.raises(Refusal) as refusal:
        check_configuration(text, settings)
    return str(refusal.value)


def test_a_search_is_accepted_and_written_again() -> None:
    checked = check_configuration(SMALL_SEARCH + "# <script>a comment</script>", SETTINGS)
    assert "script" not in checked.text
    again = check_configuration(checked.text, SETTINGS)
    assert (again.config, again.text) == (checked.config, checked.text)
    assert checked.work == expected_seconds(checked.config) > 0


@pytest.mark.parametrize("kind", ["delta", "star"])
def test_the_number_of_designs_is_that_of_the_grid(kind: str) -> None:
    config = check_configuration(SMALL_SEARCH.replace("delta", kind), SETTINGS).config
    assert num_designs_per_height(config) == len(candidate_grid(config))


@pytest.mark.parametrize("name", preset_names(SimulationConfig) + preset_names(SynthesisConfig))
def test_a_preset_is_accepted_or_refused_for_its_size(name: str) -> None:
    text = preset_path(name).read_text(encoding="utf-8")
    if name == "high_precision":  # 100 000 users for 48 hours
        assert "users times time steps" in refusal_of(text)
    else:
        assert check_configuration(text, SETTINGS).work > 0


def test_every_task_of_the_command_line_is_known_and_no_other() -> None:
    best_elevation = (REPOSITORY / "configs/best_elevation.toml").read_text(encoding="utf-8")
    assert check_configuration(best_elevation, SETTINGS).config.num_sats == 56
    for task, config_class in CONFIG_CLASSES.items():
        assert issubclass(config_class, AnyConfig) and task in all_notes()
    for wrong in ('task = "x"', "a = 1", "task = [1]"):
        assert "task is" in refusal_of(wrong)


def test_a_search_without_a_grid_gets_a_limit_of_planes_only_if_it_would_take_too_long() -> None:
    text = preset_path("greenland").read_text(encoding="utf-8")
    checked = check_configuration(text, SETTINGS)
    assert checked.config == load_preset("greenland") and not checked.has_plane_limit_of_site
    hurried = dataclasses.replace(SETTINGS, max_minutes=0.5, max_expected_minutes=1)
    large = text.replace("[59.8, 83.6]", "[0, 90]")
    checked = check_configuration(large, hurried)
    assert checked.has_plane_limit_of_site and checked.config.max_num_planes == 25
    message = refusal_of(large.replace("[1000]", "[200]"), hurried)
    assert "would probably take about" in message and "min_elevation_deg" in message


@pytest.mark.parametrize(
    ("setting", "value"),
    [("population_file", "/etc/passwd"), ("population_file", "x"), ("P618_table_file", "x")],
)
def test_no_file_may_be_named(setting: str, value: str) -> None:
    if setting == "population_file":
        users = 'kind = "equal_area"\nnum_ues = 500'
        by_population = f'kind = "population"\npeople_per_ue = 10\npopulation_file = "{value}"'
        assert users in SIMULATION
        text = SIMULATION.replace(users, by_population)
    else:
        text = SIMULATION.replace("[link]", f'[link]\nP618_table_file = "{value}"')
    message = refusal_of(text)
    assert setting in message and value not in message.split("names a file")[0].removeprefix(setting)


def test_a_mistake_is_refused_with_the_sentence_of_the_loader() -> None:
    assert "unknown key 'min_elevation'" in refusal_of(SMALL_SEARCH + "min_elevation = 3")
    assert "line 1" in refusal_of("this is no TOML")
    assert "Did you mean" in refusal_of(SMALL_SEARCH.replace("[1000, 1200]", "[1000000]"))


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("count = 3", "count = 1000000000000", "most that can be read"),
        ("[2, 4]", "[2, 1000000000000]", "most that can be read"),
        ("[2, 4]", f"[2, {'9' * 4000}]", "enormous number"),
        ("count = 3", "count = 9999", None),
        ("[2, 4]", "[2, 500]", "satellites in the largest design|designs at each orbit height"),
        (
            "[2, 4]\nsats_per_plane_range = [8, 12]",
            "[1, 1000]\nsats_per_plane_range = [1, 1000]",
            "satellites",
        ),
        ("[2, 4]\nsats_per_plane_range = [8, 12]", "[1, 70]\nsats_per_plane_range = [1, 70]", None),
        ("[1000, 1200]", "{ first = 500, last = 1200, count = 101 }", "101 orbit heights"),
    ],
)
def test_enormous_numbers_are_refused(old: str, new: str, expected: str | None) -> None:
    text = SMALL_SEARCH.replace(old, new)
    assert text != SMALL_SEARCH
    if expected is None:
        assert check_configuration(text, SETTINGS).work > 0
    else:
        assert any(part in refusal_of(text) for part in expected.split("|"))


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
@pytest.mark.parametrize("line", ["min_elevation_deg = 10", "[54.6, 57.8]", "first = 60"])
def test_what_is_no_number_is_refused(line: str, value: str) -> None:
    number = {"min_elevation_deg = 10": "10", "[54.6, 57.8]": "57.8", "first = 60": "60"}[line]
    refusal_of(SMALL_SEARCH.replace(line, line.replace(number, value)))


def test_a_sampled_search_with_impossible_certainty_is_refused() -> None:
    stage = "[detailed]\ncertainty = 0.99\nuncovered_area_fraction = {0}\nuncovered_time_fraction = {0}\n"
    sampled = SMALL_SEARCH.replace('"exact"', '"sampled"')
    assert "too large or too small" in refusal_of(sampled + stage.format("1e-12"))
    assert "users times time steps" in refusal_of(sampled + stage.format("1e-6"))


def test_a_simulation_that_is_too_large_is_refused_with_advice() -> None:
    assert "duration_s" in refusal_of(SIMULATION.replace("duration_s = 21600", "duration_s = 200_000_000"))
    assert "satellites" in refusal_of(SIMULATION.replace("num_planes = 4", "num_planes = 4000"))


def test_nesting_without_end_and_long_texts_are_refused() -> None:
    assert "nested" in refusal_of("a = " + "[" * 5000 + "]" * 5000)
    assert "longer than 20000 bytes" in refusal_of("# " + "ø" * 10_000)


def test_the_limits_come_from_the_settings_file(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    path.write_text("max_orbit_heights = 1\nmax_minutes = 5\n", encoding="utf-8")
    settings = load_settings(path)
    assert "2 orbit heights" in refusal_of(SMALL_SEARCH, settings)
    assert settings.max_minutes == 5
    for wrong in (
        "max_hours = 1",
        "max_minutes = 'all'",
        "num_workers = 1.5",
        "max_waiting = -1",
        "niceness = true",
    ):
        path.write_text(wrong, encoding="utf-8")
        with pytest.raises(ValueError, match="settings.toml"):
            load_settings(path)


def test_the_document_lists_every_setting_with_both_its_values() -> None:
    document = (Path(__file__).parents[2] / "docs/server.md").read_text(encoding="utf-8")
    rows = re.findall(
        r"^\| `(\w+)` \| ([\d_.]+|none|https://\S+) \| ([\d_.]*) \|", document, flags=re.MULTILINE
    )
    laptop = {
        name: "" if value == "none" else value if value.startswith("https") else float(value)
        for name, value, _ in rows
    }
    changed = {name: float(value) for name, _, value in rows if value}
    assert laptop == dataclasses.asdict(ServerSettings())
    assert laptop | changed == dataclasses.asdict(load_settings(is_public=True))


def test_a_file_of_the_owner_goes_before_the_public_settings(tmp_path: Path) -> None:
    path = tmp_path / "settings.toml"
    path.write_text('max_waiting = 7\nproxy_address = "::1"\n', encoding="utf-8")
    settings = load_settings(path, is_public=True)
    assert (settings.max_waiting, settings.proxy_address) == (7, "::1")
    assert settings.max_minutes == load_settings(is_public=True).max_minutes < ServerSettings().max_minutes
    for wrong in (
        'proxy_address = "*"',
        'proxy_address = "10.0.0.0/8"',
        "proxy_address = 1",
        "max_minutes = nan",
        'paper_address = "javascript:alert(1)"',
        'repository_address = "example.org/program"',
    ):
        path.write_text(wrong, encoding="utf-8")
        with pytest.raises(ValueError, match="settings.toml"):
            load_settings(path)


def test_the_time_in_a_refusal_is_the_one_after_which_a_search_is_stopped() -> None:
    """It named 120 minutes, where the page of the same search says 25."""
    text = preset_path("greenland").read_text(encoding="utf-8").replace("[59.8, 83.6]", "[0, 90]")
    said = refusal_of(
        text.replace("[1000]", "[200]").replace("min_elevation_deg = 20", "min_elevation_deg = 50")
    )
    assert "too long for this website: it would be stopped after 25 minutes." in said and "120" not in said


def test_a_checked_search_is_a_search() -> None:
    assert isinstance(check_configuration(SMALL_SEARCH, SETTINGS).config, SynthesisConfig)
