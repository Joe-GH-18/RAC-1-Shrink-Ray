"""The Shrink Ray's state block (STATE in game.py, zero at boot): offsets S_<name>.

Each phase adds its fields here; check() keeps them inside the block and apart. Live tools read
them through build/addresses.json, which build.py writes with these offsets.
"""
from .game import STATE, STATE_END

# Phase 0: the smoke run and the test input.
S_MAGIC = 0x00             # written each frame: 'SRAY' once the mod has run
S_FRAMES = 0x04            # frames the once-a-frame entry ran
S_HUD_FRAMES = 0x08        # frames the end-of-frame entry ran
S_TEST_HELD = 0x10         # test input: buttons held (PAD's bits; 0x10000 = left stick forward)
S_TEST_PRESS_N = 0x14      # test input: pad reads left that count them as newly pressed

# Phase 1: the held model (held.py) and the names (menu.py).
S_LEVELS = 0x20            # level loads seen (sr_level)
S_BLOCK = 0x24             # the mod's block in the main heap (0 until installed): texture entry, model
S_GFX = 0x28               # its pixels in the graphics heap
S_MODEL = 0x2C             # the installed model (in the block)
S_CARRIER = 0x30           # the carrier moby showing it, 0 for none
S_SPAWNS = 0x34            # carriers created (a count, for the tests)
S_PLACED = 0x38            # frames the carrier was placed
S_TEXT_AT = 0x3C           # the text table entry of the first name, as last pointed at ours
S_NAME_SCANS = 0x40        # scans of the text table

