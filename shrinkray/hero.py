"""Mini-Ratchet (plan Phase 7, story 3.4) and the toggle button's timing.

The toggle button (weapon.py R_TOGGLE, R2): sr_toggle only notes it after each pad read
(S_TOGGLE_NOW) and hides it from the game; sr_button, once a frame, decides: held R_HOLD_FRAMES
frames switches mini-Ratchet (S_SELF_ON), a shorter press flips the polarity on its release.

Giant Ratchet (the user's wish, 2026-11-15: "make him able to grow and have like hitboxes where he
walks if he is maximum size"): the long hold in grow mode takes him to R_SELF_BIG (S_SELF_GOAL is the
mode's size when he is switched); at R_STEP_FROM and above, walking on the ground, everything that can
be hurt within R_STEP_REACH x his size of his feet takes R_STEP_DAMAGE (sr_giant_steps), and the
camera thuds every R_STEP_FRAMES frames. The camera goes back and up for him (behind the game's ray:
a wall in between, and it stays the game's), a longer step is taken only if the ray finds no wall
along it. Puffs about him while his size changes (sr_self_fx; the user: "add particle effects if
ratchet shrinks").
His jump (the user: "his jump size must be proportional to the height"): scaling his rise per frame
does not work (tried 2026-11-15: RC1 takes his vertical speed from the movement he made, so the jump
died at once); instead every push upwards (his vertical speed +0xe8 rising by more than
R_JUMP_IMPULSE in a frame: a jump, a double jump, a spring) is scaled by the square root of
1 + R_JUMP_K x (factor - 1) (R_JUMP_MIN..R_JUMP_MAX), so the jump's height follows that; gravity and
his fall are the game's (sr_self_jump).
His gear shrinks and grows with him (sr_gear; the user: "clank and the wrench they should also shrink").
Mini-Ratchet: S_SELF_FACTOR eases (R_SELF_RATE a frame) towards R_SELF (0.25) while on, back to 1
while off; at HUD_HOOK (sr_self_apply) his moby's scale +0x2c = HERO_SCALE x factor (the game never
writes it back, NOTES.md S8), and the Shrink Ray in his hand shrinks with him (held.py multiplies the
carrier's size and offset by the factor). Off again by the button, R_SELF_TIME frames (0: never),
a scene (SCENE_FLAG), another hero (Clank, Giant Clank: hero +0x20a4 not 0), his death (state
DYING) and every level load (sr_level). He cannot stomp while small (combat.py).
His speed (the user's wish, 2026-11-15, as for the enemies): his level step through the hero update is
scaled by 1 + R_SELF_SPEED_K x (factor - 1) (sr_self_speed; 0.25 -> 0.5 with the default): his place
before HERO_MAIN is kept in S_HERO_PREV by sr_frame. In the air as well, so jumps reach less far.
The camera (the user's wish, 2026-11-15: "the camera should also zoom in"): at HUD_HOOK, after the
game's camera update, sr_cam moves its place (CAMERA_STATE +0x140) along its own view axis (+0x350)
toward the point of that axis nearest his head at full size (R_CAM_HEAD over his feet), to
1 + R_CAM_K x (factor - 1) of the distance, and lowers it by R_CAM_DROP x (1 - factor); the view's
direction stays the game's. The game's place is kept (S_CAM_KEPT) and put back before the next
frame's hero and camera update (sr_cam_restore from sr_frame), so the game's camera never starts
from ours (Boxbreaker's co-op camera does the same). Closer to him, so no wall comes between.
His collision stays full size by default (the plan's safe side: every gap that can be crossed still
can); with R_SELF_SPHERE the sphere 0x84978 sets every frame (hero +0x228 top, +0x22c centre,
+0x230 radius; Ratchet 0.8, 0.7, 0.45) is scaled with him right behind that call (SPHERE_HOOK).
"""

