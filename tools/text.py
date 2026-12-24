#!/usr/bin/env python3
"""text.py ID [ID...] | --find WORD: the game's strings by text id (table [0xa1a800], 16-byte entries
{string, id, -1, 0}, their number at 0x7208b0), read from the running game."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live  # noqa: E402

TEXT_TABLE, TEXT_COUNT = 0xA1A800, 0x7208B0


def entries():
    """{id: string address} of the running game's text table."""
    table, count = live.u32(TEXT_TABLE), live.u32(TEXT_COUNT)
    raw = b""
    for at in range(0, count * 16, 0x4000):
        raw += live.read(table + at, min(0x4000, count * 16 - at))
    return {tid: p for p, tid in (struct.unpack_from(">II", raw, i * 16) for i in range(count))}


def string(address):
    return live.read(address, 0x400).split(b"\0")[0].decode("latin1")


def strings():
    """{id: string} of all entries (the game's lie together; others, as the mod's, are read alone)."""
    e = entries()
    pointers = sorted(e.values())
    lo, hi = pointers[len(pointers) // 10], pointers[-len(pointers) // 10] + 0x400   # the game's block
    blob = b""
    for at in range(lo, hi, 0x4000):
        blob += live.read(at, min(0x4000, hi - at))
    return {tid: blob[p - lo:].split(b"\0")[0].decode("latin1") if lo <= p < hi - 0x400 else string(p)
            for tid, p in e.items()}


if __name__ == "__main__":
    if sys.argv[1] != "--find":
        e = entries()
        for a in sys.argv[1:]:
            tid = int(a, 16)
            print(f"{tid:#x}: {string(e[tid]) if tid in e else None!r} (at {e.get(tid, 0):#x})")
        sys.exit()
    s = strings()
    if sys.argv[1] == "--find":
        for tid, text in sorted(s.items()):
            if sys.argv[2].lower() in text.lower():
                print(f"{tid:#x}: {text!r}")
    else:
        for a in sys.argv[1:]:
            print(f"{int(a, 16):#x}: {s.get(int(a, 16))!r}")
