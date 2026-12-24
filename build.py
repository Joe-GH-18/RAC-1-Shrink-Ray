#!/usr/bin/env python3
"""Build the Shrink Ray (shrinkray/) into Ratchet & Clank 1 HD (NPEA00385).

Taken over from the user's Boxbreaker project (its build.py), cut down to the one mod:
  * the package's assembly and its constants go into the code cave 0x6fd600..0x700000, and
    behind the embedded data (segment FAR_CODE, made executable) once the cave is full;
  * the game instructions it hooks become calls (or jumps) of its routines;
  * the data it embeds is appended to the file and loaded through the ELF's unused program
    headers, the state block is zero memory appended to the RW segment's bss.
No mod chains here: every hooked instruction belongs to the Shrink Ray alone, so a routine
calls the function it replaces (or does the displaced instruction) itself.

Usage
-----
    .venv/bin/python build.py              build build/EBOOT.elf from the untouched RC1.ppu.elf
    .venv/bin/python build.py --install    ... and copy it to USRDIR/EBOOT_SR.elf of the installed
                                           game (usrdir.path); tools/boot.py boots that file. The
                                           game's own EBOOT.BIN is never touched.
    .venv/bin/python build.py --help       the mod's options and the paths
    SHOW=1 .venv/bin/python build.py       also print the disassembly of the code
The input ELF is found through tools/ppu.py (RC1_ELF or rc1_elf.path), the installed game through
usrdir.path (or the environment variable RC1_USRDIR), Size Matters' ISO through sm_iso.path (SM_ISO).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys

import capstone
import keystone

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ppu import RC1_ELF, Elf, _local, show  # noqa: E402

import shrinkray  # noqa: E402
from shrinkray.extract import flatten  # noqa: E402
from shrinkray.game import CAVE_START, FAR_CODE, GAME, ORIG_MD5, SEG_END, SEGMENTS, STATE, STATE_END, floats, ha, lo  # noqa: E402

BUILD = os.path.join(ROOT, "build")
DEFAULT_OUT = os.path.join(BUILD, "EBOOT.elf")
USRDIR = os.environ.get("RC1_USRDIR") or _local("usrdir.path", os.path.expanduser(f"~/.config/rpcs3/dev_hdd0/game/{GAME}/USRDIR"))
INSTALL_NAME = "EBOOT_SR.elf"       # next to the game's EBOOT.BIN; RPCS3 boots an ELF by its path

KS = keystone.Ks(keystone.KS_ARCH_PPC, keystone.KS_MODE_PPC64 | keystone.KS_MODE_BIG_ENDIAN)
CS = capstone.Cs(capstone.CS_ARCH_PPC, capstone.CS_MODE_64 | capstone.CS_MODE_BIG_ENDIAN)


def branch(src, dst, link=False):
    """The PowerPC instruction b (or bl) from address src to dst."""
    return 0x48000000 | link | ((dst - src) & 0x03FFFFFC)


class Fields(dict):
    """What the assembly templates name in braces: the values given, and by name the package's
    integer constants (game.py's and layout.py's among them), with NAME_HA and NAME_LO for the
    two halves of the address NAME."""

    def __init__(self, module, values):
        super().__init__(values)
        self.module = module

    def __missing__(self, key):
        value = getattr(self.module, key, None)
        if value is None and key[-3:] in ("_HA", "_LO"):
            value = getattr(self.module, key[:-3], None)
            if isinstance(value, int):
                value = ha(value) if key.endswith("_HA") else lo(value)
        if not isinstance(value, int):
            raise KeyError(f"{self.module.NAME}: nothing to put for {{{key}}}")
        return value


class Unit:
    """The mod, assembled for its place."""

    def __init__(self, module, args, elf):
        self.module, self.name, self.args = module, module.NAME, args
        self.hooks = module.hooks(args)
        for hook in self.hooks:                              # a call of the function named, or the word named
            word = elf.u32(hook.site)
            hook.call = not hook.jump and word == branch(hook.site, hook.original, link=True)
            if not hook.call and word != hook.original:
                sys.exit(f"{self.name}: unexpected instruction {word:#010x} at hook site {hook.site:#x}")
            if hook.chain:
                sys.exit(f"{self.name}: chained hooks need Boxbreaker's build ({hook.site:#x})")
        self.pool, self.offsets = bytearray(), {}            # the constants and P_<name> -> offset
        for name, value in module.pool(args).items():
            self.pool.extend(bytes(-len(self.pool) % 4))
            self.offsets["P_" + name] = len(self.pool)
            self.pool += value if isinstance(value, (bytes, bytearray)) else floats(*value) if isinstance(value, tuple) else floats(value)
        self.addr, self.data = {}, []                        # embedded data: name -> address; (segment, offset, bytes)
        self.extracts = []                                   # Size Matters' data in it: (segment, offset, extract.Extract)
        self.far = False

    def embed(self, segments):
        """Put the mod's data into the segments."""
        for key, name, make in (self.module.data(self.args) if hasattr(self.module, "data") else ()):
            blob = segments[key]
            blob.extend(bytes(-len(blob) % 16))
            self.addr[name] = SEGMENTS[key][1] + len(blob)
            data, extracts = flatten(make(self.addr[name]))
            self.data.append((key, len(blob), data))
            self.extracts += [(key, len(blob) + at, piece) for at, piece in extracts]
            blob.extend(data)

    def assemble(self, base):
        """Assemble the parts at base, the constants behind them."""
        fields = Fields(self.module, dict(self.offsets))
        if hasattr(self.module, "fields"):
            fields.update(self.module.fields(self.args, self.addr))
        parts = list(self.module.parts(self.args))

        # Branches out of the code are encoded here, not by keystone (it produced wrong targets
        # for absolute branches once the blob grew): assembled as marker words, then patched.
        externals = {}

        def external(match):
            externals[len(externals)] = (match.group(1), int(match.group(2)))
            return f".long {0xDEAD0000 + len(externals) - 1:#x}"

        def run(pool_addr):
            externals.clear()
            fields.update(POOL_HA=ha(pool_addr), POOL_LO=lo(pool_addr))
            text = "\n".join(line.split("#")[0] for part in parts for line in part.format_map(fields).splitlines())
            text = re.sub(r"^\s*(bl?)\s+(\d+)\s*$", external, text, flags=re.M)
            try:
                encoding, count = KS.asm(text, base)
                code = bytearray(encoding or b"")
                if text.strip() and not code:              # keystone gives up silently at some errors
                    raise keystone.KsError(keystone.KS_ERR_ASM_INVALIDOPERAND)
            except keystone.KsError as error:
                sys.exit(f"{self.name}: {error} (SHOW_ASM=1 prints the source)" if not os.environ.get("SHOW_ASM")
                         else f"{text}\n{self.name}: {error}")
            for off in range(0, len(code), 4):
                word = struct.unpack_from(">I", code, off)[0]
                if word >> 16 == 0xDEAD:
                    kind, target = externals[word & 0xFFFF]
                    struct.pack_into(">I", code, off, branch(base + off, target, link=kind == "bl"))
            return text, bytes(code)

        # The pool follows the code (16-byte aligned); the code's size does not depend on its address.
        self.base = base
        self.pool_addr = base + len(run(base)[1])
        self.pool_addr += -self.pool_addr % 16
        self.text, self.code = run(self.pool_addr)
        self.code += bytes(self.pool_addr - base - len(self.code))
        self.end = self.pool_addr + len(self.pool)
        for kind, target in externals.values():
            if abs(target - base) >= 0x2000000 - 0x10000:
                sys.exit(f"{self.name}: {target:#x} is out of reach of a branch")

        # Every branch lands inside the code or on a game function named in the package.
        allowed = {v for k, v in vars(self.module).items() if k.isupper() and isinstance(v, int)}
        for off in range(0, len(self.code), 4):
            for insn in CS.disasm(self.code[off:off + 4], base + off):
                if insn.mnemonic.startswith("b") and insn.op_str and insn.op_str.split()[-1].startswith("0x"):
                    target = int(insn.op_str.split()[-1], 16)
                    if not (base <= target < self.pool_addr or target in allowed):
                        sys.exit(f"{self.name}: bad branch at {insn.address:#x}: {insn.mnemonic} {insn.op_str}")

    def label(self, label):
        """keystone has no symbol output; every statement is one 4-byte word."""
        if "\n" + label + ":" not in self.text:
            sys.exit(f"{self.name}: no label {label}")
        head = self.text[:self.text.index("\n" + label + ":")]
        return self.base + 4 * sum(1 for line in head.splitlines() if line.strip() and not line.strip().endswith(":"))


