"""Runs the jobs: takes the next one from the queue and starts its commands, one after the other.

Each command is a process of its own, so a crash or an endless calculation takes nothing with it. A process
gets a list of arguments and never a shell line, a share of the processors, a low priority, and limits on its
time, memory and the size of its files. What it prints goes into the folder of the job:

    printed-1.txt, printed-2.txt, ...    what each command said, for the page of the job
    errors.txt                           warnings and errors, for the owner of the server only
"""

import logging
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from walkersim.web.job_commands import Command, commands_of, configuration_file
from walkersim.web.job_folder import pack
from walkersim.web.job_types import Job
from walkersim.web.jobs import JobStore
from walkersim.web.settings import ServerSettings

logger = logging.getLogger(__name__)

PROGRAM = (str(Path(sys.executable).with_name("walkersim")),)
"""The command line program that is installed beside this Python."""
SECONDS_BETWEEN_LOOKS = 0.2
SECONDS_TO_STOP = 5.0
GIGABYTE = 1024**3
ERRORS = "errors.txt"
PROCESS_NUMBER = "process.txt"

UNEXPECTED = (
    "The program stopped with an error of its own, which is not your fault. The owner of this server can "
    "find it in the log."
)


class Interrupted(Exception):
    """The job is not finished, because it was cancelled or the server stops."""


@dataclass(frozen=True)
class Outcome:
    """How a command ended."""

    is_good: bool
    message: str = ""


class Workers:
    """The threads that each run one job at a time."""

    def __init__(
        self, store: JobStore, jobs_folder: Path, settings: ServerSettings, program: tuple[str, ...] = PROGRAM
    ) -> None:
        """`program` is what the arguments of a command are given to; a test gives a program of its own."""
        self.store, self.jobs_folder, self.settings, self.program = store, jobs_folder, settings, program
        self.doing: dict[str, str] = {}
        """What each running job is busy with, in words."""
        self._is_stopping = threading.Event()
        self._threads: list[threading.Thread] = []

    def start(self) -> None:
        """Queue again what was running when the server stopped, and start working."""
        for job in self.store.running():
            stop_left_over_process(self.jobs_folder / job.id)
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

    def _work(self) -> None:
        while not self._is_stopping.is_set():
            try:
                job = self.store.take_next()
                if job is None:
                    self._is_stopping.wait(SECONDS_BETWEEN_LOOKS)
                    continue
                self._run(job)
                self._delete_oldest_jobs()
            except Exception:  # one job must not end the worker
                logger.exception("a worker met an error and goes on")
                self._is_stopping.wait(1.0)

    def _run(self, job: Job) -> None:
        """Run a job to its end and record how it ended."""
        try:
            outcome = self._run_commands(job)
            self.store.finish(job.id, "done" if outcome.is_good else "failed", outcome.message)
        except Interrupted:
            if self._is_stopping.is_set():
                self.store.give_back(job.id)
        except Exception:
            self.store.finish(job.id, "failed", UNEXPECTED)
            raise
        finally:
            self.doing.pop(job.id, None)

    def _run_commands(self, job: Job) -> Outcome:
        folder = self.jobs_folder / job.id
        configuration = folder / configuration_file(job)
        configuration.parent.mkdir(parents=True, exist_ok=True)
        configuration.write_text(job.request.configuration, encoding="utf-8")
        ends_at = time.monotonic() + self.settings.max_minutes * 60
        for number, command in enumerate(commands_of(job.request), start=1):
            if command.needs is not None and not (folder / command.needs).is_file():
                continue
            self.doing[job.id] = command.doing
            outcome = self._run_command(job, command, folder, number, ends_at)
            if not outcome.is_good and command.is_essential:
                return outcome
        self.doing[job.id] = "Packing the files"
        pack(folder)
        return Outcome(is_good=True)

    def _run_command(self, job: Job, command: Command, folder: Path, number: int, ends_at: float) -> Outcome:
        arguments = [*self.program, *command.arguments]
        if command.takes_threads:
            arguments += ["--threads", str(self.settings.num_threads)]
        with open(folder / f"printed-{number}.txt", "wb") as printed, open(folder / ERRORS, "ab") as errors:
            size_before = errors.tell()
            process = subprocess.Popen(
                arguments,
                cwd=folder,
                env=_environment(self.settings.num_threads),
                stdin=subprocess.DEVNULL,
                stdout=printed,
                stderr=errors,
                start_new_session=True,  # so that the process can be stopped with all that it started
            )
        _limit(process, self.settings)
        (folder / PROCESS_NUMBER).write_text(str(process.pid), encoding="utf-8")
        try:
            is_in_time = self._wait(process, ends_at, lambda: self._is_cancelled(job))
        finally:
            stop_process(process)
            (folder / PROCESS_NUMBER).unlink(missing_ok=True)
        if not is_in_time:
            return Outcome(False, self._took_too_long(job))
        if process.returncode == 0:
            return Outcome(True)
        with open(folder / ERRORS, "rb") as errors:
            errors.seek(size_before)
            return Outcome(False, message_for_visitor(errors.read().decode("utf-8", "replace")))

    def _wait(self, process: subprocess.Popen, ends_at: float, is_cancelled: Callable[[], bool]) -> bool:
        """Wait until the process ends and return True, or False when its time is up."""
        while process.poll() is None:
            if self._is_stopping.is_set() or is_cancelled():
                raise Interrupted
            if time.monotonic() > ends_at:
                return False
            time.sleep(SECONDS_BETWEEN_LOOKS)
        return True

    def _is_cancelled(self, job: Job) -> bool:
        now = self.store.get(job.id)
        return now is None or now.state != "running"

    def _took_too_long(self, job: Job) -> str:
        message = (
            f"Stopped after {self.settings.max_minutes:g} minutes, the longest that a job may take here."
        )
        if job.request.kind == "search":
            message += (
                " Satellites that fly higher, an angle nearer the horizon or a narrower band need a smaller "
                "constellation, which is found sooner."
            )
        return message

    def _delete_oldest_jobs(self) -> None:
        for job_id in self.store.forget_oldest(self.settings.max_stored_jobs):
            shutil.rmtree(self.jobs_folder / job_id, ignore_errors=True)


