"""Targeting (plan Phase 2 step 2): the mod's own, since the game's aim skips NPCs, crates and
bosses (NOTES.md S2).

While firing, S_TARGET is the moby the beam holds: the one held last frame while it stays alive,
the same class and within the wider cone R_COS_KEEP; otherwise the nearest eligible moby within
R_RANGE2 and the cone R_COS_CONE about where Ratchet faces (his moby's row 0, level), and no more
than R_VERT_PAD + sqrt(R_VERT_SLOPE2) x the distance above or below the muzzle. Distances are to
the target's bounding sphere centre (moby +0..+8 in 1/1024 units). Then the game's ray (RAY, with
R_RAY_FLAGS: walls and floors) from the muzzle to that centre: a hit, and there is no target.
Not firing: no target.

Eligible (sr_eligible): by the kind of its model, model +0x46 (the game's aim takes kind 5 only;
NOTES.md). Seen on Oltanis 2026-11-15: 1 Ratchet, 5 enemies, 9 crates, 11 ground decals, 13..16
and 0xffff other things (NPCs among them, Phase 5), 19 class 0xd. R_KINDS has a bit per kind: 5 and 9
by default. (The game's AI flag, moby +0x34 bit 0x20, is set on the decals and crates as well.)
"""

ASM_TARGET = """
# sr_eligible (r3 moby; r30 TUNE) -> r3 not 0 when the beam may take it: its model's kind (model
# +0x46) is one of R_KINDS's bits (leaf; r4, r5)
sr_eligible:
    lwz 4, 0x24(3)
    cmpwi 4, 0
    beq sel_no
    lhz 4, 0x46(4)
    cmplwi 4, 31
    bgt sel_no
    lwz 5, {R_KINDS}(30)
    srw 5, 5, 4
    andi. 5, 5, 1
    beq sel_no
    li 3, 1
    blr
sel_no:
    li 3, 0
    blr

# sr_in_cone (r3 moby, f1 the cone's cosine; r30 TUNE) -> r3 1 and f1 its distance squared, or r3 0
# (leaf; r4, r5, f0..f13)
sr_in_cone:
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lfs 0, {R_INV_1024}(30)
    lfs 2, 0(3)
    fmuls 2, 2, 0
    lfs 5, {S_MUZZLE}(4)
    fsubs 2, 2, 5                   # f2 dx
    lfs 3, 4(3)
    fmuls 3, 3, 0
    lfs 5, {S_MUZZLE} + 4(4)
    fsubs 3, 3, 5                   # f3 dy
    lfs 4, 8(3)
    fmuls 4, 4, 0
    lfs 5, {S_MUZZLE} + 8(4)
    fsubs 4, 4, 5                   # f4 dz
    fmuls 6, 2, 2
    fmadds 6, 3, 3, 6               # f6 level distance squared
    fmadds 7, 4, 4, 6               # f7 distance squared
    lfs 8, {R_RANGE2}(30)
    fcmpu 0, 7, 8
    bgt sic_no
    lis 5, {HERO_HA}
    addi 5, 5, {HERO_LO}
    lwz 5, 0x2080(5)                # his moby: row 0 is where he faces
    lfs 9, 0xc0(5)
    lfs 10, 0xc4(5)
    fmuls 11, 2, 9
    fmadds 11, 3, 10, 11            # f11 = the level offset along his facing
    lfs 12, {R_ZERO}(30)
    fcmpu 0, 11, 12
    ble sic_no
    fmuls 11, 11, 11
    fmuls 13, 9, 9
    fmadds 13, 10, 10, 13           # (his facing's level length squared, about 1)
    fmuls 13, 13, 6
    fmuls 12, 1, 1
    fmuls 13, 13, 12                # cos^2 x |offset|^2 x |facing|^2
    fcmpu 0, 11, 13
    blt sic_no
    fabs 4, 4                       # height: |dz| - pad <= slope x level distance
    lfs 8, {R_VERT_PAD}(30)
    fsubs 4, 4, 8
    lfs 12, {R_ZERO}(30)
    fcmpu 0, 4, 12
    ble sic_yes
    fmuls 4, 4, 4
    lfs 8, {R_VERT_SLOPE2}(30)
    fmuls 8, 8, 6
    fcmpu 0, 4, 8
    bgt sic_no
sic_yes:
    fmr 1, 7
    li 3, 1
    blr
sic_no:
    li 3, 0
    blr

# sr_target (r31 STATE, r30 TUNE): S_TARGET for this frame
sr_target:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    std 27, 0x80(1)
    std 26, 0x88(1)
    stfd 31, 0x90(1)
    lwz 3, {S_FIRE_FRAME}(31)       # firing this frame, and no scene?
    lwz 4, {S_FRAMES}(31)
    cmpw 3, 4
    bne stg_none
    lis 3, {SCENE_FLAG_HA}
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bne stg_none
    lis 3, {HERO_HA}
    addi 3, 3, {HERO_LO}
    lwz 27, 0x2080(3)               # r27 his moby
    cmpwi 27, 0
    beq stg_none
    lwz 28, {S_TARGET}(31)          # the one held: kept while it is alive, the same and in the wider cone
    cmpwi 28, 0
    beq stg_search
    lbz 3, 0x20(28)
    cmplwi 3, 0x80
    bge stg_search
    lhz 3, 0xa6(28)
    lhz 4, {S_TARGET_CLASS}(31)
    cmpw 3, 4
    bne stg_search
    mr 3, 28
    lfs 1, {R_COS_KEEP}(30)
    bl sr_in_cone
    cmpwi 3, 0
    bne stg_sight
stg_search:
    li 28, 0                        # r28 the best so far, f31 its distance squared
    lfs 31, {R_RANGE2}(30)
    lis 3, {MOBY_ARRAY_HA}
    addi 3, 3, {MOBY_ARRAY_LO}
    lwz 26, 0(3)                    # r26 each moby, r29 the end
    lwz 29, 4(3)
stg_next:
    cmplw 26, 29
    bge stg_found
    lbz 3, 0x20(26)
    cmplwi 3, 0x80
    bge stg_more
    cmplw 26, 27
    beq stg_more
    mr 3, 26
    bl sr_eligible
    cmpwi 3, 0
    beq stg_more
    mr 3, 26
    lfs 1, {R_COS_CONE}(30)
    bl sr_in_cone
    cmpwi 3, 0
    beq stg_more
    fcmpu 0, 1, 31
    bge stg_more
    fmr 31, 1
    mr 28, 26
stg_more:
    addi 26, 26, 0x100
    b stg_next
stg_found:
    cmpwi 28, 0
    beq stg_none
stg_sight:
    lfs 0, {R_INV_1024}(30)         # the ray: muzzle -> its centre
    lfs 1, 0(28)
    fmuls 1, 1, 0
    stfs 1, {S_RAY_TO}(31)
    lfs 1, 4(28)
    fmuls 1, 1, 0
    stfs 1, {S_RAY_TO} + 4(31)
    lfs 1, 8(28)
    fmuls 1, 1, 0
    stfs 1, {S_RAY_TO} + 8(31)
    lfs 1, {R_ONE}(30)
    stfs 1, {S_RAY_TO} + 12(31)
    addi 3, 31, {S_MUZZLE}
    addi 4, 31, {S_RAY_TO}
    lwz 5, {R_RAY_FLAGS}(30)
    mr 6, 28
    li 7, 0
    bl {RAY}
    cmpwi 3, 0
    bne stg_none
    stw 28, {S_TARGET}(31)
    lhz 3, 0xa6(28)
    sth 3, {S_TARGET_CLASS}(31)
    b stg_out
stg_none:
    li 3, 0
    stw 3, {S_TARGET}(31)
stg_out:
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    ld 27, 0x80(1)
    ld 26, 0x88(1)
    lfd 31, 0x90(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
