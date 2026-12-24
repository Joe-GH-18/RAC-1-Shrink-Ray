"""Suck Cannon synergy (Phase 6, story 3.3): a shrunken enemy is caught, stored and fired like the
cannon's own ammunition.

How the game does it [checked: ELF, 2026-11-16]. An enemy the cannon may take has, on its model's
+0x2c, a class interface of its own (a table of six OPDs; every other model has the default one,
SUCK_VT_DEFAULT, whose first entry the catch refuses). Its entries:
    +0x00 pull      the class's wrapper of SUCK_PULL (moby, the nozzle, the cannon)
    +0x04 swallow   ... of SUCK_SWALLOW: at the nozzle, scale 0, into the store (hero +0x2050)
    +0x08 fire      ... of SUCK_FIRE (moby, velocity, target, f1)
    +0x0c release   ... of SUCK_RELEASE: let go before it was swallowed
    +0x10 record    -> its suck record (in its own variables), 0 for none
    +0x14 delete    the default (delete the moby)
The record (0xa0 bytes): +0x0 the pull point, +0xc the pull's strength (falls each frame, set by
each pull; at 0 the release runs), +0x60 the cannon, +0x64 a distance, +0x68 its phase (1..2
pulled, 3 at the nozzle, 4 stored, 5/6 fired, 8 done), +0x6a its store row, +0x70 a table of
animation ids (bytes 1..7) played on the moby, +0x88 copied to the moby's +0x98 when fired, +0x9c
a sound of its model (-1 none), +0x78 a value for the moby's +0x58 (1.0, as the catch writes it),
+0x80 its radius for the hits while fired (on mobys: COLLECT, on the world: 0x59e20), +0x9e its
impact sound (-1 none), +0x7c its regrowth after the swallow (scale += +0x7c x the model's scale a frame while fired; the
classes set it themselves, nothing in the cannon does: with 0 a fired enemy flies at scale 0, so with
no bounding radius, through the floor [checked]). While pulled, stored and flying, the class's own update calls
SUCK_FLY (moby, a struct of which +0x44 is a turn speed) instead of its usual work, and goes back
to it once that returns non-zero. The catch (0x488250) needs: moby flag 0x1000, a record with phase
<= 5, 2D distance < 15, Ratchet's state, room in the store, then a cone and the game's ray from the
nozzle (which leaves the moby itself out: its full-size collision is no wall here).

What the mod adds: for an enemy model with the default interface, once one of its mobys is shrunk
below R_SUCK (scale.py sr_suck), the model gets the mod's interface (S_SUCK_VT; models are loaded
anew with each level). Its record entry gives a record only for a moby the cannon may take now
(sr_sk_small: an enemy, not a boss, alive, smaller than R_SUCK, within reach) or holds already; any
other moby of that model gets 0 and is passed over, as the game passes over its own refused ones.
Records live in SK_SLOTS slots of the state block. The pull, swallow and fire entries call the
game's routine and, while it holds the moby, give the moby's update (+0x74) to sr_sk_update, which
calls SUCK_FLY as the cannon's own enemies do and hands the update back (with the +0x34 bit 4 the
swallow sets put back as it was) when that returns non-zero, when the release runs, or when the moby
dies (then its own update runs at once: its death, its bolts). While the cannon holds it, the
registry writes no size bigger than the entry's own (scale.py: the cannon's shrinking into the
nozzle shows, its regrowth while flying does not) and does nothing else with it (no stomp).

The OPDs point at trampolines (sr_sk_tramps); keystone gives no label addresses, so sr_sk_base
finds them at run time and sr_sk_opds writes the OPDs and the interface every frame.
"""

SUCK_PULL = 0x48A718       # (r3 moby, r4 pull point, r5 cannon) -> 0 not pulled, 1..3
SUCK_SWALLOW = 0x48AA70    # (r3 moby, r4 point) -> 1 swallowed
SUCK_FIRE = 0x48ACB8       # (r3 moby, r4 velocity, r5 target, f1) -> 2 fired
SUCK_RELEASE = 0x48AFE8    # (r3 moby) -> ...
SUCK_FLY = 0x48C188        # (r3 moby, r4 struct) -> not 0 when the cannon is done with it
SUCK_VT_DEFAULT = 0x71D1F0  # the default class interface: no suck
SUCK_DELETE_OPD = 0x70F060  # its +0x14 entry (delete the moby), kept in ours
GAME_TOC = 0x722328        # r2 of the game's own OPDs

