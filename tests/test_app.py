"""Checks for the code generator and port detection. No macropad is needed."""
import ast
import copy
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import macropad_i18n as i18n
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


class Translations(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_every_text_has_a_translation_with_the_same_placeholders(self):
        texts = {t for group in (app.KEYS, app.MEDIA) for t in group}
        texts |= {name for name, _code in app.MODIFIERS} | set(app.KEY_NAMES.values())
        for name in ("macropad_studio.py", "macropad_ui.py"):
            tree = ast.parse((ROOT / "app" / name).read_text(encoding="utf-8"))
            calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr"]
            texts |= {c.value for n in calls for c in ast.walk(n.args[0]) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
        for text in texts:
            with self.subTest(text=text):
                if re.search("[^ -~←-⟿⌀-⏿]", text):
                    self.assertIn(text, i18n.ENGLISH)
                self.assertEqual(text.count("{}"), i18n.ENGLISH.get(text, text).count("{}"))

    def test_firmware_does_not_depend_on_language(self):
        outputs = set()
        for language in ("cs", "en"):
            i18n.set_language(language)
            outputs.add(app.code_for(app.DEFAULT_PROFILE))
        self.assertEqual(len(outputs), 1)

    def test_custom_layer_names_are_kept(self):
        self.assertEqual(app.layer_names({"layer_names": ["Work", "Games"]}), ["Work", "Games"])
        self.assertEqual(app.layer_names({}), ["Layer 1", "Layer 2"])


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
