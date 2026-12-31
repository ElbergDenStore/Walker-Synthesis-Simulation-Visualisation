"""The server as a process, met by visitors who do not speak HTTP as they should."""

import signal
import socket
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.web.conftest import running_server
from walkersim.web.command import SECONDS_TO_FINISH
from walkersim.web.processes import SECONDS_TO_STOP


@pytest.fixture(scope="module")
def port(tmp_path_factory: pytest.TempPathFactory) -> Iterator[int]:
    with running_server(tmp_path_factory.mktemp("server")) as (port, _):
        yield port


def send_until_refused(port: int, head: str, piece: bytes, max_pieces: int) -> tuple[bytes, int]:
    """Send a request with a long body. Return the first line of the answer and how many pieces it took."""
    num_sent, answer = 0, b""
    with socket.create_connection(("127.0.0.1", port), timeout=20) as connection:
        connection.sendall(f"{head}\r\nHost: 127.0.0.1:{port}\r\n\r\n".encode())
        connection.settimeout(0.05)
        while num_sent < max_pieces:
            try:
                connection.sendall(piece)
                num_sent += 1
                answer = connection.recv(100)
            except TimeoutError:
                continue
            except OSError:  # the server has ended the connection
                break
            break
        connection.settimeout(20)
        try:
            answer = answer or connection.recv(100)
        except OSError:
            pass
    return answer.partition(b"\r\n")[0], num_sent


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_an_endless_body_is_cut_off_at_the_first_piece(port: int, method: str) -> None:
    head = f"{method} /two-views HTTP/1.1\r\nContent-Length: 5\r\nTransfer-Encoding: chunked"
    piece = b"10000\r\n" + b"x" * 0x10000 + b"\r\n"
    answer, num_sent = send_until_refused(port, head, piece, max_pieces=50)
    assert answer == b"HTTP/1.1 411 Length Required"
    assert num_sent < 10  # what fits into the buffers of the system, and no more


def test_a_visitor_cannot_say_that_they_come_through_a_proxy(port: int) -> None:
    """`X-Forwarded-Proto` marks the cookie for HTTPS. By default not even this machine is believed."""
    body = b"use=answers&places=Denmark"
    with socket.create_connection(("127.0.0.1", port), timeout=20) as connection:
        connection.sendall(
            b"POST /searches HTTP/1.1\r\nHost: x\r\nConnection: close\r\nX-Forwarded-Proto: https\r\n"
            b"X-Forwarded-For: 192.0.2.1\r\nContent-Length: %d\r\n\r\n%b" % (len(body), body)
        )
        answer = connection.recv(10_000)
    assert b"set-cookie: visitor=" in answer and b"Secure" not in answer


def test_a_half_sent_request_does_not_keep_the_server_from_stopping(tmp_path: Path) -> None:
    with running_server(tmp_path) as (port, server):
        with socket.create_connection(("127.0.0.1", port)) as slow:
            slow.sendall(b"POST /two-views HTTP/1.1\r\nHost: x\r\nContent-Length: 500\r\n\r\nab")
            time.sleep(0.5)
            server.send_signal(signal.SIGTERM)
            server.wait(SECONDS_TO_FINISH + SECONDS_TO_STOP + 20)
