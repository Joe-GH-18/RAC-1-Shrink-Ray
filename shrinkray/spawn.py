"""What a resized moby makes takes its size (plan Phase 5 step 8: "fired projectiles inherit the
shooter's current scale factor"; also the debris of a stomped or popped enemy, and the shots of
mini- or giant Ratchet).

The game keeps no "made by" with a new moby that the mod knows of, so sr_spawns (at HUD_HOOK, after
sr_scale) notices new ones itself: SEEN (in the mod's heap block, behind the model) keeps a u16 per
record of the moby table, its class + 1 when it was alive last frame, else 0; a record whose value
changed to a living class is new this frame. A new moby within R_SPAWN_NEAR + R_SPAWN_BODY x the
source's grown radius of a registered entry whose size is not 1 (or of Ratchet while his is not 1)
takes that size once: its scale +0x2c times the factor. Left alone: his gear (hero.py GEAR_OFFSETS,
resized by sr_gear) and the carrier (held.py). After a level load the first pass only fills SEEN.
The scale is set once: a moby that sets its own scale every frame keeps its own.
"""
from .weapon import safe_test


SEEN = 0xC000                      # in the heap block (S_BLOCK): u16 per moby record (behind the model, held.py)
SEEN_RECORDS = 0x3000              # room for this many records (the table had 881 on Kerwan)

