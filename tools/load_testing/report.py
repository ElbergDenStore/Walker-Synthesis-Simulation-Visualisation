"""The result of a load test as text."""

from collections import Counter
from collections.abc import Sequence

from tools.load_testing.server_use import ServerUse
from tools.load_testing.visitors import Visit

ENDINGS = {
    "answered": "got a result",
    "failed": "got a job that did not work",
    "refused": "were refused",
    "unfinished": "were still waiting when the test ended",
    "error": "met an error",
}


def report(visits: Sequence[Visit], use: ServerUse, num_processors: int) -> str:
    """Return the text. Times are those of the visitors, not of the server."""
    minutes = use.duration_s / 60
    num_answered = sum(visit.ending == "answered" for visit in visits)
    answers = [answer for visit in visits for answer in visit.answers]
    lines = [f"{len(visits)} visitors, {minutes:.1f} minutes"]
    for ending, words in ENDINGS.items():
        those = [visit for visit in visits if visit.ending == ending]
        if those:
            lines.append(f"  {len(those):4d} {words}")
        for reason, count in Counter(visit.reason for visit in those if visit.reason).most_common():
            lines.append(f"         {count:4d} x {reason}")
    all_cpu_s = use.jobs_cpu_s + use.website_cpu_s
    num_jobs = len({visit.job for visit in visits if visit.job})
    lines += [
        f"Results: {num_answered / minutes:.1f} a minute, from {num_jobs} jobs (equal questions share one)",
        f"From the click to the number: {_spread([visit.number_after_s for visit in visits])} s",
        f"From the click to the last picture: {_spread([visit.pictures_after_s for visit in visits])} s",
        f"Time to answer one request: {_spread([answer.took_s * 1000 for answer in answers])} ms",
        f"Requests: {len(answers)}, of which {_other_than_expected(visits)}",
        f"Memory at most: {use.memory_GB:.2f} GB, the website itself {use.website_memory_GB:.2f} GB",
        f"Processors in use: {all_cpu_s / use.duration_s:.2f} of {num_processors}, "
        f"the website itself {use.website_cpu_s / use.duration_s:.2f} "
        f"({1000 * use.website_cpu_s / max(len(answers), 1):.1f} ms for each request)",
    ]
    return "\n".join(lines)


def _other_than_expected(visits: Sequence[Visit]) -> str:
    """Count the requests that were not answered with a page or a file."""
    statuses = Counter(answer.status for visit in visits for answer in visit.answers if answer.status >= 400)
    num_lost = sum(len(visit.lost_requests) for visit in visits)
    counted = [f"{count} got {status}" for status, count in sorted(statuses.items())]
    return ", ".join([*counted, f"{num_lost} no answer"])


def _spread(values: Sequence[float | None]) -> str:
    """Return the median, the value below which nine of ten are, and the largest. None is left out."""
    ordered = sorted(value for value in values if value is not None)
    if not ordered:
        return "nobody"
    ninth_tenth = ordered[min(int(0.9 * len(ordered)), len(ordered) - 1)]
    return f"median {ordered[len(ordered) // 2]:.0f}, 90 % below {ninth_tenth:.0f}, longest {ordered[-1]:.0f}"
