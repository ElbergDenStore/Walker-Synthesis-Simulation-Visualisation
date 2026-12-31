"""What a visitor does: choose, ask, wait on the page of the job as static/refresh.js does, look at the result."""

import html
import http.client
import json
import random
import re
import threading
import time
from dataclasses import dataclass, field

from tools.load_testing.browser import Answer, Browser
from tools.load_testing.searches import random_answers

SECONDS_TO_CHOOSE = (5.0, 20.0)
"""Between opening the first page and pressing the button."""


@dataclass
class Visit:
    """What one visitor met with."""

    ending: str = "error"
    """`answered`, `refused`, `failed` (the job ended without a result), `unfinished` (the test ended first) or
    `error`."""
    reason: str = ""
    """Of a refusal, a failure or an error, in the words of the website."""
    wait_s: float | None = None
    """From pressing the button until the result and its pictures were on the screen. Of an unfinished visit,
    the wait until the test ended."""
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
        if page.address == "/queue":  # two searches were asked for: open one of them
            page = self._must_open(re.search(r'href="(/jobs/[^"/]+)"', page.text)[1])
        self.visit.job = page.address
        is_over = self._wait_on(page)
        self.visit.wait_s = time.monotonic() - pressed_at
        self.visit.ending = "unfinished"
        if is_over:
            # A visitor sees this on the page. The words of the page may change; these do not.
            job = json.loads(self.browser.get(f"/api{page.address}").text)
            self.visit.ending = {"done": "answered"}.get(job["state"], "failed")
            self.visit.reason = job["message"]

    def _wait_on(self, page: Answer) -> bool:
        """Load the page of a job again as often as it says, until it has no more to wait for (refresh.js).
        Return False if the test ends first."""
        while (seconds := _next_look_s(page)) is not None:
            if time.monotonic() + seconds > self.leave_at:
                return False
            time.sleep(seconds)
            try:
                now = self.browser.get(page.address)
            except (http.client.HTTPException, OSError) as error:
                self.visit.lost_requests.append(repr(error))
                continue
            if now.status == 200:
                page = now
        self._must_open(page.address)  # the result, with its pictures
        return True

    def _must_open(self, address: str) -> Answer:
        page = self.browser.open(address)
        if page.status != 200:
            raise OSError(f"{address.split('/')[1] or 'first'} page: {_reason_in(page)}")
        return page


def _next_look_s(page: Answer) -> float | None:
    """Return after how many seconds the page loads itself again, or None if nothing on it can change."""
    live = re.search(r'data-live="(\d+)"', page.text)
    return float(live[1]) if live else None


def _reason_in(page: Answer) -> str:
    """Return what the website says against a request, with N for every number, so that equal ones count together."""
    said = re.search(r'role="alert">(.*?)</p>', page.text, re.DOTALL) or re.search(
        r"<h1>(.*?)</h1>", page.text
    )
    return f"{page.status}: {re.sub(r'[0-9]+', 'N', html.unescape(said[1] if said else page.text[:100]))}"
