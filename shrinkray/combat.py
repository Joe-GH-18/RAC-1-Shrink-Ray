"""The stomp (plan Phase 3 step 5).

An entry below R_STOMP is squashed when Ratchet touches it: his feet within R_DZ_LO..R_DZ_HI of its
place and level within R_REACH plus its shrunken radius, or his collision ran into it this frame
(S_PUSHED, kept by sr_frame from the hero's wall flag and the moby his collision hit: a moby's
collision keeps its full size, NOTES.md S1, so a tiny enemy is first met at its old outline).
It dies through the game's own damage (DEAL_DAMAGE, the wrench flag, R_DAMAGE, from his moby,
pointing down), so its death, bolts and records run as ever; then it squashes flat (scale.py).

The pop (Phase 4, sr_blast, when an overloaded entry has swelled): it dies the same way, the camera
shakes (channel 0 of CAMERA_STATE: R_SHAKE for R_SHAKE_FRAMES), and every eligible moby within
sqrt(R_BLAST2) of it is reached: a shrunken one in the registry (below R_STOMP) is primed, its
instability at least R_CHAIN_INSTAB, after R_DELAY_K x its distance squared frames (so the chain
runs outward), any other takes R_BLAST_DAMAGE (crates break). Ratchet is never hurt by it.

Giants (Phase 5, sr_giants, once a frame behind the hero update): a moby's collision keeps its own
size (NOTES.md S1), so an entry grown past 1 gets a body of the mod's own: a cylinder of R_GIANT_BODY
x its grown radius about its place, R_GIANT_TALL x that high; Ratchet (R_HERO_BODY) inside it is put
back on its edge, his place and his moby's both (the armor's Shock Crystal does the same).
"""
from .weapon import safe_test

# Damage from shrunken enemies (the user's wish, 2026-11-15: "small enemies only should do fraction of
# the damage"): RC1 takes health off only through LOSE_HEALTH (r3 the health to lose, at most 1 a hit;
# Boxbreaker's armor found it and shares it the same way). Jump hook at its first instruction
# (sr_damage): the hit's source is the newest of the last 8 damage ring entries aimed at Ratchet
# (RING, 0x40 an entry: +0x20 source, +0x34 target; RING_INDEX the next to be written); a source in the
# registry smaller than 1 adds its share, 1 + R_DMG_K x (factor - 1) (at least R_DMG_MIN), to
# S_DMG_ACC (times the hit's points), and the hit costs a point only when that reaches 1. A grown one's hit costs
# 1 + R_GIANT_DMG_K x (factor - 1) times the points, rounded (story 3.1, optional: 0 leaves it).
# Giant Ratchet (the user's wish, 2026-11-17: "if I am giant I want to receive less damage, same as when
# enemies are small"): with R_GIANT_ARMOR, while his size (S_SELF_FACTOR) is above 1, the hit's factor
# is the source's (1 when it is not resized, not found, or not a moby: every hit) divided by his size,
# then shared as above: at 2.5 a normal enemy's hit counts 0.4, a 3x enemy's 1.2 (1 point).
LOSE_HEALTH = 0x7F530      # stdu r1, -0x70(r1): the top of "lose health" (r3)
LOSE_HEALTH_WORD = 0xF821FF91
LOSE_HEALTH_BACK = LOSE_HEALTH + 4
RING, RING_INDEX = 0xA14C00, 0xA10954
PROJ, PROJ_ROWS = 0x8C0, 8           # in the state block: {moby, f32 factor} of shots spawn.py resized
WRENCH = 0x10000
WRENCH_HI = WRENCH >> 16

# His own hits by his size (the user's wish, 2026-11-17: giant Ratchet deals more damage with the wrench
# and the weapons; mini-Ratchet less): both writers of the damage ring (DEAL_DAMAGE 0x105c08 and the
# collect-with-descriptor one 0x105ab4, leaf functions [notes]) get a jump hook at their last store,
# the ring index (the entry is written then; r5 / r8 point at it). An entry not aimed at him whose
# source (+0x20) is his moby, one of his gear (the wrench in hand), or a shot made near him while he
# was resized (MINE, spawn.py) has its damage (+0x2c) times 1 + R_OUT_DMG_K x (size - 1), at least
# R_OUT_DMG_MIN. The mod's own hits (stomp, pop, blast, giant steps) set S_OWN_HIT and keep theirs.
OUT_SITES = ((0x105D1C, 0x90890014, 5),     # stw r4, 0x14(r9); the entry in r5
             (0x105BE8, 0x917F0014, 8))               # stw r11, 0x14(r31); the entry in r8
