"""What every file of MATLAB's reference results must contain, derived from data/export_matlab_reference.txt.

`EXPECTED_CONTENT[file][path]` describes one variable: "float64 (8, 71)" for an array, "struct",
"list of 7" for a struct array or a cell array, and "float", "bool" or "str" for a single value.
A path without a dot or bracket is a top-level variable; the others check nested fields.
"""

DELTA_SATELLITES = 4 * 13
STAR_SATELLITES = 7 * 22
PROPAGATION_TIMES = 24 * 60 // 5 + 1
TLE_TIMES = 2 * 60 * 2 + 1

# Fields the simulator computed in single precision; the others came back as double.
SINGLE_LINK_FIELDS = (
    "FSPL Total_loss PFD_W_MHz Carrier_density_dBmHz Interference_density_dBmHz SNR SIR SINR interference_lin"
).split()
DOUBLE_LINK_FIELDS = (
    "SatID Range Elevation_deg Azimuth_deg Noise_density_dBmHz serving_beam_idx "
    "serving_beam_signal_lin Throughput Absorption_At"
).split()
LINK_KERNEL_FIELDS = (
    "FSPL Rx_steering_loss Absorption_At T_antenna Total_loss PFD_W_MHz "
    "Noise_density_dBmHz Carrier_density_dBmHz Interference_density_dBmHz Rx_Power "
    "P_noise interference_lin serving_beam_idx serving_beam_signal_lin SNR SIR SINR"
).split()


def beam_grid(path: str, num_beams: int, num_neighbours: int) -> dict[str, str]:
    """Describe a BeamGrid struct as the two MATLAB beam-grid functions return it."""
    scalars = ("Cos_exponent", "Element_gain", "Nu", "Nv", "Max_gain", "num_beams")
    per_beam = ("u_center", "v_center", "BeamCenter_EIRP_dBmHz")
    return {
        path: "struct",
        f"{path}.OneWeb": "bool",
        **{f"{path}.{field}": "float" for field in scalars},
        **{f"{path}.{field}": f"float64 ({num_beams},)" for field in per_beam},
        f"{path}.neighbor_idx": f"float64 ({num_beams}, {num_neighbours})",
    }


def ue_grids() -> dict[str, str]:
    num_ues = (200, 800, 2146, 6, 69, 420, 100, 1000, 200, 500, 1)
    content = {"grids": f"list of {len(num_ues)}"}
    for index, count in enumerate(num_ues):
        coordinates = "float" if count == 1 else f"float64 ({count},)"
        content |= {
            f"grids[{index}].lat_range": "float64 (2,)",
            f"grids[{index}].lon_range": "float64 (2,)",
            f"grids[{index}].num_ues": "float",
            f"grids[{index}].lats": coordinates,
            f"grids[{index}].lons": coordinates,
        }
    return content


def beam_grids() -> dict[str, str]:
    num_beams = (1891, 1891, 1891, 1891, 1345, 2065, 367)
    inputs = ("orbit_height_m", "min_elevation_deg", "frequency_Hz", "target_PFD", "FRF")
    content = {"hexagonal": f"list of {len(num_beams)}", **beam_grid("oneweb", 16, 2)}
    for index, count in enumerate(num_beams):
        content |= {f"hexagonal[{index}].{field}": "float" for field in (*inputs, "G_tx_dBi")}
        content |= beam_grid(f"hexagonal[{index}].BeamGrid", count, 15)
    return content


def link_kernels() -> dict[str, str]:
    per_ue_and_time = (
        "el_mat",
        "az_mat",
        "range_mat",
        "sat_id_mat",
        "carrier_density_dBmHz",
        "serving_beam_idx",
        "serving_signal_density_dBmHz",
        "interference_density_dBmHz",
        "throughput_shared_modified",
        "throughput_shared_shannon",
        "throughput_unshared_modified",
    )
    content = {
        **{field: "float64 (40, 60)" for field in per_ue_and_time},
        "lat_vec": "float64 (40,)",
        "lon_vec": "float64 (40,)",
        "Cfg": "struct",
        "link_cfg": "struct",
        **beam_grid("link_cfg.BeamGrid", 1891, 15),
        "p618_lut_file": "str",
    }
    for case in ("link_static", "link_static_RU_half", "link_no_interference", "link_p618"):
        content[case] = "struct"
        content |= {f"{case}.{field}": "float64 (40, 60)" for field in LINK_KERNEL_FIELDS}
    return content


