"""The beam's colours (plan Phase 2 step 3): the Morph-o-Ray's own beam, in Drek's colours.

The Morph-o-Ray's beam (update 0x2c5f88, draw callback 0x2c8ff8) takes its colours from game data at
BEAM_DATA (0x7bd3b0..): two strands (0x7bd3d4 red, 0x7bd3d8 blue), the white core of each strand
(0x7bd3d0), the violet tube round the beam (0x7bd3e0, gold 0x7bd3e4) and its rings (0x7bd3b0, gold
0x7bd3b4). Drek's ray that shrinks Giant Clank (0x29a5a8) is this same beam: it calls 0x2c5f88 and
sets the strands to yellow 0x207f7f and cyan 0x7f7f20, nothing else [checked: ELF]. sr_strands
writes all of them each frame at HUD_HOOK from the look's colours (S_LOOK: 0 shrink, 1 grow,
2 overload), so the shrink look is Drek's (its rings pale blue instead of violet, by choice).

The muzzle and impact flashes are six calls in 0x2c5f88 that take a colour (AABBGGRR, 0x7f = full)
in r7 (NOTES.md): four of BEAM_DRAW (0x12f8c0; blue 0x7f7f2020, red 0x7f20207f, white cores) and two
of BEAM_STRAND (0x135678; one of five colours at random, and white). Each goes through sr_tint_a /
sr_tint_b, which keep the alpha byte and put in the look's colour: white -> core, full red (red,
yellow, magenta) -> B, the others -> A; then jump to the game's function (r3..r10 and the float
arguments untouched). The overload flickers to its core every other two frames.

The colours are in the tune block (T_COLORS: per look {A, B, core, tube, rings}; A, B and core
00BBGGRR, tube and rings AABBGGRR), for tuning live.
"""
import math
import struct

BEAM_DRAW, BEAM_STRAND = 0x12F8C0, 0x135678
BEAM_DRAW_SITES = (0x2C68B4, 0x2C6904, 0x2C6994, 0x2C69E4)
BEAM_STRAND_SITES = (0x2C6CB4, 0x2C6CF0)
CORE = 0x7F7F7F
# The Morph-o-Ray beam's colour words, from BEAM_DATA [checked: ELF; read by 0x2c8468, 0x2c8808, 0x2c8ff8]
BEAM_DATA = 0x7BD3B0
BD_RINGS, BD_RINGS_GOLD, BD_WHITE, BD_STRAND_B, BD_STRAND_A, BD_TUBE, BD_TUBE_GOLD = 0, 4, 0x20, 0x24, 0x28, 0x30, 0x34
LOOKS = ("shrink", "grow", "overload")
# per look {A, B, core (00BBGGRR), tube, rings (AABBGGRR)}; 0x7f full
COLORS = ((0x7F7F20, 0x207F7F, 0x7F7F7F, 0x307F6020, 0x307F6020),   # shrink: Drek's cyan and yellow, pale blue rings
          (0x10387F, 0x20107F, 0x50707F, 0x4010307F, 0x4010307F),   # grow: orange and red
          (0x007F7F, 0x307F7F, 0x7F7F7F, 0x40007F7F, 0x40007F7F))   # overload: yellow and pale yellow
LOOK_SIZE = 0x14
T_COLORS = 0x280                    # in the tune block, behind the rules (weapon.RULES_END)
# Puffs at the target while the beam holds it (sr_puffs): the game's PUFF (0x123390, the glow a
# breaking crate gives off; its arguments as Boxbreaker's mods/weaponlevels/fx.py found them), two
# a frame at the target's centre (S_RAY_TO, the line of sight ray's end), in the look's colour.
PUFF = 0x123390
PUFF_COLORS = (0x10FFE060, 0x102070FF, 0x3000E8FF)   # AABBGGRR per look: cyan, orange, yellow
T_PUFF_COLORS = T_COLORS + 0x40
T_PUFF_VEL, T_PUFF_DIST, T_PUFF_SCATTER, T_PUFF_FRAMES, T_PUFF_COUNT = (
    T_PUFF_COLORS + 0x18, T_PUFF_COLORS + 0x28, T_PUFF_COLORS + 0x2C, T_PUFF_COLORS + 0x30, T_PUFF_COLORS + 0x34)