def _environment(num_threads: int) -> dict[str, str]:
    """Return the environment of a command: the server's, with the number of threads for every library."""
    threads = {name: str(num_threads) for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
    return os.environ | threads | {"PYTHONUNBUFFERED": "1"}


def _limit(process: subprocess.Popen, settings: ServerSettings) -> None:
    """Lower the priority of a process that has just started, and limit its memory and files."""
    try:
        os.setpriority(os.PRIO_PROCESS, process.pid, settings.niceness)
        if hasattr(resource, "prlimit"):  # Linux
            memory, file_size = int(settings.max_memory_GB * GIGABYTE), int(settings.max_file_GB * GIGABYTE)
            resource.prlimit(process.pid, resource.RLIMIT_DATA, (memory, memory))
            resource.prlimit(process.pid, resource.RLIMIT_FSIZE, (file_size, file_size))
    except ProcessLookupError:  # it has ended already
        pass


def stop_process(process: subprocess.Popen) -> None:
    """Stop a process and all that it started: first with a request, then by force."""
    if process.poll() is not None:
        return
    _signal_group(process.pid, signal.SIGTERM)
    try:
        process.wait(SECONDS_TO_STOP)
    except subprocess.TimeoutExpired:
        _signal_group(process.pid, signal.SIGKILL)
        process.wait()


def stop_left_over_process(folder: Path) -> None:
    """Stop the process that a server which was killed left behind, so that no two write into one folder.

    Its number may belong to another program by now. It is ours only if it works in the folder of the job.
    """
    try:
        number = int((folder / PROCESS_NUMBER).read_text(encoding="utf-8"))
        is_ours = Path(f"/proc/{number}/cwd").resolve() == folder.resolve()
    except (OSError, ValueError):
        return
    if is_ours:
        _signal_group(number, signal.SIGKILL)


def _signal_group(number: int, which: signal.Signals) -> None:
    try:
        os.killpg(number, which)
    except ProcessLookupError:
        pass


def message_for_visitor(errors: str) -> str:
    """Return the sentence with which a command refused, without its name and without folders of this server.

    The commands say what is wrong in lines that begin with "walkersim". Anything else, such as a traceback,
    is an error in the program and only for the owner.
    """
    said = re.findall(r"^walkersim [\w ]*: (.+)$", errors, flags=re.MULTILINE)
    if not said:
        return UNEXPECTED
    return re.sub(r"(?<![\w.])/(?:[^\s/:'\"]+/)+", "", said[-1])