MINE_ROWS = 16
OUT_BACK_A, OUT_BACK_B = OUT_SITES[0][0] + 4, OUT_SITES[1][0] + 4


def _out(k, site, word, entry):
    """sr_out_<k>: the hook at one writer (free: r0, r3, r5..r8, r10, r12, f0..f5, ctr, cr0).
    f5 the damage's factor: a shrunken boss as target (1 + R_BOSS_TAKE_K x (1 - size)) times his
    size's (1 + R_OUT_DMG_K x (size - 1), at least R_OUT_DMG_MIN) when the hit is his."""
    original = {0x90890014: "stw 4, 0x14(9)", 0x917F0014: "stw 11, 0x14(31)"}[word]
    return f"""
# sr_out_{k}: jump hook at {site:#x} ({original}): the hit's damage by sizes
sr_out_{k}:
    mr 12, {entry}
    lis 3, {{STATE_HA}}
    addi 3, 3, {{STATE_LO}}
    lwz 6, {{S_OWN_HIT}}(3)         # the mod's own hits keep their damage
    cmpwi 6, 0
    bne so{k}_out
    lis 10, {{TUNE_HA}}
    addi 10, 10, {{TUNE_LO}}
    lfs 5, {{R_ONE}}(10)            # f5 the factor
    lfs 4, {{R_ZERO}}(10)
    lis 7, {{HERO_HA}}
    addi 7, 7, {{HERO_LO}}
    lwz 0, 0x2080(7)                # r0 his moby
    lwz 6, 0x34(12)                 # r6 the target: not him
    cmpwi 6, 0
    beq so{k}_out
    cmplw 6, 0
    beq so{k}_out
    addi 8, 3, {{REG}}              # a shrunken boss takes more (the user, 2026-11-17)
    li 5, {{REG_COUNT}}
    mtctr 5
so{k}_reg:
    lwz 5, {{E_MOBY}}(8)
    cmplw 5, 6
    beq so{k}_entry
    addi 8, 8, {{E_SIZE}}
    bdnz so{k}_reg
    b so{k}_src
so{k}_entry:
    lfs 1, {{E_FACTOR}}(8)
    fcmpu 0, 1, 5
    bge so{k}_src
    lhz 5, {{E_CLASS}}(8)
""" + safe_test(5, 10, 6, f"so{k}_boss") + f"""    b so{k}_src
so{k}_boss:
    fsubs 1, 5, 1                   # 1 + K x (1 - size)
    lfs 0, {{R_BOSS_TAKE_K}}(10)
    fmadds 5, 1, 0, 5
    lwz 5, {{S_BOSS_HITS}}(3)
    addi 5, 5, 1
    stw 5, {{S_BOSS_HITS}}(3)
so{k}_src:
    lfs 3, {{R_OUT_DMG_K}}(10)      # his hit: by his size
    fcmpu 0, 3, 4
    beq so{k}_apply
    lwz 6, 0x20(12)                 # r6 the source
    cmpwi 6, 0
    beq so{k}_apply
    cmplw 6, 0
    beq so{k}_his
    lis 8, {{POOL_HA}}              # his gear (the wrench in hand)
    addi 8, 8, {{POOL_LO}} + {{P_GEAR_OFFSETS}}
    li 5, {{GEAR_OFFSET_COUNT}}
    mtctr 5
so{k}_gear:
    lhz 5, 0(8)
    lwzx 5, 7, 5
    cmplw 5, 6
    beq so{k}_his
    addi 8, 8, 2
    bdnz so{k}_gear
    addi 8, 3, {{S_MINE}}           # a shot he made while resized
    li 5, {{MINE_ROWS}}
    mtctr 5
so{k}_mine:
    lwz 5, 0(8)
    cmplw 5, 6
    beq so{k}_shot
    addi 8, 8, 8
    bdnz so{k}_mine
    b so{k}_apply
so{k}_shot:
    lfs 1, 4(8)
    b so{k}_size
so{k}_his:
    lfs 1, {{S_SELF_FACTOR}}(3)
so{k}_size:
    fcmpu 0, 1, 4
    ble so{k}_apply
    lfs 2, {{R_ONE}}(10)
    fcmpu 0, 1, 2
    beq so{k}_apply
    fsubs 1, 1, 2                   # 1 + K x (size - 1), at least R_OUT_DMG_MIN
    fmadds 1, 1, 3, 2
    lfs 0, {{R_OUT_DMG_MIN}}(10)
    fcmpu 0, 1, 0
    bge so{k}_mul
    fmr 1, 0
so{k}_mul:
    fmuls 5, 5, 1
    lwz 5, {{S_OUT_SCALED}}(3)
    addi 5, 5, 1
    stw 5, {{S_OUT_SCALED}}(3)
so{k}_apply:
    lfs 2, {{R_ONE}}(10)
    fcmpu 0, 5, 2
    beq so{k}_out
    lfs 0, 0x2c(12)
    fmuls 0, 0, 5
    stfs 0, 0x2c(12)
so{k}_out:
    {original}
    b {{OUT_BACK_{k.upper()}}}
"""


