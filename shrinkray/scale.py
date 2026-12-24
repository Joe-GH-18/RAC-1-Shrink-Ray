"""The scale registry (plan D5, Phase 3): the one owner of every scale the mod changes.

REG_COUNT entries of E_SIZE in the state block (REG). An entry is made when the beam first holds a
moby (sr_entry): its moby, class and model (a record is reused after a death, so all three are
checked every frame), its own scale +0x2c then (E_BASE), its bounding radius then (E_RADIUS, world
units), and the factor (1.0). Every frame at HUD_HOOK (sr_scale, after sr_target):
  * the held target's factor moves R_RATE of the way to R_MIN (grow mode: R_GROW_RATE to R_MAX;
    either way on the same entry, so a target can be shrunk and grown back);
  * each entry still its moby gets +0x2c = E_BASE x E_FACTOR (written here it holds for the
    picture; the game never writes a moby's scale back, NOTES.md S1), and the stomp test
    (combat.py); a squashed one shrinks to nothing over R_SQUASH_FRAMES and stays so for
    SQUASH_HOLD frames, then (if it lives on) shows at its size again;
  * an entry whose moby died stays R_GONE_FRAMES frames as E_GONE (its debris, made that same frame,
    still finds it: spawn.py), then is dropped; one whose record was taken by another moby is dropped
    at once (another class or model, or alive again while gone).
Overload (Phase 4, sr_one): held by the beam at its smallest (within R_FULL_EPS of R_MIN) its
instability E_INSTAB rises by R_INSTAB_RATE a frame, else it falls by R_INSTAB_DECAY; a primed one
(a blast reached it, combat.py sr_blast) waits E_DELAY frames, then rises whatever the beam does.
While unstable it pulses: size x (1 + R_PULSE x instability x a triangle wave of 32 frames, played
1 to 4 times as fast as the instability rises). At 1.0 it pops (at most R_MAX_POPS start a frame):
it swells by R_POP_GROW over R_POP_FRAMES, then bursts (sr_blast).
While a scene plays (SCENE_FLAG), every entry shows at its own size (E_BASE) and nothing else of it
runs (no target either: sr_target), so scripted scenes see the actors as made; after it, as before.
Suck Cannon (Phase 6, sr_suck): an entry of an enemy (model kind 5) smaller than R_SUCK gets the
moby flag SUCKABLE, which the Suck Cannon's catch reads first; grown back past it, the flag goes
again, unless the enemy had it to begin with (E_HAD_SUCK). Its model gets the mod's suck interface
when it has none of its own (suck.py, which does the rest). While the cannon holds the moby (its
update is suck.py's), the entry only keeps it from showing bigger than its own size.
Speed (the user's wish, 2026-11-15: "smaller enemies are slower than bigger ones", sr_step): after
its own update has moved it, an entry's level step since last frame is scaled by
1 + R_SPEED_K x (factor - 1), kept within R_SPEED_MIN..R_SPEED_MAX (the upper bound keeps a giant
from being pushed through a wall: only a longer step could). A step longer than R_SPEED_JUMP (a
teleport, a respawn) is taken as it is. Heights are the game's (gravity, jumps). Not in scenes.
Regrow (the review: nothing undid a resized NPC or vendor): untouched for R_REGROW_AFTER frames (0:
never, the default) an entry eases back to 1 by R_REGROW_RATE a frame; NPCs and the vendor (kinds
that cannot be hurt, bosses too) after R_REGROW_NPC frames (0, never, by default since the user's wish 2026-11-17). An entry back within R_RELEASE_EPS
of 1, unheld and with nothing going on, is let go (its own scale written back): the registry does
not fill up with things at their own size. And when it is full, sr_entry gives up the entry nearest
its own size (a gone one first) instead of refusing the new target.
A level load clears the registry (sr_reset from sr_level).
"""

REG, REG_COUNT, E_SIZE = 0x100, 32, 0x30
E_MOBY, E_CLASS, E_FLAGS, E_TIMER, E_BASE, E_FACTOR, E_INSTAB, E_RADIUS, E_MODEL = (
    0x0, 0x4, 0x6, 0x7, 0x8, 0xC, 0x10, 0x14, 0x18)
E_DELAY, E_HELD = 0x1C, 0x1D        # u8: frames before a primed one rises; 1 while the beam holds it
E_STEP_OK = 0x1E                     # u8: 1 once E_PREV holds its place of the last frame
E_PREV = 0x20                        # f32 x, y: its place as the mod left it last frame (speed)
E_IDLE = 0x28                        # u16: frames since the beam last held it (regrow)
E_VARS = 0x2C                        # its variables pointer (+0x78) when entered: a respawned moby
                                     # in the same record is another one (the review, 2026-11-15)