HERO_SCALE = 0.1458333283662796    # his moby's scale as the game has it
HERO_TYPE = 0x20A4                 # hero +: byte, 0 Ratchet, 1 Clank, 2 Giant Clank [Boxbreaker trace.py]
DYING = 0x77                       # hero state while he dies [Boxbreaker NOTES]
SPHERE_SET = 0x84978               # sets his collision sphere's numbers per hero type, every frame
SPHERE_HOOK = 0x8BA28              # bl SPHERE_SET in HERO_MAIN
HERO_ON_GROUND = 0x300             # hero +: u32 frames on the ground, 0 in the air [Boxbreaker]
HERO_SPEED = 0x194                 # hero +: f32 ground speed, units a frame [notes]
HERO_GROUND_MOBY = 0x2FC           # hero +: the moby he stands on, 0 for none [Boxbreaker trace.py]
# His gear (Boxbreaker's co-op mod, RIDE_ATTACHED): two mobys at the start of each of seven slot entries
# of 0x50 bytes from hero +0x1090 (the hand: wrench or weapon, the back: Clank, the head, the feet...),
# and the pack parts +0x1180, +0x1184, +0x118c.
GEAR_OFFSETS = tuple(o for i in range(7) for o in (0x1090 + 0x50 * i, 0x1094 + 0x50 * i)) + (0x1180, 0x1184, 0x118C)
GEAR_OFFSET_COUNT = len(GEAR_OFFSETS)
GEAR, GEAR_ROWS, GEAR_ROW = 0x740, 24, 0x10     # in the state block: {moby, u16 class, -, f32 its scale}

