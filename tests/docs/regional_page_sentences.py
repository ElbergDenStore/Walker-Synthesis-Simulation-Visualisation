"""The sentences of docs/regional.md that hold numbers, made from the stored tables of the four studies."""

from tests.docs.regional_page_tables import first_gap, row_of, rows_of
from tests.synthesis.regional.document_sentences import to_quote
from walkersim.plotting.figures.regional_overview import REGION, low_orbit_cost

ELLIPSE = "24 h, still apogee"
HIGHEST = row_of("regional_ellipses/fewest", region=REGION, min_elevation_deg=20, orbit=ELLIPSE)
AT_40 = row_of("regional_ellipses/fewest", region=REGION, min_elevation_deg=40, orbit=ELLIPSE)
ROUNDEST = row_of("regional_ellipses/gentlest", region=REGION, min_elevation_deg=20, orbit=ELLIPSE)
WALKERS = {
    elevation: row_of(
        "regional_ellipses/walker", region=REGION, min_elevation_deg=elevation, orbit_height_km=1000
    )
    for elevation in (20, 40)
}
GEOSTATIONARY = row_of(
    "regional_ellipses/fewest", region="Denmark", min_elevation_deg=20, orbit="geostationary"
)
ASBM = row_of("real_regional/beside_walker", system="ASBM")
NUMBERS = {"1": "one", "2": "two", "5": "five"}


def two_ellipses() -> str:
    assert AT_40["num_sats"] == HIGHEST["num_sats"] == "2"
    return (
        f"Two satellites on ellipses of 24 hours serve all of the Nordic region up to the Pole. The smallest "
        f"Walker constellation at 1000 km has {WALKERS[20]['num_sats']} for 20° and "
        f"{WALKERS[40]['num_sats']} "
        "for 40°"
    )


def price() -> str:
    return (
        f"They are up to {int(HIGHEST['farthest_km']):,} km away. That costs "
        f"{HIGHEST['extra_loss_dB']} dB more "
        f"loss than from 1000 km, and {float(HIGHEST['delay_ms']):.0f} ms up and down in place of "
        f"{low_orbit_cost(1000).delay_ms:.0f}"
    )


def one_geostationary() -> str:
    assert GEOSTATIONARY["num_sats"] == "1"
    return f"It stands at {float(GEOSTATIONARY['always_above_deg']):.1f}° or higher over all of Denmark"


def place() -> str:
    row = row_of(
        "regional_designs/savings",
        table="cases",
        region="One place at 55° north",
        min_elevation_deg=25,
        track="15/1",
    )
    assert row["regional_sats"] == row["regional_planes"]
    return (
        f"At 55° north {row['regional_sats']} satellites do for {row['band_sats']} at the same height "
        f"({row['band_sats_5_km_higher']} from 5 km higher), at 25° and "
        f"{float(row['orbit_height_km']):.0f} km"
    )


def irregular() -> str:
    place, denmark = (
        row_of("beyond_walker/savings", region=region, min_elevation_deg=20, track=track)
        for region, track in (("One place at 35° north", "12/1"), ("Denmark", "15/1"))
    )
    assert place["band_sats"] == place["band_sats_5_km_higher"]
    assert denmark["band_sats"] == denmark["band_sats_5_km_higher"]
    return (
        f"For one place at 35° north {place['sats']} do for {place['band_sats']} at 20° and "
        f"{float(place['orbit_height_km']):.0f} km, also against the band 5 km higher. Denmark's "
        f"{denmark['sats']} "
        f"for {denmark['band_sats']} ({float(denmark['orbit_height_km']):.0f} km) have gaps when "
        "flown with SGP4"
    )


def two_shells() -> str:
    costs = [float(row["cost_at_least_if_both_slip"]) for row in rows_of("beyond_walker/splits")]
    least_pct, most_pct = (100 * (cost - 1) for cost in (min(costs), max(costs)))
    return (
        f"two that slip past each other cost {least_pct:.0f} to {most_pct:.0f} % more than one at the "
        "heights and for the bands looked at"
    )


def left_alone() -> str:
    by_sgp4 = row_of(
        "regional_ellipses/left_alone", table="gentlest", region=REGION, min_elevation_deg=20, orbit=ELLIPSE
    )["sgp4_first_gap_day"]
    return (
        f"The first gap of Denmark's geostationary satellite was seen on "
        f"{first_gap('fewest', 'geostationary', 'Denmark')}, and that of the roundest Nordic ellipses on "
        f"{first_gap('gentlest', ELLIPSE)} by one calculation and day {by_sgp4} by another"
    )


def arctic() -> str:
    assert ASBM["walker_sats_are_fewest"] == "True"
    return (
        f"Norway's {NUMBERS[ASBM['num_sats']]} ASBM satellites keep one above 20° from "
        f"{float(ASBM['south_deg']):.0f}° north to the Pole, where a Walker constellation at 1000 km takes "
        f"{ASBM['walker_sats']}"
    )


def quoted_ellipses() -> str:
    return (
        "Two satellites on 24-hour ellipses always keep one at 20° or higher over the Nordic "
        "countries up to the "
        "Pole, if engines hold their orbits. The smallest Walker constellation at 1000 km has "
        f"{WALKERS[20]['num_sats']}. "
        f"The two are up to {int(HIGHEST['farthest_km']):,} km away, which costs up to "
        f"{HIGHEST['extra_loss_dB']} dB "
        "more free-space loss than from 1000 km at 20°."
    )


def far_islands() -> str:
    wanted = {"region": "New Zealand", "min_elevation_deg": 25, "track": "15/1"}
    saving = row_of("regional_designs/savings", table="outlines", **wanted)
    without = min(int(row["band_sats"]) for row in rows_of("regional_designs/edges", **wanted))
    return (
        f"New Zealand's {saving['regional_sats']} for {saving['band_sats']} need its small "
        "islands far in the "
        f"south: a band without them takes {without}"
    )


def greenland() -> str:
    row = row_of("regional_designs/savings", table="outlines", region="Greenland")
    return (
        f"Greenland's {row['regional_sats']} for {row['band_sats']} are {row['regional_sats']} for "
        f"{row['band_sats_1_km_higher']} from 1 km higher"
    )


def low_shells() -> str:
    shells = rows_of("real_regional/low_bands")
    alike = [row for row in shells if row["name"] != "YAOGAN" or not row["shell"].startswith("955")]
    assert (len(shells), len(alike)) == (17, 16)
    return (
        f"Of {len(shells)} low shells of today within 50° of the equator, {len(alike)} serve all "
        "longitudes alike"
    )


SENTENCES = (
    *(
        two_ellipses(),
        price(),
        one_geostationary(),
        place(),
        irregular(),
        two_shells(),
        left_alone(),
        arctic(),
    ),
    *(to_quote(), quoted_ellipses(), far_islands(), greenland(), low_shells()),
)
