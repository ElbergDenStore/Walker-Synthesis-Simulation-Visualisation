"""Loading P.618 tables and looking up atmospheric loss in them."""

import dataclasses
import logging
from pathlib import Path

import h5py
import numpy as np
import pytest

from tests.reference.matlab_reference import REPOSITORY_ROOT
from walkersim import _core
from walkersim.link.p618 import AtmosphereTable, atmospheric_loss, load_table, load_table_for_frequency
from walkersim.link.p618_generation import save_table
from walkersim.reference import atmosphere as twin

CONVERTED_TABLES = REPOSITORY_ROOT / "data" / "p618"


def example_table(frequency_Hz: float = 12e9) -> AtmosphereTable:
    """A table with uneven spacing and random values."""
    generator = np.random.default_rng(1)
    axes = (np.array([50.0, 51, 52, 52.5]), np.array([-10.0, -8, -7]), np.array([10.0, 20, 50, 90]))
    shape = tuple(len(axis) for axis in axes)
    return AtmosphereTable(
        *axes,
        attenuation_dB=generator.uniform(0.1, 10, shape),
        sky_temperature_K=generator.uniform(3, 275, shape),
        frequency_Hz=frequency_Hz,
        exceedance_pct=1.0,
        station_height_m=0.0,
        source="test",
    )


def test_the_kernel_equals_its_twin_inside_and_outside_the_table():
    table = example_table()
    generator = np.random.default_rng(2)
    ue_latitude_deg = generator.uniform(48, 55, 200)
    ue_longitude_deg = generator.uniform(-12, -5, 200)
    elevation_deg = generator.uniform(-5, 95, (200, 30))
    elevation_deg[generator.random(elevation_deg.shape) < 0.1] = np.nan
    # Points exactly on the grid, including its corners.
    ue_latitude_deg[:4], ue_longitude_deg[:3] = table.latitude_deg, table.longitude_deg
    elevation_deg[:, :4] = table.elevation_deg

    arguments = (
        table.latitude_deg,
        table.longitude_deg,
        table.elevation_deg,
        table.attenuation_dB,
        table.sky_temperature_K,
    )
    kernel = _core.look_up_atmosphere(*arguments, ue_latitude_deg, ue_longitude_deg, elevation_deg)
    expected = twin.look_up_atmosphere(*arguments, ue_latitude_deg, ue_longitude_deg, elevation_deg)

    # Every term is positive, so nothing cancels. Neighbouring values differ by a factor of at most 100, which
    # bounds the effect of a rounded weight to a few hundred eps, about 1e-13.
    np.testing.assert_allclose(kernel[0], expected[0], rtol=1e-12)
    np.testing.assert_allclose(kernel[1], expected[1], rtol=1e-12)


def test_a_grid_point_returns_the_value_stored_there():
    table = example_table()
    attenuation_dB, sky_temperature_K = atmospheric_loss(
        table, table.latitude_deg[[1]], table.longitude_deg[[2]], table.elevation_deg[None, :]
    )
    np.testing.assert_allclose(attenuation_dB[0], table.attenuation_dB[1, 2], rtol=1e-12)
    np.testing.assert_allclose(sky_temperature_K[0], table.sky_temperature_K[1, 2], rtol=1e-12)


def test_a_cell_without_a_link_gets_the_loss_at_the_lowest_elevation():
    table = example_table()
    attenuation_dB, _ = atmospheric_loss(
        table, np.array([51.3]), np.array([-8.4]), np.array([[np.nan, 5.0, 10.0]])
    )
    assert attenuation_dB[0, 0] == attenuation_dB[0, 1] == attenuation_dB[0, 2]


def test_users_just_outside_get_the_edge_value_and_a_warning(caplog):
    table = example_table()
    latitude_deg, elevation_deg = np.array([51.0, 51.0]), np.full((2, 1), 30.0)
    with caplog.at_level(logging.WARNING):
        attenuation_dB, _ = atmospheric_loss(table, latitude_deg, np.array([-6.33, -7.0]), elevation_deg)
    assert attenuation_dB[0] == attenuation_dB[1]
    assert "1 of 2 users" in caplog.text
    assert "0.67 degrees" in caplog.text


def test_users_inside_cause_no_warning(caplog):
    with caplog.at_level(logging.WARNING):
        atmospheric_loss(example_table(), np.array([50.0]), np.array([-7.0]), np.array([[30.0]]))
    assert not caplog.records


def test_users_far_outside_are_an_error():
    with pytest.raises(ValueError, match="1 of 1 users .* by up to 3.00 degrees"):
        atmospheric_loss(example_table(), np.array([51.0]), np.array([-4.0]), np.array([[30.0]]))


def test_a_user_without_a_position_is_an_error():
    with pytest.raises(ValueError, match="NaN"):
        atmospheric_loss(example_table(), np.array([np.nan]), np.array([-8.0]), np.array([[30.0]]))


def test_a_table_is_chosen_by_frequency():
    assert load_table_for_frequency(CONVERTED_TABLES, 13.5e9).frequency_Hz == 13.5e9
    assert load_table_for_frequency(CONVERTED_TABLES, 20e9).frequency_Hz == 20e9


def test_a_missing_frequency_is_an_error_that_names_what_exists():
    with pytest.raises(LookupError, match=r"no P.618 table for 12 GHz.*arctic_13.5GHz.h5 \(13.5 GHz\)"):
        load_table_for_frequency(CONVERTED_TABLES, 12e9)


def test_two_tables_of_one_frequency_are_an_error(tmp_path: Path):
    save_table(example_table(), tmp_path / "first.h5")
    save_table(example_table(), tmp_path / "second.h5")
    with pytest.raises(LookupError, match="several P.618 tables for 12 GHz.*first.h5.*second.h5"):
        load_table_for_frequency(tmp_path, 12e9)


def test_a_missing_file_or_folder_is_an_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="nothing.h5"):
        load_table(tmp_path / "nothing.h5")
    with pytest.raises(FileNotFoundError, match="nowhere"):
        load_table_for_frequency(tmp_path / "nowhere", 12e9)


def test_the_single_site_study_is_not_accepted_as_a_table():
    with pytest.raises(ValueError, match="not a P.618 table"):
        load_table(CONVERTED_TABLES / "aalborg_study.h5")


def test_a_saved_table_reads_back_unchanged_in_the_layout_of_the_converted_ones(tmp_path: Path):
    table = example_table()
    save_table(table, tmp_path / "table.h5")
    loaded = load_table(tmp_path / "table.h5")
    for field in dataclasses.fields(table):
        np.testing.assert_array_equal(getattr(loaded, field.name), getattr(table, field.name))
    with (
        h5py.File(tmp_path / "table.h5") as saved,
        h5py.File(CONVERTED_TABLES / "arctic_13.5GHz.h5") as converted,
    ):
        assert saved.keys() == converted.keys()


def test_a_table_with_a_hole_is_refused():
    table = example_table()
    with_hole = table.attenuation_dB.copy()
    with_hole[0, 0, 0] = np.nan
    with pytest.raises(ValueError, match="finite"):
        dataclasses.replace(table, attenuation_dB=with_hole)
