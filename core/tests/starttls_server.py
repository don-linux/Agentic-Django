"""A one-message SMTP server that offers STARTTLS with a certificate it made."""

from __future__ import annotations

import datetime as dt
import socket
import ssl
import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path

HOST = "localhost"


def self_signed_certificate(directory: Path) -> tuple[Path, Path]:
    """Write a certificate for `localhost` and its key; return (cert, key) paths."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOST)])
    now = dt.datetime.now(dt.UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=1))
        .not_valid_after(now + dt.timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(HOST)]), critical=False
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_path = directory / "cert.pem"
    key_path = directory / "key.pem"
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return cert_path, key_path


class _Session:
    """One client connection: the commands of an SMTP dialogue, one method each."""

    def __init__(
        self, conn: socket.socket, context: ssl.SSLContext, received: list[bytes]
    ) -> None:
        self.conn = conn
        self.stream: socket.socket | ssl.SSLSocket = conn
        self.context = context
        self.received = received
        self.in_data = False
        self.done = False

    def send(self, reply: bytes) -> None:
        self.stream.sendall(reply + b"\r\n")

    def command(self, line: bytes) -> None:
        verb = line.upper()
        if verb.startswith(b"EHLO"):
            self.send(b"250-localhost\r\n250 STARTTLS")
        elif verb == b"STARTTLS":
            self.send(b"220 go ahead")
            self.stream = self.context.wrap_socket(self.conn, server_side=True)
        elif verb == b"DATA":
            self.in_data = True
            self.send(b"354 end with .")
        elif verb == b"QUIT":
            self.send(b"221 bye")
            self.done = True
        else:
            self.send(b"250 ok")

    def line(self, line: bytes) -> None:
        if not self.in_data:
            self.command(line)
        elif line == b".":
            self.in_data = False
            self.send(b"250 queued")
        else:
            self.received.append(line)

    def run(self) -> None:
        self.conn.settimeout(2)
        try:
            self.send(b"220 localhost ESMTP")
            buffer = b""
            while not self.done:
                chunk = self.stream.recv(4096)
                if not chunk:
                    return
                buffer += chunk
                while b"\r\n" in buffer and not self.done:
                    line, buffer = buffer.split(b"\r\n", 1)
                    self.line(line)
        # SSLError subclasses OSError, so listing it beside OSError never matches.
        except OSError:
            return
        finally:
            self.stream.close()


@contextmanager
def starttls_smtp_server(cert: Path, key: Path) -> Generator[tuple[int, list[bytes]]]:
    """
    Serve SMTP on a free port, upgrading to TLS with `cert`.

    Yields the port and the message lines received after the upgrade.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(4)
    listener.settimeout(0.1)
    received: list[bytes] = []
    stop = threading.Event()

    def serve() -> None:
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
            except TimeoutError:
                continue
            _Session(conn, context, received).run()
        listener.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield listener.getsockname()[1], received
    finally:
        stop.set()
        thread.join(timeout=2)
