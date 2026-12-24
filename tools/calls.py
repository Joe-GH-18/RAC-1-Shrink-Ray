#!/usr/bin/env python3
"""calls.py FUNC [FUNC...]: the calls a function makes (bl targets, in order, with the li values of
r3/r4 just before each), its size and its absolute data references (lis + addi/load pairs)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ppu import Elf  # noqa: E402

NAMES = {0xEFA28: "SPAWN", 0xEFB38: "DELETE", 0x105C08: "DEAL_DAMAGE", 0x5E598: "COLLECT", 0x15D12C: "PLAY_MODEL_SOUND",
         0x15CE18: "PLAY_SOUND_DEF", 0xF1114: "JOINT_POS", 0x123390: "PUFF", 0x1349F0: "TRAIL", 0x10675C: "QUERY_DAMAGE",
         0xAA258: "USE_AMMO", 0x7B740: "TEXT_LOOKUP", 0xB72B0: "HERO_SET_STATE", 0x85300: "HERO_SET_ANIM", 0x10AF88: "IS_CRATE"}


def main():
    e = Elf()
    for arg in sys.argv[1:]:
        f = int(arg, 16)
        end = e.func_end(f)
        ins = e.disasm(f, end)
        print(f"{f:#x}..{end:#x} ({len(ins)} instructions)")
        regs = {}
        for i in ins:
            ops = i.op_str.replace(" ", "").split(",")
            if i.mnemonic == "li" and len(ops) == 2:
                regs[ops[0]] = ops[1]
            if i.mnemonic == "bl":
                t = int(ops[-1], 16)
                hint = " ".join(f"{r}={regs[r]}" for r in ("r3", "r4", "r5") if r in regs)
                print(f"  {i.address:#x} bl {t:#x} {NAMES.get(t, '')} {hint}")
                regs = {}


if __name__ == "__main__":
    main()
