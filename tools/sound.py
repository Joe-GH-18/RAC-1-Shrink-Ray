#!/usr/bin/env python3
"""sound.py N [N...]: play a sound in the running game, one after the other (2 s apart), for choosing
the mod's sounds by ear. N is Ratchet's sound definition (0..63), or smK for Size Matters' sound K of
the mod's bank (shrinkray/audio.py SOUNDS). The rules (R_SND_*) take the value printed: set them with
build.py's rules or patch.py --set R_SND_STOMP=VALUE. Through the state block (S_SND_TEST), tools/trace.py."""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import live  # noqa: E402
from shrinkray.audio import OURS, SOUNDS  # noqa: E402
from shrinkray.game import STATE  # noqa: E402
from shrinkray.layout import S_SND_TEST  # noqa: E402

for n in sys.argv[1:]:
    value = OURS + int(n[2:]) if n.startswith("sm") else int(n) + 1
    live.write(STATE + S_SND_TEST, struct.pack(">I", value))
    name = SOUNDS[value - OURS][1] if value >= OURS else f"Ratchet's definition {n}"
    print(f"played {name} (rule value {value})")
    time.sleep(2)