E_SQUASH, E_POP, E_PRIMED, E_HAD_SUCK, E_GONE = 0x1, 0x2, 0x4, 0x8, 0x10
E_ROOM_HIT = 0x20                    # growing, it reached a wall or a ceiling (sr_room): it grows no further
SUCKABLE = 0x1000          # moby +0x34: the Suck Cannon may take it (with model kind 5; its test at 0x48a1c0)
E_BUSY = E_SQUASH | E_POP
E_LIVE = E_SQUASH | E_POP | E_PRIMED
E_UNSQUASH = 0xFE
SQUASH_HOLD = 60
INT_TO_FLOAT = 0x502730
SCENE_FLAG = 0xA10708      # not 0 while the game plays a scene [Boxbreaker mods/coop/flight.py]

ASM_SCALE = """
# sr_room (r3 an entry, held and growing; r31 STATE, r30 TUNE): the game's ray from its centre (its
# place, up by its grown radius) out by its grown radius x R_ROOM_K, one of five ways a frame (+x, -x,
# +y, -y, up); a hit marks it E_ROOM_HIT (sr_scale then lets it grow no further). R_GROW_WALLS 0: off.
sr_room:
    lwz 4, {R_GROW_WALLS}(30)
    cmpwi 4, 0
    beqlr
    lbz 4, {E_FLAGS}(3)
    andi. 4, 4, {E_ROOM_HIT}
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 29, 0x70(1)
    mr 29, 3
    lwz 5, {E_MOBY}(29)
    lfs 1, {E_RADIUS}(29)           # f1 its grown radius
    lfs 2, {E_FACTOR}(29)
    fmuls 1, 1, 2
    lfs 3, 0x10(5)                  # A: its centre
    lfs 4, 0x14(5)
    lfs 5, 0x18(5)
    fadds 5, 5, 1
    stfs 3, {S_RAY_A}(31)
    stfs 4, {S_RAY_A} + 4(31)
    stfs 5, {S_RAY_A} + 8(31)
    lwz 6, {S_FRAMES}(31)           # the way of this frame
    andi. 6, 6, 7
    slwi 6, 6, 4
    lis 7, {POOL_HA}
    addi 7, 7, {POOL_LO} + {P_ROOM_WAYS}
    add 7, 7, 6
    lfs 6, {R_ROOM_K}(30)
    fmuls 1, 1, 6
    lfs 6, 0(7)                     # B = A + way x radius x K
    fmadds 3, 6, 1, 3
    lfs 6, 4(7)
    fmadds 4, 6, 1, 4
    lfs 6, 8(7)
    fmadds 5, 6, 1, 5
    stfs 3, {S_RAY_B}(31)
    stfs 4, {S_RAY_B} + 4(31)
    stfs 5, {S_RAY_B} + 8(31)
    addi 3, 31, {S_RAY_A}
    addi 4, 31, {S_RAY_B}
    lwz 5, {R_RAY_FLAGS}(30)
    lwz 6, {E_MOBY}(29)
    li 7, 0
    bl {RAY}
    cmpwi 3, 0
    beq srm_out
    lbz 4, {E_FLAGS}(29)
    ori 4, 4, {E_ROOM_HIT}
    stb 4, {E_FLAGS}(29)
srm_out:
    ld 29, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_reset: no entries, no target (a level starts)
sr_reset:
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    li 4, 0
    stw 4, {S_TARGET}(3)
    addi 3, 3, {REG}
    li 5, {REG_COUNT}
    mtctr 5
srs_next:
    stw 4, {E_MOBY}(3)
    addi 3, 3, {E_SIZE}
    bdnz srs_next
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    b sr_sk_reset

# sr_find (r3 moby; r31 STATE) -> r3 its entry, or 0 (leaf; r4, r5, ctr)
sr_find:
    addi 4, 31, {REG}
    li 5, {REG_COUNT}
    mtctr 5
sfd_next:
    lwz 5, {E_MOBY}(4)
    cmplw 5, 3
    beq sfd_yes
    addi 4, 4, {E_SIZE}
    bdnz sfd_next
    li 3, 0
    blr
sfd_yes:
    mr 3, 4
    blr

# sr_entry (r3 moby; r31 STATE, r30 TUNE) -> r3 its entry (made now if it has none), 0 when full
# (leaf; r4..r8, f0, f1)
sr_entry:
    addi 4, 31, {REG}
    li 5, {REG_COUNT}
    mtctr 5
    li 6, 0                         # r6 a free entry
sen_find:
    lwz 5, {E_MOBY}(4)
    cmplw 5, 3
    bne sen_other
    lwz 7, 0x24(3)                  # the same model, not gone: it is the one entered
    lwz 8, {E_MODEL}(4)
    cmplw 7, 8
    bne sen_new
    lbz 7, {E_FLAGS}(4)
    andi. 7, 7, {E_GONE}
    bne sen_new
    lwz 7, 0x78(3)
    lwz 8, {E_VARS}(4)
    cmplw 7, 8
    bne sen_new
    mr 3, 4
    blr
sen_other:
    cmpwi 5, 0
    bne sen_more
    cmpwi 6, 0
    bne sen_more
    mr 6, 4
sen_more:
    addi 4, 4, {E_SIZE}
    bdnz sen_find
    mr. 4, 6
    bne sen_new
    addi 4, 31, {REG}               # full: give up the one nearest its own size (a gone one first)
    li 5, {REG_COUNT}
    mtctr 5
    li 6, 0
    lfs 0, {R_RANGE2}(30)           # (a big number)
sen_evict:
    lbz 7, {E_FLAGS}(4)
    andi. 8, 7, {E_BUSY}
    bne sen_evict_next
    andi. 8, 7, {E_GONE}
    beq sen_evict_live
    mr 6, 4
    b sen_evicted
sen_evict_live:
    lfs 1, {E_FACTOR}(4)
    lfs 2, {R_ONE}(30)
    fsubs 1, 1, 2
    fabs 1, 1
    fcmpu 0, 1, 0
    bge sen_evict_next
    fmr 0, 1
    mr 6, 4
sen_evict_next:
    addi 4, 4, {E_SIZE}
    bdnz sen_evict
    cmpwi 6, 0
    bne sen_evicted
    li 3, 0
    blr
sen_evicted:
    lwz 7, {E_MOBY}(6)              # its own size back, if its record is still it
    lhz 8, 0xa6(7)
    lhz 9, {E_CLASS}(6)
    cmpw 8, 9
    bne sen_evict_go
    lfs 1, {E_BASE}(6)
    stfs 1, 0x2c(7)
sen_evict_go:
    mr 4, 6
sen_new:
    stw 3, {E_MOBY}(4)
    lhz 5, 0xa6(3)
    sth 5, {E_CLASS}(4)
    lwz 5, 0x24(3)
    stw 5, {E_MODEL}(4)
    lhz 5, 0x34(3)                  # did it have the Suck Cannon's flag already?
    andi. 5, 5, {SUCKABLE}
    li 5, 0
    beq sen_flags
    li 5, {E_HAD_SUCK}
sen_flags:
    stb 5, {E_FLAGS}(4)
    lwz 5, 0x78(3)
    stw 5, {E_VARS}(4)
    li 5, 0
    sth 5, {E_IDLE}(4)
    stb 5, {E_STEP_OK}(4)
    stb 5, {E_TIMER}(4)
    stb 5, {E_DELAY}(4)
    stb 5, {E_HELD}(4)
    stw 5, {E_INSTAB}(4)
    lwz 5, 0x2c(3)
    stw 5, {E_BASE}(4)
    lfs 0, 0xc(3)
    lfs 1, {R_INV_1024}(30)
    fmuls 0, 0, 1
    stfs 0, {E_RADIUS}(4)
    lfs 0, {R_ONE}(30)
    stfs 0, {E_FACTOR}(4)
    lwz 5, {S_ENTRIES}(31)
    addi 5, 5, 1
    stw 5, {S_ENTRIES}(31)
    mr 3, 4
    blr

# sr_scale (r31 STATE, r30 TUNE): the target shrinks, every entry's frame, its size written
sr_scale:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    std 27, 0x80(1)
    li 3, 0
    stw 3, {S_POPS_NOW}(31)
    stw 3, {S_HOLD_ENTRY}(31)       # (audio.py)
    lwz 3, {S_MODE}(31)             # the beam's look (fx.py): the mode, or overload below
    stw 3, {S_LOOK}(31)
    lwz 3, {S_TARGET}(31)
    cmpwi 3, 0
    beq ssc_all
    bl sr_entry
    cmpwi 3, 0
    beq ssc_all
    lbz 4, {E_FLAGS}(3)
    andi. 4, 4, {E_BUSY}
    bne ssc_all
    li 4, 1
    stb 4, {E_HELD}(3)
    stw 3, {S_HOLD_ENTRY}(31)
    lwz 4, {S_MODE}(31)             # growing: room round it? (sr_room sets E_ROOM_HIT once it touches)
    cmpwi 4, 0
    beq ssc_shrinking
    mr 29, 3
    bl sr_room
    mr 3, 29
    b ssc_limits
ssc_shrinking:
    lbz 4, {E_FLAGS}(3)
    andi. 4, 4, 0xff ^ {E_ROOM_HIT}
    stb 4, {E_FLAGS}(3)
ssc_limits:
    lwz 5, {E_MOBY}(3)              # r6 1 for one of R_SAFE_CLASSES (bosses: R_BOSS_MIN..R_BOSS_MAX)
    lhz 5, 0xa6(5)
    li 6, 0
    lhz 7, {R_SAFE_CLASSES} + 0(30)
    cmpwi 7, 0
    beq ssc_safe_0
    cmpw 5, 7
    bne ssc_safe_0
    li 6, 1
ssc_safe_0:
    lhz 7, {R_SAFE_CLASSES} + 2(30)
    cmpwi 7, 0
    beq ssc_safe_1
    cmpw 5, 7
    bne ssc_safe_1
    li 6, 1
ssc_safe_1:
    lhz 7, {R_SAFE_CLASSES} + 4(30)
    cmpwi 7, 0
    beq ssc_safe_2
    cmpw 5, 7
    bne ssc_safe_2
    li 6, 1
ssc_safe_2:
    lhz 7, {R_SAFE_CLASSES} + 6(30)
    cmpwi 7, 0
    beq ssc_safe_3
    cmpw 5, 7
    bne ssc_safe_3
    li 6, 1
ssc_safe_3:
    lhz 7, {R_SAFE_CLASSES} + 8(30)
    cmpwi 7, 0
    beq ssc_safe_4
    cmpw 5, 7
    bne ssc_safe_4
    li 6, 1
ssc_safe_4:
    lhz 7, {R_SAFE_CLASSES} + 10(30)
    cmpwi 7, 0
    beq ssc_safe_5
    cmpw 5, 7
    bne ssc_safe_5
    li 6, 1
ssc_safe_5:
    lhz 7, {R_SAFE_CLASSES} + 12(30)
    cmpwi 7, 0
    beq ssc_safe_6
    cmpw 5, 7
    bne ssc_safe_6
    li 6, 1
ssc_safe_6:
    lhz 7, {R_SAFE_CLASSES} + 14(30)
    cmpwi 7, 0
    beq ssc_safe_7
    cmpw 5, 7
    bne ssc_safe_7
    li 6, 1
ssc_safe_7:
    lfs 1, {E_FACTOR}(3)            # factor += (R_MIN - factor) x R_RATE, or towards R_MAX growing
    lfs 2, {R_MIN}(30)
    lfs 3, {R_RATE}(30)
    cmpwi 6, 0
    beq ssc_mode
    lfs 2, {R_BOSS_MIN}(30)
ssc_mode:
    lwz 4, {S_MODE}(31)
    cmpwi 4, 0
    beq ssc_toward
    lfs 2, {R_MAX}(30)
    lfs 3, {R_GROW_RATE}(30)
    cmpwi 6, 0
    beq ssc_room
    lfs 2, {R_BOSS_MAX}(30)
ssc_room:
    lbz 4, {E_FLAGS}(3)             # it touched a wall or a ceiling: no bigger
    andi. 4, 4, {E_ROOM_HIT}
    beq ssc_toward
    fcmpu 0, 2, 1
    ble ssc_toward
    fmr 2, 1
ssc_toward:
    fsubs 2, 2, 1
    fmadds 1, 2, 3, 1
    stfs 1, {E_FACTOR}(3)
    lwz 4, {S_MODE}(31)             # shrinking an unstable one: the overload look
    cmpwi 4, 0
    bne ssc_all
    lfs 1, {E_INSTAB}(3)
    lfs 2, {R_ZERO}(30)
    fcmpu 0, 1, 2
    ble ssc_all
    li 4, 2
    stw 4, {S_LOOK}(31)
ssc_all:
    addi 29, 31, {REG}              # r29 the entry, r28 how many are left, r27 its moby
    li 28, {REG_COUNT}
ssc_next:
    lwz 27, {E_MOBY}(29)
    cmpwi 27, 0
    beq ssc_more
    lhz 3, 0xa6(27)                 # still its moby's record?
    lhz 4, {E_CLASS}(29)
    cmpw 3, 4
    bne ssc_drop
    lwz 3, 0x24(27)
    lwz 4, {E_MODEL}(29)
    cmplw 3, 4
    bne ssc_drop
    lwz 3, 0x78(27)
    lwz 4, {E_VARS}(29)
    cmplw 3, 4
    bne ssc_drop
    lbz 5, 0x20(27)
    lbz 3, {E_FLAGS}(29)
    andi. 4, 3, {E_GONE}
    beq ssc_alive_check
    cmplwi 5, 0x80                  # gone: alive again is another moby; else its time runs out
    blt ssc_drop
    lbz 3, {E_TIMER}(29)
    addi 3, 3, -1
    stb 3, {E_TIMER}(29)
    cmpwi 3, 0
    ble ssc_drop
    b ssc_more
ssc_alive_check:
    cmplwi 5, 0x80                  # it died just now: kept a while (its debris, spawn.py)
    blt ssc_alive
    li 3, {E_GONE}
    stb 3, {E_FLAGS}(29)
    lwz 3, {R_GONE_FRAMES}(30)
    stb 3, {E_TIMER}(29)
    b ssc_more
ssc_alive:
    lwz 3, 0x74(27)                 # the Suck Cannon holds it (suck.py): its sizes, but none bigger
    addi 4, 31, {S_SUCK_OPD} + {SK_UPDATE_OPD}   # than the entry's own, and nothing else of ours
    cmplw 3, 4
    bne ssc_own
    lfs 1, {E_BASE}(29)
    lfs 2, {E_FACTOR}(29)
    fmuls 1, 1, 2
    lfs 2, 0x2c(27)
    fcmpu 0, 2, 1
    bge ssc_cap
    fmr 1, 2
ssc_cap:
    stfs 1, 0x2c(27)
    li 3, 0
    stb 3, {E_STEP_OK}(29)
    b ssc_held
ssc_own:
    lis 3, {SCENE_FLAG_HA}          # a scene: as it was made
    lwz 3, {SCENE_FLAG_LO}(3)
    lfs 1, {E_BASE}(29)
    cmpwi 3, 0
    bne ssc_set
    bl sr_one
    stfs 1, 0x2c(27)
    bl sr_suck
    bl sr_step
    bl sr_release
    b ssc_held
ssc_set:
    stfs 1, 0x2c(27)
    li 3, 0                         # (a scene: its place is resynced after it)
    stb 3, {E_STEP_OK}(29)
ssc_held:
    li 3, 0
    stb 3, {E_HELD}(29)
    b ssc_more
ssc_drop:
    li 3, 0
    stw 3, {E_MOBY}(29)
ssc_more:
    addi 29, 29, {E_SIZE}
    addic. 28, 28, -1
    bne ssc_next
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    ld 27, 0x80(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_release (r29 entry, r27 its moby; r30 TUNE): back at its own size, unheld, nothing going on: let go
# (leaf; r3, f1, f2)
sr_release:
    lbz 3, {E_HELD}(29)
    cmpwi 3, 0
    bnelr
    lbz 3, {E_FLAGS}(29)
    andi. 3, 3, {E_LIVE}
    bnelr
    lfs 1, {E_INSTAB}(29)
    lfs 2, {R_ZERO}(30)
    fcmpu 0, 1, 2
    bgtlr
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_ONE}(30)
    fsubs 1, 1, 2
    fabs 1, 1
    lfs 2, {R_RELEASE_EPS}(30)
    fcmpu 0, 1, 2
    bgelr
    lfs 1, {E_BASE}(29)
    stfs 1, 0x2c(27)
    li 3, 0
    stw 3, {E_MOBY}(29)
    blr

# sr_step (r29 entry, r27 its moby; r31 STATE, r30 TUNE): its step this frame scaled with its size; a
# longer step only when the game's ray finds no wall along it (the review: giants could leave arenas)
sr_step:
    lbz 3, {E_STEP_OK}(29)
    cmpwi 3, 0
    beq sst2_sync
    lwz 3, {R_SPEED_ON}(30)
    cmpwi 3, 0
    beq sst2_sync
    lfs 1, 0x10(27)                 # its step: f3, f4
    lfs 2, {E_PREV}(29)
    fsubs 3, 1, 2
    lfs 1, 0x14(27)
    lfs 2, {E_PREV} + 4(29)
    fsubs 4, 1, 2
    fmuls 5, 3, 3
    fmadds 5, 4, 4, 5
    lfs 6, {R_SPEED_JUMP}(30)
    fmuls 6, 6, 6
    fcmpu 0, 5, 6
    bgt sst2_sync                   # a teleport: as it is
    lfs 1, {E_FACTOR}(29)           # f0 = 1 + R_SPEED_K x (factor - 1), within MIN..MAX
    lfs 2, {R_ONE}(30)
    fsubs 1, 1, 2
    lfs 7, {R_SPEED_K}(30)
    fmadds 0, 1, 7, 2
    lfs 7, {R_SPEED_MIN}(30)
    fcmpu 0, 0, 7
    bge sst2_min
    fmr 0, 7
sst2_min:
    lfs 7, {R_SPEED_MAX}(30)
    fcmpu 0, 0, 7
    ble sst2_max
    fmr 0, 7
sst2_max:
    lfs 2, {E_PREV}(29)             # its new place: f1, f5
    fmadds 1, 3, 0, 2
    lfs 2, {E_PREV} + 4(29)
    fmadds 5, 4, 0, 2
    lfs 6, {R_ONE}(30)
    fcmpu 0, 0, 6
    ble sst2_put
    stfs 1, {S_RAY_B}(31)           # longer: the ray from where the game put it
    stfs 5, {S_RAY_B} + 4(31)
    lfs 2, 0x18(27)
    lfs 7, {R_STEP_UP}(30)
    fadds 2, 2, 7
    stfs 2, {S_RAY_B} + 8(31)
    stfs 2, {S_RAY_A} + 8(31)
    stfs 6, {S_RAY_A} + 12(31)
    stfs 6, {S_RAY_B} + 12(31)
    lwz 3, 0x10(27)
    stw 3, {S_RAY_A}(31)
    lwz 3, 0x14(27)
    stw 3, {S_RAY_A} + 4(31)
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    addi 3, 31, {S_RAY_A}
    addi 4, 31, {S_RAY_B}
    lwz 5, {R_RAY_FLAGS}(30)
    mr 6, 27
    li 7, 0
    bl {RAY}
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    cmpwi 3, 0
    bne sst2_sync                   # a wall: its own step
    lfs 1, {S_RAY_B}(31)
    lfs 5, {S_RAY_B} + 4(31)
sst2_put:
    lhz 3, 0xa6(27)                 # Drek: his update builds his place from his ground place
    cmpwi 3, {DREK_CLASS}           # (DREK_PLACE), so that moves by the same change
    bne sst2_store
    lwz 4, 0x78(27)
    cmpwi 4, 0
    beq sst2_store
    lfs 2, 0x10(27)
    fsubs 2, 1, 2
    lfs 6, {DREK_PLACE}(4)
    fadds 6, 6, 2
    stfs 6, {DREK_PLACE}(4)
    lfs 2, 0x14(27)
    fsubs 2, 5, 2
    lfs 6, {DREK_PLACE} + 4(4)
    fadds 6, 6, 2
    stfs 6, {DREK_PLACE} + 4(4)
sst2_store:
    stfs 1, 0x10(27)
    stfs 5, 0x14(27)
sst2_sync:
    lwz 3, 0x10(27)
    stw 3, {E_PREV}(29)
    lwz 3, 0x14(27)
    stw 3, {E_PREV} + 4(29)
    li 3, 1
    stb 3, {E_STEP_OK}(29)
    blr

# sr_suck (r29 entry, r27 its moby; r31 STATE, r30 TUNE): while it is small, the Suck Cannon's flag,
# and the mod's suck interface on its model if the model has none of its own (suck.py) (leaf; r3..r7)
sr_suck:
    lwz 3, {R_SUCK_ON}(30)
    cmpwi 3, 0
    beqlr
    lwz 3, 0x24(27)
    lhz 4, 0x46(3)
    cmpwi 4, 5
    bnelr
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_SUCK}(30)
    fcmpu 0, 1, 2
    bge ssk_flag
    lwz 4, 0x2c(3)
    lis 5, {SUCK_VT_DEFAULT_HA}
    addi 5, 5, {SUCK_VT_DEFAULT_LO}
    cmplw 4, 5
    bne ssk_flag
    addi 5, 31, {S_SUCK_VT}
    stw 5, 0x2c(3)
ssk_flag:
    lbz 4, {E_FLAGS}(29)
    andi. 5, 4, {E_HAD_SUCK}
    bnelr
    lhz 6, 0x34(27)
    li 7, {SUCKABLE}
    fcmpu 0, 1, 2
    blt ssk_on
    andc 6, 6, 7
    b ssk_set
ssk_on:
    or 6, 6, 7
ssk_set:
    sth 6, 0x34(27)
    blr

# sr_one (r29 entry, r27 its moby; r31 STATE, r30 TUNE) -> f1 its size this frame
sr_one:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    stfd 31, 0x80(1)
    stfd 30, 0x88(1)
    lhz 4, {E_IDLE}(29)             # frames since the beam held it
    lbz 5, {E_HELD}(29)
    cmpwi 5, 0
    li 5, 0
    bne so_idle_set
    mr 5, 4
    cmplwi 5, 0xffff
    bge so_idle_set
    addi 5, 5, 1
so_idle_set:
    sth 5, {E_IDLE}(29)
    lbz 4, {E_FLAGS}(29)            # regrow (not while anything goes on with it)
    andi. 4, 4, {E_LIVE}
    bne so_grown
    lwz 4, {R_REGROW_AFTER}(30)
    cmpwi 4, 0
    beq so_npc
    cmpw 5, 4
    bge so_regrow
so_npc:
    lwz 4, {R_REGROW_NPC}(30)
    cmpwi 4, 0
    beq so_grown
    cmpw 5, 4
    blt so_grown
    mr 3, 27
    bl sr_harmable
    cmpwi 3, 0
    bne so_grown
so_regrow:
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_ONE}(30)
    fsubs 2, 2, 1
    lfs 3, {R_REGROW_RATE}(30)
    fmadds 1, 2, 3, 1
    stfs 1, {E_FACTOR}(29)
so_grown:
    lfs 30, {E_BASE}(29)            # f30 its size: base x factor
    lfs 1, {E_FACTOR}(29)
    fmuls 30, 30, 1
    lbz 3, {E_FLAGS}(29)
    andi. 4, 3, {E_SQUASH}
    bne so_squash
    andi. 4, 3, {E_POP}
    bne so_pop
    lfs 31, {E_INSTAB}(29)          # f31 its instability
    andi. 4, 3, {E_PRIMED}
    beq so_beam
    lbz 4, {E_DELAY}(29)            # primed: first its delay
    cmpwi 4, 0
    ble so_rise
    addi 4, 4, -1
    stb 4, {E_DELAY}(29)
    b so_pulse
so_beam:
    lbz 4, {E_HELD}(29)             # held by the beam at its smallest
    cmpwi 4, 0
    beq so_decay
    mr 3, 27                        # (only what can be hurt overloads: no NPCs)
    bl sr_harmable
    cmpwi 3, 0
    beq so_decay
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_MIN}(30)
    fsubs 1, 1, 2
    lfs 2, {R_FULL_EPS}(30)
    fcmpu 0, 1, 2
    bgt so_decay
so_rise:
    lfs 1, {R_INSTAB_RATE}(30)
    fadds 31, 31, 1
    lfs 1, {R_ONE}(30)
    fcmpu 0, 31, 1
    blt so_keep
    lwz 4, {S_POPS_NOW}(31)         # it pops (no more than R_MAX_POPS start a frame)
    lwz 5, {R_MAX_POPS}(30)
    cmpw 4, 5
    bge so_full
    addi 4, 4, 1
    stw 4, {S_POPS_NOW}(31)
    lbz 3, {E_FLAGS}(29)
    ori 3, 3, {E_POP}
    stb 3, {E_FLAGS}(29)
    lwz 3, {R_POP_FRAMES}(30)
    stb 3, {E_TIMER}(29)
so_full:
    lfs 31, {R_ONE}(30)
    b so_keep
so_decay:
    lfs 1, {R_INSTAB_DECAY}(30)
    fsubs 31, 31, 1
    lfs 1, {R_ZERO}(30)
    fcmpu 0, 31, 1
    bge so_keep
    fmr 31, 1
so_keep:
    stfs 31, {E_INSTAB}(29)
so_pulse:
    lfs 31, {E_INSTAB}(29)
    lfs 1, {R_ZERO}(30)
    fcmpu 0, 31, 1
    ble so_stomp
    lfs 1, {R_THREE}(30)            # the triangle's speed: 1 + int(3 x instability)
    fmuls 1, 31, 1
    fctiwz 1, 1
    stfd 1, 0x70(1)
    lwz 4, 0x74(1)
    addi 4, 4, 1
    lwz 3, {S_FRAMES}(31)
    mullw 3, 3, 4
    andi. 3, 3, 31
    addi 3, 3, -16                  # |t - 16|
    srawi 5, 3, 31
    xor 3, 3, 5
    subf 3, 5, 3
    bl {INT_TO_FLOAT}
    lfs 2, {R_TRI_INV}(30)
    fmuls 1, 1, 2
    lfs 2, {R_PULSE}(30)
    fmuls 1, 1, 2
    fmuls 1, 1, 31
    lfs 2, {R_ONE}(30)
    fadds 1, 1, 2
    fmuls 30, 30, 1
so_stomp:
    mr 3, 29
    bl sr_stomp
    b so_out
so_pop:
    lbz 3, {E_TIMER}(29)            # swelling; at 0 it bursts
    cmpwi 3, 0
    bgt so_grow
    mr 3, 29
    bl sr_blast
    lfs 30, {R_ZERO}(30)
    b so_out
so_grow:
    addi 3, 3, -1
    stb 3, {E_TIMER}(29)
    lwz 4, {R_POP_FRAMES}(30)
    subf 3, 3, 4
    bl {INT_TO_FLOAT}
    lfs 2, {R_POP_INV}(30)
    fmuls 1, 1, 2
    lfs 2, {R_POP_GROW}(30)
    fmuls 1, 1, 2
    lfs 2, {R_ONE}(30)
    fadds 1, 1, 2
    fmuls 30, 30, 1
    b so_out
so_squash:
    lbz 3, {E_TIMER}(29)            # squashed: (timer - SQUASH_HOLD) / frames of it left
    cmpwi 3, 0
    bgt so_sq_on
    lbz 3, {E_FLAGS}(29)            # it lived through it: as it was
    andi. 3, 3, {E_UNSQUASH}
    stb 3, {E_FLAGS}(29)
    b so_out
so_sq_on:
    addi 3, 3, -1
    stb 3, {E_TIMER}(29)
    addi 3, 3, -{SQUASH_HOLD}
    cmpwi 3, 0
    bgt so_sq_part
    lfs 30, {R_ZERO}(30)
    b so_out
so_sq_part:
    bl {INT_TO_FLOAT}
    lfs 2, {R_SQUASH_INV}(30)
    fmuls 1, 1, 2
    fmuls 30, 30, 1
so_out:
    fmr 1, 30
    lfd 31, 0x80(1)
    lfd 30, 0x88(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr
"""


