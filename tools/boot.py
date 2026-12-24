#!/usr/bin/env python3
"""boot.py [--no-install] [--no-load]: put build/EBOOT.elf into USRDIR as EBOOT_SR.elf (the game's EBOOT.BIN
is not touched), restart RPCS3 under tools/trace.py with the own-pad input config, load the newest save
(tools/ingame.py: never New Game) and take a screenshot to build/shot.png. Exits 0 once Ratchet can move.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ingame  # noqa: E402
from ppu import _local  # noqa: E402

ROOT = ingame.ROOT
USRDIR = os.environ.get("RC1_USRDIR") or _local("usrdir.path", "")


def shot(name="shot.png", size="1280x720"):
    """A screenshot of the game's window into build/<name>."""
    win = ingame.window()
    path = os.path.join(ROOT, "build", name)
    if win:
        subprocess.run(["import", "-window", win, "-resize", size, path])
    return path


def main():
    saver = subprocess.run(["cinnamon-screensaver-command", "-q"], capture_output=True, text=True).stdout.strip()
    ingame.say(f"screensaver: {saver}")             # an active one swallows the window's screenshots
    if "--no-install" not in sys.argv:
        target = os.path.join(USRDIR, "EBOOT_SR.elf")
        shutil.copyfile(os.path.join(ROOT, "build", "EBOOT.elf"), target)
        ingame.say(f"installed to {target}")
    sys.argv = [sys.argv[0], "--restart"] + (["--timeout", "1"] if "--no-load" in sys.argv else [])
    try:
        ingame.main()
    finally:
        shot()


if __name__ == "__main__":
    main()
