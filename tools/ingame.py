#!/usr/bin/env python3
"""ingame.py [--restart] [--log FILE]: into a level of the Shrink Ray build without anyone at the pad.

Taken over from Boxbreaker's tools/ingame.py in its --own-pad form, which is the only one here:
RPCS3 runs with the input config "Backport" (Player 1 on the keyboard), every press goes into the
game through the mod's test input (tools/pad.py), so the real controller and the machine's keys
see nothing.

--restart closes RPCS3 and starts it again under tools/trace.py (unsaved progress is lost).
Then, from the title: Start, Load Game (Down + Cross: never New Game), RPCS3's save list: the
newest save, "Load this data?": Yes (those two are RPCS3's overlays: keys to its window). The screens are told apart by small grey thumbnails of the
window against build/ingame/{title,menu,saves,confirm}.png (shots of this machine's game, taken
over from Boxbreaker's build/ingame). Saves are backed up before and compared after.
"""
import argparse
import hashlib
import os
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
REFS = os.path.join(ROOT, "build", "ingame")
SHOT = os.path.join(REFS, "now.png")
MATCH = 0.025                      # RMSE of the thumbnails: the same screen < 0.01, another > 0.1 (black 0.04)
HERO_MOBY, HERO_STATE, FRAME_COUNTER = 0x969CE0 + 0x2080, 0x969CE0 + 0x2084, 0xA10710
INPUT_CONFIG = "Backport"
SAVES = os.path.expanduser("~/.config/rpcs3/dev_hdd0/home/00000001/savedata")
SAVE_BACKUPS = os.path.join(ROOT, "build", "saves")
BLIND_PRESSES = 3


