"""The Shrink Ray for Ratchet & Clank 1 HD (NPEA00385): Size Matters' Shrink Ray in the
Morph-o-Ray's place. See IMPLEMENTATION_PLAN.md for what each phase adds.

What build.py takes from this package:
    NAME, TITLE, ABOUT
    parts(args)   assembly templates, in order. Fields in braces: the integer constants of this
                  package (game.py, layout.py) by name, NAME_HA / NAME_LO for an address's halves,
                  P_<name> for the offsets of pool() constants from {POOL_HA}/{POOL_LO}
    hooks(args)   the game instructions replaced by calls of the routines (game.Hook)
    pool(args)    constants: name -> float, tuple of floats, or bytes
    data(args)    embedded data: (segment of game.SEGMENTS, name, function of its address -> bytes)
    words(args, addr)  game data changed in place: address -> (bytes there, new bytes)

    fields(args, addr)  template fields worked out from the data's addresses

Phase 0: the once-a-frame entry, the end-of-frame entry and the test input (frame.py).
Phase 1: the Shrink Ray's model in his hand on a carrier moby (held.py), its names (menu.py).
"""
import functools
import os

from .game import *  # noqa: F401,F403
from .game import FRAME_HOOKS, HERO_MAIN, HUD_HOOK, HUD_HOOK_WORD, PAD_READ, PAD_READ_SITES, Hook
from .layout import *  # noqa: F401,F403
from .held import *  # noqa: F401,F403
from .menu import *  # noqa: F401,F403
from .weapon import *  # noqa: F401,F403
from .target import *  # noqa: F401,F403
from .scale import *  # noqa: F401,F403
from .combat import *  # noqa: F401,F403
from .fx import *  # noqa: F401,F403
from .hero import *  # noqa: F401,F403
from .spawn import *  # noqa: F401,F403
from .audio import *  # noqa: F401,F403
from .suck import *  # noqa: F401,F403
from . import suck, audio, spawn, hero, fx, combat, frame, held, menu, scale, target, weapon

NAME = "shrinkray"
TITLE = "Shrink Ray"
ABOUT = ("Size Matters' Shrink Ray in the Morph-o-Ray's place: shrink enemies and stomp them, "
         "overload them until they pop, or reverse the beam and make them giants.")


def parts(args):
    return [frame.ASM_FRAME, frame.ASM_HUD, frame.ASM_PAD, held.ASM_HELD, menu.ASM_NAMES,
            weapon.ASM_WEAPON, weapon.ASM_MODE, target.ASM_TARGET, scale.ASM_SCALE, combat.ASM_COMBAT, fx.ASM_FX, fx.ASM_PUFFS, fx.ASM_BURST, fx.ASM_TIP, audio.ASM_AUDIO, menu.ASM_ICONS, combat.ASM_OUT, scale.ASM_BOSS_SCALE, hero.ASM_HERO, spawn.ASM_SPAWN, suck.ASM_SUCK]


def hooks(args):
    return [*(Hook(site, "sr_frame", HERO_MAIN) for site in FRAME_HOOKS),
            Hook(HUD_HOOK, "sr_hud", HUD_HOOK_WORD),
            *(Hook(site, "sr_pad", PAD_READ) for site in PAD_READ_SITES),
            Hook(LOADER_FIXUP_HOOK, "sr_fixup", MODEL_FIXUP),
            Hook(AIM_HOOK, "sr_aim", AIM),
            Hook(SPHERE_HOOK, "sr_sphere", SPHERE_SET),
            Hook(LOSE_HEALTH, "sr_damage", LOSE_HEALTH_WORD, jump=True),
            Hook(scale.BOSS_SCALE_STORE, "sr_boss_scale", scale.BOSS_SCALE_WORD, jump=True),
            *(Hook(site, f"sr_out_{k}", word, jump=True) for k, (site, word, _e) in zip("ab", OUT_SITES)),
            *(Hook(site, "sr_tint_a", BEAM_DRAW) for site in BEAM_DRAW_SITES),
            *(Hook(site, "sr_tint_b", BEAM_STRAND) for site in BEAM_STRAND_SITES),
            Hook(audio.BEAM_SOUND_HOOK, "sr_beam_sound", audio.PLAY_MODEL_SOUND),
            Hook(PLAY_SOUND_DEF, "sr_pitch_def", audio.PLAY_SOUND_DEF_WORD, jump=True),
            *(Hook(site, f"sr_preview_{k}", word, jump=True) for k, (site, word) in zip("ab", held.PREVIEW_UPDATES)),
            *(Hook(site, f"sr_page_{k}", word, jump=True) for k, (site, word) in zip("cd", held.PAGE_UPDATES))]


