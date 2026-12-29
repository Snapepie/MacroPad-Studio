# MacroPad Studio

A small six-key macropad you can build yourself, and the Windows app that configures it. The hardware is a Raspberry Pi Pico in a 3D-printed case. You choose in the app what each key does, click one button, and the macropad works as an ordinary USB keyboard with no driver.

![Render of the macropad in three colour variants](docs/images/render.png)

*Design render. The knob and the three LEDs are part of the case design, but the current firmware doesn't use them.*

## Contents

- [What it can do](#what-it-can-do)
- [3D printing files and drawing](#3d-printing-files-and-drawing)
- [Installation](#installation)
- [Using the app](#using-the-app)
- [How it works](#how-it-works)
- [Known limits](#known-limits)
- [Repository layout](#repository-layout)
- [Development](#development)
- [License](#license)

**Want to build one?** The [build guide](docs/BUILD.md) covers parts, printing, wiring and first start.

## What it can do

- **Six keys on two layers**, so twelve actions in total. Hold **A + C** for 3 seconds on the macropad to switch layers.
- **Shortcuts:** any key with any combination of Ctrl, Shift, Alt and Win, including the right-hand ones.
- **Text:** types a piece of text, including Enter and Backspace.
- **Media:** play/pause, previous and next track, mute, volume up and down.
- **English and Czech:** switch the language at the top of the window.
- **Diagnostics:** shows live which key the macropad has registered, which helps to find a bad solder joint.

The actions are stored on the Pico itself. Once uploaded, they also work on a computer without the app.

## 3D printing files and drawing

- **[macropad-print.stl](hardware/macropad-print.stl):** ready to print. It has the three parts you need (case, front panel and lid) laid flat side by side. They take up 146 × 94 mm on the print bed. GitHub shows the model in 3D when you open the link.
- **[Separate parts](hardware/stl):** the same parts one by one, plus optional extras.
- **[Drawing with dimensions](hardware/macropad-drawing.pdf):** the lid in PDF, which also gives the outer size of the case.
- **[STEP model](hardware/macropad-case.step):** for editing in a CAD program.

The [build guide](docs/BUILD.md#2-print-the-case) has printing tips.

## Installation

You need Windows and a macropad with CircuitPython on it ([build guide, step 5](docs/BUILD.md#5-install-circuitpython)).

1. Download `MacroPadStudio.exe` from the [latest release](https://github.com/Snapepie/MacroPad-Studio/releases/latest).
2. Run it. There is nothing else to install.

The file is not digitally signed, so Windows may warn you about an unknown publisher the first time. To continue, choose **More info** and then **Run anyway**.

## Using the app

![A key set to a media action](docs/images/app-media.png)

To set up a key:

1. Connect the macropad over USB. The app finds it on its own.
2. Pick a layer and a key on the left. The on-screen keys show what they do.
3. On the right, choose the type of action:
   - **Shortcut:** click the field and press the shortcut, or put it together with the buttons below.
   - **Text:** write what the key should type. A new line means Enter, and **Insert ⌫ Backspace** adds a Backspace.
   - **Media:** click a tile.
4. Click **Upload to Pico**. The Pico restarts with the new actions.

Changes are saved on the computer as you make them, but the macropad only gets them when you upload. **Undo changes** returns a key to how it was when you selected it.

![A key set to a shortcut](docs/images/app-shortcut.png)

### Language

Switch between Czech (**CZ**) and English (**EN**) at the top of the window. The app changes straight away and remembers your choice. On the first start it uses Czech if Windows has Czech or Slovak regional settings, and English otherwise.

### Layer names

You can give the layers your own names. Close the app, open `%APPDATA%\MacroPadStudio\profil.json` in a text editor and add this line after the first `{`:

```json
  "layer_names": ["Work", "Games"],
```

### Diagnostics

![Diagnostics with a pressed key lit up](docs/images/app-diagnostics.png)

Click **Diagnostics**, then **Connect**, and press keys on the macropad. Each registered key lights up on screen. Only one program can use the serial port at a time, so close Thonny or any other serial monitor first. If the app can't find the port, choose it by hand next to the **Connect** button.

## How it works

```mermaid
flowchart LR
    A[You edit a key] --> B[Profile in APPDATA]
    B --> C[App generates code.py]
    C -->|Upload| D[CIRCUITPY drive]
    D --> E[Pico scans the keys]
    E -->|USB HID| F[Any computer]
```

- **Profile:** your actions are saved in `%APPDATA%\MacroPadStudio\profil.json`. The app doesn't access the internet.
- **Upload:** the app turns the profile into a complete CircuitPython program and writes it as `code.py` to the drive named `CIRCUITPY`. The previous file is kept there as `code.py.bak`. Uploading replaces `code.py`, so any edits you made to it by hand are lost from the active file.
- **Firmware:** the Pico drives one row at a time and reads the three columns. A newly pressed key runs its action once; holding it doesn't repeat it.
- **Layers:** the Pico's on-board LED is on when layer 2 is active. The macropad always starts on layer 1. Press **A** and **C** and their own actions run first, before the layer changes.

## Known limits

- **Keyboard layout:** the Pico sends key positions of the US layout. On a computer with another layout, text can come out differently. For example, a Czech layout swaps Y and Z and types accented letters instead of digits. The app names keys after your Windows layout, so shortcuts are easier to get right than text.
- **Text without accents:** only basic (ASCII) characters can be typed.
- **Knob and LEDs:** the case has room for them, but neither the firmware nor the app supports them yet.
- **Tested setup:** Windows 11, a Raspberry Pi Pico and CircuitPython 7.2.3. Other versions and boards are untested.

## Repository layout

| Folder | Contents |
| --- | --- |
| [`app`](app) | Source of the Windows app (Python, Tkinter) |
| [`firmware`](firmware) | `code.py` with the default actions, ready to copy to the Pico |
| [`hardware`](hardware) | STL files for printing, a STEP model for editing, a drawing with dimensions, and the original exports |
| [`docs`](docs) | Build guide and images |
| [`tests`](tests) | Automated checks |

## Development

The app is developed on Python 3.13. Its only dependency is pyserial, which is used for diagnostics.

```powershell
git clone https://github.com/Snapepie/MacroPad-Studio.git
cd MacroPad-Studio
python -m pip install -r app/requirements.txt
python app/macropad_studio.py
```

Run the tests:

```powershell
python -m unittest discover tests
```

Build the `.exe` into `dist`:

```powershell
python -m pip install pyinstaller
python -m PyInstaller app/MacroPadStudio.spec
```

If you change the generated firmware or the default actions, regenerate `firmware/code.py` too. A test checks that they match.

## License

The project is licensed under the [GNU General Public License v3.0](LICENSE).

The LEDs shown in the render come from [LED 3mm - 5mm + Holders](https://www.thingiverse.com/thing:3117990) by Atiesh (CC BY-NC). That model, the keycaps, the knob and the USB connector are not included in this repository.