def propagation() -> dict[str, str]:
    content = {
        "delta": "struct",
        "star": "struct",
        "sample_time_s": "float",
        "start_times_posix": "float64 (2,)",
        "start_times_juliandate": "float64 (2,)",
        "epochs": "list of 2",
        "tle_lines": "list of 4",
        "tle_lines[0]": "list of 3",
        "tle_start_posix": "float",
        "tle_sgp4_ecef": f"float64 (3, 4, {TLE_TIMES})",
        "tle_sgp4_inertial": f"float64 (3, 4, {TLE_TIMES})",
        "tle_time_posix": f"float64 ({TLE_TIMES},)",
    }
    for epoch in ("epochs[0]", "epochs[1]"):
        content[f"{epoch}.time_steps_s"] = f"float64 ({PROPAGATION_TIMES},)"
        for design, satellites in (("delta", DELTA_SATELLITES), ("star", STAR_SATELLITES)):
            positions = f"float64 (3, {satellites}, {PROPAGATION_TIMES})"
            content[f"{epoch}.{design}_fast_ecef"] = positions
            for propagator in ("kepler", "sgp4"):
                run = f"{epoch}.{design}_{propagator}"
                content[f"{run}_ecef"] = positions
                content[f"{run}_inertial"] = positions
                content[f"{run}_time_posix"] = f"float64 ({PROPAGATION_TIMES},)"
    return content


def simulator_geometry() -> dict[str, str]:
    content = {"ue_lats": "float64 (200,)", "ue_lons": "float64 (200,)"}
    for design in ("star", "delta"):
        for hours in (3, 24):
            for backend in ("toolbox", "fast"):
                run = f"{design}_{hours}h_{backend}"
                content |= {
                    run: "struct",
                    f"{run}.Cfg": "struct",
                    f"{run}.Num_visible": f"int16 (200, {hours * 60 + 1})",
                    f"{run}.prob_coverage": "float64 (200,)",
                    f"{run}.worst_coverage_percent": "float",
                    f"{run}.minNumberSatellites": "float64 (200,)",
                    f"{run}.meanNumberSatellites": "float64 (200,)",
                }
    return content


def simulator_link_run(run: str, num_ues: int, num_times: int, num_beams: int) -> dict[str, str]:
    summaries = ("worst_coverage_percent", "throughput_10pct", "throughput_mean")
    return {
        run: "struct",
        f"{run}.Cfg": "struct",
        **beam_grid(f"{run}.Cfg.DL.BeamGrid", num_beams, 15),
        f"{run}.use_toolbox": "bool",
        **{f"{run}.{field}": "float" for field in summaries},
        f"{run}.prob_coverage": f"float64 ({num_ues},)",
        f"{run}.time_posix": f"float64 ({num_times},)",
        f"{run}.Num_visible": f"int16 ({num_ues}, {num_times})",
        **{f"{run}.{field}": f"float32 ({num_ues}, {num_times})" for field in SINGLE_LINK_FIELDS},
        **{f"{run}.{field}": f"float64 ({num_ues}, {num_times})" for field in DOUBLE_LINK_FIELDS},
    }


def simulator_link() -> dict[str, str]:
    content = simulator_link_run("example_star_toolbox", 100, 181, 1891)
    content |= simulator_link_run("example_star_fast", 100, 180, 1891)
    for band, num_beams in (("ku", 1891), ("ka", 3205), ("fr1", 367)):
        for design in ("walkerdelta", "walkerstar"):
            content |= simulator_link_run(f"default_{design}_{band}_fast", 69, 60, num_beams)
    return content


def existing_results() -> dict[str, str]:
    content = {
        "optimal_constellations": "struct",
        "optimal_constellations.heights_km": "float",
        "optimal_constellations.star_sats": "struct",
        "optimal_constellations.best_delta_sats": "struct",
        "population_results_avg_visible": "struct",
        "population_results_avg_visible.avg_visible_mat": "float64 (721, 4, 4)",
        "population_results_avg_visible.total_sats_mat": "float64 (4, 4)",
        "population_results_avg_visible.pop_per_probe_lat": "float64 (721,)",
        "population_results_avg_visible.scenarios": "list of 4",
        "p618_aalborg_study": "struct",
        "p618_aalborg_study.D.At_dB": "float64 (71, 3)",
        "p618_aalborg_study.D.Tsky_K": "float64 (71, 3)",
    }
    for sweep in ("star_global", "delta_global", "delta_lowlat", "delta_highlat"):
        content |= {
            f"population_{sweep}": "struct",
            f"population_{sweep}.heights_km": "float64 (8,)",
            f"population_{sweep}.star_sats": "list of 8",
            f"population_{sweep}.best_delta_sats.Total_sats": "float64 (8,)",
        }
    for table in ("p618_lut_1", "p618_lut_2"):
        content |= {
            table: "struct",
            f"{table}_file": "str",
            f"{table}.lat_deg": "float64 (30,)",
            f"{table}.lon_deg": "float64 (107,)",
            f"{table}.el_deg": "float64 (9,)",
            f"{table}.At_dB": "float32 (30, 107, 9)",
            f"{table}.Tsky_K": "float32 (30, 107, 9)",
        }
    return content


