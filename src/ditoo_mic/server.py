"""Authenticated localhost-only ADB-style session manager.

JSON over private Unix sockets or loopback HTTP; no pickle or remote binding.
One daemon serializes all device requests. No write retries.
"""
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from .ipc import (token, endpoint, connection, signature, read_body, serve_endpoint,
                  check_deadline, run_queued, MAX_BODY, MAX_RPC_SECONDS)
import hmac
import math
import json
import os
import secrets
import subprocess
import sys
from threading import RLock, Thread
from time import monotonic, sleep
from .client import Client
from .devices import Device, Registry
from .protocol import Frame, ProtocolError, decode
from .radio import Radio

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


class Manager:
    def __init__(self, registry=None, factory=Client):
        self.registry = registry or Registry()
        self.factory = factory
        self.sessions = {}
        self.events = deque(maxlen=200)
        self.radio = Radio()

    def event(self, action, device=None, **details):
        self.events.append({"time": datetime.now(timezone.utc).isoformat(),
                            "action": action, "device": device, **details})

    def close(self, device):
        entry = self.sessions.pop(device, None)
        if entry:
            try:
                entry[1].__exit__(None, None, None)
            finally:
                self.event("disconnect", device)

    def close_all(self):
        for key in list(self.sessions):
            try:
                self.close(key)
            except OSError:
                pass
        self.radio.stop()

    def select(self, p):
        return self.registry.resolve(p.get("selector"), p.get("model"), p.get("channel"))

    def session(self, d, timeout):
        if not 0 < timeout <= 300:
            raise ValueError("invalid timeout")
        entry = self.sessions.get(d.id)
        if entry and (entry[0] != d or entry[2] != timeout):
            self.close(d.id)
            entry = None
        if entry:
            return entry[1]
        client = self.factory(d.transport(timeout), model=d.model, timeout=timeout)
        client.__enter__()
        try:
            client.get_display_status()  # prove firmware responds, not just OS link
        except BaseException:
            client.__exit__(None, None, None)
            raise
        self.sessions[d.id] = (d, client, timeout)
        self.event("connect", d.id)
        return client

    def dispatch(self, p):
        op = p["op"]
        deadline = p.get("deadline")
        if deadline is not None:
            check_deadline(deadline)
        if op == "ping":
            return {"status": "running", "version": 1}
        if op == "logs":
            return list(self.events)
        if op == "devices":
            candidates, aliases = self.registry.candidates()
            candidates.update({k: e[0] for k, e in self.sessions.items()})
            return [{**d.to_dict(), "aliases": [a for a, k in aliases.items() if k == d.id],
                     "state": "connected" if d.id in self.sessions else "offline"}
                    for d in candidates.values()]
        if op == "radio-play":
            return self.radio.play(p["url"])
        if op == "radio-stop":
            return self.radio.stop()
        if op == "radio-status":
            return self.radio.status()
        # Resolved target passed by RemoteClient; selection is stable for a command.
        d = Device(**p["target"]) if "target" in p else self.select(p)
        timeout = float(p.get("timeout", 5))
        if op in ("disconnect", "forget", "reconnect"):
            self.close(d.id)
            if op == "forget":
                self.registry.forget(d)
            if op != "reconnect":
                return {"device": d.id, "status": op}
        if op == "alias":
            self.registry.alias(p["alias"], d)
            return {"device": d.id, "alias": p["alias"]}
        if op == "state":
            return {"device": d.id, "state": "connected" if d.id in self.sessions else "offline"}
        if op in ("open", "connect", "reconnect", "probe"):
            try:
                client = self.session(d, timeout)
                if op == "probe":
                    client.get_display_status()
                if op == "connect":
                    self.registry.save(d)
                return {"device": d.to_dict(), "state": "connected"}
            except (OSError, ValueError):
                self.close(d.id)
                raise
        if op not in ("request", "send", "display", "sd-list", "slot-upload", "asset-upload", "celebration-list"):
            raise ValueError("unknown server operation")
        try:
            client = self.session(d, timeout)
            if deadline is not None:
                check_deadline(deadline)
            if op == "slot-upload":
                result = client.save_encoded_animation(bytes.fromhex(p["encoded"]),p["slot"],
                            allow_experimental=p.get("allow_experimental") is True)
                self.event("slot-upload",d.id,chunks=result["chunks"])
                return result
            if op == "asset-upload":
                result = client.send_assets([decode(bytes.fromhex(h)) for h in p["packets"]],
                            allow_experimental=p.get("allow_experimental") is True)
                self.event("asset-upload",d.id,packets=len(p["packets"]))
                return result
            if op == "celebration-list":
                return client.list_celebrations()
            if op == "sd-list":
                result = client.list_sd(p.get("start", 0), p.get("limit", 100))
                self.event("sd-list", d.id, count=len(result["tracks"]))
                return result
            if op == "display":
                packets = [decode(bytes.fromhex(h)) for h in p["packets"]]
                if len(packets) > 256:
                    raise ValueError("too many display packets")
                client.show_packets(packets, switch=p.get("switch", True))
                self.event("display", d.id, packets=len(packets))
                return {"status": "sent"}
            frame = decode(bytes.fromhex(p["frame"]))
            if op == "request":
                data = client.request(frame)
                self.event("query", d.id, opcode=frame.opcode)
                return {"hex": data.hex()}
            client.send(frame)
            self.event("send", d.id, opcode=frame.opcode)
            return {"status": "sent"}
        except (OSError, ValueError):
            self.close(d.id)
            self.event("error", d.id)
            raise