def options(ap):
    ap.add_argument("--sr-min-scale", type=float, default=0.2, help="the smallest a shrunken target gets (default 0.2)")
    ap.add_argument("--sr-shrink-rate", type=float, default=0.035,
                    help="the part of the way to the smallest size a target shrinks each frame of the beam (default 0.035)")
    ap.add_argument("--sr-stomp-below", type=float, default=0.35, help="smaller than this, running into it squashes it (default 0.35)")
    ap.add_argument("--sr-max-scale", type=float, default=3.0, help="the biggest a grown target gets (default 3.0, up to 4.0)")
    ap.add_argument("--sr-toggle", choices=sorted(weapon.BUTTONS), default="r2",
                    help="the button that flips shrink and grow while the Shrink Ray is in hand (default r2)")
    ap.add_argument("--sr-suck-below", type=float, default=0.4, help="the Suck Cannon takes an enemy shrunk below this (default 0.4)")
    ap.add_argument("--sr-no-suck", action="store_true", help="the Suck Cannon leaves shrunken enemies alone")
    ap.add_argument("--sr-self-scale", type=float, default=0.25, help="mini-Ratchet's size (default 0.25)")
    ap.add_argument("--sr-self-big", type=float, default=2.5, help="giant Ratchet's size (default 2.5)")
    ap.add_argument("--sr-size-damage-k", type=float, default=0.5,
                    help="Ratchet's hits do 1 + K x (his size - 1) times the damage (default 0.5: 1.75 giant at 2.5, 0.625 mini at 0.25; 0 leaves it)")
    ap.add_argument("--sr-tip-at", default=",".join(f"{v:g}" for v in fx.TIP_POINT),
                    help="where the mode sparks come out, in the gun's own units X,Y,Z (x side, y grip down, z barrel; tools/tip.py moves it live)")
    ap.add_argument("--sr-tip-dir", default=",".join(f"{v:g}" for v in fx.TIP_DIR),
                    help="the bolt's direction TURN,TILT in degrees in the gun's frame (0,0: along its z; tools/tip.py turns it live)")
    ap.add_argument("--sr-tip-every", type=int, default=fx.TIP_EVERY,
                    help=f"a mode spark every N frames (default {fx.TIP_EVERY}; more is fewer; 0: none)")
    ap.add_argument("--sr-giant-full-damage", action="store_true",
                    help="giant Ratchet takes full damage (default: hits count as from enemies his size smaller, 0.4 at 2.5)")
    ap.add_argument("--sr-jump-k", type=float, default=1.0,
                    help="his jump rises 1 + K x (size - 1) as high (default 1: proportional; 0: the game's)")
    ap.add_argument("--sr-self-time", type=float, default=0, help="seconds until mini-Ratchet ends by itself (default 0: until toggled)")
    ap.add_argument("--sr-self-collision", action="store_true", help="mini-Ratchet's collision shrinks with him (default: full size)")
    ap.add_argument("--sr-speed-k", type=float, default=0.6,
                    help="enemies move 1 + K x (size - 1) as fast, within 0.3..1.5 (default 0.6; 0 keeps their speed)")
    ap.add_argument("--sr-self-speed-k", type=float, default=2 / 3,
                    help="mini-Ratchet moves 1 + K x (size - 1) as fast (default 0.67: half speed at 0.25)")
    ap.add_argument("--sr-no-speed", action="store_true", help="sizes leave speeds alone")
    ap.add_argument("--sr-camera-k", type=float, default=0.7,
                    help="mini-Ratchet's camera comes to 1 + K x (size - 1) of its distance (default 0.7; 0 leaves it)")
    ap.add_argument("--sr-damage-k", type=float, default=1.0,
                    help="a shrunken enemy's hit counts 1 + K x (size - 1) (default 1: a fifth at 0.2; 0 leaves damage alone)")
    ap.add_argument("--sr-look", choices=("original", "coils", "switch"), default="original",
                    help="the gun's look: Size Matters' own (default), with glowing coils in the mode's colour, or coils and a polarity switch")
    ap.add_argument("--sr-giant-damage-k", type=float, default=0.5,
                    help="a grown enemy's hit costs 1 + K x (size - 1) times the points (default 0.5: 2 at 3x; 0 leaves damage alone)")
    ap.add_argument("--sr-no-npcs", action="store_true", help="the beam leaves NPCs alone (model kind 14)")
    ap.add_argument("--sr-no-vendor", action="store_true", help="the beam leaves the vendor alone (model kind 15)")
    ap.add_argument("--sr-kinds", default="", help="the model kinds (model +0x46) the beam may take, e.g. 5,9,14 (overrides the others)")
    ap.add_argument("--sr-no-spawn-scale", action="store_true", help="shots and debris keep their own size")
    ap.add_argument("--sr-regrow-after", type=float, default=0, help="seconds untouched until a target regrows (default 0: never)")
    ap.add_argument("--sr-npc-regrow-after", type=float, default=0, help="seconds untouched until an NPC, the vendor or a boss regrows (default 0: never; the user, 2026-11-17)")
    ap.add_argument("--sr-safe-classes", default=",".join(f"{c:x}" for c in weapon.BOSSES),
                    help="up to 8 moby classes (hex, comma) that are only resized, never hurt (default: the bosses)")
    ap.add_argument("--sr-boss-min", type=float, default=0.2, help="the smallest a boss gets (default 0.2)")
    ap.add_argument("--sr-boss-stomp-damage", type=float, default=10.0,
                    help="a stomp on a shrunken boss does this much damage, once a second (default 10; Drek has 500; 0: no stomp)")
    ap.add_argument("--sr-boss-take-k", type=float, default=1.5,
                    help="a shrunken boss takes 1 + K x (1 - size) times the damage (default 1.5: 2.2x at 0.2; 0 leaves it)")
    ap.add_argument("--sr-boss-hit-k", type=float, default=1.125,
                    help="a shrunken boss's hits count as from size 1 + K x (size - 1) (default 1.125: 0.1 at 0.2; 1: as any enemy)")
    ap.add_argument("--sr-boss-max", type=float, default=1.5, help="the biggest a boss gets (default 1.5)")
    ap.add_argument("--sr-grow-through-walls", action="store_true", help="growing targets ignore walls and ceilings")
    ap.add_argument("--sr-no-crates", action="store_true", help="the beam leaves crates alone")
    ap.add_argument("--sr-give", action="store_true",
                    help="unlock the Morph-o-Ray (the Shrink Ray) at every level load, for testing with any save")


