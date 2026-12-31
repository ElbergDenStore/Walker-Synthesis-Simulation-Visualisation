"""The command line program `walkersim`.

This file only passes the arguments on. To add a command, add one line to `COMMANDS`.
"""

import sys
from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class Command:
    """One command: what it does, and the function that does it."""

    summary: str
    function: str | None = None
    """ "module:function". It takes the arguments after the command's name and returns the exit code. It is
    imported only when the command runs. None means that the command does not exist yet."""


COMMANDS = {
    "simulate": Command(
        "simulate one constellation: coverage and, optionally, the link budget",
        "walkersim.simulate_command:main",
    ),
    "synthesize analytical": Command(
        "smallest Walker Star by the street-of-coverage formula", "walkersim.synthesis.analytical:main"
    ),
    "synthesize numerical": Command(
        "search for the smallest constellation that covers a region", "walkersim.synthesis.sweep:main"
    ),
    "synthesize table": Command(
        "write the table of a finished search again, without searching",
        "walkersim.synthesis.sweep_files:main",
    ),
    "synthesize explain": Command(
        "say why one design of a search does or does not cover the region",
        "walkersim.synthesis.explain:main",
    ),
    "atmosphere": Command(
        "make the table of rain and gas losses that a link with use_P618 needs",
        "walkersim.link.p618_generation:main",
    ),
    "certify": Command(
        "repeat the checks behind docs/certificate.md and docs/baseline.md",
        "walkersim.certification.command:main",
    ),
    "figure": Command(
        "draw the figures of a simulation, or a figure or table of the paper",
        "walkersim.plotting.figures.command:main",
    ),
    "view": Command("show a constellation in 3D", "walkersim.plotting.viewer:main"),
}


def main(arguments: list[str] | None = None) -> int:
    """Run the program on `arguments` (default: the command line) and return its exit code."""
    arguments = sys.argv[1:] if arguments is None else arguments
    for name, command in COMMANDS.items():
        num_words = len(name.split())
        if arguments[:num_words] == name.split():
            return run(name, command, arguments[num_words:])

    if arguments and arguments[0] in ("-h", "--help"):
        print(usage())
        return 0
    print(usage(), file=sys.stderr)
    return 2


def run(name: str, command: Command, arguments: list[str]) -> int:
    """Run one command with the arguments after its name."""
    if command.function is None:
        print(f"walkersim {name}: not implemented yet", file=sys.stderr)
        return 1
    module_name, function_name = command.function.split(":")
    return getattr(import_module(module_name), function_name)(arguments)


def usage() -> str:
    """Return the list of commands."""
    lines = [f"  {name:24} {command.summary}" for name, command in COMMANDS.items()]
    return "\n".join(
        [
            "usage: walkersim COMMAND [options]",
            "",
            "Walker satellite constellations",
            "",
            *lines,
            "",
            "walkersim COMMAND --help shows the options of a command.",
        ]
    )
