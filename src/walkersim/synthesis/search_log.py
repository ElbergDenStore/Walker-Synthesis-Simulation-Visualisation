"""What `walkersim synthesize grid` prints: one table row per orbit height, and the totals at the end.

The row answers what a person who watches a search wants to know: how many satellites it takes at this height,
which design that is, whether there are others, and how the rest failed. With `--verbose` there is also a
line per number of satellites (`rejections.describe_size`).
"""

from walkersim.angle_text import full_angle, latitude_text
from walkersim.config.backhaul import describe_backhaul, service_requirement
from walkersim.config.synthesis import SynthesisConfig
from walkersim.synthesis.evaluation import margin_text
from walkersim.synthesis.sweep_files import SAMPLED_EVIDENCE, AltitudeResult, FilterPerformance

NOTHING_PASSED = "Every candidate was rejected: no design in the configured ranges covers the region."

MOMENTS = {"random": "random moments", "even": "even steps of time"}
"""What `SynthesisConfig.moment_layout` is called in the output."""

DESIGN_HEADS = (
    f"{'Orbit':>7}  {'Fewest':>10}  {'Design':>9}  {'':>7}  {'Inclination':>17}  {'Designs of':>10}  "
    f"{'Candidates':>10}",
    f"{'height':>7}  {'satellites':>10}  {'(planes x':>9}  {'Phasing':>7}  {'':>17}  {'that size':>10}  "
    f"{'tried':>10}",
    f"{'(km)':>7}  {'':>10}  {'sats)':>9}  {'':>7}  {'(deg)':>17}  {'':>10}  {'':>10}",
)
EXACT_HEADS = (f"{'Margin':>8}", f"{'(deg)':>8}", "")
SAMPLED_HEADS = (f"{'Rejected in stage':^21}", f"{'1':>9} {'2':>5} {'3':>5}", "")


def table_head(config: SynthesisConfig) -> str:
    """Return what is searched, and the heads of the columns."""
    south_deg, north_deg = config.latitude_range_deg
    num_heights = len(config.orbit_height_values_km())
    requirement = ""
    if config.backhaul is not None:
        requirement = (
            f"Service requirement: {service_requirement(config.backhaul)} "
            f"({describe_backhaul(config.backhaul)}).\n"
        )
    needed = config.min_satellites_in_view
    in_view = f"minimum elevation {config.min_elevation_deg:g} degrees"
    if needed > 1:
        in_view = f"at least {needed} satellites at or above {config.min_elevation_deg:g} degrees"
    order = ", highest first" if num_heights > 1 else ""
    how = {
        "exact": "Every candidate is decided exactly, for every place and all time.",
        "sampled": f"Every candidate is tested with sampled users and {MOMENTS[config.moment_layout]}.",
    }[config.verification]
    outcome_heads = EXACT_HEADS if config.verification == "exact" else SAMPLED_HEADS
    heads = [
        f"{design}  {outcome}  {time:>7}".rstrip()
        for design, outcome, time in zip(DESIGN_HEADS, outcome_heads, ("", "Time", ""), strict=True)
    ]
    return (
        f"Searching the smallest Walker {config.kind.capitalize()} for users at latitude "
        f"{latitude_text(south_deg)} to {latitude_text(north_deg)}, "
        f"{in_view},\n"
        f"at {count_text(num_heights, 'orbit height')}{order}. {how}\n{requirement}\n" + "\n".join(heads)
    )


def table_row(altitude: AltitudeResult, is_stored: bool = False) -> str:
    """Return the row of one orbit height. `is_stored`: it was read from the folder, not searched now."""
    design = altitude.selected
    found = f"{'none found':>10}  {'-':>9}  {'-':>7}  {'-':>17}  {'-':>10}"
    if design is not None:
        architecture = f"{design.num_planes} x {design.sats_per_plane}"
        found = (
            f"{design.num_sats:>10}  {architecture:>9}  {design.phasing:>7g}  "
            f"{full_angle(design.inclination_deg):>17}  {len(altitude.passing):>10,}"
        )
    if len(altitude.stages) == 1:
        outcome = f"{margin_text(design.margin_deg) if design else '-':>8}"
    else:
        first, second, third = (stage.num_entered - stage.num_passed for stage in altitude.stages)
        outcome = f"{first:>9,} {second:>5,} {third:>5,}"
    time = "stored" if is_stored else duration_text(altitude.wall_time_s)
    num_tried = altitude.stages[0].num_entered
    return f"{altitude.orbit_height_km:>7g}  {found}  {num_tried:>10,}  {outcome}  {time:>7}"


