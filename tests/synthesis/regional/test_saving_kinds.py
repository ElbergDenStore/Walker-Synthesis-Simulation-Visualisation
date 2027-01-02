"""Where the gaps of a design are, and the columns of `savings.csv` about the band a little higher."""

import pytest

from tests.synthesis.regional.stored_rows import KINDS, ROWS, SAVINGS
from walkersim.synthesis.regional.saving_kinds import SavingKind, has_kind, kind_of, kind_rows
from walkersim.synthesis.regional.savings import saving_row

STORED = {(table, row["region"], row["min_elevation_deg"], row["track"]): row for table, row in ROWS}


@pytest.mark.parametrize(
    ("without_gap", "with_gap", "kind"),
    [
        ([(1.0, 4.0)], [(0.0, 1.0)], SavingKind.AT_AN_END),
        ([(1.0, 4.0)], [(0.0, 1.0), (4.0, 4.5)], SavingKind.AT_AN_END),
        ([(0.0, 1.0), (2.0, 4.0)], [(1.0, 2.0)], SavingKind.IN_THE_MIDDLE),
        ([(0.0, 1.0)], [(1.0, 4.0)], SavingKind.AT_MOST_LATITUDES),
        ([], [(0.0, 4.0)], SavingKind.AT_MOST_LATITUDES),
    ],
)
def test_the_kind_of_a_saving_is_where_its_gaps_are(without_gap, with_gap, kind):
    assert kind_of(without_gap, with_gap) is kind


@pytest.mark.parametrize(
    "key",
    [
        ("outlines", "New Zealand's main islands", "25.0", "13/1"),
        ("outlines", "Denmark", "25.0", "12/1"),
        ("cases", "Denmark", "25.0", "13/1"),
    ],
    ids=lambda key: f"{key[1]}, {key[3]}",
)
def test_a_stored_kind_is_made_again(key):
    (made,) = kind_rows(key[0], STORED[key])
    assert {name: str(value) for name, value in made.items()} == KINDS[key]


def test_every_saving_of_a_box_or_an_outline_has_its_kind():
    asked = {key for key, row in STORED.items() if key[0] in ("cases", "outlines") and has_kind(row)}
    assert KINDS.keys() == asked
    for row in KINDS.values():
        if row["band_sats_of_covered"]:
            assert int(row["band_sats_of_covered"]) <= int(row["regional_sats"])


@pytest.mark.parametrize(
    "key",
    [("outlines", "New Zealand's main islands", "25.0", "13/1"), ("outlines", "Denmark", "25.0", "12/1")],
    ids=lambda key: key[1],
)
def test_a_stored_saving_is_made_again(key):
    """All columns: the band at the height, 1 and 5 km higher, and the elevations with SGP4."""
    made = saving_row(key[0], STORED[key])
    assert {name: str(value) for name, value in made.items()} == SAVINGS[key]
