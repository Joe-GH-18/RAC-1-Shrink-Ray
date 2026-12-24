#!/usr/bin/env python3
"""fit.py: move, turn and size the Shrink Ray in Ratchet's hand while the game runs (under
tools/trace.py), through the tune block of shrinkray/held.py (TUNE in rw2).

Interactive (in a terminal), one key each:
    w / s   up / down             a / d   to his left / right       r / f   forward / back
    i / k   barrel up / down      j / l   barrel left / right       u / o   roll
    + / -   bigger / smaller      [ / ]   steps smaller / bigger
    0       back to the build's values      p   print the values      x   quit (prints them)
Or as commands: fit.py up 0.02 | down | left | right | forward | back | pitch 5 | yaw 5 | roll 5 |
size 1.1 (times) | reset | show
The values printed are what shrinkray/held.py's TUNE_DEFAULT takes.
"""
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import live  # noqa: E402
from shrinkray import held  # noqa: E402

FMT = ">f3f9f"


def tune_address():
    import json
    with open(os.path.join(HERE, "..", "build", "addresses.json")) as f:
        return int(json.load(f)["data"]["sr_tune"], 16)


TUNE = tune_address()


def get():
    v = struct.unpack(FMT, live.read(TUNE, struct.calcsize(FMT)))
    return v[0], list(v[1:4]), [list(v[4:7]), list(v[7:10]), list(v[10:13])]


def put(scale, offset, fix):
    live.write(TUNE, struct.pack(FMT, scale, *offset, *(x for row in fix for x in row)))


def turn(fix, axis, degrees):
    """The gun turned about its own axis (0 x, 1 y, 2 z): its rows mixed among themselves."""
    t = math.radians(degrees)
    c, s = math.cos(t), math.sin(t)
    a, b = [(1, 2), (2, 0), (0, 1)][axis]
    ra, rb = fix[a], fix[b]
    fix[a] = [c * x + s * y for x, y in zip(ra, rb)]
    fix[b] = [-s * x + c * y for x, y in zip(ra, rb)]


# the host's rows: 0 his up, 1 backwards, 2 his right (NOTES.md, Phase 1)
MOVES = {"up": (0, 1), "down": (0, -1), "back": (1, 1), "forward": (1, -1), "right": (2, 1), "left": (2, -1)}
TURNS = {"pitch": (0, 1), "yaw": (1, 1), "roll": (2, 1)}


def apply(cmd, amount, state):
    scale, offset, fix = state
    if cmd in MOVES:
        axis, sign = MOVES[cmd]
        offset[axis] += sign * amount
    elif cmd in TURNS:
        turn(fix, TURNS[cmd][0], amount)
    elif cmd == "size":
        scale *= amount
    elif cmd == "reset":
        d = held.TUNE_DEFAULT
        scale, offset, fix = d["scale"], list(d["offset"]), [list(r) for r in d["fix"]]
    return scale, offset, fix


def show(state):
    scale, offset, fix = state
    print(f"\r\nsize {scale * held.HOST_SCALE:.3f} (scale {scale:.4f})  offset up/back/right "
          f"{offset[0]:+.3f} {offset[1]:+.3f} {offset[2]:+.3f}\r")
    print("TUNE_DEFAULT = dict(scale=%.4f, offset=(%.3f, %.3f, %.3f), fix=(%s))\r" % (
        scale, *offset, ", ".join("(%.4f, %.4f, %.4f)" % tuple(r) for r in fix)))


KEYS = {"w": ("up", 1), "s": ("down", 1), "a": ("left", 1), "d": ("right", 1), "r": ("forward", 1), "f": ("back", 1),
        "i": ("pitch", -1), "k": ("pitch", 1), "j": ("yaw", 1), "l": ("yaw", -1), "u": ("roll", 1), "o": ("roll", -1)}


def interactive():
    import termios
    import tty
    state, step = get(), 0.02
    print(__doc__.split("Or as commands")[0])
    show(state)
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        while True:
            k = sys.stdin.read(1)
            if k in ("x", "\x03", "q"):
                break
            if k in KEYS:
                cmd, sign = KEYS[k]
                state = apply(cmd, sign * (step if cmd in MOVES else step * 250), state)
            elif k in "+=":
                state = apply("size", 1 + step * 2.5, state)
            elif k == "-":
                state = apply("size", 1 / (1 + step * 2.5), state)
            elif k == "[":
                step = max(step / 2, 0.0025)
            elif k == "]":
                step = min(step * 2, 0.16)
            elif k == "0":
                state = apply("reset", 0, state)
            elif k == "p":
                show(state)
                continue
            else:
                continue
            put(*state)
            sys.stdout.write(f"\r{k}  step {step:.4f} (turns {step * 250:.1f} deg)      ")
            sys.stdout.flush()
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    show(state)


def main():
    if len(sys.argv) == 1:
        if not sys.stdin.isatty():
            sys.exit("no terminal: use the commands (fit.py up 0.02, ... see --help)")
        return interactive()
    if sys.argv[1] in ("-h", "--help"):
        return print(__doc__)
    state = get()
    args = sys.argv[1:]
    while args:
        cmd = args.pop(0)
        amount = float(args.pop(0)) if args and args[0].replace(".", "", 1).replace("-", "", 1).isdigit() else (
            0.02 if cmd in MOVES else 5.0 if cmd in TURNS else 1.0)
        if cmd != "show":
            state = apply(cmd, amount, state)
    put(*state)
    show(state)


if __name__ == "__main__":
    main()
