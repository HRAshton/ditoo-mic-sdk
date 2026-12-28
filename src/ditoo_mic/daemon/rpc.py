"""Authenticated RPC client and daemon startup."""
import hmac
import math
import json
import os
import secrets
import subprocess
import sys
from time import monotonic, sleep
from ..protocol import ProtocolError
from .ipc import token, endpoint, connection, signature, read_body, check_deadline, MAX_BODY, MAX_RPC_SECONDS

class ServerUnavailable(OSError):
    pass


def rpc(op, *, connect_timeout=1, rpc_timeout=650, **payload):
    if not math.isfinite(rpc_timeout) or not 0 < rpc_timeout <= MAX_RPC_SECONDS:
        raise ValueError("invalid RPC timeout")
    deadline = monotonic() + rpc_timeout
    conn = connection(endpoint(), min(connect_timeout, rpc_timeout))
    try:
        try:
            conn.connect()
        except OSError as exc:
            raise ServerUnavailable("local ditoo server not reachable") from exc

        def set_remaining():
            conn.sock.settimeout(check_deadline(deadline))

        # Authenticate the endpoint before sending even a signed command.
        secret = token()
        client_nonce = secrets.token_hex(32)
        set_remaining()
        conn.request("GET", "/challenge", headers={"X-Ditoo-Nonce": client_nonce})
        response = conn.getresponse()
        try:
            challenge = json.loads(read_body(response, 1024))
        except (ValueError, UnicodeError) as exc:
            raise OSError("invalid local server challenge") from exc
        if not isinstance(challenge, dict):
            raise OSError("invalid local server challenge")
        server_nonce = challenge.get("nonce", "")
        if (response.status != 200 or not isinstance(server_nonce, str)
                or len(server_nonce) != 64 or any(c not in "0123456789abcdef" for c in server_nonce)
                or not isinstance(challenge.get("proof"), str)
                or len(challenge["proof"]) != 64
                or any(c not in "0123456789abcdef" for c in challenge["proof"])
                or not hmac.compare_digest(
                    challenge["proof"],
                    signature(secret, "server", client_nonce, server_nonce))):
            raise OSError("local server authentication failed; stop old or conflicting daemon")
        if conn.sock is None:
            raise OSError("authentication connection closed")

        body = json.dumps({"op": op, **payload, "deadline": deadline},
                          allow_nan=False).encode()
        if len(body) > MAX_BODY:
            raise ValueError("request exceeds local server limit")
        set_remaining()
        conn.request("POST", "/rpc", body,
                     {"X-Ditoo-Proof": signature(secret, "request", client_nonce, server_nonce, body),
                      "Content-Type": "application/json"})
        set_remaining()
        response = conn.getresponse()
        raw = read_body(response, MAX_BODY)
        if not hmac.compare_digest(response.getheader("X-Ditoo-Proof", ""),
                                   signature(secret, "response", client_nonce, server_nonce, raw)):
            raise OSError("local server response authentication failed")
        result = json.loads(raw)
        if not result.get("ok"):
            error = result.get("error", "server error")
            kind = result.get("type")
            if kind == "ProtocolError":
                raise ProtocolError(error)
            if kind == "ValueError":
                raise ValueError(error)
            if kind == "TimeoutError":
                raise TimeoutError(error)
            raise OSError(error)
        return result["result"]
    finally:
        conn.close()


def ensure_server():
    try:
        return rpc("ping", rpc_timeout=2)
    except ServerUnavailable:
        pass
    token()
    argv = [sys.executable]
    if not getattr(sys, "frozen", False):
        argv += ["-m", "ditoo_mic"]
    argv += ["--serve-internal"]
    kwargs = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
              "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    if getattr(sys, "frozen", False):
        kwargs["env"] = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    child = subprocess.Popen(argv, **kwargs)
    deadline = monotonic() + 8
    while monotonic() < deadline:
        try:
            return rpc("ping", rpc_timeout=2)
        except ServerUnavailable:
            if child.poll() is not None:
                # Another simultaneous starter may have won the bind.
                sleep(.2)
            else:
                sleep(.1)
    raise OSError("server failed to start; check port and DITOO_HOME")
