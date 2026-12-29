"""Checks for the code generator and port detection. No macropad is needed."""
import ast
import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import macropad_studio as app


def profile_with(action):
    profile = copy.deepcopy(app.DEFAULT_PROFILE)
    profile["macros"]["0,0"][0] = action
    return profile


def port(device, vid=None, description="USB Serial Device"):
    return SimpleNamespace(device=device, vid=vid, description=description, manufacturer="Microsoft")


class Generator(unittest.TestCase):
    def test_bundled_firmware_matches_default_profile(self):
        firmware = (ROOT / "firmware" / "code.py").read_text(encoding="utf-8")
        self.assertEqual(firmware, app.code_for(app.DEFAULT_PROFILE))

    def test_every_key_generates_valid_python(self):
        for keys in app.KEYS.values():
            for key in keys:
                with self.subTest(key=key):
                    ast.parse(app.code_for(profile_with(app.shortcut(key, ["LEFT_CONTROL"]))))

    def test_digits_use_circuitpython_names(self):
        self.assertIn("Keycode.FIVE", app.code_for(profile_with(app.shortcut("5"))))

    def test_text_is_split_into_special_keys(self):
        code = app.code_for(profile_with({"type": "text", "text": "a'\b/b\n", "keypad_slash": True}))
        ast.parse(code)
        for part in ("BACKSPACE", "KEYPAD_FORWARD_SLASH", "ENTER", "layout.write('b')"):
            self.assertIn(part, code)

    def test_empty_text_is_valid(self):
        ast.parse(app.code_for(profile_with({"type": "text", "text": "", "keypad_slash": True})))


class PortDetection(unittest.TestCase):
    def find(self, *ports, chosen=None):
        with mock.patch.object(app, "list_ports", SimpleNamespace(comports=lambda: list(ports))):
            return app.Studio.circuitpython_port(SimpleNamespace(port=chosen))

    def test_pico_is_found_among_other_ports(self):
        self.assertEqual(self.find(port("COM1"), port("COM5", 0x04E8), port("COM4", 0x239A)), "COM4")

    def test_manual_choice_wins(self):
        self.assertEqual(self.find(port("COM4", 0x239A), chosen="COM9"), "COM9")

    def test_unknown_ports_are_not_guessed(self):
        self.assertIsNone(self.find(port("COM1"), port("COM5", 0x04E8)))


if __name__ == "__main__":
    unittest.main()