T_BURST_STOMP, T_BURST_POP, T_BURST_COUNT, T_BURST_SCATTER = (
    T_PUFF_COLORS + 0x38, T_PUFF_COLORS + 0x3C, T_PUFF_COLORS + 0x40, T_PUFF_COLORS + 0x44)
BURSTS = (0x40FFC040, 0x4000E0FF)    # AABBGGRR: the stomp's cyan, the pop's yellow
# The mode at the gun's tip (the user, 2026-11-17: "I want to see if the shrink ray is in grow or in
# shrink mode ... with small particles 'funken'", then "like small lightning spark coming out of the
# tip of the ray, like every second"). T_TIP_KIND 2 (the default): a small lightning bolt every
# T_TIP_EVERY frames, drawn T_BOLT_FLICKER frames running (jagged anew each frame: it crackles):
# T_BOLT_SEGS segments from the tip along the barrel's direction (row 2), each T_BOLT_LEN long plus
# RANDOM -/+T_BOLT_JITTER per axis (both times the carrier's scale: mini-Ratchet's is mini), each
# drawn as T_BOLT_DOTS small PUFFs (white glow, tinted by the mode's colour; T_BOLT_STEP = 1/dots),
# alive T_BOLT_LIFE frames, the mode's two colours dot by dot (T_TIP_COLORS, T_TIP_COLORS2). The default tip is where the game's beam starts (S_MUZZLE while firing,
# taken into the carrier's frame: 0.007 -0.055 0.155, the same in two samples [checked live]).
# Kinds 1 (sparks) and 0 (puffs) as before:
# shrink mode, with small particles 'funken' coming out of it at the tip"; then "I want sparks, not
# the puffs"): sr_tip makes T_TIP_COUNT particles every T_TIP_EVERY frames at the tip, in S_MODE's
# colours (shrink cyan, grow orange), while the gun is in his hand and no scene plays. T_TIP_KIND 1:
# the game's SPARK (0x1268f8, the Thruster-Pack flame's sparks: they fly by their velocity [Boxbreaker
# NOTES]), out of the muzzle along the barrel (row 2) at T_TIP_SPEED plus RANDOM -/+T_TIP_SCATTER each
# axis; its texture is a flame that a tint cannot make blue, so a mode's T_TIP_SLOTS (not 0) gives the
# new particle (+2, index [PARTICLE_NEXT] before the call) another texture slot. 0: small PUFFs.
# The tip: the model's muzzle ring centre (model units, measured from the mesh: x 0.038, y -0.116,
# top z 0.380), through the carrier's rows +0xc0.. and scale +0x2c (rows are unit vectors [checked
# live]) from its place +0x10.
SPARK, RANDOM = 0x1268F8, 0xFCBE8        # (pos, vel, colour, colour, -, frames, 1; f1 reach^2); (f1 from, f2 to) -> f1 [Boxbreaker]
PARTICLES, PARTICLE_NEXT = 0xA51FC0, 0xA51FC4   # [particles] 0x1000 x 0x40 (+0 type, +2 texture slot), the next index [Boxbreaker]
T_TIP = (T_PUFF_COLORS + 0x48 + 15) & ~15
T_TIP_VEL, T_TIP_COLORS, T_TIP_FRAMES, T_TIP_EVERY, T_TIP_COUNT, T_TIP_SIZE, T_TIP_SCATTER, T_TIP_KIND = (
    T_TIP + 0x10, T_TIP + 0x20, T_TIP + 0x28, T_TIP + 0x2C, T_TIP + 0x30, T_TIP + 0x34, T_TIP + 0x38, T_TIP + 0x3C)
T_TIP_COLORS2, T_TIP_SLOTS, T_TIP_SPEED, T_TIP_REACH = T_TIP + 0x40, T_TIP + 0x48, T_TIP + 0x50, T_TIP + 0x54
T_BOLT_SEGS, T_BOLT_DOTS, T_BOLT_LEN, T_BOLT_JITTER, T_BOLT_VEL = T_TIP + 0x60, T_TIP + 0x64, T_TIP + 0x68, T_TIP + 0x6C, T_TIP + 0x70
T_BOLT_FLICKER, T_BOLT_LIFE, T_BOLT_SIZE, T_BOLT_STEP = T_TIP + 0x80, T_TIP + 0x84, T_TIP + 0x88, T_TIP + 0x8C
T_BOLT_DIR = T_TIP + 0x90                # its direction in the gun's frame (x, y, z; unit), from turn and tilt
TIP_DIR = (170.0, -90.0)                 # degrees: turn (about the gun's y), tilt (about its x); 0 0 = along z; the user's, by hand (straight down the gun's -y)