def elf_frame(elf, segments, far):
    """The changes to the program headers that make room: the R+X segment grown over the cave,
    the RW segment's bss over the state block, the data segments mapped behind the end of the
    file through unused PT_LOAD entries. -> records [(file offset, bytes)], file offset of a code
    address, per segment its file offset."""
    data = elf.data
    phoff = struct.unpack_from(">Q", data, 0x20)[0]
    code_flags = data[phoff + 4:phoff + 8]
    p_off, p_va, _, p_fsz, _ = struct.unpack_from(">QQQQQ", data, phoff + 8)
    new_size = SEG_END - p_va
    if p_va + p_fsz > CAVE_START or any(data[p_off + p_fsz:p_off + new_size]):
        sys.exit("segment padding is not free")
    records = [(phoff + 32, struct.pack(">QQ", new_size, new_size))]

    rw = phoff + 56
    rw_va, rw_msz = struct.unpack_from(">Q", data, rw + 16)[0], struct.unpack_from(">Q", data, rw + 40)[0]
    if rw_va + rw_msz > STATE:
        sys.exit("state block overlaps existing bss")
    records.append((rw + 40, struct.pack(">Q", STATE_END - rw_va)))

    placed, pos, floor = {}, len(data), STATE_END
    for key, (index, vaddr) in SEGMENTS.items():
        size = len(segments[key])
        if not size:
            continue
        ph = phoff + 56 * index
        p_type, _, _, _, _, s_fsz, s_msz, align = struct.unpack_from(">IIQQQQQQ", data, ph)
        if p_type != 1 or s_fsz or s_msz:
            sys.exit(f"program header {index} is not a free PT_LOAD")
        pos += -pos % align
        if pos % align != vaddr % align or vaddr < floor:
            sys.exit(f"segment {key} cannot be placed")
        placed[key] = pos
        records.append((ph + 8, struct.pack(">QQQQQ", pos, vaddr, vaddr, size, size)))
        if key == FAR_CODE and far:
            records.append((ph + 4, code_flags))             # executable, as the game's own code segment
        pos, floor = pos + size, vaddr + size

    def code_off(va):
        if CAVE_START <= va < SEG_END:
            return p_off + (va - p_va)
        return placed[FAR_CODE] + (va - SEGMENTS[FAR_CODE][1])
    return records, code_off, placed


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--in", dest="src", default=RC1_ELF, help="the untouched RC1.ppu.elf")
    ap.add_argument("--out", default=DEFAULT_OUT, help="default: build/EBOOT.elf")
    ap.add_argument("--install", action="store_true", help=f"copy the result to {os.path.join(USRDIR, INSTALL_NAME)}")
    ap.add_argument("--export", nargs="?", const=os.path.join(ROOT, "patches"), metavar="FOLDER",
                    help="also write the patch file for patch.py (default folder: patches/); Size Matters' data is only named in it")
    if hasattr(shrinkray, "options"):
        shrinkray.options(ap.add_argument_group(shrinkray.TITLE))
    return ap.parse_args()


