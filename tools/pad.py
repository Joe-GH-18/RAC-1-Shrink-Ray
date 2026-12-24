#!/usr/bin/env python3
"""pad.py BUTTON[+BUTTON...] [...]: press buttons in a running game through the Shrink Ray's test
input (shrinkray/frame.py sr_pad: STATE S_TEST_HELD held, S_TEST_PRESS_N reads counted as pressed),
via tools/peek.py. Nothing outside the game sees the presses (no pad device, no keys).
Taken over from Boxbreaker's tools/armorpad.py.

Buttons: cross circle square triangle start select l1 r1 l2 r2 l3 r3 up down left right stick (left
stick forward), joined by + for a chord, :READS for how many pad reads it counts as newly pressed
(1 by default, for the menus; Ratchet's moves want about 4), @SECONDS for how long it is held;
"wait:SECONDS" pauses.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from shrinkray.game import STATE  # noqa: E402
from shrinkray.layout import S_TEST_HELD, S_TEST_PRESS_N  # noqa: E402

HELD, PRESS_N = STATE + S_TEST_HELD, STATE + S_TEST_PRESS_N
BITS = dict(l2=0x1, r2=0x2, l1=0x4, r1=0x8, triangle=0x10, circle=0x20, cross=0x40, square=0x80,
            select=0x100, l3=0x200, r3=0x400, start=0x800, up=0x1000, right=0x2000, down=0x4000, left=0x8000,
            stick=0x10000)
PRESS_READS = 1
HOLD = 0.15


def peek(*commands):
    out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "peek.py"), ",".join(commands)],
                         capture_output=True, text=True).stdout
    if "done" not in out:
        sys.exit("no answer from tools/trace.py")
    return out


def bits_of(names):
    bits = 0
    for name in names.split("+"):
        bits |= BITS[name]
    return bits


def hold(names, reads=0):
    """Hold buttons until release() (reads: pad reads they count as newly pressed)."""
    peek(f"w {HELD:x} {bits_of(names):08x}", f"w {PRESS_N:x} {reads:08x}")


def release():
    peek(f"w {HELD:x} 00000000", f"w {PRESS_N:x} 00000000")


def press(names, seconds=HOLD):
    """names: BUTTON[+BUTTON...][:READS][@SECONDS]."""
    names, _, held = names.partition("@")
    if held:
        seconds = float(held)
    names, _, reads = names.partition(":")
    hold(names, int(reads or PRESS_READS))
    time.sleep(seconds)
    release()
    time.sleep(0.25)


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        if arg.startswith("wait:"):
            time.sleep(float(arg[5:]))
        else:
            press(arg)
