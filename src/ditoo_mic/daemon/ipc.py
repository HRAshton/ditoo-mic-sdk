"""Private local endpoint, mutual HMAC authentication and queue deadlines."""
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import hmac
import math
import os
import re
import secrets
import socket
import socketserver
import stat
from time import monotonic, sleep
from ..device.paths import private_home

MAX_BODY = 2_000_000
MAX_RPC_SECONDS = 650
HOST = "127.0.0.1"


def checked_home():
    path = private_home()
    if os.name != "nt":
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise OSError("DITOO_HOME must be a private directory owned by the current user (0700)")
    return path


def token():
    # New key: do not reuse a bearer token that may have been exposed by v1.
    path = checked_home() / "server.key-v2"
    flags = getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | flags, 0o600)
    except FileExistsError:
        for _ in range(20):
            with os.fdopen(os.open(path, os.O_RDONLY | flags), "r", encoding="ascii") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or (os.name != "nt" and (
                        info.st_uid != os.getuid() or info.st_mode & 0o077)):
                    raise OSError("server key must be a private regular file")
                value = stream.read(65).strip()
            if re.fullmatch(r"[0-9a-f]{64}", value):
                return value
            sleep(.05)
        raise OSError("invalid server key file")
    value = secrets.token_hex(32)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(value)
    return value


def endpoint(*, for_server=False):
    override = os.getenv("DITOO_SERVER_PORT")
    if os.name != "nt" and override is None:
        path = checked_home() / "server.sock"
        return str(path)
    value = int(override if override is not None else "47653")
    if not (1024 <= value <= 65535 or for_server and value == 0):
        raise ValueError("invalid DITOO_SERVER_PORT")
    return (HOST, value)


class UnixHTTPConnection(HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(self.path)
        except BaseException:
            sock.close()
            raise
        self.sock = sock


def connection(address, timeout):
    if isinstance(address, str):
        return UnixHTTPConnection(address, timeout)
    return HTTPConnection(*address, timeout=timeout)


@contextmanager
def serve_endpoint(address, handler):
    if not isinstance(address, str):
        class LocalTCPServer(ThreadingHTTPServer):
            allow_reuse_address = os.name != "nt"
            allow_reuse_port = False

            def server_bind(self):
                if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                super().server_bind()

        with LocalTCPServer(address, handler) as server:
            yield server
        return
    import fcntl
    # Only the process holding this lock can remove a stale socket or bind.
    # The directory is private; a crash releases the OS lock.
    with open(checked_home() / "server.lock", "a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if os.path.lexists(address):
            if not stat.S_ISSOCK(os.lstat(address).st_mode):
                raise OSError("refusing to replace non-socket IPC path")
            os.unlink(address)

        class LocalServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
            daemon_threads = True

        try:
            with LocalServer(address, handler) as server:
                os.chmod(address, 0o600)
                yield server
        finally:
            if os.path.lexists(address) and stat.S_ISSOCK(os.lstat(address).st_mode):
                os.unlink(address)


def signature(secret, purpose, client_nonce, server_nonce, body=b""):
    # Distinct domains prevent a request MAC being used as a server proof.
    prefix = f"ditoo-ipc-v2:{purpose}:{client_nonce}:{server_nonce}:".encode("ascii")
    return hmac.digest(bytes.fromhex(secret), prefix + body, "sha256").hex()


def read_body(response, limit):
    data = response.read(limit + 1)
    if len(data) > limit:
        raise OSError("server response too large")
    return data


def check_deadline(deadline):
    # Python 3.11+ monotonic clock is shared across processes on our OSes.
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("invalid RPC deadline")
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("RPC deadline expired before dispatch")
    if remaining > MAX_RPC_SECONDS + 1:
        raise ValueError("RPC deadline exceeds maximum")
    return remaining


def run_queued(lock, deadline, operation):
    if not lock.acquire(timeout=check_deadline(deadline)):
        raise TimeoutError("RPC deadline expired in queue; no dispatch")
    try:
        check_deadline(deadline)
        return operation()
    finally:
        lock.release()
