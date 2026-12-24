"""Firing (plan Phase 2 step 1): the Morph-o-Ray fires as ever (pose, beam, sound), but locks and
morphs nothing, and the mod learns that it fired and from where.

AIM_HOOK is the Morph-o-Ray update's call of its aim (0x2c79c0, bl AIM; NOTES.md S2). The update
only calls it while firing (Circle held, in the states that allow it), with r5:r6 the muzzle (the
weapon's variables +0..+0xc, its joint 0 put there by JOINT_POS the same frame). sr_aim keeps the
muzzle (S_MUZZLE), notes the frame (S_FIRE_FRAME = S_FRAMES), and returns 0: no target, so the
update takes its no-target path and no meter fills, nothing turns into a chicken.

The update runs in the moby loop, after sr_frame and before HUD_HOOK, so the beam's work is done
at HUD_HOOK (sr_beam): firing this frame means S_FIRE_FRAME == S_FRAMES.

The rules (RULES, in the tune block behind held.py's fit, writable for tuning live) are read with
r30 = TUNE by the beam's routines.
"""
import math
import struct

from . import audio

# Bosses (NOTES.md, 2026-11-16): the classes whose update makes the boss health meter (HUD widget type
# 0x16 or 0x11, 0xc8444): 0x452 (Umbris, the Snagglebeast), 0x58e (Veldin 2, Drek), 0x41b (Blarg Station),
# 0x184 (Gemlik Base, Qwark), and 0x415, 0x504, 0x123, 0x1aa (in no level's model table)
BOSSES = (0x452, 0x58E, 0x41B, 0x184, 0x415, 0x504, 0x123, 0x1AA)


def safe_test(cls, tune, tmp, label):
    """Assembly: branch to label when register cls holds one of R_SAFE_CLASSES (tune: TUNE)."""
    return "".join(f"""    lhz {tmp}, {{R_SAFE_CLASSES}} + {2 * k}({tune})
    cmpw {cls}, {tmp}
    beq {label}
""" for k in range(8))

AIM_HOOK = 0x2C79C0
AIM = 0x2C5358
RAY = 0x57820                      # (r3 from vec4*, r4 to vec4*, r5 flags, r6 moby left out, r7 0) -> r3 not 0 on a hit [Boxbreaker coop]
RAY_WALLS = 2                      # the flags Boxbreaker's co-op camera and mini Clank use for walls and floors
WALL_HIT = 0xA10958                # the moby the hero's collision ran into last (0xa10940 +0x18) [Boxbreaker trace.py]
HERO_WALL = 0x257                  # hero +: byte, set while his collision touches something

KIND_ENEMY, KIND_CRATE, KIND_NPC, KIND_VENDOR = 1 << 5, 1 << 9, 1 << 14, 1 << 15
# Kind 14 (model +0x46) taken to be NPCs: 3 of them on Kerwan (classes 0x37a, 0x38d, 0x392), 1 on
# Oltanis (0x353); kind 15 is one moby on both (class 0x25c), taken to be the vendor (the user, 2026-11-15:
# "the vendor should be shrinkable": in, resized only); kind 11 is the
# level's plants and decals, 13 interactive things (cranks), 16 the ship and props. NPCs are only
# resized: R_HARM_KINDS (enemies, crates) are the ones that can be stomped, overloaded, popped or hurt.
# Polarity (Phase 5): the button R_TOGGLE (a PAD bit; R2 = 2 by default: in RC1 it only does what R1
# does, crouch [notes]) flips S_MODE (0 shrink, 1 grow) while the Shrink Ray is in his hand; the game
# never sees that button then (sr_toggle clears it from PAD's held and pressed words after every pad
# read). The new mode shows as a help message: MODE_TEXT_ID's text entry is pointed at the mode's
# string (an id that only says "You got the Morph-o-Ray again!") and SHOW_MESSAGE(MODE_TEXT_ID,
# MESSAGE_INDEX) puts it up (the last record of the help messages' saved block, free [notes]).
BUTTONS = dict(r2=0x2, l2=0x1, triangle=0x10, r1=0x8, l1=0x4, select=0x100)
MODE_TEXT_ID = 0x53E0
MESSAGE_INDEX = 0x93
MODE_TEXTS = ("Shrink Ray: \x0cShrink\x08", "Shrink Ray: \x0cGrow\x08")

