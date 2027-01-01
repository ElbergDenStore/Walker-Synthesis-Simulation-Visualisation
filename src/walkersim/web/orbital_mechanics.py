"""Orbital mechanics 101: what the words of the field mean, in the order in which a newcomer needs them.

Every page has it below its text, closed (templates/orbital_mechanics.html). A word on a page is a link to its
entry (term_links.py), so the pages explain nothing themselves. The words are in plotting/plain_words.py.

To explain another word, add it there and in the `terms` of an entry here. tests/web/test_orbital_mechanics.py
fails if a word has no entry, and calculates the numbers in the texts.
"""

from dataclasses import dataclass

from walkersim.plotting.plain_words import TERMS as T
from walkersim.web.moving_pictures import (
    APOGEE_STAYS,
    EARTH_TURNS,
    GEOSTATIONARY,
    NORTH_LOWER,
    PLANES_DRIFT,
    Picture,
)

TITLE = "Orbital mechanics 101"
ANCHOR = "orbital-mechanics-101"


@dataclass(frozen=True)
class Source:
    """A document of this project that has the numbers of an entry and how they were found."""

    title: str
    path: str
    """In the repository."""


@dataclass(frozen=True)
class Entry:
    """One entry."""

    anchor: str
    """Its address on every page."""
    title: str
    terms: tuple[str, ...]
    """The words, in the singular, that lead here."""
    text: tuple[str, ...]
    """Paragraphs."""
    drawing: str = ""
    """The name of a macro in templates/drawings.html."""
    moving_picture: Picture | None = None
    """A large picture above the text."""
    picture_below: Picture | None = None
    source: Source | None = None


