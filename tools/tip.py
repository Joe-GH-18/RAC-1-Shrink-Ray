#!/usr/bin/env python3
"""tip.py: the mode's lightning (or sparks) at the Shrink Ray's tip, live in the running game (tools/trace.py).

    tip.py                      show the settings
    tip.py hand                 place it by hand, live: the bolt crackles without a break while you
                                move its start with keys (a/d, w/s, r/f: the gun's x, y, z; [ ] the
                                step), turn it (j/l: turn, i/k: tilt, 5 degrees), t: try the other
                                mode's colour; q or Enter: done, prints the flags
    tip.py at X Y Z             where it starts, in the gun's own units (the default 0.007 -0.055 0.155 is
                                where the game's beam starts; the gun is about 0.49 long)
    tip.py move DX DY DZ        move it by that much
    tip.py dir TURN TILT        the bolt's direction in degrees (0 0: along the gun's z)
    tip.py every N              a bolt (or spark) every N frames (60: once a second; more is fewer; 0: off)
    tip.py bolt segs|dots|len|jitter|flicker|life|size V
                                the bolt: its kinks, dots a kink, kink length and sideways jitter (gun
                                units), frames it crackles, frames a dot lives, a dot's size
    tip.py count N              sparks each time
    tip.py speed S              how fast they fly out along the barrel (units a frame)
    tip.py spread S             their random spread (units a frame, each axis)
    tip.py life N               how many frames a spark lives
    tip.py kind lightning|spark|puff
    tip.py color shrink|grow AABBGGRR [AABBGGRR]    (the bolt's two colours, dot by dot)
    tip.py texture shrink|grow SLOT                 (0: the spark's own flame; 1: a white glow)

Several can follow each other: tip.py at 0 -0.1 0.4 every 8. The values last until the game
restarts; to keep them, build with the flags it prints (build.py --sr-tip-at ... --sr-tip-every ...).
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import live  # noqa: E402
from shrinkray import fx  # noqa: E402

MODES = {"shrink": 0, "grow": 1}


def tune():
    with open(os.path.join(ROOT, "build", "addresses.json")) as f:
        return int(json.load(f)["data"]["sr_tune"], 16)


def get(t):
    d = live.read(t + fx.T_TIP, fx.FX_END - fx.T_TIP)
    at = struct.unpack_from(">3f", d, 0)
    colors = struct.unpack_from(">2I", d, fx.T_TIP_COLORS - fx.T_TIP)
    colors2 = struct.unpack_from(">2I", d, fx.T_TIP_COLORS2 - fx.T_TIP)
    life, every, count, _size, spread, kind = struct.unpack_from(">iiiffi", d, fx.T_TIP_FRAMES - fx.T_TIP)
    slots = struct.unpack_from(">2i", d, fx.T_TIP_SLOTS - fx.T_TIP)
    speed = struct.unpack_from(">f", d, fx.T_TIP_SPEED - fx.T_TIP)[0]
    segs, dots, blen, jitter = struct.unpack_from(">iiff", d, fx.T_BOLT_SEGS - fx.T_TIP)
    flicker, blife, bsize = struct.unpack_from(">iif", d, fx.T_BOLT_FLICKER - fx.T_TIP)
    dx, dy, dz = struct.unpack_from(">3f", d, fx.T_BOLT_DIR - fx.T_TIP)
    turn, tilt = math.degrees(math.atan2(dx, dz)), math.degrees(math.asin(max(-1.0, min(1.0, dy))))
    return dict(at=at, colors=colors, colors2=colors2, life=life, every=every, count=count, spread=spread,
                kind=kind, slots=slots, speed=speed, turn=turn, tilt=tilt,
                bolt=dict(segs=segs, dots=dots, len=blen, jitter=jitter, flicker=flicker, life=blife, size=bsize))


def show(s):
    x, y, z = s["at"]
    print(f"at      {x:.3f} {y:.3f} {z:.3f}   direction: turn {s['turn']:.0f}, tilt {s['tilt']:.0f} degrees")
    print(f"kind    {('puff', 'spark', 'lightning')[s['kind']] if 0 <= s['kind'] <= 2 else s['kind']}, every {s['every']} frames")
    b = s["bolt"]
    print(f"bolt    {b['segs']} kinks x {b['dots']} dots, kink {b['len']:.3f} jitter {b['jitter']:.3f}, crackles {b['flicker']} frames, dots live {b['life']}, size {b['size']:.0f}")
    print(f"sparks  {s['count']} each, life {s['life']} frames")
    print(f"speed   {s['speed']:.4f}  spread {s['spread']:.4f}")
    for name, k in MODES.items():
        print(f"{name:7} colour {s['colors'][k]:08X} -> {s['colors2'][k]:08X}, texture {s['slots'][k]}")
    print(f"to keep: --sr-tip-at {x:.3f},{y:.3f},{z:.3f} --sr-tip-dir {s['turn']:.0f},{s['tilt']:.0f} --sr-tip-every {s['every']}")


def hand(t):
    """Keys in this terminal move the start point; the bolt crackles all the while."""
    import termios
    import tty
    s = get(t)
    every = s["every"]
    live.write(t + fx.T_TIP_EVERY, struct.pack(">i", max(1, s["bolt"]["flicker"])))   # no break between bolts
    keys = {"a": (0, -1), "d": (0, 1), "w": (1, 1), "s": (1, -1), "r": (2, 1), "f": (2, -1)}
    at, step = list(s["at"]), 0.01
    turn, tilt = s["turn"], s["tilt"]
    angles = {"j": (-5, 0), "l": (5, 0), "i": (0, 5), "k": (0, -5)}
    with open(os.path.join(ROOT, "build", "addresses.json")) as f:
        state = int(json.load(f)["state"], 16)
    print(__doc__.split("tip.py hand")[1].split("tip.py at")[0].strip())
    old = termios.tcgetattr(sys.stdin)
    try:
        tty.setcbreak(sys.stdin.fileno())
        while True:
            print(f"\r  at {at[0]:+.3f} {at[1]:+.3f} {at[2]:+.3f}   step {step:.3f}   turn {turn:+4.0f}  tilt {tilt:+4.0f}   ", end="", flush=True)
            c = sys.stdin.read(1)
            if c in ("q", "\n", "\r"):
                break
            if c in keys:
                axis, sign = keys[c]
                at[axis] += sign * step
                live.write(t + fx.T_TIP, struct.pack(">3f", *at))
            elif c in angles:
                turn += angles[c][0]
                tilt = max(-90, min(90, tilt + angles[c][1]))
                live.write(t + fx.T_BOLT_DIR, struct.pack(">3f", *fx.bolt_dir(turn, tilt)))
            elif c == "[":
                step = max(0.001, step / 2)
            elif c == "]":
                step = min(0.2, step * 2)
            elif c == "t":
                mode = live.u32(state + 0x8C)
                live.write(state + 0x8C, struct.pack(">I", 1 - (mode & 1)))
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        live.write(t + fx.T_TIP_EVERY, struct.pack(">i", every))
        print()


def main(argv):
    t = tune()
    args = list(argv)
    if args == ["hand"]:
        hand(t)
        args = []
    while args:
        cmd = args.pop(0)
        if cmd in ("at", "move"):
            v = [float(args.pop(0)) for _ in range(3)]
            if cmd == "move":
                v = [a + b for a, b in zip(get(t)["at"], v)]
            live.write(t + fx.T_TIP, struct.pack(">3f", *v))
        elif cmd == "dir":
            live.write(t + fx.T_BOLT_DIR, struct.pack(">3f", *fx.bolt_dir(float(args.pop(0)), float(args.pop(0)))))
        elif cmd in ("every", "count", "life"):
            at = {"every": fx.T_TIP_EVERY, "count": fx.T_TIP_COUNT, "life": fx.T_TIP_FRAMES}[cmd]
            live.write(t + at, struct.pack(">i", int(args.pop(0))))
        elif cmd in ("speed", "spread"):
            at = {"speed": fx.T_TIP_SPEED, "spread": fx.T_TIP_SCATTER}[cmd]
            live.write(t + at, struct.pack(">f", float(args.pop(0))))
        elif cmd == "kind":
            live.write(t + fx.T_TIP_KIND, struct.pack(">i", ("puff", "spark", "lightning").index(args.pop(0))))
        elif cmd == "bolt":
            what, v = args.pop(0), args.pop(0)
            at = {"segs": fx.T_BOLT_SEGS, "dots": fx.T_BOLT_DOTS, "len": fx.T_BOLT_LEN, "jitter": fx.T_BOLT_JITTER,
                  "flicker": fx.T_BOLT_FLICKER, "life": fx.T_BOLT_LIFE, "size": fx.T_BOLT_SIZE}[what]
            if what in ("segs", "dots", "flicker", "life"):
                live.write(t + at, struct.pack(">i", int(v)))
                if what == "dots":
                    live.write(t + fx.T_BOLT_STEP, struct.pack(">f", 1.0 / max(1, int(v))))
            else:
                live.write(t + at, struct.pack(">f", float(v)))
        elif cmd == "color":
            k = MODES[args.pop(0)]
            live.write(t + fx.T_TIP_COLORS + 4 * k, struct.pack(">I", int(args.pop(0), 16)))
            if args and all(c in "0123456789abcdefABCDEF" for c in args[0]) and len(args[0]) == 8:
                live.write(t + fx.T_TIP_COLORS2 + 4 * k, struct.pack(">I", int(args.pop(0), 16)))
        elif cmd == "texture":
            k = MODES[args.pop(0)]
            live.write(t + fx.T_TIP_SLOTS + 4 * k, struct.pack(">i", int(args.pop(0))))
        else:
            sys.exit(__doc__)
    show(get(t))


if __name__ == "__main__":
    main(sys.argv[1:])
