"""Vzhled MacroPad Studia: barvy, písma a vlastní prvky kreslené v čistém Tkinteru.

Zaoblené tvary se počítají jako vyhlazené PNG, takže není potřeba žádná knihovna navíc.
"""
from __future__ import annotations

import ctypes
import math
import os
import struct
import tkinter as tk
import zlib
from tkinter import font as tkfont

from macropad_i18n import tr

BG = "#0e0f11"
SURFACE = "#16181b"
RAISED = "#1f2226"
HOVER = "#282c31"
LINE = "#2b2f35"
LINE_STRONG = "#444a53"
TEXT = "#f3f2ef"
MUTED = "#a0a5ad"
FAINT = "#7d838c"
ACCENT = "#e9a94f"
ACCENT_BG = "#2a2318"
OK = "#74c69d"
BAD = "#f08a80"
PRIMARY = "#f3f2ef"
PRIMARY_HOVER = "#ffffff"
ON_PRIMARY = "#131416"

SCALE = 1.0
_families = {}
_shapes = {}


def enable_dpi_awareness():
    """Musí proběhnout před vytvořením okna, jinak Windows aplikaci rozmaže."""
    if os.name == "nt":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def setup(root):
    global SCALE
    SCALE = root.winfo_fpixels("1i") / 96
    _shapes.clear()
    available = set(tkfont.families(root))

    def first(*names):
        return next((n for n in names if n in available), "Segoe UI")
    _families.update(
        text=first("Segoe UI Variable Text"),
        semi=first("Segoe UI Variable Text Semibold", "Segoe UI Semibold"),
        display=first("Segoe UI Variable Display Semib", "Segoe UI Semibold"),
        icon=first("Segoe Fluent Icons", "Segoe MDL2 Assets"),
        mono=first("Cascadia Mono", "Consolas"),
    )


def px(value):
    return round(value * SCALE)


def font(kind="text", size=13):
    return (_families[kind], -px(size))


def dark_titlebar(window):
    if os.name != "nt":
        return
    window.update_idletasks()
    handle = ctypes.windll.user32.GetParent(window.winfo_id())
    color = int(BG[5:7] + BG[3:5] + BG[1:3], 16)
    for attribute, value in ((20, 1), (35, color)):  # dark mode, caption colour (Windows 11)
        data = ctypes.c_int(value)
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(handle, attribute, ctypes.byref(data), 4)
        except OSError:
            pass


# --- vyhlazené tvary -------------------------------------------------------

def _rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def png(width, height, rows, channels=3):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    header = struct.pack(">IIBBBBB", width, height, 8, 2 if channels == 3 else 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows), 1)) + chunk(b"IEND", b""))


