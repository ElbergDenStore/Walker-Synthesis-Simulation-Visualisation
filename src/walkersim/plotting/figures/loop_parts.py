"""What the moving pictures of "Orbital mechanics 101" share: colours, SVG parts, and writing the files.

Each picture is drawn on dark sky, so that one file serves a light and a dark page. Beside each loop stands a
still picture, for people whose browser asks for reduced motion, and a JSON file with the command and the
numbers that the loop shows.

The drawings in SVG move with the animation elements of SVG itself (`<animate>`), which need no script and no
style sheet. An SVG drawing is 400 units wide and 300 high, and about 350 pixels wide on a phone.
"""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from walkersim.plotting.style import SERIF_FONTS
from walkersim.provenance import git_state, package_versions

WIDTH, HEIGHT = 400, 300

SKY = "#10161d"
SEA = "#24384a"
LAND = "#6f7a80"
WHITE = "#f0f0eb"
SOFT = "#a2aab3"
BLUE = "#5db4ea"
YELLOW = "#ffd27a"
ORANGE = "#ff9650"

TEXT_SIZE = 14


def svg_document(title: str, parts: Sequence[str]) -> str:
    """Return a whole drawing from its parts, on dark sky."""
    fonts = ", ".join(f"'{font}'" for font in SERIF_FONTS)
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
            f'width="{2 * WIDTH}" height="{2 * HEIGHT}" font-family="{fonts}, serif" font-size="{TEXT_SIZE}" '
            'text-anchor="middle" fill="none">',
            f"<title>{escape(title)}</title>",
            f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{SKY}"/>',
            *parts,
            "</svg>\n",
        ]
    )


def text(x: float, y: float, words: str, color: str = WHITE, inside: str = "", **attributes: str) -> str:
    """Return a line of text. `inside` is an animation of it; `attributes` have `_` for `-`."""
    extra = "".join(f' {name.replace("_", "-")}="{value}"' for name, value in attributes.items())
    return f'<text x="{x:g}" y="{y:g}" fill="{color}"{extra}>{escape(words)}{inside}</text>'


class Clock:
    """The time of a loop: how long it lasts, and the moment that the still picture shows.

    Moments are shares of the loop, from 0 to 1. `is_moving` is False for the still picture.
    """

    def __init__(self, duration_s: float, still_at: float, is_moving: bool) -> None:
        self.duration_s = duration_s
        self.still_at = still_at
        self.is_moving = is_moving

    def turning(
        self, content: str, center: tuple[float, float], degrees: float, moves_until: float = 1
    ) -> str:
        """Return `content`, drawn about the origin, turning steadily by `degrees` about `center`.

        Positive is counterclockwise, as in mathematics. It stands still from `moves_until` to the end.
        """
        still_deg = -degrees * min(self.still_at / moves_until, 1)
        moments = [(0, 0), (-degrees, moves_until)] + ([(-degrees, 1)] if moves_until < 1 else [])
        values, shares = zip(*moments, strict=True)
        motion = self._animate("animateTransform", 'attributeName="transform" type="rotate"', values, shares)
        return (
            f'<g transform="translate({center[0]:g} {center[1]:g})">'
            f'<g transform="rotate({still_deg:.2f})">{content}{motion}</g></g>'
        )

    def fading(self, content: str) -> str:
        """Return `content`, which appears at the start of the loop and disappears at its end."""
        motion = self._animate("animate", 'attributeName="opacity"', [0, 1, 1, 0], [0, 0.03, 0.96, 1])
        return f"<g>{content}{motion}</g>"

    def changing_text(
        self, x: float, y: float, words: Sequence[str], color: str = WHITE, moves_until: float = 1
    ) -> str:
        """Return a text that shows each of `words` in turn, evenly over the loop up to `moves_until`.

        The last one stays to the end if the loop stands still before it.
        """
        num_steps = len(words) if moves_until == 1 else len(words) - 1
        starts = [moves_until * step / num_steps for step in range(len(words))] + [1]
        lines = []
        for word, start, end in zip(words, starts, starts[1:], strict=False):
            is_in_still = start <= self.still_at < end
            if not self.is_moving and not is_in_still:
                continue
            on_and_off = [(0, 0), (start, 1), (end, 0)] if start > 0 else [(0, 1), (end, 0)]
            shares, values = zip(*[(share, value) for share, value in on_and_off if share < 1], strict=True)
            motion = self._animate("animate", 'attributeName="opacity" calcMode="discrete"', values, shares)
            lines.append(text(x, y, word, color, motion, opacity=f"{int(is_in_still)}"))
        return "\n".join(lines)

    def _animate(self, tag: str, attributes: str, values: Sequence[float], shares: Sequence[float]) -> str:
        if not self.is_moving:
            return ""
        return (
            f'<{tag} {attributes} dur="{self.duration_s:g}s" repeatCount="indefinite" '
            f'values="{";".join(f"{value:.6g}" for value in values)}" '
            f'keyTimes="{";".join(f"{share:.6g}" for share in shares)}"/>'
        )


def write_svg_files(
    output_dir: Path, name: str, drawings: Mapping[str, str], *, command: str, numbers: Mapping[str, Any]
) -> list[Path]:
    """Write each drawing as `name` with the ending that is its key, and the numbers. Return the paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = [output_dir / f"{name}{ending}.svg" for ending in drawings]
    for path, drawing in zip(paths, drawings.values(), strict=True):
        path.write_text(drawing, encoding="utf-8")
    return [*paths, write_numbers(output_dir / f"{name}.json", command=command, numbers=numbers)]


def write_numbers(path: Path, *, command: str, numbers: Mapping[str, Any]) -> Path:
    """Write what a loop shows, and how it was made, next to it."""
    record = {"command": command, "numbers": numbers, "git": git_state(), "versions": package_versions()}
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path
