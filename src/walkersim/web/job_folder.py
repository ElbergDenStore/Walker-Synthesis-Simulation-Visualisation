"""What is in the folder of a job: the designs so far, the pictures, and the files that can be downloaded.

The files are those of the commands (job_commands.py); this file only finds and reads them. A name that comes
from a visitor is never made into a path: it is looked up in the list of files that are there.
"""

import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from walkersim.plotting.stated_search import StatedDesign, read_stated_designs
from walkersim.synthesis.sweep_files import AltitudeResult, read_sweep
from walkersim.web.job_types import DesignChoice

ALL_FILES = "everything.zip"
"""The address of all files in one, which is made while it is sent (`packed`) and never stored."""
PIECE_BYTES = 1024**2
FOLDERS_OF_RESULTS = ("result", "simulation", "search")


@dataclass(frozen=True)
class Picture:
    """A picture of a result, and what it shows in plain words."""

    file: str
    """Its name in the folder of the job."""
    title: str
    caption: str
    is_for_everyone: bool
    """False for what only an engineer asks for."""


PICTURES = {
    "Gap": (
        "The gap",
        "The moment of the worst gap, seen from above it. Inside an orange line a satellite is high "
        "enough. The purple points are in no circle: nobody there has a satellite.",
        True,
    ),
    "Globe": (
        "The satellites around the Earth",
        "One moment, seen from above. Each dark dot is a satellite on its ring. The orange lines show from "
        "where a satellite is high enough, and the green points are places with at least one.",
        True,
    ),
    "Smallest_Constellations": (
        "Satellites needed at each height",
        "A satellite that flies higher sees more of the Earth, so fewer are needed. The open circles are "
        "what rings over the poles need, by a simple formula.",
        True,
    ),
    "Map_Mean_Sats": (
        "Satellites in view, on average",
        "Followed for a day: how many satellites are high enough at each place, on average.",
        True,
    ),
    "Map_Min_Sats": (
        "Satellites in view, at the worst moment",
        "The same day, but the moment with the fewest satellites. 1 means that there was always one, and at "
        "times only one.",
        False,
    ),
    "Map_Coverage_Prob": ("Share of the time with a satellite", "", False),
    "Map_Mean_Throughput": ("Mean data rate", "", True),
    "Elevation_distribution": ("How high the serving satellite stands", "", False),
    "nadir_steering_distribution": ("Angle at which a satellite points its beam", "", False),
    "Global_Stats": ("Data rates of all users", "", True),
    "Throughput_CDF": ("Distribution of the data rate", "", False),
    "SINR_CDF": ("Distribution of the signal quality", "", False),
    "Map_UE_Distribution": ("The places that were followed", "", False),
}
"""By file name, in the order in which a page shows them: title, caption, and whether it is for everyone."""


def files_of(folder: Path) -> list[str]:
    """Return the names of the results in the folder of a job, for example "result/figures/Globe.png".

    Links are left out, so nothing outside the folder can be reached. What the server itself writes there,
    such as the log of errors, is not in the list.
    """
    results = [name for name in FOLDERS_OF_RESULTS if (folder / name).is_dir()]
    paths = [path for name in results for path in sorted((folder / name).rglob("*"))]
    return [
        path.relative_to(folder).as_posix()
        for path in paths
        if path.is_file() and not path.is_symlink() and path.suffix != ".partial"
    ]


def file_named(folder: Path, name: str) -> Path | None:
    """Return the path of a file that a visitor asks for, or None if the list has no such name."""
    return folder / name if name in files_of(folder) else None


class _Outgoing:
    """What `zipfile` has written and nobody has taken yet."""

    def __init__(self) -> None:
        self._pieces: list[bytes] = []

    def write(self, piece: bytes) -> int:
        self._pieces.append(bytes(piece))
        return len(piece)

    def flush(self) -> None:
        pass

    def take(self) -> bytes:
        taken, self._pieces = b"".join(self._pieces), []
        return taken


def packed(folder: Path) -> Iterator[bytes]:
    """Return all results as one zip file, piece by piece. The folder in it opens with the command line.

    The files are not compressed: pictures cannot be, and it would cost the server time for every download.
    """
    outgoing = _Outgoing()
    with zipfile.ZipFile(outgoing, "w", zipfile.ZIP_STORED) as archive:
        for name in files_of(folder):
            entry = zipfile.ZipInfo.from_file(folder / name, f"walkersim/{name}")
            with open(folder / name, "rb") as source, archive.open(entry, "w") as target:
                while piece := source.read(PIECE_BYTES):
                    target.write(piece)
                    yield outgoing.take()
    yield outgoing.take()


def pictures_of(folder: Path) -> list[Picture]:
    """Return the pictures that have been drawn so far, in the order of `PICTURES`."""
    files = {Path(name).stem: name for name in files_of(folder) if name.endswith(".png")}
    return [Picture(files[stem], *about) for stem, about in PICTURES.items() if stem in files]


def printed_by(folder: Path, number: int = 1) -> str:
    """Return what a command of the job printed, counted from 1; empty if it has not run."""
    path = folder / f"printed-{number}.txt"
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def heights_done(folder: Path) -> tuple[AltitudeResult, ...]:
    """Return the orbit heights that a search has finished, highest first, also while it runs. None for a
    job of another kind."""
    if not (folder / "result/altitudes").is_dir():
        return ()
    return read_sweep(folder / "result").altitudes


def stated_designs(folder: Path) -> list[StatedDesign]:
    """Return the designs of a finished search as they are stated (D55), lowest orbit first."""
    return read_stated_designs(folder / "result")


def nearest_miss(altitude: AltitudeResult, kind: str) -> DesignChoice | None:
    """Return the largest design below the smallest one that covers, of those the one that came closest."""
    smaller = [size for size in altitude.sizes if size.num_passed == 0 and size.closest is not None]
    if altitude.selected is None or not smaller:
        return None
    closest = max(smaller, key=lambda size: size.num_sats).closest
    return DesignChoice(
        orbit_height_km=altitude.orbit_height_km,
        num_planes=closest.num_planes,
        sats_per_plane=closest.sats_per_plane,
        inclination_deg=closest.inclination_deg,
        phasing=closest.phasing if kind == "delta" else None,
    )