# Phase 2/3: firing, the target, the registry (weapon.py, target.py, scale.py, combat.py).
S_FIRE_FRAME = 0x44        # S_FRAMES when the Morph-o-Ray last fired (sr_aim)
S_FIRES = 0x48             # frames it fired (a count, for the tests)
S_MUZZLE = 0x50            # vec4: the muzzle when it last fired
S_RAY_TO = 0x60            # vec4: the line of sight ray's end
S_TARGET = 0x70            # the moby the beam holds this frame, 0 for none
S_TARGET_CLASS = 0x74      # u16: its class
S_PUSHED = 0x78            # the moby his collision ran into this frame (sr_pushed)
S_STOMPS = 0x7C            # stomps (a count)
S_ENTRIES = 0x80           # registry entries made (a count)
S_POPS_NOW = 0x84         # pops started this frame
S_POPS = 0x88             # pops (a count)
S_MODE = 0x8C              # 0 shrink, 1 grow
S_MODE_SHOW = 0x90         # 1: the new mode's message is to be shown
S_TOGGLES = 0x94           # mode changes (a count)
S_TOGGLE_WAS = 0x98        # the toggle button as held at the last pad read
S_LOOK = 0x9C              # the beam's look: 0 shrink, 1 grow, 2 overload (fx.py)
S_ICONS_DONE = 0xA0        # 1 once the icon is in this level's textures (menu.py)
S_TOGGLE_NOW = 0xA4        # the toggle button held at the last pad read (sr_toggle)
S_TOGGLE_FRAMES = 0xA8     # frames it has been held (sr_button)
S_SELF_ON = 0xAC           # 1: mini-Ratchet (hero.py)
S_SELF_FACTOR = 0xB0       # his size now (1.0 normal)
S_SELF_LEFT = 0xB4         # frames left of R_SELF_TIME
S_SELF_SHOWN = 0xB8        # 1 while his size was written last frame
S_HERO_PREV = 0xC0         # f32 x, y: his place before HERO_MAIN this frame
S_CAM_MOVED = 0xC8         # 1 while the camera's place is the mod's (hero.py sr_cam)
S_DMG_ACC = 0xCC           # f32: the shares of hits from shrunken enemies (combat.py sr_damage)
S_CAM_KEPT = 0xD0          # 3 x f32 (and one spare): the game's camera place
S_HITS_SOFT = 0xE0         # hits from shrunken enemies (a count)
S_SELF_GOAL = 0xE4         # f32: the size he is resized to (R_SELF or R_SELF_BIG, by the mode)
S_STEP_TIMER = 0xE8        # frames giant Ratchet has walked (the thuds)
S_HERO_PREV_Z = 0xEC       # f32: his height before HERO_MAIN this frame
S_GEAR_SHOWN = 0xF4        # 1 while his gear was resized last frame (hero.py sr_gear)
S_VZ_PREV = 0xF8           # f32: his vertical speed last frame (sr_self_jump)
S_JUMPS = 0xFC             # pushes scaled (a count)
S_SEEN_FILL = 0x724        # 1: spawn.py fills SEEN without reacting (a level was loaded)
S_SPAWNS_SCALED = 0x728    # new mobys given their maker's size (a count)
S_RING_MARK = 0x72C        # the damage ring's index after the last hero update
S_PROJ_NEXT = 0x730        # the next row of PROJ (spawn.py)
S_PROJ = 0x8C0             # combat.py PROJ: 8 rows of {moby, f32 factor}
S_GROUND_WAS = 0x734       # his frames on the ground, last frame (sr_self_jump)
S_GROUND_NOW = 0x738       # and this frame
S_SND_Q = 0x900            # 4 x u32: sounds asked for (definition + 1): resize, toggle, stomp, pop
S_SND_TEST = 0x910         # a sound to play once (tools/sound.py)
S_SND_BANK = 0x920         # our bank's handle (audio.py): 0 not loaded yet, -1 failed
S_HOLD_ENTRY = 0x924       # the registry entry the beam holds this frame (scale.py), 0 for none
S_HOLD_VOICE = 0x928       # the hold loop's voice, -1 for none
S_HOLD_MOBY = 0x92C        # the moby it follows
S_HOLD_DEF = 0x930         # the definition it plays
S_WARN_TIMER = 0x934       # frames to the next overload warning
S_BEAM_CALL = 0x938        # S_FRAMES when the beam's loop was last asked for
S_SND_PLAYS = 0x93C        # sounds asked for (a count, for tests)
S_SND_DEFS = 0x940         # our sound definitions (audio.py: SND_COUNT of 0x20)
S_FIT_MODEL = 0xB40        # the fitted Shrink Ray for the menu's previews (held.py), 0 before it is in
S_MORPH_MODEL = 0xB44      # the Morph-o-Ray's model, as a preview had it (held.py sr_preview_out)
S_SHOW_MODEL = 0xB48       # the Shrink Ray centred and bigger, for the gun alone (held.py)
S_SUCK_TRIES = 0xB4C       # (spare; was a test count of the old sr_suck_ray)
S_SUCK_LAST = 0xC10        # the last moby given a suck record (suck.py; tests)
S_SUCK_VT = 0xC20          # the mod's suck interface: 6 OPD pointers (suck.py)
S_SUCK_OPD = 0xC40         # its OPDs, and the stand-in update's (6 x 8 bytes)
S_SUCK_TAKEN = 0xC70       # updates taken over by the cannon (a count, for tests)
S_SUCK_RECS = 0xC74        # suck records made (a count, for tests)
S_SUCK = 0x1000            # suck.py's slots (SK_SLOTS of SK_SIZE)
S_PREVIEWS = 0xB50         # 4 rows of 0x30: a preview moby, its animation state +0x50..+0x6f, +0x7c (held.py)
S_ZMAX = 0x720             # f32: his highest point (tests: set it low, read it back)
S_GEAR = 0x740             # the gear table (hero.py GEAR: 24 rows of 0x10)
S_REG = 0x100              # the registry (scale.py REG: 32 entries of 0x30)
S_MINE = 0x1C00            # combat.py MINE: 16 rows of {moby, f32 his size}: shots he made while resized (spawn.py)
S_MINE_NEXT = 0x1C80       # the next row of MINE
S_OWN_HIT = 0x1C84         # 1 while the mod's own DEAL_DAMAGE runs (stomp, pop, blast, steps): not scaled
S_OUT_SCALED = 0x1C88      # his hits scaled by his size (a count, for tests)
S_BOSS_STOMP_AT = 0x1C8C   # S_FRAMES at the last stomp on a boss (combat.py sr_stomp)
S_BOSS_HITS = 0x1C90       # hits on a shrunken boss made stronger (a count, for tests)

