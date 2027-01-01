"""How wide a country is at each of its latitudes, from its outline and not from its box.

    python -m walkersim.synthesis.regional.outlines

The argument that a wide region sees all that its band sees (`walker_search.py`) asks for the width at every
latitude. This writes `data/regional_designs/outline_widths.csv`, for two countries of `cases.py` whose boxes
are wide enough. The outlines are those of the website's places (Natural Earth, 1:50 million); Cartopy
downloads them the first time.
"""

from pathlib import Path

from walkersim.orbit_history.csv_table import Row, write_rows

COUNTRIES = ("Greenland", "Indonesia")
STEP_deg = 0.1
"""From one latitude to the next."""
TABLE = Path("data/regional_designs/outline_widths.csv")
ABOUT = (
    "One country at one latitude: degrees of longitude from its westernmost to its easternmost land, and how "
    "many of them are land (Natural Earth, 1:50 million)."
)


def width_rows(country: str) -> list[Row]:
    """Return a row for each latitude, whole steps of `STEP_deg`, at which a country has land."""
    from cartopy.io import shapereader
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    records = shapereader.Reader(shapereader.natural_earth("50m", "cultural", "admin_0_map_units")).records()
    outline = unary_union([record.geometry for record in records if record.attributes["ADMIN"] == country])
    _, south_deg, _, north_deg = outline.bounds
    rows = []
    for step in range(round(south_deg / STEP_deg) - 1, round(north_deg / STEP_deg) + 2):
        latitude_deg = round(step * STEP_deg, 1)
        land = outline.intersection(LineString([(-180, latitude_deg), (180, latitude_deg)]))
        if land.length > 0:
            west_deg, _, east_deg, _ = land.bounds
            rows.append(
                {
                    "country": country,
                    "latitude_deg": latitude_deg,
                    "west_to_east_deg": round(east_deg - west_deg, 1),
                    "land_deg": round(land.length, 1),
                }
            )
    return rows


if __name__ == "__main__":
    write_rows(TABLE, [row for country in COUNTRIES for row in width_rows(country)], ABOUT)
