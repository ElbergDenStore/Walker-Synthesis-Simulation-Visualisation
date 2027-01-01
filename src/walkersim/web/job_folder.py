"""What is in the folder of a job: the designs so far, the pictures, and the files that can be downloaded.

The files are those of the commands (job_commands.py); this file only finds and reads them. A name that comes
from a visitor is never made into a path: it is looked up in the list of files that are there.
"""

import json
import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from walkersim.config import SmallestSearchConfig
from walkersim.plotting.plain_words import TERMS
from walkersim.plotting.stated_search import StatedDesign, read_stated_designs
from walkersim.synthesis.best_elevation.result_files import BestElevationResult
from walkersim.synthesis.best_elevation.result_files import read_search as read_best_elevation
from walkersim.synthesis.smallest.found_design import FoundDesign
from walkersim.synthesis.smallest.result_files import SmallestSearchResult, file_name, read_search
from walkersim.synthesis.sweep_files import SweepResult, read_sweep
from walkersim.web.configuration_text import configuration_of
from walkersim.web.job_commands import (
    CONFIGURATION,
    DESIGN_OF_SEARCH,
    ENGINEERS,
    PICTURES,
    RESULT,
    SEARCH_ASKED_ABOUT,
)
from walkersim.web.job_types import DesignChoice, JobRequest
from walkersim.web.wording import length_in_words