def totals(config: SynthesisConfig, performance: FilterPerformance) -> str:
    """Return the stages with their numbers over all orbit heights, and what the result means."""
    heights = count_text(performance.num_altitudes, "orbit height")
    return (
        f"{format_filter_table(performance)}\n"
        "A sample is one place at one time.\n\n"
        f"{heights} in {duration_text(performance.wall_time_s)}. {_meaning(config, performance)}"
    )


def _meaning(config: SynthesisConfig, performance: FilterPerformance) -> str:
    """Return what is now known about the designs that passed."""
    if config.verification == "exact":
        return _what_is_proven(config, performance)
    designs = count_text(performance.num_valid_designs, "design")
    if performance.num_valid_designs == 0:
        return NOTHING_PASSED
    if config.allows_gaps:
        return f"{designs} met the coverage threshold of every stage, which allows gaps."
    last = ""
    if config.num_confirming_start_times:
        what = "the closer look and the last stage" if config.closer_look else "the last stage"
        last = f" Only the design shown at each height went through {what}."
    elif config.closer_look:
        last = " Nor was there one in a closer look at one repeat of the pattern of each."
    return f"No gap was found among the sampled users in {designs}.{last}\n{SAMPLED_EVIDENCE}"


def _what_is_proven(config: SynthesisConfig, performance: FilterPerformance) -> str:
    if performance.num_undecided:
        undecided = (
            f"Undecided: {count_text(performance.num_undecided, 'candidate')}, with neither a proof nor a "
            "gap. They do not count as covering, so a smaller design may exist."
        )
        others = "Every other smaller design"
    else:
        undecided, others = "", "Every smaller design"
    if performance.num_valid_designs == 0:
        return undecided or NOTHING_PASSED
    skipped = f" (fewer than {config.min_num_sats} satellites were not tried)" if config.min_num_sats else ""
    designs = count_text(performance.num_valid_designs, "design")
    needed = config.min_satellites_in_view
    has = "a satellite" if needed == 1 else f"at least {needed} satellites in view"
    return (
        f"Proven for {designs}, on circular two-body orbits: every "
        f"place in the region always has {has}.\n{others} in the configured ranges has a gap{skipped}. "
        f"The margin is how far the footprints could shrink. {undecided}"
    ).rstrip()


def format_filter_table(performance: FilterPerformance) -> str:
    """Return the paper's multi-stage filtering table as text."""
    lines = ["Stage         Constellations  % of previous  Samples each  Mean time (s)"]
    rows = [
        ("Full grid", performance.full_grid_size, "-", "-"),
        ("Reduced grid", performance.reduced_grid_size, "-", "-"),
    ]
    for stage in performance.stages:
        samples = f"{stage.mean_num_samples:,.0f}" if stage.num_entered else "-"
        mean_time = f"{stage.mean_evaluation_time_s:.2g}" if stage.num_entered else "-"
        rows.append((stage.name, stage.num_entered, samples, mean_time))
    previous = None
    for name, count, samples, mean_time in rows:
        share = f"{100 * count / previous:.2f}" if previous else "-"
        lines.append(f"{name:12}  {count:14,}  {share:>13}  {samples:>12}  {mean_time:>13}")
        previous = count
    return "\n".join(lines)


def count_text(count: int, noun: str) -> str:
    """Return for example "1 design" or "14 designs"."""
    return f"{count:,} {noun}{'' if count == 1 else 's'}"


def duration_text(duration_s: float) -> str:
    """Return a computing time in seconds, minutes or hours."""
    if duration_s < 60:
        return f"{duration_s:.1f} s"
    return f"{duration_s / 60:.1f} min" if duration_s < 3600 else f"{duration_s / 3600:.1f} h"
