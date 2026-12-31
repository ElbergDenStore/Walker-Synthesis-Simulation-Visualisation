"""The website behind the proxy of docs/server.md: nginx with the configuration that comes with the package.

Only the ports, the time limits and the folders for temporary files differ from data/nginx.conf. Skipped where
nginx is not installed.
"""

import http.client
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.web.conftest import free_port, is_listening, running_server, wait_until
from walkersim.web import settings as web_settings

CONFIGURATION = Path(web_settings.__file__).parent / "data/nginx.conf"
NGINX = shutil.which("nginx") or shutil.which("nginx", path="/usr/sbin")
SECONDS_FOR_SLOW_VISITORS = 1
AROUND = """
daemon off;
user root;  # counts only if root runs the tests: the folder is theirs
pid {folder}/nginx.pid;
error_log {folder}/error.log;
events {{ worker_connections 512; }}
http {{
    access_log off;
    client_body_temp_path {folder}/body;
    proxy_temp_path {folder}/proxy;
    fastcgi_temp_path {folder}/unused1;
    uwsgi_temp_path {folder}/unused2;
    scgi_temp_path {folder}/unused3;
    include {folder}/walkersim.conf;
}}
"""
QUESTION = "changed=answers&place=Denmark"
FORM = {"Content-Type": "application/x-www-form-urlencoded"}

pytestmark = pytest.mark.skipif(NGINX is None, reason="nginx is not installed")


@pytest.fixture
def proxy(tmp_path: Path) -> Iterator[int]:
    """Start the public website and nginx in front of it. Return the port of nginx."""
    own = tmp_path / "settings.toml"
    own.write_text('proxy_address = "127.0.0.1"\n', encoding="utf-8")
    with running_server(tmp_path / "data", "--public", "--settings", str(own)) as (website_port, _):
        port, text = free_port(), CONFIGURATION.read_text(encoding="utf-8")
        for old, new in {
            "listen 80;": f"listen 127.0.0.1:{port};",
            "http://127.0.0.1:8000;": f"http://127.0.0.1:{website_port};",
            "client_header_timeout 10s;": f"client_header_timeout {SECONDS_FOR_SLOW_VISITORS}s;",
            "client_body_timeout 10s;": f"client_body_timeout {SECONDS_FOR_SLOW_VISITORS}s;",
        }.items():
            assert old in text
            text = text.replace(old, new)
        (tmp_path / "walkersim.conf").write_text(text, encoding="utf-8")
        (tmp_path / "nginx.conf").write_text(AROUND.format(folder=tmp_path), encoding="utf-8")
        nginx = subprocess.Popen([NGINX, "-c", str(tmp_path / "nginx.conf")], stderr=subprocess.DEVNULL)
        try:
            wait_until(lambda: is_listening(port))
            yield port
        finally:
            nginx.terminate()
            nginx.wait(10)


def ask(port: int, method: str, address: str, body: str = "", **headers: str) -> tuple[int, str, str]:
    """Return the status, the text and the cookie of an answer. Every call is a visitor without a cookie."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    named = {name.replace("_", "-"): value for name, value in headers.items()}
    connection.request(method, address, body, FORM | named)
    answer = connection.getresponse()
    return answer.status, answer.read().decode("utf-8", "replace"), answer.getheader("set-cookie") or ""


def test_the_website_works_behind_the_proxy(proxy: int) -> None:
    assert "How many satellites" in ask(proxy, "GET", "/")[1]
    here = f"http://127.0.0.1:{proxy}"
    status, _, cookie = ask(proxy, "POST", "/searches", "use=answers&place=Denmark", Origin=here)
    assert (status, cookie.startswith("visitor=")) == (303, True)
    status, _, _ = ask(proxy, "POST", "/searches", "use=answers", Origin="http://elsewhere.example")
    assert status == 403


def test_the_proxy_limits_how_often_somebody_asks(proxy: int) -> None:
    statuses = [ask(proxy, "POST", "/two-views", QUESTION)[0] for _ in range(30)]
    assert statuses[:16] == [200] * 16  # one, and a burst of 15
    assert 429 in statuses[16:]
    assert ask(proxy, "GET", "/robots.txt")[0] == 200  # who only looks is not affected


def test_the_proxy_limits_the_size_of_a_request(proxy: int) -> None:
    assert ask(proxy, "POST", "/two-views", "x" * 80_001)[0] == 413
    with socket.create_connection(("127.0.0.1", proxy), timeout=20) as connection:
        connection.sendall(b"POST /two-views HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n")
        try:
            for _ in range(10):
                connection.sendall(b"10000\r\n" + b"x" * 0x10000 + b"\r\n")
        except OSError:  # it has hung up
            pass
        try:
            answer = connection.recv(100)
        except ConnectionResetError:
            answer = b" 413 "
    assert b" 413 " in answer


def test_slow_visitors_do_not_reach_the_website(proxy: int) -> None:
    """More half-sent requests than the website takes connections, in reality from many networks."""
    halves = [
        b"GET / HTTP/1.1\r\nHost: x\r\n",
        b"POST /two-views HTTP/1.1\r\nHost: x\r\nContent-Length: 9\r\n\r\nab",
    ]
    slow = [socket.create_connection(("127.0.0.1", proxy)) for _ in range(230)]
    try:
        for number, connection in enumerate(slow):
            connection.sendall(halves[number % 10 == 0])
        assert ask(proxy, "GET", "/robots.txt")[0] == 200
        time.sleep(SECONDS_FOR_SLOW_VISITORS + 1)
        for connection in slow:
            connection.settimeout(5)
            while connection.recv(1000):  # nginx says why, if anything, and hangs up
                pass
    finally:
        for connection in slow:
            connection.close()


def test_a_visitor_cannot_choose_an_address_through_the_proxy(proxy: int) -> None:
    """The public limit is 10 jobs waiting per address. While this runs, a few of them can start and make room;
    if every request had an address of its own, none would be refused."""
    statuses = []
    for number in range(16):
        search = f"use=answers&place=&south_deg=10&north_deg={20 + number}"
        statuses.append(ask(proxy, "POST", "/searches", search, X_Forwarded_For=f"192.0.2.{number}")[0])
    assert statuses[:10] == [303] * 10
    assert 429 in statuses[10:]
