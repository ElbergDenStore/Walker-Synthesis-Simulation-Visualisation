"""Runs the jobs: takes the next one from the queue and starts its commands, one after the other.

Each command is a process of its own, so a crash or an endless calculation takes nothing with it. A process
gets a list of arguments and never a shell line, a share of the processors, a low priority, and limits on its
time, memory and the size of its files. What it prints goes into the folder of the job:

    printed-1.txt, printed-2.txt, ...    what each command said, for the page of the job
    errors.txt                           warnings and errors, for the owner of the server only
"""

import logging
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from walkersim.plotting.plain_words import TERMS
from walkersim.web.job_commands import RESULT, Command, commands_of, files_to_write
from walkersim.web.job_folder import ERRORS
from walkersim.web.job_log import log_if_over
from walkersim.web.job_types import Job
from walkersim.web.jobs import JobStore
from walkersim.web.processes import (
    PROCESS_NUMBER,
    environment,
    limit,
    memory_of_group,
    stop_left_over_process,
    stop_process,
)
from walkersim.web.settings import GIGABYTE, ServerSettings
from walkersim.web.storage import Storage

logger = logging.getLogger(__name__)

PROGRAM = (str(Path(sys.executable).with_name("walkersim")),)
"""The command line program that is installed beside this Python."""
SECONDS_BETWEEN_LOOKS = 0.2
SECONDS_BETWEEN_MEASUREMENTS = 1.0

UNEXPECTED = (
    "The program stopped with an error of its own, which is not your fault. The owner of this server can "
    "find it in the log."
)
OUTDATED = "This website has a newer version now, which asks this in another way. Please ask again."
NO_ROOM = "This server had no room on its disk for a new result. Please try again later."


class Interrupted(Exception):
    """The job is not finished, because it was cancelled or the server stops."""


@dataclass(frozen=True)
class Outcome:
    """How a command ended."""

    is_good: bool
    message: str = ""
    is_out_of_time: bool = False
    """Whether the time of the job was over, and not something wrong."""