ALL_FILES = "everything.zip"
"""The address of all files in one, which is made while it is sent (`packed`) and never stored."""
PIECE_BYTES = 1024**2
ERRORS = "errors.txt"
"""Where the worker keeps the warnings and errors of the commands, for the owner of the server only. A grid
search also says there which sizes it has tried."""
LAST_BYTES = 4000
"""Of that file, enough for its last lines."""
SECOND_OF_OLDER_VERSION = ("second.toml", "second", "smallest_design.toml", "second-search")
"""Jobs of an older version of the program had two searches. Their files can still be downloaded."""
FOLDERS_OF_RESULTS = (
    CONFIGURATION,
    PICTURES,
    RESULT,
    "simulation",
    ENGINEERS,
    SEARCH_ASKED_ABOUT,
    *SECOND_OF_OLDER_VERSION,
)
"""The files and folders in the folder of a job that can be downloaded."""
FoundSearch = SmallestSearchResult | BestElevationResult | SweepResult
Found = FoundDesign | StatedDesign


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
        f"each orange line the edge of a {TERMS.footprint}.{{orbits_left_out}}",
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
        f"Seen from above the {TERMS.coverage_gap}, which is in the middle of the {{middle_of}}. The orange "
        f"lines are the edges of the {TERMS.footprint}s. The purple points have {{too_few}} high enough in "
        "the sky.",
    ),
}
"""By file name, in the order in which a page shows them: title and caption. `pictures_of` fills in the names
in braces: how long the satellites were followed, how many are needed, and what the picture shows
(`_shown_in`). The same name can be there twice, for everyone, and with all symbols and settings for
engineers."""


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
    paths = [
        path for name in FOLDERS_OF_RESULTS for path in [folder / name, *sorted((folder / name).rglob("*"))]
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
        "followed": length_in_words(duration_s),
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
                filled_in = said | _shown_in(folder / f"{name[:-4]}.json")
                pictures.append(Picture(name, title.format(**said), (caption + more).format(**filled_in)))
    return sorted(pictures, key=lambda picture: not picture.is_for_everyone)


def _shown_in(path: Path) -> dict[str, str]:
    """Return what the captions of the 3D pictures say of one of them, from the file that was written with it:
    whether a ring marks its middle, and how many orbits it leaves out."""
    try:
        drawn = json.loads(path.read_text(encoding="utf-8"))["config"]
    except ValueError:  # it is being written at this moment
        drawn = {}
    has_ring = drawn.get("view", {}).get("mark_center")
    shown = {"middle_of": "purple circle" if has_ring else "picture", "orbits_left_out": ""}
    if "num_orbits_drawn" in drawn:
        num_drawn = drawn["num_orbits_drawn"]
        num_planes = drawn["simulation"]["constellation"]["num_planes"]
        if num_drawn < num_planes:
            shown["orbits_left_out"] = (
                f" Only {num_drawn} of the {num_planes} {TERMS.orbit}s are drawn, so that the Earth can be "
                "seen."
            )
    return shown


def printed_by(folder: Path, number: int) -> str:
    """Return what a command of the job printed, counted from 1; empty if it has not run."""
    path = folder / f"printed-{number}.txt"
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def search_in(folder: Path, request: JobRequest) -> FoundSearch | None:
    """Return the search of a job, also while it runs. None for a job of another kind and before its search
    has written anything."""
    if request.kind not in DESIGN_OF_SEARCH or not (folder / RESULT / "config.toml").is_file():
        return None
    if request.kind == "best_elevation":
        return read_best_elevation(folder / RESULT)
    is_grid = not isinstance(configuration_of(request.configuration), SmallestSearchConfig)
    return read_sweep(folder / RESULT) if is_grid else read_search(folder / RESULT)


def size_tried(folder: Path) -> int | None:
    """Return the number of satellites up to which nothing was enough so far, while a grid search runs."""
    path = folder / ERRORS
    if not path.is_file():
        return None
    with open(path, "rb") as file:
        file.seek(max(path.stat().st_size - LAST_BYTES, 0))
        said = file.read().decode("utf-8", "replace")
    sizes = re.findall(r"^(\d+) satellites: .* no gap found in 0\b", said, flags=re.MULTILINE)
    return int(sizes[-1]) if sizes else None


def is_searched(folder: Path, request: JobRequest) -> bool:
    """Return whether the search of a job is over and has found something: the next command has begun. The
    pictures may come later."""
    design = DESIGN_OF_SEARCH.get(request.kind)
    return design is not None and (folder / design).is_file() and (folder / "printed-2.txt").is_file()


def designs_in(folder: Path, request: JobRequest) -> list[Found]:
    """Return the designs of the search of a job, lowest orbit first and there the fewest satellites first.
    After a search without a grid these are all that no other beats in both satellites and planes; if the
    number of satellites was given, in both elevation and planes, the fewest planes first."""
    search = search_in(folder, request)
    if isinstance(search, BestElevationResult):
        return [rated.design for height in search.heights for rated in height.designs]
    if isinstance(search, SmallestSearchResult):
        return [design for height in search.heights for design in height.designs]
    return [] if search is None else read_stated_designs(folder / RESULT)


def design_in(
    folder: Path, request: JobRequest, orbit_height_km: float, num_planes: int | None = None
) -> Found | None:
    """Return the design with so many planes at an orbit height, or without `num_planes` the one that answers
    the question there. None if the search has found no such design."""
    fitting = [
        design
        for design in designs_in(folder, request)
        if design.orbit_height_km == orbit_height_km and num_planes in (None, design.num_planes)
    ]
    if request.kind == "best_elevation":
        return fitting[-1] if fitting else None  # each has a higher elevation than those before it
    return min(fitting, key=lambda design: design.num_sats, default=None)


def smallest_in(folder: Path, request: JobRequest) -> Found | None:
    """Return the design with the fewest satellites of a search for it. Of several, the lowest orbit."""
    return min(designs_in(folder, request), key=lambda design: design.num_sats, default=None)


def as_choice(design: Found) -> DesignChoice:
    """Return a design of a result as numbers, to ask something about it."""
    return DesignChoice(
        orbit_height_km=design.orbit_height_km,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        inclination_deg=float(design.inclination_deg),
        phasing=design.phasing if design.kind == "delta" else None,
        plane_spacing_deg=getattr(design, "plane_spacing_deg", None),
    )


def configuration_of_design(folder: Path, design: Found) -> Path:
    """Return the file with a day of a design, which the search wrote beside its result."""
    is_stated = isinstance(design, StatedDesign)
    name = f"{design.orbit_height_km:g}km.toml" if is_stated else file_name(design)
    return folder / RESULT / "designs" / name