# The rules: (name, format, default, what it is)
RULES = (
    ("R_MIN", "f", 0.2, "the smallest a target gets (times its own size)"),
    ("R_RATE", "f", 0.035, "each frame the beam holds it, the size moves this part of the way to R_MIN"),
    ("R_STOMP", "f", 0.35, "below this size running into it squashes it"),
    ("R_RANGE2", "f", 22.0 ** 2, "the beam's reach, squared"),
    ("R_COS_CONE", "f", math.cos(math.radians(14)), "a new target: within this angle of where he faces"),
    ("R_COS_KEEP", "f", math.cos(math.radians(30)), "the held target: kept within this angle"),
    ("R_VERT_SLOPE2", "f", 0.8 ** 2, "and above or below the muzzle by at most R_VERT_PAD + this x the distance (squared)"),
    ("R_VERT_PAD", "f", 1.5, ""),
    ("R_REACH", "f", 0.55, "Ratchet's body for the stomp: touching within this plus the target's size"),
    ("R_DAMAGE", "f", 1000.0, "the stomp's damage (the game's own, with the wrench flag)"),
    ("R_INV_1024", "f", 1 / 1024, ""),
    ("R_ZERO", "f", 0.0, ""),
    ("R_ONE", "f", 1.0, ""),
    ("R_SQUASH_INV", "f", 1 / 6, "1 / the frames a stomped target takes to squash flat"),
    ("R_DZ_LO", "f", -0.8, "the stomp: his feet from this far below the target's place"),
    ("R_DZ_HI", "f", 1.8, "to this far above it"),
    ("R_DOWN", "4f", (0.0, 0.0, -1.0, 0.0), "the stomp's direction"),
    ("R_FULL_EPS", "f", 0.01, "overload: at most this above R_MIN counts as the smallest"),
    ("R_INSTAB_RATE", "f", 1 / 90, "instability gained a frame held at the smallest (1.5 s to pop)"),
    ("R_INSTAB_DECAY", "f", 1 / 120, "instability lost a frame without the beam"),
    ("R_THREE", "f", 3.0, ""),
    ("R_TRI_INV", "f", 1 / 16, ""),
    ("R_PULSE", "f", 0.6, "the pulse: up to this much bigger at full instability"),
    ("R_POP_GROW", "f", 0.6, "the pop: it swells this much bigger"),
    ("R_POP_INV", "f", 1 / 5, "1 / R_POP_FRAMES"),
    ("R_BLAST2", "f", 6.0 ** 2, "the blast's reach, squared"),
    ("R_CHAIN_INSTAB", "f", 0.85, "a shrunken target the blast reaches: its instability at least this"),
    ("R_DELAY_K", "f", 0.4, "and it waits this x its distance squared frames"),
    ("R_BLAST_DAMAGE", "f", 3.0, "anything else in reach takes this"),
    ("R_SHAKE", "f", 0.12, "the camera shake's strength"),
    ("R_MAX", "f", 3.0, "grow mode: the biggest a target gets (times its own size)"),
    ("R_GROW_RATE", "f", 0.02, "grow mode: the part of the way to R_MAX a frame"),
    ("R_GIANT_BODY", "f", 0.6, "a giant's body for Ratchet: this x its grown radius about its place"),
    ("R_GIANT_TALL", "f", 1.6, "and this x its grown radius high"),
    ("R_HERO_BODY", "f", 0.45, "Ratchet's own radius for that"),
    ("R_SUCK", "f", 0.4, "the Suck Cannon takes an enemy smaller than this"),
    ("R_SELF", "f", 0.25, "mini-Ratchet's size"),
    ("R_SELF_RATE", "f", 0.12, "the part of the way there a frame"),
    ("R_SELF_SNAP", "f", 0.01, ""),
    ("R_HERO_SCALE", "f", 0.1458333283662796, "his moby's own scale"),
    ("R_SPEED_K", "f", 0.6, "speed: a target moves 1 + this x (size - 1) as fast"),
    ("R_SPEED_MIN", "f", 0.3, "but no slower than this"),
    ("R_SPEED_MAX", "f", 1.5, "and no faster than this (a longer step could push it through a wall)"),
    ("R_SPEED_JUMP", "f", 2.0, "a step longer than this a frame is a teleport: left as it is"),
    ("R_SELF_SPEED_K", "f", 2 / 3, "mini-Ratchet moves 1 + this x (size - 1) as fast (0.25 -> 0.5)"),
    ("R_CAM_K", "f", 0.7, "mini-Ratchet's camera comes to 1 + this x (size - 1) of its distance"),
    ("R_CAM_HEAD", "f", 0.9, "toward the point of its view nearest this far over his feet"),
    ("R_CAM_DROP", "f", 1.2, "and lowers by this x (1 - size) (0.45 was too high for the user)"),
    ("R_DMG_K", "f", 1.0, "a shrunken enemy's hit counts 1 + this x (size - 1)"),
    ("R_DMG_MIN", "f", 0.1, "but at least this"),
    ("R_SELF_BIG", "f", 2.5, "giant Ratchet's size (the long hold in grow mode)"),
    ("R_STEP_UP", "f", 0.5, "the ray for his longer step: this far over his feet"),
    ("R_SELF_FX_FROM", "f", 0.02, "puffs about him while his size is this far from where it goes"),
    ("R_SELF_FX_UP", "f", 0.6, "at this x his size over his feet"),
    ("R_SELF_FX_SCATTER", "f", 0.15, ""),
    ("R_STEP_FROM", "f", 2.3, "giant Ratchet's feet hurt from this size up"),
    ("R_STEP_SPEED", "f", 0.01, "while he walks at least this fast (units a frame)"),
    ("R_STEP_REACH", "f", 0.6, "within this x his size of his feet"),
    ("R_STEP_HIGH", "f", 1.5, "and this far above or below them"),
    ("R_STEP_DAMAGE", "f", 3.0, "the damage a frame (the game's own, the wrench's flag)"),
    ("R_STEP_SHAKE", "f", 0.08, "the camera's thud"),
    ("R_JUMP_K", "f", 1.0, "his rise in the air: 1 + this x (size - 1) as high"),
    ("R_JUMP_MIN", "f", 0.2, ""),
    ("R_JUMP_IMPULSE", "f", 0.03, "a rise of his vertical speed by more than this a frame is a push (a jump)"),
    ("R_JUMP_MAX", "f", 2.5, ""),
    ("R_SPAWN_NEAR", "f", 1.5, "a new moby this near a resized one (plus R_SPAWN_BODY x its radius) takes its size"),
    ("R_SPAWN_BODY", "f", 1.5, ""),
    ("R_SPAWN_HERO", "f", 1.2, "near resized Ratchet: within this x his size"),
    ("R_REGROW_RATE", "f", 0.02, "regrowing: the part of the way back to 1 a frame"),
    ("R_RELEASE_EPS", "f", 0.01, "an entry this near 1, unheld, is let go"),
    ("R_SAFE_CLASSES", "8H", BOSSES, "classes that are only resized, never hurt, within R_BOSS_MIN..R_BOSS_MAX (bosses; 0 = none)"),
    ("R_LOOK", "i", 0, "the gun's look: 0 Size Matters' own, 1 with glowing coils (in the mode's colour), 2 coils and a polarity switch"),
    ("R_GIANT_DMG_K", "f", 0.5, "a grown enemy's hit costs 1 + K x (size - 1) times the points (0: as ever)"),
    ("R_HALF", "f", 0.5, ""),
    ("R_BOSS_MIN", "f", 0.2, "the smallest one of R_SAFE_CLASSES gets (0.5 until 2026-11-17)"),
    ("R_BOSS_MAX", "f", 1.5, "the biggest one of R_SAFE_CLASSES gets (a boss in a closed arena)"),
    ("R_GROW_WALLS", "i", 1, "1: a growing target stops once it touches a wall or a ceiling (0: grows through them)"),
    ("R_ROOM_K", "f", 1.0, "... measured this far out, times its grown radius"),
    ("R_SPAWN_SKIP_KINDS", "i", KIND_ENEMY | KIND_CRATE | KIND_NPC | KIND_VENDOR, "new mobys of these kinds keep their own size"),
    ("R_CAM_FLOOR", "f", 0.25, "mini-Ratchet's camera: never lower than this over his feet"),
    ("R_SELF_STATES", "i", (1 << 0) | (1 << 2) | (1 << 3) | (1 << 7) | (1 << 0xE), "hero states his speed is scaled in (idle, walk, skid, jump, double jump)"),
    ("R_JUMP_STATES", "i", (1 << 7) | (1 << 0xE), "hero states a push counts in without the ground last frame (jump, double jump)"),
    ("R_KINDS", "i", KIND_ENEMY | KIND_CRATE | KIND_NPC | KIND_VENDOR, "a bit per model kind (model +0x46) the beam may take"),
    ("R_HARM_KINDS", "i", KIND_ENEMY | KIND_CRATE, "the kinds that can be stomped, overloaded, popped or hurt"),
    ("R_RAY_FLAGS", "i", RAY_WALLS, "the line of sight ray's flags"),
    ("R_SQUASH_FRAMES", "i", 6, ""),
    ("R_SPEED_ON", "i", 1, "1: speeds follow sizes (enemies and mini-Ratchet)"),
    ("R_CAM_ON", "i", 1, "1: the camera comes closer to mini-Ratchet"),
    ("R_DMG_ON", "i", 1, "1: shrunken enemies do a share of the damage"),
    ("R_SELF_FX_COUNT", "i", 1, "puffs a frame while his size changes (3 filled the screen with the camera close)"),
    ("R_STEP_FRAMES", "i", 20, "frames between the thuds"),
    ("R_GONE_FRAMES", "i", 30, "a dead target stays this many frames for its debris (spawn.py)"),
    ("R_REGROW_AFTER", "i", 0, "untouched this many frames, a target regrows (0: never)"),
    ("R_REGROW_NPC", "i", 0, "NPCs, the vendor and bosses regrow after this many frames untouched (0: never, the default since 2026-11-17)"),
    ("R_SPAWN_ON", "i", 1, "1: shots and debris take their maker's size"),
    ("R_SUCK_ON", "i", 1, "1: shrunken enemies can be sucked up"),
    ("R_TOGGLE", "i", BUTTONS["r2"], "the PAD bit that flips shrink and grow (0: none)"),
    ("R_HOLD_FRAMES", "i", 30, "the toggle held this long: mini-Ratchet (shorter: shrink/grow)"),
    ("R_SELF_TIME", "i", 0, "mini-Ratchet ends by itself after this many frames (0: never)"),
    ("R_SELF_SPHERE", "i", 0, "1: his collision sphere shrinks with him (default: it keeps its size)"),
    ("R_SND_SELF", "i", audio.SND["self"], "sound when Ratchet gets smaller: 0 none, 1..255 his sound definition + 1, 256 + k Size Matters' sound k (audio.py)"),
    ("R_SND_SELF_BIG", "i", audio.SND["self_big"], "... when he gets bigger"),
    ("R_SND_TOGGLE", "i", audio.SND["toggle"], "... when the beam flips shrink and grow"),
    ("R_SND_STOMP", "i", audio.SND["stomp"], "... at a stomp"),
    ("R_SND_POP", "i", audio.SND["pop"], "... at a pop (the game's explosion plays anyway)"),
    ("R_SND_FIRE", "i", audio.SND["fire"], "... when the beam starts"),
    ("R_SND_BEAM", "i", audio.SND["beam"], "the beam's loop (0: the Morph-o-Ray's own)"),
    ("R_SND_HOLD", "i", audio.SND["hold"], "the loop at the held target"),
    ("R_SND_WARN", "i", audio.SND["warn"], "the overload's warning"),
    ("R_SND_PITCH_K", "f", 900.0, "a resized moby's own sounds: pitch K x (1 - size) shrunk, K x (1 / size - 1) grown (0: as ever)"),
    ("R_PITCH_K", "f", 1100.0, "the held target's loop: pitch K x (1 - size) shrunk, K x (1 / size - 1) grown"),
    ("R_WARN_PITCH", "f", 900.0, "the warning and the loop go up this much at full instability"),
    ("R_WARN_SLOW", "i", 40, "frames between warnings as the overload starts"),
    ("R_WARN_FAST", "i", 7, "... as it is about to pop"),
    ("R_WARN_SPARKS", "i", 3, "yellow sparks at the target with each warning"),
    ("R_GIVE", "i", 0, "1: the Morph-o-Ray (the Shrink Ray) is unlocked at every level load (--sr-give, for tests)"),
    ("R_POP_FRAMES", "i", 5, "the frames it swells before it bursts"),
    ("R_MAX_POPS", "i", 2, "pops that start in one frame, at most"),
    ("R_SHAKE_FRAMES", "i", 14, ""),
    ("R_OUT_DMG_K", "f", 0.5, "his hits (wrench, weapons) do 1 + this x (his size - 1) times the damage (0: as ever)"),
    ("R_OUT_DMG_MIN", "f", 0.1, "but at least this"),
    ("R_BOSS_DMG_K", "f", 1.125, "a shrunken boss's hits and shots count as from size 1 + this x (size - 1) (0.1 at 0.2)"),
    ("R_BOSS_TAKE_K", "f", 1.5, "a shrunken boss takes 1 + this x (1 - size) times the damage (2.2 at 0.2)"),
    ("R_BOSS_STOMP_DAMAGE", "f", 10.0, "a stomp on a shrunken boss (Drek has 500) [assumed: to tune]"),
    ("R_BOSS_STOMP_FRAMES", "i", 60, "frames between stomps on a boss"),
    ("R_GIANT_ARMOR", "i", 1, "1: giant Ratchet takes hits as from enemies his size smaller (a hit from a source of size s counts as s / his size)"),
)
RULES_AT = 0x40                    # in the tune block, behind held.py's T_* (0x34 bytes)


