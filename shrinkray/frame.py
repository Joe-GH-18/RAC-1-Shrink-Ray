"""The once-a-frame entry, the end-of-frame entry and the test input.

sr_frame runs once a frame in play (both bl HERO_MAIN sites), behind the game's hero update;
sr_hud runs at the end of a frame's update (HUD_HOOK), where what is written holds for the
frame's picture; sr_pad is behind the pad read, the test input (the armor mod's armor_pad,
taken over; tools/pad.py drives it).
"""

# sr_frame: replaces both bl HERO_MAIN (once a frame, in play). The game's hero update first, then
# the mod's frame. r3 is kept as HERO_MAIN left it.
ASM_FRAME = """
sr_frame:
    stdu 1, -0x80(1)
    mflr 0
    std 0, 0x90(1)
    std 31, 0x78(1)
    std 3, 0x60(1)                  # (sr_cam_restore keeps r3..r10, but to be sure)
    bl sr_cam_restore               # the game's camera place back (hero.py)
    ld 3, 0x60(1)
    lis 11, {HERO_HA}               # his place before his update (hero.py sr_self_speed); r3..r10 untouched
    addi 11, 11, {HERO_LO}
    lis 12, {STATE_HA}
    addi 12, 12, {STATE_LO}
    lwz 0, 0x80(11)
    stw 0, {S_HERO_PREV}(12)
    lwz 0, 0x84(11)
    stw 0, {S_HERO_PREV} + 4(12)
    lwz 0, 0x88(11)
    stw 0, {S_HERO_PREV_Z}(12)
    bl {HERO_MAIN}
    std 3, 0x70(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    lis 3, {RING_INDEX_HA}          # the damage ring as his update left it (combat.py sr_damage)
    lwz 3, {RING_INDEX_LO}(3)
    stw 3, {S_RING_MARK}(31)
    bl sr_self_speed
    bl sr_self_jump
    lis 3, {MAGIC_HA}
    addi 3, 3, {MAGIC_LO}
    stw 3, {S_MAGIC}(31)
    lwz 3, {S_FRAMES}(31)
    addi 3, 3, 1
    stw 3, {S_FRAMES}(31)
    bl sr_button
    bl sr_self
    bl sr_giant_steps
    bl sr_pushed
    bl sr_giants
    bl sr_held_frame
    bl sr_names
    bl sr_mode_show
    bl sr_sounds
    bl sr_icons
    ld 3, 0x70(1)
    ld 31, 0x78(1)
    ld 0, 0x90(1)
    mtlr 0
    addi 1, 1, 0x80
    blr
"""

# sr_hud: replaces ori r3, r30, 0 behind the HUD's widget loop, the last thing of a frame's update:
# what is written here holds for the frame's picture. Nothing volatile is live there [notes]; r30
# and r31 are the HUD's and are kept.
ASM_HUD = """
sr_hud:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    std 31, 0x68(1)
    lis 11, {STATE_HA}
    addi 11, 11, {STATE_LO}
    lwz 12, {S_HUD_FRAMES}(11)
    addi 12, 12, 1
    stw 12, {S_HUD_FRAMES}(11)
    bl sr_beam
    lis 31, {STATE_HA}              # (r31 is the HUD's: kept)
    addi 31, 31, {STATE_LO}
    bl sr_self_apply
    bl sr_gear
    bl sr_cam
    bl sr_self_fx
    bl sr_held_place
    ld 31, 0x68(1)
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    ori 3, 30, 0                    # the displaced instruction
    blr
"""

# sr_pad: replaces bl PAD_READ; the test input behind the read (the armor mod's armor_pad).
ASM_PAD = """
sr_pad:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    bl {PAD_READ}
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lwz 4, {S_TEST_HELD}(3)
    cmpwi 4, 0
    beq sp_out
    lis 5, {PAD_HA}
    addi 5, 5, {PAD_LO}
    andis. 6, 4, 1                  # 0x10000: the left stick pushed forward (PAD +0xc, y)
    beq sp_buttons
    lis 6, {POOL_HA}
    addi 6, 6, {POOL_LO}
    lfs 0, {P_ONE}(6)
    fneg 0, 0
    stfs 0, 0xc(5)
sp_buttons:
    clrlwi 4, 4, 16
    lwz 6, 0xa0(5)                  # PAD's three sets (held, pressed, released, previous)
    or 6, 6, 4
    stw 6, 0xa0(5)
    lwz 6, 0xb0(5)
    or 6, 6, 4
    stw 6, 0xb0(5)
    lwz 6, 0xc0(5)
    or 6, 6, 4
    stw 6, 0xc0(5)
    lwz 7, {S_TEST_PRESS_N}(3)
    cmpwi 7, 0
    ble sp_out
    addi 7, 7, -1
    stw 7, {S_TEST_PRESS_N}(3)
    lwz 6, 0xa4(5)
    or 6, 6, 4
    stw 6, 0xa4(5)
    lwz 6, 0xb4(5)
    or 6, 6, 4
    stw 6, 0xb4(5)
    lwz 6, 0xc4(5)
    or 6, 6, 4
    stw 6, 0xc4(5)
    lhz 6, 0x8e(5)                  # the newest of the presses of the last frames (+0xe0, 30 words;
    cmplwi 6, 30                    # +0x8e is the next to be written, the moves' query starts one before)
    bge sp_out
    addi 6, 6, 29
    cmplwi 6, 30
    blt sp_slot
    addi 6, 6, -30
sp_slot:
    slwi 6, 6, 2
    add 6, 5, 6
    lwz 7, 0xe0(6)
    or 7, 7, 4
    stw 7, 0xe0(6)
sp_out:
    bl sr_toggle
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