def build(args, elf):
    """-> the unit and the patched executable."""
    unit = Unit(shrinkray, args, elf)
    segments = {key: bytearray() for key in SEGMENTS}
    unit.embed(segments)
    unit.assemble(CAVE_START)
    if unit.end > SEG_END:                                   # the cave is full: behind the embedded data
        far = segments[FAR_CODE]
        far.extend(bytes(-len(far) % 16))
        unit.far = True
        unit.assemble(SEGMENTS[FAR_CODE][1] + len(far))
        unit.data.append((FAR_CODE, len(far), unit.code + bytes(unit.pool)))
        far.extend(unit.data[-1][2])
    records, code_off, placed = elf_frame(elf, segments, unit.far)
    unit.fills = [(placed[key] + offset, piece) for key, offset, piece in unit.extracts]
    unit.tune_off = placed["rw2"] + (unit.addr["sr_tune"] - SEGMENTS["rw2"][1])

    out = bytearray(elf.data)
    if not unit.far:
        records.append((code_off(unit.base), unit.code + bytes(unit.pool)))
    for key, offset, blob in unit.data:
        records.append((placed[key] + offset, blob))
    words = shrinkray.words(args, unit.addr) if hasattr(shrinkray, "words") else {}
    for va, (old, new) in words.items():
        if elf.read(va, len(old)) != old:
            sys.exit(f"{unit.name}: unexpected data at {va:#x}")
        records.append((elf.off(va), new))
    for hook in unit.hooks:
        records.append((elf.off(hook.site), struct.pack(">I", branch(hook.site, unit.label(hook.label), link=not hook.jump))))
    unit.records = sorted(records)
    taken = []
    for offset, new in sorted(records):
        if taken and offset < taken[-1]:
            sys.exit(f"overlapping records at file offset {offset:#x}")
        taken.append(offset + len(new))
        out.extend(bytes(max(0, offset + len(new) - len(out))))
        out[offset:offset + len(new)] = new
    return unit, bytes(out)


PATCH_MAGIC = b"SRPATCH1"


