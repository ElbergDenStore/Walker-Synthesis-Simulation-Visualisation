"""Two people use the website in a real browser (visit.js).

Skipped where Node, its package Playwright or a browser is missing.
"""

import json
import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.web.conftest import running_server
from walkersim.config import preset_path

VISIT = Path(__file__).with_name("visit.js")
CAN_START_A_BROWSER = """
const { chromium } = require("playwright");
const installed = "/opt/pw-browsers/chromium";
const options = require("fs").existsSync(installed) ? { executablePath: installed } : {};
chromium.launch(options).then((browser) => browser.close()).catch(() => process.exit(1));
"""


@pytest.fixture
def address(tmp_path: Path) -> Iterator[str]:
    """Start the website, and return its address."""
    with running_server(tmp_path / "data") as (port, _):
        yield f"http://127.0.0.1:{port}"


def test_two_people_search_wait_and_read_their_results(address: str, tmp_path: Path) -> None:
    node = shutil.which("node")
    if node is None or subprocess.run([node, "-e", CAN_START_A_BROWSER], capture_output=True).returncode != 0:
        pytest.skip("Node, its package playwright or a browser is not installed")
    # To keep the pictures, for example for docs/images: WALKERSIM_PICTURES=folder
    pictures = Path(os.environ.get("WALKERSIM_PICTURES", tmp_path))
    visit = subprocess.run(
        [node, str(VISIT), address, str(pictures)], capture_output=True, text=True, timeout=300
    )
    assert visit.returncode == 0, visit.stderr
    seen = json.loads(visit.stdout)

    assert seen["errors"] == []
    assert seen["otherHosts"] == []
    assert not seen["phoneIsTooWide"]
    assert seen["bandTop"] == "-57.8"  # the map followed the list: the northern edge of Denmark
    assert seen["placeAfterEdit"] == ["Denmark"]
    assert seen["threePlaces"] == ["Denmark", "New Zealand", "Norway"]
    assert (seen["marks"], seen["bandsAskedFor"]) == (3, 2)
    assert "between 34.4° and 71.2° from the equator, north and south" in seen["about"]
    two = ["Denmark", "New Zealand"]
    assert seen["titleOfPlaces"].startswith("Denmark and New Zealand, minimum elevation")
    assert seen["placesAfterBack"] == seen["placesOfJob"] == seen["placesBroughtBack"] == two
    assert seen["placesWithOwnBand"] == []
    assert seen["example"] == preset_path("iris2").read_text(encoding="utf-8")
    assert "latitude_range_deg = [10.0, 20.0]" in seen["ownText"]
    assert seen["southHandle"] == "59.8° N"
    assert seen["handlesAfterBack"] == ["60.9° N", "54.6° N"]
    assert "Someone else's: running" in seen["queue"] and "Yours: waiting" in seen["queue"]
    assert seen["matchesAtFirst"] == 0 and seen["mostMatches"] == 5
    assert seen["nearMiss"][0] == "Denmark"
    assert seen["towns"]["nuuk"][0] == "Greenland, all of it, with Nuuk"
    assert seen["towns"]["rome"][0] == "Italy, all of it, with Rome"
    (not_found,) = seen["towns"]["aarhus"]
    assert "Type the country instead, for example Greenland" in not_found
    assert seen["whileTyping"] == ["India"]
    assert seen["chosenTwice"] == ["India", "Denmark"]
    assert seen["exampleChosen"] == ["India", "Greenland"]
    assert seen["afterRefusal"] == ["India", "Greenland", "Iceland"]
    assert seen["phonePlaces"] == ["Denmark", "Iceland", "Norway"]
    assert not seen["isOpenAtFirst"]
    assert 0 <= seen["entryTop"] < 200
    assert seen["scrolledWithoutScripts"]
    assert seen["result"] == "22 satellites"
    assert seen["words"].startswith("2 orbital planes of 11 satellites, inclination")
    assert seen["numPictures"] == 2
    assert seen["miss"].endswith("are not enough")
    assert seen["suggestedNumber"] == "30"
    assert re.fullmatch(r"\d+\.\d\d° above the horizon", seen["bestElevation"])
    assert seen["bestElevationInWords"].startswith("With at most 30 satellites, one always stands at least")
    assert float(seen["suggestedElevation"]) > float(seen["bestElevation"].partition("°")[0])
    assert seen["elevationHeadline"] == ["How good can N satellites be for YOUR region?"]
    assert "min_satellites_in_view = 2" in seen["elevationText"]
    assert seen["placesAfterBothQuestions"] == ["Iceland"]
    assert seen["loopsWhileClosed"] == 0
    assert "earth-turns.avif" in seen["loopsOnceOpen"]
