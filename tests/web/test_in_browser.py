"""Two people use the website in a real browser (visit.js).

Skipped where Node, its package Playwright or a browser is missing.
"""

import json
import os
import shutil
import signal
import socket
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.web.conftest import wait_until
from walkersim.web.worker import PROGRAM

VISIT = Path(__file__).with_name("visit.js")
CAN_START_A_BROWSER = """
const { chromium } = require("playwright");
const installed = "/opt/pw-browsers/chromium";
const options = require("fs").existsSync(installed) ? { executablePath: installed } : {};
chromium.launch(options).then((browser) => browser.close()).catch(() => process.exit(1));
"""


@pytest.fixture
def address(tmp_path: Path) -> Iterator[str]:
    """Start `walkersim serve` as a person does, and return its address."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    arguments = [*PROGRAM, "serve", "--port", str(port), "--data", str(tmp_path / "data")]
    server = subprocess.Popen(arguments, stdout=subprocess.DEVNULL)

    def answers() -> bool:
        assert server.poll() is None, "the server has stopped"
        with socket.socket() as attempt:
            return attempt.connect_ex(("127.0.0.1", port)) == 0

    wait_until(answers)
    yield f"http://127.0.0.1:{port}"
    server.send_signal(signal.SIGINT)
    server.wait(30)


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
    assert seen["placeAfterEdit"] == "Denmark"
    assert "Someone else's: running" in seen["queue"] and "Yours: waiting" in seen["queue"]
    assert seen["result"] == "24 satellites"
    assert seen["words"].startswith("2 rings of 12 satellites, tilted")
    assert "The worst gap is at latitude" in seen["explanation"]
