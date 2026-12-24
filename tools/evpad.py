#!/usr/bin/env python3
"""evpad.py BUTTON [...]: press buttons on the real controller's evdev node (Boxbreaker's
tools/ingame.py way), for RPCS3's own overlays (the save list) when RPCS3 runs with the user's
controller config. Buttons: cross circle square triangle start select l1 r1 down up; wait:SECONDS."""
import struct
import sys
import time

NODE = "/dev/input/by-id/usb-8BitDo_8BitDo_Ultimate_2C_Wireless_Controller_49CD7200C8-event-joystick"
KEYS = {"cross": 0x130, "circle": 0x131, "square": 0x133, "triangle": 0x134, "l1": 0x136, "r1": 0x137,
        "select": 0x13A, "start": 0x13B}
HAT = {"down": (0x11, 1), "up": (0x11, -1)}


def press(name, hold=0.15):
    with open(NODE, "wb", buffering=0) as pad:
        def event(kind, code, value):
            now = time.time()
            pad.write(struct.pack("llHHi", int(now), int(now % 1 * 1e6), kind, code, value))
        for down in (1, 0):
            if name in HAT:
                event(3, HAT[name][0], HAT[name][1] * down)
            else:
                event(1, KEYS[name], down)
            event(0, 0, 0)
            time.sleep(hold if down else 0.2)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        if arg.startswith("wait:"):
            time.sleep(float(arg[5:]))
        else:
            press(arg)
