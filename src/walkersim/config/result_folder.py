"""Which folder a result may be written into.

One rule for every command that fills a folder: it writes into a folder that is empty, or that holds a result
of the same kind. So no command replaces the `config.toml` or `summary.json` of another. Whether an older
result of the same kind may be replaced is for the command to say (`--overwrite`, `--no-resume`).

A folder is known by its `config.toml`, which every kind of result has. Figures and other files beside it do
not matter.
"""

from pathlib import Path

from walkersim.config.toml_files import read_task

SIMULATION = "a simulation"
SMALLEST_SEARCH = "a search for the smallest constellation"
BEST_ELEVATION = "a search for the best elevation"
SEARCH = "a grid search"
"""Over orbit heights, by `walkersim synthesize grid`."""
GRIDSEARCH = "a grid search at one orbit height"
"""As the figures read it, see `plotting/figures/gridsearch_files.py`."""

GRIDSEARCH_FILE = "tiers.csv"
"""Tells a grid search from a search over orbit heights: both have the configuration of a search."""

NUM_FILES_NAMED = 3


class OtherContentError(FileExistsError):
    """The folder holds something else. The command says what to do about it, because it knows its options."""


def check_folder(folder: Path | str, kind: str) -> None:
    """Raise OtherContentError, saying what the folder holds, unless a result of this `kind` may go there."""
    content = content_of(folder)
    if content not in (None, kind):
        raise OtherContentError(f"{folder} holds {content}")


def content_of(folder: Path | str) -> str | None:
    """Return what a folder holds: one of the kinds above, or other files in words. None if it is empty or
    does not exist; hidden files and those that a stopped search left half written do not count."""
    folder = Path(folder)
    if not folder.exists():
        return None
    names = sorted(
        path.name for path in folder.iterdir() if path.name[0] != "." and path.suffix != ".partial"
    )
    if not names:
        return None
    if GRIDSEARCH_FILE in names:
        return GRIDSEARCH
    if "config.toml" not in names:
        more = ", ..." if len(names) > NUM_FILES_NAMED else ""
        return f"files that are no result of walkersim ({', '.join(names[:NUM_FILES_NAMED])}{more})"
    kinds = {
        "simulate": SIMULATION,
        "find_smallest": SMALLEST_SEARCH,
        "find_best_elevation": BEST_ELEVATION,
        "synthesize": SEARCH,
    }
    return kinds.get(
        read_task(folder / "config.toml"), "a config.toml that is of no simulation and no search"
    )
