"""What is in the folder of a job: the designs so far, the pictures, and the files that can be downloaded.

The files are those of the commands (job_commands.py); this file only finds and reads them. A name that comes
from a visitor is never made into a path: it is looked up in the list of files that are there.
"""

import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from walkersim.plotting.plain_words import TERMS
from walkersim.plotting.stated_search import StatedDesign, read_stated_designs
from walkersim.synthesis.sweep_files import SweepResult, read_sweep
from walkersim.web.job_commands import (
    CONFIGURATION,
    ENGINEERS,
    PICTURES,
    SEARCHES,
    SEARCHES_ASKED_ABOUT,
    SECOND_CONFIGURATION,
    SMALLEST_DESIGN,
)
from walkersim.web.job_types import DesignChoice
from walkersim.web.wording import clock_in_words

ALL_FILES = "everything.zip"
"""The address of all files in one, which is made while it is sent (`packed`) and never stored."""
PIECE_BYTES = 1024**2
ERRORS = "errors.txt"
"""Where the worker keeps the warnings and errors of the commands, for the owner of the server only. A search
also says there which sizes it has tried."""
LAST_BYTES = 4000
"""Of that file, enough for its last lines."""
FILES_OF_COMMANDS = (CONFIGURATION, SECOND_CONFIGURATION, SMALLEST_DESIGN)
"""What the commands of a job name, so that they can be repeated with the files as they were downloaded."""
FOLDERS_OF_RESULTS = (PICTURES, *SEARCHES, "simulation", ENGINEERS, *SEARCHES_ASKED_ABOUT)


@dataclass(frozen=True)
class Picture:
    """A picture of a result, and what it shows."""

    file: str
    """Its name in the folder of the job."""
    title: str
    caption: str

    @property
    def is_for_everyone(self) -> bool:
        """False for what only an engineer asks for."""
        return self.file.startswith(f"{PICTURES}/")


CAPTIONS = {
    "Globe": (
        "The satellites around the Earth",
        f"One moment, seen from above. Each dark dot is a satellite, each blue line an {TERMS.orbit}, and "
        f"each orange line the edge of a {TERMS.footprint}.",
    ),
    "Smallest_Constellations": (
        f"Satellites needed at each {TERMS.orbit_height}",
        f"The larger the {TERMS.orbit_height}, the larger the {TERMS.footprint} of a satellite.",
    ),
    "Map_Mean_Sats": (
        "Satellites in the sky",
        f"The satellites were followed for {{followed}}. The colour of a place says how many of them "
        f"stood at the {TERMS.minimum_elevation} or higher at the same time, on average.",
    ),
    "Map_Min_Sats": (
        "Satellites in view, at the worst moment",
        "{needed} means that there were always at least {needed}, and at times no more.",
    ),
    "Map_Coverage_Prob": ("Share of the time with {enough}", ""),
    "Map_Mean_Throughput": ("How fast data arrives", "The average over {followed} at each place."),
    "Elevation_distribution": ("How high the serving satellite stands", ""),
    "nadir_steering_distribution": ("Angle at which a satellite points its beam", ""),
    "Global_Stats": ("Data rates of all users", ""),
    "Throughput_CDF": ("Distribution of the data rate", ""),
    "SINR_CDF": ("Distribution of the signal quality", ""),
    "Map_UE_Distribution": ("The places that were followed", ""),
    "Gap": (
        "The worst moment",
        f"Seen from above the {TERMS.coverage_gap}, which is in the middle of the purple circle. The orange "
        f"lines are the edges of the {TERMS.footprint}s. The purple points have {{too_few}} high enough in the sky.",
    ),
}
"""By file name, in the order in which a page shows them: title and caption, with `{followed}` for how long the
satellites were followed, and `{enough}` and `{too_few}` for "at least 2" and "fewer than 2". The same name can be there twice,
for everyone, and with all symbols and settings for engineers."""


MORE_FOR_EVERYONE = {
    "Map_Mean_Sats": " A place in orange has fewer than {needed} on average, so at times {missing}.",
}
"""What the caption adds where the picture for everybody looks different from the engineers' one."""