# Drek (class 0x58e, Veldin 2) is one moby whose machine's top (the platform he stands on, both arms)
# did not shrink (the user, 2026-11-17: "he is multi mobi, he is not shrinking properly"): his update
# calls 0x275240, which sets his scale +0x2c to his model's size every frame (0x275294 stfs f1,
# 0x2c(r31); his scale read 1.0 in 6 of 60 samples) and builds the rest of him from it; the registry's
# write at HUD_HOOK only reached the picture of his body. sr_boss_scale, a jump hook on that store,
# stores the size times the moby's registry factor (not during a scene), so his update builds all of
# him at it. Mid-function: every register it touches (r3..r6, f0, cr) is kept below r1 (red zone).
BOSS_SCALE_STORE = 0x275294
BOSS_SCALE_WORD = 0xD03F002C              # stfs f1, 0x2c(r31)
BOSS_SCALE_BACK = BOSS_SCALE_STORE + 4

# His machine's top is two more mobys (the user, 2026-11-19: "the parts do not properly look matching
# like the normal sized boss"): the same function keeps them in his variables, +0x3a0 the platform with
# the side arms (class 0x58f) and +0x3a4 Drek himself on it (class 0x4e1, placed on the platform's
# joint 0), spawned there when missing, then each frame put on his joint 4 (0xf1038 joint matrix ->
# rows, 0xf1114 joint place -> +0x10). Their places follow his scale, their sizes are their own +0x2c
# (their model's +0x24: 0.5 and 0.1667 [checked live]), which nothing shrank: at 0.2 the platform and
# Drek stood full size on a small machine. sr_boss_scale sets them to their model's size times his
# factor (alone when he is not in the registry or a scene plays) [checked live by writing them].
DREK_CLASS = 0x58E
DREK_PART_A, DREK_PART_B = 0x3A0, 0x3A4    # his variables: the platform, Drek on it
# His speed (the user, 2026-11-19: "make drek also slower when he is small, like other enemies"): his
# variables' +0x3c0 is his ground place (x, y follow him, z 100.25 [checked live]) and his update
# builds his place +0x10 from it every frame, so sr_step's shorter step was undone the next frame.
# sr_step moves that ground place by the same change as his place.
DREK_PLACE = 0x3C0

