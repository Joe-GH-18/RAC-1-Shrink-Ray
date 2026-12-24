#!/usr/bin/env python3
"""Launch RPCS3 with the Shrink Ray build and keep a channel to the game's memory open.

RPCS3 has to be our child: with kernel.yama.ptrace_scope=1 only descendants are readable.
Taken over from Boxbreaker's tools/trace.py, cut down: the command channel (build/cmd, answered
in build/cmd.out; tools/peek.py and tools/live.py use it) and a log of the hero's state, the item
in his hand and the level.

The game: the environment variable RC1_EBOOT, else USRDIR/EBOOT_SR.elf (usrdir.path), which
build.py --install writes. Extra RPCS3 arguments in RPCS3_ARGS (tools/ingame.py sets
"--no-gui --input-config Backport").
"""
import os
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
from ppu import _local  # noqa: E402

RPCS3 = os.environ.get("RPCS3") or _local("rpcs3.path", "rpcs3")
USRDIR = os.environ.get("RC1_USRDIR") or _local("usrdir.path", os.path.expanduser("~/.config/rpcs3/dev_hdd0/game/NPEA00385/USRDIR"))
GAME = os.environ.get("RC1_EBOOT") or os.path.join(USRDIR, "EBOOT_SR.elf")
SIG_VA, SIG = 0x10200, bytes.fromhex("f821ff917c0802a6")
HERO = 0x969CE0
HERO_STATE, HAND_ITEM, PLANET = HERO + 0x2084, HERO + 0x10B8, 0x969C70


def descendants(pid):
    out, todo = [], [pid]
    while todo:
        p = todo.pop()
        out.append(p)
        try:
            for t in os.listdir(f"/proc/{p}/task"):
                todo += [int(c) for c in open(f"/proc/{p}/task/{t}/children").read().split()]
        except OSError:
            pass
    return out


def find_guest(root):
    for pid in descendants(root):
        try:
            maps = open(f"/proc/{pid}/maps").read().splitlines()
            mem = open(f"/proc/{pid}/mem", "rb", buffering=0)
        except OSError:
            continue
        for line in maps:
            start = int(line.split("-")[0], 16)
            if start & 0xFFFF or start >= 1 << 62:
                continue
            try:
                mem.seek(start + (SIG_VA & 0xFFFF))
                if mem.read(8) == SIG:
                    return pid, mem, start - (SIG_VA & ~0xFFFF)
            except (OSError, OverflowError, ValueError):
                pass
        mem.close()
    return None


def main():
    if not os.path.isfile(GAME):
        sys.exit(f"{GAME}: no such file (build.py --install)")
    extra = os.environ.get("RPCS3_ARGS", "").split()
    proc = subprocess.Popen([RPCS3, *extra, GAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    found = None
    while proc.poll() is None and not found:
        time.sleep(1)
        found = find_guest(proc.pid)
    if not found:
        sys.exit("emulator exited before the game was mapped")
    pid, mem, base = found
    print(f"guest memory of pid {pid} at {base:#x}, booted {GAME}", flush=True)

    def rd(va, fmt):
        mem.seek(base + va)
        return struct.unpack(">" + fmt, mem.read(struct.calcsize(fmt)))[0]

    # Command channel: lines in build/cmd are run against guest memory and answered in
    # build/cmd.out. "r <addr> <len>" reads, "w <addr> <hex bytes>" writes (addresses in hex).
    build = os.path.join(ROOT, "build")
    cmd_path, out_path, cmd_seen = os.path.join(build, "cmd"), os.path.join(build, "cmd.out"), 0.0
    try:
        cmd_seen = os.path.getmtime(cmd_path)     # commands left from an earlier game are not for this one
    except OSError:
        pass
    wmem = open(f"/proc/{pid}/mem", "r+b", buffering=0)

    def run_commands():
        nonlocal cmd_seen
        try:
            stamp = os.path.getmtime(cmd_path)
        except OSError:
            return
        if stamp <= cmd_seen:
            return
        cmd_seen = stamp
        with open(out_path + ".tmp", "w") as out:
            for line in open(cmd_path).read().splitlines():
                parts = line.split()
                try:
                    if parts and parts[0] == "r":
                        mem.seek(base + int(parts[1], 16))
                        out.write(f"{parts[1]} {mem.read(int(parts[2], 0)).hex()}\n")
                    elif parts and parts[0] == "w":
                        wmem.seek(base + int(parts[1], 16))
                        wmem.write(bytes.fromhex(parts[2]))
                        out.write(f"{parts[1]} written\n")
                except (OSError, ValueError, IndexError) as exc:
                    out.write(f"{line} failed: {exc}\n")
            out.write("done\n")
        os.replace(out_path + ".tmp", out_path)

    t0, last = time.time(), None
    while proc.poll() is None:
        run_commands()
        try:
            seen = (rd(PLANET, "i"), rd(HERO_STATE, "i"), rd(HAND_ITEM, "i"))
            if seen != last:
                print(f"{time.time() - t0:8.2f}s planet={seen[0]} state={seen[1]:#x} hand_item={seen[2]:#x}", flush=True)
                last = seen
        except (OSError, struct.error):
            pass
        time.sleep(0.002)
    print("emulator exited", flush=True)


if __name__ == "__main__":
    main()