def files_of(folder: Path) -> list[str]:
    """Return the names of the files in the folder of a job that the commands read and wrote, for example
    "configuration.toml" and "result/figures/Globe.png".

    Links are left out, so nothing outside the folder can be reached. What the server itself writes there,
    such as the log of errors, is not in the list.
    """
    results = [name for name in FOLDERS_OF_RESULTS if (folder / name).is_dir()]
    paths = [
        *(folder / name for name in FILES_OF_COMMANDS),
        *(path for name in results for path in sorted((folder / name).rglob("*"))),
    ]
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


def pictures_of(folder: Path, duration_s: float, min_satellites_in_view: int = 1) -> list[Picture]:
    """Return the pictures that are finished, in the order of `CAPTIONS`, those for everyone first.

    For the captions, `duration_s` is how long the satellites were followed, and `min_satellites_in_view` how
    many of them a place needs at once.
    """
    files = files_of(folder)
    # A picture is finished when the file that says how it was made is there, which is written after it.
    finished = [name for name in files if name.endswith(".png") and f"{name[:-4]}.json" in files]
    needed = min_satellites_in_view
    said = {
        "followed": "a day" if duration_s == 86_400 else clock_in_words(duration_s),
        "needed": needed,
        "enough": "a satellite" if needed == 1 else f"at least {needed} satellites",
        "too_few": "no satellite" if needed == 1 else f"fewer than {needed} satellites",
        "missing": "it has none" if needed == 1 else "it does not have enough",
    }
    pictures = []
    for stem, (title, caption) in CAPTIONS.items():
        for name in finished:
            if Path(name).stem == stem:
                more = MORE_FOR_EVERYONE.get(stem, "") if name.startswith(f"{PICTURES}/") else ""
                pictures.append(Picture(name, title.format(**said), (caption + more).format(**said)))
    return sorted(pictures, key=lambda picture: not picture.is_for_everyone)


def printed_by(folder: Path, number: int) -> str:
    """Return what a command of the job printed, counted from 1; empty if it has not run."""
    path = folder / f"printed-{number}.txt"
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def searches_in(folder: Path) -> list[SweepResult]:
    """Return the searches of a job, one per kind of constellation, also while they run. None for a job of
    another kind."""
    return [read_sweep(folder / name) for name in SEARCHES if (folder / name / "altitudes").is_dir()]


def size_tried(folder: Path) -> int | None:
    """Return the number of satellites up to which nothing was enough so far, while a search runs."""
    path = folder / ERRORS
    if not path.is_file():
        return None
    with open(path, "rb") as file:
        file.seek(max(path.stat().st_size - LAST_BYTES, 0))
        said = file.read().decode("utf-8", "replace")
    sizes = re.findall(r"^(\d+) satellites: .* no gap found in 0\b", said, flags=re.MULTILINE)
    return int(sizes[-1]) if sizes else None


def stated_designs(folder: Path) -> list[StatedDesign]:
    """Return the designs of the searches of a job as they are stated (D55), once all have finished: those of
    the first search, lowest orbit first, and then those of the second."""
    if not has_answer(folder):
        return []
    return [design for name in SEARCHES for design in read_stated_designs(folder / name)]


def has_answer(folder: Path) -> bool:
    """Return whether the searches have found something and compared it. The pictures may come later."""
    return (folder / SMALLEST_DESIGN).is_file()


def as_choice(design: StatedDesign) -> DesignChoice:
    """Return a design of a result as numbers, to ask something about it."""
    return DesignChoice(
        orbit_height_km=design.orbit_height_km,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        inclination_deg=float(design.inclination_deg),
        phasing=design.phasing if design.kind == "delta" else None,
    )


def configuration_of_design(folder: Path, design: StatedDesign) -> Path:
    """Return the file with a day of a design, which the search wrote beside its result."""
    (search,) = [one for one in searches_in(folder) if one.config.kind == design.kind]
    return search.folder / f"designs/{design.orbit_height_km:g}km.toml"