def say(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def window():
    ids = subprocess.run(["xdotool", "search", "--name", "NPEA00385"], capture_output=True, text=True).stdout.split()
    return ids[-1] if ids else None


def refs():
    """The references for the window's size now: build/ingame/<W>x<H>/ (the window came up at
    different sizes, 1280 x 720 and 1920 x 1008, on 2026-11-15, and RPCS3 ignores xdotool windowsize);
    take_ref() makes them."""
    win = window()
    geo = subprocess.run(["xdotool", "getwindowgeometry", win], capture_output=True, text=True).stdout if win else ""
    size = geo.split("Geometry:")[-1].strip() if "Geometry:" in geo else "unknown"
    return os.path.join(REFS, size)


def take_ref(name):
    """The window as it is now becomes the reference <name> for its size."""
    os.makedirs(refs(), exist_ok=True)
    subprocess.run(["import", "-window", window(), "-resize", "160x90!", "-colorspace", "gray",
                    os.path.join(refs(), name + ".png")])


def screen():
    """The reference the window looks like now, or None."""
    win = window()
    if not win:
        return None
    if subprocess.run(["import", "-window", win, "-resize", "160x90!", "-colorspace", "gray", SHOT],
                      capture_output=True).returncode:
        return None
    best, name = 1.0, None
    folders = [refs()] + [os.path.join(REFS, d) for d in sorted(os.listdir(REFS)) if os.path.isdir(os.path.join(REFS, d))]
    for folder, ref in ((f, r) for f in folders for r in ("title", "menu", "saves", "confirm")):
        if not os.path.exists(os.path.join(folder, ref + ".png")):
            continue
        out = subprocess.run(["compare", "-metric", "RMSE", os.path.join(folder, ref + ".png"), SHOT, "null:"],
                             capture_output=True, text=True).stderr
        try:
            score = float(out.split("(")[1].split(")")[0])
        except (IndexError, ValueError):
            continue
        if score < best:
            best, name = score, ref
    return name if best < MATCH else None


def press(*names):
    subprocess.run([sys.executable, os.path.join(HERE, "pad.py"), "+".join(names)], cwd=ROOT)


def overlay_key(key="a"):
    """RPCS3's own save overlays read RPCS3's pad, not the game's memory: they take synthetic keys
    sent to its window without focusing it (keyboard Player 1: a = Cross, b = Circle; Boxbreaker NOTES)."""
    win = window()
    if win:
        subprocess.run(["xdotool", "keydown", "--window", win, key])
        time.sleep(0.15)
        subprocess.run(["xdotool", "keyup", "--window", win, key])


def peek(address, size=4):
    """A big-endian word of the running game through tools/trace.py, or None."""
    out = subprocess.run([sys.executable, os.path.join(HERE, "peek.py"), f"r {address:x} {size}"],
                         capture_output=True, text=True, cwd=ROOT).stdout.split()
    try:
        return int(out[1], 16)
    except (IndexError, ValueError):
        return None


def saves_state():
    """{file: SHA-1} of the game's saves."""
    state = {}
    for folder in sorted(os.listdir(SAVES)):
        if folder.startswith("NPEA00385"):
            for name in os.listdir(os.path.join(SAVES, folder)):
                path = os.path.join(SAVES, folder, name)
                with open(path, "rb") as f:          # contents: a load rewrites the files' times (2026-11-15)
                    state[path] = hashlib.sha1(f.read()).hexdigest()
    return state


def back_up_saves():
    """A copy of the game's saves in build/saves/<time> (the last 20 kept)."""
    os.makedirs(SAVE_BACKUPS, exist_ok=True)
    target = os.path.join(SAVE_BACKUPS, time.strftime("%Y-%m-%d_%H%M%S"))
    for folder in os.listdir(SAVES):
        if folder.startswith("NPEA00385"):
            shutil.copytree(os.path.join(SAVES, folder), os.path.join(target, folder))
    for old in sorted(os.listdir(SAVE_BACKUPS))[:-20]:
        shutil.rmtree(os.path.join(SAVE_BACKUPS, old))
    say(f"saves backed up to {target}")


def rpcs3_pids():
    return subprocess.run(["pgrep", "-x", "AppRun.wrapped"], capture_output=True, text=True).stdout.split()


def restart(log):
    for pid in rpcs3_pids():
        os.kill(int(pid), signal.SIGTERM)
    for _ in range(80):
        if not rpcs3_pids():
            break
        time.sleep(0.25)
    else:
        sys.exit("RPCS3 did not close")
    say("starting RPCS3 under tools/trace.py")
    env = dict(os.environ, RPCS3_ARGS=f"--no-gui --input-config {INPUT_CONFIG}")
    with open(log, "w") as out:
        subprocess.Popen([sys.executable, os.path.join(HERE, "trace.py")], cwd=ROOT,
                         stdout=out, stderr=subprocess.STDOUT, start_new_session=True, env=env)
    for _ in range(120):
        win = window()
        if win:
            return
        time.sleep(0.5)
    sys.exit("no game window after 60 s")


def in_level():
    """Ratchet is there and frames go on."""
    if not peek(HERO_MOBY):
        return False
    first = peek(FRAME_COUNTER)
    time.sleep(0.3)
    second = peek(FRAME_COUNTER)
    return first is not None and second is not None and second > first > 60


def load(timeout):
    """Title -> menu -> saves -> confirm -> the level.

    Presses on unknown screens only while no game is loaded (no hero moby) and at most
    BLIND_PRESSES of them (Boxbreaker, 2026-10-26: Start and Cross pressed every few seconds on
    screens it did not know reached the pause menu of a loaded game and saved it over three slots)."""
    done, unknown_since, start, blind = set(), time.time(), time.time(), 0
    while time.time() - start < timeout:
        name = screen()
        if name is None:
            if in_level():
                return True
            if peek(HERO_MOBY):
                say("a game is loaded but frames stand still (paused?): no presses")
                time.sleep(2)
                continue
            if blind < BLIND_PRESSES and not done and time.time() - unknown_since > 15:
                say("no known screen for 15 s: Start")
                press("start")
                blind += 1
                unknown_since = time.time()
            elif blind < BLIND_PRESSES and "menu" in done and time.time() - unknown_since > 6:
                say("no known screen for 6 s after the menu: Cross (RPCS3's overlay)")
                overlay_key("a")
                blind += 1
                done.add("confirm")
                unknown_since = time.time()
            time.sleep(1)
            continue
        unknown_since = time.time()
        if name == "title":
            press("start")
        elif name == "menu":
            press("down")
            time.sleep(0.4)
            press("cross")
        elif name in ("saves", "confirm"):    # RPCS3's overlays: the newest save, "Load this data?" Yes
            overlay_key("a")
        if name not in done:
            say(f"{name}: pressed")
        done.add(name)
        time.sleep(2)
    return False


def until_free(timeout=30):
    """The level's intro (the ship landing) takes no buttons: until he stands (state 0)."""
    for _ in range(int(timeout * 2)):
        if peek(HERO_STATE) == 0:
            return True
        time.sleep(0.5)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--log", default=os.path.join(ROOT, "build", "trace.log"))
    parser.add_argument("--timeout", type=float, default=180)
    args = parser.parse_args()
    before = saves_state()
    if args.restart:
        back_up_saves()
        restart(args.log)
    try:
        if not args.restart and not window():
            sys.exit("no game window (use --restart)")
        if not in_level() and not load(args.timeout):
            sys.exit(f"not in a level after {args.timeout:.0f} s (last screen: {SHOT})")
        say("in the level")
        if until_free():
            say("Ratchet can move")
    finally:
        changed = [path for path, stat in saves_state().items() if before.get(path) != stat]
        if changed:
            say("WARNING: saves changed while this ran: " + ", ".join(sorted({os.path.basename(os.path.dirname(p)) for p in changed})))


if __name__ == "__main__":
    main()
