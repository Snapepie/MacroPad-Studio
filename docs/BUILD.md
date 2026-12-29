# Build guide

This guide takes you from parts to a working macropad. You need basic soldering skills and access to a 3D printer.

- [1. Get the parts](#1-get-the-parts)
- [2. Print the case](#2-print-the-case)
- [3. Wire the keys](#3-wire-the-keys)
- [4. Put it together](#4-put-it-together)
- [5. Install CircuitPython](#5-install-circuitpython)
- [6. Upload your actions](#6-upload-your-actions)
- [Troubleshooting](#troubleshooting)

## 1. Get the parts

| Part | Quantity | Notes |
| --- | --- | --- |
| Raspberry Pi Pico | 1 | Without pin headers, so that it fits under the switches |
| MX-style mechanical switches | 6 | The cutouts are 14 × 14 mm |
| MX keycaps, 1u | 6 | |
| 1N4148 diodes | 6 | One per switch |
| Thin stranded wire | about 1 m | |
| USB data cable | 1 | A charge-only cable won't work |
| Short USB extension or USB socket on wires | 1 | See the [note about the USB opening](#usb-opening) |
| 2 mm self-tapping screws, countersunk | 4 | About 10 mm long. The lid has 2 mm holes |
| Glue | | To hold the front panel in the case |

**Tools:** 3D printer, soldering iron and solder, wire strippers, side cutters, small screwdriver. A multimeter helps a lot.

The knob and LEDs from the render are optional and only decorative for now, because the firmware doesn't support them. The case has a 6 mm knob hole and three 5 mm LED holes.

## 2. Print the case

![The three main parts of the case](images/case-parts.png)

*An earlier version of the design. The printed parts differ in details.*

The finished case measures 48 × 93.4 × 22.5 mm without keycaps. All files are in millimetres.

**The quickest way:** print [`macropad-print.stl`](../hardware/macropad-print.stl). It contains all three parts you need, laid flat side by side, and takes up 146 × 94 mm on the print bed. To print the parts one at a time, or in different colours, use the separate files below.

**Always needed**

| File | Size (mm) | What it is |
| --- | --- | --- |
| [`case.stl`](../hardware/stl/case.stl) | 48 × 93.4 × 16 | Outer frame with the USB opening |
| [`front-panel.stl`](../hardware/stl/front-panel.stl) | 38 × 83.4 × 5 | Holds the switches, the knob and the LEDs |
| [`lid.stl`](../hardware/stl/lid.stl) | 48 × 93.4 × 6.5 | Bottom cover with screw holes |

**Extras**

| File | Size (mm) | What it is |
| --- | --- | --- |
| [`knob-filler.stl`](../hardware/stl/knob-filler.stl) | 14 × 7.9 × 5 | Fills part of the opening for the knob |
| [`knob-ring.stl`](../hardware/stl/knob-ring.stl) | 14 × 14 × 2.5 | Insert with a 6 mm hole for the knob shaft |
| [`support-frame.stl`](../hardware/stl/support-frame.stl) | 38 × 85 × 2 | Ledge under the front panel. It is 1.6 mm longer than the inside of the case, so trim it before gluing |
| [`flat-plate.stl`](../hardware/stl/flat-plate.stl) | 38 × 83.4 × 1.25 | Thin plate with seven switch cutouts, an alternative to experiment with |

To change the design, open [`macropad-case.step`](../hardware/macropad-case.step) in any CAD program. It contains the parts above, some of them more than once, laid out side by side. The original exports from Shapr3D are in [`hardware/original`](../hardware/original). They contain every part in one file, some more than once or standing upright, so they are not meant for printing directly.

### Drawing with dimensions

The drawing shows the lid. The case has the same outline and wall thickness. Click the image to open the [PDF](../hardware/macropad-drawing.pdf).

[![Drawing of the lid with dimensions in millimetres](images/drawing.png)](../hardware/macropad-drawing.pdf)

### Printing tips


- PLA or PETG with 0.2 mm layers is a sensible starting point.
- The files are already laid flat. Print the front panel with its flat side down.
- The front panel is exactly as big as the inside of the case, with no clearance. Depending on your printer, sand its edges or print it at about 99.5 % in X and Y.
- The panel is 2 mm thick around the switches. Switches clip best into 1.5 mm, so yours may need a drop of glue.

## 3. Wire the keys

The keys form a grid of two rows and three columns:

```
A  B  C      row 1
D  E  F      row 2
```

![Wiring diagram](images/wiring.svg)

| Line | Pico pin | Keys |
| --- | --- | --- |
| Row 1 | GP8 (pin 11) | A, B, C |
| Row 2 | GP9 (pin 12) | D, E, F |
| Column 1 | GP2 (pin 4) | A, D |
| Column 2 | GP3 (pin 5) | B, E |
| Column 3 | GP5 (pin 7) | C, F |

Column 3 uses **GP5**, not GP4. No resistors are needed, because the firmware turns on the ones inside the Pico.

1. Push the switches into the front panel, all facing the same way.
2. Solder a diode to one pin of each switch. The end **with the stripe** goes to the switch.
3. Join the free diode ends of A, B and C with a wire, and connect it to GP8. Do the same for D, E and F with GP9.
4. Join the other pins in columns: A with D to GP2, B with E to GP3, C with F to GP5.
5. Insulate anything that could touch.

> [!WARNING]
> Don't leave out the diodes. Without them, pressing two keys in the same column, such as A and D, connects two Pico outputs directly to each other. That can damage the Pico.

Before closing the case, check with a multimeter in diode mode: with the red probe on the row wire and the black probe on the column wire, you should get a reading only while the key is pressed.

## 4. Put it together

Finish [step 5](#5-install-circuitpython) and test all the keys before you glue anything.

1. Place the front panel in the case from below, about 1 mm under the top edge, and glue it. Underneath, there is then about 15 mm of space down to the lid.
2. Lay the Pico under the switches and insulate it from their pins.
3. Bring the USB connection to the opening in the side of the case and fix it in place.
4. Mark the screw positions through the lid. The case has no screw holes of its own, so drill four 1.5 mm pilot holes.
5. Screw on the lid and fit the keycaps.

### USB opening

The opening is 8.8 × 3 mm and sits in the long side of the case. The Pico is 51 mm long and the inside is only 38 mm wide, so the Pico can't face the opening with its own connector. Use a short USB extension or a socket wired to the Pico. The opening will probably need filing to fit your part.

## 5. Install CircuitPython

1. Download the `.uf2` file for the Pico from [circuitpython.org](https://circuitpython.org/board/raspberry_pi_pico/).
2. Hold **BOOTSEL** on the Pico while plugging it in. A drive named `RPI-RP2` appears.
3. Copy the `.uf2` file onto it. The Pico restarts and shows up as `CIRCUITPY`.
4. Download the [CircuitPython library bundle](https://circuitpython.org/libraries) for the **same major version**, and copy the `adafruit_hid` folder from its `lib` folder into `lib` on the `CIRCUITPY` drive.
5. Copy [`firmware/code.py`](../firmware/code.py) to the `CIRCUITPY` drive.

The drive should now look like this:

```
CIRCUITPY
├── code.py
└── lib
    └── adafruit_hid
```

The original macropad runs CircuitPython 7.2.3. The firmware only uses basic features, but newer versions haven't been tested.

The default actions are:

| Key | Layer 1 | Layer 2 |
| --- | --- | --- |
| A | Previous track | Ctrl + C |
| B | Play / pause | Ctrl + V |
| C | Next track | Ctrl + X |
| D | Volume down | Ctrl + A |
| E | Mute | Ctrl + S |
| F | Volume up | Ctrl + F |

## 6. Upload your actions

Download MacroPad Studio, set up your keys and upload them. The [README](../README.md#using-the-app) explains how.

## Troubleshooting

Open diagnostics in the app (**Diagnostics**, then **Connect**) and press every key. What fails together points to the cause:

| Not working | Check |
| --- | --- |
| One key | Its switch, diode and solder joints. The diode may be the wrong way round |
| A, B and C | The wire to GP8 |
| D, E and F | The wire to GP9 |
| A and D | The wire to GP2 |
| B and E | The wire to GP3 |
| C and F | The wire to GP5 |
| All keys | `adafruit_hid` is in `lib`, and its version matches CircuitPython |

To find out whether a switch is faulty, briefly bridge its two pins with a wire. If the key then lights up in diagnostics, the switch or its joint is bad. If it doesn't, look at the diode and the wires. Unplug USB before you solder.

**A key is registered, but nothing happens:** media keys need a player that is open. For shortcuts and text, check the [keyboard layout note](../README.md#known-limits).

**The `CIRCUITPY` drive doesn't appear:** try another USB cable. Many cables only charge.
