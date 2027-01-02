"""The sentences of docs/regional.md that hold numbers, made from the stored tables of the four studies."""

from tests.docs.regional_page_tables import HERE, first_gap, row_of, rows_of, usable_savings
from tests.synthesis.regional.document_sentences import lost_in_the_north, to_quote
from walkersim.plotting.figures.regional_overview import REGION, low_orbit_cost

NEAREST = row_of("regional_ellipses/fewest", **HERE, orbit="8 h, held apogee")
HIGHEST = row_of("regional_ellipses/fewest", **HERE, orbit="24 h, still apogee")
WALKERS = {
    elevation: row_of(
        "regional_ellipses/walker", region=REGION, min_elevation_deg=elevation, orbit_height_km=1000
    )["num_sats"]
    for elevation in (20, 40)
}
ASBM = row_of("real_regional/beside_walker", system="ASBM")


def whole_percent(share: float) -> int:
    """Round as people do: a half upwards."""
    return int(100 * share + 0.5)


def low_sizes() -> str:
    """The savings of the low table, in its order."""
    new_zealand, islands, denmark, at_55, at_35 = (
        f"{row['regional_sats']} satellites for {row['band_sats']} "
        f"({whole_percent(1 - int(row['regional_sats']) / int(row['band_sats']))} %)"
        for row in usable_savings()
    )
    wanted = {"region": "New Zealand", "min_elevation_deg": 25, "track": "15/1"}
    without = min(int(row["band_sats"]) for row in rows_of("regional_designs/edges", **wanted))
    trial = row_of(
        "regional_designs/cases", region="One place at 35° north", min_elevation_deg=20, track="15/1"
    )
    return (
        f"New Zealand with its small islands far in the south: {new_zealand}, but a band without "
        "those islands "
        f"takes {without}. Its main islands: {islands}. Denmark: {denmark}. One place at 55° north: "
        f"{at_55}. One "
        f"place at 35° north: {at_35}, with an irregular pattern; an older trial has "
        f"{trial['irregular_sats']} for {trial['irregular_band_sats']}, without a flight with SGP4"
    )


def south_only() -> str:
    rows = [
        row
        for row in rows_of("regional_designs/savings", table="outlines")
        if row["region"].startswith("New Zealand")
    ]
    largest = max(rows, key=lambda row: int(row["band_sats"]) - int(row["regional_sats"]))
    assert float(largest["sgp4_spare_deg_mirrored"]) < 0
    return (
        f"New Zealand is helped by being in the south: {lost_in_the_north()} of its "
        f"{len(rows)} "
        "designs would have a gap in the north, the largest saving among them"
    )


def planes_and_height() -> str:
    higher_km = [int(row["km_higher"]) for row in usable_savings()]
    few = min(
        rows_of("regional_designs/fewer_planes", region="One place at 55° north", num_planes=4),
        key=lambda row: int(row["num_sats"]),
    )
    (at_55,) = [row for row in usable_savings() if row["region"] == few["region"]]
    return (
        f"At 55° north the {at_55['regional_sats']} satellites need {at_55['regional_planes']} planes, where "
        f"{few['num_sats']} in {few['num_planes']} planes serve the band. And the band needs as few "
        f"satellites from {min(higher_km)} to {max(higher_km)} km higher"
    )


def two_shells() -> str:
    rows = rows_of("beyond_walker/splits")
    least = [float(row["cost_at_least_if_both_slip"]) for row in rows]
    met = [float(row["cost"]) for row in rows if float(row["border_deg"]) < 90]  # at 90 it is no real pair
    return (
        "Two Walker shells whose planes and satellites slip past each other cost at least "
        f"{whole_percent(min(least) - 1)} to {whole_percent(max(least) - 1)} % more than one, by region and "
        f"height; that is proven. The cheapest pairs met cost {whole_percent(min(met) - 1)} to "
        f"{whole_percent(max(met) - 1)} % more"
    )


def two_satellites() -> str:
    at_40 = row_of(
        "regional_ellipses/fewest", region=REGION, min_elevation_deg=40, orbit="24 h, still apogee"
    )
    assert NEAREST["num_sats"] == HIGHEST["num_sats"] == at_40["num_sats"] == "2"
    return (
        "Two satellites on ellipses always keep one at 20° or higher, if engines hold their orbits; "
        "the smallest "
        f"Walker constellation at 1000 km has {WALKERS[20]}. At 40° it is still two, against {WALKERS[40]}"
    )