def rounded(width, height, radius, fill, bg, border=None, thickness=1):
    """Zaoblený obdélník jako PhotoImage; stejné tvary se kreslí jen jednou."""
    width, height = max(2, int(width)), max(2, int(height))
    radius = min(radius, width / 2, height / 2)
    key = (width, height, radius, fill, bg, border, thickness)
    if key in _shapes:
        return _shapes[key]
    inner, outer, edge = _rgb(fill), _rgb(bg), _rgb(border or fill)
    stroke = thickness if border else 0
    span = min(math.ceil(max(radius, stroke)) + 1, width // 2)

    def pixel(x, y):
        dx, dy = radius - x - .5, radius - y - .5
        depth = radius - math.hypot(dx, dy) if dx > 0 and dy > 0 else min(x, y) + .5
        whole = min(1, max(0, depth + .5))
        inside = min(1, max(0, depth - stroke + .5)) if stroke else whole
        return bytes(round(outer[i] * (1 - whole) + edge[i] * (whole - inside) + inner[i] * inside) for i in range(3))

    cache = {}
    rows = []
    for y in range(height):
        level = min(y, height - 1 - y, math.ceil(max(radius, stroke)) + 1)
        if level not in cache:
            left = [pixel(x, level) for x in range(span)]
            cache[level] = b"".join(left) + pixel(span, level) * (width - 2 * span) + b"".join(reversed(left))
        rows.append(cache[level])
    if len(_shapes) > 400:
        _shapes.clear()
    image = _shapes[key] = tk.PhotoImage(data=png(width, height, rows))
    return image


def icon_pixels(size):
    """Ikona aplikace: šest kláves, jedna zvýrazněná. Vrací PNG s průhledností."""
    def inside(x, y, left, top, right, bottom, radius):
        dx = max(left + radius - x, x - (right - radius), 0)
        dy = max(top + radius - y, y - (bottom - radius), 0)
        return min(1, max(0, radius - math.hypot(dx, dy) + .5))
    rows = []
    unit = size / 32
    for y in range(size):
        row = bytearray()
        for x in range(size):
            u, v = x + .5, y + .5
            alpha = inside(u, v, 0, 0, size, size, 7 * unit)
            color = _rgb("#1b1d21")
            for index in range(6):
                left = (4.5 + index % 3 * 8) * unit
                top = (8.5 + index // 3 * 8) * unit
                cover = inside(u, v, left, top, left + 7 * unit, top + 7 * unit, 2 * unit)
                shade = _rgb(ACCENT if index == 1 else TEXT)
                color = tuple(color[i] * (1 - cover) + shade[i] * cover for i in range(3))
            row += bytes(round(c) for c in color) + bytes([round(alpha * 255)])
        rows.append(bytes(row))
    return png(size, size, rows, 4)


# --- prvky -----------------------------------------------------------------

class Drawn(tk.Canvas):
    """Základ všech prvků: hover, stisk, klávesnice a překreslení na jednom místě."""

    def __init__(self, parent, width, height, command=None, bg=None):
        self.back = bg or parent.cget("bg")
        super().__init__(parent, width=width, height=height, bg=self.back, bd=0, highlightthickness=0,
                         takefocus=1 if command else 0, cursor="hand2" if command else "")
        self.w, self.h = width, height
        self.command = command
        self.over = self.focused = False
        self.enabled = True
        self._images = []
        self.bind("<Enter>", lambda _e: self._state(over=True))
        self.bind("<Leave>", lambda _e: self._state(over=False))
        self.bind("<FocusIn>", lambda _e: self._state(focused=True))
        self.bind("<FocusOut>", lambda _e: self._state(focused=False))
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Return>", self._key)
        self.bind("<space>", self._key)

    def _state(self, **changes):
        for name, value in changes.items():
            setattr(self, name, value)
        self.redraw()

    def _click(self, event):
        if 0 <= event.x < self.w and 0 <= event.y < self.h:
            self.invoke(event)

    def _key(self, _event):
        self.invoke()
        return "break"

    def invoke(self, _event=None):
        if self.enabled and self.command:
            self.command()

    def shape(self, x, y, width, height, radius, fill, border=None, thickness=1, bg=None):
        image = rounded(width, height, radius, fill, bg or self.back, border, thickness)
        self._images.append(image)
        self.create_image(x, y, image=image, anchor="nw")

    def redraw(self):
        self.delete("all")
        self._images = []
        self.draw()

    def draw(self):
        raise NotImplementedError


class Button(Drawn):
    """kind: primary (jedna hlavní akce), soft (běžná), ghost (nenápadná), chip (přepínač)."""

    def __init__(self, parent, text, command, kind="soft", icon=None, height=38, width=None):
        self.text, self.kind, self.icon, self.selected = text, kind, icon, False
        self.pad = px(10 if kind in ("ghost", "chip") else 18)
        self.fixed = width
        self.face = font("semi" if kind in ("primary", "soft") else "text", 13)
        super().__init__(parent, 10, px(height), command)
        self.set_text(text)

    def set_text(self, text):
        self.text = text
        measured = tkfont.Font(font=self.face).measure(text) + 2 * self.pad + (px(22) if self.icon else 0)
        self.w = self.fixed or measured
        self.config(width=self.w)
        self.redraw()

    def set_selected(self, selected):
        if selected != self.selected:
            self._state(selected=selected)

    def set_enabled(self, enabled):
        if enabled != self.enabled:
            self.config(cursor="hand2" if enabled else "", takefocus=1 if enabled else 0)
            self._state(enabled=enabled)

    def draw(self):
        hot = self.over and self.enabled
        border = None
        if self.kind == "primary":
            fill, ink = (PRIMARY_HOVER if hot else PRIMARY), ON_PRIMARY
            if not self.enabled:
                fill, ink = RAISED, FAINT
        elif self.kind == "soft":
            fill, ink = (HOVER if hot else RAISED), TEXT
        elif self.kind == "chip":
            fill, ink, border = (HOVER if hot else self.back), MUTED, LINE
            if self.selected:
                fill, ink, border = ACCENT_BG, ACCENT, ACCENT
        else:
            fill, ink = (RAISED if hot or self.selected else self.back), (TEXT if hot or self.selected else MUTED)
        if self.focused:
            border = TEXT if self.kind != "primary" else ACCENT
        self.shape(0, 0, self.w, self.h, px(9), fill, border, px(2) if self.focused else px(1))
        x = self.w / 2
        if self.icon:
            self.create_text(self.pad, self.h / 2, text=self.icon, fill=ink, font=font("icon", 14), anchor="w")
            x += px(11)
        self.create_text(x, self.h / 2, text=self.text, fill=ink, font=self.face)


class Segmented(Drawn):
    def __init__(self, parent, choices, command, width, height=40):
        self.choices, self.value, self.hover = choices, choices[0][1], None
        self.on_change = command
        super().__init__(parent, px(width), px(height), command=lambda: None)
        self.bind("<Motion>", self._motion)
        self.bind("<Left>", lambda _e: self._step(-1))
        self.bind("<Right>", lambda _e: self._step(1))
        self.redraw()

    def _at(self, x):
        return self.choices[min(len(self.choices) - 1, max(0, int(x * len(self.choices) / self.w)))][1]

    def _motion(self, event):
        if self._at(event.x) != self.hover:
            self._state(hover=self._at(event.x))

    def _step(self, by):
        values = [value for _label, value in self.choices]
        self.choose(values[(values.index(self.value) + by) % len(values)])

    def invoke(self, event=None):
        if event:
            self.choose(self._at(event.x))

    def set(self, value):
        self._state(value=value)

    def choose(self, value):
        if value != self.value:
            self.set(value)
            self.on_change(value)

    def draw(self):
        self.shape(0, 0, self.w, self.h, px(11), SURFACE, TEXT if self.focused else LINE, px(2) if self.focused else px(1))
        inset, step = px(4), (self.w - 2 * px(4)) / len(self.choices)
        for index, (label, value) in enumerate(self.choices):
            chosen = value == self.value
            if chosen:
                self.shape(round(inset + index * step), inset, step, self.h - 2 * inset, px(8), HOVER, bg=SURFACE)
            ink = TEXT if chosen or (self.over and value == self.hover) else MUTED
            self.create_text(inset + (index + .5) * step, self.h / 2, text=label, fill=ink,
                             font=font("semi" if chosen else "text", 13))


class Switch(Drawn):
    def __init__(self, parent, text, command, value=False):
        self.text, self.value = text, value
        width = px(46) + tkfont.Font(font=font("text", 13)).measure(text) + px(4)
        self.on_change = command
        super().__init__(parent, width, px(26), command=self.toggle)
        self.redraw()

    def toggle(self):
        self.set(not self.value)
        self.on_change(self.value)

    def set(self, value):
        self._state(value=value)

    def draw(self):
        w, h, top = px(34), px(20), px(3)
        track = ACCENT if self.value else HOVER
        self.shape(0, top, w, h, h / 2, track, TEXT if self.focused else (None if self.value else LINE_STRONG))
        dot = px(12)
        x = w - dot - px(4) if self.value else px(4)
        self.shape(x, top + (h - dot) // 2, dot, dot, dot / 2, ON_PRIMARY if self.value else MUTED, bg=track)
        self.create_text(px(44), self.h / 2, text=self.text, anchor="w", fill=TEXT if self.over else MUTED,
                         font=font("text", 13))


class PadKey(Drawn):
    """Klávesa makropadu; přímo ukazuje, co dělá."""

    def __init__(self, parent, name, command, width=116, height=108):
        self.name, self.selected, self.lit = name, False, False
        self.icon, self.summary = "", ""
        self._job = None
        super().__init__(parent, px(width), px(height), command)

    def show(self, icon, summary, selected):
        self._state(icon=icon, summary=summary, selected=selected)

    def flash(self):
        if self._job:
            self.after_cancel(self._job)
        self._state(lit=True)
        self._job = self.after(260, self._unlit)

    def destroy(self):
        if self._job:
            self.after_cancel(self._job)
        super().destroy()

    def _unlit(self):
        self._job = None
        self._state(lit=False)

    def draw(self):
        fill, border, ink, small = RAISED, LINE, TEXT, FAINT
        if self.over:
            fill, border = HOVER, LINE_STRONG
        if self.selected:
            fill, border, small = ACCENT_BG, ACCENT, ACCENT
        if self.focused:
            border = TEXT
        if self.lit:
            fill, border, ink, small = ACCENT, ACCENT, ON_PRIMARY, ON_PRIMARY
        thick = px(2) if self.selected or self.focused else px(1)
        self.shape(0, 0, self.w, self.h, px(13), fill, border, thick)
        self.create_text(px(13), px(17), text=self.name, fill=small, font=font("semi", 12), anchor="w")
        middle = self.h / 2 + px(8)
        room = self.w - px(18)
        if self.icon:
            self.create_text(self.w / 2, middle - px(11), text=self.icon, fill=ink, font=font("icon", 20))
            self.create_text(self.w / 2, middle + px(17), text=self.summary, fill=ink, font=font("text", 11),
                             width=room, justify="center")
        else:
            size = 14 if len(self.summary) <= 14 else 12 if self.summary.count("\n") < 4 else 11
            self.create_text(self.w / 2, middle, text=self.summary, fill=ink, font=font("semi", size),
                             width=room, justify="center")


class MediaTile(Drawn):
    def __init__(self, parent, icon, text, command):
        self.icon, self.text, self.selected = icon, text, False
        super().__init__(parent, px(160), px(84), command)
        self.redraw()

    def set_selected(self, selected):
        self._state(selected=selected)

    def draw(self):
        fill, border, ink = (HOVER if self.over else SURFACE), LINE, TEXT
        if self.selected:
            fill, border, ink = ACCENT_BG, ACCENT, ACCENT
        if self.focused:
            border = TEXT
        self.shape(0, 0, self.w, self.h, px(11), fill, border, px(2) if self.focused else px(1))
        self.create_text(self.w / 2, px(31), text=self.icon, fill=ink, font=font("icon", 20))
        self.create_text(self.w / 2, px(62), text=self.text, fill=ink, font=font("text", 12))


class Recorder(Drawn):
    """Velké pole se zkratkou. Klik zapne záznam, další stisk se uloží."""

    def __init__(self, parent, on_start, width=480, height=92):
        self.caps, self.recording, self.message = [], False, ""
        super().__init__(parent, px(width), px(height), on_start)

    def show(self, caps, recording=False, message=""):
        self._state(caps=caps, recording=recording, message=message)

    def draw(self):
        border = ACCENT if self.recording else TEXT if self.focused else LINE_STRONG if self.over else LINE
        fill = ACCENT_BG if self.recording else SURFACE
        self.shape(0, 0, self.w, self.h, px(13), fill, border, px(2) if self.recording or self.focused else px(1))
        middle = self.h / 2
        if self.recording:
            self.create_text(self.w / 2, middle - px(10), text=tr("Stiskni zkratku na klávesnici"), fill=TEXT, font=font("semi", 15))
            self.create_text(self.w / 2, middle + px(15), text=self.message or tr("Esc zruší záznam"), fill=ACCENT, font=font("text", 12))
            return
        if not self.caps:
            self.create_text(self.w / 2, middle, text=tr("Klikni a stiskni zkratku"), fill=MUTED, font=font("text", 14))
            return
        size = 14 if sum(map(len, self.caps)) < 22 else 12
        measure = tkfont.Font(font=font("semi", size)).measure
        x, tall = px(18), px(42)
        for index, cap in enumerate(self.caps):
            if index:
                self.create_text(x + px(9), middle, text="+", fill=FAINT, font=font("text", 13))
                x += px(18)
            wide = max(tall, measure(cap) + px(22))
            self.shape(x, middle - tall // 2, wide, tall, px(8), HOVER, LINE_STRONG, bg=fill)
            self.create_text(x + wide / 2, middle, text=cap, fill=TEXT, font=font("semi", size))
            x += wide
        hint = tr("Změnit")
        if x + px(80) < self.w:
            self.create_text(self.w - px(18), middle, text=hint, anchor="e", fill=TEXT if self.over else MUTED, font=font("text", 13))


class TextBox(tk.Canvas):
    """Textové pole v zaobleném rámečku."""

    def __init__(self, parent, height, face, width=480, **options):
        super().__init__(parent, bg=parent.cget("bg"), bd=0, highlightthickness=0, width=px(width), height=px(height))
        self.text = tk.Text(self, bd=0, highlightthickness=0, relief="flat", bg=SURFACE, fg=TEXT, wrap="word",
                            insertbackground=ACCENT, insertwidth=px(2), selectbackground=LINE_STRONG,
                            selectforeground=TEXT, font=face, **options)
        self._focus = False
        self._window = self.create_window(px(14), px(12), window=self.text, anchor="nw")
        self.bind("<Configure>", self._draw)
        self.text.bind("<FocusIn>", lambda _e: self._set(True))
        self.text.bind("<FocusOut>", lambda _e: self._set(False))

    def _set(self, focus):
        self._focus = focus
        self._draw()

    def _draw(self, _event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < px(40):
            return
        self._image = rounded(w, h, px(13), SURFACE, self.cget("bg"), ACCENT if self._focus else LINE, px(1))
        self.delete("frame")
        self.create_image(0, 0, image=self._image, anchor="nw", tags="frame")
        self.tag_lower("frame")
        self.itemconfigure(self._window, width=w - px(28), height=h - px(24))


class Picker(tk.Toplevel):
    """Rozbalovací seznam s hledáním. groups = [(nadpis, [(popisek, hodnota), …]), …]"""

    def __init__(self, anchor, groups, current, on_pick, search=True):
        super().__init__(anchor, bg=LINE_STRONG)
        self.groups, self.current, self.on_pick = groups, current, on_pick
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        box = tk.Frame(self, bg=SURFACE)
        box.pack(fill="both", expand=True, padx=1, pady=1)
        self.query = tk.StringVar()
        self.entry = None
        if search:
            tk.Label(box, text=tr("Hledat klávesu"), bg=SURFACE, fg=MUTED, font=font("text", 12)).pack(anchor="w", padx=px(12), pady=(px(10), px(2)))
            self.entry = tk.Entry(box, textvariable=self.query, bd=0, bg=RAISED, fg=TEXT, insertbackground=ACCENT,
                                  font=font("text", 14), highlightthickness=px(1), highlightbackground=LINE, highlightcolor=ACCENT)
            self.entry.pack(fill="x", padx=px(12), pady=(0, px(8)), ipady=px(5))
            self.query.trace_add("write", lambda *_a: self.fill())
        self.list = tk.Listbox(box, bd=0, highlightthickness=0, activestyle="none", bg=SURFACE, fg=TEXT, exportselection=False,
                               selectbackground=HOVER, selectforeground=ACCENT, font=font("text", 13), relief="flat")
        self.list.pack(fill="both", expand=True, padx=px(6), pady=(0 if search else px(6), px(6)))
        self.list.bind("<Motion>", lambda e: self.mark(self.list.nearest(e.y)))
        self.list.bind("<ButtonRelease-1>", lambda e: self.pick(self.list.nearest(e.y)))
        for widget in (self, self.list) + ((self.entry,) if self.entry else ()):
            widget.bind("<Escape>", lambda _e: self.close())
            widget.bind("<Return>", lambda _e: self.pick(self.marked))
            widget.bind("<Down>", lambda _e: self.move(1))
            widget.bind("<Up>", lambda _e: self.move(-1))
        count = sum(len(items) + bool(title) for title, items in groups)
        width = max(anchor.winfo_width(), px(280 if search else 200))
        height = px(360) if search else min(px(300), count * px(24) + px(16))
        x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + px(6)
        x = max(0, min(x, self.winfo_screenwidth() - width - px(8)))
        if y + height > self.winfo_screenheight() - px(48):
            y = max(0, anchor.winfo_rooty() - height - px(6))
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.marked = None
        self.fill()
        self.after(10, self._focus)
        self.bind("<FocusOut>", self._lost)

    def _focus(self):
        self.lift()
        (self.entry or self.list).focus_force()

    def _lost(self, _event):
        self.after(50, self._close_if_left)

    def _close_if_left(self):
        if self.winfo_exists():
            try:
                focus = self.focus_get()
            except KeyError:
                focus = None
            if focus is None or not str(focus).startswith(str(self)):
                self.close()

    def fill(self):
        wanted = self.query.get().strip().lower()
        self.rows = []
        self.list.delete(0, "end")
        self.marked = None
        for title, items in self.groups:
            hits = [item for item in items if wanted in item[0].lower()]
            if hits and title:
                self.list.insert("end", f" {title}")
                self.list.itemconfigure("end", foreground=FAINT, selectforeground=FAINT, selectbackground=SURFACE)
                self.rows.append(None)
            for label, value in hits:
                self.list.insert("end", f"   {label}")
                self.rows.append((value,))
        if wanted:  # přesná shoda má přednost: „a“ najde A, ne Backspace
            exact = [i for i, row in enumerate(self.rows) if row and self.list.get(i).strip().lower() == wanted]
        else:
            exact = [i for i, row in enumerate(self.rows) if row and row[0] == self.current]
        usable = [i for i, row in enumerate(self.rows) if row]
        if exact or usable:
            self.mark((exact or usable)[0])
            self.list.see(self.marked)

    def mark(self, index):
        if 0 <= index < len(self.rows) and self.rows[index]:
            self.marked = index
            self.list.selection_clear(0, "end")
            self.list.selection_set(index)

    def move(self, by):
        index = -1 if self.marked is None else self.marked
        while 0 <= index + by < len(self.rows):
            index += by
            if self.rows[index]:
                self.mark(index)
                self.list.see(index)
                break
        return "break"

    def pick(self, index):
        if index is not None and 0 <= index < len(self.rows) and self.rows[index]:
            value = self.rows[index][0]
            self.close()
            self.on_pick(value)
        return "break"

    def close(self):
        if self.winfo_exists():
            self.destroy()
