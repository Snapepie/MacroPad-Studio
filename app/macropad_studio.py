"""MacroPad Studio – local Windows editor for a 2x3 CircuitPython macro pad.

No network access is used.  The app writes code.py only after the user presses
the upload button and a CIRCUITPY drive is detected.
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import sys
import threading
import tkinter as tk
from queue import Empty, Queue
from pathlib import Path

import macropad_i18n as i18n
import macropad_ui as ui
from macropad_i18n import tr

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None


APP_NAME = "MacroPad Studio"
APP_DIR = Path(os.getenv("APPDATA", Path.home())) / "MacroPadStudio"
PROFILE_PATH = APP_DIR / "profil.json"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
EDITOR_WIDTH = 504
ADAFRUIT_VID = 0x239A  # pod tímhle výrobcem se hlásí desky s CircuitPythonem
BUTTONS = [
    ("A", (0, 0)), ("B", (0, 1)), ("C", (0, 2)),
    ("D", (1, 0)), ("E", (1, 1)), ("F", (1, 2)),
]
MODIFIERS = [
    ("Ctrl", "LEFT_CONTROL"), ("Shift", "SHIFT"), ("Alt", "ALT"), ("Win", "GUI"),
    ("Pravý Ctrl", "RIGHT_CONTROL"), ("Pravý Shift", "RIGHT_SHIFT"), ("AltGr", "RIGHT_ALT"),
]
MODIFIER_SHORT = {code: name for name, code in MODIFIERS}
KEYS = {
    "Písmena": [chr(i) for i in range(ord("A"), ord("Z") + 1)],
    "Číslice": [f"{i}" for i in range(10)],
    "F klávesy": [f"F{i}" for i in range(1, 13)],
    "Navigace": ["ENTER", "ESCAPE", "TAB", "SPACEBAR", "BACKSPACE", "DELETE", "HOME", "END", "PAGE_UP", "PAGE_DOWN", "UP_ARROW", "DOWN_ARROW", "LEFT_ARROW", "RIGHT_ARROW"],
    "Numerická klávesnice": ["KEYPAD_ZERO", "KEYPAD_ONE", "KEYPAD_TWO", "KEYPAD_THREE", "KEYPAD_FOUR", "KEYPAD_FIVE", "KEYPAD_SIX", "KEYPAD_SEVEN", "KEYPAD_EIGHT", "KEYPAD_NINE", "KEYPAD_ASTERISK", "KEYPAD_FORWARD_SLASH", "KEYPAD_MINUS", "KEYPAD_PLUS", "KEYPAD_ENTER"],
    "Symboly": ["FORWARD_SLASH", "BACKSLASH", "COMMA", "PERIOD", "SEMICOLON", "QUOTE", "MINUS", "EQUALS", "LEFT_BRACKET", "RIGHT_BRACKET", "GRAVE_ACCENT"],
}
KEY_NAMES = {
    "ENTER": "Enter", "ESCAPE": "Esc", "TAB": "Tab", "SPACEBAR": "Mezerník", "BACKSPACE": "Backspace",
    "DELETE": "Delete", "HOME": "Home", "END": "End", "PAGE_UP": "Page Up", "PAGE_DOWN": "Page Down",
    "UP_ARROW": "Šipka ↑", "DOWN_ARROW": "Šipka ↓", "LEFT_ARROW": "Šipka ←", "RIGHT_ARROW": "Šipka →",
    "KEYPAD_ASTERISK": "Num *", "KEYPAD_FORWARD_SLASH": "Num /", "KEYPAD_MINUS": "Num −",
    "KEYPAD_PLUS": "Num +", "KEYPAD_ENTER": "Num Enter",
    **{f"KEYPAD_{word}": f"Num {i}" for i, word in enumerate(
        ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"])},
}
US_SYMBOLS = {
    "FORWARD_SLASH": "/", "BACKSLASH": "\\", "COMMA": ",", "PERIOD": ".", "SEMICOLON": ";", "QUOTE": "'",
    "MINUS": "-", "EQUALS": "=", "LEFT_BRACKET": "[", "RIGHT_BRACKET": "]", "GRAVE_ACCENT": "`",
}
# Pico posílá polohu klávesy (scan kód), ne znak. Písmeno, které z ní vyjde, určuje rozložení ve Windows.
SCAN_KEYS = {
    **{0x02 + i: d for i, d in enumerate("1234567890")},
    **{0x10 + i: c for i, c in enumerate("QWERTYUIOP")},
    **{0x1E + i: c for i, c in enumerate("ASDFGHJKL")},
    **{0x2C + i: c for i, c in enumerate("ZXCVBNM")},
    **{0x3B + i: f"F{i + 1}" for i in range(10)}, 0x57: "F11", 0x58: "F12",
    0x0C: "MINUS", 0x0D: "EQUALS", 0x1A: "LEFT_BRACKET", 0x1B: "RIGHT_BRACKET", 0x27: "SEMICOLON", 0x28: "QUOTE",
    0x29: "GRAVE_ACCENT", 0x2B: "BACKSLASH", 0x33: "COMMA", 0x34: "PERIOD", 0x35: "FORWARD_SLASH",
    0x01: "ESCAPE", 0x0E: "BACKSPACE", 0x0F: "TAB", 0x1C: "ENTER", 0x39: "SPACEBAR",
    0x37: "KEYPAD_ASTERISK", 0x4A: "KEYPAD_MINUS", 0x4E: "KEYPAD_PLUS",
    0x47: "KEYPAD_SEVEN", 0x48: "KEYPAD_EIGHT", 0x49: "KEYPAD_NINE", 0x4B: "KEYPAD_FOUR", 0x4C: "KEYPAD_FIVE",
    0x4D: "KEYPAD_SIX", 0x4F: "KEYPAD_ONE", 0x50: "KEYPAD_TWO", 0x51: "KEYPAD_THREE", 0x52: "KEYPAD_ZERO",
}
EXTENDED_KEYS = {
    0x1C: "KEYPAD_ENTER", 0x35: "KEYPAD_FORWARD_SLASH", 0x47: "HOME", 0x48: "UP_ARROW", 0x49: "PAGE_UP",
    0x4B: "LEFT_ARROW", 0x4D: "RIGHT_ARROW", 0x4F: "END", 0x50: "DOWN_ARROW", 0x51: "PAGE_DOWN", 0x53: "DELETE",
}
HELD_VKS = [
    (0xA2, "LEFT_CONTROL"), (0xA0, "SHIFT"), (0xA4, "ALT"), (0x5B, "GUI"),
    (0xA3, "RIGHT_CONTROL"), (0xA1, "RIGHT_SHIFT"), (0xA5, "RIGHT_ALT"),
]
MODIFIER_VKS = {0x10, 0x11, 0x12, 0x5C} | {vk for vk, _code in HELD_VKS}


def key_from_windows(vk, extended):
    """Převede stisk ve Windows na název klávesy pro Pico; None, když ho neumí."""
    if vk == 0x6F:
        return "KEYPAD_FORWARD_SLASH"
    scan = ctypes.windll.user32.MapVirtualKeyW(vk, 0)
    return (EXTENDED_KEYS if extended else SCAN_KEYS).get(scan)


def held_modifiers():
    state = ctypes.windll.user32.GetAsyncKeyState
    held = [code for vk, code in HELD_VKS if state(vk) & 0x8000]
    if "RIGHT_ALT" in held and "LEFT_CONTROL" in held:  # AltGr hlásí Windows jako levý Ctrl + pravý Alt
        held.remove("LEFT_CONTROL")
    return held


def key_labels():
    """Popisky podle rozložení ve Windows, aby název odpovídal klávese, kterou uživatel vidí."""
    labels = {k: tr(KEY_NAMES.get(k, k)) for group in KEYS.values() for k in group}
    translate = ctypes.windll.user32.MapVirtualKeyW if os.name == "nt" else None
    for scan, key in SCAN_KEYS.items():
        vk = translate(scan, 1) if translate else 0
        if len(key) == 1 and key.isalpha():
            labels[key] = chr(vk) if ord("A") <= vk <= ord("Z") else key
        elif key in US_SYMBOLS:
            char = chr(translate(vk, 2) & 0xFFFF).lower() if vk else ""
            symbol = US_SYMBOLS[key]
            labels[key] = symbol if char in ("", "\0", symbol) else f"{char} (US {symbol})"
    return labels


KEY_LABELS = key_labels()
# CircuitPython names the digit keys by word; Keycode.5 would be a syntax error.
DIGIT_KEYCODES = dict(zip("0123456789", ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"]))
MEDIA = {
    "Přehrát / pauza": "PLAY_PAUSE", "Předchozí skladba": "SCAN_PREVIOUS_TRACK", "Další skladba": "SCAN_NEXT_TRACK",
    "Ztlumit": "MUTE", "Snížit hlasitost": "VOLUME_DECREMENT", "Zvýšit hlasitost": "VOLUME_INCREMENT",
}
MEDIA_LABELS = {code: name for name, code in MEDIA.items()}
MEDIA_ICONS = {
    "PLAY_PAUSE": "\ue768", "SCAN_PREVIOUS_TRACK": "\ue892", "SCAN_NEXT_TRACK": "\ue893",
    "MUTE": "\ue74f", "VOLUME_DECREMENT": "\ue993", "VOLUME_INCREMENT": "\ue995",
}


def describe(action):
    """(ikona, krátký popis) akce pro klávesu na obrazovce."""
    if action["type"] == "media":
        return MEDIA_ICONS[action["media"]], tr(MEDIA_LABELS[action["media"]])
    if action["type"] == "text":
        text = action["text"].replace("\b", "⌫").replace("\n", "⏎")
        return "", (text if len(text) <= 24 else text[:23] + "…") or tr("Bez akce")
    names = [tr(MODIFIER_SHORT[m]) for m in action["modifiers"]] + [KEY_LABELS[action["key"]]]
    if sum(map(len, names)) > 13:  # dlouhá zkratka: každá klávesa na svém řádku
        return "", " +\n".join(names)
    return "", " + ".join(names)


def shortcut(key: str, modifiers=()):
    return {"type": "shortcut", "key": key, "modifiers": list(modifiers)}


DEFAULT_PROFILE = {
    "layer": 0,
    "macros": {
        "0,0": [{"type": "media", "media": "SCAN_PREVIOUS_TRACK"}, shortcut("C", ["LEFT_CONTROL"])],
        "0,1": [{"type": "media", "media": "PLAY_PAUSE"}, shortcut("V", ["LEFT_CONTROL"])],
        "0,2": [{"type": "media", "media": "SCAN_NEXT_TRACK"}, shortcut("X", ["LEFT_CONTROL"])],
        "1,0": [{"type": "media", "media": "VOLUME_DECREMENT"}, shortcut("A", ["LEFT_CONTROL"])],
        "1,1": [{"type": "media", "media": "MUTE"}, shortcut("S", ["LEFT_CONTROL"])],
        "1,2": [{"type": "media", "media": "VOLUME_INCREMENT"}, shortcut("F", ["LEFT_CONTROL"])],
    },
}


def profile_key(pos):
    return f"{pos[0]},{pos[1]}"


def layer_names(profile):
    """Vlastní názvy vrstev jdou zapsat do profilu jako "layer_names": ["…", "…"]."""
    names = profile.get("layer_names")
    return names if isinstance(names, list) and len(names) == 2 else [tr("Vrstva {}", 1), tr("Vrstva {}", 2)]


def load_profile():
    try:
        return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_PROFILE))


def find_circuitpy():
    if os.name != "nt":
        return None
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if not bitmask & (1 << i):
            continue
        drive = f"{chr(65 + i)}:\\"
        label = ctypes.create_unicode_buffer(261)
        if ctypes.windll.kernel32.GetVolumeInformationW(drive, label, 261, None, None, None, None, 0):
            if label.value.upper() == "CIRCUITPY":
                return Path(drive)
    return None


def shortcut_code(action):
    keys = action["modifiers"] + [DIGIT_KEYCODES.get(action["key"], action["key"])]
    return f"keyboard.send({', '.join('Keycode.' + k for k in keys)})"


def code_for(profile):
    macros = profile["macros"]
    # Arrange each layer separately for valid if / elif blocks.
    rendered = []
    for layer in range(2):
        actions = []
        for name, pos in BUTTONS:
            action = macros[profile_key(pos)][layer]
            if action["type"] == "shortcut":
                line = shortcut_code(action)
            elif action["type"] == "media":
                line = f"consumer_control.send(ConsumerControlCode.{action['media']})"
            else:
                parts, buffer = [], ""
                for ch in action["text"]:
                    if ch in "\b\n/" and (ch != "/" or action.get("keypad_slash")):
                        if buffer: parts.append(f"layout.write({buffer!r})"); buffer = ""
                        parts.append("keyboard.send(Keycode.BACKSPACE)" if ch == "\b" else "keyboard.send(Keycode.ENTER)" if ch == "\n" else "keyboard.send(Keycode.KEYPAD_FORWARD_SLASH)")
                    else: buffer += ch
                if buffer: parts.append(f"layout.write({buffer!r})")
                line = "\n            time.sleep(0.05)\n            ".join(parts) or "pass"
            actions.append((pos, line))
        rendered.append("    " + ("if" if layer == 0 else "elif") + f" layer == {layer}:\n" + "\n".join(
            f"        {'if' if i == 0 else 'elif'} pos == {pos}:\n            {line}" for i, (pos, line) in enumerate(actions)
        ))
    macro_code = "\n".join(rendered)
    return f'''import time
import board
import digitalio
import usb_hid
from adafruit_hid.keycode import Keycode
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS
from adafruit_hid.consumer_control import ConsumerControl
from adafruit_hid.consumer_control_code import ConsumerControlCode

row_pins_map = [board.GP8, board.GP9]
col_pins_map = [board.GP2, board.GP3, board.GP5]
led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT
led.value = False
rows = []
for pin in row_pins_map:
    r = digitalio.DigitalInOut(pin); r.direction = digitalio.Direction.OUTPUT; r.value = False; rows.append(r)
cols = []
for pin in col_pins_map:
    c = digitalio.DigitalInOut(pin); c.direction = digitalio.Direction.INPUT; c.pull = digitalio.Pull.DOWN; cols.append(c)
try:
    keyboard = Keyboard(usb_hid.devices)
    layout = KeyboardLayoutUS(keyboard)
    consumer_control = ConsumerControl(usb_hid.devices)
except Exception as e:
    print("CHYBA USB:", e); keyboard = layout = consumer_control = None
active_layer = 0

def trigger_macro(pos, layer):
    if keyboard is None: return
    print(f"Akce: {{pos}} | Vrstva: {{layer}}")
{macro_code}

print("--- KLÁVESNICE PŘIPRAVENA ---")
last_pressed_keys = set()
combo_start_time = None
while True:
    try:
        current_pressed = set()
        for row_index, row in enumerate(rows):
            row.value = True
            for col_index, col in enumerate(cols):
                if col.value: current_pressed.add((row_index, col_index))
            row.value = False
        if (0, 0) in current_pressed and (0, 2) in current_pressed:
            if combo_start_time is None: combo_start_time = time.monotonic()
            elif time.monotonic() - combo_start_time > 3.0:
                active_layer = 1 if active_layer == 0 else 0
                for _ in range(3): led.value = not led.value; time.sleep(0.1)
                led.value = active_layer == 1
                last_pressed_keys = current_pressed; combo_start_time = None; time.sleep(1.0); continue
        else: combo_start_time = None
        for pos in current_pressed:
            if pos not in last_pressed_keys: trigger_macro(pos, active_layer); time.sleep(0.2)
        last_pressed_keys = current_pressed
        time.sleep(0.01)
    except Exception as e:
        print("CHYBA:", e); time.sleep(1)
'''


class Studio(tk.Tk):
    def __init__(self):
        ui.enable_dpi_awareness()
        super().__init__()
        ui.setup(self)
        self.title(APP_NAME)
        self.configure(bg=ui.BG)
        width, height = ui.px(1020), ui.px(640)
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - ui.px(20))
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(ui.px(980), ui.px(620))
        self.app_icon = tk.PhotoImage(data=ui.icon_pixels(64))
        self.iconphoto(True, self.app_icon)
        ui.dark_titlebar(self)

        self.profile = load_profile()
        self.use_language(self.profile.get("language"))
        self.selected = (0, 0)
        self.layer = self.profile.get("layer", 0)
        self.kind = "shortcut"
        self.key = None
        self.modifiers = []
        self.drafts = {}
        self.original = None
        self.recording = False
        self.loading = False
        self.picker = None
        self.drive = None
        self.pico_code = None
        self.notice = None
        self.status_job = self.save_job = self.notice_job = None
        self.serial_stop = None
        self.serial_queue = Queue()
        self.port_map = {}
        self.port = None
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<ButtonPress-1>", lambda _e: self.close_picker())
        self.build()
        self.select(self.selected)
        self.refresh_status()

    # --- sestavení okna ----------------------------------------------------

    def use_language(self, code):
        global KEY_LABELS
        i18n.set_language(code)
        KEY_LABELS = key_labels()

    def change_language(self, code):
        """Postaví okno znovu v jiném jazyce; rozdělaná práce zůstane."""
        self.stop_recording()
        self.close_picker()
        self.on_text()
        self.profile["language"] = code
        self.save_profile()
        self.use_language(code)
        kind, key, modifiers = self.kind, self.key, self.modifiers
        diagnostics, log = bool(self.diagnostics.winfo_manager()), self.log.get("1.0", "end-1c")
        focused = self.focus_get() is self.language_picker
        self.notice = None
        self.root_frame.destroy()
        self.build()
        self.load_editor()
        self.kind, self.key, self.modifiers = kind, key, modifiers
        self.kind_picker.set(kind)
        self.show_kind()
        self.refresh()
        self.set_port(self.port)
        if log:
            self.write_log(log)
        if self.serial_stop:
            self.console_button.set_text(tr("Odpojit"))
        if diagnostics:
            self.toggle_diagnostics()
        if focused:
            self.language_picker.focus_set()

    def label(self, parent, text="", size=13, kind="text", color=ui.TEXT, **options):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color, font=ui.font(kind, size),
                        bd=0, padx=0, pady=0, **options)

    def frame(self, parent, bg=None):
        return tk.Frame(parent, bg=bg or parent.cget("bg"))

    def build(self):
        px = ui.px
        root = self.root_frame = self.frame(self)
        root.pack(fill="both", expand=True, padx=px(32))

        header = self.frame(root)
        header.pack(fill="x", pady=(px(20), px(24)))
        self.label(header, "MacroPad Studio", 15, "semi").pack(side="left")
        self.diagnostics_button = ui.Button(header, tr("Diagnostika"), self.toggle_diagnostics, "ghost", height=34)
        self.diagnostics_button.pack(side="right")
        self.language_picker = ui.Segmented(header, i18n.LANGUAGES, lambda code: self.after_idle(self.change_language, code), 92, height=34)
        self.language_picker.set(i18n.language)
        self.language_picker.pack(side="right", padx=(px(6), px(8)))
        self.connection = self.label(header, color=ui.MUTED)
        self.connection.pack(side="right", padx=(0, px(14)))
        self.connection_dot = self.label(header, "●", 11, color=ui.FAINT)
        self.connection_dot.pack(side="right", padx=(0, px(7)))

        footer = self.frame(root)
        footer.pack(side="bottom", fill="x", pady=(px(16), px(20)))
        self.startup = ui.Switch(footer, tr("Spouštět s Windows"), self.set_startup, self.is_startup_enabled())
        self.startup.pack(side="left")
        self.deploy_button = ui.Button(footer, tr("Nahrát do Pica"), self.deploy, "primary", height=42)
        self.deploy_button.pack(side="right")
        self.state_label = self.label(footer, color=ui.MUTED)
        self.state_label.pack(side="right", padx=(0, px(18)))
        tk.Frame(root, bg=ui.LINE, height=px(1)).pack(side="bottom", fill="x")

        body = self.frame(root)
        body.pack(fill="both", expand=True)
        left = self.frame(body)
        left.pack(side="left", anchor="n")
        pad_width, pad_height = 404, 268
        self.layer_picker = ui.Segmented(left, [(name, i) for i, name in enumerate(layer_names(self.profile))], self.switch_layer, pad_width)
        self.layer_picker.set(self.layer)
        self.layer_picker.pack(anchor="w")
        pad = tk.Canvas(left, width=px(pad_width), height=px(pad_height), bg=ui.BG, bd=0, highlightthickness=0)
        pad.pack(pady=(px(16), px(14)))
        self.pad_image = ui.rounded(px(pad_width), px(pad_height), px(22), ui.SURFACE, ui.BG, ui.LINE, px(1))
        pad.create_image(0, 0, image=self.pad_image, anchor="nw")
        grid = tk.Frame(pad, bg=ui.SURFACE)
        pad.create_window(px(pad_width) / 2, px(pad_height) / 2, window=grid)
        self.button_widgets = {}
        for name, pos in BUTTONS:
            key = ui.PadKey(grid, name, lambda p=pos: self.select(p))
            key.grid(row=pos[0], column=pos[1], padx=px(5), pady=px(5))
            self.button_widgets[pos] = key
        self.label(left, tr("Na makropadu přepneš vrstvu podržením A + C na 3 sekundy."), 12, color=ui.FAINT).pack(anchor="w")

        self.right = self.frame(body)
        self.right.pack(side="left", fill="both", expand=True, padx=(px(48), 0))
        self.build_editor()
        self.build_diagnostics()
        self.editor.pack(fill="both", expand=True)

    def build_editor(self):
        px = ui.px
        self.editor = self.frame(self.right)
        head = self.frame(self.editor)
        head.configure(height=px(36))
        head.pack_propagate(False)
        head.pack(fill="x")
        self.editor_title = self.label(head, size=24, kind="display")
        self.editor_title.pack(side="left")
        self.undo_button = ui.Button(head, tr("Vrátit změny"), self.undo, "ghost", icon="\ue7a7", height=34)
        self.kind_picker = ui.Segmented(self.editor, [(tr("Zkratka"), "shortcut"), (tr("Text"), "text"), (tr("Multimédia"), "media")],
                                        self.switch_kind, EDITOR_WIDTH)
        self.kind_picker.pack(anchor="w", pady=(px(18), px(20)))
        self.stack = self.frame(self.editor)
        self.stack.pack(fill="both", expand=True)

        # Zkratka
        self.shortcut_panel = self.frame(self.stack)
        self.recorder = ui.Recorder(self.shortcut_panel, self.start_recording, EDITOR_WIDTH)
        self.recorder.pack(anchor="w")
        self.recorder.bind("<KeyPress>", self.on_record_key)
        self.recorder.bind("<FocusOut>", lambda _e: self.stop_recording(), add="+")
        self.label(self.shortcut_panel, tr("Nebo ji poskládej ručně"), color=ui.MUTED).pack(anchor="w", pady=(px(22), px(10)))
        rows = [self.frame(self.shortcut_panel) for _ in range(2)]
        for row in rows:
            row.pack(anchor="w", pady=(0, px(8)))
        self.chips = {}
        for index, (name, code) in enumerate(MODIFIERS):
            chip = ui.Button(rows[index // 4], tr(name), lambda c=code: self.toggle_modifier(c), "chip", height=34)
            chip.pack(side="left", padx=(0, px(8)))
            self.chips[code] = chip
        self.key_button = ui.Button(self.shortcut_panel, tr("Vybrat klávesu"), self.open_key_picker, "soft", icon="\ue765")
        self.key_button.pack(anchor="w", pady=(px(8), 0))

        # Text
        self.text_panel = self.frame(self.stack)
        self.label(self.text_panel, tr("Co má tlačítko napsat"), color=ui.MUTED).pack(anchor="w", pady=(0, px(10)))
        box = ui.TextBox(self.text_panel, 124, ui.font("mono", 14), EDITOR_WIDTH, undo=True)
        box.pack(anchor="w")
        self.text_value = box.text
        self.text_value.bind("<<Modified>>", self.on_text)
        self.text_value.bind("<Tab>", self.leave_text)
        self.text_value.bind("<Control-BackSpace>", lambda _e: self.insert_backspace())
        tools = self.frame(self.text_panel)
        tools.pack(anchor="w", fill="x", pady=(px(10), 0))
        ui.Button(tools, tr("Vložit ⌫ Backspace"), self.insert_backspace, "soft", height=34).pack(side="left")
        self.label(tools, tr("Nový řádek = Enter"), 12, color=ui.FAINT).pack(side="left", padx=(px(14), 0))
        self.slash_switch = ui.Switch(self.text_panel, tr("Lomítko / posílat z numerické klávesnice"), lambda _v: self.on_text(force=True), True)
        self.text_hint = self.label(self.text_panel, size=12, color=ui.FAINT, justify="left", anchor="w", wraplength=px(EDITOR_WIDTH))
        self.text_hint.pack(side="top", anchor="w", pady=(px(14), 0))

        # Multimédia
        self.media_panel = self.frame(self.stack)
        self.media_tiles = {}
        for index, (name, code) in enumerate(MEDIA.items()):
            tile = ui.MediaTile(self.media_panel, MEDIA_ICONS[code], tr(name), lambda c=code: self.choose_media(c))
            tile.grid(row=index // 3, column=index % 3, padx=(0, px(12)), pady=(0, px(12)))
            self.media_tiles[code] = tile

    def build_diagnostics(self):
        px = ui.px
        self.diagnostics = self.frame(self.right)
        self.label(self.diagnostics, tr("Diagnostika"), 24, "display").pack(anchor="w")
        self.label(self.diagnostics, tr("Připoj se k Picu a mačkej tlačítka. Stisknuté se vlevo rozsvítí."), color=ui.MUTED).pack(anchor="w", pady=(px(6), px(18)))
        controls = self.frame(self.diagnostics)
        controls.pack(fill="x")
        self.console_button = ui.Button(controls, tr("Připojit"), self.toggle_console, "soft")
        self.console_button.pack(side="left")
        self.port_button = ui.Button(controls, tr("Port: {}", tr("automaticky")), self.open_port_picker, "ghost")
        self.port_button.pack(side="left", padx=(px(8), 0))
        box = ui.TextBox(self.diagnostics, 200, ui.font("mono", 12), state="disabled")
        box.pack(fill="both", expand=True, pady=(px(14), px(18)))
        self.log = box.text

    # --- výběr tlačítka a vrstvy -------------------------------------------

    def macro(self):
        return self.profile["macros"][profile_key(self.selected)][self.layer]

    def select(self, pos):
        self.on_text()  # dopsaný text patří ještě předchozímu tlačítku
        self.stop_recording()
        self.selected = pos
        self.original = json.loads(json.dumps(self.macro()))
        if self.diagnostics.winfo_manager():
            self.toggle_diagnostics()
        self.load_editor()

    def switch_layer(self, layer):
        self.on_text()
        self.layer = layer
        self.select(self.selected)

    def load_editor(self):
        """Naplní editor podle uložené akce."""
        action = self.macro()
        self.loading = True
        self.key = action.get("key")
        self.modifiers = list(action.get("modifiers", []))
        self.set_text(action.get("text", ""))
        self.slash_switch.set(action.get("keypad_slash", True))
        self.loading = False
        self.kind = action["type"]
        self.kind_picker.set(self.kind)
        self.show_kind()
        self.refresh()

    def switch_kind(self, kind):
        """Přepnutí typu nic nepřepíše, dokud uživatel něco nenastaví."""
        self.stop_recording()
        self.on_text()
        self.drafts[self.selected, self.layer, self.macro()["type"]] = self.macro()
        self.kind = kind
        draft = self.drafts.get((self.selected, self.layer, kind))
        if draft:
            self.commit(draft)
            self.load_editor()
        else:
            self.show_kind()
            self.refresh()

    def show_kind(self):
        panels = {"shortcut": self.shortcut_panel, "text": self.text_panel, "media": self.media_panel}
        for kind, panel in panels.items():
            if kind != self.kind:
                panel.pack_forget()
        panels[self.kind].pack(anchor="nw", fill="x")

    def refresh(self):
        """Překreslí vše, co závisí na profilu."""
        name = next(n for n, p in BUTTONS if p == self.selected)
        self.editor_title.config(text=tr("Tlačítko {}", name))
        for pos, key in self.button_widgets.items():
            icon, summary = describe(self.profile["macros"][profile_key(pos)][self.layer])
            key.show(icon, summary, pos == self.selected)
        if self.macro() != self.original:
            self.undo_button.pack(side="right")
        else:
            self.undo_button.pack_forget()
        if not self.recording:
            self.recorder.show([tr(MODIFIER_SHORT[m]) for m in self.modifiers] + ([KEY_LABELS[self.key]] if self.key else []))
        for code, chip in self.chips.items():
            chip.set_selected(code in self.modifiers)
        self.key_button.set_text(tr("Klávesa: {}", KEY_LABELS[self.key]) if self.key else tr("Vybrat klávesu"))
        action = self.macro()
        for code, tile in self.media_tiles.items():
            tile.set_selected(action["type"] == "media" and action["media"] == code)
        self.refresh_text_hint()
        self.refresh_state()

    # --- změny, ukládají se samy -------------------------------------------

    def commit(self, action):
        self.profile["macros"][profile_key(self.selected)][self.layer] = action
        self.notice = None
        if self.save_job:
            self.after_cancel(self.save_job)
        self.save_job = self.after(400, self.save_profile)

    def undo(self):
        self.stop_recording()
        self.commit(json.loads(json.dumps(self.original)))
        self.load_editor()

    def save_profile(self):
        if self.save_job:
            self.after_cancel(self.save_job)
            self.save_job = None
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            PROFILE_PATH.write_text(json.dumps(self.profile, ensure_ascii=False, indent=2), encoding="utf-8")
            return True
        except OSError as error:
            self.notify(tr("Profil se nepodařilo uložit: {}", error.strerror or error), ui.BAD)
            return False

    def commit_shortcut(self):
        if self.key:
            order = [code for _name, code in MODIFIERS]
            self.modifiers.sort(key=order.index)
            self.commit(shortcut(self.key, self.modifiers))
        self.refresh()

    def toggle_modifier(self, code):
        self.stop_recording()
        if code in self.modifiers:
            self.modifiers.remove(code)
        else:
            self.modifiers.append(code)
        self.commit_shortcut()

    def set_key(self, key):
        self.key = key
        self.commit_shortcut()

    def choose_media(self, code):
        self.commit({"type": "media", "media": code})
        self.refresh()

    def close_picker(self):
        if self.picker and self.picker.winfo_exists():
            self.picker.close()

    def open_key_picker(self):
        self.stop_recording()
        self.close_picker()
        groups = [(tr(title), [(KEY_LABELS[k], k) for k in keys]) for title, keys in KEYS.items()]
        self.picker = ui.Picker(self.key_button, groups, self.key, self.set_key)

    # --- záznam zkratky ----------------------------------------------------

    def start_recording(self):
        self.recorder.focus_set()
        self.recording = True
        self.recorder.show([], True)

    def stop_recording(self):
        if self.recording:
            self.recording = False
            self.refresh()

    def on_record_key(self, event):
        if not self.recording:
            return None
        if event.keycode in MODIFIER_VKS:
            return "break"
        modifiers = held_modifiers()
        if event.keycode == 0x1B and not modifiers:
            self.stop_recording()
            return "break"
        self.record(event.keycode, bool(event.state & 0x40000), modifiers)
        return "break"

    def record(self, vk, extended, modifiers):
        key = key_from_windows(vk, extended)
        if not key:
            self.recorder.show([], True, tr("Tuhle klávesu makropad neumí, zkus jinou"))
            return
        self.recording = False
        self.key, self.modifiers = key, list(modifiers)
        self.commit_shortcut()

    # --- text --------------------------------------------------------------

    def set_text(self, value):
        self.text_value.delete("1.0", "end")
        self.text_value.insert("1.0", value.replace("\b", "⌫"))
        self.text_value.edit_reset()
        self.text_value.edit_modified(False)

    def on_text(self, _event=None, force=False):
        if not force:
            if not self.text_value.edit_modified():
                return
            self.text_value.edit_modified(False)
        if self.loading or self.kind != "text":
            return
        text = self.text_value.get("1.0", "end-1c").replace("⌫", "\b")
        action = {"type": "text", "text": text, "keypad_slash": self.slash_switch.value}
        # <<Modified>> přichází i opožděně po načtení; stejná akce není změna.
        if action != self.macro() and (text or self.macro()["type"] == "text"):
            self.commit(action)
        self.refresh()

    def leave_text(self, event):
        event.widget.tk_focusNext().focus_set()
        return "break"

    def insert_backspace(self):
        self.text_value.insert("insert", "⌫")
        self.text_value.focus_set()
        return "break"

    def refresh_text_hint(self):
        text = self.text_value.get("1.0", "end-1c").replace("⌫", "")
        if "/" in text:
            self.slash_switch.pack(anchor="w", pady=(ui.px(16), 0), before=self.text_hint)
        else:
            self.slash_switch.pack_forget()
        unsupported = sorted({ch for ch in text if ch != "\n" and not " " <= ch <= "~"})
        if unsupported:
            self.text_hint.config(text=tr("Pico neumí napsat: {}  Použij znaky bez diakritiky.", " ".join(unsupported)), fg=ui.BAD)
        else:
            self.text_hint.config(text=tr("Pico píše podle anglického rozložení. S českou klávesnicí ve Windows se prohodí "
                                          "Z a Y a místo číslic vyjde +ěščřžýáí."), fg=ui.FAINT)

    # --- Pico --------------------------------------------------------------

    def refresh_status(self):
        if self.status_job:
            self.after_cancel(self.status_job)
        self.drive = find_circuitpy()
        self.pico_code = None
        if self.drive:
            try:
                self.pico_code = (self.drive / "code.py").read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                pass
        self.refresh_state()
        self.status_job = self.after(3000, self.refresh_status)

    def refresh_state(self):
        connected = self.drive is not None
        self.connection.config(text=tr("Pico připojeno ({})", str(self.drive)[:2]) if connected else tr("Pico není připojeno"))
        self.connection_dot.config(fg=ui.OK if connected else ui.FAINT)
        current = connected and self.pico_code == code_for(self.profile)
        self.deploy_button.set_enabled(connected and not current)
        if self.notice:
            text, color = self.notice
        elif not connected:
            text, color = tr("Změny se ukládají v počítači. Pro nahrání připoj Pico."), ui.MUTED
        elif current:
            text, color = tr("V Picu je aktuální nastavení"), ui.OK
        else:
            text, color = tr("Změny čekají na nahrání"), ui.ACCENT
        self.state_label.config(text=text, fg=color)

    def notify(self, text, color):
        if self.notice_job:
            self.after_cancel(self.notice_job)
        self.notice = (text, color)
        self.notice_job = self.after(6000, self.clear_notice)
        self.refresh_state()

    def clear_notice(self):
        self.notice = self.notice_job = None
        self.refresh_state()

    def deploy(self):
        self.stop_recording()
        self.on_text()
        self.save_profile()
        drive = find_circuitpy()
        if not drive:
            self.refresh_status()
            self.notify(tr("Pico nebylo nalezeno. Připoj ho a zkus to znovu."), ui.BAD)
            return
        try:
            target = drive / "code.py"
            if target.exists():
                shutil.copy2(target, drive / "code.py.bak")
            target.write_text(code_for(self.profile), encoding="utf-8", newline="\n")
        except OSError as error:
            self.refresh_status()
            self.notify(tr("Nahrání se nepovedlo: {}", error.strerror or error), ui.BAD)
            return
        self.refresh_status()
        self.notify(tr("Nahráno, makropad je připravený"), ui.OK)

    # --- diagnostika -------------------------------------------------------

    def toggle_diagnostics(self):
        self.stop_recording()
        opening = not self.diagnostics.winfo_manager()
        (self.editor if opening else self.diagnostics).pack_forget()
        (self.diagnostics if opening else self.editor).pack(fill="both", expand=True)
        self.diagnostics_button.set_selected(opening)
        self.diagnostics_button.set_text(tr("Zpět k nastavení" if opening else "Diagnostika"))

    def write_log(self, message):
        self.log.config(state="normal")
        self.log.insert("end", message.rstrip() + "\n")
        if int(self.log.index("end-1c").split(".")[0]) > 1000:
            self.log.delete("1.0", "200.0")
        self.log.see("end")
        self.log.config(state="disabled")

    def refresh_ports(self):
        ports = list(list_ports.comports()) if list_ports else []
        self.port_map = {port.device: port.description for port in ports}

    def open_port_picker(self):
        self.close_picker()
        self.refresh_ports()
        items = [(tr("Automaticky"), None)] + [(f"{device}  {name}", device) for device, name in self.port_map.items()]
        self.picker = ui.Picker(self.port_button, [("", items)], self.port, self.set_port, search=False)

    def set_port(self, port):
        self.port = port
        self.port_button.set_text(tr("Port: {}", port or tr("automaticky")))

    def circuitpython_port(self):
        if self.port or not list_ports:
            return self.port
        ports = list(list_ports.comports())
        for port in ports:
            if port.vid == ADAFRUIT_VID:
                return port.device
        for port in ports:
            description = f"{port.description} {port.manufacturer or ''}".lower()
            if "circuitpython" in description or "raspberry pi pico" in description:
                return port.device
        # Pico se může hlásit jen obecným názvem; jediný port je pak rozumný odhad.
        return ports[0].device if len(ports) == 1 else None

    def toggle_console(self):
        if self.serial_stop:
            self.disconnect_console(tr("Odpojeno."))
            return
        if serial is None:
            self.write_log(tr("Chybí pyserial. Nainstaluj ho příkazem: py -m pip install pyserial"))
            return
        port = self.circuitpython_port()
        if not port:
            self.write_log(tr("Port Pica se nepodařilo poznat. Vyber ho ručně vedle tlačítka Připojit."))
            return
        self.serial_stop, self.serial_queue = threading.Event(), Queue()
        threading.Thread(target=self.read_console, args=(port, self.serial_stop, self.serial_queue), daemon=True).start()
        self.console_button.set_text(tr("Odpojit"))
        self.write_log(tr("Čtu výpisy z {}", port))
        self.after(100, self.drain_console)

    def disconnect_console(self, message):
        self.serial_stop.set()
        self.serial_stop = None
        self.console_button.set_text(tr("Připojit"))
        self.write_log(message)

    def read_console(self, port, stop, output):
        try:
            with serial.Serial(port, 115200, timeout=0.3) as connection:
                while not stop.is_set():
                    line = connection.readline().decode("utf-8", errors="replace").strip()
                    if line:
                        output.put(("line", line))
        except Exception as error:
            output.put(("error", str(error)))

    def drain_console(self):
        while self.serial_stop:
            try:
                kind, text = self.serial_queue.get_nowait()
            except Empty:
                self.after(100, self.drain_console)
                return
            if kind == "line":
                self.console_line(text)
            else:
                self.disconnect_console(tr("Port nejde otevřít nebo se odpojil: {}", text))

    def console_line(self, text):
        """Výpisy firmwaru jsou česky; tady se převedou do jazyka aplikace."""
        pressed = re.search(r"Akce: \((\d), (\d)\) \| Vrstva: ([01])", text)
        key = pressed and self.button_widgets.get((int(pressed[1]), int(pressed[2])))
        if key:
            key.flash()
            text = tr("Tlačítko {} | {}", key.name, layer_names(self.profile)[int(pressed[3])])
        elif "KLÁVESNICE PŘIPRAVENA" in text:
            text = tr("Makropad je připravený")
        elif text.startswith("CHYBA"):
            text = tr("Chyba v makropadu: {}", text.partition(":")[2].strip())
        self.write_log(text)

    # --- Windows -----------------------------------------------------------

    def registry_value(self):
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}"'
        return f'"{sys.executable}" "{Path(__file__).resolve()}"'

    def is_startup_enabled(self):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, APP_NAME)
                return True
        except OSError:
            return False

    def set_startup(self, enabled):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                if enabled:
                    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, self.registry_value())
                else:
                    winreg.DeleteValue(key, APP_NAME)
        except OSError as error:
            self.startup.set(not enabled)
            self.notify(tr("Spouštění s Windows nejde změnit: {}", error.strerror or error), ui.BAD)

    def on_close(self):
        if self.recording and "ALT" in held_modifiers():  # Alt+F4 je při záznamu zkratka, ne zavření
            self.record(0x73, False, held_modifiers())
            return
        if self.serial_stop:
            self.serial_stop.set()
        self.on_text()
        self.save_profile()
        self.destroy()


if __name__ == "__main__":
    Studio().mainloop()
