"""Translations. Czech texts in the source are the keys; English is looked up here."""
from __future__ import annotations

import ctypes
import os

LANGUAGES = [("CZ", "cs"), ("EN", "en")]
language = "en"

ENGLISH = {
    # keys and modifiers
    "Pravý Ctrl": "Right Ctrl", "Pravý Shift": "Right Shift", "Mezerník": "Space",
    "Šipka ↑": "Arrow ↑", "Šipka ↓": "Arrow ↓", "Šipka ←": "Arrow ←", "Šipka →": "Arrow →",
    "Písmena": "Letters", "Číslice": "Digits", "F klávesy": "F keys", "Navigace": "Navigation",
    "Numerická klávesnice": "Numeric keypad", "Symboly": "Symbols",
    # media
    "Přehrát / pauza": "Play / pause", "Předchozí skladba": "Previous track", "Další skladba": "Next track",
    "Ztlumit": "Mute", "Snížit hlasitost": "Volume down", "Zvýšit hlasitost": "Volume up",
    "Bez akce": "No action",
    # main window
    "Vrstva {}": "Layer {}",
    "Diagnostika": "Diagnostics", "Zpět k nastavení": "Back to settings",
    "Spouštět s Windows": "Start with Windows", "Nahrát do Pica": "Upload to Pico",
    "Na makropadu přepneš vrstvu podržením A + C na 3 sekundy.": "To switch layers on the macropad, hold A + C for 3 seconds.",
    "Tlačítko {}": "Key {}", "Vrátit změny": "Undo changes",
    "Zkratka": "Shortcut", "Text": "Text", "Multimédia": "Media",
    # shortcut
    "Nebo ji poskládej ručně": "Or put it together yourself",
    "Vybrat klávesu": "Choose a key", "Klávesa: {}": "Key: {}", "Hledat klávesu": "Search keys",
    "Stiskni zkratku na klávesnici": "Press the shortcut on your keyboard",
    "Esc zruší záznam": "Esc cancels recording", "Klikni a stiskni zkratku": "Click and press a shortcut",
    "Změnit": "Change",
    "Tuhle klávesu makropad neumí, zkus jinou": "The macropad can't send this key, try another one",
    # text
    "Co má tlačítko napsat": "What the key should type",
    "Vložit ⌫ Backspace": "Insert ⌫ Backspace", "Nový řádek = Enter": "New line = Enter",
    "Lomítko / posílat z numerické klávesnice": "Send slash / from the numeric keypad",
    "Pico neumí napsat: {}  Použij znaky bez diakritiky.": "The Pico can't type: {}  Use plain characters without accents.",
    "Pico píše podle anglického rozložení. S českou klávesnicí ve Windows se prohodí Z a Y a místo číslic vyjde +ěščřžýáí.":
        "The Pico types using the US layout. If Windows uses another keyboard layout, some characters may come out differently.",
    # Pico
    "Pico připojeno ({})": "Pico connected ({})", "Pico není připojeno": "Pico not connected",
    "Změny se ukládají v počítači. Pro nahrání připoj Pico.": "Changes are saved on this computer. Connect the Pico to upload.",
    "V Picu je aktuální nastavení": "The Pico is up to date", "Změny čekají na nahrání": "Changes not uploaded yet",
    "Pico nebylo nalezeno. Připoj ho a zkus to znovu.": "Pico not found. Connect it and try again.",
    "Nahrání se nepovedlo: {}": "Upload failed: {}",
    "Nahráno, makropad je připravený": "Uploaded, the macropad is ready",
    "Profil se nepodařilo uložit: {}": "Couldn't save the profile: {}",
    "Spouštění s Windows nejde změnit: {}": "Couldn't change starting with Windows: {}",
    # diagnostics
    "Připoj se k Picu a mačkej tlačítka. Stisknuté se vlevo rozsvítí.": "Connect to the Pico and press keys. Each one lights up on the left.",
    "Připojit": "Connect", "Odpojit": "Disconnect", "Odpojeno.": "Disconnected.",
    "Port: {}": "Port: {}", "automaticky": "automatic", "Automaticky": "Automatic",
    "Chybí pyserial. Nainstaluj ho příkazem: py -m pip install pyserial": "pyserial is missing. Install it with: py -m pip install pyserial",
    "Port Pica se nepodařilo poznat. Vyber ho ručně vedle tlačítka Připojit.": "Couldn't find the Pico's port. Choose it next to the Connect button.",
    "Čtu výpisy z {}": "Reading messages from {}",
    "Port nejde otevřít nebo se odpojil: {}": "The port can't be opened or was disconnected: {}",
    "Tlačítko {} | {}": "Key {} | {}",
    "Makropad je připravený": "The macropad is ready",
    "Chyba v makropadu: {}": "Macropad error: {}",
}


def system_language():
    """Čeština pro české a slovenské Windows, jinak angličtina."""
    if os.name != "nt":
        return "en"
    name = ctypes.create_unicode_buffer(85)
    ctypes.windll.kernel32.GetUserDefaultLocaleName(name, len(name))
    return "cs" if name.value[:2] in ("cs", "sk") else "en"


def set_language(code):
    global language
    language = code if code in ("cs", "en") else system_language()


def tr(text, *values):
    if language == "en":
        text = ENGLISH.get(text, text)
    return text.format(*values) if values else text
