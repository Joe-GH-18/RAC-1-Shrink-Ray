"""The Shrink Ray's sounds (plan Phase 2 step 4, S7): Size Matters' own, from the player's ISO.

Size Matters' sounds are SCREAM banks like RC1 HD's (tools/smdata.py, "sounds"): smdata.rc1_bank
writes the picked ones (SOUNDS, by their .gdesound names) into a version 5 bank of our own, embedded
writable and 16-aligned (sr_snd_bank) and loaded once with the game's BANK_LOAD_FROM_MEM (it
relocates the bank in place, so never twice; the handle lives across levels). Its sound k is played
through a definition of ours (S_SND_DEFS, 0x20 each, laid out as Ratchet's: +4 range 64.0, +0xc
volume, +0x10/+0x14 pitch range, +0x18 0x0102 for a loop / 0x0002, +0x1a the sound, +0x1c the
bank's handle) with PLAY_SOUND_DEF; a voice that follows a moby gets it at voice +0x88, as the game's
PLAY_MODEL_SOUND does.

A sound is named in the rules by a value: 0 none, 1..0xff Ratchet's sound definition + 1 (his
model's, the level's bank), 0x100 + k our bank's sound k. Events:
  R_SND_FIRE   once when the beam starts         R_SND_BEAM  the beam's loop (0: the Morph-o-Ray's own)
  R_SND_HOLD   a loop at the held target; its pitch follows the target's size (R_PITCH_K)
  R_SND_WARN   the overload warning, again and again faster as it rises (R_WARN_SLOW..R_WARN_FAST
               frames apart), higher (R_WARN_PITCH), with yellow sparks at the target (R_WARN_SPARKS)
  R_SND_TOGGLE shrink/grow flipped               R_SND_STOMP, R_SND_POP
  R_SND_SELF / R_SND_SELF_BIG  Ratchet getting smaller / bigger
The beam's loop: the Morph-o-Ray's update starts its loop at BEAM_SOUND_HOOK (bl PLAY_MODEL_SOUND, its
model's sound 0 with flag 4, the voice kept at 0x10a10ac) whenever that voice is not its own any
more (0x15cc7c: voice +0x88 its moby, state 1 or 2), and stops it when the firing ends; sr_beam_sound
plays ours there instead (and the start sound when it was not asked for in the two frames before),
so the game keeps starting and stopping it.
Voices: 0x70 bytes from VOICES; +0x74 state (0 free, 7 queued, 1/2 playing), +0x78 definition,
+0x84 pitch (the sound update hands it to the library every frame: writing it bends a playing
sound), +0x88 the moby followed. STOP_VOICE (0x15cdb0) stops one.
"""
import struct

BANK_LOAD_FROM_MEM = 0x60AE8C      # (r3 bank image, 16-aligned, writable) -> handle, 0 on failure [Boxbreaker]
STOP_VOICE = 0x15CDB0              # (r3 voice)
BEAM_SOUND_HOOK = 0x2C7D24         # bl PLAY_MODEL_SOUND in the Morph-o-Ray's update (0x2c7328)
PLAY_MODEL_SOUND = 0x15D12C
OURS = 0x100                       # a rule's value from here on: our bank's sound (value - OURS)
# Sizes heard (story 2.1: "shrunken enemies receive an increased audio pitch on their voicelines and
# sound effects"): every sound that follows a moby starts in PLAY_SOUND_DEF (r5 the moby); a jump hook
# at its entry (sr_pitch_def) runs it, then a moby of the registry (or Ratchet, by S_SELF_FACTOR) gets
# R_SND_PITCH_K x (1 - f) added to its voice's pitch, K x (1 / f - 1) when grown.
PLAY_SOUND_DEF_WORD = 0xF821FF61   # its first instruction (stdu r1, -0xa0(r1))
PLAY_SOUND_DEF_BACK = 0x15CE1C

# Our bank, in this order: (event, .gdesound name, volume (Ratchet's are 1126..2048))
SOUNDS = (
    ("fire", "Otto-OTTOCHASE_RAYTRIGGER_WAV", 1600),
    ("beam", "Otto-OTTOBOSS_RAYLOOP", 1300),
    ("hold", "Polarizer-POL_BEAM", 1100),
    ("toggle", "global-HUDToggleBlip", 1800),
    ("warn", "global-BOMBCRATE_WARNING", 1500),
    ("stomp", "global-SPLAT", 2048),
    ("pop", "global-GENERALELECTRIC_01", 1800),
    ("self", "ratchet-GRINDRAIL_SHRINK", 1700),
    ("self_big", "global-WEAPON_EXPAND", 1900),
)
SND = {event: OURS + k for k, (event, _n, _v) in enumerate(SOUNDS)}
SND_COUNT = len(SOUNDS)
DEF_SIZE = 0x20


