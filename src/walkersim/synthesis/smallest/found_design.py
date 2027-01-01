"""A design that the search has found, as it is stored, printed and typed in again; and a layout that it could
not decide."""

from collections.abc import Iterable
from dataclasses import dataclass

from walkersim.angle_text import full_angle
from walkersim.config.simulation import ConstellationConfig
from walkersim.exact_coverage.exact_check import Design
from walkersim.synthesis.smallest.layouts import FreeStar, Layout


@dataclass(frozen=True)
class FoundDesign:
    """A constellation that is proven to cover with exactly these numbers. The angles have few decimals."""

    orbit_height_km: float
    kind: str
    num_sats: int
    num_planes: int
    sats_per_plane: int
    phasing: float
    """Walker's F. For a Star half the number of planes, which is a shift by half a satellite spacing."""
    inclination_deg: float
    plane_spacing_deg: float | None
    """Between the ascending nodes of neighbouring planes of a Star. None for a Delta, where it is 360 / P."""
    margin_deg: float
    """Proven: every footprint could shrink by this angle, seen from the Earth's centre."""

    def __post_init__(self) -> None:
        if not self.margin_deg >= 0:
            raise ArithmeticError(f"a design that covers cannot have a margin of {self.margin_deg} degrees")

    @property
    def walker_notation(self) -> str:
        """Satellites, planes and phasing, for example "56/4/2"."""
        return f"{self.num_sats}/{self.num_planes}/{self.phasing:g}"

    @property
    def angles_in_words(self) -> str:
        """The angles with all their decimals: "90 degrees, planes 46.49 degrees apart"."""
        spacing = ""
        if self.plane_spacing_deg is not None and self.num_planes > 1:
            spacing = f", planes {full_angle(self.plane_spacing_deg)} degrees apart"
        return f"{full_angle(self.inclination_deg)} degrees{spacing}"

    def design(self) -> Design:
        """Return the design for the exact check."""
        numbers = (
            self.kind,
            self.orbit_height_km * 1e3,
            self.inclination_deg,
            self.num_planes,
            self.sats_per_plane,
            self.phasing,
        )
        if self.plane_spacing_deg is None:
            return Design(*numbers)
        return FreeStar(*numbers, self.plane_spacing_deg)

    def constellation(self) -> ConstellationConfig:
        """Return the design for a simulation or the viewer."""
        seam_ratio = None
        if self.kind == "star" and self.num_planes == 1:
            seam_ratio = 1.0  # a single plane has no neighbour, and any ratio places it alike
        elif self.kind == "star":
            # P planes have P - 1 distances between them, and the seam is what these leave of 180 degrees. The
            # ratio is the seam divided by one distance.
            seam_ratio = 180 / self.plane_spacing_deg - (self.num_planes - 1)
        return ConstellationConfig(
            kind=self.kind,
            orbit_height_m=self.orbit_height_km * 1e3,
            inclination_deg=self.inclination_deg,
            num_planes=self.num_planes,
            sats_per_plane=self.sats_per_plane,
            phasing=self.phasing if self.kind == "delta" else None,
            seam_ratio=seam_ratio,
        )


@dataclass(frozen=True)
class UndecidedLayout:
    """A layout for which neither a covering design nor a gap at every choice of angles could be shown."""

    num_planes: int
    sats_per_plane: int
    phasing: int | None
    """Walker's F of a Delta. None for a Star, whose planes are shifted by half a satellite spacing."""

    @property
    def num_sats(self) -> int:
        """Satellites in the whole constellation."""
        return self.num_planes * self.sats_per_plane

    def could_replace(self, design: FoundDesign) -> bool:
        """Return whether the design would not be the smallest for its number of planes if this one covers."""
        return self.num_sats < design.num_sats and self.num_planes <= design.num_planes

    def is_beaten_by(self, design: FoundDesign) -> bool:
        """Return whether it does not matter if this one covers, because a design needs no more satellites and
        no more planes."""
        return design.num_sats <= self.num_sats and design.num_planes <= self.num_planes


def as_undecided(layout: Layout) -> UndecidedLayout:
    """Return what is stored of an undecided layout."""
    return UndecidedLayout(layout.num_planes, layout.sats_per_plane, getattr(layout, "phasing", None))


def as_found(design: Design, margin_deg: float) -> FoundDesign:
    """Return a design of the search with its margin."""
    return FoundDesign(
        orbit_height_km=design.orbit_height_m / 1e3,
        kind=design.kind,
        num_sats=design.num_planes * design.sats_per_plane,
        num_planes=design.num_planes,
        sats_per_plane=design.sats_per_plane,
        phasing=design.phasing,
        inclination_deg=design.inclination_deg,
        plane_spacing_deg=design.plane_spacing_deg if isinstance(design, FreeStar) else None,
        margin_deg=margin_deg,
    )


def unbeaten(designs: Iterable[FoundDesign]) -> list[FoundDesign]:
    """Return the designs for which no other has as few satellites and as few planes, the fewest satellites
    first. Of two that are equal in both, the one with the larger margin."""
    kept: list[FoundDesign] = []
    for design in sorted(designs, key=lambda one: (one.num_sats, one.num_planes, -one.margin_deg)):
        if not kept or design.num_planes < kept[-1].num_planes:
            kept.append(design)
    return kept
