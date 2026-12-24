"""The game: Ratchet & Clank 1 HD, NPEA00385. Its functions and data, the hook sites, and the room
the Shrink Ray takes in the executable (the cave, the state block, the data segments).

Taken over from the user's Boxbreaker project (mods/game.py, where each address was found; see
its NOTES.md). Addresses in square brackets are the counterparts in RC2.ppu.elf.
"""
import struct

GAME = "NPEA00385"
ORIG_MD5 = "931eb96c62424cbb1120419ccf27a38d"     # the untouched, decrypted executable


def ha(v):
    """The upper half of an address for lis, to go with addi and lo()."""
    return ((v + 0x8000) >> 16) & 0xFFFF


def lo(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def pair(name, address):
    """The template fields NAME_HA and NAME_LO of an address that is not a constant of a module."""
    return {name + "_HA": ha(address), name + "_LO": lo(address)}


def floats(*values):
    return struct.pack(f">{len(values)}f", *values)


class Hook:
    """A game instruction that build.py replaces with a call (bl) of a mod's routine.

    site: its address. label: the routine. original: the function the instruction called, or the
    instruction word itself when it was no call; then the routine does what it did and returns.
    chain: the site is one that other mods hook too. Such a routine does not return or call the
    function itself: where it is done, at the label <label>_next, it has the line {CHAIN}, which
    becomes a branch to the next mod's routine for the site and, in the last one, to the function
    (or to the displaced instruction and back). The mods are chained in the order of mods.MODS.
    jump: the instruction becomes a jump (b) instead of a call, for sites in functions that do
    not save their return address. The routine does what the instruction did and jumps back to
    the one behind it itself.
    """

    def __init__(self, site, label, original, chain=False, jump=False):
        self.site, self.label, self.original, self.chain, self.jump = site, label, original, chain, jump


# Game functions and data
COLLECT = 0x5E598          # (r3 centre vec4, f1 radius, r5 flags, r6 ignore moby, r7 damage desc) -> count
RESULTS = 0xA14A00         # moby pointers written by COLLECT
IS_CRATE = 0x10AF88        # (r3 moby) -> class in 0x1f4..0x21c
DEAL_DAMAGE = 0x105C08     # (r3 target, r4 source, r5 flags, f1 damage, r7 pos vec4, r8 dir vec4)
VEC_SCALE = 0x5E822C       # (r3 out, r4 in, f1 scale)
HERO_MAIN = 0x8B778        # per-frame hero entry
HERO = 0x969CE0            # +0x80 position, +0x100 facing, +0x194 ground speed, +0x2080 hero moby
PAD = 0x964A40             # +0xa0 buttons held, +0xa4 buttons pressed this frame
CAMERA_STATE = 0x9513C0    # +0x160/+0x170 shake channels, +0x180 camera, +0x350 matrix [RC2 0x146e280]
COUNT_DOWN = 0x4FFF60      # (r3 int*)                                             [RC2 0x10d4ce0]
INT_TO_FLOAT = 0x502730    # (r3) -> f1                                            [RC2 0x10d74c0]
HERO_UPDATE = 0xAAEC0      # per-state hero update, called from HERO_MAIN at UPDATE_HOOK
HERO_SET_STATE = 0xB72B0   # (r3 state, r4 flag)
STICK_TARGET = 0x9B380     # (f1 scale, r4 mode): target speed/heading from the stick   [RC2 0x82cc30]
ROTATE_HERO = 0x9B9EC      # (f1, f2, f3 euler): rotate the hero's orientation           [RC2 0x812b6c]
APPROACH = 0x109AF0        # (r3 float*, f1 target, f2 step)                             [RC2 0xb68540]
BUILD_VELOCITY = 0x9C1B0   # (f1 heading clamp): velocity from speed and heading         [RC2 0x57758]
SPRING_STEP = 0x109A68     # (r3 velocity*, f1 distance, f2 stiffness, f3 damping, f4 max speed) [RC2 0xb68490]
VEC_ADD = 0x5E7F54         # (r3 out, r4 a, r5 b)                                        [RC2 0x11bce44]
JOINT_POS = 0xF1114        # (r3 moby, r4 joint, r5 out vec4)                            [RC2 0xb5964c]
TRAIL = 0x1349F0           # (r3 moby, r4 pos, r5 vec4, r6 descriptor, r7 = 1)           [RC2 0xba8ee8]
HERO_SET_ANIM = 0x85300    # (r3 animation id, r4, f1 blend)                             [RC2 0x81b170]
VEC_LENGTH = 0x5E8030      # (r3 vec) -> f1                                              [RC2 0x11bcf20]
WALL_PROBE = 0x88208       # (f1 height, f2 reach, r5 = 0) -> 1 when a wall is ahead; unused by RC1 itself [RC2 0x813788]
CHOOSER = 0xA30E0          # weapon/gadget use, called first by the transition function   [RC2 0x834b98]
SURFACE = 0x83AC8          # reactions to the surface under Ratchet (ice, lava, water)    [RC2 0x8114e8]
ANGLE_DIFF = 0x5025E0      # (f1, f2) -> f1 - f2 wrapped                          [RC2 0x10d7370]
SPAWN = 0xEFA28            # (r3 class) -> new moby, 0 when none is free
FRAME_COUNTER = 0xA10710   # frames since the level started                           [RC2 0x156b070]
SPAWN_BOLTS = 0xFCD60      # (r3 source moby, r4/r5 value range, r6 flags, r7)
ICON_SPRITE = 0xCA3E4      # (r3 icon id, r4 version) -> sprite
ICON_DRAW = 0xCA0F4        # (r3 sprite, x, y, w, h, alpha): an icon of the menus (see mods/chargeboots/menu.py)
ITEM_TABLE = 0x721000      # 0x4c bytes per item: +0 name text id, +4 the gold version's, +8 slot, +0x10/+0x14 classes
CLASS_SLOT_MAP = 0xA354C0  # byte per class id -> model slot
MODEL_TABLE = 0xA34C00     # model pointer per slot
PLAY_SOUND_DEF = 0x15CE18  # (r3 definition, r4 flags, r5 moby, r6 = 0, r7 = 0x400) -> voice slot or -1
PLAY_MODEL_SOUND = 0x15D12C  # (r3 definition index, r4 flags, r5 moby): a sound of the moby's model
TEXT_LOOKUP = 0x7B740      # (r3 text id) -> string
# Help messages. Text table: 16-byte entries {string, id, ..}, the pointer to it at TEXT_TABLE,
# their number at TEXT_COUNT. SHOW_MESSAGE(text id, message index) puts a help message up in place
# of the one showing; the index is that of its 8-byte record in the saved block 0xa1000c (+0 how
# often it was shown; 0xffff there keeps it from showing), 0x94 of them, the game's own up to
# 0x8b. CANCEL_MESSAGE() takes the one showing down.
SHOW_MESSAGE = 0x7B4F0
CANCEL_MESSAGE = 0x7B458
TEXT_TABLE = 0xA1A800
TEXT_COUNT = 0x7208B0
SPRINTF = 0x5CD2A8         # (r3 buffer, r4 format, r5...)
MOBY_ARRAY = 0xA390A0      # -> the mobys, 0x100 bytes each, ended by one with +0x20 = 0xff
PLANET = 0x969C70          # the level loaded (0..18)
BOLT_FLY = 2               # SPAWN_BOLTS flag: the bolts fly to Ratchet at once
MENU_FRAME_CLASS = 0x472   # the pause menu's box frames, one animation of the model per box
MODEL_SLOTS = 0xE0         # the number of model slots (MODEL_TABLE); a slot from CLASS_SLOT_MAP is below it
# Voice table: 0x70 bytes per voice; +0x74 state (0 = free, 7 = queued), +0x78 definition,
# +0x88 moby to follow (set by RC1's play-model-sound 0x15d12c after PLAY_SOUND_DEF).
VOICES = 0x963760

# Hook sites more than one mod uses (Hook(..., chain=True)).
FRAME_HOOKS = (0x8C3FC, 0x955A0)   # both bl HERO_MAIN sites (in 0x8c3d0 and 0x954c8)
UPDATE_HOOK = 0x8B93C              # bl HERO_UPDATE in HERO_MAIN
# The transition function 0xbe228 [RC2 0x84adb0] runs checks common to all states, then switches
# on the state at TRANS_HOOK (r19 = hero) and leaves through TRANS_EXIT.
CHOOSER_HOOK = 0xBE2FC             # bl CHOOSER
TRANS_HOOK = 0xBE71C               # lwz r3, 0x2084(r19)
TRANS_HOOK_WORD = 0x80732084
TRANS_EXIT = 0xC81A8
# Behind the HUD's loop over its widgets in 0xd56d8, the last thing in a frame's update (0x166fb0):
# what is set there holds for the frame's picture (a moby's colour, which the level's lighting
# sets again every frame before). r30 and r31 are the HUD's (r31 = its widgets are drawn).
HUD_HOOK = 0xD5A68                 # ori r3, r30, 0
HUD_HOOK_WORD = 0x63C30000
SURFACE_HOOKS = (0x8C400, 0x955A4)  # both bl SURFACE sites, right after the bl HERO_MAIN ones
# Whatever drops bolts (a broken crate, a dead enemy) goes through 0xfd8d0, which works out their
# value and a flags word and calls SPAWN_BOLTS here.
BOLTS_HOOK = 0xFDCC8               # bl SPAWN_BOLTS

# Test input (the armor mod's, taken over): the pad read copies the first port with data to PAD at
# its six call sites; behind it the buttons in STATE S_TEST_HELD (PAD's bits, 0x10000 = left stick
# forward) are added to PAD's three held words, and for the next S_TEST_PRESS_N reads to the
# pressed words and the newest entry of the press history. tools/pad.py drives it.
PAD_READ = 0x11E2D4
PAD_READ_SITES = (0x12284, 0x1313C, 0xE14A0, 0xE14BC, 0xE14F8, 0xE1528)

# Items (table ITEM_TABLE): the Shrink Ray takes the Morph-o-Ray's place (plan D2).
ITEM_SUCK_CANNON = 0x09
ITEM_MORPH_O_RAY = 0x15
GOLD = 0x969CA8            # byte per item id: its gold version is owned
AMMO = 0x96C0AC            # int per item id
HERO_HAND_ITEM = 0x10B8    # hero +: the item in his hand
HERO_HAND_MOBY = 0x1090    # hero +: the moby of the weapon in his hand

# Code: the routines and constants go into the zero padding between the end of the R+X segment
# (0x6fd5e8) and 0x700000, then behind the data of the segment FAR_CODE, which is made
# executable for it; all of the game's code is within reach of a branch from there.
CAVE_START = 0x6FD600
SEG_END = 0x700000
# State: zero-initialised memory appended to the RW segment's bss (old end 0x1606310); its layout
# is shrinkray/layout.py.
STATE = 0x1606320
STATE_END = 0x1608320
# Data: loaded through the ELF's three unused PT_LOAD entries (program header index, address),
# 16-byte aligned: "ro" read-only, "rw" writable (flags 6), "rw2" writable with flags 0x6600006.
SEGMENTS = {"ro": (2, 0x1610000), "rw": (3, 0x1670000), "rw2": (4, 0x1680000)}   # (ro grew past 0x1630000 with the menu models, 2026-11-16)
FAR_CODE = "ro"
