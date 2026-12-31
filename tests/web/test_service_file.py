"""The file with which the website runs as a service of the system agrees with the program that it starts."""

import re
import shlex
from pathlib import Path

from walkersim.web.command import _parser
from walkersim.web.settings import load_settings

SERVICE = Path(__file__).parents[2] / "deploy/walkersim-web.service"


def value_of(name: str) -> str:
    (value,) = re.findall(rf"^{name}=(.*)$", SERVICE.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return value


def test_the_service_starts_a_public_website_that_can_write_to_its_data() -> None:
    program, command, *arguments = shlex.split(value_of("ExecStart"))
    options = _parser().parse_args(arguments)
    assert program.endswith("/.venv/bin/walkersim") and command == "serve"
    assert options.public and options.host == "127.0.0.1"
    assert value_of("ReadWritePaths") == str(options.data)


def test_all_jobs_at_once_fit_below_the_memory_ceiling() -> None:
    settings = load_settings(is_public=True)
    assert float(value_of("MemoryMax").removesuffix("G")) >= settings.num_workers * settings.max_memory_GB + 1