def _layout():
    out, at = {}, RULES_AT
    for name, fmt, _v, _d in RULES:
        size = struct.calcsize(">" + fmt)
        at += -at % (16 if size == 16 else 4)
        out[name] = at
        at += size
    return out, at


RULE_AT, RULES_END = _layout()
globals().update(RULE_AT)


def rules_data(overrides=None):
    """The rules' bytes from RULES_AT to RULES_END."""
    out = bytearray(RULES_END - RULES_AT)
    for name, fmt, value, _d in RULES:
        value = (overrides or {}).get(name, value)
        struct.pack_into(">" + fmt, out, RULE_AT[name] - RULES_AT, *(value if isinstance(value, tuple) else (value,)))
    return bytes(out)


ASM_WEAPON = """
# sr_aim: replaces bl AIM in the Morph-o-Ray's update (r3 its moby, r5:r6 the muzzle vec4) -> r3 0
sr_aim:
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    std 5, {S_MUZZLE}(4)
    std 6, {S_MUZZLE} + 8(4)
    lwz 5, {S_FRAMES}(4)
    stw 5, {S_FIRE_FRAME}(4)
    lwz 5, {S_FIRES}(4)
    addi 5, 5, 1
    stw 5, {S_FIRES}(4)
    li 3, 0
    blr

# sr_is_boss (r3 moby; r30 TUNE) -> r3 1 when its class is one of R_SAFE_CLASSES (leaf; r4, r5)
sr_is_boss:
    lhz 4, 0xa6(3)
""" + safe_test(4, 30, 5, "sib_yes") + """    li 3, 0
    blr
sib_yes:
    li 3, 1
    blr

# sr_harmable (r3 moby; r30 TUNE) -> r3 not 0 when its kind is one of R_HARM_KINDS (leaf; r4, r5)
sr_harmable:
    lwz 4, 0x24(3)
    cmpwi 4, 0
    beq shm_no
    lhz 4, 0x46(4)
    cmplwi 4, 31
    bgt shm_no
    lwz 5, {R_HARM_KINDS}(30)
    srw 5, 5, 4
    andi. 5, 5, 1
    beq shm_no
    lhz 4, 0xa6(3)                  # not one of R_SAFE_CLASSES (resized only: bosses)
""" + "".join(f"""    lhz 5, {{R_SAFE_CLASSES}} + {2 * k}(30)
    cmpw 4, 5
    beq shm_no
""" for k in range(8)) + """    li 3, 1
    blr
shm_no:
    li 3, 0
    blr

# sr_beam: at HUD_HOOK, the beam's work for the frame (the target, the sizes, the stomp)
sr_beam:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    lis 30, {TUNE_HA}
    addi 30, 30, {TUNE_LO}
    bl sr_sk_tick
    bl sr_target
    bl sr_scale
    bl sr_strands
    bl sr_spawns
    bl sr_puffs
    bl sr_tip
    bl sr_audio
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
"""

