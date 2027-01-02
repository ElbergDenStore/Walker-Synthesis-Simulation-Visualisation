"""The command line program `walkersim`.

This file only passes the arguments on. To add a command, add one line to `COMMANDS`.
"""

import sys
from dataclasses import dataclass
from difflib import get_close_matches
from importlib import import_module


@dataclass(frozen=True)
class Command:
    """One command: what it does, and the function that does it."""

    summary: str
    function: str
    """ "module:function". It takes the arguments after the command's name and returns the exit code. It is
    imported only when the command runs."""


COMMANDS = {
    "simulate": Command(
        "simulate one constellation: coverage and, optionally, the link budget",
        "walkersim.simulate_command:main",
    ),
    "synthesize analytical": Command(
        "smallest Walker Star by the street-of-coverage formula", "walkersim.synthesis.analytical:main"
    ),
    "synthesize numerical": Command(
        "find the smallest constellation that covers a region, and what fewer planes cost",
        "walkersim.synthesis.smallest.command:main",
    ),
    "synthesize best-elevation": Command(
        "find how high above the horizon so many satellites can always keep one",
        "walkersim.synthesis.best_elevation.command:main",
    ),
    "synthesize regional": Command(
        "compare constellations for one region, on a repeating ground track, with those for its whole band",
        "walkersim.synthesis.regional.command:main",
    ),
    "synthesize beyond-walker": Command(
        "look for several shells and irregular constellations that serve a region with fewer satellites",
        "walkersim.synthesis.beyond_walker.command:main",
    ),
    "synthesize ellipses": Command(
        "find how few satellites serve a region from ellipses and geosynchronous orbits, and what that costs",
        "walkersim.synthesis.regional_ellipses.command:main",
    ),
    "synthesize grid": Command(
        "search a grid of constellations, as the paper did; also with sampled users and ground stations",
        "walkersim.synthesis.sweep:main",
    ),
    "synthesize table": Command(
        "write the table of a finished search again, without searching",
        "walkersim.synthesis.sweep_files:main",
    ),
    "synthesize designs": Command(
        "state the designs that a search found, each also as a configuration to simulate",
        "walkersim.plotting.stated_search:main",
    ),
    "synthesize explain": Command(
        "say why one design of a search does or does not cover the region",
        "walkersim.synthesis.explain:main",
    ),
    "synthesize nearest-miss": Command(
        "show the smaller design of a search that comes closest to covering",
        "walkersim.plotting.nearest_miss:main",
    ),
    "real-constellations": Command(
        "measure how real constellations held together, from downloaded element sets",
        "walkersim.orbit_history.command:main",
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
    "serve": Command("run the website: searches from a browser, with a queue", "walkersim.web.command:main"),
}


def main(arguments: list[str] | None = None) -> int:
    """Run the program on `arguments` (default: the command line) and return its exit code."""
    arguments = sys.argv[1:] if arguments is None else arguments
    for name, command in COMMANDS.items():
        num_words = len(name.split())
        if arguments[:num_words] == name.split():
            return run(command, arguments[num_words:])

    # "synthesize" alone is no command, but the first word of several.
    first_word = arguments[0] if arguments else ""
    group = first_word if commands_in(first_word) else ""
    rest = arguments[1:] if group else arguments
    if rest and rest[0] in ("-h", "--help"):
        print(usage(group))
        return 0
    problem = there_is_no_command(arguments, group) if rest else "Which COMMAND?"
    print(f"{usage(group)}\n\n{problem}", file=sys.stderr)
    return 2


def run(command: Command, arguments: list[str]) -> int:
    """Run one command with the arguments after its name."""
    module_name, function_name = command.function.split(":")
    return getattr(import_module(module_name), function_name)(arguments)


def commands_in(group: str) -> list[str]:
    """Return the commands of two words that begin with `group`, for example "synthesize"."""
    return [name for name in COMMANDS if name.startswith(f"{group} ")]


def there_is_no_command(arguments: list[str], group: str) -> str:
    """Return a message that names the unknown command at the start of `arguments`, and the nearest one."""
    typed = " ".join(arguments[:2]) if group else arguments[0]
    nearest = nearest_command(arguments)
    hint = f" Did you mean {nearest!r}?" if nearest else ""
    return f"walkersim: there is no command {typed!r}.{hint}"


def nearest_command(arguments: list[str]) -> str | None:
    """Return the command, or the first word of several, that was probably meant.

    Each word is compared for itself. Compared as a whole, "synthesize frob" would be near every "synthesize".
    """
    first = get_close_matches(arguments[0], dict.fromkeys(name.split()[0] for name in COMMANDS), n=1)
    if not first or first[0] in COMMANDS:
        return first[0] if first else None
    second = get_close_matches(
        " ".join(arguments[1:2]), [name.split()[1] for name in commands_in(first[0])], n=1
    )
    if second:
        return f"{first[0]} {second[0]}"
    return first[0] if first[0] != arguments[0] else None


def usage(group: str = "") -> str:
    """Return the list of all commands, or of those in a group."""
    program = f"walkersim {group}".rstrip()
    names = commands_in(group) if group else COMMANDS
    return "\n".join(
        [
            f"usage: {program} COMMAND [options]",
            "",
            "Walker satellite constellations",
            "",
            *(f"  {name:26} {COMMANDS[name].summary}" for name in names),
            "",
            f"{program} COMMAND --help shows the options of a command.",
        ]
    )
