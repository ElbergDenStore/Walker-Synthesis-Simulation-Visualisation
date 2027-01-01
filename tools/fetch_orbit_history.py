"""Downloads the element sets and the solar record behind docs/real_constellations.md.

    python3 tools/fetch_orbit_history.py today runs/orbit_history     # 6 MB and a few seconds
    python3 tools/fetch_orbit_history.py series runs/orbit_history    # 0.6 GB, 1.6 GB on disk, about a minute
    python3 tools/fetch_orbit_history.py catalogue runs/orbit_history # 10 MB, for docs/real_regional_constellations.md
    python3 tools/fetch_orbit_history.py all runs/orbit_history       # all three

`today` takes the orbits of today and the record of solar activity from CelesTrak, which asks not to be
queried for the same file more than once in two hours.

`catalogue` takes the orbits of all active satellites, and CelesTrak's list of every object with its kind, its
owner and whether it works.

`series` takes a year of element sets from Figshare. They are in a zip archive of 10.5 GB, most of it other
data (positions every few minutes of each satellite). A zip archive has its list of files at the end, so this
reads the list and then only the 336 files with element sets, by HTTP ranges.

Do not put what this downloads into the repository: the archive states no licence, and the terms of
Space-Track, where its element sets come from, do not allow passing them on.
"""

import argparse
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

CELESTRAK_GROUPS = {
    "starlink": "starlink",
    "oneweb": "oneweb",
    "kuiper": "kuiper",
    "iridium-NEXT": "iridium",
    "qianfan": "qianfan",
    "hulianwang": "hulianwang",
}
"""Name at CelesTrak, and name in the tables."""
# Not the two-line format: it has no room for catalogue numbers of six digits and leaves those satellites out.
ELEMENTS_URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP={group}&FORMAT=csv"
SOLAR_URL = "https://celestrak.org/SpaceData/SW-All.csv"
CATALOGUE_URLS = {
    "satcat.csv": "https://celestrak.org/pub/satcat.csv",
    "active.csv": ELEMENTS_URL.format(group="active"),
}
SERIES_URL = "https://ndownloader.figshare.com/files/55333235"
SERIES_FOLDER_IN_ARCHIVE = "data/TLE/"
BLOCK_BYTES = 32 * 1024 * 1024
TIMEOUT_s = 120


class FileOverHttp(io.RawIOBase):
    """A file on a web server that is read in blocks, as if it were on disk.

    Its methods are those of every Python file; `zipfile` calls them.
    """

    def __init__(self, url: str) -> None:
        self.url = url
        self.position = 0
        self.num_bytes_read = 0
        self._block_start, self._block = 0, b""
        with self._open("bytes=0-0") as answer:
            self.size = int(answer.headers["Content-Range"].split("/")[1])

    def _open(self, byte_range: str):  # noqa: ANN202 - the answer of urllib has no public type
        return urllib.request.urlopen(
            urllib.request.Request(self.url, headers={"Range": byte_range}), timeout=TIMEOUT_s
        )

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        start = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        self.position = start + offset
        return self.position

    def read(self, size: int = -1) -> bytes:
        end = self.size if size < 0 else min(self.position + size, self.size)
        block_end = self._block_start + len(self._block)
        if not (self._block_start <= self.position and end <= block_end) and end > self.position:
            last = min(max(end, self.position + BLOCK_BYTES), self.size) - 1
            with self._open(f"bytes={self.position}-{last}") as answer:
                self._block = answer.read()
            self._block_start = self.position
            self.num_bytes_read += len(self._block)
        result = self._block[self.position - self._block_start : end - self._block_start]
        self.position += len(result)
        return result


def fetch_today(folder: Path) -> None:
    """Save today's element sets of each constellation as `today_<name>.csv`, and `SW-All.csv`."""
    files = {
        f"today_{name}.csv": ELEMENTS_URL.format(group=group) for group, name in CELESTRAK_GROUPS.items()
    }
    _fetch_files(folder, files | {"SW-All.csv": SOLAR_URL})


def fetch_catalogue(folder: Path) -> None:
    """Save the list of all objects as `satcat.csv`, and the element sets of all active ones as `active.csv`."""
    _fetch_files(folder, CATALOGUE_URLS)


def _fetch_files(folder: Path, files: dict[str, str]) -> None:
    for file_name, url in files.items():
        with urllib.request.urlopen(url, timeout=TIMEOUT_s) as answer:
            content = answer.read()
        if file_name != "SW-All.csv" and b"NORAD_CAT_ID" not in content:
            raise SystemExit(f"CelesTrak did not send element sets for {file_name}: {content[:200]!r}")
        (folder / file_name).write_bytes(content)
        print(f"{folder / file_name}: {len(content) / 1e6:.1f} MB")


def fetch_series(folder: Path) -> None:
    """Save the daily files of element sets as `series/<file>`. Files that are there already are kept."""
    target = folder / "series"
    target.mkdir(exist_ok=True)
    remote = FileOverHttp(SERIES_URL)
    with zipfile.ZipFile(remote) as archive:
        wanted = [
            entry
            for entry in archive.infolist()
            if entry.filename.startswith(SERIES_FOLDER_IN_ARCHIVE) and entry.filename.endswith(".csv")
        ]
        for entry in sorted(wanted, key=lambda entry: entry.header_offset):
            path = target / "_".join(Path(entry.filename).parts[2:])
            if not path.exists() or path.stat().st_size != entry.file_size:
                path.write_bytes(archive.read(entry))
    print(f"{target}: {len(wanted)} files, {remote.num_bytes_read / 1e6:.0f} MB downloaded")


def main(arguments: list[str] | None = None) -> int:
    """Run the command with the arguments after its name."""
    parser = argparse.ArgumentParser(
        description="Download what docs/real_constellations.md and docs/real_regional_constellations.md are "
        "measured from."
    )
    parser.add_argument("what", choices=("today", "catalogue", "series", "all"))
    parser.add_argument("folder", type=Path)
    options = parser.parse_args(arguments)
    options.folder.mkdir(parents=True, exist_ok=True)
    if options.what in ("today", "all"):
        fetch_today(options.folder)
    if options.what in ("catalogue", "all"):
        fetch_catalogue(options.folder)
    if options.what in ("series", "all"):
        fetch_series(options.folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