def price() -> str:
    return (
        f"They cost {NEAREST['extra_loss_dB']} to {HIGHEST['extra_loss_dB']} dB more loss than a "
        "satellite at "
        f"1000 km, and {float(NEAREST['delay_ms']):.0f} to {float(HIGHEST['delay_ms']):.0f} ms up and down "
        f"in place of {low_orbit_cost(1000).delay_ms:.0f}"
    )


def two_ends() -> str:
    return (
        f"The near end is an ellipse of 8 hours, up to {int(NEAREST['farthest_km']):,} km away; "
        "engines must hold "
        "its apogee, and left alone its first gap was seen on "
        f"{first_gap('fewest', '8 h, held apogee')}. The far end "
        "is the ellipse of 24 hours that stands highest in the sky, up to "
        f"{int(HIGHEST['farthest_km']):,} km "
        f"away; left alone: {first_gap('fewest', '24 h, still apogee')}"
    )


def one_geostationary() -> str:
    at_20, at_25 = (
        row_of("regional_ellipses/fewest", region="Denmark", min_elevation_deg=deg, orbit="geostationary")
        for deg in (20, 25)
    )
    assert (at_20["num_sats"], at_25["num_sats"]) == ("1", "")
    return (
        f"It stands at {float(at_20['always_above_deg']):.1f}° or higher over all of Denmark. So it "
        "is enough for "
        "20°, and not for 25°"
    )


def arctic() -> str:
    assert ASBM["walker_sats_are_fewest"] == "True" and ASBM["num_sats"] == "2"
    return (
        f"Norway's two ASBM satellites keep one at 20° or higher from {float(ASBM['south_deg']):.0f}° "
        "north to the "
        f"Pole. They are up to {int(ASBM['range_km_farthest']):,} km away, for "
        f"{float(ASBM['more_loss_dB_farthest']):.0f} dB more loss. A Walker constellation at 1000 km takes "
        f"{ASBM['walker_sats']}, or {ASBM['walker_sats_in_few_planes']} in "
        f"{ASBM['walker_few_planes']} planes, "
        "which serve the far south as well"
    )


def quoted_ellipses() -> str:
    return (
        "Two satellites on ellipses always keep one at 20° or higher over the Nordic countries up to "
        "the Pole, if "
        f"engines hold their orbits. The smallest Walker constellation at 1000 km has {WALKERS[20]}. "
        "The two cost "
        f"{NEAREST['extra_loss_dB']} dB more free-space loss than a satellite at 1000 km, if engines "
        "also hold "
        f"the apogee of their orbits, and up to {HIGHEST['extra_loss_dB']} dB for the design that "
        "stands highest."
    )


def shown_of_all() -> str:
    num_all = len(rows_of("regional_designs/savings")) + len(rows_of("beyond_walker/savings"))
    return f"These are {len(usable_savings())} of the {num_all} savings that were found"


def alike_shells() -> str:
    shells = rows_of("real_regional/low_bands")
    alike = [row for row in shells if not row["shell"].startswith("955")]
    shares = [float(row[f"fewest_over_most_at_{at}"]) for row in alike for at in ("equator", "edge")]
    return (
        f"Our rule finds {len(shells)} low shells of today within 50° of the equator. In {len(alike)} "
        "of them the "
        f"longitude that sees fewest satellites has {100 * min(shares):.0f} to "
        f"{100 * max(shares):.1f} % of what the "
        "best one has"
    )


def irregular_ellipses() -> str:
    rows = rows_of("regional_ellipses/irregular")
    tried = {(row["region"], row["min_elevation_deg"], row["orbit"]) for row in rows}
    beaten = {
        (row["region"], row["min_elevation_deg"], row["orbit"]) for row in rows if row["serves"] == "True"
    }
    return f"in a trial they beat {len(beaten)} of {len(tried)} numbers"


SENTENCES = (
    *(low_sizes(), south_only(), planes_and_height(), two_shells(), two_satellites(), price(), two_ends()),
    *(one_geostationary(), arctic(), to_quote(), quoted_ellipses(), shown_of_all(), alike_shells()),
    irregular_ellipses(),
)
