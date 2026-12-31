"""The table [backhaul] of a configuration file: what it requires, and which mistakes are refused."""

from dataclasses import replace
from pathlib import Path

import pytest

from walkersim.config import (
    BackhaulConfig,
    GroundStationConfig,
    InterSatelliteLinkConfig,
    load_config,
    load_preset,
    save_config,
)
from walkersim.config.backhaul import describe_backhaul, service_requirement

EXAMPLE = Path(__file__).parents[2] / "configs/arctic_ground_stations.toml"
STATION = GroundStationConfig(name="Kiruna", latitude_deg=67.9, longitude_deg=21.1)


def test_the_configuration_says_the_requirement() -> None:
    through_links = load_config(EXAMPLE).backhaul
    assert service_requirement(None) == "users_only"
    assert service_requirement(BackhaulConfig(ground_stations=(STATION,))) == "ground_station_in_view"
    assert service_requirement(through_links) == "ground_station_through_links"


def test_the_defaults_are_those_of_the_plan() -> None:
    assert STATION.min_elevation_deg == 10
    links = InterSatelliteLinkConfig()
    assert (links.topology, links.min_grazing_altitude_m) == ("grid", 80e3)
    assert (links.max_range_m, links.max_num_hops) == (None, None)
    assert all(load_preset(name).backhaul is None for name in ("regional_delta", "default_walker_star"))


def test_an_empty_table_of_links_means_the_defaults(tmp_path: Path) -> None:
    text = EXAMPLE.read_text(encoding="utf-8")
    start = text.index("[backhaul.inter_satellite_links]\n")
    path = tmp_path / "links.toml"
    path.write_text(text[:start] + "[backhaul.inter_satellite_links]\n", encoding="utf-8")
    assert load_config(path).backhaul.inter_satellite_links == InterSatelliteLinkConfig()


def test_a_search_keeps_its_backhaul(tmp_path: Path) -> None:
    links = InterSatelliteLinkConfig(topology="all_in_view", max_range_m=5e6, max_num_hops=3)
    config = replace(
        load_preset("regional_delta"),
        verification="sampled",
        backhaul=BackhaulConfig(ground_stations=(STATION, STATION), inter_satellite_links=links),
    )
    save_config(config, tmp_path / "search.toml")
    assert load_config(tmp_path / "search.toml") == config


def test_the_description_has_every_setting_that_changes_the_result() -> None:
    low = replace(STATION, min_elevation_deg=5)
    links = InterSatelliteLinkConfig(topology="all_in_view", max_range_m=5e6, max_num_hops=3)
    assert describe_backhaul(BackhaulConfig(ground_stations=(STATION,))) == "1 Ground Station at 10°"
    assert describe_backhaul(BackhaulConfig(ground_stations=(STATION, low), inter_satellite_links=links)) == (
        "2 Ground Stations at 5° to 10°, All Links above 80 km, up to 5000 km Long, at Most 3 Hops"
    )


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda: BackhaulConfig(ground_stations=()), "at least one ground station"),
        (lambda: replace(STATION, latitude_deg=91), "latitude_deg is 91"),
        (lambda: replace(STATION, min_elevation_deg=90), "min_elevation_deg is 90"),
        (lambda: InterSatelliteLinkConfig(topology="ring"), "topology is 'ring'"),
        (lambda: InterSatelliteLinkConfig(max_num_hops=0), "max_num_hops is 0"),
        (
            lambda: InterSatelliteLinkConfig(min_grazing_altitude_m=-1),
            "min_grazing_altitude_m = -1 is -1 m, expected 0, or 1 km to",
        ),
    ],
)
def test_impossible_values_are_refused(make, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make()


def test_links_without_a_ground_station_are_refused(tmp_path: Path) -> None:
    text = EXAMPLE.read_text(encoding="utf-8")
    start, end = text.index("[[backhaul.ground_stations]]"), text.index("[backhaul.inter_satellite_links]\n")
    path = tmp_path / "no_stations.toml"
    path.write_text(text[:start] + text[end:], encoding="utf-8")
    with pytest.raises(ValueError, match="missing key 'backhaul.ground_stations'"):
        load_config(path)