ASM_SPAWN = """
# sr_spawns (r31 STATE, r30 TUNE): new mobys near a resized one take its size
sr_spawns:
    lwz 3, {R_SPAWN_ON}(30)
    cmpwi 3, 0
    beqlr
    lwz 3, {S_BLOCK}(31)
    cmpwi 3, 0
    beqlr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    std 27, 0x80(1)
    std 26, 0x88(1)
    std 25, 0x90(1)
    addis 27, 3, {SEEN_HA}          # r27 SEEN
    addi 27, 27, {SEEN_LO}
    lis 3, {MOBY_ARRAY_HA}
    addi 3, 3, {MOBY_ARRAY_LO}
    lwz 29, 0(3)                    # r29 each record, r28 the end, r26 its index
    lwz 28, 4(3)
    li 26, 0
    lwz 25, {S_SEEN_FILL}(31)       # r25 1: only fill SEEN this time (a level was loaded)
    li 3, 0
    stw 3, {S_SEEN_FILL}(31)
spw_next:
    cmplw 29, 28
    bge spw_out
    cmplwi 26, {SEEN_RECORDS}
    bge spw_out
    li 4, 0                         # its value now: class + 1 alive, else 0
    lbz 3, 0x20(29)
    cmplwi 3, 0x80
    bge spw_value
    lhz 4, 0xa6(29)
    addi 4, 4, 1
spw_value:
    slwi 5, 26, 1
    lhzx 6, 27, 5
    sthx 4, 27, 5
    cmplw 4, 6
    beq spw_more
    cmpwi 4, 0
    beq spw_more
    cmpwi 25, 0
    bne spw_more
    mr 3, 29
    bl sr_spawned
spw_more:
    addi 29, 29, 0x100
    addi 26, 26, 1
    b spw_next
spw_out:
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    ld 27, 0x80(1)
    ld 26, 0x88(1)
    ld 25, 0x90(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_spawned (r3 a new moby; r31 STATE, r30 TUNE): its size from a resized one near it (leaf;
# r3..r12, f0..f8, ctr)
sr_spawned:
    addi 4, 31, {S_MINE}            # a new moby is no shot of his from before (records are reused)
    li 5, {MINE_ROWS}
    mtctr 5
    li 6, 0
sps_unmine:
    lwz 5, 0(4)
    cmplw 5, 3
    bne sps_unmine_next
    stw 6, 0(4)
sps_unmine_next:
    addi 4, 4, 8
    bdnz sps_unmine
    lwz 4, {S_CARRIER}(31)          # not the carrier, not his gear
    cmplw 4, 3
    beqlr
    lwz 4, 0x24(3)                  # not enemies, crates, NPCs, the vendor (the review: they would stay
    cmpwi 4, 0                      # off-size and unregistered); shots, debris, pickups, bolts yes
    beqlr
    lhz 4, 0x46(4)
    cmplwi 4, 31
    bgt sps_kind_ok
    lwz 5, {R_SPAWN_SKIP_KINDS}(30)
    srw 5, 5, 4
    andi. 5, 5, 1
    bnelr
sps_kind_ok:
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lwz 4, 0x2080(6)
    cmplw 4, 3
    beqlr
    lis 7, {POOL_HA}
    addi 7, 7, {POOL_LO} + {P_GEAR_OFFSETS}
    li 8, {GEAR_OFFSET_COUNT}
    mtctr 8
sps_gear:
    lhz 9, 0(7)
    lwzx 9, 6, 9
    cmplw 9, 3
    beqlr
    addi 7, 7, 2
    bdnz sps_gear
    lfs 1, {S_SELF_FACTOR}(31)      # Ratchet resized, and it is near him?
    lfs 2, {R_ONE}(30)
    fcmpu 0, 1, 2
    beq sps_entries
    lfs 3, {R_ZERO}(30)
    fcmpu 0, 1, 3
    ble sps_entries
    lfs 3, 0x10(3)
    lfs 4, 0x80(6)
    fsubs 3, 3, 4
    fmuls 5, 3, 3
    lfs 3, 0x14(3)
    lfs 4, 0x84(6)
    fsubs 3, 3, 4
    fmadds 5, 3, 3, 5
    lfs 3, 0x18(3)
    lfs 4, 0x88(6)
    fsubs 3, 3, 4
    fmadds 5, 3, 3, 5
    lfs 6, {R_SPAWN_HERO}(30)       # (his reach: R_SPAWN_HERO x his size, at least R_SPAWN_NEAR)
    fmuls 6, 6, 1
    lfs 7, {R_SPAWN_NEAR}(30)
    fcmpu 0, 6, 7
    bge sps_hero_r
    fmr 6, 7
sps_hero_r:
    fmuls 6, 6, 6
    fcmpu 0, 5, 6
    bge sps_entries
    lwz 4, {S_MINE_NEXT}(31)        # his shot: noted for his hits' damage (combat.py sr_out)
    slwi 5, 4, 3
    addi 5, 5, {S_MINE}
    stwx 3, 31, 5
    addi 5, 5, 4
    stfsx 1, 31, 5
    addi 4, 4, 1
    clrlwi 4, 4, 28
    stw 4, {S_MINE_NEXT}(31)
    b sps_scale
sps_entries:
    addi 4, 31, {REG}
    li 8, {REG_COUNT}
    mtctr 8
sps_next:
    lwz 5, {E_MOBY}(4)
    cmpwi 5, 0
    beq sps_more
    cmplw 5, 3
    beq sps_more
    lfs 1, {E_FACTOR}(4)
    lfs 2, {R_ONE}(30)
    fcmpu 0, 1, 2
    beq sps_more
    lfs 3, 0x10(3)                  # within R_SPAWN_NEAR + R_SPAWN_BODY x its grown radius?
    lfs 4, 0x10(5)
    fsubs 3, 3, 4
    fmuls 5, 3, 3
    lfs 3, 0x14(3)
    lfs 4, 0x14(5)
    fsubs 3, 3, 4
    fmadds 5, 3, 3, 5
    lfs 3, 0x18(3)
    lfs 4, 0x18(5)
    fsubs 3, 3, 4
    fmadds 5, 3, 3, 5
    lfs 6, {E_RADIUS}(4)
    lfs 7, {R_SPAWN_BODY}(30)
    fmuls 6, 6, 7
    fmuls 6, 6, 1
    lfs 7, {R_SPAWN_NEAR}(30)
    fadds 6, 6, 7
    fmuls 6, 6, 6
    fcmpu 0, 5, 6
    blt sps_shot
sps_more:
    addi 4, 4, {E_SIZE}
    bdnz sps_next
    blr
sps_shot:
    fmr 3, 1                        # f3 its factor for the damage share: a shrunken boss's as combat.py
    lhz 6, {E_CLASS}(4)             # sr_damage has it, 1 + R_BOSS_DMG_K x (size - 1)
""" + safe_test(6, 30, 7, "sps_boss") + """    b sps_note
sps_boss:
    lfs 2, {R_ONE}(30)
    fcmpu 0, 1, 2
    bge sps_note
    fsubs 3, 1, 2
    lfs 4, {R_BOSS_DMG_K}(30)
    fmadds 3, 3, 4, 2
sps_note:
    lwz 4, {S_PROJ_NEXT}(31)        # a shot of a resized one: noted for the damage share (combat.py)
    slwi 5, 4, 3
    addi 5, 5, {PROJ}
    stwx 3, 31, 5
    addi 5, 5, 4
    stfsx 3, 31, 5
    addi 4, 4, 1
    clrlwi 4, 4, 29
    stw 4, {S_PROJ_NEXT}(31)
sps_scale:
    lfs 3, 0x2c(3)                  # f1 the factor
    fmuls 3, 3, 1
    stfs 3, 0x2c(3)
    lwz 4, {S_SPAWNS_SCALED}(31)
    addi 4, 4, 1
    stw 4, {S_SPAWNS_SCALED}(31)
    blr
"""
