#!/usr/bin/env python3
"""mobys.py [RADIUS] [--class C,...] [--all]: the mobys of the running game near Ratchet.

One line per moby of the table [0xa390a0]..[0xa390a4] (0x100 bytes each): its address, class
+0xa6, distance from Ratchet, position +0x10, scale +0x2c, state +0x20, bounding radius +0xc (a float) / 1024
(the notes' reading), update +0x74 (its descriptor), damage slot +0xa4. Mobys with state >= 0x80
are dead or unused and left out unless --all.
"""
import argparse
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live  # noqa: E402

MOBY_ARRAY = 0xA390A0
HERO = 0x969CE0


def table():
    first, end = struct.unpack(">II", live.read(MOBY_ARRAY, 8))
    return first, end


def mobys(include_dead=False):
    first, end = table()
    data = b""
    for at in range(first, end, 0x4000):                    # the command channel reads in chunks
        data += live.read(at, min(0x4000, end - at))
    out = []
    for i in range(0, len(data), 0x100):
        m = data[i:i + 0x100]
        state = m[0x20]
        if state >= 0x80 and not include_dead:
            continue
        out.append(dict(addr=first + i, cls=struct.unpack_from(">H", m, 0xA6)[0], pos=struct.unpack_from(">3f", m, 0x10),
                        scale=struct.unpack_from(">f", m, 0x2C)[0], state=state,
                        radius=struct.unpack_from(">f", m, 0xC)[0] / 1024,
                        update=struct.unpack_from(">I", m, 0x74)[0], slot=m[0xA4], raw=m))
    return out


def hero_pos():
    return struct.unpack(">3f", live.read(HERO + 0x80, 12))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("radius", nargs="?", type=float, default=30.0)
    ap.add_argument("--class", dest="cls", default="")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    want = {int(c, 16) for c in args.cls.split(",") if c}
    hx, hy, hz = hero_pos()
    rows = []
    for m in mobys(args.all):
        d = math.dist((hx, hy, hz), m["pos"])
        if d <= args.radius and (not want or m["cls"] in want):
            rows.append((d, m))
    print(f"hero at ({hx:.2f}, {hy:.2f}, {hz:.2f}); table {table()[0]:#x}..{table()[1]:#x}")
    for d, m in sorted(rows, key=lambda r: r[0]):
        x, y, z = m["pos"]
        print(f"{m['addr']:#x} class {m['cls']:#5x} d {d:6.2f} pos ({x:8.2f}, {y:8.2f}, {z:7.2f}) scale {m['scale']:.4f} "
              f"state {m['state']:#04x} r {m["radius"]:.3f} update {m['update']:#x} slot {m['slot']:#x}")


if __name__ == "__main__":
    main()
