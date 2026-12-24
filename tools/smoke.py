#!/usr/bin/env python3
"""smoke.py: is the Shrink Ray running in the game tools/trace.py is attached to?

Reads the mod's state block twice, half a second apart: S_MAGIC must be 'SRAY' and both frame
counters (the once-a-frame entry and the end-of-frame entry) must have moved. Then the test input:
it holds L1 for a moment and reads PAD's held word back. Exit 0 when all of it holds.
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import live  # noqa: E402
import pad  # noqa: E402
from shrinkray.game import PAD, STATE  # noqa: E402
from shrinkray.layout import MAGIC, S_FRAMES, S_HUD_FRAMES, S_MAGIC  # noqa: E402


def counters():
    block = live.read(STATE, 0x10)
    return struct.unpack_from(">I", block, S_MAGIC)[0], struct.unpack_from(">I", block, S_FRAMES)[0], struct.unpack_from(">I", block, S_HUD_FRAMES)[0]


def main():
    magic, frames, hud = counters()
    time.sleep(0.5)
    magic2, frames2, hud2 = counters()
    ok = magic2 == MAGIC and frames2 > frames and hud2 > hud
    print(f"magic {magic2:#010x} ({'SRAY' if magic2 == MAGIC else 'not the mod'}), frames {frames} -> {frames2}, "
          f"end-of-frame {hud} -> {hud2}")
    pad.hold("l1")
    time.sleep(0.2)
    held = live.u32(PAD + 0xA0)
    pad.release()
    print(f"test input: PAD held {held:#x} with L1 (0x4) held through the test input")
    ok = ok and held & 4
    print("smoke: OK" if ok else "smoke: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
