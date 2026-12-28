"""Real local IPC, no Bluetooth or external network."""
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from threading import Lock
from unittest.mock import patch, Mock
from ditoo_mic.daemon.rpc import rpc
from ditoo_mic.daemon.ipc import connection, endpoint, run_queued, signature, token


class IPCTests(unittest.TestCase):
    def test_authenticated_daemon(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"DITOO_HOME": directory}):
            os.environ.pop("DITOO_SERVER_PORT", None)
            if os.name == "nt":
                os.environ["DITOO_SERVER_PORT"] = "0"  # let the actual daemon choose a free port
            log_path = Path(directory) / "daemon.log"
            with log_path.open("wb") as logs:
                child = subprocess.Popen([sys.executable, "-m", "ditoo_mic", "--serve-internal"],
                                         stdout=logs, stderr=logs)
                try:
                    deadline = time.monotonic() + 15
                    while True:
                        output = log_path.read_text(encoding="utf-8", errors="replace")
                        if "READY " in output:
                            break
                        if time.monotonic() >= deadline or child.poll() is not None:
                            self.fail(f"daemon startup failed (exit={child.poll()}):\n{output}")
                        time.sleep(.05)
                    if os.name == "nt":
                        match = re.search(r"READY \('127\.0\.0\.1', (\d+)\)", output)
                        self.assertIsNotNone(match, output)
                        os.environ["DITOO_SERVER_PORT"] = match.group(1)
                    self.assertEqual(rpc("ping", rpc_timeout=5)["version"], 2)
                    conn = connection(endpoint(), 2)
                    try:
                        conn.request("POST", "/rpc", b'{"op":"ping"}')
                        response = conn.getresponse()
                        self.assertEqual(response.status, 403)
                        response.read()
                    finally:
                        conn.close()

                    # A signed request from one challenge must not work on a new connection.
                    nonce = secrets.token_hex(32)
                    conn = connection(endpoint(), 2)
                    try:
                        conn.request("GET", "/challenge", headers={"X-Ditoo-Nonce":nonce})
                        challenge=json.loads(conn.getresponse().read())
                        body=json.dumps({"op":"ping","deadline":time.monotonic()+5}).encode()
                        proof=signature(token(),"request",nonce,challenge["nonce"],body)
                        conn.request("POST","/rpc",body,{"X-Ditoo-Proof":proof})
                        self.assertEqual(conn.getresponse().status,200)
                    finally:
                        conn.close()
                    conn=connection(endpoint(),2)
                    try:
                        conn.request("POST","/rpc",body,{"X-Ditoo-Proof":proof})
                        response=conn.getresponse()
                        self.assertEqual(response.status,403)
                        response.read()
                    finally:
                        conn.close()

                    # A correctly authenticated but expired destructive request
                    # must fail and leave the daemon alive.
                    conn=connection(endpoint(),2)
                    try:
                        nonce=secrets.token_hex(32)
                        conn.request("GET","/challenge",headers={"X-Ditoo-Nonce":nonce})
                        challenge=json.loads(conn.getresponse().read())
                        body=json.dumps({"op":"shutdown","deadline":time.monotonic()-1}).encode()
                        proof=signature(token(),"request",nonce,challenge["nonce"],body)
                        conn.request("POST","/rpc",body,{"X-Ditoo-Proof":proof})
                        response=conn.getresponse()
                        raw=response.read()
                        self.assertEqual(response.getheader("X-Ditoo-Proof"),
                            signature(token(),"response",nonce,challenge["nonce"],raw))
                        self.assertEqual(json.loads(raw)["type"],"TimeoutError")
                    finally:
                        conn.close()
                    self.assertEqual(rpc("ping")["status"],"running")
                    self.assertEqual(rpc("shutdown")["status"], "stopped")
                    self.assertEqual(child.wait(timeout=5), 0)
                except Exception as exc:
                    self.fail(f"{exc}\ndaemon exit={child.poll()}; logs:\n{log_path.read_text(encoding='utf-8', errors='replace')}")
                finally:
                    if child.poll() is None:
                        child.terminate()
                        try:
                            child.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            child.kill()
                            child.wait(timeout=5)

    def test_fake_server_never_receives_command_or_key(self):
        conn=Mock()
        reply=Mock(status=200)
        reply.read.return_value=b'{"nonce":"'+b'0'*64+b'","proof":"fake"}'
        conn.getresponse.return_value=reply
        with patch("ditoo_mic.daemon.rpc.connection",return_value=conn), patch(
            "ditoo_mic.daemon.rpc.endpoint"), patch("ditoo_mic.daemon.rpc.token",return_value="a"*64):
            with self.assertRaisesRegex(OSError,"authentication failed"):
                rpc("send",frame="01030074000002")
        self.assertEqual(conn.request.call_count,1)
        self.assertEqual(conn.request.call_args.args,("GET","/challenge"))
        self.assertNotIn("a"*64,str(conn.request.call_args))

    def test_expired_queued_operation_never_runs(self):
        lock=Lock()
        operation=Mock()
        with lock:
            with self.assertRaises(TimeoutError):
                run_queued(lock,time.monotonic()+.02,operation)
        operation.assert_not_called()
        with self.assertRaises(TimeoutError):
            run_queued(lock,time.monotonic()-1,operation)
        operation.assert_not_called()
        run_queued(lock,time.monotonic()+1,operation)
        operation.assert_called_once()
