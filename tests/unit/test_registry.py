import unittest
from unittest.mock import Mock
from ditoo_mic import (Client, RemoteClient, DeviceAPI, Frame, CommandSpec,
                       COMMAND_SPECS, DOMAIN_COMMANDS, FEATURES, build_feature, decode)
from ditoo_mic.cli import parser, build
from ditoo_mic.features.basic import decode_status


class ArchitectureTests(unittest.TestCase):
    def test_facade_contract(self):
        self.assertTrue(issubclass(Client, DeviceAPI))
        self.assertTrue(issubclass(RemoteClient, DeviceAPI))
        self.assertFalse(issubclass(RemoteClient, Client))

    def test_all_registry_specs_are_shared(self):
        self.assertEqual(len(FEATURES), 93)
        self.assertEqual(len(COMMAND_SPECS), 109)
        domains = [name for group in DOMAIN_COMMANDS.values() for name in group]
        self.assertEqual(len(domains), len(set(domains)))
        self.assertEqual(set(domains), set(COMMAND_SPECS))
        for name, spec in FEATURES.items():
            with self.subTest(name=name):
                self.assertIs(COMMAND_SPECS[name], spec)
                self.assertIsInstance(spec, CommandSpec)

    def test_every_positional_command_builds(self):
        # Exercise every moved encoder through both CLI and SDK.
        p = parser()
        for name, spec in FEATURES.items():
            values = []
            for arg in spec.args:
                if arg.choices:
                    value = arg.choices[0]
                elif arg.kind is int:
                    value = arg.minimum if arg.minimum is not None else 0
                else:
                    value = {"when":"2026-12-28T12:00:00",
                             "points_json":'[[-5,"01d"]]'} .get(arg.name, "A")
                values.append(value)
            with self.subTest(command=name):
                expected = build_feature(name, *values)
                actual = build(p.parse_args([name, *(str(v) for v in values)]))
                self.assertEqual(actual, expected)
                self.assertEqual(decode(actual[0].encode()), actual[0])

    def test_legacy_cli_and_registry_agree(self):
        for args, name, values in [
            (["brightness","30"], "brightness", (30,)),
            (["volume-get"], "volume-get", ()),
            (["record","status"], "record", ("status",)),
            (["record","start"], "record", ("start",)),
            (["countdown","1","5","0"], "countdown", (1,5,0)),
            (["karaoke-set","--streaming","0","--original","1","--lower-background","0","--mode","7"],
             "karaoke-set",(0,1,0,7)),
        ]:
            self.assertEqual(build(parser().parse_args(args)), build_feature(name,*values))

    def test_shared_response_and_domain_views(self):
        backend = Mock(model="DitooMic")
        backend.request.return_value = bytes([50])
        device = DeviceAPI(backend)
        self.assertEqual(device.audio.get_volume(),50)
        self.assertEqual(device.audio.execute("volume-get"),{"volume":50})
        device.display.set_brightness(25)
        backend.send.assert_called_once_with(Frame(0x74,b"\x19"))
        self.assertEqual(device.audio.commands,tuple(DOMAIN_COMMANDS["audio"]))
        with self.assertRaises(ValueError):
            device.audio.execute("brightness",30)
        data = bytes([5,0,0,0,0,0,30])
        self.assertEqual(COMMAND_SPECS["display-status"].decode(data),decode_status(data))

    def test_karaoke_model_guard(self):
        with self.assertRaises(ValueError):
            build_feature("karaoke-set",0,0,0,1,model="DitooMic5")

    def test_evidence_is_scoped(self):
        self.assertIn("readback", COMMAND_SPECS["brightness"].schema()["evidence"])
        self.assertIn("response observed", COMMAND_SPECS["volume-get"].schema()["evidence"])
        self.assertEqual(COMMAND_SPECS["karaoke-set"].schema()["evidence"],
                         "hardware verification pending")
        self.assertIn("status action", COMMAND_SPECS["record"].schema()["evidence"])
