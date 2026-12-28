"""Authenticated localhost-only ADB-style session manager.

JSON over loopback HTTP; no pickle, remote binding or shell commands.
One daemon serializes all device requests. No write retries.
"""
from collections import deque
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
from threading import RLock, Thread
from time import monotonic, sleep
from .client import Client
from .devices import Device, Registry, private_home
from .protocol import Frame, ProtocolError, decode
from .radio import Radio

MAX_BODY = 2_000_000
HOST = "127.0.0.1"


def port():
    value = int(os.getenv("DITOO_SERVER_PORT", "47653"))
    if not 1024 <= value <= 65535:
        raise ValueError("invalid DITOO_SERVER_PORT")
    return value


def token():
    path = private_home() / "server.token"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        for _ in range(20):
            value = path.read_text(encoding="ascii").strip()
            if re.fullmatch(r"[0-9a-f]{64}", value):
                return value
            sleep(.05)
        raise OSError("invalid server token file")
    value = secrets.token_hex(32)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        stream.write(value)
    return value


class ServerUnavailable(OSError):
    pass


def rpc(op, *, connect_timeout=1, rpc_timeout=650, **payload):
    conn = HTTPConnection(HOST, port(), timeout=connect_timeout)
    try:
        try:
            conn.connect()
        except OSError as exc:
            raise ServerUnavailable("local ditoo server not reachable") from exc
        conn.sock.settimeout(rpc_timeout)
        body = json.dumps({"op": op, **payload}).encode()
        if len(body) > MAX_BODY:
            raise ValueError("request exceeds local server limit")
        conn.request("POST", "/rpc", body, {"Authorization": "Bearer " + token(),
                     "Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read(MAX_BODY + 1)
        if len(raw) > MAX_BODY:
            raise OSError("server response too large")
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
        self.dirty = set()
        self.events = deque(maxlen=200)
        self.radio = Radio()

    def event(self, action, device=None, **details):
        self.events.append({"time": datetime.now(timezone.utc).isoformat(),
                            "action": action, "device": device, **details})

    def close(self, device):
        entry = self.sessions.pop(device, None)
        self.dirty.discard(device)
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
                    self.dirty.discard(d.id)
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
            if d.id in self.dirty:
                # Barrier for prior writes before any next device operation.
                client.get_display_status()
                self.dirty.discard(d.id)
            if op == "slot-upload":
                result = client.save_encoded_animation(bytes.fromhex(p["encoded"]),p["slot"],
                            allow_experimental=p.get("allow_experimental") is True)
                self.dirty.add(d.id)
                self.event("slot-upload",d.id,chunks=result["chunks"])
                return result
            if op == "asset-upload":
                result = client.send_assets([decode(bytes.fromhex(h)) for h in p["packets"]],
                            allow_experimental=p.get("allow_experimental") is True)
                self.dirty.add(d.id)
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
                self.dirty.add(d.id)
                self.event("display", d.id, packets=len(packets))
                return {"status": "sent"}
            frame = decode(bytes.fromhex(p["frame"]))
            if op == "request":
                data = client.request(frame)
                self.event("query", d.id, opcode=frame.opcode)
                return {"hex": data.hex()}
            client.send(frame)
            self.dirty.add(d.id)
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

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *args):
            pass

        def do_POST(self):
            status = 200
            try:
                if self.path != "/rpc" or not hmac.compare_digest(
                        self.headers.get("Authorization", ""), "Bearer " + secret):
                    status = 403
                    raise ValueError("server authentication failed")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= MAX_BODY:
                    raise ValueError("invalid request size")
                payload = json.loads(self.rfile.read(size))
                if payload["op"] == "ping":
                    result = {"status": "running", "version": 1}
                else:
                    with lock:
                        if payload["op"] == "shutdown":
                            manager.close_all()
                            result = {"status": "stopped"}
                            Thread(target=self.server.shutdown, daemon=True).start()
                        else:
                            result = manager.dispatch(payload)
                output = {"ok": True, "result": result}
            except (ValueError, OSError, KeyError, TypeError) as exc:
                output = {"ok": False, "type": type(exc).__name__, "error": str(exc)}
            data = json.dumps(output).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except OSError:
                pass

    class LocalServer(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = os.name != "nt"

    with LocalServer((HOST, port()), Handler) as server:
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
