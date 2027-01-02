"""Which results are deleted to make room, and which stay."""

from pathlib import Path

import pytest

from tests.web.conftest import request_for
from walkersim.web.jobs import JobStore, StoredJob
from walkersim.web.settings import GIGABYTE, ServerSettings
from walkersim.web.storage import Storage, size_of, surplus


def newest_first(*jobs: tuple[str, bool, float]) -> list[StoredJob]:
    return [StoredJob(name, is_done, round(size_GB * GIGABYTE)) for name, is_done, size_GB in jobs]


def test_the_oldest_results_go_when_all_together_are_too_large() -> None:
    settings = ServerSettings(max_stored_GB=10)
    stored = newest_first(("d", True, 4), ("c", True, 4), ("b", True, 4), ("a", True, 1))
    assert surplus(stored, settings) == ["b"]  # the small one before it still fits


def test_the_newest_result_stays_however_large() -> None:
    stored = newest_first(("b", True, 40), ("a", True, 1))
    assert surplus(stored, ServerSettings(max_stored_GB=10)) == ["a"]
    assert surplus(stored, ServerSettings(max_stored_GB=0, max_stored_jobs=0)) == ["a"]


def test_failed_jobs_never_push_out_a_result() -> None:
    settings = ServerSettings(max_stored_jobs=2, max_failed_jobs=1, max_stored_GB=10)
    failed = [(f"failed {number}", False, 3) for number in range(4)]
    stored = newest_first(*failed, ("b", True, 3), ("a", True, 3))
    assert surplus(stored, settings) == ["failed 1", "failed 2", "failed 3"]
    stored = newest_first(*failed, ("b", True, 5), ("a", True, 5))
    assert surplus(stored, settings) == [name for name, *_ in failed]


@pytest.fixture
def storage(tmp_path: Path) -> Storage:
    """Three results of 1000 bytes and one failed job, which ended last."""
    storage = Storage(JobStore(tmp_path / "jobs.sqlite"), tmp_path / "jobs", ServerSettings())
    for name in ("a", "b", "c", "failed"):
        job = storage.store.ask(request_for(name), "anna")
        storage.store.take_next()
        storage.folder_of(job.id).mkdir(parents=True)
        (storage.folder_of(job.id) / name).write_bytes(b"x" * 1000)
        storage.store.finish(job.id, "failed" if name == "failed" else "done")
        storage.tidy_after(job.id)
    return storage


def names_stored(storage: Storage) -> set[str]:
    return {path.name for path in storage.jobs_folder.glob("*/*")}


def test_a_full_disk_costs_only_as_many_results_as_needed(
    storage: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(storage, "_missing_bytes", lambda: 1500)
    assert storage.can_make_room() and storage.make_room()
    assert names_stored(storage) == {"b", "c"}
    assert len(storage.store.stored()) == 2


def test_nothing_is_deleted_if_that_would_not_be_enough(
    storage: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(storage, "_missing_bytes", lambda: 4001)
    assert not storage.can_make_room() and not storage.make_room()
    assert len(names_stored(storage)) == 4


def test_a_link_counts_as_itself(tmp_path: Path) -> None:
    (tmp_path / "large").write_bytes(b"x" * 100_000)
    folder = tmp_path / "folder"
    folder.mkdir()
    (folder / "link").symlink_to(tmp_path / "large")
    assert size_of(folder) < 1000
