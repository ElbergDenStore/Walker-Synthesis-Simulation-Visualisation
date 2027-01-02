"""tools/check_physics_includes.py finds threading and machinery headers, and nothing else."""

from pathlib import Path

import pytest

from tools import check_physics_includes
from tools.check_physics_includes import find_forbidden_includes


@pytest.mark.parametrize(
    "include",
    [
        "#include <thread>",
        "#include <mutex>",
        "#include <atomic>",
        "#include <future>",
        "#include <condition_variable>",
        "#include <execution>",
        "#include <omp.h>",
        '#include "machinery/thread_pool.hpp"',
        '  #  include "../machinery/thread_pool.hpp"',
    ],
)
def test_forbidden_include_is_reported(tmp_path: Path, include: str) -> None:
    source = tmp_path / "nested" / "visibility.cpp"
    source.parent.mkdir()
    source.write_text(f"#include <vector>\n{include}\n")

    problems = find_forbidden_includes(tmp_path)

    assert len(problems) == 1
    assert problems[0].startswith(f"{source}:2: ")


def test_allowed_includes_pass(tmp_path: Path) -> None:
    (tmp_path / "visibility.cpp").write_text(
        '#include <cmath>\n#include "physics/visibility.hpp"\n// #include <thread>\n'
    )

    assert find_forbidden_includes(tmp_path) == []


def test_exit_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(check_physics_includes, "PHYSICS_FOLDER", tmp_path)
    assert check_physics_includes.main() == 0

    (tmp_path / "visibility.hpp").write_text("#include <thread>\n")
    assert check_physics_includes.main() == 1
