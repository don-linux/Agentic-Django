"""A TCP server that accepts connections and never answers, like a hung service."""

from __future__ import annotations

import socket
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Generator

# A client without a socket timeout would wait forever: the server hangs up after
# this many seconds instead, so the test fails rather than hangs. Far above any
# timeout under test, so a slow or busy machine does not reach it.
HANG_UP_SECONDS = 10.0


class HungServer:
    """
    A listening port that never answers, and a count of what it saw.

    `connections` is the number of connections accepted: one per attempt of the
    client. `hung_up_on` is the number the server closed at HANG_UP_SECONDS
    because the client never gave up; the client closed every other one.
    Read both after the `with` block, once every connection has ended.
    """

    def __init__(self) -> None:
        self._sock = socket.socket()
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(8)
        self.port: int = self._sock.getsockname()[1]
        self.connections = 0
        self.hung_up_on = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._holders: list[threading.Thread] = []
        self._acceptor = threading.Thread(target=self._accept, daemon=True)

    def start(self) -> None:
        self._acceptor.start()

    def stop(self) -> None:
        self._stop.set()
        self._acceptor.join(timeout=2)
        for holder in self._holders:
            holder.join(timeout=HANG_UP_SECONDS + 1)

    def _accept(self) -> None:
        self._sock.settimeout(0.1)
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except TimeoutError:
                continue
            with self._lock:
                self.connections += 1
            holder = threading.Thread(target=self._hold, args=(conn,), daemon=True)
            holder.start()
            self._holders.append(holder)
        self._sock.close()

    def _hold(self, conn: socket.socket) -> None:
        # Read whatever the client sends until it closes; never answer.
        conn.settimeout(HANG_UP_SECONDS)
        try:
            while conn.recv(4096):
                pass
        except TimeoutError:
            with self._lock:
                self.hung_up_on += 1
        except OSError:
            # A reset is the client giving up too.
            pass
        finally:
            conn.close()


@contextmanager
def hanging_tcp_server() -> Generator[HungServer]:
    server = HungServer()
    server.start()
    try:
        yield server
    finally:
        server.stop()