SK_SLOTS, SK_SIZE = 12, 0x100
SK_WORDS = SK_SIZE // 4
SK_ANIMS = 0xA0            # 8 bytes: the animation table (+0x70 points here)
SK_MOBY = 0xA8             # the moby (0: a free slot)
SK_VARS = 0xAC             # its +0x78 when the slot was made: the same moby
SK_SAVED = 0xB0            # its own update (+0x74) while the cannon holds it, 0 otherwise
SK_BITS = 0xB4             # its +0x34 & 4 then
SK_STRUCT = 0xB8           # the struct SUCK_FLY is given (it uses +0x44 only)
SK_TIMER = 0xB8            # frames since it was fired (its +0: unused by SUCK_FLY)
SK_FLY_FRAMES = 240        # fired and not done after this: its own update back (sr_sk_tick)
SK_UPDATE_OPD = 5 * 8      # the sixth OPD of S_SUCK_OPD: the update
SK_REGROW = 0.1
SK_REGROW_HI, SK_REGROW_LO16 = 0x3dcc, 0xcccd   # its float bits
ONE_HI = 0x3F80
SK_HIT_RADIUS = 0.75         # +0x80: its radius for hits on mobys and the world while fired
SK_HIT_HI, SK_HIT_LO16 = 0x3f40, 0x0
SK_REFUSE = 0x13           # entry flags that refuse a catch: squashed, popping, gone (E_SQUASH | E_POP | E_GONE)

