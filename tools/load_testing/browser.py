"""One visitor's browser, as far as the server notices it: a connection, a cookie, the files that it keeps.

Every visitor connects from an address of their own. On Linux the whole network 127.0.0.0/8 is this machine,
so the eighth visitor comes from 127.1.0.8. The proxy sees as many addresses as there are visitors and applies
its limits to each, as it does on the internet; no limit is switched off and no header is made up. It also
means that the test runs on the machine of the website and nowhere else.
"""

import http.client
import re
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urlencode, urlsplit

SERVER = "127.0.0.1"
SECONDS_TO_ANSWER = 60


@dataclass(frozen=True)
class Answer:
    """What came back for one request."""

    address: str
    """What was asked for, for example "/queue"."""
    status: int
    text: str
    """Empty for a picture."""
    moved_to: str
    """Where a form leads after it was sent; empty otherwise."""
    took_s: float


class Browser:
    """Asks one thing after the other, over a connection that stays open. A real browser opens up to six."""

    def __init__(self, website: str, number: int) -> None:
        """`website` is what stands in the address bar, such as "https://satellites.example.org"."""
        parts = urlsplit(website)
        self._origin, self._name = f"{parts.scheme}://{parts.netloc}", parts.netloc
        self._connection = _connection_to(parts.scheme, parts.hostname, parts.port, _address_of(number))
        self._cookie = ""
        self._kept: dict[str, str] = {}
        """For each file that the browser has, the mark (`ETag`) with which it asks whether it has changed."""
        self._shown: set[str] = set()
        """The files of the page that is open."""
        self.answers: list[Answer] = []
        """Everything that this visitor asked for."""

    def open(self, address: str) -> Answer:
        """Load a page with its style, scripts and pictures."""
        page = self.get(address)
        self._shown.clear()
        self.load_new_files_of(page)
        return page

    def load_new_files_of(self, page: Answer) -> None:
        """Load the style, scripts and pictures of a page, except those that are on the screen already."""
        for file in re.findall(r'<(?:link|script|img)[^>]*? (?:href|src)="(/[^"]+)"', page.text):
            if file not in self._shown:
                self._shown.add(file)
                self.get(file)

    def get(self, address: str) -> Answer:
        """Ask for one address."""
        known = {"If-None-Match": self._kept[address]} if address in self._kept else {}
        return self._ask("GET", address, None, known)

    def send(self, address: str, fields: dict[str, str]) -> Answer:
        """Send a form."""
        headers = {"Content-Type": "application/x-www-form-urlencoded", "Origin": self._origin}
        return self._ask("POST", address, urlencode(fields), headers)

    def close(self) -> None:
        """Close the window."""
        self._connection.close()

    def _ask(self, method: str, address: str, body: str | None, headers: dict[str, str]) -> Answer:
        headers = headers | {"Host": self._name} | ({"Cookie": self._cookie} if self._cookie else {})
        started_at = time.monotonic()
        try:
            self._connection.request(method, address, body, headers)
            answer = self._connection.getresponse()
            content = answer.read()
        except (http.client.HTTPException, OSError):
            self._connection.close()  # the next request opens it again
            raise
        self._cookie = (answer.getheader("set-cookie") or self._cookie).partition(";")[0]
        if mark := answer.getheader("etag"):
            self._kept[address] = mark
        is_text = (answer.getheader("content-type") or "").startswith(("text/", "application/json"))
        text = content.decode("utf-8", "replace") if is_text else ""
        moved_to = answer.getheader("location") or ""
        self.answers.append(Answer(address, answer.status, text, moved_to, time.monotonic() - started_at))
        return self.answers[-1]


def _address_of(number: int) -> str:
    """Return the address from which a visitor comes: 127.1.0.1 for the first."""
    return f"127.1.{number // 250}.{number % 250 + 1}"


def _connection_to(scheme: str, name: str, port: int | None, own_address: str) -> http.client.HTTPConnection:
    """Return a connection to the proxy on this machine, whatever machine the name of the website leads to."""
    where = {"source_address": (own_address, 0), "timeout": SECONDS_TO_ANSWER}
    if scheme == "http":
        return http.client.HTTPConnection(SERVER, port or 80, **where)
    return _SecureConnection(name, port or 443, context=ssl.create_default_context(), **where)


class _SecureConnection(http.client.HTTPSConnection):
    """HTTPS to this machine. The certificate must be that of the website's name."""

    def connect(self) -> None:
        plain = socket.create_connection((SERVER, self.port), self.timeout, self.source_address)
        self.sock = self._context.wrap_socket(plain, server_hostname=self.host)
