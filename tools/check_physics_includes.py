"""Fail if a file in src/core/physics includes a threading header or anything from machinery/.

Physics files are plain functions on plain data (PLAN.md, D12). Run by `make lint`.
"""

import re
import sys
from pathlib import Path

PHYSICS_FOLDER = Path(__file__).parents[1] / "src/core/physics"

THREADING_HEADERS = {
    "atomic",
    "barrier",
    "condition_variable",
    "execution",
    "future",
    "latch",
    "mutex",
    "omp.h",
    "pthread.h",
    "semaphore",
    "shared_mutex",
    "stop_token",
    "thread",
}

INCLUDE_LINE = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]')


def is_forbidden(header: str) -> bool:
    """Say whether a physics file must not include `header`, given as written between <> or quotes."""
    return header in THREADING_HEADERS or "machinery" in header.split("/")


def find_forbidden_includes(folder: Path) -> list[str]:
    """Return one line `file:line: includes header` per forbidden include in `folder` and below."""
    problems = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            include = INCLUDE_LINE.match(line)
            if include and is_forbidden(include[1]):
                problems.append(f"{path}:{line_number}: includes {include[1]}")
    return problems


def main() -> int:
    """Print the forbidden includes and return 1 if there are any."""
    problems = find_forbidden_includes(PHYSICS_FOLDER)
    for problem in problems:
        print(problem)
    if problems:
        print("Physics files must not use threads or machinery/ (PLAN.md, D12).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