ASM_SUCK = """
# sr_sk_base -> r3 the address of sr_sk_tramps (leaf; r0)
sr_sk_base:
    mflr 0
    bl skb_here
skb_here:
    mflr 3
    mtlr 0
    addi 3, 3, 16
    blr
sr_sk_tramps:
    b sr_sk_pull
    b sr_sk_swallow
    b sr_sk_fire
    b sr_sk_release
    b sr_sk_record
    b sr_sk_update

# sr_sk_opds (r31 STATE): the six OPDs (the game's r2 in each) and the interface (leaf; r0, r3..r7, r12)
sr_sk_opds:
    mflr 12
    bl sr_sk_base
    mtlr 12
    lis 4, {GAME_TOC_HA}
    addi 4, 4, {GAME_TOC_LO}
    addi 5, 31, {S_SUCK_OPD}
    addi 6, 31, {S_SUCK_VT}
    li 7, 6
    mtctr 7
sko_next:
    stw 3, 0(5)
    stw 4, 4(5)
    stw 5, 0(6)
    addi 3, 3, 4
    addi 5, 5, 8
    addi 6, 6, 4
    bdnz sko_next
    lis 4, {SUCK_DELETE_OPD_HA}     # +0x14: the game's delete (the sixth OPD is the update, not in it)
    addi 4, 4, {SUCK_DELETE_OPD_LO}
    stw 4, {S_SUCK_VT} + 0x14(31)
    blr

# sr_sk_slot (r3 moby) -> r3 its slot, or 0 (leaf; r4..r7, ctr)
sr_sk_slot:
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO} + {S_SUCK}
    lwz 6, 0x78(3)
    li 5, {SK_SLOTS}
    mtctr 5
sks_next:
    lwz 5, {SK_MOBY}(4)
    cmplw 5, 3
    bne sks_more
    lwz 7, {SK_VARS}(4)
    cmplw 7, 6
    beq sks_yes
sks_more:
    addi 4, 4, {SK_SIZE}
    bdnz sks_next
    li 3, 0
    blr
sks_yes:
    mr 3, 4
    blr

# sr_sk_small (r3 moby) -> r3 its registry entry when the cannon may take it now: R_SUCK_ON, alive, an
# enemy (model kind 5) and harmable (not a boss), smaller than R_SUCK, nothing going on with it, within
# reach of Ratchet; else 0
sr_sk_small:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 30, 0x70(1)
    std 29, 0x78(1)
    mr 29, 3
    lis 30, {TUNE_HA}
    addi 30, 30, {TUNE_LO}
    li 3, 0
    lwz 4, {R_SUCK_ON}(30)
    cmpwi 4, 0
    beq sksm_out
    lbz 4, 0x20(29)
    cmplwi 4, 0x80
    bge sksm_out
    lwz 4, 0x24(29)
    cmpwi 4, 0
    beq sksm_out
    lhz 4, 0x46(4)
    cmpwi 4, 5
    bne sksm_out
    lis 4, {HERO_HA}                # within reach (the catch's own limit is 15)
    addi 4, 4, {HERO_LO}
    lfs 1, 0x80(4)
    lfs 2, 0x10(29)
    fsubs 1, 1, 2
    lfs 2, 0x84(4)
    lfs 3, 0x14(29)
    fsubs 2, 2, 3
    fmuls 1, 1, 1
    fmadds 1, 2, 2, 1
    lis 4, {POOL_HA}
    addi 4, 4, {POOL_LO} + {P_SK_REACH2}
    lfs 2, 0(4)
    fcmpu 0, 1, 2
    li 3, 0
    bge sksm_out
    mr 3, 29
    bl sr_harmable
    cmpwi 3, 0
    beq sksm_out
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO} + {REG}
    lwz 6, 0x78(29)
    li 5, {REG_COUNT}
    mtctr 5
    li 3, 0
sksm_next:
    lwz 5, {E_MOBY}(4)
    cmplw 5, 29
    bne sksm_more
    lwz 7, {E_VARS}(4)
    cmplw 7, 6
    bne sksm_more
    lbz 7, {E_FLAGS}(4)
    andi. 7, 7, {SK_REFUSE}
    bne sksm_more
    lfs 1, {E_FACTOR}(4)
    lfs 2, {R_SUCK}(30)
    fcmpu 0, 1, 2
    bge sksm_more
    mr 3, 4
    b sksm_out
sksm_more:
    addi 4, 4, {E_SIZE}
    bdnz sksm_next
sksm_out:
    ld 30, 0x70(1)
    ld 29, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_sk_take (r3 moby): its update goes to sr_sk_update while the cannon holds it (leaf; r3..r7, r11, r12)
sr_sk_take:
    mflr 12
    mr 11, 3
    bl sr_sk_slot
    mtlr 12
    cmpwi 3, 0
    beqlr
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    addi 5, 4, {S_SUCK_OPD} + {SK_UPDATE_OPD}
    lwz 6, 0x74(11)
    cmplw 6, 5
    beqlr
    cmpwi 6, 0
    beqlr
    stw 6, {SK_SAVED}(3)
    stw 5, 0x74(11)
    lhz 6, 0x34(11)
    andi. 6, 6, 4
    stw 6, {SK_BITS}(3)
    lwz 6, {S_SUCK_TAKEN}(4)
    addi 6, 6, 1
    stw 6, {S_SUCK_TAKEN}(4)
    blr

# sr_sk_give (r3 slot): the moby's own update back, and its +0x34 bit 4 as it was (leaf; r4..r6)
sr_sk_give:
    lwz 4, {SK_SAVED}(3)
    cmpwi 4, 0
    beqlr
    lwz 5, {SK_MOBY}(3)
    stw 4, 0x74(5)
    li 4, 0
    stw 4, {SK_SAVED}(3)
    lhz 4, 0x34(5)
    li 6, -5
    and 4, 4, 6
    lwz 6, {SK_BITS}(3)
    or 4, 4, 6
    sth 4, 0x34(5)
    blr

# The interface's entries. Pull, swallow, fire: the game's routine (arguments as they came); when it
# holds the moby, the update is ours.
sr_sk_pull:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x78(1)
    std 30, 0x70(1)
    mr 31, 3
    bl {SUCK_PULL}
    b sk_held
sr_sk_swallow:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x78(1)
    std 30, 0x70(1)
    mr 31, 3
    bl {SUCK_SWALLOW}
    b sk_held
sr_sk_fire:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x78(1)
    std 30, 0x70(1)
    mr 31, 3
    bl {SUCK_FIRE}
sk_held:
    mr. 30, 3
    beq sk_out
    mr 3, 31
    bl sr_sk_take
sk_out:
    mr 3, 30
    ld 31, 0x78(1)
    ld 30, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# release: the game's routine, then out of the cannon's hands (phase 0, as its own enemies do) and
# the update back
sr_sk_release:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x78(1)
    std 30, 0x70(1)
    mr 31, 3
    bl {SUCK_RELEASE}
    mr 30, 3
    mr 3, 31
    bl sr_sk_slot
    cmpwi 3, 0
    beq sk_out
    li 4, 0
    sth 4, 0x68(3)
    bl sr_sk_give
    b sk_out

# record (r3 moby) -> its record: the slot it has while the cannon holds it or while it is small;
# a new slot when it is small and has none; else 0
sr_sk_record:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x78(1)
    std 30, 0x70(1)
    mr 31, 3
    bl sr_sk_slot
    mr. 30, 3
    beq skr_new
    lwz 4, {SK_SAVED}(30)
    cmpwi 4, 0
    bne skr_out
    mr 3, 31
    bl sr_sk_small
    cmpwi 3, 0
    bne skr_out
    li 30, 0
    b skr_out
skr_new:
    mr 3, 31
    bl sr_sk_small
    cmpwi 3, 0
    beq skr_out
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO} + {S_SUCK}
    li 5, {SK_SLOTS}
    mtctr 5
skr_free:
    lwz 5, {SK_MOBY}(4)
    cmpwi 5, 0
    beq skr_init
    addi 4, 4, {SK_SIZE}
    bdnz skr_free
    b skr_out                       # all taken: r30 = 0
skr_init:
    mr 30, 4
    li 5, 0
    li 6, {SK_WORDS}
    mtctr 6
    mr 6, 30
skr_zero:
    stw 5, 0(6)
    addi 6, 6, 4
    bdnz skr_zero
    lbz 5, 0x53(31)                 # its animation now in every row: the cannon plays none of the
    stb 5, {SK_ANIMS} + 0(30)       # ids its own enemies have (they may not exist in this model)
    stb 5, {SK_ANIMS} + 1(30)
    stb 5, {SK_ANIMS} + 2(30)
    stb 5, {SK_ANIMS} + 3(30)
    stb 5, {SK_ANIMS} + 4(30)
    stb 5, {SK_ANIMS} + 5(30)
    stb 5, {SK_ANIMS} + 6(30)
    stb 5, {SK_ANIMS} + 7(30)
    addi 5, 30, {SK_ANIMS}
    stw 5, 0x70(30)
    li 5, -1                        # no sounds of its model (+0x9c, +0x9e the impact)
    sth 5, 0x9c(30)
    sth 5, 0x9e(30)
    lis 5, {SK_HIT_HI}              # +0x80 its hit radius (0: it hits nothing, not even the floor [checked])
    ori 5, 5, {SK_HIT_LO16}
    stw 5, 0x80(30)
    lis 5, {ONE_HI}               # +0x78 1.0; +0x7c regrowth 0.1 a frame (the registry caps it)
    stw 5, 0x78(30)
    lis 5, {SK_REGROW_HI}
    ori 5, 5, {SK_REGROW_LO16}
    stw 5, 0x7c(30)
    lwz 5, 0x98(31)                 # the fire copies +0x88 to the moby's +0x98: its own
    stw 5, 0x88(30)
    stw 31, {SK_MOBY}(30)
    lwz 5, 0x78(31)
    stw 5, {SK_VARS}(30)
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 5, {S_SUCK_RECS}(4)
    addi 5, 5, 1
    stw 5, {S_SUCK_RECS}(4)
    stw 31, {S_SUCK_LAST}(4)
skr_out:
    mr 3, 30
    ld 31, 0x78(1)
    ld 30, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_sk_update (r3 moby): its update while the cannon holds it (the game's update loop calls it
# through the moby's +0x74)
sr_sk_update:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x78(1)
    std 30, 0x70(1)
    mr 31, 3
    bl sr_sk_slot
    mr. 30, 3
    beq sku_out
    lbz 4, 0x20(31)                 # dying: its own update at once (its death, its bolts)
    cmplwi 4, 0xfd
    bge sku_own
    mr 3, 31
    addi 4, 30, {SK_STRUCT}
    bl {SUCK_FLY}
    cmpwi 3, 0
    beq sku_out
    mr 3, 30                        # the cannon is done with it: its update back, the slot free (a
    bl sr_sk_give                   # record left at phase 8 would refuse a second catch)
    li 4, 0
    stw 4, {SK_MOBY}(3)
    b sku_out
sku_own:
    mr 3, 30
    lwz 30, {SK_SAVED}(3)
    bl sr_sk_give
    li 4, 0
    stw 4, {SK_MOBY}(3)
    cmpwi 30, 0
    beq sku_out
    mr 3, 31
    lwz 5, 0(30)
    std 2, 0x28(1)
    mtctr 5
    lwz 2, 4(30)
    bctrl
    ld 2, 0x28(1)
sku_out:
    ld 31, 0x78(1)
    ld 30, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_sk_tick (r31 STATE, r30 TUNE): once a frame at HUD_HOOK: the OPDs, and slots let go of when
# their moby is another one, dead and not ours, or out of the cannon's hands and no longer to be taken
sr_sk_tick:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    bl sr_sk_opds
    addi 29, 31, {S_SUCK}
    li 28, {SK_SLOTS}
skt_next:
    lwz 3, {SK_MOBY}(29)
    cmpwi 3, 0
    beq skt_more
    lwz 4, 0x78(3)
    lwz 5, {SK_VARS}(29)
    cmplw 4, 5
    bne skt_free
    addi 5, 31, {S_SUCK_OPD} + {SK_UPDATE_OPD}
    lwz 4, 0x74(3)
    cmplw 4, 5
    beq skt_ours
    li 4, 0                         # not ours (any more)
    stw 4, {SK_SAVED}(29)
    lbz 4, 0x20(3)
    cmplwi 4, 0x80
    bge skt_free
    bl sr_sk_small
    cmpwi 3, 0
    beq skt_free
    b skt_more
skt_ours:
    lbz 4, 0x20(3)                  # ours and dead (a shot that hit: 0xfd): the game updates no moby
    cmplwi 4, 0x80                  # at 0x80 or above, so its own update back here [checked]
    blt skt_alive
    mr 3, 29
    bl sr_sk_give
    b skt_free
skt_alive:
    lhz 4, 0x68(29)                 # fired: back to itself if the cannon has not finished in time
    extsh 4, 4                      # (a shot out of the game's update range is never finished)
    cmpwi 4, 5
    li 5, 0
    blt skt_timer
    lwz 5, {SK_TIMER}(29)
    addi 5, 5, 1
    cmpwi 5, {SK_FLY_FRAMES}
    blt skt_timer
    li 4, 0
    sth 4, 0x68(29)
    mr 3, 29
    bl sr_sk_give
    b skt_free
skt_timer:
    stw 5, {SK_TIMER}(29)
    b skt_more
skt_free:
    li 4, 0
    stw 4, {SK_MOBY}(29)
    stw 4, {SK_SAVED}(29)
skt_more:
    addi 29, 29, {SK_SIZE}
    addic. 28, 28, -1
    bne skt_next
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_sk_reset (r3 STATE): no slots (a level starts) (leaf; r4, r5, ctr)
sr_sk_reset:
    addi 4, 3, {S_SUCK}
    li 5, {SK_SLOTS}
    mtctr 5
    li 5, 0
skz_next:
    stw 5, {SK_MOBY}(4)
    stw 5, {SK_SAVED}(4)
    addi 4, 4, {SK_SIZE}
    bdnz skz_next
    blr
"""