def bolt_dir(turn, tilt):
    """(turn, tilt) in degrees -> the unit direction in the gun's frame (0, 0 is its z)."""
    a, b = math.radians(turn), math.radians(tilt)
    return (math.sin(a) * math.cos(b), math.sin(b), math.cos(a) * math.cos(b))
TIP_POINT = (-0.113, -0.365, 0.005)    # placed by the user by hand (tools/tip.py hand, 2026-11-17)
BOLT = dict(segs=4, dots=4, len=0.035, jitter=0.03, flicker=3, life=4, size=10000.0)   # (5 x 0.05 was long)
TIP_COLORS = (0x7FFFA020, 0x7F1070FF)    # AABBGGRR: shrink light blue (0xe0 green read as yellow-green), grow orange
TIP_COLORS2 = (0x7F20E0FF, 0x7F1818FF)   # the bolt's other colour, dot by dot (the user: "blue/yellow mixed",
                                         # "orange red"): shrink yellow, grow red; sparks fade to it
TIP_SLOTS = (1, 0)                       # shrink: the white glow (the flame cannot be blue), grow: the spark's flame
TIP_EVERY = 30                           # a bolt every 0.5 s (the user, 2026-11-17; sparks: 4 a frame was too many)
FX_END = T_TIP + 0xA0


def colors_data(tip_at=TIP_POINT, tip_every=TIP_EVERY, tip_dir=TIP_DIR):
    out = bytearray(FX_END - T_COLORS)
    assert len(COLORS) * LOOK_SIZE <= T_PUFF_COLORS - T_COLORS
    for k, look in enumerate(COLORS):
        struct.pack_into(">5I", out, LOOK_SIZE * k, *look)
    struct.pack_into(">3I", out, T_PUFF_COLORS - T_COLORS, *PUFF_COLORS)
    struct.pack_into(">4f", out, T_PUFF_VEL - T_COLORS, 0.0, 0.0, 0.015, 0.0)
    struct.pack_into(">ffii", out, T_PUFF_DIST - T_COLORS, 400000.0, 0.09, 22, 2)
    struct.pack_into(">IIif", out, T_BURST_STOMP - T_COLORS, *BURSTS, 8, 0.3)
    struct.pack_into(">4f", out, T_TIP - T_COLORS, *tip_at, 0.0)
    struct.pack_into(">4f", out, T_TIP_VEL - T_COLORS, 0.0, 0.0, 0.006, 0.0)
    struct.pack_into(">2I", out, T_TIP_COLORS - T_COLORS, *TIP_COLORS)
    struct.pack_into(">iiiffi", out, T_TIP_FRAMES - T_COLORS, 12, tip_every, 1, 40000.0, 0.012, 2)
    struct.pack_into(">iiff", out, T_BOLT_SEGS - T_COLORS, BOLT["segs"], BOLT["dots"], BOLT["len"], BOLT["jitter"])
    struct.pack_into(">iiff", out, T_BOLT_FLICKER - T_COLORS, BOLT["flicker"], BOLT["life"], BOLT["size"], 1.0 / BOLT["dots"])
    struct.pack_into(">4f", out, T_BOLT_DIR - T_COLORS, *bolt_dir(*tip_dir), 0.0)
    struct.pack_into(">2I2iff", out, T_TIP_COLORS2 - T_COLORS, *TIP_COLORS2, *TIP_SLOTS, 0.02, 10000.0)
    return bytes(out)