class Workers:
    """The threads that each run one job at a time."""

    def __init__(
        self, store: JobStore, storage: Storage, settings: ServerSettings, program: tuple[str, ...] = PROGRAM
    ) -> None:
        """`program` is what the arguments of a command are given to; a test gives a program of its own."""
        self.store, self.storage, self.settings, self.program = store, storage, settings, program
        self.doing: dict[str, str] = {}
        """What each running job is busy with, in words."""
        self.last_look_at = time.monotonic()
        """When a worker without a job last saw that none waits, or took one."""
        self._is_stopping = threading.Event()
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        """Queue again what was running when the server stopped, and start working."""
        for job in self.store.now().running:
            stop_left_over_process(self.storage.folder_of(job.id))
        self.store.queue_interrupted_again()
        for number in range(self.settings.num_workers):
            thread = threading.Thread(target=self._work, name=f"worker {number + 1}", daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        """Stop the processes. Their jobs wait for the next start of the server and then continue."""
        self._is_stopping.set()
        for thread in self._threads:
            thread.join()

    @property
    def num_working(self) -> int:
        """How many workers there are. All of them, unless something went wrong that nobody thought of."""
        return sum(thread.is_alive() for thread in self._threads)

    def _work(self) -> None:
        while not self._is_stopping.is_set():
            try:
                job = self.store.take_next()
                self.last_look_at = time.monotonic()
                if job is None:
                    self._is_stopping.wait(SECONDS_BETWEEN_LOOKS)
                    continue
                self._run(job)
            except Exception:  # one job must not end the worker
                logger.exception("a worker met an error and goes on")
                self._is_stopping.wait(1.0)

    def _run(self, job: Job) -> None:
        """Run a job to its end and record how it ended."""
        try:
            if job.request.is_outdated:
                outcome = Outcome(False, OUTDATED)
            else:
                outcome = self._run_commands(job) if self.storage.make_room() else Outcome(False, NO_ROOM)
            self.store.finish(job.id, "done" if outcome.is_good else "failed", outcome.message)
        except Interrupted:
            if self._is_stopping.is_set():
                self.store.give_back(job.id)  # which does nothing if it was cancelled
        except Exception:
            self.store.finish(job.id, "failed", UNEXPECTED)
            raise
        finally:
            self.doing.pop(job.id, None)
            log_if_over(self.store.get(job.id))
            self.storage.tidy_after(job.id)

    def _run_commands(self, job: Job) -> Outcome:
        folder = self.storage.folder_of(job.id)
        for name, text in files_to_write(job.request).items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text, encoding="utf-8")
        ends_at = time.monotonic() + self.settings.max_minutes * 60
        for number, command in enumerate(commands_of(job.request), start=1):
            if command.needs is not None and not (folder / command.needs).is_file():
                continue
            self.doing[job.id] = command.doing
            outcome = self._run_command(job, command, folder, number, ends_at)
            if outcome.is_out_of_time and command.takes_minutes and (folder / RESULT / "heights").is_dir():
                return Outcome(is_good=True)  # what a search has written until then is a result
            if not outcome.is_good and command.is_essential:
                return outcome
        return Outcome(is_good=True)

    def _run_command(self, job: Job, command: Command, folder: Path, number: int, ends_at: float) -> Outcome:
        arguments = command.arguments_on(self.settings)
        with open(folder / f"printed-{number}.txt", "wb") as printed, open(folder / ERRORS, "ab") as errors:
            size_before = errors.tell()
            process = subprocess.Popen(
                [*self.program, *arguments],
                cwd=folder,
                env=environment(self.settings.num_threads),
                stdin=subprocess.DEVNULL,
                stdout=printed,
                stderr=errors,
                start_new_session=True,  # so that the process can be stopped with all that it started
            )
        limit(process, self.settings)
        (folder / PROCESS_NUMBER).write_text(str(process.pid), encoding="utf-8")
        try:
            too_much = self._wait(process, ends_at, job)
        finally:
            stop_process(process)
            (folder / PROCESS_NUMBER).unlink(missing_ok=True)
        if too_much is not None:
            return too_much
        if process.returncode == 0:
            return Outcome(True)
        with open(folder / ERRORS, "rb") as errors:
            errors.seek(size_before)
            return Outcome(False, message_for_visitor(errors.read().decode("utf-8", "replace")))

    def _wait(self, process: subprocess.Popen, ends_at: float, job: Job) -> Outcome | None:
        """Wait until the process ends and return None, or say of what the job took too much."""
        measured_at = time.monotonic()
        while process.poll() is None:
            now = time.monotonic()
            if self._is_stopping.is_set() or self._is_cancelled(job):
                raise Interrupted
            if now > ends_at:
                return Outcome(False, self._took_too_long(job), is_out_of_time=True)
            if now - measured_at > SECONDS_BETWEEN_MEASUREMENTS:
                measured_at = now
                if memory_of_group(process.pid) > self.settings.max_memory_GB * GIGABYTE:
                    return Outcome(False, self._took_too_much_memory())
            time.sleep(SECONDS_BETWEEN_LOOKS)
        return None

    def _is_cancelled(self, job: Job) -> bool:
        now = self.store.get(job.id)
        return now is None or now.state != "running"

    def _took_too_long(self, job: Job) -> str:
        message = (
            f"Stopped after {self.settings.max_minutes:g} minutes, the longest that a job may take here."
        )
        if job.request.kind == "search":
            message += (
                " It takes long when very many satellites are needed. Fewer are enough if they fly higher, "
                f"with a smaller {TERMS.minimum_elevation}, or for a narrower {TERMS.latitude_band}."
            )
        elif job.request.kind == "best_elevation":
            message += f" It takes long with very many satellites and many {TERMS.orbital_plane}s."
        return message

    def _took_too_much_memory(self) -> str:
        return (
            f"Stopped, because it needed more than {self.settings.max_memory_GB:g} GB of memory, the most "
            "that a job may take here. Ask for less at once: fewer combinations, users or time steps."
        )


def message_for_visitor(errors: str) -> str:
    """Return the sentence with which a command refused, without its name and without folders of this server.

    The commands say what is wrong in lines that begin with "walkersim". Anything else, such as a traceback,
    is an error in the program and only for the owner.
    """
    said = re.findall(r"^walkersim [\w ]*: (.+)$", errors, flags=re.MULTILINE)
    if not said:
        return UNEXPECTED
    return re.sub(r"(?<![\w.])/(?:[^\s/:'\"]+/)+", "", said[-1])