MAGIC = 0x53524159         # 'SRAY'

SIZES = {name: 4 for name in ("S_MAGIC", "S_FRAMES", "S_HUD_FRAMES", "S_TEST_HELD", "S_TEST_PRESS_N",
                              "S_LEVELS", "S_BLOCK", "S_GFX", "S_MODEL", "S_CARRIER", "S_SPAWNS", "S_PLACED",
                              "S_TEXT_AT", "S_NAME_SCANS", "S_FIRE_FRAME", "S_FIRES", "S_TARGET", "S_PUSHED",
                              "S_STOMPS", "S_ENTRIES", "S_POPS_NOW", "S_POPS", "S_MODE", "S_MODE_SHOW", "S_TOGGLES", "S_TOGGLE_WAS", "S_LOOK", "S_ICONS_DONE", "S_TOGGLE_NOW",
                              "S_TOGGLE_FRAMES", "S_SELF_ON", "S_SELF_FACTOR", "S_SELF_LEFT", "S_SELF_SHOWN")}
SIZES["S_HERO_PREV"] = 8
S_RAY_A = 0x700            # vec4 scratch: a ray's start, a puff's place
S_RAY_B = 0x710            # vec4 scratch: a ray's end
SIZES.update(S_VZ_PREV=4, S_JUMPS=4, S_ZMAX=4, S_SEEN_FILL=4, S_SPAWNS_SCALED=4, S_RING_MARK=4, S_PROJ_NEXT=4, S_PROJ=0x40, S_GROUND_WAS=4, S_GROUND_NOW=4, S_SND_Q=16, S_SND_TEST=4)
SIZES.update(S_SND_BANK=4, S_HOLD_ENTRY=4, S_HOLD_VOICE=4, S_HOLD_MOBY=4, S_HOLD_DEF=4, S_WARN_TIMER=4, S_BEAM_CALL=4, S_SND_PLAYS=4, S_SND_DEFS=16 * 0x20, S_FIT_MODEL=4, S_MORPH_MODEL=4, S_PREVIEWS=4 * 0x30, S_SHOW_MODEL=4, S_SUCK_TRIES=4, S_SUCK_LAST=4)
SIZES.update(S_SUCK_VT=0x18, S_SUCK_OPD=0x30, S_SUCK_TAKEN=4, S_SUCK_RECS=4, S_SUCK=12 * 0x100)
SIZES.update(S_HERO_PREV_Z=4, S_GEAR_SHOWN=4, S_GEAR=24 * 0x10)
SIZES.update(S_SELF_GOAL=4, S_STEP_TIMER=4, S_RAY_A=16, S_RAY_B=16)
SIZES.update(S_CAM_MOVED=4, S_DMG_ACC=4, S_CAM_KEPT=16, S_HITS_SOFT=4)
SIZES.update(S_MINE=16 * 8, S_MINE_NEXT=4, S_OWN_HIT=4, S_OUT_SCALED=4, S_BOSS_STOMP_AT=4, S_BOSS_HITS=4)
SIZES.update(S_MUZZLE=16, S_RAY_TO=16, S_TARGET_CLASS=2, S_REG=32 * 0x30)


def state_fields():
    """name -> offset, for the assembly templates and addresses.json."""
    return {name: value for name, value in globals().items() if name.startswith("S_") and isinstance(value, int)}


def check():
    taken = []
    for name, offset in state_fields().items():
        size = SIZES[name]
        if offset % min(size, 16) or STATE + offset + size > STATE_END:
            raise ValueError(f"{name} at +{offset:#x} is misaligned or outside the state block")
        for other, start, end in taken:
            if start < offset + size and offset < end:
                raise ValueError(f"{name} overlaps {other}")
        taken.append((name, offset, offset + size))


check()
