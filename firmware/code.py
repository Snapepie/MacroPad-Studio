import time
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
    print(f"Akce: {pos} | Vrstva: {layer}")
    if layer == 0:
        if pos == (0, 0):
            consumer_control.send(ConsumerControlCode.SCAN_PREVIOUS_TRACK)
        elif pos == (0, 1):
            consumer_control.send(ConsumerControlCode.PLAY_PAUSE)
        elif pos == (0, 2):
            consumer_control.send(ConsumerControlCode.SCAN_NEXT_TRACK)
        elif pos == (1, 0):
            consumer_control.send(ConsumerControlCode.VOLUME_DECREMENT)
        elif pos == (1, 1):
            consumer_control.send(ConsumerControlCode.MUTE)
        elif pos == (1, 2):
            consumer_control.send(ConsumerControlCode.VOLUME_INCREMENT)
    elif layer == 1:
        if pos == (0, 0):
            keyboard.send(Keycode.LEFT_CONTROL, Keycode.C)
        elif pos == (0, 1):
            keyboard.send(Keycode.LEFT_CONTROL, Keycode.V)
        elif pos == (0, 2):
            keyboard.send(Keycode.LEFT_CONTROL, Keycode.X)
        elif pos == (1, 0):
            keyboard.send(Keycode.LEFT_CONTROL, Keycode.A)
        elif pos == (1, 1):
            keyboard.send(Keycode.LEFT_CONTROL, Keycode.S)
        elif pos == (1, 2):
            keyboard.send(Keycode.LEFT_CONTROL, Keycode.F)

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
