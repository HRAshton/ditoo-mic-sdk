"""Real local IPC, no physical Bluetooth or external network."""
import http.client
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from ditoo_mic.server import rpc, ServerUnavailable


class IPCTests(unittest.TestCase):
    def test_authenticated_daemon(self):
        with tempfile.TemporaryDirectory() as directory:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            env = {"DITOO_HOME": directory, "DITOO_SERVER_PORT": str(port)}
            with patch.dict(os.environ, env):
                child = subprocess.Popen([sys.executable, "-m", "ditoo_mic", "--serve-internal"],
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    deadline = time.monotonic() + 15
                    while True:
                        try:
                            self.assertEqual(rpc("ping", rpc_timeout=2)["status"], "running")
                            break
                        except ServerUnavailable:
                            if time.monotonic() >= deadline or child.poll() is not None:
                                self.fail("local test server failed to start")
                            time.sleep(.1)
                    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                    try:
                        conn.request("POST", "/rpc", b'{"op":"ping"}')
                        response = conn.getresponse()
                        self.assertEqual(response.status, 403)
                        response.read()
                    finally:
                        conn.close()
                    self.assertEqual(rpc("shutdown")["status"], "stopped")
                    child.wait(timeout=5)
                finally:
                    if child.poll() is None:
                        child.terminate()
                        child.wait(timeout=5)