ENTRIES = (
    Entry(
        "orbit",
        f"{T.orbit.capitalize()} and {T.orbit_height}",
        (T.orbit, T.orbit_height),
        (
            "A satellite flies sideways so fast that it falls around the Earth instead of onto it: more than "
            "7 km every second if it flies low, and about 3 km on the geostationary orbit, far up. Its path "
            f"is its {T.orbit}. On this site every {T.orbit} is a circle around the middle of the Earth.",
            f"The {T.orbit_height}, or altitude, is how far above the ground that is. At 1000 km, once "
            "around takes 105 minutes. A higher satellite sees more of the Earth, so fewer are needed. A "
            "lower one is nearer to you, so its signal is stronger and arrives sooner.",
        ),
        "orbit",
    ),
    Entry(
        "orbital-plane",
        T.orbital_plane.capitalize(),
        (T.orbital_plane, T.plane),
        (
            f"Every {T.orbit} lies in a flat plane through the middle of the Earth. Several satellites can "
            "share it, one behind the other at equal distances, like beads on a string.",
            f"A rocket usually puts its satellites into one {T.plane}, because turning from one into another "
            f"takes very much fuel. So many {T.plane}s with few satellites in each are costly to launch.",
        ),
        "orbital_plane",
    ),
    Entry(
        "inclination",
        T.inclination.capitalize(),
        (T.inclination,),
        (
            f"The {T.inclination} is the angle between the {T.orbital_plane} and the equator. At 0° a "
            "satellite stays above the equator. At 90° it passes over both poles. In between, it turns "
            f"back at the {T.latitude} of the same size: with 60° it gets as far as about 60° north and "
            "60° south.",
            "Above 90° it flies against the turning of the Earth.",
        ),
        "inclination",
    ),
    Entry(
        "elevation",
        f"{T.elevation.capitalize()} and {T.minimum_elevation}",
        (T.elevation, T.minimum_elevation),
        (
            f"The {T.elevation} is how high a satellite stands in your sky, as an angle: 0° at the "
            "horizon, 90° straight above you. Your fist, at the end of a stretched arm, is about 10° "
            "high.",
            "Low in the sky, satellites are hidden by trees and houses, and their signals have more air to "
            f"cross. So a satellite counts only from a {T.minimum_elevation} upwards.",
        ),
        "elevation",
    ),
    Entry(
        "footprint",
        T.footprint.capitalize(),
        (T.footprint,),
        (
            f"The {T.footprint} of a satellite is the part of the Earth that it can serve: all places "
            f"that see it at the {T.minimum_elevation} or higher. It is nearly a circle, and it moves "
            "over the ground with the satellite.",
            f"From 1000 km and with a {T.minimum_elevation} of 20°, it is about 3500 km across. A greater "
            f"{T.orbit_height} makes it larger, a greater {T.minimum_elevation} smaller.",
        ),
        "footprint",
    ),
    Entry(
        "coverage",
        f"{T.coverage.capitalize()} and {T.coverage_gap}",
        (T.coverage, T.coverage_gap),
        (
            f"A place is covered while it is in the {T.footprint} of at least one satellite, or of as "
            f"many as you ask for. On this site the {T.coverage} has to last: before one {T.footprint} has "
            "moved on, another one must have arrived. A place and moment with too few is a "
            f"{T.coverage_gap}.",
        ),
    ),
    Entry(
        "in-view",
        f"Satellites {T.in_view}",
        (T.in_view,),
        (
            f"A satellite is {T.in_view} of a place while it stands there at the {T.minimum_elevation} or "
            f"higher, so while the place is in its {T.footprint}. One is enough for a connection.",
            f"With two {T.in_view}, one is a reserve if the other fails or something hides it. Changing from "
            "one satellite to the next is called a handover. With two, a receiver can take up the next one "
            "before it lets go of the last, so that nothing is interrupted.",
            "To find its position, a receiver needs four. It measures the time that the signals take, and "
            "has to work out four things: how far north, how far east, how high up it is, and how wrong "
            "its own clock is. How exact that gets also depends on how the four are spread over the sky, "
            "which this site does not judge.",
        ),
    ),
    Entry(
        "latitude-band",
        T.latitude_band.capitalize(),
        (T.latitude, T.latitude_band, T.band),
        (
            f"The {T.latitude} is how far north or south a place is: 0° at the equator, 90° at a pole. A "
            f"{T.latitude_band} is everything between two of them, all the way around the Earth.",
            f"The answer is always for a whole {T.band}. What counts is how far north and south your "
            "region goes, and not how wide it is from west to east. The next entry says why.",
        ),
        "latitude_band",
    ),
    Entry(
        "zonal-coverage",
        f"The Earth turns: {T.zonal_coverage}",
        (T.zonal_coverage, T.ground_track),
        (
            f"The {T.ground_track} is the line of places that a satellite passes over. While a satellite at "
            "1000 km goes around once, the Earth turns by 26° below it. So the next track lies 26° further "
            "west, and in time the tracks cross every longitude.",
            "Low satellites therefore cannot stay with one country. While one of them serves it, the "
            f"others are over far-off places. A {T.constellation} that never leaves the country without a "
            f"satellite serves, in effect, the whole {T.latitude_band} around the Earth. This is "
            f"{T.zonal_coverage}, and it is what this site searches.",
            f"For one region only, {T.orbit}s have to keep step with the turning of the Earth. The best "
            f"known is the geostationary {T.orbit}, 35 786 km above the equator, where a satellite seems "
            "to stand still. But from 60° north it is never higher than 22° in the sky, from 70° north "
            f"12°, and beyond 81° it is below the horizon. Inclined geosynchronous {T.orbit}s, highly "
            f"elliptical ones (the last entry), and Flower Constellations, whose {T.ground_track}s "
            "repeat, are names to look up. This site does not search them.",
            f"For low circular {T.orbit}s, a {T.ground_track} that repeats every day helps less than one "
            f"might think. With the best {T.inclination} for a place, a satellite is {T.in_view} at the best "
            "longitude at most 8.4 % longer than on average. A country as wide as the distance between two "
            f"{T.ground_track}s, 24° to 30°, has the good longitudes and the bad ones, and gains no time.",
        ),
        moving_picture=EARTH_TURNS,
        picture_below=GEOSTATIONARY,
    ),
    Entry(
        "mirror-band",
        T.mirror_band.capitalize(),
        (T.mirror_band,),
        (
            f"Half an {T.orbit} later, every satellite is exactly on the opposite side of the Earth. So "
            f"whatever happens above a {T.latitude_band} in the north happens again above the one as far "
            f"south of the equator, its {T.mirror_band}. The same satellites cover both.",
            f"This holds for perfect circles. On {T.real_orbit}s, north and south are not quite alike.",
        ),
        "mirror_band",
    ),
    Entry(
        "constellation",
        f"{T.constellation.capitalize()} and {T.shell}",
        (T.constellation, T.shell),
        (
            f"A {T.constellation} is a group of satellites that do a job together. A {T.shell} is all those "
            f"with the same {T.orbit_height} and the same {T.inclination}: many {T.orbital_plane}s, which "
            "together surround the Earth like the shell of an egg.",
            f"Large {T.constellation}s have several {T.shell}s. Every answer on this site is a "
            f"{T.constellation} of one {T.shell}.",
        ),
    ),
    Entry(
        "walker-delta",
        T.walker_delta,
        (T.walker_delta,),
        (
            f"All {T.plane}s have the same {T.inclination} and cross the equator at equal distances, all the "
            "way around it. So they cross each other like the threads of a ball of wool. The satellites are "
            f"densest near the {T.latitude}s where they turn back.",
            "It is named after the British engineer John Walker, who studied such patterns. Galileo, "
            "Europe’s satellites for navigation, is one.",
        ),
        "walker_delta",
    ),
    Entry(
        "walker-star",
        T.walker_star,
        (T.walker_star,),
        (
            f"The {T.plane}s pass over the poles, or nearly, and meet there like the lines between the "
            "segments of an orange. On their way north they cross only half of the equator, because each "
            "comes back south over the other half. Iridium and OneWeb fly like this.",
            f"Neighbouring {T.plane}s fly the same way, side by side. Only at the seam, between the last "
            f"{T.plane} and the first, do satellites pass in opposite directions, and there the "
            f"{T.plane}s have to be closer together. On this site a {T.walker_star} always has an "
            f"{T.inclination} of 90°.",
        ),
        "walker_star",
    ),
    Entry(
        "phasing",
        T.phasing.capitalize(),
        (T.phasing,),
        (
            f"The {T.phasing} says how the satellites of one {T.plane} are shifted against those of the "
            f"next, so that their {T.footprint}s fill each other’s holes. In a {T.walker_delta} it is a "
            f"whole number F: from each {T.plane} to the next, the satellites are F × 360° / T further "
            f"along, where T is the number of all satellites. In a {T.walker_star} the shift is always "
            "half the distance between two satellites.",
            f"Engineers write a {T.walker_delta} as T/P/F, where P is the number of {T.plane}s. Galileo is "
            f"24/3/1, with an {T.inclination} of 56°.",
        ),
        "phasing",
    ),
    Entry(
        "why-one-inclination",
        f"Why all {T.plane}s share one {T.orbit_height} and {T.inclination}",
        ("J2",),
        (
            "The Earth is slightly flattened. Its bulge at the equator, called J2 in the formulas, makes "
            f"every {T.orbital_plane} turn slowly around the Earth’s axis. How fast depends on the "
            f"{T.orbit_height} and the {T.inclination}. At 550 km, a {T.plane} with 53° turns by 4.5° a "
            "day and one with 70° by 2.6° a day. After 46 days they have moved 90° against each other, "
            "and a pattern made of both is gone.",
            f"{T.plane.capitalize()}s of the same height and {T.inclination} turn together. That is why a "
            f"Walker {T.constellation} has one of each. Within such a {T.shell}, small pushes hold the "
            "pattern. Of the Starlink satellites that stayed in theirs for eleven months, the middle one "
            "was 0.02° to 0.05° from its place in the end, in spite of the strongest solar storm in twenty "
            "years. Without pushes, even alike satellites lose their places: 28 small ones without an "
            "engine were 19° off after a month.",
            f"{T.plane.capitalize()}s of two {T.inclination}s can be kept in step too, at two heights at "
            "which they turn equally fast. Two Starlink shells had such heights, 7.5 km apart, and their "
            "planes moved against each other by only 0.01° in eleven months. Their inclinations were "
            "almost the same, though: 10° of difference would take about 400 km. And their satellites did "
            "not stay together. A lower one goes around faster, and 7.5 km made 8.75° a day. So two shells "
            "are two patterns that slide through each other, and one cannot be relied on to fill the gaps "
            "of the other.",
            f"OneWeb flies each of its twelve {T.plane}s at a height of its own. So the satellites of one "
            f"{T.plane} can stay in step, but in most {T.plane}s they pass those of the next by about "
            "20° a day.",
            "Further irregularities of the Earth, J3, J4 and so on, are hundreds of times smaller. And a "
            f"Walker {T.constellation} that turns as a whole covers as well as before: the answer holds "
            "however it is turned.",
        ),
        source=Source("What real constellations show", "docs/real_constellations.md"),
        moving_picture=PLANES_DRIFT,
    ),
    Entry(
        "north-and-south",
        f"{T.real_orbit.capitalize()}s: lower in the north, higher in the south",
        (T.real_orbit, T.frozen_orbit, "J3"),
        (
            "First J2, the flattening. From the middle of the Earth it is 6378 km to the equator, but "
            "21 km less to a pole. So a satellite on a perfect circle is 21 km higher above the ground "
            "at the poles than at the equator. J2 also moves the satellite itself up and down, by up to "
            f"about 1.5 km, twice in every {T.orbit}. All of this is the same in the north as in the "
            "south.",
            "J3 is the difference between north and south. The Earth is also very slightly pear-shaped, "
            "with the narrow end in the north. J3 is more than 400 times weaker than J2, and in a "
            f"single day you would hardly notice it. But it pushes the same way in every {T.orbit}, and "
            "over weeks that adds up.",
            f"The {T.orbit} stays almost a perfect circle, but the whole circle slides south, so that "
            "its middle is no longer the middle of the Earth. Its satellites then fly lower over the "
            f"north and higher over the south. At 1000 km, with an {T.inclination} of 75°, a circle that "
            "is left alone is 14 km lower in the far north after three months. Then it slides back, "
            "because J2 slowly turns the push around. After six months it is where it began.",
            f"Halfway out, the two effects balance. An {T.orbit} that is put there from the start stays "
            f"as it is, and is called a {T.frozen_orbit}. It is about 7 km lower in the far north, and 7 "
            "km higher in the far south. At other heights it is much the same, and with a smaller "
            f"{T.inclination} less. Near 63.4° it can be quite different: there J2 no longer turns the "
            "push, and even smaller irregularities of the Earth count.",
            f"The answers of this site are {T.proven} for perfect circles, which serve a "
            f"{T.latitude_band} and its {T.mirror_band} alike. The proof counts the flattened ground, "
            f"but not J3. With J3, each {T.footprint} is a little smaller in the north and a little "
            f"larger in the south. At 1000 km and with a {T.minimum_elevation} of 20°, its radius is "
            "1745 km. If the satellite flies 7 km lower, it is about 8.5 km less. A result says what "
            "these 7 km would cost. For the far north that is a fair number. Near the equator it is too "
            f"much, and for {T.orbit}s that are left alone it can be too little.",
        ),
        moving_picture=NORTH_LOWER,
    ),
    Entry(
        "guaranteed-elevation",
        f"{T.guaranteed_elevation.capitalize()}, and the two questions of this site",
        (T.guaranteed_elevation,),
        (
            "Satellites come and go, so the highest one in your sky stands now higher, now lower. The "
            f"{T.guaranteed_elevation} of a {T.constellation} is the lowest that this ever gets, at the "
            f"worst place of the {T.latitude_band} and the worst moment. If you ask for two satellites "
            f"{T.in_view}, it is that of the second highest.",
            "This site asks one thing from either end. “How many satellites does it take?” begins with a "
            f"{T.minimum_elevation} and looks for the fewest satellites that guarantee it. “How good can N "
            f"satellites be?” begins with their number and looks for the highest {T.elevation} that so many "
            "can guarantee.",
            "For Greenland, from 1000 km, 20° take 45 satellites, and 45 satellites can guarantee 20.43°. "
            "With 60 it is 24.99°. The higher they already stand, the more satellites another degree takes.",
        ),
    ),
    Entry(
        "proven",
        T.proven.capitalize(),
        (T.proven,),
        (
            f"{T.proven.capitalize()} means that the {T.coverage} was not just tried out at some places and "
            f"times. It is shown by calculation for every place in the {T.latitude_band} and every moment.",
            f"This holds for ideal {T.orbit}s: perfect circles, with every satellite working and exactly "
            f"where it should be. Real {T.orbit}s are disturbed a little, by the bulge of the Earth, the "
            "Moon and the Sun, and low down by the last traces of air, which make a satellite sink: at 550 "
            "km it has to push itself up again and again. Satellites also fail. So a real "
            f"{T.constellation} needs some more of them.",
        ),
    ),
    Entry(
        "sgp4",
        f"{T.sgp4}: what it has, and what it leaves out",
        (T.sgp4,),
        (
            f"{T.sgp4} is the usual model of real satellites: their public {T.orbit} data, the two-line "
            "elements, is made for it. These data are good to about a kilometre at their own date and "
            "quickly get worse, say the authors of the program that this site uses (Vallado and others, "
            "“Revisiting Spacetrack Report #3”). It is not the complete model. That would follow each "
            "satellite step by step, with the whole pull of the Earth, the air, the Sun and the Moon, and "
            "this site does not have one.",
            f"What it adds to a circle are three terms of the Earth’s pull. J2, the flattening, slowly turns "
            f"the {T.plane} and the {T.orbit} within it, and moves the satellite up and down in every "
            f"{T.orbit}. J3, the difference between north and south, makes {T.real_orbit}s lower in the far "
            f"north and higher in the far south. J4 is a small correction to the slow turning. Here every "
            f"satellite begins on its {T.frozen_orbit}, so this shift does not build up: it is there from "
            "the start and stays. Places in the north can therefore need a few more satellites than on "
            "perfect circles, and places in the south fewer.",
            "It leaves out every finer irregularity of the Earth and the pressure of sunlight. Below about "
            "5900 km it also leaves out the Sun and the Moon, and that the Earth pulls differently at "
            f"different longitudes. Air drag is a part of {T.sgp4}, but it is switched off here: a real "
            "satellite at 550 km sinks and is pushed up again. No satellite corrects its "
            f"{T.orbit} here, and none fails.",
            f"The proof of this site is a calculation for circles. With {T.sgp4} it can only look: at "
            f"thousands of places and moments, whether there is a satellite. A {T.coverage_gap} that it "
            "finds is there. If it finds none, that is strong evidence and not proof, because a small "
            f"{T.coverage_gap} can lie between the places and moments.",
        ),
    ),
    Entry(
        "elliptical-orbits",
        "Highly elliptical orbits and 63.4°",
        ("highly elliptical", "apogee"),
        (
            f"An {T.orbit} can also be a long ellipse. A satellite is slowest at its highest point, the "
            "apogee, so it stays high above one part of the Earth for hours.",
            "But J2 also turns the ellipse within its plane, so the apogee wanders to other "
            f"{T.latitude}s. Only at an {T.inclination} of 63.4° (or 116.6°) does it stay. Molniya and "
            f"Tundra {T.orbit}s use this.",
            f"The 63.4° keep the apogee over one {T.latitude}. To come back over the same longitudes too, "
            "the satellite must also keep step with the Earth and take half a day for one turn, as in a "
            f"Molniya {T.orbit}, or a day, as in a Tundra {T.orbit}. This site searches circles only.",
        ),
        moving_picture=APOGEE_STAYS,
    ),
)