ASM_BOSS_SCALE = """
# sr_boss_scale: jump hook at BOSS_SCALE_STORE (r31 the moby, f1 its size): times its registry factor;
# Drek's two top parts (DREK_PART_A/B) at their model's size times the same factor
sr_boss_scale:
    std 3, -0x10(1)
    std 4, -0x18(1)
    std 5, -0x20(1)
    std 6, -0x28(1)
    stfd 0, -0x30(1)
    mfcr 6
    stw 6, -0x34(1)
    std 7, -0x40(1)
    stfd 2, -0x48(1)
    li 7, 0                         # r7 1 once f0 holds his factor
    lis 3, {SCENE_FLAG_HA}          # a scene: as made
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bne sbsc_parts
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO} + {REG}
    li 5, {REG_COUNT}
sbsc_next:
    lwz 6, {E_MOBY}(4)
    cmplw 6, 31
    beq sbsc_found
    addi 4, 4, {E_SIZE}
    addi 5, 5, -1
    cmpwi 5, 0
    bne sbsc_next
    b sbsc_parts
sbsc_found:
    lfs 0, {E_FACTOR}(4)
    fmuls 1, 1, 0
    li 7, 1
sbsc_parts:
    lhz 3, 0xa6(31)
    cmpwi 3, {DREK_CLASS}
    bne sbsc_out
    lwz 4, 0x78(31)
    cmpwi 4, 0
    beq sbsc_out
    lwz 5, {DREK_PART_A}(4)
    bl sbsc_part
    lwz 5, {DREK_PART_B}(4)
    bl sbsc_part
sbsc_out:
    lfd 2, -0x48(1)
    ld 7, -0x40(1)
    lwz 6, -0x34(1)
    mtcrf 0xff, 6
    ld 3, -0x10(1)
    ld 4, -0x18(1)
    ld 5, -0x20(1)
    ld 6, -0x28(1)
    lfd 0, -0x30(1)
    stfs 1, 0x2c(31)
    b {BOSS_SCALE_BACK}

# sbsc_part (r5 a part moby or 0; r7, f0 as above): its +0x2c = its model's +0x24 (times f0 when r7)
sbsc_part:
    cmpwi 5, 0
    beqlr
    lwz 6, 0x24(5)
    cmpwi 6, 0
    beqlr
    lfs 2, 0x24(6)
    cmpwi 7, 0
    beq sbsc_part_set
    fmuls 2, 2, 0
sbsc_part_set:
    stfs 2, 0x2c(5)
    blr
"""
