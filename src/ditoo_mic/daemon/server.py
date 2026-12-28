"""Authenticated HTTP handler for the local daemon."""
from http.server import BaseHTTPRequestHandler
import hmac
import json
import secrets
from threading import RLock, Thread
from time import monotonic
from .manager import Manager
from .ipc import token, endpoint, signature, serve_endpoint, check_deadline, run_queued, MAX_BODY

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
