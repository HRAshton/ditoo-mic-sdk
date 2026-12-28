"""Canonical packages and public entry points."""
import importlib
import importlib.util
import unittest
from ditoo_mic import Client, RemoteClient, PixelFrame
from ditoo_mic.features.display import PixelFrame as DomainPixelFrame
from ditoo_mic.daemon.client import RemoteClient as DaemonClient
from ditoo_mic.features.display.slots import upload_slot
from ditoo_mic.protocol.session import ProtocolSession
from inspect import signature


class PackageLayoutTests(unittest.TestCase):
    def test_no_obsolete_flat_modules(self):
        for name in ("slots","display","alarms","assets","settings","led","devices",
                     "discovery","ipc","server","radio"):
            with self.subTest(name=name):
                self.assertIsNone(importlib.util.find_spec("ditoo_mic."+name))

    def test_public_facade(self):
        self.assertIs(PixelFrame, DomainPixelFrame)
        self.assertIs(RemoteClient, DaemonClient)
        self.assertTrue(callable(Client.save_animation))
        self.assertTrue(callable(Client.save_encoded_animation))

    def test_slot_engine_takes_protocol_session(self):
        self.assertIs(signature(upload_slot).parameters["session"].annotation, ProtocolSession)