ASM_HERO = """
# sr_button (r31 STATE): once a frame, the toggle button: held long, mini-Ratchet; a tap, the polarity
sr_button:
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lwz 3, {S_TOGGLE_NOW}(31)
    lwz 4, {S_TOGGLE_FRAMES}(31)
    cmpwi 3, 0
    beq sbu_up
    addi 4, 4, 1
    stw 4, {S_TOGGLE_FRAMES}(31)
    lwz 6, {R_HOLD_FRAMES}(5)
    cmpw 4, 6
    bnelr
    lwz 3, {S_SELF_ON}(31)          # held long: resized (to the mode's size) or back
    xori 3, 3, 1
    stw 3, {S_SELF_ON}(31)
    lwz 7, {R_SND_SELF}(5)          # its sound (audio.py): r7 getting smaller, r8 bigger
    lwz 8, {R_SND_SELF_BIG}(5)
    lwz 6, {S_MODE}(31)
    cmpwi 3, 0
    bne sbu_on
    lfs 1, {S_SELF_GOAL}(31)        # back from mini-Ratchet: bigger; from the giant: smaller
    lfs 2, {R_ONE}(5)
    fcmpu 0, 1, 2
    bge sbu_sound
    mr 7, 8
    b sbu_sound
sbu_on:
    cmpwi 6, 0
    beq sbu_sound
    mr 7, 8
sbu_sound:
    stw 7, {S_SND_Q}(31)
    lwz 4, {R_SELF}(5)
    cmpwi 6, 0
    beq sbu_goal
    lwz 4, {R_SELF_BIG}(5)
sbu_goal:
    stw 4, {S_SELF_GOAL}(31)
    lwz 3, {R_SELF_TIME}(5)
    stw 3, {S_SELF_LEFT}(31)
    blr
sbu_up:
    li 6, 0
    stw 6, {S_TOGGLE_FRAMES}(31)
    cmpwi 4, 0                      # released after a tap: the polarity
    beqlr
    lwz 6, {R_HOLD_FRAMES}(5)
    cmpw 4, 6
    bgelr
    lwz 3, {S_MODE}(31)
    xori 3, 3, 1
    stw 3, {S_MODE}(31)
    li 3, 1
    stw 3, {S_MODE_SHOW}(31)
    lwz 3, {R_SND_TOGGLE}(5)
    stw 3, {S_SND_Q} + 4(31)
    lwz 3, {S_TOGGLES}(31)
    addi 3, 3, 1
    stw 3, {S_TOGGLES}(31)
    blr

# sr_self (r31 STATE): once a frame, mini-Ratchet's factor; the resets
sr_self:
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lwz 3, {S_SELF_ON}(31)
    cmpwi 3, 0
    beq ssf_ease
    lbz 4, {HERO_TYPE}(6)           # off: another hero, a scene, his death, the time is up
    cmpwi 4, 0
    bne ssf_off
    lis 4, {SCENE_FLAG_HA}
    lwz 4, {SCENE_FLAG_LO}(4)
    cmpwi 4, 0
    bne ssf_off
    lwz 4, 0x2084(6)
    cmpwi 4, {DYING}
    beq ssf_off
    lwz 4, {S_SELF_LEFT}(31)
    cmpwi 4, 0
    beq ssf_ease                    # (0: until the button)
    addi 4, 4, -1
    stw 4, {S_SELF_LEFT}(31)
    cmpwi 4, 0
    bne ssf_ease
ssf_off:
    li 3, 0
    stw 3, {S_SELF_ON}(31)
ssf_ease:
    lfs 1, {S_SELF_FACTOR}(31)      # factor += (goal - factor) x R_SELF_RATE
    lfs 2, {R_ONE}(5)
    cmpwi 3, 0
    beq ssf_goal
    lfs 2, {S_SELF_GOAL}(31)
ssf_goal:
    fsubs 2, 2, 1
    lfs 3, {R_SELF_RATE}(5)
    fmadds 1, 2, 3, 1
    lfs 2, {R_SELF_SNAP}(5)         # back at 1 (within R_SELF_SNAP): exactly 1
    lfs 3, {R_ONE}(5)
    fsubs 4, 3, 1
    fabs 4, 4
    fcmpu 0, 4, 2
    bge ssf_store
    cmpwi 3, 0
    bne ssf_store
    fmr 1, 3
ssf_store:
    stfs 1, {S_SELF_FACTOR}(31)
    blr

# sr_self_apply (r31 STATE): at HUD_HOOK, his moby's size (only while he is not at 1, or just got there)
sr_self_apply:
    lfs 1, {S_SELF_FACTOR}(31)
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 2, {R_ZERO}(5)              # (not set up yet: nothing)
    fcmpu 0, 1, 2
    blelr
    lfs 2, {R_ONE}(5)
    fcmpu 0, 1, 2
    bne ssa_set
    lwz 3, {S_SELF_SHOWN}(31)       # at 1: once more, then left to the game
    cmpwi 3, 0
    beqlr
    li 3, 0
    stw 3, {S_SELF_SHOWN}(31)
    b ssa_write
ssa_set:
    li 3, 1
    stw 3, {S_SELF_SHOWN}(31)
ssa_write:
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lbz 4, {HERO_TYPE}(6)
    cmpwi 4, 0
    bnelr
    lwz 6, 0x2080(6)
    cmpwi 6, 0
    beqlr
    lfs 2, {R_HERO_SCALE}(5)
    fmuls 1, 1, 2
    stfs 1, 0x2c(6)
    blr

# sr_self_speed (r31 STATE): behind HERO_MAIN: his level step, scaled with his size: 1 + R_SELF_SPEED_K
# x (factor - 1) within R_SPEED_MIN..R_SPEED_MAX; a longer step only when the game's ray finds no wall
# along it (his own collision checked the game's step, not ours)
sr_self_speed:
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 1, {S_SELF_FACTOR}(31)
    lfs 2, {R_ONE}(5)
    fcmpu 0, 1, 2
    beqlr
    lfs 3, {R_ZERO}(5)
    fcmpu 0, 1, 3
    blelr
    lwz 3, {R_SPEED_ON}(5)
    cmpwi 3, 0
    beqlr
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lbz 3, {HERO_TYPE}(6)
    cmpwi 3, 0
    bnelr
    lis 3, {SCENE_FLAG_HA}
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bnelr
    lwz 3, 0x2084(6)                # only where he moves by himself (R_SELF_STATES: idle, walk, skid,
    cmplwi 3, 31                    # jumps; not swings, rails, knockback; the review)
    bgtlr
    lwz 4, {R_SELF_STATES}(5)
    srw 4, 4, 3
    andi. 4, 4, 1
    beqlr
    lwz 3, {HERO_GROUND_MOBY}(6)    # and not riding a moby (a platform, the train)
    cmpwi 3, 0
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 30, 0x70(1)
    mr 30, 5
    fsubs 1, 1, 2                   # f0 = 1 + K x (factor - 1), within MIN..MAX
    lfs 4, {R_SELF_SPEED_K}(30)
    fmadds 0, 1, 4, 2
    lfs 4, {R_SPEED_MIN}(30)
    fcmpu 0, 0, 4
    bge sss_min
    fmr 0, 4
sss_min:
    lfs 4, {R_SPEED_MAX}(30)
    fcmpu 0, 0, 4
    ble sss_max
    fmr 0, 4
sss_max:
    lfs 1, 0x80(6)                  # his step: f3, f5
    lfs 2, {S_HERO_PREV}(31)
    fsubs 3, 1, 2
    lfs 1, 0x84(6)
    lfs 4, {S_HERO_PREV} + 4(31)
    fsubs 5, 1, 4
    fmuls 7, 3, 3                   # a teleport (a respawn): as it is
    fmadds 7, 5, 5, 7
    lfs 8, {R_SPEED_JUMP}(30)
    fmuls 8, 8, 8
    fcmpu 0, 7, 8
    bgt sss_out
    fmadds 1, 3, 0, 2               # the new place, kept in S_RAY_B
    fmadds 4, 5, 0, 4
    stfs 1, {S_RAY_B}(31)
    stfs 4, {S_RAY_B} + 4(31)
    lfs 9, 0x88(6)                  # his height: the game's (his jump: sr_self_jump)
    lfs 2, {R_STEP_UP}(30)
    fadds 1, 9, 2
    stfs 1, {S_RAY_B} + 8(31)
    lfs 1, 0x88(6)
    fadds 1, 1, 2
    stfs 1, {S_RAY_A} + 8(31)
    lfs 1, {R_ONE}(30)
    stfs 1, {S_RAY_B} + 12(31)
    stfs 1, {S_RAY_A} + 12(31)
    fcmpu 0, 0, 1
    ble sss_set                     # a longer step: the ray first
    lwz 3, 0x80(6)                  # from where the game put him
    stw 3, {S_RAY_A}(31)
    lwz 3, 0x84(6)
    stw 3, {S_RAY_A} + 4(31)
    addi 3, 31, {S_RAY_A}
    addi 4, 31, {S_RAY_B}
    lwz 5, {R_RAY_FLAGS}(30)
    lwz 6, 0x2080(6)
    li 7, 0
    bl {RAY}
    cmpwi 3, 0
    bne sss_out
sss_set:
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lwz 3, {S_RAY_B}(31)
    stw 3, 0x80(6)
    lwz 4, {S_RAY_B} + 4(31)
    stw 4, 0x84(6)
    lwz 6, 0x2080(6)
    cmpwi 6, 0
    beq sss_out
    stw 3, 0x10(6)
    stw 4, 0x14(6)
sss_out:
    ld 30, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_self_jump (r31 STATE): behind HERO_MAIN: a push upwards scaled with his size (leaf)
sr_self_jump:
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lfs 4, 0x88(6)                  # (for the tests: his highest point since tools set S_ZMAX)
    lfs 5, {S_ZMAX}(31)
    fcmpu 0, 4, 5
    ble sjm_top
    stfs 4, {S_ZMAX}(31)
sjm_top:
    lfs 4, 0xe8(6)                  # f4 his vertical speed now, f5 last frame's
    lfs 5, {S_VZ_PREV}(31)
    stfs 4, {S_VZ_PREV}(31)
    lwz 3, {S_GROUND_NOW}(31)       # on the ground last frame? (kept for the next)
    stw 3, {S_GROUND_WAS}(31)
    lwz 3, {HERO_ON_GROUND}(6)
    stw 3, {S_GROUND_NOW}(31)
    lfs 1, {S_SELF_FACTOR}(31)
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 2, {R_ONE}(5)
    fcmpu 0, 1, 2
    beqlr
    lfs 3, {R_ZERO}(5)
    fcmpu 0, 1, 3
    blelr
    lbz 3, {HERO_TYPE}(6)
    cmpwi 3, 0
    bnelr
    lis 3, {SCENE_FLAG_HA}
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bnelr
    fsubs 6, 4, 5                   # a push: risen by more than R_JUMP_IMPULSE, rising now,
    lfs 7, {R_JUMP_IMPULSE}(5)      # from the ground or in a jump state (not a landing, a glide)
    fcmpu 0, 6, 7
    blelr
    lfs 7, {R_ZERO}(5)
    fcmpu 0, 4, 7
    blelr
    lwz 3, {S_GROUND_WAS}(31)
    cmpwi 3, 0
    bne sjm_push
    lwz 3, 0x2084(6)
    cmplwi 3, 31
    bgtlr
    lwz 7, {R_JUMP_STATES}(5)
    srw 7, 7, 3
    andi. 7, 7, 1
    beqlr
sjm_push:
    fsubs 1, 1, 2                   # sqrt(1 + K x (factor - 1)), within MIN..MAX first
    lfs 7, {R_JUMP_K}(5)
    fmadds 1, 1, 7, 2
    lfs 7, {R_JUMP_MIN}(5)
    fcmpu 0, 1, 7
    bge sjm_min
    fmr 1, 7
sjm_min:
    lfs 7, {R_JUMP_MAX}(5)
    fcmpu 0, 1, 7
    ble sjm_max
    fmr 1, 7
sjm_max:
    fsqrts 1, 1
    fmadds 4, 6, 1, 5               # last frame's + the push x that
    stfs 4, 0xe8(6)
    stfs 4, {S_VZ_PREV}(31)
    lwz 3, {S_JUMPS}(31)
    addi 3, 3, 1
    stw 3, {S_JUMPS}(31)
    blr

# sr_cam_restore: the game's camera place back (from sr_frame before HERO_MAIN, and from sr_cam);
# r0, r11, r12 only, r3..r10 untouched
sr_cam_restore:
    lis 11, {STATE_HA}
    addi 11, 11, {STATE_LO}
    lwz 0, {S_CAM_MOVED}(11)
    cmpwi 0, 0
    beqlr
    lis 12, {CAMERA_STATE_HA}
    addi 12, 12, {CAMERA_STATE_LO}
    lwz 0, {S_CAM_KEPT}(11)
    stw 0, 0x140(12)
    lwz 0, {S_CAM_KEPT} + 4(11)
    stw 0, 0x144(12)
    lwz 0, {S_CAM_KEPT} + 8(11)
    stw 0, 0x148(12)
    li 0, 0
    stw 0, {S_CAM_MOVED}(11)
    blr

# sr_cam (r31 STATE): at HUD_HOOK, the camera nearer mini-Ratchet, further from giant Ratchet
sr_cam:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 30, 0x70(1)
    bl sr_cam_restore               # (a HUD hook again without a camera update between: a pause)
    lis 30, {TUNE_HA}
    addi 30, 30, {TUNE_LO}
    lwz 3, {R_CAM_ON}(30)
    cmpwi 3, 0
    beq scm_out
    lfs 1, {S_SELF_FACTOR}(31)
    lfs 2, {R_ONE}(30)
    fcmpu 0, 1, 2
    beq scm_out
    lfs 3, {R_ZERO}(30)
    fcmpu 0, 1, 3
    ble scm_out
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lbz 3, {HERO_TYPE}(6)
    cmpwi 3, 0
    bne scm_out
    lis 3, {SCENE_FLAG_HA}
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bne scm_out
    lis 7, {CAMERA_STATE_HA}
    addi 7, 7, {CAMERA_STATE_LO}
    lfs 3, 0x80(6)                  # f3..f5 = his head (R_CAM_HEAD x factor over his feet) - the camera
    lfs 0, 0x140(7)
    fsubs 3, 3, 0
    lfs 4, 0x84(6)
    lfs 0, 0x144(7)
    fsubs 4, 4, 0
    lfs 0, {R_CAM_HEAD}(30)
    fmuls 0, 0, 1
    lfs 5, 0x88(6)
    fadds 5, 5, 0
    stfs 5, {S_RAY_A} + 8(31)       # (his head, for the ray)
    lfs 0, 0x148(7)
    fsubs 5, 5, 0
    lfs 6, 0x350(7)                 # t = that along the view axis
    fmuls 0, 3, 6
    lfs 6, 0x354(7)
    fmadds 0, 4, 6, 0
    lfs 6, 0x358(7)
    fmadds 0, 5, 6, 0
    fsubs 6, 1, 2                   # move = t x (1 - zoom), zoom = 1 + K x (factor - 1)
    lfs 8, {R_CAM_K}(30)
    fmuls 6, 6, 8
    fneg 6, 6
    fmuls 0, 0, 6
""" + "".join(f"""    lfs 6, {0x350 + c:#x}(7)
    lfs 8, {0x140 + c:#x}(7)
    fmadds 8, 6, 0, 8
    stfs 8, {{S_RAY_B}} + {c}(31)
""" for c in (0, 4, 8)) + """    fsubs 6, 2, 1                   # and lower (raise for a giant): R_CAM_DROP x (1 - factor)
    lfs 8, {R_CAM_DROP}(30)
    fmuls 6, 6, 8
    lfs 8, {S_RAY_B} + 8(31)
    fsubs 8, 8, 6
    lfs 6, 0x88(6)                  # never below his feet + R_CAM_FLOOR (the review)
    lfs 7, {R_CAM_FLOOR}(30)
    fadds 6, 6, 7
    fcmpu 0, 8, 6
    bge scm_floor
    fmr 8, 6
scm_floor:
    stfs 8, {S_RAY_B} + 8(31)
    fcmpu 0, 1, 2
    blt scm_set                     # nearer him: no ray
    lfs 3, 0x80(6)                  # further: the ray from his head to the new place
    stfs 3, {S_RAY_A}(31)
    lfs 3, 0x84(6)
    stfs 3, {S_RAY_A} + 4(31)
    stfs 2, {S_RAY_A} + 12(31)
    stfs 2, {S_RAY_B} + 12(31)
    addi 3, 31, {S_RAY_A}
    addi 4, 31, {S_RAY_B}
    lwz 5, {R_RAY_FLAGS}(30)
    lwz 6, 0x2080(6)
    li 7, 0
    bl {RAY}
    cmpwi 3, 0
    bne scm_out
scm_set:
    lis 7, {CAMERA_STATE_HA}
    addi 7, 7, {CAMERA_STATE_LO}
""" + "".join(f"""    lwz 3, {0x140 + c:#x}(7)
    stw 3, {{S_CAM_KEPT}} + {c}(31)
    lwz 3, {{S_RAY_B}} + {c}(31)
    stw 3, {0x140 + c:#x}(7)
""" for c in (0, 4, 8)) + """    li 3, 1
    stw 3, {S_CAM_MOVED}(31)
scm_out:
    ld 30, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_self_fx (r31 STATE): at HUD_HOOK, puffs about him while his size changes (violet smaller, orange bigger)
sr_self_fx:
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 1, {S_SELF_FACTOR}(31)
    lfs 2, {R_ONE}(5)
    lwz 3, {S_SELF_ON}(31)
    cmpwi 3, 0
    beq sef_goal
    lfs 2, {S_SELF_GOAL}(31)
sef_goal:
    fsubs 3, 2, 1                   # f3 = goal - factor: changing?
    fabs 4, 3
    lfs 6, {R_SELF_FX_FROM}(5)
    fcmpu 0, 4, 6
    blelr
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lbz 4, {HERO_TYPE}(6)
    cmpwi 4, 0
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 30, 0x80(1)
    std 29, 0x88(1)
    std 28, 0x90(1)
    mr 30, 5
    li 28, 0                        # the colour: violet (shrinking), orange (growing)
    lfs 4, {R_ZERO}(30)
    fcmpu 0, 3, 4
    blt sef_colour
    li 28, 4
sef_colour:
    addi 28, 28, {T_PUFF_COLORS}
    lwzx 28, 30, 28
    lfs 4, 0x80(6)                  # at his middle (R_SELF_FX_UP x his size over his feet)
    stfs 4, {S_RAY_A}(31)
    lfs 4, 0x84(6)
    stfs 4, {S_RAY_A} + 4(31)
    lfs 4, {R_SELF_FX_UP}(30)
    fmuls 4, 4, 1
    lfs 5, 0x88(6)
    fadds 4, 4, 5
    stfs 4, {S_RAY_A} + 8(31)
    stfs 2, {S_RAY_A} + 12(31)
    lwz 29, {R_SELF_FX_COUNT}(30)
sef_next:
    cmpwi 29, 0
    ble sef_out
    addi 3, 31, {S_RAY_A}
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
    lfs 2, {R_SELF_FX_SCATTER}(30)
    bl {PUFF}
    addi 29, 29, -1
    b sef_next
sef_out:
    ld 30, 0x80(1)
    ld 29, 0x88(1)
    ld 28, 0x90(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_giant_steps (r31 STATE): once a frame: giant Ratchet at full size, walking on the ground, hurts
# what is under his feet (R_HARM_KINDS within R_STEP_REACH x his size), and the camera thuds every
# R_STEP_FRAMES frames
sr_giant_steps:
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 1, {S_SELF_FACTOR}(31)
    lfs 2, {R_STEP_FROM}(5)
    fcmpu 0, 1, 2
    bltlr
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lbz 3, {HERO_TYPE}(6)
    cmpwi 3, 0
    bnelr
    lwz 3, {HERO_ON_GROUND}(6)
    cmpwi 3, 0
    beqlr
    lfs 3, {HERO_SPEED}(6)
    fabs 3, 3
    lfs 2, {R_STEP_SPEED}(5)
    fcmpu 0, 3, 2
    bltlr
    lis 3, {SCENE_FLAG_HA}
    lwz 3, {SCENE_FLAG_LO}(3)
    cmpwi 3, 0
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0xa0(1)
    std 30, 0x70(1)
    std 29, 0x78(1)
    std 28, 0x80(1)
    std 27, 0x88(1)
    stfd 31, 0x90(1)
    mr 30, 5
    lfs 31, {R_STEP_REACH}(30)      # f31 his reach, squared
    fmuls 31, 31, 1
    fmuls 31, 31, 31
    lwz 3, {S_STEP_TIMER}(31)       # the thud
    addi 3, 3, 1
    stw 3, {S_STEP_TIMER}(31)
    lwz 4, {R_STEP_FRAMES}(30)
    divw 5, 3, 4
    mullw 5, 5, 4
    cmpw 5, 3
    bne sgs_scan
    lis 4, {CAMERA_STATE_HA}
    addi 4, 4, {CAMERA_STATE_LO}
    lfs 2, {R_STEP_SHAKE}(30)
    stfs 2, 0x160(4)
    li 5, 8
    stw 5, 0x168(4)
sgs_scan:
    lis 3, {HERO_HA}
    addi 3, 3, {HERO_LO}
    mr 27, 3
    lis 3, {MOBY_ARRAY_HA}
    addi 3, 3, {MOBY_ARRAY_LO}
    lwz 29, 0(3)
    lwz 28, 4(3)
sgs_next:
    cmplw 29, 28
    bge sgs_out
    lbz 3, 0x20(29)
    cmplwi 3, 0x80
    bge sgs_more
    lwz 3, 0x2080(27)
    cmplw 3, 29
    beq sgs_more
    lfs 1, 0x80(27)                 # level distance squared, and its height near his feet
    lfs 2, 0x10(29)
    fsubs 1, 1, 2
    fmuls 3, 1, 1
    lfs 1, 0x84(27)
    lfs 2, 0x14(29)
    fsubs 1, 1, 2
    fmadds 3, 1, 1, 3
    fcmpu 0, 3, 31
    bge sgs_more
    lfs 1, 0x18(29)
    lfs 2, 0x88(27)
    fsubs 1, 1, 2
    fabs 1, 1
    lfs 2, {R_STEP_HIGH}(30)
    fcmpu 0, 1, 2
    bgt sgs_more
    mr 3, 29
    bl sr_harmable
    cmpwi 3, 0
    beq sgs_more
    mr 3, 29                        # the game's damage, from him, downwards
    lwz 4, 0x2080(27)
    lis 5, {WRENCH_HI}
    li 6, 0
    lfs 1, {R_STEP_DAMAGE}(30)
    addi 7, 29, 0x10
    addi 8, 30, {R_DOWN}
    li 0, 1                         # (not scaled by his size: sr_out)
    stw 0, {S_OWN_HIT}(31)
    bl {DEAL_DAMAGE}
    li 0, 0
    stw 0, {S_OWN_HIT}(31)
sgs_more:
    addi 29, 29, 0x100
    b sgs_next
sgs_out:
    ld 30, 0x70(1)
    ld 29, 0x78(1)
    ld 28, 0x80(1)
    ld 27, 0x88(1)
    lfd 31, 0x90(1)
    addi 1, 1, 0xa0
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_gear (r31 STATE): at HUD_HOOK, his gear (the wrench or weapon in hand, Clank on his back, head
# and foot items: GEAR_OFFSETS of the hero struct) resized with him: each one's own scale is kept in
# GEAR (moby, class, scale) and it is drawn at that x his factor; back at 1, once more at its own
sr_gear:
    lfs 1, {S_SELF_FACTOR}(31)
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lfs 2, {R_ZERO}(5)
    fcmpu 0, 1, 2
    blelr
    lfs 2, {R_ONE}(5)
    fcmpu 0, 1, 2
    bne sgr_on
    lwz 3, {S_GEAR_SHOWN}(31)       # at 1: once more (their own sizes), then the table is let go
    cmpwi 3, 0
    beqlr
    li 3, 0
    stw 3, {S_GEAR_SHOWN}(31)
    b sgr_go
sgr_on:
    li 3, 1
    stw 3, {S_GEAR_SHOWN}(31)
sgr_go:
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lis 7, {POOL_HA}
    addi 7, 7, {POOL_LO} + {P_GEAR_OFFSETS}
    li 8, {GEAR_OFFSET_COUNT}
sgr_next:
    lhz 9, 0(7)
    lwzx 9, 6, 9                    # r9 the moby
    cmpwi 9, 0
    beq sgr_more
    lbz 10, 0x20(9)
    cmplwi 10, 0x80
    bge sgr_more
    lwz 10, 0x2080(6)
    cmplw 10, 9
    beq sgr_more
    lhz 10, 0xa6(9)                 # (the Morph-o-Ray: hidden, the carrier is resized by held.py)
    cmplwi 10, {HOST_CLASS}
    beq sgr_more
    addi 11, 31, {GEAR}             # its row (moby and class): found, or a free one made
    li 12, {GEAR_ROWS}
    mtctr 12
    li 4, 0
sgr_find:
    lwz 12, 0(11)
    cmplw 12, 9
    bne sgr_other
    lhz 12, 4(11)
    cmplw 12, 10
    beq sgr_found
    b sgr_new_here
sgr_other:
    cmpwi 12, 0
    bne sgr_row
    cmpwi 4, 0
    bne sgr_row
    mr 4, 11
sgr_row:
    addi 11, 11, {GEAR_ROW}
    bdnz sgr_find
    mr. 11, 4
    beq sgr_more                    # (full)
sgr_new_here:
    stw 9, 0(11)
    sth 10, 4(11)
    lwz 12, 0x2c(9)
    stw 12, 8(11)
sgr_found:
    lfs 3, 8(11)
    fmuls 3, 3, 1
    stfs 3, 0x2c(9)
sgr_more:
    addi 7, 7, 2
    addic. 8, 8, -1
    bne sgr_next
    lfs 2, {R_ONE}(5)               # back at 1: the table let go; else the rows no gear slot holds
    fcmpu 0, 1, 2
    addi 11, 31, {GEAR}
    li 12, {GEAR_ROWS}
sgr_clear:
    beq sgr_free
    lwz 9, 0(11)
    cmpwi 9, 0
    beq sgr_kept
    lis 7, {POOL_HA}
    addi 7, 7, {POOL_LO} + {P_GEAR_OFFSETS}
    li 8, {GEAR_OFFSET_COUNT}
sgr_slot:
    lhz 10, 0(7)
    lwzx 10, 6, 10
    cmplw 10, 9
    beq sgr_kept
    addi 7, 7, 2
    addic. 8, 8, -1
    bne sgr_slot
sgr_free:
    li 4, 0
    stw 4, 0(11)
sgr_kept:
    addi 11, 11, {GEAR_ROW}
    addic. 12, 12, -1
    beqlr
    fcmpu 0, 1, 2
    b sgr_clear

# sr_sphere: replaces bl SPHERE_SET in HERO_MAIN: his sphere as the game sets it, then, with
# R_SELF_SPHERE, scaled with him
sr_sphere:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    bl {SPHERE_SET}
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lwz 3, {R_SELF_SPHERE}(5)
    cmpwi 3, 0
    beq ssp_out
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lbz 3, {HERO_TYPE}(6)
    cmpwi 3, 0
    bne ssp_out
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lfs 1, {S_SELF_FACTOR}(3)
""" + "".join(f"""    lfs 2, {off:#x}(6)
    fmuls 2, 2, 1
    stfs 2, {off:#x}(6)
""" for off in (0x228, 0x22C, 0x230)) + """ssp_out:
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
