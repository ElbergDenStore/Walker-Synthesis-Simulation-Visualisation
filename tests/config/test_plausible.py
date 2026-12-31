"""Numbers in the wrong unit are refused with a hint, and unusual but sane ones are accepted."""

from dataclasses import replace

import pytest

from walkersim.config import (
    BackhaulConfig,
    EvenlySpaced,
    GroundStationConfig,
    InterSatelliteLinkConfig,
    load_preset,
)

STAR = load_preset("default_walker_star")


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        (
            "orbit_height_m",
            1000,
            "is 1 km, expected 100 km to 50 000 km. Did you mean 1 000 km, which is 1_000_000?",
        ),
        ("inclination_deg", 900, "= 900 is 900 degrees, expected 0 degrees to 180 degrees"),
        (
            "frequency_Hz",
            12,
            "12 Hz, expected 30 MHz to 300 GHz. Did you mean 12 GHz, which is 12_000_000_000?",
        ),
        ("bandwidth_Hz", 50, "Did you mean 50 kHz, which is 50_000 or 50 MHz, which is 50_000_000?"),
        ("target_PFD_dBW_m2_MHz", 115, "Did you mean -115 dBW/m²/MHz, which is -115?"),
        ("bandwidth_Hz", 15e9, "expected less than frequency_Hz"),
        ("frequency_Hz", float("nan"), "expected 30 MHz to 300 GHz"),
    ],
)
def test_a_wrong_unit_is_explained(field: str, value: float, message: str) -> None:
    part = STAR.constellation if hasattr(STAR.constellation, field) else STAR.link
    with pytest.raises(ValueError) as error:
        replace(part, **{field: value})
    assert message in str(error.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("orbit_height_m", 35_786e3),
        ("orbit_height_m", 250e3),
        ("inclination_deg", 0.05),
        ("frequency_Hz", 137e6),
        ("frequency_Hz", 100e9),
        ("bandwidth_Hz", 3750),
        ("rx_gain_dBi", -5),
    ],
)
def test_what_a_study_could_want_is_accepted(field: str, value: float) -> None:
    part = STAR.constellation if hasattr(STAR.constellation, field) else replace(STAR.link, bandwidth_Hz=1e3)
    assert getattr(replace(part, **{field: value}), field) == value


def with_inclination(inclination_deg: float, latitude_range_deg: tuple[float, float]) -> object:
    constellation = replace(STAR.constellation, inclination_deg=inclination_deg)
    return replace(STAR, constellation=constellation, latitude_range_deg=latitude_range_deg)


def test_an_inclination_in_radians_is_refused_only_where_it_makes_no_sense() -> None:
    with pytest.raises(ValueError, match="Did you mean 1.57 radians, which is 89.95?"):
        with_inclination(1.57, STAR.latitude_range_deg)
    with_inclination(1.57, (0, 15))
    with_inclination(10, STAR.latitude_range_deg)
    search = load_preset("regional_delta")
    with pytest.raises(ValueError, match="Did you mean 1.4 radians"):
        replace(search, inclination_deg=replace(search.inclination_deg, first=1.2, last=1.4))


@pytest.mark.parametrize(
    ("first", "last", "hint"),
    [
        (80, 2, None),
        (2, 80, None),
        (80, 70, None),
        (1.2, 1.4, "Did you mean 1.4 radians, which is 80.21"),
        (1.4, 1.2, "Did you mean 1.4 radians, which is 80.21"),
        (0, 1.5, "Did you mean 1.5 radians, which is 85.94"),
        (1.5, 0, "Did you mean 1.5 radians, which is 85.94"),
    ],
)
def test_a_range_of_inclinations_is_in_radians_only_if_all_of_it_makes_no_sense(first, last, hint) -> None:
    search = load_preset("regional_delta")
    inclinations = EvenlySpaced(first=first, last=last, count=5)
    if hint is None:
        assert replace(search, inclination_deg=inclinations).inclination_deg == inclinations
        return
    with pytest.raises(ValueError, match=hint):
        replace(search, inclination_deg=inclinations)


def test_backhaul_settings() -> None:
    with pytest.raises(ValueError, match="Did you mean 80 km, which is 80_000?"):
        InterSatelliteLinkConfig(min_grazing_altitude_m=80)
    with pytest.raises(ValueError, match="Did you mean 5 000 km, which is 5_000_000?"):
        InterSatelliteLinkConfig(max_range_m=5000)
    assert InterSatelliteLinkConfig(min_grazing_altitude_m=0).min_grazing_altitude_m == 0

    station = GroundStationConfig(name="Aalborg", latitude_deg=57, longitude_deg=10)
    links = InterSatelliteLinkConfig(min_grazing_altitude_m=1_100e3)
    backhaul = BackhaulConfig(ground_stations=(station,), inter_satellite_links=links)
    with pytest.raises(ValueError, match="is 1100 km, which is not below the orbit at 1000 km"):
        replace(STAR, backhaul=backhaul)
    with pytest.raises(ValueError, match="is 1100 km, which is not below the orbit at 500 km"):
        replace(load_preset("regional_delta"), backhaul=backhaul)