def _tint(label, target):
    return f"""
# {label}: replaces bl {target:#x} in the Morph-o-Ray's beam (r7 the colour): the look's colour, then on
{label}:
    lis 11, {{STATE_HA}}
    addi 11, 11, {{STATE_LO}}
    lwz 12, {{S_LOOK}}(11)
    lwz 0, {{S_FRAMES}}(11)
    mulli 12, 12, {LOOK_SIZE}
    lis 11, {{TUNE_HA}}
    addi 11, 11, {{TUNE_LO}} + {{T_COLORS}}
    add 11, 11, 12                  # r11 the look's colours
    cmplwi 12, 2 * {LOOK_SIZE}      # overload: its core every other two frames
    bne {label}_pick
    andi. 0, 0, 2
    li 12, 8
    bne {label}_set
{label}_pick:
    clrlwi 0, 7, 8                  # a white one takes the core colour
    lis 12, {CORE >> 16}
    ori 12, 12, {CORE & 0xFFFF}
    cmplw 0, 12
    li 12, 8
    beq {label}_set
    clrlwi 0, 7, 24                 # full red (red, yellow, magenta): B; else A
    cmplwi 0, 0x7f
    li 12, 4
    beq {label}_set
    li 12, 0
{label}_set:
    lwzx 12, 11, 12
    clrlwi 12, 12, 8
    rlwinm 7, 7, 0, 0, 7            # its alpha, our colour
    or 7, 7, 12
    b {target}
"""


ASM_FX = _tint("sr_tint_a", BEAM_DRAW) + _tint("sr_tint_b", BEAM_STRAND) + f"""
# sr_strands (r31 STATE, r30 TUNE; leaf): the look's colours into the Morph-o-Ray beam's own data
sr_strands:
    lwz 3, {{S_LOOK}}(31)
    mulli 3, 3, {LOOK_SIZE}
    addi 3, 3, {{T_COLORS}}
    add 3, 30, 3                    # r3 the look's colours: A, B, core, tube, rings
    lwz 4, 0(3)
    lwz 5, 4(3)
    lwz 6, 8(3)
    lwz 0, {{S_LOOK}}(31)           # overload: its core every other two frames
    cmpwi 0, 2
    bne sst_set
    lwz 0, {{S_FRAMES}}(31)
    andi. 0, 0, 2
    beq sst_set
    mr 4, 6
    mr 5, 6
sst_set:
    lis 7, {{BEAM_DATA_HA}}
    addi 7, 7, {{BEAM_DATA_LO}}
    stw 6, {BD_WHITE}(7)
    stw 5, {BD_STRAND_B}(7)
    stw 4, {BD_STRAND_A}(7)
    lwz 0, 12(3)
    stw 0, {BD_TUBE}(7)
    stw 0, {BD_TUBE_GOLD}(7)
    lwz 0, 16(3)
    stw 0, {BD_RINGS}(7)
    stw 0, {BD_RINGS_GOLD}(7)
    blr
"""

ASM_PUFFS = """
# sr_puffs (r31 STATE, r30 TUNE): the look's puffs at the held target
sr_puffs:
    lwz 3, {S_TARGET}(31)
    cmpwi 3, 0
    beqlr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 29, 0x80(1)
    lwz 29, {T_PUFF_COUNT}(30)
spf_next:
    cmpwi 29, 0
    ble spf_out
    lwz 5, {S_LOOK}(31)
    slwi 5, 5, 2
    addi 5, 5, {T_PUFF_COLORS}
    lwzx 5, 30, 5
    mr 6, 5
    addi 3, 31, {S_RAY_TO}
    addi 4, 30, {T_PUFF_VEL}
    li 7, 0
    lwz 8, {T_PUFF_FRAMES}(30)
    mr 9, 8
    li 10, 0
    li 0, 0
    std 0, 0x70(1)
    std 0, 0x78(1)
    lfs 1, {T_PUFF_DIST}(30)
    lfs 2, {T_PUFF_SCATTER}(30)
    bl {PUFF}
    addi 29, 29, -1
    b spf_next
spf_out:
    ld 29, 0x80(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""

ASM_BURST = """
# sr_burst (r3 place vec4, r4 colour AABBGGRR, r5 count; r30 TUNE): a burst of the game's puffs there
sr_burst:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    mr 29, 5
    mr 28, 4
    mr 27, 3
sbr_next:
    cmpwi 29, 0
    ble sbr_out
    mr 3, 27
    addi 4, 30, {T_PUFF_VEL}
    mr 5, 28
    mr 6, 28
    li 7, 0
    lwz 8, {T_PUFF_FRAMES}(30)
    mr 9, 8
    li 10, 0
    li 0, 0
    std 0, 0x70(1)
    std 0, 0x78(1)
    lfs 1, {T_PUFF_DIST}(30)
    lfs 2, {T_BURST_SCATTER}(30)
    bl {PUFF}
    addi 29, 29, -1
    b sbr_next
