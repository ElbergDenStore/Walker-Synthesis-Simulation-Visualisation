"""The folders of the jobs, and which are deleted so that there is always room for new ones.

Every job has a folder with its name. The oldest results go when there are too many of them, when together
they take more room than the settings allow, or when the disk itself gets full. So the website never closes
because of its own results.
"""

import logging
import shutil
from collections.abc import Iterable
from pathlib import Path

from walkersim.web.jobs import JobStore, StoredJob
from walkersim.web.settings import GIGABYTE, ServerSettings

logger = logging.getLogger(__name__)


class Storage:
    """The folder with the folders of all jobs."""

    def __init__(self, store: JobStore, jobs_folder: Path, settings: ServerSettings) -> None:
        self.store, self.jobs_folder, self.settings = store, jobs_folder, settings

    def folder_of(self, job_id: str) -> Path:
        """Return the folder of a job. Give it only a name that the server made, never one from a visitor."""
        return self.jobs_folder / job_id

    def can_make_room(self) -> bool:
        """Return whether a new job could have its room, if need be after deleting results."""
        return self._missing_bytes() <= sum(job.num_bytes for job in self.store.stored())

    def make_room(self) -> bool:
        """Delete the oldest results until the disk has the free space that a job needs.

        Returns False, and deletes nothing, if even all of them would not be enough: then something else
        fills the disk.
        """
        if not self.can_make_room():
            logger.error("no job can start: %s has too little free space", self.jobs_folder)
            return False
        missing_bytes = self._missing_bytes()
        for job in reversed(_most_wanted_first(self.store.stored())):
            if missing_bytes <= 0:
                break
            self.delete([job.id])
            missing_bytes -= job.num_bytes
        return True

    def tidy_after(self, job_id: str) -> None:
        """Note the size of a job that has just ended, and delete the results that are now too many."""
        self.store.record_size(job_id, size_of(self.folder_of(job_id)))
        self.delete(surplus(self.store.stored(), self.settings))

    def delete(self, job_ids: Iterable[str]) -> None:
        """Delete jobs that are over, with their folders."""
        job_ids = list(job_ids)
        self.store.forget(job_ids)
        for job_id in job_ids:
            shutil.rmtree(self.folder_of(job_id), ignore_errors=True)

    def _missing_bytes(self) -> float:
        needed_bytes = self.settings.min_free_disk_GB * GIGABYTE
        return needed_bytes - shutil.disk_usage(self.jobs_folder).free


def surplus(stored: Iterable[StoredJob], settings: ServerSettings) -> list[str]:
    """Return the names of the jobs to delete, given all that are over, the newest first.

    Jobs that failed or were cancelled have a limit of their own and get only the room that the results leave,
    so they never push out a result. The newest result stays, however large it is.
    """
    num_kept = {True: 0, False: 0}
    max_kept = {True: max(settings.max_stored_jobs, 1), False: settings.max_failed_jobs}
    kept_bytes, too_many = 0, []
    for job in _most_wanted_first(stored):
        is_first_result = job.is_done and num_kept[True] == 0
        has_room = kept_bytes + job.num_bytes <= settings.max_stored_GB * GIGABYTE
        if num_kept[job.is_done] < max_kept[job.is_done] and (has_room or is_first_result):
            num_kept[job.is_done] += 1
            kept_bytes += job.num_bytes
        else:
            too_many.append(job.id)
    return too_many


def _most_wanted_first(stored: Iterable[StoredJob]) -> list[StoredJob]:
    """Return the results, the newest first, and after them the jobs without one, in the same order."""
    return sorted(stored, key=lambda job: not job.is_done)


def size_of(folder: Path) -> int:
    """Return the bytes in the files of a folder."""
    return sum(path.lstat().st_size for path in folder.rglob("*") if path.is_file())