def population() -> dict[str, str]:
    content = {
        "raster_size": "float64 (2,)",
        "raster_class": "str",
        "latitude_limits": "float64 (2,)",
        "longitude_limits": "float64 (2,)",
        "row_lats": "float64 (18720,)",
        "pop_per_row": "float64 (18720,)",
        "regions": "list of 2",
    }
    for index, num_ues in enumerate((18332, 33646)):
        content |= {
            f"regions[{index}].lat_range": "float64 (2,)",
            f"regions[{index}].lon_range": "float64 (2,)",
            f"regions[{index}].people_per_ue": "float",
            f"regions[{index}].total_pop": "float",
            f"regions[{index}].ue_lats": f"float64 ({num_ues},)",
            f"regions[{index}].ue_lons": f"float64 ({num_ues},)",
        }
    return content


def gridsearch_ladder() -> dict[str, str]:
    content = {"start_time_posix": "float", "columns": "str"}
    for design, num_candidates in (("delta", 216), ("star", 15)):
        content |= {
            design: "struct",
            f"{design}.Master_config": "struct",
            f"{design}.orbit_height_km": "float",
            f"{design}.grid": f"float64 ({num_candidates}, 5)",
            f"{design}.coverage_stage1": f"float64 ({num_candidates},)",
            f"{design}.coverage_stage2": f"float64 ({num_candidates},)",
            f"{design}.coverage_stage3": f"float64 ({num_candidates},)",
            f"{design}.max_stage3_runs": "float",
        }
    return content


def historic_sweep() -> dict[str, str]:
    """Describe the altitude sweep behind the paper, which was not made by the export script."""
    num_heights = 71
    delta_fields = ("Orbit_height_km", "Num_planes", "Sats_per_plane", "Total_sats", "Inclination", "Phasing")
    star_fields = ("Orbit_height", "Num_planes", "Sats_per_plane", "Total_sats", "Inclination", "Phasing")
    return {
        "heights_km": f"float64 ({num_heights},)",
        "star_sats": f"list of {num_heights}",
        **{f"star_sats[0].{field}": "float" for field in star_fields},
        "best_delta_sats": "struct",
        **{f"best_delta_sats.{field}": f"float64 ({num_heights},)" for field in delta_fields},
        "all_delta_sats": f"list of {num_heights}",
        "gridsearch_dirs": f"list of {num_heights}",
        "Master_config": "struct",
    }


EXPECTED_CONTENT: dict[str, dict[str, str]] = {
    "environment": {
        "matlab_version": "str",
        "computer": "str",
        "product_names": "list of 8",
        "product_versions": "list of 8",
        "exported_utc": "str",
    },
    "analytical_star": {
        "heights_km": "float64 (71,)",
        "cases_min_latitude_min_elevation_inclination": "float64 (8, 3)",
        "planes": "float64 (8, 71)",
        "sats_per_plane": "float64 (8, 71)",
        "total_sats": "float64 (8, 71)",
        "total_sats_default_inclination": "float64 (71,)",
    },
    "ue_grids": ue_grids(),
    "link_scalars": {
        "heights_m": "float64 (16,)",
        "frequencies_Hz": "float64 (3,)",
        "elevations_deg": "float64 (3,)",
        "tx_gain_dBi": "float64 (16, 3, 3)",
        "target_PFD_MHz": "float64 (3,)",
        "bandwidths_Hz": "float64 (3,)",
        "gain_for_PFD_dBi": "float",
        "max_P_tx_dBm": "float64 (16, 3, 3, 3)",
        "nadir_heights_km": "float64 (4,)",
        "nadir_radii_km": "float64 (4,)",
        "nadir_gain_dBi": "float64 (4, 4)",
    },
    "beam_grids": beam_grids(),
    "link_kernels": link_kernels(),
    "propagation": propagation(),
    "simulator_geometry": simulator_geometry(),
    "simulator_link": simulator_link(),
    "existing_results": existing_results(),
    "p618": {
        "sites_lat_lon": "float64 (7, 2)",
        "frequencies_Hz": "float64 (4,)",
        "elevations_deg": "float64 (5,)",
        "exceedance_pct": "float",
        "num_failed_points": "float",
        "first_error": "str",
        "digital_maps_file": "str",
        **{field: "float64 (7, 4, 5)" for field in ("At_dB", "Ag_dB", "Ac_dB", "Ar_dB", "As_dB", "Tsky_K")},
    },
    "population": population(),
    "gridsearch_ladder": gridsearch_ladder(),
    "historic_sweep": historic_sweep(),
    # The export skipped this section: simulation_output/ was not on the machine that ran it.
    # Whoever exports it later puts the number of sweeps here, as in "list of 3".
    "sweep_results": {"sweeps": "list"},
}