def tune(args):
    """The tune block: held.py's fit, then weapon.py's rules from the options."""
    rules = dict(R_MIN=args.sr_min_scale, R_RATE=args.sr_shrink_rate, R_STOMP=args.sr_stomp_below,
                 R_KINDS=(sum(1 << int(k) for k in args.sr_kinds.split(",")) if args.sr_kinds else
                         weapon.KIND_ENEMY | (0 if args.sr_no_crates else weapon.KIND_CRATE) | (0 if args.sr_no_npcs else weapon.KIND_NPC)
                         | (0 if args.sr_no_vendor else weapon.KIND_VENDOR)),
                 R_GIVE=1 if args.sr_give else 0, R_MAX=min(args.sr_max_scale, 4.0),
                 R_TOGGLE=weapon.BUTTONS[args.sr_toggle], R_SUCK=args.sr_suck_below,
                 R_SUCK_ON=0 if args.sr_no_suck else 1, R_SPAWN_ON=0 if args.sr_no_spawn_scale else 1,
                 R_SAFE_CLASSES=tuple(([int(c, 16) for c in args.sr_safe_classes.split(',') if c] + [0] * 8)[:8]),
                 R_BOSS_MIN=args.sr_boss_min, R_GIANT_DMG_K=args.sr_giant_damage_k, R_LOOK=("original", "coils", "switch").index(args.sr_look), R_BOSS_MAX=args.sr_boss_max, R_GROW_WALLS=0 if args.sr_grow_through_walls else 1,
                 R_REGROW_AFTER=int(args.sr_regrow_after * 60), R_REGROW_NPC=int(args.sr_npc_regrow_after * 60), R_SELF=args.sr_self_scale, R_SELF_BIG=args.sr_self_big, R_GIANT_ARMOR=0 if args.sr_giant_full_damage else 1, R_OUT_DMG_K=args.sr_size_damage_k, R_BOSS_STOMP_DAMAGE=args.sr_boss_stomp_damage, R_BOSS_TAKE_K=args.sr_boss_take_k, R_BOSS_DMG_K=args.sr_boss_hit_k,
                 R_SELF_TIME=int(args.sr_self_time * 60), R_SPEED_K=args.sr_speed_k,
                 R_SELF_SPEED_K=args.sr_self_speed_k, R_JUMP_K=args.sr_jump_k, R_CAM_K=args.sr_camera_k, R_DMG_K=args.sr_damage_k, R_SPEED_ON=0 if args.sr_no_speed else 1, R_SELF_SPHERE=1 if args.sr_self_collision else 0)
    fit = held.tune_data()
    out = fit + bytes(weapon.RULES_AT - len(fit)) + weapon.rules_data(rules)
    assert len(out) <= fx.T_COLORS
    return out + bytes(fx.T_COLORS - len(out)) + fx.colors_data(tuple(float(v) for v in args.sr_tip_at.split(',')), args.sr_tip_every, tuple(float(v) for v in args.sr_tip_dir.split(',')))