ASM_OUT = "".join(_out(k, site, word, entry) for k, (site, word, entry) in zip("ab", OUT_SITES))

ASM_COMBAT = """
# sr_pushed (r31 STATE): S_PUSHED = the moby his collision ran into this frame, or 0 (from sr_frame)
sr_pushed:
    lis 3, {HERO_HA}
    addi 3, 3, {HERO_LO}
    lbz 4, {HERO_WALL}(3)
    li 5, 0
    cmpwi 4, 0
    beq spu_out
    lis 5, {WALL_HIT_HA}
    lwz 5, {WALL_HIT_LO}(5)
spu_out:
    stw 5, {S_PUSHED}(31)
    blr

# sr_damage: jump hook at LOSE_HEALTH (r3 the health to lose): a shrunken source's share
sr_damage:
    cmpwi 3, 0
    ble sdm_go
    lis 4, {TUNE_HA}
    addi 4, 4, {TUNE_LO}
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    lfs 1, {R_ONE}(4)               # f1 the source's size: 1 unless found resized
    lwz 9, {R_DMG_ON}(4)
    cmpwi 9, 0
    beq sdm_rel
    lis 7, {RING_INDEX_HA}          # the source: the newest ring entry at Ratchet written since the
    lwz 7, {RING_INDEX_LO}(7)       # last frame's hero update (S_RING_MARK), at most 8 back
    clrlwi 7, 7, 26
    lis 11, {STATE_HA}
    addi 11, 11, {STATE_LO}
    lwz 11, {S_RING_MARK}(11)
    clrlwi 11, 11, 26
    lis 8, {HERO_HA}
    addi 8, 8, {HERO_LO}
    lwz 8, 0x2080(8)
    li 9, 8
sdm_find:
    cmpw 7, 11
    beq sdm_rel
    addi 7, 7, -1
    clrlwi 7, 7, 26
    slwi 10, 7, 6
    lis 12, {RING_HA}
    addi 12, 12, {RING_LO}
    add 10, 10, 12
    lwz 12, 0x34(10)
    cmplw 12, 8
    beq sdm_found
    addic. 9, 9, -1
    bne sdm_find
    b sdm_rel
sdm_found:
    lwz 11, 0x20(10)                # r11 the source; in the registry?
    cmpwi 11, 0
    beq sdm_rel
    addi 6, 5, {REG}
    li 9, {REG_COUNT}
    mtctr 9
sdm_entry:
    lwz 9, {E_MOBY}(6)
    cmplw 9, 11
    beq sdm_entered
    addi 6, 6, {E_SIZE}
    bdnz sdm_entry
    addi 6, 5, {PROJ}               # or a shot of a resized one (spawn.py)
    li 9, {PROJ_ROWS}
    mtctr 9
sdm_shot:
    lwz 9, 0(6)
    cmplw 9, 11
    beq sdm_shot_found
    addi 6, 6, 8
    bdnz sdm_shot
    b sdm_rel
sdm_shot_found:
    lfs 1, 4(6)
    b sdm_rel
sdm_entered:
    lfs 1, {E_FACTOR}(6)            # smaller than 1: its share
    lhz 9, {E_CLASS}(6)             # a shrunken boss: 1 + R_BOSS_DMG_K x (size - 1)
""" + safe_test(9, 4, 10, "sdm_boss") + """    b sdm_rel
sdm_boss:
    lfs 2, {R_ONE}(4)
    fcmpu 0, 1, 2
    bge sdm_rel
    fsubs 1, 1, 2
    lfs 0, {R_BOSS_DMG_K}(4)
    fmadds 1, 1, 0, 2
sdm_rel:                            # giant Ratchet: the source's size over his
    lwz 9, {R_GIANT_ARMOR}(4)
    cmpwi 9, 0
    beq sdm_share
    lfs 0, {S_SELF_FACTOR}(5)
    lfs 2, {R_ONE}(4)
    fcmpu 0, 0, 2
    ble sdm_share
    fdivs 1, 1, 0
sdm_share:
    lfs 2, {R_ONE}(4)
    fcmpu 0, 1, 2
    beq sdm_go
    bgt sdm_big
    fsubs 1, 1, 2
    lfs 0, {R_DMG_K}(4)
    fmadds 1, 1, 0, 2
    lfs 0, {R_DMG_MIN}(4)
    fcmpu 0, 1, 0
    bge sdm_add
    fmr 1, 0
sdm_add:                            # the share of the hit's r3 points; whole ones are lost
    extsw 3, 3
    std 3, -0x10(1)
    lfd 0, -0x10(1)
    fcfid 0, 0
    fmuls 1, 1, 0
    lfs 0, {S_DMG_ACC}(5)
    fadds 0, 0, 1
    fctiwz 1, 0
    stfd 1, -0x10(1)
    lwz 3, -0xc(1)
    extsw 9, 3
    std 9, -0x10(1)
    lfd 1, -0x10(1)
    fcfid 1, 1
    fsubs 0, 0, 1
    stfs 0, {S_DMG_ACC}(5)
    lwz 9, {S_HITS_SOFT}(5)
    addi 9, 9, 1
    stw 9, {S_HITS_SOFT}(5)
sdm_go:
    stdu 1, -0x70(1)
    b {LOSE_HEALTH_BACK}
sdm_big:                            # a giant: 1 + R_GIANT_DMG_K x (factor - 1) times the points, rounded
    fsubs 1, 1, 2
    lfs 0, {R_GIANT_DMG_K}(4)
    fmadds 1, 1, 0, 2
    std 3, -0x10(1)
    lfd 0, -0x10(1)
    fcfid 0, 0
    fmuls 1, 1, 0
    lfs 0, {R_HALF}(4)
    fadds 1, 1, 0
    fctiwz 1, 1
    stfd 1, -0x10(1)
    lwz 3, -0xc(1)
    b sdm_go

# sr_giants (r31 STATE): Ratchet kept out of the grown entries
sr_giants:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 30, 0x70(1)
    std 29, 0x78(1)
    std 28, 0x80(1)
    lis 30, {TUNE_HA}
    addi 30, 30, {TUNE_LO}
    addi 29, 31, {REG}
    li 28, {REG_COUNT}
    lis 3, {SCENE_FLAG_HA}          # not in a scene
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bne sgi_out
sgi_next:
    lwz 5, {E_MOBY}(29)
    cmpwi 5, 0
    beq sgi_more
    lbz 3, 0x20(5)
    cmplwi 3, 0x80
    bge sgi_more
    mr 3, 5                         # NPCs and the vendor: no body (they could block the way)
    bl sr_harmable
    cmpwi 3, 0
    beq sgi_more
    lwz 5, {E_MOBY}(29)
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_ONE}(30)
    fcmpu 0, 1, 2
    ble sgi_more
    lfs 3, {E_RADIUS}(29)           # f3 its grown radius
    fmuls 3, 3, 1
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lfs 6, 0x88(4)                  # his feet within its height
    lfs 7, 0x18(5)
    fsubs 6, 6, 7
    lfs 7, {R_DZ_LO}(30)
    fcmpu 0, 6, 7
    blt sgi_more
    lfs 7, {R_GIANT_TALL}(30)
    fmuls 7, 7, 3
    fcmpu 0, 6, 7
    bgt sgi_more
    lfs 7, {R_GIANT_BODY}(30)       # f7 the body's radius plus his
    fmuls 7, 7, 3
    lfs 8, {R_HERO_BODY}(30)
    fadds 7, 7, 8
    lfs 9, 0x80(4)                  # f9, f10 his offset from its place
    lfs 10, 0x10(5)
    fsubs 9, 9, 10
    lfs 10, 0x84(4)
    lfs 11, 0x14(5)
    fsubs 10, 10, 11
    fmuls 11, 9, 9
    fmadds 11, 10, 10, 11
    fmuls 12, 7, 7
    fcmpu 0, 11, 12
    bge sgi_more
    lfs 12, {R_FULL_EPS}(30)        # (right on its place: no way out to take)
    fmuls 12, 12, 12
    fcmpu 0, 11, 12
    blt sgi_more
    fsqrts 11, 11
    fdivs 12, 7, 11                 # out to the edge
    fmuls 9, 9, 12
    fmuls 10, 10, 12
    lfs 11, 0x10(5)
    fadds 9, 11, 9
    lfs 11, 0x14(5)
    fadds 10, 11, 10
    stfs 9, {S_RAY_B}(31)           # the push only when the ray finds no wall
    stfs 10, {S_RAY_B} + 4(31)
    lfs 11, 0x88(4)
    lfs 12, {R_STEP_UP}(30)
    fadds 11, 11, 12
    stfs 11, {S_RAY_B} + 8(31)
    stfs 11, {S_RAY_A} + 8(31)
    lfs 12, {R_ONE}(30)
    stfs 12, {S_RAY_B} + 12(31)
    stfs 12, {S_RAY_A} + 12(31)
    lwz 3, 0x80(4)
    stw 3, {S_RAY_A}(31)
    lwz 3, 0x84(4)
    stw 3, {S_RAY_A} + 4(31)
    addi 3, 31, {S_RAY_A}
    addi 4, 31, {S_RAY_B}
    lwz 5, {R_RAY_FLAGS}(30)
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lwz 6, 0x2080(6)
    li 7, 0
    bl {RAY}
    cmpwi 3, 0
    bne sgi_more
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lwz 9, {S_RAY_B}(31)
    lwz 10, {S_RAY_B} + 4(31)
    stw 9, 0x80(4)
    stw 10, 0x84(4)
    lwz 6, 0x2080(4)
    cmpwi 6, 0
    beq sgi_more
    stw 9, 0x10(6)
    stw 10, 0x14(6)
sgi_more:
    addi 29, 29, {E_SIZE}
    addic. 28, 28, -1
    bne sgi_next
sgi_out:
    ld 30, 0x70(1)
    ld 29, 0x78(1)
    ld 28, 0x80(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_stomp (r3 entry, r27 its moby; r31 STATE, r30 TUNE)
sr_stomp:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    mr 29, 3
    lwz 3, {S_SELF_ON}(31)          # mini-Ratchet cannot stomp
    cmpwi 3, 0
    bne sst_out
    li 28, 0                        # r28 1 for a boss
    mr 3, 27                        # nor an NPC be stomped
    bl sr_harmable
    cmpwi 3, 0
    bne sst_who
    mr 3, 27                        # a boss: a little damage, once in R_BOSS_STOMP_FRAMES (the user, 2026-11-17)
    bl sr_is_boss
    cmpwi 3, 0
    beq sst_out
    lfs 1, {R_BOSS_STOMP_DAMAGE}(30)
    lfs 2, {R_ZERO}(30)
    fcmpu 0, 1, 2
    ble sst_out
    lwz 3, {S_FRAMES}(31)
    lwz 4, {S_BOSS_STOMP_AT}(31)
    subf 3, 4, 3
    lwz 4, {R_BOSS_STOMP_FRAMES}(30)
    cmpw 3, 4
    blt sst_out
    li 28, 1
sst_who:
    lis 3, {HERO_HA}                # only Ratchet stomps (not Clank, not a vehicle)
    addi 3, 3, {HERO_LO}
    lbz 3, {HERO_TYPE}(3)
    cmpwi 3, 0
    bne sst_out
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_STOMP}(30)
    fcmpu 0, 1, 2
    bge sst_out
    lwz 3, {S_PUSHED}(31)
    cmplw 3, 27
    beq sst_hit
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lfs 2, 0x80(4)                  # level distance from his place to its
    lfs 3, 0x10(27)
    fsubs 2, 2, 3
    lfs 3, 0x84(4)
    lfs 5, 0x14(27)
    fsubs 3, 3, 5
    fmuls 5, 2, 2
    fmadds 5, 3, 3, 5
    lfs 6, {E_RADIUS}(29)           # within R_REACH + its radius x factor
    fmuls 6, 6, 1
    lfs 7, {R_REACH}(30)
    fadds 6, 6, 7
    fmuls 6, 6, 6
    fcmpu 0, 5, 6
    bge sst_out
    lfs 2, 0x88(4)                  # his feet over its place
    lfs 3, 0x18(27)
    fsubs 2, 2, 3
    lfs 3, {R_DZ_LO}(30)
    fcmpu 0, 2, 3
    blt sst_out
    lfs 3, {R_DZ_HI}(30)
    fcmpu 0, 2, 3
    bgt sst_out
sst_hit:
    mr 3, 27                        # the game's damage: from him, the wrench's flag, downwards
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lwz 4, 0x2080(4)
    lis 5, {WRENCH_HI}
    li 6, 0
    lfs 1, {R_DAMAGE}(30)
    cmpwi 28, 0
    beq sst_dmg
    lfs 1, {R_BOSS_STOMP_DAMAGE}(30)
sst_dmg:
    addi 7, 27, 0x10
    addi 8, 30, {R_DOWN}
    li 0, 1                         # (not scaled by his size: sr_out)
    stw 0, {S_OWN_HIT}(31)
    bl {DEAL_DAMAGE}
    li 0, 0
    stw 0, {S_OWN_HIT}(31)
    lwz 3, {R_SND_STOMP}(30)        # its sound (fx.py)
    stw 3, {S_SND_Q} + 8(31)
    addi 3, 27, 0x10                # a violet burst where it was squashed
    lwz 4, {T_BURST_STOMP}(30)
    lwz 5, {T_BURST_COUNT}(30)
    bl sr_burst
    cmpwi 28, 0                     # a boss is not squashed (it lives on): only the time noted
    beq sst_squash
    lwz 3, {S_FRAMES}(31)
    stw 3, {S_BOSS_STOMP_AT}(31)
    b sst_count
sst_squash:
    lbz 3, {E_FLAGS}(29)
    ori 3, 3, {E_SQUASH}
    stb 3, {E_FLAGS}(29)
    lwz 3, {R_SQUASH_FRAMES}(30)
    addi 3, 3, {SQUASH_HOLD}
    stb 3, {E_TIMER}(29)
sst_count:
    lwz 3, {S_STOMPS}(31)
    addi 3, 3, 1
    stw 3, {S_STOMPS}(31)
sst_out:
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_blast (r3 entry, r27 its moby; r31 STATE, r30 TUNE): it bursts
sr_blast:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xb0(1)
    std 29, 0x70(1)
    std 26, 0x78(1)
    std 25, 0x80(1)
    stfd 31, 0x88(1)
    mr 29, 3
    mr 3, 27                        # it dies through the game's damage
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lwz 4, 0x2080(4)
    lis 5, {WRENCH_HI}
    li 6, 0
    lfs 1, {R_DAMAGE}(30)
    addi 7, 27, 0x10
    addi 8, 30, {R_DOWN}
    li 0, 1                         # (not scaled by his size: sr_out)
    stw 0, {S_OWN_HIT}(31)
    bl {DEAL_DAMAGE}
    li 0, 0
    stw 0, {S_OWN_HIT}(31)
    lwz 3, {R_SND_POP}(30)
    stw 3, {S_SND_Q} + 12(31)
    addi 3, 27, 0x10                # a yellow burst
    lwz 4, {T_BURST_POP}(30)
    lwz 5, {T_BURST_COUNT}(30)
    slwi 5, 5, 1
    bl sr_burst
    li 3, {E_SQUASH}                # and is gone
    stb 3, {E_FLAGS}(29)
    li 3, {SQUASH_HOLD}
    stb 3, {E_TIMER}(29)
    lwz 3, {S_POPS}(31)
    addi 3, 3, 1
    stw 3, {S_POPS}(31)
    lis 3, {CAMERA_STATE_HA}        # the camera shakes
    addi 3, 3, {CAMERA_STATE_LO}
    lfs 1, {R_SHAKE}(30)
    stfs 1, 0x160(3)
    lwz 4, {R_SHAKE_FRAMES}(30)
    stw 4, 0x168(3)
    lis 3, {MOBY_ARRAY_HA}          # around it
    addi 3, 3, {MOBY_ARRAY_LO}
    lwz 26, 0(3)
    lwz 25, 4(3)
sbl_next:
    cmplw 26, 25
    bge sbl_out
    cmplw 26, 27
    beq sbl_more
    lbz 3, 0x20(26)
    cmplwi 3, 0x80
    bge sbl_more
    mr 3, 26
    bl sr_eligible
    cmpwi 3, 0
    beq sbl_more
    lfs 1, 0x10(26)                 # its distance squared
    lfs 2, 0x10(27)
    fsubs 1, 1, 2
    fmuls 3, 1, 1
    lfs 1, 0x14(26)
    lfs 2, 0x14(27)
    fsubs 1, 1, 2
    fmadds 3, 1, 1, 3
    lfs 1, 0x18(26)
    lfs 2, 0x18(27)
    fsubs 1, 1, 2
    fmadds 3, 1, 1, 3
    lfs 1, {R_BLAST2}(30)
    fcmpu 0, 3, 1
    bge sbl_more
    fmr 31, 3
    mr 3, 26                        # only what can be hurt (no NPCs)
    bl sr_harmable
    cmpwi 3, 0
    beq sbl_more
    mr 3, 26
    bl sr_find
    cmpwi 3, 0
    beq sbl_hit
    lbz 4, {E_FLAGS}(3)
    andi. 4, 4, {E_BUSY}
    bne sbl_more
    lfs 1, {E_FACTOR}(3)
    lfs 2, {R_STOMP}(30)
    fcmpu 0, 1, 2
    bge sbl_hit
    lfs 1, {R_DELAY_K}(30)          # shrunken: primed, after a delay by distance
    fmuls 1, 31, 1
    fctiwz 1, 1
    stfd 1, 0x98(1)
    lwz 4, 0x9c(1)
    stb 4, {E_DELAY}(3)
    lbz 4, {E_FLAGS}(3)
    ori 4, 4, {E_PRIMED}
    stb 4, {E_FLAGS}(3)
    lfs 1, {E_INSTAB}(3)
    lfs 2, {R_CHAIN_INSTAB}(30)
    fcmpu 0, 1, 2
    bge sbl_more
    stfs 2, {E_INSTAB}(3)
    b sbl_more
sbl_hit:
    mr 3, 26                        # anything else: a hit
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lwz 4, 0x2080(4)
    lis 5, {WRENCH_HI}
    li 6, 0
    lfs 1, {R_BLAST_DAMAGE}(30)
    addi 7, 26, 0x10
    addi 8, 30, {R_DOWN}
    li 0, 1                         # (not scaled by his size: sr_out)
    stw 0, {S_OWN_HIT}(31)
    bl {DEAL_DAMAGE}
    li 0, 0
    stw 0, {S_OWN_HIT}(31)
sbl_more:
    addi 26, 26, 0x100
    b sbl_next
sbl_out:
    ld 29, 0x70(1)
    ld 26, 0x78(1)
    ld 25, 0x80(1)
    lfd 31, 0x88(1)
    addi 1, 1, 0xb0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