def bank_names():
    return [name for _e, name, _v in SOUNDS]


def defs_init(loops):
    """sr_snd_defs' body: our definitions filled in (r31 STATE, r3 the bank's handle); loops (one
    flag per sound) from the sounds' records on the ISO."""
    from .layout import S_SND_DEFS
    lines = ["    lis 4, 0x4280                   # range 64.0", "    li 0, 0"]
    for k, ((_event, _name, volume), loop) in enumerate(zip(SOUNDS, loops)):
        at = S_SND_DEFS + DEF_SIZE * k
        lines += [f"    stw 0, {at}(31)", f"    stw 4, {at + 4}(31)", f"    stw 0, {at + 8}(31)",
                  f"    li 5, {volume}", f"    stw 5, {at + 0xc}(31)", f"    stw 0, {at + 0x10}(31)",
                  f"    stw 0, {at + 0x14}(31)",
                  f"    lis 5, {0x0102 if loop else 0x0002}", f"    ori 5, 5, {k}",
                  f"    stw 5, {at + 0x18}(31)", f"    stw 3, {at + 0x1c}(31)"]
    return "\n".join(lines)


ASM_AUDIO = """
# sr_sound_play (r3 a sound value, r4 the moby it plays at or 0, r5 flags: 4 a loop) -> r3 its voice or -1
sr_sound_play:
    cmpwi 3, 0
    ble snp_none
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    mr 31, 4
    lis 6, {STATE_HA}
    addi 6, 6, {STATE_LO}
    lwz 7, {S_SND_PLAYS}(6)
    addi 7, 7, 1
    stw 7, {S_SND_PLAYS}(6)
    cmplwi 3, {OURS}
    blt snp_ratchet
    addi 3, 3, -{OURS}
    cmplwi 3, {SND_COUNT}
    bge snp_fail
    lwz 7, {S_SND_BANK}(6)
    cmpwi 7, 0
    ble snp_fail
    slwi 3, 3, 5
    addi 3, 3, {S_SND_DEFS}
    add 3, 6, 3
    b snp_play
snp_ratchet:
    lis 6, {HERO_HA}
    addi 6, 6, {HERO_LO}
    lwz 6, 0x2080(6)
    cmpwi 6, 0
    beq snp_fail
    lwz 6, 0x24(6)
    cmpwi 6, 0
    beq snp_fail
    addi 3, 3, -1
    lbz 7, 0xd(6)
    cmpw 3, 7
    bge snp_fail
    lwz 7, 0x28(6)
    cmpwi 7, 0
    beq snp_fail
    slwi 3, 3, 5
    add 3, 3, 7
snp_play:
    mr 4, 5
    mr 5, 31
    li 6, 0
    li 7, 0x400
    bl {PLAY_SOUND_DEF}
    cmpwi 3, 0
    blt snp_out
    cmpwi 31, 0
    beq snp_out
    mulli 4, 3, 0x70
    lis 5, {VOICES_HA}
    addi 5, 5, {VOICES_LO}
    add 4, 4, 5
    stw 31, 0x88(4)
    b snp_out
snp_fail:
    li 3, -1
snp_out:
    ld 31, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
snp_none:
    li 3, -1
    blr

# sr_pitch_def: jumped to from PLAY_SOUND_DEF's entry (r3..r7 its arguments) -> r3 its voice
sr_pitch_def:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    mr 31, 5
    bl spd_orig
    mr 30, 3
    cmpwi 30, 0
    blt spd_out
    cmpwi 31, 0
    beq spd_out
    lis 4, {TUNE_HA}
    addi 4, 4, {TUNE_LO}
    lfs 2, {R_ONE}(4)
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    lis 6, {HERO_HA}                # Ratchet: his own size
    addi 6, 6, {HERO_LO}
    lwz 6, 0x2080(6)
    cmplw 6, 31
    bne spd_reg
    lwz 6, {S_SELF_FACTOR}(5)
    cmpwi 6, 0
    beq spd_out
    lfs 1, {S_SELF_FACTOR}(5)
    b spd_have
spd_reg:
    addi 6, 5, {REG}
    li 7, {REG_COUNT}
    mtctr 7
spd_find:
    lwz 7, {E_MOBY}(6)
    cmplw 7, 31
    beq spd_found
    addi 6, 6, {E_SIZE}
    bdnz spd_find
    b spd_out
spd_found:
    lbz 7, {E_FLAGS}(6)
    andi. 7, 7, {E_GONE}
    bne spd_out
    lfs 1, {E_FACTOR}(6)
spd_have:                           # f1 its size: K x (1 - f), K x (1 / f - 1) grown
    fcmpu 0, 1, 2
    beq spd_out
    fsubs 3, 2, 1
    ble spd_k
    fdivs 3, 2, 1
    fsubs 3, 3, 2
spd_k:
    lfs 4, {R_SND_PITCH_K}(4)
    fmuls 3, 3, 4
    fctiwz 3, 3
    stfd 3, 0x60(1)
    lwz 7, 0x64(1)
    mulli 6, 30, 0x70
    lis 8, {VOICES_HA}
    addi 8, 8, {VOICES_LO}
    add 6, 6, 8
    lwz 8, 0x84(6)
    add 8, 8, 7
    stw 8, 0x84(6)
spd_out:
    mr 3, 30
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
spd_orig:
    .long {PLAY_SOUND_DEF_WORD}
    b {PLAY_SOUND_DEF_BACK}

# sr_voice (r3 a voice, r4 the moby it should follow, r5 the definition it should play) -> r3 the
# voice's record if it still plays that for that moby, else 0 (leaf)
sr_voice:
    cmpwi 3, 0
    blt svo_no
    cmpwi 3, 0x1e
    bge svo_no
    mulli 3, 3, 0x70
    lis 6, {VOICES_HA}
    addi 6, 6, {VOICES_LO}
    add 3, 3, 6
    lbz 6, 0x74(3)
    cmpwi 6, 0
    beq svo_no
    lwz 6, 0x88(3)
    cmplw 6, 4
    bne svo_no
    lwz 6, 0x78(3)
    cmplw 6, 5
    bne svo_no
    blr
svo_no:
    li 3, 0
    blr

# sr_beam_sound: replaces bl PLAY_MODEL_SOUND at BEAM_SOUND_HOOK (r3 0, r4 4, r5 the Morph-o-Ray's
# moby): the start sound, then the beam's loop -> r3 its voice (the update keeps and stops it)
sr_beam_sound:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    mr 31, 5
    lis 30, {TUNE_HA}
    addi 30, 30, {TUNE_LO}
    lis 6, {STATE_HA}
    addi 6, 6, {STATE_LO}
    lwz 7, {S_FRAMES}(6)
    lwz 8, {S_BEAM_CALL}(6)
    stw 7, {S_BEAM_CALL}(6)
    subf 8, 8, 7
    cmplwi 8, 2                     # asked again within two frames: the beam goes on, no start sound
    ble sbs_loop
    lwz 3, {R_SND_FIRE}(30)
    mr 4, 31
    li 5, 0
    bl sr_sound_play
sbs_loop:
    lwz 3, {R_SND_BEAM}(30)
    cmpwi 3, 0
    bne sbs_ours
    li 4, 4                         # 0: the Morph-o-Ray's own
    mr 5, 31
    bl {PLAY_MODEL_SOUND}
    b sbs_out
sbs_ours:
    mr 4, 31
    li 5, 4
    bl sr_sound_play
sbs_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_snd_bank (r31 STATE): once, our bank loaded and our definitions filled
sr_snd_bank:
    lwz 3, {S_SND_BANK}(31)
    cmpwi 3, 0
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    li 3, -1                        # (tried: never again, whatever comes of it)
    stw 3, {S_SND_BANK}(31)
    lis 3, {SR_BANK_HA}
    addi 3, 3, {SR_BANK_LO}
    bl {BANK_LOAD_FROM_MEM}
    cmpwi 3, 0
    beq ssb_out
    stw 3, {S_SND_BANK}(31)
{SND_DEFS_INIT}
ssb_out:
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_sounds (r31 STATE): once a frame, the bank in, then the one-shots asked for (S_SND_Q: resize,
# toggle, stomp, pop; S_SND_TEST), at Ratchet
sr_sounds:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    bl sr_snd_bank
""" + "".join(f"""    lwz 3, {{S_SND_Q}} + {4 * k}(31)
    cmpwi 3, 0
    beq ssn_{k}
    li 4, 0
    stw 4, {{S_SND_Q}} + {4 * k}(31)
    lis 4, {{HERO_HA}}
    addi 4, 4, {{HERO_LO}}
    lwz 4, 0x2080(4)
    cmpwi 4, 0
    beq ssn_{k}
    li 5, 0
    bl sr_sound_play
ssn_{k}:
""" for k in range(5)) + """    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_audio (r31 STATE, r30 TUNE; at HUD_HOOK behind sr_scale): the loop at the held target, its pitch by
# its size; the overload's warning and sparks
sr_audio:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    stfd 31, 0x80(1)
    lwz 29, {S_HOLD_ENTRY}(31)      # r29 the held entry (0: none), r28 its moby
    li 28, 0
    cmpwi 29, 0
    beq sau_moby
    lwz 28, {E_MOBY}(29)
sau_moby:
    lwz 3, {S_HOLD_VOICE}(31)       # the hold loop still ours?
    lwz 4, {S_HOLD_MOBY}(31)
    lwz 5, {S_HOLD_DEF}(31)
    bl sr_voice
    mr 6, 3
    cmpwi 28, 0                     # nothing held, or another one: off
    beq sau_stop
    lwz 4, {S_HOLD_MOBY}(31)
    cmplw 4, 28
    beq sau_keep
sau_stop:
    cmpwi 6, 0
    beq sau_none
    lwz 3, {S_HOLD_VOICE}(31)
    bl {STOP_VOICE}
sau_none:
    li 6, 0
    li 3, -1
    stw 3, {S_HOLD_VOICE}(31)
    stw 3, {S_HOLD_MOBY}(31)
    cmpwi 28, 0
    beq sau_warn
sau_keep:
    cmpwi 6, 0
    bne sau_pitch
    lwz 3, {R_SND_HOLD}(30)         # start it at the target
    mr 4, 28
    li 5, 4
    bl sr_sound_play
    stw 3, {S_HOLD_VOICE}(31)
    stw 28, {S_HOLD_MOBY}(31)
    cmpwi 3, 0
    blt sau_warn
    mulli 6, 3, 0x70
    lis 7, {VOICES_HA}
    addi 7, 7, {VOICES_LO}
    add 6, 6, 7
    lwz 7, 0x78(6)
    stw 7, {S_HOLD_DEF}(31)
sau_pitch:                          # r6 its voice: pitch K x (1 - f) shrunk, K x (1 / f - 1) grown
    lfs 1, {E_FACTOR}(29)
    lfs 2, {R_ONE}(30)
    fsubs 3, 2, 1
    fcmpu 0, 1, 2
    ble sau_k
    fdivs 3, 2, 1
    fsubs 3, 3, 2
sau_k:
    lfs 4, {R_PITCH_K}(30)
    fmuls 3, 3, 4
    lfs 4, {E_INSTAB}(29)           # and up with the overload
    lfs 5, {R_WARN_PITCH}(30)
    fmadds 3, 4, 5, 3
    fctiwz 3, 3
    stfd 3, 0x88(1)
    lwz 7, 0x8c(1)
    stw 7, 0x84(6)
sau_warn:
    cmpwi 29, 0
    beq sau_calm
    lfs 31, {E_INSTAB}(29)
    lfs 2, {R_ZERO}(30)
    fcmpu 0, 31, 2
    ble sau_calm
    lwz 3, {S_WARN_TIMER}(31)
    addi 3, 3, -1
    stw 3, {S_WARN_TIMER}(31)
    cmpwi 3, 0
    bgt sau_out
    lwz 3, {R_WARN_SLOW}(30)        # next: SLOW - (SLOW - FAST) x instability frames on
    lwz 4, {R_WARN_FAST}(30)
    subf 4, 4, 3
    std 3, 0x88(1)
    lfd 1, 0x88(1)
    fcfid 1, 1
    std 4, 0x88(1)
    lfd 2, 0x88(1)
    fcfid 2, 2
    fnmsubs 1, 2, 31, 1
    fctiwz 1, 1
    stfd 1, 0x88(1)
    lwz 3, 0x8c(1)
    stw 3, {S_WARN_TIMER}(31)
    lwz 3, {R_SND_WARN}(30)
    mr 4, 28
    li 5, 0
    bl sr_sound_play
    cmpwi 3, 0
    blt sau_sparks
    mulli 6, 3, 0x70
    lis 7, {VOICES_HA}
    addi 7, 7, {VOICES_LO}
    add 6, 6, 7
    lfs 5, {R_WARN_PITCH}(30)
    fmuls 1, 31, 5
    fctiwz 1, 1
    stfd 1, 0x88(1)
    lwz 7, 0x8c(1)
    stw 7, 0x84(6)
sau_sparks:
    addi 3, 28, 0x10                # yellow sparks round it
    lwz 4, {T_BURST_POP}(30)
    lwz 5, {R_WARN_SPARKS}(30)
    bl sr_burst
    b sau_out
sau_calm:
    li 3, 0
    stw 3, {S_WARN_TIMER}(31)
sau_out:
    lfd 31, 0x80(1)
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
