#!/usr/bin/env python3
"""Patch Ratchet & Clank 1 HD (NPEA00385) with the Shrink Ray: Size Matters' Shrink Ray in the
Morph-o-Ray's place.

    python patch.py                       look for the game's executable, ask for what is missing
    python patch.py FILE                  patch that decrypted executable
    python patch.py FILE -o OUT           write the result to OUT (default: EBOOT_SR.elf next to FILE)
    python patch.py FILE --replace        put the result in FILE's place, the original kept as FILE.bak
    --sm ISO                              your Ratchet & Clank: Size Matters (PS2) disc image
    --rc1 FOLDER                          RC1's own data (rc1/ps3data), if it is not next to FILE
    --set NAME=VALUE ...                  change a rule (see --rules), e.g. --set R_SELF=0.3
    --give                                the Morph-o-Ray (Shrink Ray) unlocked at every level load
    --rules                               list the rules and quit

The file has to be the game's decrypted executable (RPCS3: Utilities > Decrypt PS3 Binaries on
USRDIR/EBOOT.BIN; md5 931eb96c62424cbb1120419ccf27a38d). Nothing of either game is in the patch file:
the Shrink Ray's model, texture and icon are made from your own Size Matters disc image (tools/smdata.py)
and checked against the hashes the patch file names. A few bytes of the model's layout come from the game's
own data, the folder rc1/ps3data next to the executable (tools/rc1data.py). RPCS3 boots the result as EBOOT.BIN in the game's
USRDIR folder, or directly (File > Boot SELF/ELF). Python 3 alone; no other packages.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rc1data  # noqa: E402
import smdata  # noqa: E402

MAGIC = b"SRPATCH1"
GAME = "NPEA00385"
GAME_FOLDERS = ("~/.config/rpcs3/dev_hdd0/game", "~/.var/app/net.rpcs3.RPCS3/config/rpcs3/dev_hdd0/game",
                "~/Library/Application Support/rpcs3/dev_hdd0/game", "dev_hdd0/game")
NAMES = ("EBOOT.elf", "EBOOT.BIN.bak", "EBOOT.BIN", "RC1.ppu.elf")


def load(path):
    data = open(path, "rb").read()
    if not data.startswith(MAGIC):
        sys.exit(f"{path}: not a Shrink Ray patch file of this version")
    body = zlib.decompress(data[len(MAGIC):])
    n = struct.unpack_from(">I", body)[0]
    header = json.loads(body[4:4 + n])
    pos, records = 4 + n, []
    for offset, size in header["records"]:
        records.append((offset, body[pos:pos + size]))
        pos += size
    return header, records


def ask(prompt):
    try:
        return input(prompt).strip().strip('"').strip("'")
    except EOFError:
        sys.exit("\nno answer; nothing was changed")


def find_source(header, given):
    """-> (path, the unmodified executable's bytes)."""
    paths = [given] if given else []
    if not given:
        folders = [os.path.join(os.path.expanduser(base), GAME, "USRDIR") for base in GAME_FOLDERS] + [os.getcwd(), ROOT]
        for folder in folders:
            paths += [os.path.join(folder, n) for n in NAMES]
    for path in paths:
        if path and os.path.isfile(path):
            data = open(path, "rb").read()
            if hashlib.md5(data).hexdigest() == header["source_md5"]:
                return path, data
            if given:
                sys.exit(f"{path}: not the unmodified, decrypted executable of {GAME} (md5 mismatch)")
    while True:
        path = ask("Path of the decrypted executable (EBOOT.elf), empty to quit: ")
        if not path:
            sys.exit("nothing was changed")
        if os.path.isfile(path) and hashlib.md5(open(path, "rb").read()).hexdigest() == header["source_md5"]:
            return path, open(path, "rb").read()
        print("  not the unmodified, decrypted executable")


def find_iso(given, source):
    path = given or os.environ.get("SM_ISO")
    if not path:
        for near in (ROOT, os.path.dirname(source)):
            local = os.path.join(near, "sm_iso.path")
            if os.path.isfile(local):
                path = open(local).readline().strip()
                break
    if not path:
        path = smdata.find(source) if hasattr(smdata, "find") else None
    while True:
        if path:
            try:
                return smdata.SmIso(path)
            except smdata.Missing as error:
                print(f"  {error}")
        path = ask("Path of your Ratchet & Clank: Size Matters (PS2) disc image (.iso), empty to quit: ")
        if not path:
            sys.exit("nothing was changed")


def find_rc1(given, source):
    """RC1's own data folder: --rc1, RC1_DATA, or rc1/ps3data next to the executable."""
    path = given or os.environ.get("RC1_DATA") or rc1data.find(source)
    while True:
        if path:
            try:
                return rc1data.Rc1(path)
            except rc1data.Missing as error:
                print(f"  {error}")
        path = ask("Path of the game's own data folder (USRDIR/rc1/ps3data), empty to quit: ")
        if not path:
            sys.exit("nothing was changed")


# Limits for the rules a player is likely to change (a value outside is refused, not clamped).
LIMITS = dict(R_MIN=(0.05, 1.0), R_MAX=(1.0, 4.0), R_SELF=(0.1, 1.0), R_SELF_BIG=(1.0, 4.0), R_RATE=(0.001, 0.5),
              R_GROW_RATE=(0.001, 0.5), R_STOMP=(0.05, 1.0), R_SUCK=(0.05, 1.0), T_SCALE=(0.5, 30.0))


def set_rules(out, header, sets):
    """--set NAME=VALUE: only the rules with a description (the others are the code's own constants)."""
    rules = {name: (fmt, rel) for name, fmt, rel, desc in header["rules"] if desc}
    for item in sets:
        name, _, value = item.partition("=")
        if name not in rules:
            sys.exit(f"--set {name}: no such rule (see --rules)")
        fmt, rel = rules[name]
        count = struct.calcsize(">" + fmt) // 4 if fmt[-1] in "fiI" else len(struct.unpack(">" + fmt, bytes(struct.calcsize(">" + fmt))))
        try:
            values = [float(v) if "f" in fmt else int(v, 0) for v in value.split(",")]
        except ValueError:
            sys.exit(f"--set {name}={value}: not a number" + (" list" if count > 1 else ""))
        if len(values) != count:
            sys.exit(f"--set {name}: {count} value(s) wanted, separated by commas")
        lo, hi = LIMITS.get(name, (None, None))
        if lo is not None and not all(lo <= v <= hi for v in values):
            sys.exit(f"--set {name}={value}: outside {lo}..{hi}")
        struct.pack_into(">" + fmt, out, header["tune"] + rel, *values)
        print(f"  {name} = {value}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="?", help="the decrypted executable (looked for when left out)")
    ap.add_argument("-o", "--output")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--sm", help="the Size Matters (PS2) disc image")
    ap.add_argument("--rc1", help="RC1's own data folder (rc1/ps3data), if it is not next to the executable")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE")
    ap.add_argument("--give", action="store_true", help="the Shrink Ray unlocked at every level load")
    ap.add_argument("--rules", action="store_true")
    ap.add_argument("--patch", default=os.path.join(ROOT, "patches", f"shrinkray-{GAME.lower()}.srpatch"))
    args = ap.parse_args()

    header, records = load(args.patch)
    if args.rules:
        for name, fmt, rel, desc in header["rules"]:
            if desc:
                print(f"  {name:18s} {fmt:3s} {desc}")
        return
    source, original = find_source(header, args.file)
    print(f"executable: {source}")
    sm = find_iso(args.sm, source)
    print(f"Size Matters: {sm.folder}")
    sm.rc1 = find_rc1(args.rc1, source)

    out = bytearray(original)
    out.extend(bytes(max(0, header["size"] - len(out))))
    for offset, data in records:
        out[offset:offset + len(data)] = data
    for at, name, xargs, size, sha256 in header["fills"]:
        print(f"  making {name} from the disc image ...")
        try:
            piece = smdata.extract(sm, name, xargs, sha256)
        except (smdata.Missing, rc1data.Missing) as error:
            sys.exit(str(error))
        if len(piece) != size:
            sys.exit(f"{name}: unexpected size")
        out[at:at + size] = piece
    if not args.set and not args.give and header.get("result_md5"):
        if hashlib.md5(out).hexdigest() != header["result_md5"]:
            sys.exit("the result is not what the patch file expects (another Size Matters disc?); nothing was written")
        print("  checked: the result is the one the patch file was made for")
    if args.give:
        args.set.append("R_GIVE=1")
    set_rules(out, header, args.set)

    target = source if args.replace else args.output or os.path.join(os.path.dirname(source), "EBOOT_SR.elf")
    if os.path.exists(target) and not os.path.exists(target + ".bak") and target == source:
        shutil.copyfile(target, target + ".bak")
        print(f"kept the original as {target}.bak")
    with open(target, "wb") as f:
        f.write(out)
    print(f"wrote {target}")
    print("RPCS3: boot it with File > Boot SELF/ELF, or name it EBOOT.BIN in the game's USRDIR folder.")


if __name__ == "__main__":
    main()
