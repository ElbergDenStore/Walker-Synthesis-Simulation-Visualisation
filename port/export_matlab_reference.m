function export_matlab_reference()
% EXPORT_MATLAB_REFERENCE  Dump reference data from the MATLAB engine for the C++/Python port.
%
%   Run once, from anywhere, before the port starts:
%       matlab -nosplash -nodesktop -batch "run('port/export_matlab_reference.m')"
%
%   Writes port/matlab_reference/*.mat (plain -v7 files without tables, strings or
%   datetimes, so Python can read them) plus export_log.txt. Commit that folder.
%
%   Every section runs inside its own try/catch. A failing section is logged and
%   the rest still run, so one missing toolbox or data file does not stop the export.
%   Sections that need the WorldPop GeoTIFF or simulation_output/ are skipped when
%   those are not present.
%
%   To run only some sections (for example to repeat one that failed), name them in
%   the environment variable EXPORT_SECTIONS, separated by commas:
%       EXPORT_SECTIONS=propagation,p618 matlab -batch "run('port/export_matlab_reference.m')"
%   The log is then appended to instead of replaced.

    repo_root = fileparts(fileparts(mfilename('fullpath')));
    addpath(fullfile(repo_root, 'functions'));
    path_setup();
    cd(repo_root);   % default_config loads optimal_constellations.mat relative to the working folder

    out_dir = fullfile(repo_root, 'port', 'matlab_reference');
    if ~exist(out_dir, 'dir'), mkdir(out_dir); end
    selected = strtrim(strsplit(getenv('EXPORT_SECTIONS'), ','));
    selected = selected(~cellfun(@isempty, selected));
    run_all = isempty(selected);
    if run_all, log_mode = 'w'; else, log_mode = 'a'; end
    log_fid = fopen(fullfile(out_dir, 'export_log.txt'), log_mode);
    close_log = onCleanup(@() fclose(log_fid));

    sections = { ...
        'environment',        @export_environment; ...
        'analytical_star',    @export_analytical_star; ...
        'ue_grids',           @export_ue_grids; ...
        'link_scalars',       @export_link_scalars; ...
        'beam_grids',         @export_beam_grids; ...
        'link_kernels',       @export_link_kernels; ...
        'propagation',        @export_propagation; ...
        'simulator_geometry', @export_simulator_geometry; ...
        'simulator_link',     @export_simulator_link; ...
        'existing_results',   @export_existing_results; ...
        'p618',               @export_p618; ...
        'population',         @export_population; ...
        'gridsearch_ladder',  @export_gridsearch_ladder; ...
        'sweep_results',      @export_sweep_results; ...
        'historic_sweep',     @export_historic_sweep};

    log_line(log_fid, 'Export started %s', char(datetime('now')));
    n_failed = 0;
    for k = 1:size(sections, 1)
        name = sections{k, 1};
        if ~run_all && ~ismember(name, selected), continue; end
        t_section = tic;
        try
            data = sections{k, 2}(repo_root);
            if isempty(data)
                log_line(log_fid, 'SKIP %-20s (inputs not available)', name);
                continue;
            end
            data = to_plain(data);
            save(fullfile(out_dir, [name '.mat']), '-struct', 'data', '-v7');
            log_line(log_fid, 'OK   %-20s (%.1f s)', name, toc(t_section));
            stored_errors = find_stored_errors(data, name);
            for w = 1:numel(stored_errors)
                log_line(log_fid, 'WARN %s', stored_errors{w});
            end
        catch ME
            n_failed = n_failed + 1;
            log_line(log_fid, 'FAIL %-20s %s', name, getReport(ME, 'extended', 'hyperlinks', 'off'));
        end
    end
    log_line(log_fid, 'Export finished %s with %d failed section(s).', char(datetime('now')), n_failed);
    fprintf('\nReference data written to: %s\nCommit that folder (including export_log.txt).\n', out_dir);
end

% =========================================================================
%  Sections
% =========================================================================

function data = export_environment(~)
    v = ver;
    data.matlab_version   = version;
    data.computer         = computer;
    data.product_names    = {v.Name};
    data.product_versions = {v.Version};
    data.exported_utc     = char(datetime('now', 'TimeZone', 'UTC'));
end

function data = export_analytical_star(~)
% calculate_walker_star over the altitude sweep for several (latitude, elevation, inclination).
    heights_km = 500:10:1200;
    cases = [54+35/60, 20, 90;
             54+35/60, 20, 87;
             54+35/60, 20, 80;
             54+35/60, 30, 90;
             0,        20, 90;
             30,       20, 90;
             34.5,     25, 85;
             60,       20, 55];   % inclination below latitude: returns Inf
    n_cases = size(cases, 1);
    n_h     = numel(heights_km);
    planes         = zeros(n_cases, n_h);
    sats_per_plane = zeros(n_cases, n_h);
    total_sats     = zeros(n_cases, n_h);
    for c = 1:n_cases
        for h = 1:n_h
            [planes(c, h), sats_per_plane(c, h), total_sats(c, h)] = ...
                calculate_walker_star(heights_km(h), cases(c, 1), cases(c, 2), cases(c, 3));
        end
    end
    % Three-argument call (default polar inclination)
    total_sats_default_inclination = zeros(1, n_h);
    for h = 1:n_h
        [~, ~, total_sats_default_inclination(h)] = calculate_walker_star(heights_km(h), 54+35/60, 20);
    end
    data.heights_km  = heights_km;
    data.cases_min_latitude_min_elevation_inclination = cases;
    data.planes         = planes;
    data.sats_per_plane = sats_per_plane;
    data.total_sats     = total_sats;
    data.total_sats_default_inclination = total_sats_default_inclination;
end

function data = export_ue_grids(~)
    nordic = [54+(35/60), 83+(40/60)];
    specs = { ...
        nordic,   [-180, 180],                 200; ...
        nordic,   [-180, 180],                 800; ...
        nordic,   [-180, 180],                 2146; ...
        nordic,   [-60, 30],                   6; ...
        nordic,   [-60, 30],                   69; ...
        nordic,   [-60, 30],                   420; ...
        nordic,   [-(73+(10/60)), 33+(30/60)], 100; ...
        [0, 30],  [-180, 180],                 1000; ...
        [30, 60], [-180, 180],                 200; ...
        [0, 90],  [-180, 180],                 500; ...
        nordic,   [-180, 180],                 1};
    for k = 1:size(specs, 1)
        [lats, lons] = generate_equal_area_ues(specs{k, 1}, specs{k, 2}, specs{k, 3});
        grids(k).lat_range = specs{k, 1}; %#ok<AGROW>
        grids(k).lon_range = specs{k, 2}; %#ok<AGROW>
        grids(k).num_ues   = specs{k, 3}; %#ok<AGROW>
        grids(k).lats      = lats;        %#ok<AGROW>
        grids(k).lons      = lons;        %#ok<AGROW>
    end
    data.grids = grids;
end

function data = export_link_scalars(~)
    heights_m      = [500e3:50e3:1200e3, 8000e3];
    frequencies_Hz = [2.2e9, 12e9, 20e9];
    elevations_deg = [20, 30, 45];
    tx_gain_dBi = zeros(numel(heights_m), numel(frequencies_Hz), numel(elevations_deg));
    for i = 1:numel(heights_m)
        for j = 1:numel(frequencies_Hz)
            for k = 1:numel(elevations_deg)
                tx_gain_dBi(i, j, k) = get_adjusted_tx_gain(heights_m(i), elevations_deg(k), frequencies_Hz(j));
            end
        end
    end

    target_PFD_MHz = [-125, -116, -115];
    bandwidths_Hz  = [180e3, 50e6, 250e6];
    gain_for_PFD_dBi = 38;
    max_P_tx_dBm = zeros(numel(heights_m), numel(target_PFD_MHz), numel(bandwidths_Hz), numel(elevations_deg));
    for i = 1:numel(heights_m)
        for j = 1:numel(target_PFD_MHz)
            for k = 1:numel(bandwidths_Hz)
                for m = 1:numel(elevations_deg)
                    max_P_tx_dBm(i, j, k, m) = PFD_calc(target_PFD_MHz(j), gain_for_PFD_dBi, ...
                        bandwidths_Hz(k), heights_m(i), elevations_deg(m));
                end
            end
        end
    end

    nadir_heights_km = [550, 1000, 1200, 8000];
    nadir_radii_km   = [10, 16, 30, 100];
    nadir_gain_dBi = zeros(numel(nadir_heights_km), numel(nadir_radii_km));
    for i = 1:numel(nadir_heights_km)
        for j = 1:numel(nadir_radii_km)
            nadir_gain_dBi(i, j) = gain_from_nadir_beam_size(nadir_heights_km(i), nadir_radii_km(j));
        end
    end

    data.heights_m        = heights_m;
    data.frequencies_Hz   = frequencies_Hz;
    data.elevations_deg   = elevations_deg;
    data.tx_gain_dBi      = tx_gain_dBi;
    data.target_PFD_MHz   = target_PFD_MHz;
    data.bandwidths_Hz    = bandwidths_Hz;
    data.gain_for_PFD_dBi = gain_for_PFD_dBi;
    data.max_P_tx_dBm     = max_P_tx_dBm;
    data.nadir_heights_km = nadir_heights_km;
    data.nadir_radii_km   = nadir_radii_km;
    data.nadir_gain_dBi   = nadir_gain_dBi;
end

function data = export_beam_grids(~)
    % orbit height (m), min elevation (deg), frequency (Hz), target PFD, frequency reuse factor
    specs = [1000e3, 20, 12e9, -125, 3;
             1000e3, 20, 12e9, -125, 1;
             1000e3, 20, 12e9, -125, 4;
             1000e3, 20, 12e9, -125, 7;
             550e3,  20, 20e9, -115, 3;
             1200e3, 30, 12e9, -116, 3;
             1000e3, 20, 2.2e9, -116, 3];
    for k = 1:size(specs, 1)
        G_tx = get_adjusted_tx_gain(specs(k, 1), specs(k, 2), specs(k, 3));
        hexagonal(k).orbit_height_m    = specs(k, 1); %#ok<AGROW>
        hexagonal(k).min_elevation_deg = specs(k, 2); %#ok<AGROW>
        hexagonal(k).frequency_Hz      = specs(k, 3); %#ok<AGROW>
        hexagonal(k).target_PFD        = specs(k, 4); %#ok<AGROW>
        hexagonal(k).FRF               = specs(k, 5); %#ok<AGROW>
        hexagonal(k).G_tx_dBi          = G_tx;        %#ok<AGROW>
        hexagonal(k).BeamGrid = calculate_hexagonal_beams(G_tx, specs(k, 3), specs(k, 1), ...
            specs(k, 2), specs(k, 4), specs(k, 5)); %#ok<AGROW>
    end
    data.hexagonal = hexagonal;
    data.oneweb    = calculate_oneweb_beams();
end

function data = export_link_kernels(repo_root)
% Link-budget kernels on a seeded synthetic geometry (double precision inputs).
    rng(42);
    n_ue = 40;  n_t = 60;
    orbit_height_m = 1000e3;
    Re = 6378.137e3;
    el_mat = 20 + 70 * rand(n_ue, n_t);
    az_mat = 360 * rand(n_ue, n_t);
    range_mat = -Re .* sind(el_mat) + sqrt((Re .* sind(el_mat)).^2 + 2 * Re * orbit_height_m + orbit_height_m^2);
    no_link = rand(n_ue, n_t) < 0.1;
    el_mat(no_link) = NaN;  az_mat(no_link) = NaN;  range_mat(no_link) = NaN;
    lat_vec = 55 + 28 * rand(n_ue, 1);
    lon_vec = -70 + 100 * rand(n_ue, 1);
    sat_id_mat = randi(56, n_ue, n_t);
    sat_id_mat(no_link) = NaN;

    f_Hz = 12e9;
    Cfg.Orbit_height               = orbit_height_m;
    Cfg.RU                         = 1;
    Cfg.Use_P618                   = false;
    Cfg.Simple_Atmospheric_Loss_dB = 1;
    link_cfg.f       = f_Hz;
    link_cfg.B       = 250e6;
    link_cfg.NF      = 5;
    link_cfg.G_rx    = 33;
    link_cfg.Rx_type = "array";
    link_cfg.Tx_type = "array";
    G_tx = get_adjusted_tx_gain(orbit_height_m, 20, f_Hz);
    link_cfg.BeamGrid = calculate_hexagonal_beams(G_tx, f_Hz, orbit_height_m, 20, -125, 3);

    data.el_mat = el_mat;  data.az_mat = az_mat;  data.range_mat = range_mat;
    data.lat_vec = lat_vec;  data.lon_vec = lon_vec;  data.sat_id_mat = sat_id_mat;
    data.Cfg = Cfg;  data.link_cfg = link_cfg;

    [data.carrier_density_dBmHz, data.serving_beam_idx, data.serving_signal_density_dBmHz, ...
        data.interference_density_dBmHz] = beam_gain_and_interference(el_mat, az_mat, link_cfg.BeamGrid, Cfg);

    data.link_static = link_calc_matrix(el_mat, az_mat, range_mat, lat_vec, lon_vec, link_cfg, Cfg);

    Cfg_half_load = Cfg;  Cfg_half_load.RU = 0.5;
    data.link_static_RU_half = link_calc_matrix(el_mat, az_mat, range_mat, lat_vec, lon_vec, link_cfg, Cfg_half_load);

    Cfg_no_interference = Cfg;  Cfg_no_interference.Ignore_Interference = true;
    data.link_no_interference = link_calc_matrix(el_mat, az_mat, range_mat, lat_vec, lon_vec, link_cfg, Cfg_no_interference);

    % P.618 path. The table file is named explicitly: the automatic search in
    % link_calc_matrix looks in functions/link_budget/data, which does not exist.
    lut_hits = dir(fullfile(repo_root, 'functions', 'data', 'p618_lookup_region_*f13.5GHz*.mat'));
    if ~isempty(lut_hits)
        Cfg_p618 = Cfg;
        Cfg_p618.Use_P618      = true;
        Cfg_p618.P618_LUT_File = lut_hits(1).name;
        data.p618_lut_file = lut_hits(1).name;
        data.link_p618 = link_calc_matrix(el_mat, az_mat, range_mat, lat_vec, lon_vec, link_cfg, Cfg_p618);
    end

    sinr = data.link_static.SINR;
    beam = data.link_static.serving_beam_idx;
    data.throughput_shared_modified   = calculate_throughput_matrix(sinr, beam, sat_id_mat, link_cfg.BeamGrid, link_cfg.B, true,  true);
    data.throughput_shared_shannon    = calculate_throughput_matrix(sinr, beam, sat_id_mat, link_cfg.BeamGrid, link_cfg.B, true,  false);
    data.throughput_unshared_modified = calculate_throughput_matrix(sinr, beam, sat_id_mat, link_cfg.BeamGrid, link_cfg.B, false, true);
end

function data = export_propagation(~)
% Satellite positions from the pure-math propagator and from the toolbox
% (two-body and SGP4), in both the Earth-fixed and the inertial frame.
    start_times = [datetime(2025, 6, 1, 12, 0, 0, 'TimeZone', 'UTC'), ...
                   datetime(2026, 5, 20, 6, 0, 0, 'TimeZone', 'UTC')];
    sample_time_s = 300;
    duration_s    = 86400;
    r_earth       = 6378.137e3;

    delta.Orbit_height = 1000e3;  delta.Inclination = 75;  delta.Num_planes = 4;
    delta.Sats_per_plane = 13;    delta.Phasing = 2;
    star.Orbit_height = 510e3;    star.Inclination = 90;   star.Num_planes = 7;
    star.Sats_per_plane = 22;     star.Min_elevation_UE = 20;  star.Min_latitude_deg = 54 + 35/60;

    data.delta = delta;  data.star = star;
    data.sample_time_s = sample_time_s;
    data.start_times_posix = posixtime(start_times);
    data.start_times_juliandate = juliandate(start_times);

    for e = 1:numel(start_times)
        t0 = start_times(e);
        time_steps_s = 0:sample_time_s:duration_s;
        epoch = struct();
        epoch.time_steps_s = time_steps_s;

        epoch.delta_fast_ecef = fast_walker_ecef(delta.Orbit_height, delta.Inclination, ...
            delta.Num_planes, delta.Sats_per_plane, delta.Phasing, time_steps_s, t0, false);
        epoch.star_fast_ecef = fast_walker_ecef(star.Orbit_height, star.Inclination, ...
            star.Num_planes, star.Sats_per_plane, 0, time_steps_s, t0, true, ...
            star.Min_elevation_UE, star.Min_latitude_deg);

        propagators = {'two-body-keplerian', 'sgp4'};
        tags        = {'kepler', 'sgp4'};
        for p = 1:numel(propagators)
            try
                sc = new_scenario(t0, duration_s, sample_time_s);
                sats = walkerDelta(sc, delta.Orbit_height + r_earth, delta.Inclination, ...
                    delta.Num_planes * delta.Sats_per_plane, delta.Num_planes, delta.Phasing, ...
                    Name="S4D", OrbitPropagator=propagators{p});
                [epoch.(['delta_' tags{p} '_ecef']), epoch.(['delta_' tags{p} '_inertial']), ...
                    epoch.(['delta_' tags{p} '_time_posix'])] = toolbox_states(sats);

                sc = new_scenario(t0, duration_s, sample_time_s);
                sats = generate_walker_star_scenario(sc, star.Orbit_height, star.Inclination, ...
                    star.Num_planes, star.Sats_per_plane, star.Min_elevation_UE, propagators{p}, star.Min_latitude_deg);
                [epoch.(['star_' tags{p} '_ecef']), epoch.(['star_' tags{p} '_inertial']), ...
                    epoch.(['star_' tags{p} '_time_posix'])] = toolbox_states(sats);
            catch ME
                epoch.([tags{p} '_error']) = ME.message;
            end
        end
        epochs{e} = epoch; %#ok<AGROW>
    end
    data.epochs = epochs;

    % SGP4 from two-line elements (the four OneWeb satellites used in plot_oneweb_tle_altitude)
    tle_lines = { ...
        'OW-61609', ...
        '1 61609U 24188R   26140.19895427 -.00000120  00000-0 -37973-3 0  9990', ...
        '2 61609  87.8870  41.8227 0000915 106.0390 254.0838 13.10369549 79625'; ...
        'OW-51629', ...
        '1 51629U 22012H   26140.14084356 -.00000497  00000-0 -14613-2 0  9993', ...
        '2 51629  87.8856  41.8567 0001890  77.6988 282.4351 13.10373994205610'; ...
        'OW-45149', ...
        '1 45149U 20008U   26140.18071808  .00000634  00000-0  17791-2 0  9999', ...
        '2 45149  87.8854  41.8403 0002488  80.3957 279.7451 13.10380156304515'; ...
        'OW-51651', ...
        '1 51651U 22012AF  26140.16244155  .00000302  00000-0  82907-3 0  9990', ...
        '2 51651  87.8855  41.8592 0002020  71.7990 288.3357 13.10375373205654'};
    tle_file = [tempname, '.tle'];
    fid = fopen(tle_file, 'w');
    for k = 1:size(tle_lines, 1)
        fprintf(fid, '%s\n%s\n%s\n', tle_lines{k, 1}, tle_lines{k, 2}, tle_lines{k, 3});
    end
    fclose(fid);
    tle_start = datetime(2026, 5, 20, 6, 0, 0, 'TimeZone', 'UTC');
    sc = new_scenario(tle_start, 7200, 30);
    sats = satellite(sc, tle_file, 'OrbitPropagator', 'sgp4');
    delete(tle_file);
    data.tle_lines = tle_lines;
    data.tle_start_posix = posixtime(tle_start);
    [data.tle_sgp4_ecef, data.tle_sgp4_inertial, data.tle_time_posix] = toolbox_states(sats);
end

function sc = new_scenario(start_time, duration_s, sample_time_s)
    sc = satelliteScenario;
    sc.StartTime  = start_time;
    sc.StopTime   = start_time + seconds(duration_s);
    sc.SampleTime = sample_time_s;
end

function [pos_ecef, pos_inertial, time_posix] = toolbox_states(sats)
% Positions as [3 x num_sats x num_times], matching fast_walker_ecef.
    [raw_ecef, ~, sim_times] = states(sats, 'CoordinateFrame', 'ecef');
    raw_inertial             = states(sats, 'CoordinateFrame', 'inertial');
    pos_ecef     = permute(raw_ecef,     [1, 3, 2]);
    pos_inertial = permute(raw_inertial, [1, 3, 2]);
    time_posix   = posixtime(sim_times);
end

function data = export_simulator_geometry(~)
% Coverage-only simulator output for both propagation backends.
    start_time = datetime('1-Jun-2025 12:00:00', 'TimeZone', 'UTC');
    lat_range  = [54+(35/60), 83+(40/60)];

    star.WalkerStar = true;   star.Orbit_height = 510e3;   star.Inclination = 90;
    star.Num_planes = 7;      star.Sats_per_plane = 22;    star.Phasing = 0;
    delta.WalkerStar = false; delta.Orbit_height = 1000e3; delta.Inclination = 75;
    delta.Num_planes = 4;     delta.Sats_per_plane = 13;   delta.Phasing = 2;

    configs = {star, delta};
    tags    = {'star', 'delta'};
    durations_h = [3, 24];
    [ue_lats, ue_lons] = generate_equal_area_ues(lat_range, [-180, 180], 200);
    data.ue_lats = ue_lats;  data.ue_lons = ue_lons;

    for c = 1:numel(configs)
        Cfg = configs{c};
        Cfg.Total_sats       = Cfg.Num_planes * Cfg.Sats_per_plane;
        Cfg.Min_elevation_UE = 20;
        Cfg.SampleTime       = 60;
        Cfg.Lat_range_deg    = lat_range;
        Cfg.StartTime        = start_time;
        Cfg.Flat_UE_array.Lats = ue_lats;
        Cfg.Flat_UE_array.Lons = ue_lons;
        for d = 1:numel(durations_h)
            Cfg.StopTime = start_time + hours(durations_h(d));
            for use_toolbox = [true, false]
                metrics = quiet_simulation(Cfg, false, use_toolbox);
                backend = 'fast';
                if use_toolbox, backend = 'toolbox'; end
                key = sprintf('%s_%dh_%s', tags{c}, durations_h(d), backend);
                data.(key).Cfg                    = Cfg;
                data.(key).Num_visible            = int16(metrics.Num_visible);
                data.(key).prob_coverage          = metrics.prob_coverage;
                data.(key).worst_coverage_percent = metrics.worst_coverage_percent;
                data.(key).minNumberSatellites    = metrics.minNumberSatellites;
                data.(key).meanNumberSatellites   = metrics.meanNumberSatellites;
            end
        end
    end
end

function data = export_simulator_link(~)
% Full simulator with link budget: the example scenario plus the default_config presets.
    height_km = 1000;  min_elevation_UE = 20;
    f_DL = 12e9;  FRF = 3;  Target_PFD_MHz = -125;
    [ue_lats, ue_lons] = generate_equal_area_ues([54+(35/60), 83+(40/60)], [-(73+(10/60)), 33+(30/60)], 100);

    Cfg.Orbit_height               = height_km * 1e3;
    Cfg.Min_elevation_UE           = min_elevation_UE;
    Cfg.SampleTime                 = 60;
    Cfg.FRF                        = FRF;
    Cfg.RU                         = 1;
    Cfg.Use_P618                   = false;
    Cfg.Modified_shannon           = true;
    Cfg.Simple_Atmospheric_Loss_dB = 1;
    Cfg.Share_bandwidth            = true;
    Cfg.Target_PFD_MHz             = Target_PFD_MHz;
    Cfg.StartTime                  = datetime('1-Jun-2025 12:00:00', 'TimeZone', 'UTC');
    Cfg.StopTime                   = datetime('1-Jun-2025 14:59:59', 'TimeZone', 'UTC');
    Cfg.Flat_UE_array.Lats         = ue_lats;
    Cfg.Flat_UE_array.Lons         = ue_lons;
    Cfg.DL.Direction = "DL";  Cfg.DL.f = f_DL;  Cfg.DL.B = 250e6;  Cfg.DL.NF = 5;  Cfg.DL.G_rx = 33;
    Cfg.DL.Tx_type = "array"; Cfg.DL.Rx_type = "array";
    Cfg.DL.G_tx     = get_adjusted_tx_gain(Cfg.Orbit_height, min_elevation_UE, f_DL);
    Cfg.DL.BeamGrid = calculate_hexagonal_beams(Cfg.DL.G_tx, f_DL, Cfg.Orbit_height, min_elevation_UE, Target_PFD_MHz, FRF);
    Cfg.WalkerStar     = true;
    Cfg.Num_planes     = 5;
    Cfg.Sats_per_plane = 13;
    Cfg.Total_sats     = 65;
    Cfg.Inclination    = 90;
    Cfg.Phasing        = 2.5;

    data.example_star_toolbox = link_run_to_matrices(Cfg, true);
    data.example_star_fast    = link_run_to_matrices(Cfg, false);

    bands = {'ku', 'ka', 'fr1'};
    types = {'walkerdelta', 'walkerstar'};
    for b = 1:numel(bands)
        for t = 1:numel(types)
            key = sprintf('default_%s_%s_fast', types{t}, bands{b});
            try
                Cfg_default = default_config(1000, types{t}, "medium", "short", bands{b});
                data.(key) = link_run_to_matrices(Cfg_default, false);
            catch ME
                data.([key '_error']) = ME.message;
            end
        end
    end
end

function run = link_run_to_matrices(Cfg, use_toolbox)
% Run the simulator with link budget and flatten the per-UE structs into matrices.
    metrics = quiet_simulation(Cfg, true, use_toolbox);
    sim = [metrics.UEs.SimData];
    dl  = [metrics.UEs.DL];
    absorption = [dl.Absorption];

    run.Cfg                    = metrics.Cfg;
    run.use_toolbox            = use_toolbox;
    run.worst_coverage_percent = metrics.worst_coverage_percent;
    run.prob_coverage          = metrics.prob_coverage;
    run.throughput_10pct       = metrics.throughput_10pct;
    run.throughput_mean        = metrics.throughput_mean;
    run.time_posix             = posixtime(sim(1).Time);
    run.Num_visible            = int16(vertcat(sim.Num_visible));
    run.SatID                  = vertcat(sim.SatID);
    run.Range                  = vertcat(sim.Range);
    run.Elevation_deg          = vertcat(sim.Elevation_deg);
    run.Azimuth_deg            = vertcat(sim.Azimuth_deg);
    link_fields = {'FSPL', 'Total_loss', 'PFD_W_MHz', 'Noise_density_dBmHz', 'Carrier_density_dBmHz', ...
        'Interference_density_dBmHz', 'SNR', 'SIR', 'SINR', 'serving_beam_idx', ...
        'serving_beam_signal_lin', 'interference_lin', 'Throughput'};
    for k = 1:numel(link_fields)
        run.(link_fields{k}) = vertcat(dl.(link_fields{k}));
    end
    run.Absorption_At = vertcat(absorption.At);
end

function metrics = quiet_simulation(Cfg, calc_link, use_toolbox) %#ok<INUSD>
    [~, metrics] = evalc('Constellation_simulator(Cfg, false, calc_link, use_toolbox)');
end

function data = export_existing_results(repo_root)
% Result files already in the repository, with MATLAB tables flattened to structs.
    files = { ...
        'optimal_constellations',  fullfile(repo_root, 'optimal_constellations.mat'); ...
        'population_star_global',  fullfile(repo_root, 'plotting_scripts', 'coverage_population_comparison', 'data', 'star_global.mat'); ...
        'population_delta_global', fullfile(repo_root, 'plotting_scripts', 'coverage_population_comparison', 'data', 'delta_global.mat'); ...
        'population_delta_lowlat', fullfile(repo_root, 'plotting_scripts', 'coverage_population_comparison', 'data', 'delta_lowlat.mat'); ...
        'population_delta_highlat', fullfile(repo_root, 'plotting_scripts', 'coverage_population_comparison', 'data', 'delta_highlat.mat'); ...
        'population_results_avg_visible', fullfile(repo_root, 'plotting_scripts', 'coverage_population_comparison', 'results_avg_visible.mat')};
    data = struct();
    for k = 1:size(files, 1)
        if isfile(files{k, 2})
            data.(files{k, 1}) = load(files{k, 2});
        end
    end
    lut_hits = dir(fullfile(repo_root, 'functions', 'data', 'p618_lookup_region_*.mat'));
    for k = 1:numel(lut_hits)
        loaded = load(fullfile(lut_hits(k).folder, lut_hits(k).name), 'LUT');
        data.(sprintf('p618_lut_%d', k)) = loaded.LUT;
        data.(sprintf('p618_lut_%d_file', k)) = lut_hits(k).name;
    end
    aalborg_file = fullfile(repo_root, 'functions', 'data', 'p618_aalborg_freq_elevation.mat');
    if isfile(aalborg_file)
        data.p618_aalborg_study = load(aalborg_file);
    end
end

function data = export_p618(~)
% Direct ITU-R P.618 evaluations for comparison with the Python replacement.
    if isempty(which('p618PropagationLosses'))
        data = [];
        return;
    end
    % From R2026a the toolbox evaluates P.618-14 and needs MathWorks' newer digital maps
    % (iturp618v14Maps.mat). They are not in the repository; name their folder in P618_MAPS_DIR.
    maps_dir = getenv('P618_MAPS_DIR');
    if ~isempty(maps_dir), addpath(maps_dir); end
    % latitude, longitude: Aalborg, Nuuk, Tromso, Longyearbyen, Reykjavik, Madrid, Singapore
    sites = [57.0488,   9.9217;
             64.18,   -51.72;
             69.65,    18.96;
             78.22,    15.65;
             64.15,   -21.94;
             40.40,    -3.70;
              1.35,   103.80];
    frequencies_Hz = [2.2e9, 12e9, 13.5e9, 20e9];
    elevations_deg = [10, 20, 30, 60, 90];
    exceedance_pct = 1;
    sz = [size(sites, 1), numel(frequencies_Hz), numel(elevations_deg)];
    At_dB = NaN(sz);  Ag_dB = NaN(sz);  Ac_dB = NaN(sz);  Ar_dB = NaN(sz);  As_dB = NaN(sz);  Tsky_K = NaN(sz);
    warning('off', 'all');
    restore_warnings = onCleanup(@() warning('on', 'all'));
    num_failed = 0;
    first_error = '';
    for s = 1:sz(1)
        for f = 1:sz(2)
            cfg = p618Config("Frequency", frequencies_Hz(f), "TotalAnnualExceedance", exceedance_pct);
            cfg.Latitude  = sites(s, 1);
            cfg.Longitude = sites(s, 2);
            for e = 1:sz(3)
                cfg.ElevationAngle = elevations_deg(e);
                try
                    [pl, ~, tsky] = p618PropagationLosses(cfg, "StationHeight", 0);
                    At_dB(s, f, e)  = pl.At;
                    Tsky_K(s, f, e) = tsky;
                    if isfield(pl, 'Ag'), Ag_dB(s, f, e) = pl.Ag; end
                    if isfield(pl, 'Ac'), Ac_dB(s, f, e) = pl.Ac; end
                    if isfield(pl, 'Ar'), Ar_dB(s, f, e) = pl.Ar; end
                    if isfield(pl, 'As'), As_dB(s, f, e) = pl.As; end
                catch point_error
                    % Left as NaN, for example where the digital maps are undefined.
                    num_failed = num_failed + 1;
                    if isempty(first_error), first_error = point_error.message; end
                end
            end
        end
    end
    data.sites_lat_lon  = sites;
    data.frequencies_Hz = frequencies_Hz;
    data.elevations_deg = elevations_deg;
    data.exceedance_pct = exceedance_pct;
    data.num_failed_points = num_failed;
    data.first_error = first_error;
    data.digital_maps_file = which('iturp618v14Maps.mat');
    if num_failed == prod(sz)
        error('export:p618', 'Every P.618 evaluation failed. First error: %s', first_error);
    end
    data.At_dB = At_dB;  data.Ag_dB = Ag_dB;  data.Ac_dB = Ac_dB;
    data.Ar_dB = Ar_dB;  data.As_dB = As_dB;  data.Tsky_K = Tsky_K;
end

function data = export_population(~)
% WorldPop statistics that the Python raster reader must reproduce.
    tif_path = which('ppp_2020_1km_Aggregated.tif');
    if isempty(tif_path)
        data = [];
        return;
    end
    [pop_data, R] = readgeoraster(tif_path);
    data.raster_size      = size(pop_data);
    data.raster_class     = class(pop_data);
    data.latitude_limits  = R.LatitudeLimits;
    data.longitude_limits = R.LongitudeLimits;

    n_rows = size(pop_data, 1);
    pop_per_row = zeros(n_rows, 1);
    block = 500;
    for r0 = 1:block:n_rows
        rows = r0:min(r0 + block - 1, n_rows);
        chunk = double(pop_data(rows, :));
        chunk(chunk < 0 | isnan(chunk)) = 0;
        pop_per_row(rows) = sum(chunk, 2);
    end
    center_col = ones(n_rows, 1) * round(size(pop_data, 2) / 2);
    [row_lats, ~] = intrinsicToGeographic(R, center_col, (1:n_rows).');
    data.row_lats    = row_lats;
    data.pop_per_row = pop_per_row;
    clear pop_data;

    boxes = {[54+(35/60), 83+(40/60)], [-(73+(10/60)), 33+(30/60)], 3000; ...
             [34.5, 60.2],             [-10, 30],                   20000};
    for k = 1:size(boxes, 1)
        rng(1);
        [lats, lons, total_pop] = generate_population_ues(boxes{k, 1}, boxes{k, 2}, boxes{k, 3});
        regions(k).lat_range     = boxes{k, 1}; %#ok<AGROW>
        regions(k).lon_range     = boxes{k, 2}; %#ok<AGROW>
        regions(k).people_per_ue = boxes{k, 3}; %#ok<AGROW>
        regions(k).total_pop     = total_pop;   %#ok<AGROW>
        regions(k).ue_lats       = lats;        %#ok<AGROW>
        regions(k).ue_lons       = lons;        %#ok<AGROW>
    end
    data.regions = regions;
end

function data = export_gridsearch_ladder(~)
% The three gridsearch stages on a small candidate grid with a FIXED start time,
% so the port can be compared candidate by candidate. Stage 1 and 2 run on every
% candidate that reaches them; stage 3 runs on a subset spread evenly over the
% stage-2 survivors (cheapest to most expensive). Rows not run hold NaN.
    max_stage3_runs = 40;
    start_time = datetime('1-Jun-2025 00:00:00', 'TimeZone', 'UTC');

    [~, master_delta] = evalc('synthesis_preset("regional_delta")');
    grid_delta = build_grid(4:5, 12:15, 70:2:80, false);
    data.delta = run_ladder(master_delta, grid_delta, 1000, start_time, max_stage3_runs);

    [~, master_star] = evalc('synthesis_preset("star")');
    grid_star = build_grid(4:6, 11:15, 90, true);
    data.star = run_ladder(master_star, grid_star, 1000, start_time, max_stage3_runs);

    data.start_time_posix = posixtime(start_time);
    data.columns = 'Num_planes, Sats_per_plane, Inclination, Phasing, Total_sats';
end

function grid = build_grid(planes, sats_per_plane, inclinations, walker_star)
    grid = zeros(0, 5);
    for p = planes
        for s = sats_per_plane
            if walker_star, phasing_vec = p / 2; else, phasing_vec = 0:(p - 1); end
            for f = phasing_vec
                for inc = inclinations
                    grid(end + 1, :) = [p, s, inc, f, p * s]; %#ok<AGROW>
                end
            end
        end
    end
    grid = sortrows(grid, 5);
end

function out = run_ladder(master, grid, orbit_height_km, start_time, max_stage3_runs)
    n = size(grid, 1);
    coverage_stage1 = NaN(n, 1);
    coverage_stage2 = NaN(n, 1);
    coverage_stage3 = NaN(n, 1);

    for k = 1:n
        coverage_stage1(k) = ladder_stage(master, grid(k, :), orbit_height_km, start_time, master.Ultrafast, false);
    end
    fprintf('  ladder: stage 1 done, %d of %d reach stage 2\n', nnz(coverage_stage1 >= 99), n);

    for k = find(coverage_stage1 >= 99).'
        coverage_stage2(k) = ladder_stage(master, grid(k, :), orbit_height_km, start_time, master.Fast, true);
    end
    survivors = find(coverage_stage2 >= 99.9);
    fprintf('  ladder: stage 2 done, %d reach stage 3\n', numel(survivors));

    if numel(survivors) > max_stage3_runs
        survivors = survivors(unique(round(linspace(1, numel(survivors), max_stage3_runs))));
    end
    for k = survivors.'
        coverage_stage3(k) = ladder_stage(master, grid(k, :), orbit_height_km, start_time, master.Detailed, true);
        fprintf('  ladder: %dx%d i=%.0f F=%g  stage 3 coverage %.5f%%\n', ...
            grid(k, 1), grid(k, 2), grid(k, 3), grid(k, 4), coverage_stage3(k));
    end

    out.Master_config   = master;
    out.orbit_height_km = orbit_height_km;
    out.grid            = grid;
    out.coverage_stage1 = coverage_stage1;
    out.coverage_stage2 = coverage_stage2;
    out.coverage_stage3 = coverage_stage3;
    out.max_stage3_runs = max_stage3_runs;
end

function coverage = ladder_stage(master, candidate, orbit_height_km, start_time, stage, use_toolbox)
% One gridsearch stage for one candidate row [planes, sats per plane, inclination, phasing, total].
    Cfg.StartTime        = start_time;
    Cfg.StopTime         = start_time + hours(stage.Duration_h);
    Cfg.SampleTime       = master.SampleTime;
    Cfg.Min_elevation_UE = master.Min_elevation_UE;
    Cfg.WalkerStar       = logical(master.WalkerStar);
    Cfg.Orbit_height     = orbit_height_km * 1e3;
    Cfg.Num_planes       = candidate(1);
    Cfg.Sats_per_plane   = candidate(2);
    Cfg.Inclination      = candidate(3);
    Cfg.Phasing          = candidate(4);
    Cfg.Total_sats       = candidate(5);
    Cfg.Lat_range_deg    = master.Lat_range_deg;
    [Cfg.Flat_UE_array.Lats, Cfg.Flat_UE_array.Lons] = ...
        generate_equal_area_ues(master.Lat_range_deg, [-180, 180], stage.Num_UEs);
    metrics  = quiet_simulation(Cfg, false, use_toolbox);
    coverage = metrics.worst_coverage_percent;
end

function data = export_historic_sweep(~)
% An earlier optimal_constellations.mat taken from git history (the paper's Walker Delta
% sweep over 71 altitudes). Its table cannot be read outside MATLAB. Extract it first:
%   git show 5ac575c:optimal_constellations.mat > /tmp/historic.mat
% and name the file in HISTORIC_SWEEP_MAT and the commit in HISTORIC_SWEEP_COMMIT.
    source_file = getenv('HISTORIC_SWEEP_MAT');
    if isempty(source_file) || ~exist(source_file, 'file')
        data = [];
        return;
    end
    data = load(source_file);
    data.source_commit = getenv('HISTORIC_SWEEP_COMMIT');
end

function data = export_sweep_results(repo_root)
% Summaries of earlier sweeps in simulation_output/ (the numbers behind the paper).
% The full per-candidate grids are left out to keep the export small.
    sim_dir = fullfile(repo_root, 'simulation_output');
    hits = dir(fullfile(sim_dir, '*', 'Master_Altitude_Sweep_Results.mat'));
    if isempty(hits)
        data = [];
        return;
    end
    keep = {'orbit_height_km', 'worst_accepted_sats', 'all_candidates', 'target_num_candidates', ...
        'n_full_grid', 'n_total_grid', 'n_stage1', 'n_stage2', 'n_stage3', 'avg_t1_s', 'avg_t2_s', ...
        'avg_t3_s', 'wall_time_s', 'num_workers', 'candidates_found', 'runs_skipped'};
    sweeps = cell(1, numel(hits));
    for k = 1:numel(hits)
        [~, folder_name] = fileparts(hits(k).folder);
        sweep = struct();
        sweep.folder     = folder_name;
        sweep.checkpoint = load(fullfile(hits(k).folder, hits(k).name));
        run_hits = dir(fullfile(hits(k).folder, 'gridsearch_runs', '*', 'plot_data.mat'));
        runs = cell(1, numel(run_hits));
        for r = 1:numel(run_hits)
            loaded = load(fullfile(run_hits(r).folder, run_hits(r).name), 'plot_data');
            [~, run_name] = fileparts(run_hits(r).folder);
            summary = struct('run_folder', run_name);
            for f = 1:numel(keep)
                if isfield(loaded.plot_data, keep{f})
                    summary.(keep{f}) = loaded.plot_data.(keep{f});
                end
            end
            runs{r} = summary;
        end
        sweep.runs = runs;
        sweeps{k} = sweep;
    end
    data.sweeps = sweeps;
end

% =========================================================================
%  Helpers
% =========================================================================

function y = to_plain(x)
% Convert tables, strings, datetimes and other objects into types that a plain
% -v7 MAT-file reader outside MATLAB understands.
    if istable(x)
        y = to_plain(table2struct(x, 'ToScalar', true));
    elseif isdatetime(x)
        y = posixtime(x);
    elseif isduration(x)
        y = seconds(x);
    elseif isstring(x)
        x(ismissing(x)) = "";
        if isscalar(x), y = char(x); else, y = cellstr(x); end
    elseif iscategorical(x)
        y = cellstr(x);
    elseif isstruct(x)
        y = x;
        names = fieldnames(x);
        for i = 1:numel(x)
            for j = 1:numel(names)
                y(i).(names{j}) = to_plain(x(i).(names{j}));
            end
        end
    elseif iscell(x)
        y = cellfun(@to_plain, x, 'UniformOutput', false);
    elseif isa(x, 'function_handle')
        y = func2str(x);
    elseif isnumeric(x) || islogical(x) || ischar(x)
        y = x;
    else
        y = sprintf('<%s object not exported>', class(x));
    end
end

function found = find_stored_errors(value, where)
% Lists the errors a section caught and stored (fields named *error), so the log shows them.
    found = {};
    if iscell(value)
        for k = 1:numel(value)
            found = [found, find_stored_errors(value{k}, sprintf('%s{%d}', where, k))]; %#ok<AGROW>
        end
    elseif isstruct(value)
        for k = 1:numel(value)
            names = fieldnames(value);
            for n = 1:numel(names)
                here = sprintf('%s.%s', where, names{n});
                item = value(k).(names{n});
                if endsWith(names{n}, 'error') && ischar(item) && ~isempty(item)
                    found{end + 1} = sprintf('%s: %s', here, item); %#ok<AGROW>
                else
                    found = [found, find_stored_errors(item, here)]; %#ok<AGROW>
                end
            end
        end
    end
end

function log_line(fid, fmt, varargin)
    msg = sprintf(fmt, varargin{:});
    fprintf('%s\n', msg);
    fprintf(fid, '%s\n', msg);
end