def data(args):
    from .extract import Extract
    return [("ro", "sr_assets", lambda vaddr: held.assets_data(vaddr)[0]),
            ("ro", "sr_names", menu.names_data),
            ("rw2", "sr_tune", lambda vaddr: tune(args)),
            ("rw2", "sr_bank", lambda vaddr: [Extract("shrinkray_sounds", *audio.bank_names())]),
            ("ro", "sr_icons", lambda vaddr: [Extract("shrinkray_icons")])]


def fields(args, addr):
    out = dict(held.assets_data(addr["sr_assets"])[1])
    out.update(SR_ENTRY_HA=ha(out["SR_ENTRY"]), SR_ENTRY_LO=lo(out["SR_ENTRY"]),
               SR_MODEL_HA=ha(out["SR_MODEL"]), SR_MODEL_LO=lo(out["SR_MODEL"]),
               SR_PIXELS_HA=ha(out["SR_PIXELS"]), SR_PIXELS_LO=lo(out["SR_PIXELS"]),
               SR_GOLD_PIXELS_HA=ha(out["SR_GOLD_PIXELS"]), SR_GOLD_PIXELS_LO=lo(out["SR_GOLD_PIXELS"]),
               SR_FIT_HA=ha(out["SR_FIT"]), SR_FIT_LO=lo(out["SR_FIT"]),
               SR_SHOW_HA=ha(out["SR_SHOW"]), SR_SHOW_LO=lo(out["SR_SHOW"]),
               SR_COILS_HA=ha(out["SR_COILS"]), SR_COILS_LO=lo(out["SR_COILS"]),
               SR_COIL_PIXELS_HA=ha(out["SR_COIL_PIXELS"]), SR_COIL_PIXELS_LO=lo(out["SR_COIL_PIXELS"]))
    for k, (site, word) in zip("AB", held.PREVIEW_UPDATES):
        out[f"PREVIEW_WORD_{k}"] = word
    for k, (site, word) in zip("CD", held.PAGE_UPDATES):
        out[f"PAGE_WORD_{k}"] = word
    out.update(pair("TUNE", addr["sr_tune"]))
    out.update(pair("SR_BANK", addr["sr_bank"]))
    out["SND_DEFS_INIT"] = audio.defs_init(sound_loops())
    out.update(pair("SR_ICONS", addr["sr_icons"]))
    out.update(pair("NAMES", addr["sr_names"]))
    out.update(pair("MODE_TEXTS", menu.mode_texts_at(addr["sr_names"])))
    return out


def sound_loops():
    """Which of audio.SOUNDS loop, from their records on the player's ISO."""
    import smdata
    return smdata.sound_loops(_iso(), *audio.bank_names())


def _iso():
    import os as _os
    import smdata
    from ppu import _local
    return smdata.SmIso(_os.environ.get("SM_ISO") or _local("sm_iso.path", ""))


def pool(args):
    import struct
    ways = (1, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 0, 0, -1, 0, 0) + (0, 0, 1, 0) * 4     # scale.py sr_room
    return {"ONE": 1.0, "SK_REACH2": 16.0 ** 2, "ROOM_WAYS": tuple(float(w) for w in ways), "GEAR_OFFSETS": struct.pack(f">{len(hero.GEAR_OFFSETS)}H", *hero.GEAR_OFFSETS) + b"\0\0"}
