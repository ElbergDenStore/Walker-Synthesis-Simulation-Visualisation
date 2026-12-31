"""What a visitor does: choose, ask, and wait on the page of the job as static/refresh.js does."""

import html
import http.client
import json
import random
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from tools.load_testing.browser import Answer, Browser
from tools.load_testing.searches import random_answers

SECONDS_TO_CHOOSE = (5.0, 20.0)
"""Between opening the first page and pressing the button."""
SHARE_THAT_WAITS_FOR_PICTURES = 0.8
"""The others leave when they know the number. Their job goes on without them."""


@dataclass
class Visit:
    """What one visitor met with."""

    ending: str = "error"
    """`answered`, `refused`, `failed` (the job ended without a result), `unfinished` (the test ended first)
    or `error`."""
    reason: str = ""
    """Of a refusal, a failure or an error, in the words of the website."""
    number_after_s: float | None = None
    """From pressing the button until the page named a number of satellites that is enough."""
    pictures_after_s: float | None = None
    """The same until the last picture was there; None for a visitor who did not wait for it."""
    job: str = ""
    """The address of the job. Visitors who asked the same question have the same one."""
    lost_requests: list[str] = field(default_factory=list)
    """Requests of a waiting page that got no answer at all. The page tries again."""
    answers: list[Answer] = field(default_factory=list)
    """Every request."""


def visit_together(
    website: str, num_visitors: int, arrive_within_s: float, max_s: float, seed: int
) -> list[Visit]:
    """Let visitors arrive at random moments, and return what each met with. After `max_s` they all leave."""
    chance, leave_at = random.Random(seed), time.monotonic() + max_s
    visits = [Visit() for _ in range(num_visitors)]
    threads = []
    for number, visit in enumerate(visits):
        visitor = _Visitor(Browser(website, number), visit, random.Random(chance.random()), leave_at)
        threads.append(threading.Timer(chance.uniform(0, arrive_within_s), visitor.run))
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return visits


class _Visitor:
    """A person with a browser, who asks for one search."""

    def __init__(self, browser: Browser, visit: Visit, chance: random.Random, leave_at: float) -> None:
        self.browser, self.visit, self.chance, self.leave_at = browser, visit, chance, leave_at

    def run(self) -> None:
        """Do everything, and note how it ended."""
        try:
            self._ask_and_wait()
        except (http.client.HTTPException, OSError) as error:
            self.visit.ending, self.visit.reason = "error", str(error) or repr(error)
        finally:
            self.visit.answers = self.browser.answers
            self.browser.close()

    def _ask_and_wait(self) -> None:
        self._must_open("/")
        choice = random_answers(self.chance)
        time.sleep(self.chance.uniform(*SECONDS_TO_CHOOSE))
        self.browser.send("/two-views", choice | {"changed": "answers"})  # as start.js does after a change
        pressed_at = time.monotonic()
        answer = self.browser.send("/searches", choice | {"use": "answers"})
        if answer.status != 303:
            self.visit.ending, self.visit.reason = "refused", _reason_in(answer)
            return
        page = self._must_open(answer.moved_to)
        self.visit.job, self.visit.ending = page.address, "unfinished"

        page = self._wait_while(page, lambda now: _has_no_number(now) and _next_look_s(now))
        if page is None:
            return
        self.visit.number_after_s = time.monotonic() - pressed_at
        if self.chance.random() < SHARE_THAT_WAITS_FOR_PICTURES:
            page = self._wait_while(page, _next_look_s)
            if page is None:
                return
            self.visit.pictures_after_s = time.monotonic() - pressed_at
        # A visitor sees this on the page. The words of the page may change; these do not.
        job = json.loads(self.browser.get(f"/api{page.address}").text)
        has_failed = job["state"] in ("failed", "cancelled")
        self.visit.ending, self.visit.reason = "failed" if has_failed else "answered", job["message"]
        if not has_failed and "data-part=" not in page.text:  # plain.html, which stands in for a broken page
            self.visit.ending, self.visit.reason = "error", "the page of the result could not be made"

    def _wait_while(self, page: Answer, must_wait: Callable[[Answer], object]) -> Answer | None:
        """Load the page of a job again as often as it says, with the pictures that are new on it
        (refresh.js). Return the first one for which there is no more to wait, or None if the test ends."""
        while must_wait(page):
            seconds = _next_look_s(page)
            if time.monotonic() + seconds > self.leave_at:
                return None
            time.sleep(seconds)
            try:
                now = self.browser.get(page.address)
                if now.status == 200:
                    page = now
                    self.browser.load_new_files_of(page)
            except (http.client.HTTPException, OSError) as error:
                self.visit.lost_requests.append(repr(error))
        return page

    def _must_open(self, address: str) -> Answer:
        page = self.browser.open(address)
        if page.status != 200:
            raise OSError(f"{address.split('/')[1] or 'first'} page: {_reason_in(page)}")
        return page


def _has_no_number(page: Answer) -> bool:
    """Return whether the page of a job names no number of satellites yet. A result always does."""
    return 'data-part="job"' in page.text and "data-number=" not in page.text


def _next_look_s(page: Answer) -> float | None:
    """Return after how many seconds the page loads itself again, or None if nothing on it can change."""
    live = re.search(r'data-live="(\d+)"', page.text)
    return float(live[1]) if live else None


def _reason_in(page: Answer) -> str:
    """Return what the website says against a request, with N for every number, so that equal ones match."""
    said = re.search(r'role="alert">(.*?)</p>', page.text, re.DOTALL) or re.search(
        r"<h1>(.*?)</h1>", page.text
    )
    return f"{page.status}: {re.sub(r'[0-9]+', 'N', html.unescape(said[1] if said else page.text[:100]))}"