ASM_MODE = """
# sr_toggle: behind every pad read (from sr_pad): with the Shrink Ray in hand, R_TOGGLE is noted
# (S_TOGGLE_NOW; a tap flips the mode, a long hold is mini-Ratchet: hero.py sr_button), and the game
# does not see that button (leaf; r3..r10)
sr_toggle:
    lis 3, {HERO_HA}
    addi 3, 3, {HERO_LO}
    lwz 4, {HERO_HAND_ITEM}(3)
    cmpwi 4, {ITEM_MORPH_O_RAY}
    beq stt_hand
    lis 3, {STATE_HA}               # another item: no button held for us (the review)
    addi 3, 3, {STATE_LO}
    li 4, 0
    stw 4, {S_TOGGLE_NOW}(3)
    blr
stt_hand:
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lwz 6, {R_TOGGLE}(5)
    cmpwi 6, 0
    beqlr
    lis 3, {PAD_HA}
    addi 3, 3, {PAD_LO}
    lis 8, {STATE_HA}
    addi 8, 8, {STATE_LO}
    lwz 4, 0xa0(3)                  # held now? (sr_button decides, once a frame: hero.py)
    and 7, 4, 6
    stw 7, {S_TOGGLE_NOW}(8)
stt_hide:
""" + "".join(f"""    lwz 4, {off:#x}(3)
    andc 4, 4, 6
    stw 4, {off:#x}(3)
""" for off in (0xa0, 0xa4, 0xb0, 0xb4, 0xc0, 0xc4)) + """    blr

# sr_mode_show (r31 STATE): once a frame; the help message for a new mode
sr_mode_show:
    lwz 3, {S_MODE_SHOW}(31)
    cmpwi 3, 0
    beqlr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    li 3, 0
    stw 3, {S_MODE_SHOW}(31)
    lis 3, {TEXT_TABLE_HA}          # MODE_TEXT_ID's entry -> the mode's string
    lwz 3, {TEXT_TABLE_LO}(3)
    cmpwi 3, 0
    beq sms_out
    lis 4, {TEXT_COUNT_HA}
    lwz 4, {TEXT_COUNT_LO}(4)
    cmpwi 4, 0
    ble sms_out
    mtctr 4
    lis 5, 0
    ori 5, 5, {MODE_TEXT_ID}
sms_find:
    lwz 6, 4(3)
    cmpw 6, 5
    beq sms_found
    addi 3, 3, 16
    bdnz sms_find
    b sms_out
sms_found:
    lis 4, {MODE_TEXTS_HA}
    addi 4, 4, {MODE_TEXTS_LO}
    lwz 5, {S_MODE}(31)
    slwi 5, 5, 2
    lwzx 4, 4, 5
    stw 4, 0(3)
    lis 3, 0
    ori 3, 3, {MODE_TEXT_ID}
    li 4, {MESSAGE_INDEX}
    bl {SHOW_MESSAGE}
sms_out:
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