sbr_out:
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""

ASM_TIP = """
# sr_tip (r31 STATE, r30 TUNE): the mode's sparks at the gun's tip while it is in his hand
sr_tip:
    lwz 3, {T_TIP_EVERY}(30)
    cmpwi 3, 0
    beqlr
    lwz 4, {S_FRAMES}(31)           # every T_TIP_EVERY frames (a bolt: its first T_BOLT_FLICKER frames)
    divwu 5, 4, 3
    mullw 5, 5, 3
    subf 5, 5, 4
    lwz 6, {T_TIP_KIND}(30)
    cmpwi 6, 2
    li 6, 1
    bne stp_when
    lwz 6, {T_BOLT_FLICKER}(30)
stp_when:
    cmpw 5, 6
    bgelr
    lis 3, {SCENE_FLAG_HA}          # not in a scene
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xd0(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    std 27, 0x90(1)
    std 26, 0x98(1)
    bl sr_holding
    cmpwi 3, 0
    beq stp_out
    bl sr_carrier
    mr. 29, 3
    beq stp_out
    lfs 1, {T_TIP}(30)              # the tip: its place + scale x (x row0 + y row1 + z row2)
    lfs 2, {T_TIP} + 4(30)
    lfs 3, {T_TIP} + 8(30)
    lfs 0, 0x2c(29)
    fmuls 1, 1, 0
    fmuls 2, 2, 0
    fmuls 3, 3, 0
""" + "".join(f"""    lfs 0, {0x10 + c:#x}(29)
    lfs 4, {0xc0 + c:#x}(29)
    fmadds 0, 1, 4, 0
    lfs 4, {0xd0 + c:#x}(29)
    fmadds 0, 2, 4, 0
    lfs 4, {0xe0 + c:#x}(29)
    fmadds 0, 3, 4, 0
    stfs 0, {{S_RAY_A}} + {c}(31)
""" for c in (0, 4, 8)) + """    lwz 27, {S_MODE}(31)            # r27 the mode's word offset (shrink 0, grow 4)
    clrlwi 27, 27, 31
    slwi 27, 27, 2
    lwz 3, {T_TIP_KIND}(30)
    cmpwi 3, 2
    beq stp_bolt
    lwz 28, {T_TIP_COUNT}(30)
stp_next:
    cmpwi 28, 0
    ble stp_out
    lwz 27, {S_MODE}(31)            # r27 the mode's word offset (shrink 0, grow 4)
    clrlwi 27, 27, 31
    slwi 27, 27, 2
    lwz 3, {T_TIP_KIND}(30)
    cmpwi 3, 0
    bne stp_spark
    addi 5, 27, {T_TIP_COLORS}      # 0: a small puff
    lwzx 5, 30, 5
    mr 6, 5
    addi 3, 31, {S_RAY_A}
    addi 4, 30, {T_TIP_VEL}
    li 7, 0
    lwz 8, {T_TIP_FRAMES}(30)
    mr 9, 8
    li 10, 0
    li 0, 2                         # generation 2: no grey fog children
    std 0, 0x70(1)
    li 0, 0
    std 0, 0x78(1)
    lfs 1, {T_TIP_SIZE}(30)
    lfs 2, {T_TIP_SCATTER}(30)
    bl {PUFF}
    b stp_more
stp_spark:                          # 1: a spark out of the muzzle along the barrel, scattered
""" + "".join(f"""    lfs 2, {{T_TIP_SCATTER}}(30)
    fneg 1, 2
    bl {{RANDOM}}
    lfs 0, {{T_TIP_SPEED}}(30)
    lfs 2, {0xe0 + c:#x}(29)
    fmadds 1, 0, 2, 1
    stfs 1, {{S_RAY_B}} + {c}(31)
""" for c in (0, 4, 8)) + """    lis 3, {PARTICLE_NEXT_HA}       # r26 the particle it will get
    lwz 26, {PARTICLE_NEXT_LO}(3)
    addi 3, 31, {S_RAY_A}
    addi 4, 31, {S_RAY_B}
    addi 5, 27, {T_TIP_COLORS}
    lwzx 5, 30, 5
    addi 6, 27, {T_TIP_COLORS2}
    lwzx 6, 30, 6
    li 7, 0
    lwz 8, {T_TIP_FRAMES}(30)
    li 9, 1
    lfs 1, {T_TIP_REACH}(30)
    bl {SPARK}
    addi 4, 27, {T_TIP_SLOTS}       # the mode's texture slot, when set
    lwzx 4, 30, 4
    cmpwi 4, 0
    beq stp_more
    lis 3, {PARTICLE_NEXT_HA}
    lwz 3, {PARTICLE_NEXT_LO}(3)
    cmpw 3, 26
    beq stp_more
    cmplwi 26, 0x1000
    bge stp_more
    lis 3, {PARTICLES_HA}
    lwz 3, {PARTICLES_LO}(3)
    slwi 5, 26, 6
    add 3, 3, 5
    stb 4, 2(3)
stp_more:
    addi 28, 28, -1
    b stp_next
stp_bolt:                           # 2: a small lightning bolt from the tip (S_RAY_A: P)
    lfs 1, {T_BOLT_DIR}(30)         # its direction in the world: dx row0 + dy row1 + dz row2, at 0xa0(1)
    lfs 2, {T_BOLT_DIR} + 4(30)
    lfs 3, {T_BOLT_DIR} + 8(30)
""" + "".join(f"""    lfs 4, {0xc0 + c:#x}(29)
    fmuls 0, 1, 4
    lfs 4, {0xd0 + c:#x}(29)
    fmadds 0, 2, 4, 0
    lfs 4, {0xe0 + c:#x}(29)
    fmadds 0, 3, 4, 0
    stfs 0, 0xa0 + {c}(1)
""" for c in (0, 4, 8)) + """    lwz 28, {T_BOLT_SEGS}(30)
sbo_seg:
    cmpwi 28, 0
    ble stp_out
""" + "".join(f"""    lfs 2, {{T_BOLT_JITTER}}(30)      # Q = P + scale x (row2 x T_BOLT_LEN + random -/+jitter)
    fneg 1, 2
    bl {{RANDOM}}
    lfs 0, {{T_BOLT_LEN}}(30)
    lfs 2, 0xa0 + {c}(1)
    fmadds 1, 0, 2, 1
    lfs 0, 0x2c(29)
    lfs 2, {{S_RAY_A}} + {c}(31)
    fmadds 1, 1, 0, 2
    stfs 1, {{S_RAY_B}} + {c}(31)
    fsubs 1, 1, 2                   # the dots' step (Q - P) / dots, the first dot at P
    lfs 0, {{T_BOLT_STEP}}(30)
    fmuls 1, 1, 0
    stfs 1, 0xc0 + {c}(1)
    stfs 2, 0xb0 + {c}(1)
""" for c in (0, 4, 8)) + """    lwz 26, {T_BOLT_DOTS}(30)
sbo_dot:
    cmpwi 26, 0
    ble sbo_next
""" + "".join(f"""    lfs 1, 0xb0 + {c}(1)
    lfs 2, 0xc0 + {c}(1)
    fadds 1, 1, 2
    stfs 1, 0xb0 + {c}(1)
""" for c in (0, 4, 8)) + """    addi 3, 1, 0xb0
    addi 4, 30, {T_BOLT_VEL}
    andi. 0, 26, 1                  # the mode's two colours, dot by dot
    addi 5, 27, {T_TIP_COLORS}
    beq sbo_colour
    addi 5, 27, {T_TIP_COLORS2}
sbo_colour:
    lwzx 5, 30, 5
    mr 6, 5
    li 7, 0
    lwz 8, {T_BOLT_LIFE}(30)
    mr 9, 8
    li 10, 0
    li 0, 2                         # generation 2: no grey fog children
    std 0, 0x70(1)
    li 0, 0
    std 0, 0x78(1)
    lfs 1, {T_BOLT_SIZE}(30)
    lfs 2, {T_BOLT_VEL}(30)
    bl {PUFF}
    addi 26, 26, -1
    b sbo_dot
sbo_next:
""" + "".join(f"""    lwz 3, {{S_RAY_B}} + {c}(31)      # P = Q
    stw 3, {{S_RAY_A}} + {c}(31)
""" for c in (0, 4, 8)) + """    addi 28, 28, -1
    b sbo_seg
stp_out:
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    ld 27, 0x90(1)
    ld 26, 0x98(1)
    addi 1, 1, 0xd0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