def serve():
    secret = token()
    manager = Manager()
    lock = RLock()
    stopping = False

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            super().setup()
            self.connection.settimeout(15)
            self.challenge = None

        def log_message(self, *args):
            pass

        def respond(self, status, output, *, proof=None, close=True):
            data = json.dumps(output, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            if proof:
                self.send_header("X-Ditoo-Proof", proof(data))
            self.send_header("Connection", "close" if close else "keep-alive")
            self.end_headers()
            self.close_connection = close
            try:
                self.wfile.write(data)
            except OSError:
                pass

        def do_GET(self):
            nonce = self.headers.get("X-Ditoo-Nonce", "")
            if (self.path != "/challenge" or len(nonce) != 64
                    or any(c not in "0123456789abcdef" for c in nonce)
                    or self.challenge is not None):
                self.respond(403, {"ok": False, "error": "invalid challenge"})
                return
            server_nonce = secrets.token_hex(32)
            self.challenge = (nonce, server_nonce, monotonic() + 15)
            self.respond(200, {"nonce": server_nonce,
                               "proof": signature(secret, "server", nonce, server_nonce)},
                         close=False)

        def do_POST(self):
            nonlocal stopping
            challenge, self.challenge = self.challenge, None  # single-use, connection-scoped
            if self.path != "/rpc" or challenge is None or monotonic() >= challenge[2]:
                self.respond(403, {"ok": False, "error": "server authentication failed"})
                return
            nonce, server_nonce, _ = challenge
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BODY:
                    raise ValueError("invalid request size")
                raw = self.rfile.read(size)
                if len(raw) != size or not hmac.compare_digest(
                        self.headers.get("X-Ditoo-Proof", ""),
                        signature(secret, "request", nonce, server_nonce, raw)):
                    self.respond(403, {"ok": False, "error": "server authentication failed"})
                    return
            except (ValueError, OSError):
                self.respond(400, {"ok": False, "error": "invalid request"})
                return

            def dispatch():
                nonlocal stopping
                if stopping:
                    raise OSError("server is stopping")
                if payload["op"] == "shutdown":
                    stopping = True
                    manager.close_all()
                    Thread(target=self.server.shutdown, daemon=True).start()
                    return {"status": "stopped"}
                return manager.dispatch(payload)

            try:
                payload = json.loads(raw)
                deadline = payload["deadline"]
                check_deadline(deadline)
                if payload["op"] == "ping":
                    result = {"status": "running", "version": 2}
                else:
                    result = run_queued(lock, deadline, dispatch)
                output = {"ok": True, "result": result}
            except (ValueError, OSError, KeyError, TypeError) as exc:
                output = {"ok": False, "type": type(exc).__name__, "error": str(exc)}
            self.respond(200, output,
                         proof=lambda data: signature(secret, "response", nonce, server_nonce, data))

    with serve_endpoint(endpoint(for_server=True), Handler) as server:
        # Test/foreground readiness signal emitted only after the socket is bound.
        print("READY " + str(server.server_address), flush=True)
        try:
            server.serve_forever()
        finally:
            with lock:
                manager.close_all()


class RemoteClient(Client):
    """SDK facade using a persistent local server. Direct Client remains available."""
    def __init__(self, selector=None, *, model=None, channel=None, timeout=5):
        self.selection = {"selector": selector, "model": model, "channel": channel, "timeout": timeout}
        self.target = None

    def __enter__(self):
        ensure_server()
        self.target = rpc("open", **self.selection)["device"]
        self.model = self.target["model"]
        return self

    def __exit__(self, *exc):
        self.target = None

    def call(self, op, **data):
        if self.target is None:
            raise OSError("remote client not entered")
        return rpc(op, target=self.target, timeout=self.selection["timeout"], **data)

    def send(self, frame):
        self.call("send", frame=frame.encode().hex())

    def request(self, frame):
        return bytes.fromhex(self.call("request", frame=frame.encode().hex())["hex"])

    def show_packets(self, frames, *, switch=True):
        self.call("display", packets=[f.encode().hex() for f in frames], switch=switch)

    def list_sd(self, start=0, limit=100):
        return self.call("sd-list", start=start, limit=limit)


    def save_encoded_animation(self,encoded,slot,*,allow_experimental=False):
        return self.call("slot-upload",encoded=encoded.hex(),slot=slot,
                         allow_experimental=allow_experimental)

    def send_assets(self,frames,*,allow_experimental=False):
        return self.call("asset-upload",packets=[f.encode().hex() for f in frames],
                         allow_experimental=allow_experimental)

    def list_celebrations(self):
        return self.call("celebration-list")