def export(unit, elf, folder):
    """The patch file: every byte the build changes, Size Matters' data zeroed and named (fills), the
    tune block's rules for patch.py --set. Format: PATCH_MAGIC, then zlib of {u32 header length, JSON
    header, the records' bytes one after the other}."""
    import zlib
    records = []
    for offset, data in unit.records:
        data = bytearray(data)
        for at, piece in unit.fills:
            lo, hi = max(at, offset), min(at + len(piece), offset + len(data))
            if lo < hi:
                data[lo - offset:hi - offset] = bytes(hi - lo)
        records.append((offset, bytes(data)))
    rules = [("T_SCALE", "f", shrinkray.T_SCALE), ("T_OFFSET", "3f", shrinkray.T_OFFSET), ("T_FIX", "9f", shrinkray.T_FIX)]
    rules += [(name, fmt, shrinkray.weapon.RULE_AT[name]) for name, fmt, _v, _d in shrinkray.weapon.RULES]
    rules += [("T_COLORS", "15I", shrinkray.fx.T_COLORS), ("T_PUFF_COLORS", "3I", shrinkray.fx.T_PUFF_COLORS)]
    described = {"T_SCALE": "the gun's size in his hand", "T_OFFSET": "the gun's place: up, back, right of his grip",
                 "T_FIX": "the gun's turn (3 x 3 rows)", "T_COLORS": "the beam's colours per look: strand A, strand B, core (00BBGGRR), tube, rings (AABBGGRR)",
                 "T_PUFF_COLORS": "the glow at the target per look (AABBGGRR)"}
    linked = bytearray(elf.data)                             # the default result (no --set), for patch.py to check
    for offset, data in unit.records:
        linked.extend(bytes(max(0, offset + len(data) - len(linked))))
        linked[offset:offset + len(data)] = data
    header = json.dumps(dict(game=GAME, name=shrinkray.NAME, title=shrinkray.TITLE, about=shrinkray.ABOUT,
                             result_md5=hashlib.md5(linked).hexdigest(),
                             source_md5=ORIG_MD5, source_size=len(elf.data), size=max(o + len(d) for o, d in records),
                             records=[(o, len(d)) for o, d in records],
                             fills=[(at, p.name, p.args, len(p), p.sha256) for at, p in unit.fills],
                             tune=unit.tune_off, rules=[(n, f, o, described.get(n) or {r_n: desc for r_n, _f, _v, desc in shrinkray.weapon.RULES}.get(n, ""))
                                                        for n, f, o in rules])).encode()
    body = struct.pack(">I", len(header)) + header + b"".join(d for _, d in records)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{shrinkray.NAME}-{GAME.lower()}.srpatch")
    with open(path, "wb") as f:
        f.write(PATCH_MAGIC + zlib.compress(body, 9))
    print(f"exported {path} ({os.path.getsize(path)} bytes)")


def install(path):
    """Put the build next to the game's EBOOT.BIN as EBOOT_SR.elf (the EBOOT.BIN stays as it is)."""
    if not os.path.isdir(USRDIR):
        sys.exit(f"cannot install: {USRDIR} does not exist (usrdir.path, RC1_USRDIR)")
    target = os.path.join(USRDIR, INSTALL_NAME)
    shutil.copyfile(path, target)
    print(f"installed to {target}; tools/boot.py boots it (restarts RPCS3)")


def main():
    args = parse_args()
    elf = Elf(args.src)
    if hashlib.md5(elf.data).hexdigest() != ORIG_MD5:
        sys.exit(f"{args.src}: not the expected {GAME} RC1 ELF (md5 mismatch)")
    unit, out = build(args, elf)

    where = " (behind the data)" if unit.far else ""
    print(f"{unit.name}: code {len(unit.code)} bytes at {unit.base:#x}, constants at {unit.pool_addr:#x}{where}")
    if not unit.far:
        print(f"cave: {unit.end - CAVE_START} of {SEG_END - CAVE_START} bytes used")
    for name, address in unit.addr.items():
        print(f"  data {name} at {address:#x}")
    for hook in sorted(unit.hooks, key=lambda hook: hook.site):
        print(f"  hook {hook.site:#x} -> {hook.label} at {unit.label(hook.label):#x}")

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    # where the data, the code, the constants and the state fields landed, for the live tools
    labels = sorted({m.group(1) for m in re.finditer(r"^(\w+):", unit.text, re.M)})
    with open(os.path.join(os.path.dirname(os.path.abspath(args.out)), "addresses.json"), "w") as f:
        json.dump({"state": hex(STATE), "state_end": hex(STATE_END),
                   "fields": {k: hex(v) for k, v in shrinkray.state_fields().items()},
                   "data": {name: hex(a) for name, a in unit.addr.items()},
                   "code": hex(unit.base), "pool": hex(unit.pool_addr),
                   "pool_offsets": {k: hex(v) for k, v in unit.offsets.items()},
                   "labels": {name: hex(unit.label(name)) for name in labels}}, f, indent=1)
    with open(args.out, "wb") as f:
        f.write(out)
    print(f"wrote {args.out} ({hashlib.md5(out).hexdigest()})")
    if args.export:
        export(unit, elf, args.export)
    if args.install:
        install(args.out)
    return args.out, unit


if __name__ == "__main__":
    path, unit = main()
    if os.environ.get("SHOW"):
        show(Elf(path), unit.base, unit.pool_addr)
