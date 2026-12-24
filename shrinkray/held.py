"""The Shrink Ray in Ratchet's hand (plan Phase 1, the user's choice B of 2026-11-15).

The Morph-o-Ray's own moby (hand class 0xb9, hero +0x1090) stays: its update keeps the pose, the
beam and the sound, and its place is where his hand holds it. It is drawn no more (its draw distance
+0x32 0 and the hide bit, every frame at HUD_HOOK); a carrier moby (backpack Clank, class 0x259:
in every level, no update of its own, the armor's way) shows Size Matters' Shrink Ray in its place.

  * sr_fixup (the level loader's bl MODEL_FIXUP): when Ratchet's model (class 0) is fixed up, a level
    starts: the first time, sr_install takes memory from the top of the main and the graphics heap
    (once per boot, as the armor does), copies the texture entry, the pixels and the model
    (smdata.shrinkray_model), fixes the model up as the carrier's class and points its group at the
    entry. Every level: the carrier is forgotten (a level load frees all mobys).
  * sr_held_frame (once a frame, behind the hero update): while the Morph-o-Ray is in his hand and
    there is no carrier, one is created with the model.
  * sr_held_place (HUD_HOOK, where writes hold for the frame's picture; the moby loop has rebuilt
    every moby's rows from its euler by then): the carrier takes the host's place, euler, light and
    rows, the rows turned by TUNE T_FIX and the place moved by T_OFFSET along the host's rows; its
    scale is T_SCALE times the host's. Without the Morph-o-Ray in hand it is hidden.
TUNE (writable, rw2) is for tuning the fit live with tools/peek.py; build.py's defaults below.
"""
import struct

LOADER_FIXUP_HOOK = 0xDF6C4        # bl MODEL_FIXUP in the level's model loader 0xdf408 (r3 model, r6 class) [notes]
MODEL_FIXUP = 0xDBC38              # (r3 model, r4 = 0, r5, r6 class)
COPY = 0x50027C                    # (r3 dst, r4 src, r5 size)
MAIN_HEAP, GRAPHICS_HEAP = 0x90D7C8, 0x90D7EC   # bump allocators: +8 and +0xc the end
GCM_PTR = 0x8FA564                 # -> +0x4a8 the graphics I/O base, +0x4ac the graphics memory base
CARRIER = 0x259                    # backpack Clank
CLASS_INFO = 0x71D1F0              # model +0x2c of the game's models
FRAME_POINTERS = 0xEF74C           # (r3 moby): +0x68/+0x6c from the animation fields
UNLOCKS = 0x96C140                # a byte per item id: owned (saved) [notes]
HOST_CLASS = 0xB9                  # the Morph-o-Ray in his hand
HIDE_BIT = 0x1                     # moby +0x34
SKIP_UPDATE = 0x2                  # moby +0x34: left out of the moby loop's list
HELD_DRAW_DISTANCE = 0x2000
# A texture entry of the game's (the armor's ENTRY: DXT5 with mip levels); +0 the pixels' offset
# from the graphics memory base, +4 the levels, +0xc the levels' flags, +0x18 width and height.
ENTRY = bytes.fromhex("00000000 00088829 00010101 80038000 0000aae4 02063e80 00800080 00100000 00ff0000")

# The heap block: the texture entry, the gold version's, then the model; spawn.py's SEEN at 0xC000;
# then the model with the held fit baked in (B_FIT, for the Weapons page's previews: sr_menu_spawn)
B_ENTRY, B_GOLD_ENTRY, B_MODEL, B_FIT, B_SHOW = 0x0, 0x40, 0x80, 0x12000, 0x1E000
SHOW_SIZE = 3.0                    # the gun alone on the Weapons page: centred, this much bigger (B_SHOW)
# The look option (smdata: the coils, group 1, and the switch, group 2, of every copy of the model):
# texture entries B_COILS + 0x40 x look (0 shrink, 1 grow, 2 overload), 4 x 4 of one colour each, made
# here (COIL_COLOURS); R_LOOK 0 leaves both groups out (their triangle counts 0), 1 the coils, 2 both.
B_COILS = 0x2A000
COIL_COLOURS = ((90, 210, 255), (255, 150, 50), (255, 240, 80))
COIL_SIZE = 4
# The pause menu's previews of the item (class HOST_CLASS), the gun in the preview Ratchet's hand and
# on its own, run the updates PREVIEW_UPDATES (0x146440: the gun alone, 0x150660: the one in the hand;
# descriptors 0x707708, 0x7078f0, set by the Weapons
# page 0x145d28 and 0x14f828) [checked]. Neither takes another model at its spawn or in its update:
# with the Shrink Ray's there, 0x150660 started an animation (0xfddc0) that ran the update again
# and read through a null pointer [checked: RPCS3 crashed]. So sr_preview_a/_b wrap them: the
# Morph-o-Ray's model while the update runs, the fitted Shrink Ray from there to the next update
# (the frame's picture). No code of the mod runs otherwise while the pause menu is open.
PREVIEW_UPDATES = ((0x146440, 0xF821FFB1), (0x150660, 0xF821FF21))   # (entry, its first instruction: stdu)
PREVIEW_BACK_A, PREVIEW_BACK_B = 0x146444, 0x150664                   # behind them: where the wrappers go on
# The Weapons page's own code (0x145d28, 0x14f828; through descriptors) animates the previews outside
# their updates too (0x13ebb0 -> 0xfdf80, which read through a null pointer with ours) [checked]:
# sr_page_c/_d give every preview its own model and state back before it runs.
PAGE_UPDATES = ((0x145D28, 0xF821FF31), (0x14F828, 0xF821FF21))
PAGE_BACK_C, PAGE_BACK_D = 0x145D2C, 0x14F82C
# The page's demo of the Morph-o-Ray (0x13ebb0) turns a target into a chicken (class 0x10e, update
# 0x7078e8: blr) beside the preview Ratchet [checked]; the Shrink Ray's previews hide it (sr_no_chicken).
CHICKEN = 0x10E
GOLD = 0x969CA8                    # a byte per item id: its gold version is owned [notes]


# TUNE (data "sr_tune" in rw2): T_SCALE f32 (the carrier's scale per unit of the host's), T_OFFSET
# 3 x f32 (along the host's rows, world units), T_FIX 3 x 3 f32 (row i of the carrier = sum over j
# of T_FIX[i][j] x row j of the host's)
T_SCALE, T_OFFSET, T_FIX, TUNE_SIZE = 0x0, 0x4, 0x10, 0x40
# Defaults, tuned live on screenshots 2026-11-15 (build/tune.py; research/phase1/):
#   the host's rows (Ratchet facing +y): row 0 his up, row 1 backwards, row 2 his right. The model's
#   barrel is its +z, its grip hangs towards -y: x = -row 2, y = row 0, z = -row 1 (a rotation, no
#   mirror);
#   0.1 up along row 0 puts the gun's top into the glove in the firing pose;
#   the model is 0.49 long at moby scale 1, Size Matters' proportion (the held model through the
#   armor's skeleton fit gives 0.47); 1.25 times that suits RC1's big gloves (the Morph-o-Ray is 0.7).
HOST_SCALE = 0.1458333283662796
HELD_SIZE = 1.25
# The user's own fit (tools/fit.py, 2026-11-15), from the one above: 0.22 up, 0.24 forward, 0.04 to
# his left, the barrel turned 20 degrees about the gun's own y.
TUNE_DEFAULT = dict(scale=HELD_SIZE / HOST_SCALE, offset=(0.220, -0.240, -0.040),
                    fix=((-0.3420, 0.0000, -0.9397), (0.9397, 0.0000, -0.3420), (0.0000, -1.0000, 0.0000)))


def tune_data(tune=TUNE_DEFAULT):
    out = struct.pack(">f3f9f", tune["scale"], *tune["offset"], *(v for row in tune["fix"] for v in row))
    return out + bytes(TUNE_SIZE - len(out))


def assets_data(vaddr):
    """The texture entries (plain, gold; padded to 0x80), then smdata's shrinkray_model, then its gold
    pixels (shrinkray_gold) -> (pieces: bytes and extract.Extract, fields)."""
    from .extract import Extract
    model = Extract("shrinkray_model")
    gold = Extract("shrinkray_gold")
    t = TUNE_DEFAULT
    fit_args = (t["scale"], *t["offset"], *(v for row in t["fix"] for v in row), HOST_SCALE)
    fit = Extract("shrinkray_model_fitted", *fit_args)
    show = Extract("shrinkray_model_fitted", *fit_args, SHOW_SIZE)
    extract = model.data
    model_at, model_size, pixels_at, w, h, levels, _ = struct.unpack_from(">IIIHHHH", extract, 0)
    e = bytearray(ENTRY)
    struct.pack_into(">H", e, 4, levels)
    struct.pack_into(">I", e, 0xC, 0x80000000 | (levels - 1) << 15)
    struct.pack_into(">HH", e, 0x18, w, h)
    pixel_bytes = len(extract) - pixels_at
    gold_at = pixel_bytes + (-pixel_bytes % 0x80)           # in the graphics heap, behind the plain ones
    g = bytearray(e)
    struct.pack_into(">I", g, 0, gold_at)
    head = bytes(e) + bytes(0x40 - len(e)) + bytes(g) + bytes(0x40 - len(g))
    size = len(head) + len(extract)
    pad = bytes(-size % 0x80)
    gold_src = vaddr + size + len(pad)
    fit_pad = bytes(-(len(gold)) % 0x80)
    fit_src = gold_src + len(gold) + len(fit_pad)
    show_pad = bytes(-len(fit) % 0x80)
    show_src = fit_src + len(fit) + len(show_pad)
    assert pixel_bytes < 0x8000 and len(fit) == len(show) == model_size, "li takes them"
    from .spawn import SEEN, SEEN_RECORDS
    reserve = (B_COILS + 0x40 * len(COIL_COLOURS) + 0xFFFF) >> 16
    assert B_MODEL + model_size <= SEEN and SEEN + 2 * SEEN_RECORDS <= B_FIT and B_FIT + model_size <= B_SHOW, model_size
    fields = dict(SR_ENTRY=vaddr, SR_MODEL=vaddr + 0x80 + model_at, SR_PIXELS=vaddr + 0x80 + pixels_at,
                  SR_GOLD_PIXELS=gold_src, GOLD_AT=gold_at,
                  MODEL_BYTES=model_size, PIX_BYTES=pixel_bytes,
                  SR_FIT=fit_src, SR_SHOW=show_src, MAIN_RESERVE_HI=reserve, GFX_RESERVE_HI=(gold_at + pixel_bytes + 0xFFFF) >> 16)
    import smdata
    coil_pixels = b"".join(smdata._dxt5([[c] * COIL_SIZE for _ in range(COIL_SIZE)]).ljust(0x80, b"\0") for c in COIL_COLOURS)
    coil_at = gold_at + pixel_bytes + (-(gold_at + pixel_bytes) % 0x80)     # in the graphics heap, behind the gold
    entries = bytearray()
    for k in range(len(COIL_COLOURS)):
        c = bytearray(ENTRY)
        struct.pack_into(">IH", c, 0, coil_at + 0x80 * k, 1)
        struct.pack_into(">I", c, 0xC, 0x80000000)
        struct.pack_into(">HH", c, 0x18, COIL_SIZE, COIL_SIZE)
        entries += bytes(c) + bytes(0x40 - len(c))
    coil_pad = bytes(-len(show) % 0x80)
    coils_src = show_src + len(show) + len(coil_pad)
    fields.update(SR_COILS=coils_src, SR_COIL_PIXELS=coils_src + len(entries), COIL_AT=coil_at,
                  COIL_AT_HA=(coil_at + 0x8000) >> 16, COIL_AT_LO=coil_at - (((coil_at + 0x8000) >> 16) << 16),
                  COIL_ENTRIES=len(entries), COIL_PIX_BYTES=len(coil_pixels),
                  GFX_RESERVE_HI=(coil_at + len(coil_pixels) + 0xFFFF) >> 16)
    assert B_SHOW + model_size <= B_COILS and B_COILS + len(entries) <= reserve << 16
    return [head, model, pad, gold, fit_pad, fit, show_pad, show, coil_pad, bytes(entries), coil_pixels], fields


ASM_HELD = """
# sr_fixup: replaces bl MODEL_FIXUP in the level loader (r3 model, r4, r5, r6 class); r3 as it returns
sr_fixup:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    mr 31, 3
    mr 30, 6
    bl {MODEL_FIXUP}
    std 3, 0x68(1)
    cmpwi 30, 0                     # Ratchet's model: a level starts
    bne sfx_out
    bl sr_level
sfx_out:
    ld 3, 0x68(1)
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_level: a level starts; the assets once per boot, no carrier yet
sr_level:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x70(1)
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    li 4, 0
    stw 4, {S_CARRIER}(3)
    stw 4, {S_ICONS_DONE}(3)
    stw 4, {S_SELF_ON}(3)           # mini-Ratchet: off, at 1
    li 5, 1                         # spawn.py: SEEN to be filled again
    stw 5, {S_SEEN_FILL}(3)
    stw 4, {S_CAM_MOVED}(3)         # (the review: nothing of the last level carried over)
    stw 4, {S_TOGGLE_NOW}(3)
    stw 4, {S_TOGGLE_FRAMES}(3)
    stw 4, {S_GEAR_SHOWN}(3)
    addi 6, 3, {S_MINE} - 8         # combat.py MINE: no shots of his from the last level
    li 5, {MINE_ROWS}
    mtctr 5
slv_mine:
    stwu 4, 8(6)
    bdnz slv_mine
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    lwz 5, {R_ONE}(5)
    stw 5, {S_SELF_FACTOR}(3)
    lwz 4, {S_LEVELS}(3)
    addi 4, 4, 1
    stw 4, {S_LEVELS}(3)
    bl sr_reset
    lis 3, {TUNE_HA}                # --sr-give: the Shrink Ray unlocked
    addi 3, 3, {TUNE_LO}
    lwz 3, {R_GIVE}(3)
    cmpwi 3, 0
    beq slv_install
    lis 4, {UNLOCKS_HA}
    addi 4, 4, {UNLOCKS_LO}
    li 3, 1
    stb 3, {ITEM_MORPH_O_RAY}(4)
slv_install:
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lwz 4, {S_BLOCK}(3)
    cmpwi 4, 0
    bne slv_out
    bl sr_install
slv_out:
    addi 1, 1, 0x70
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_install: memory from the top of both heaps, the texture entry, the pixels, the model
sr_install:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x80(1)
    std 28, 0x88(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    lis 3, {MAIN_HEAP_HA}
    addi 3, 3, {MAIN_HEAP_LO}
    lwz 30, 8(3)
    addis 30, 30, -{MAIN_RESERVE_HI}
    stw 30, 8(3)
    stw 30, 0xc(3)                  # r30 = the block
    lis 3, {GRAPHICS_HEAP_HA}
    addi 3, 3, {GRAPHICS_HEAP_LO}
    lwz 29, 8(3)
    addis 29, 29, -{GFX_RESERVE_HI}
    stw 29, 8(3)
    stw 29, 0xc(3)                  # r29 = the pixels
    addi 3, 30, {B_ENTRY}           # the entries (plain, gold), their pixels' offsets from the graphics memory base
    lis 4, {SR_ENTRY_HA}
    addi 4, 4, {SR_ENTRY_LO}
    li 5, 0x80
    bl {COPY}
    lis 3, {GCM_PTR_HA}
    lwz 3, {GCM_PTR_LO}(3)
    lwz 3, 0x4ac(3)
    subf 3, 3, 29
    lwz 4, {B_ENTRY}(30)
    add 4, 4, 3
    stw 4, {B_ENTRY}(30)
    lwz 4, {B_GOLD_ENTRY}(30)
    add 4, 4, 3
    stw 4, {B_GOLD_ENTRY}(30)
    addi 3, 29, {GOLD_AT}           # the gold pixels
    lis 4, {SR_GOLD_PIXELS_HA}
    addi 4, 4, {SR_GOLD_PIXELS_LO}
    li 5, {PIX_BYTES}
    bl {COPY}
    mr 3, 29                        # the pixels
    lis 4, {SR_PIXELS_HA}
    addi 4, 4, {SR_PIXELS_LO}
    li 5, {PIX_BYTES}
    bl {COPY}
    addis 3, 30, {B_COILS_HA}       # the coils' entries, their pixels' offsets from the graphics memory base
    addi 3, 3, {B_COILS_LO}
    lis 4, {SR_COILS_HA}
    addi 4, 4, {SR_COILS_LO}
    li 5, {COIL_ENTRIES}
    bl {COPY}
    lis 3, {GCM_PTR_HA}
    lwz 3, {GCM_PTR_LO}(3)
    lwz 3, 0x4ac(3)
    subf 3, 3, 29
    addis 5, 30, {B_COILS_HA}
    addi 5, 5, {B_COILS_LO}
""" + "".join(f"""    lwz 4, {0x40 * k}(5)
    add 4, 4, 3
    stw 4, {0x40 * k}(5)
""" for k in range(3)) + """    addis 3, 29, {COIL_AT_HA}       # and the pixels
    addi 3, 3, {COIL_AT_LO}
    lis 4, {SR_COIL_PIXELS_HA}
    addi 4, 4, {SR_COIL_PIXELS_LO}
    li 5, {COIL_PIX_BYTES}
    bl {COPY}
    addi 28, 30, {B_MODEL}          # the model, fixed up as the carrier's class
    mr 3, 28
    lis 4, {SR_MODEL_HA}
    addi 4, 4, {SR_MODEL_LO}
    lis 5, ({MODEL_BYTES} >> 16)
    ori 5, 5, ({MODEL_BYTES} & 0xffff)
    bl {COPY}
    mr 3, 28
    li 4, 0
    li 5, 0
    li 6, {CARRIER}
    bl {MODEL_FIXUP}
    lis 3, {CLASS_INFO_HA}
    addi 3, 3, {CLASS_INFO_LO}
    stw 3, 0x2c(28)
    lwz 3, 0(28)
    lwz 3, 8(3)                     # its group: our texture entry
    addi 4, 30, {B_ENTRY}
    stw 4, 0(3)
    mr 3, 28
    bl sr_coil_setup
    stw 29, {S_GFX}(31)
    stw 28, {S_MODEL}(31)
    stw 30, {S_BLOCK}(31)
    addis 28, 30, {B_FIT_HA}        # the fitted one for the menu's previews, the same way
    addi 28, 28, {B_FIT_LO}
    mr 3, 28
    lis 4, {SR_FIT_HA}
    addi 4, 4, {SR_FIT_LO}
    lis 5, ({MODEL_BYTES} >> 16)
    ori 5, 5, ({MODEL_BYTES} & 0xffff)
    bl {COPY}
    mr 3, 28
    li 4, 0
    li 5, 0
    li 6, {CARRIER}
    bl {MODEL_FIXUP}
    lis 3, {CLASS_INFO_HA}
    addi 3, 3, {CLASS_INFO_LO}
    stw 3, 0x2c(28)
    lwz 3, 0(28)
    lwz 3, 8(3)
    addi 4, 30, {B_ENTRY}
    stw 4, 0(3)
    mr 3, 28
    bl sr_coil_setup
    stw 28, {S_FIT_MODEL}(31)
    addis 28, 30, {B_SHOW_HA}       # and the one for the gun alone
    addi 28, 28, {B_SHOW_LO}
    mr 3, 28
    lis 4, {SR_SHOW_HA}
    addi 4, 4, {SR_SHOW_LO}
    lis 5, ({MODEL_BYTES} >> 16)
    ori 5, 5, ({MODEL_BYTES} & 0xffff)
    bl {COPY}
    mr 3, 28
    li 4, 0
    li 5, 0
    li 6, {CARRIER}
    bl {MODEL_FIXUP}
    lis 3, {CLASS_INFO_HA}
    addi 3, 3, {CLASS_INFO_LO}
    stw 3, 0x2c(28)
    lwz 3, 0(28)
    lwz 3, 8(3)
    addi 4, 30, {B_ENTRY}
    stw 4, 0(3)
    mr 3, 28
    bl sr_coil_setup
    stw 28, {S_SHOW_MODEL}(31)
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x80(1)
    ld 28, 0x88(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_preview_a/_b: jumped to from the entry of PREVIEW_UPDATES (r3 the moby): the update with the
# Morph-o-Ray's model, then the fitted Shrink Ray for the picture (S_FIT_MODEL; S_MORPH_MODEL the
# Morph-o-Ray's, noted the first time)
sr_preview_a:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    mr 31, 3
    bl sr_preview_in
    mr 3, 31
    bl spv_a_orig
    mr 3, 31
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 4, {S_SHOW_MODEL}(4)
    bl sr_preview_out
    ld 31, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
spv_a_orig:
    .long {PREVIEW_WORD_A}
    b {PREVIEW_BACK_A}
sr_preview_b:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    mr 31, 3
    bl sr_preview_in
    mr 3, 31
    bl spv_b_orig
    mr 3, 31
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 4, {S_FIT_MODEL}(4)
    bl sr_preview_out
    ld 31, 0x70(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
spv_b_orig:
    .long {PREVIEW_WORD_B}
    b {PREVIEW_BACK_B}

# sr_page_c: jumped to from the entry of a PAGE_UPDATES function (its arguments untouched)
sr_page_c:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x100(1)
    std 3, 112(1)
    std 4, 120(1)
    std 5, 128(1)
    std 6, 136(1)
    std 7, 144(1)
    std 8, 152(1)
    std 9, 160(1)
    std 10, 168(1)
    stfd 1, 176(1)
    stfd 2, 184(1)
    stfd 3, 192(1)
    stfd 4, 200(1)
    stfd 5, 208(1)
    stfd 6, 216(1)
    stfd 7, 224(1)
    stfd 8, 232(1)
    bl sr_previews_in
    ld 3, 112(1)
    ld 4, 120(1)
    ld 5, 128(1)
    ld 6, 136(1)
    ld 7, 144(1)
    ld 8, 152(1)
    ld 9, 160(1)
    ld 10, 168(1)
    lfd 1, 176(1)
    lfd 2, 184(1)
    lfd 3, 192(1)
    lfd 4, 200(1)
    lfd 5, 208(1)
    lfd 6, 216(1)
    lfd 7, 224(1)
    lfd 8, 232(1)
    bl spg_c_orig
    std 3, 0x70(1)
    stfd 1, 0xb0(1)
    bl sr_no_chicken
    ld 3, 0x70(1)
    lfd 1, 0xb0(1)
    addi 1, 1, 0x100
    ld 0, 0x10(1)
    mtlr 0
    blr
spg_c_orig:
    .long {PAGE_WORD_C}
    b {PAGE_BACK_C}

# sr_page_d: jumped to from the entry of a PAGE_UPDATES function (its arguments untouched)
sr_page_d:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x100(1)
    std 3, 112(1)
    std 4, 120(1)
    std 5, 128(1)
    std 6, 136(1)
    std 7, 144(1)
    std 8, 152(1)
    std 9, 160(1)
    std 10, 168(1)
    stfd 1, 176(1)
    stfd 2, 184(1)
    stfd 3, 192(1)
    stfd 4, 200(1)
    stfd 5, 208(1)
    stfd 6, 216(1)
    stfd 7, 224(1)
    stfd 8, 232(1)
    bl sr_previews_in
    ld 3, 112(1)
    ld 4, 120(1)
    ld 5, 128(1)
    ld 6, 136(1)
    ld 7, 144(1)
    ld 8, 152(1)
    ld 9, 160(1)
    ld 10, 168(1)
    lfd 1, 176(1)
    lfd 2, 184(1)
    lfd 3, 192(1)
    lfd 4, 200(1)
    lfd 5, 208(1)
    lfd 6, 216(1)
    lfd 7, 224(1)
    lfd 8, 232(1)
    bl spg_d_orig
    std 3, 0x70(1)
    stfd 1, 0xb0(1)
    bl sr_no_chicken
    ld 3, 0x70(1)
    lfd 1, 0xb0(1)
    addi 1, 1, 0x100
    ld 0, 0x10(1)
    mtlr 0
    blr
spg_d_orig:
    .long {PAGE_WORD_D}
    b {PAGE_BACK_D}

# sr_no_chicken: beside a live preview of the item (S_PREVIEWS; it shows the Shrink Ray), the demo's chicken is not drawn
# (the 32 moby records round it; draw distance +0x32 0) (leaf)
sr_no_chicken:
    lis 3, {STATE_HA}
    addi 3, 3, {STATE_LO}
    lwz 4, {S_FIT_MODEL}(3)
    cmpwi 4, 0
    beqlr
    addi 5, 3, {S_PREVIEWS}
    li 6, 4
snc_row:
    lwz 7, 0(5)
    cmpwi 7, 0
    beq snc_next
    lhz 8, 0xa6(7)                  # still a live preview of the Morph-o-Ray (it shows ours)
    cmplwi 8, {HOST_CLASS}
    bne snc_next
    lbz 8, 0x20(7)
    cmplwi 8, 0x80
    bge snc_next
    addi 8, 7, -0x1000
    li 9, 32
snc_scan:
    lhz 10, 0xa6(8)
    cmplwi 10, {CHICKEN}
    bne snc_more
    li 10, 0
    sth 10, 0x32(8)
snc_more:
    addi 8, 8, 0x100
    addi 9, 9, -1
    cmpwi 9, 0
    bgt snc_scan
snc_next:
    addi 5, 5, 0x30
    addi 6, 6, -1
    cmpwi 6, 0
    bgt snc_row
    blr

# sr_previews_in: every preview of S_PREVIEWS gets its own model and animation state back
sr_previews_in:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO} + {S_PREVIEWS}
    li 30, 4
spi_next:
    lwz 3, 0(31)
    cmpwi 3, 0
    beq spi_more
    bl sr_preview_in
spi_more:
    addi 31, 31, 0x30
    addi 30, 30, -1
    cmpwi 30, 0
    bgt spi_next
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_preview_in (r3 a preview moby): showing ours, it gets the Morph-o-Ray's model and animation state
# back (its row of S_PREVIEWS: (moby >> 8) & 3, the moby, +0x50..+0x6f, +0x7c) (leaf)
sr_preview_in:
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    lwz 4, 0x24(3)
    cmpwi 4, 0
    beqlr
    lwz 6, {S_FIT_MODEL}(5)
    cmplw 4, 6
    beq spi_ours
    lwz 6, {S_SHOW_MODEL}(5)
    cmplw 4, 6
    bnelr
spi_ours:
    lwz 6, {S_MORPH_MODEL}(5)
    cmpwi 6, 0
    beqlr
    rlwinm 7, 3, 24, 30, 31         # its row
    mulli 7, 7, 0x30
    addi 7, 7, {S_PREVIEWS}
    add 7, 5, 7
    lwz 8, 0(7)
    cmplw 8, 3
    bnelr
    stw 6, 0x24(3)
""" + "".join(f"""    lwz 8, {4 + 4 * k}(7)
    stw 8, {0x50 + 4 * k}(3)
""" for k in range(8)) + """    lwz 8, 0x24(7)
    stw 8, 0x7c(3)
    blr

# sr_preview_out (r3 a preview moby, behind its update; r4 the model to show: the fitted Shrink Ray in
# the hand, the centred bigger one alone): a Morph-o-Ray (class HOST_CLASS) shows it, as the carrier does (its one still frame: +0x50 0, FRAME_POINTERS), its own
# animation state kept in its row of S_PREVIEWS; in the gold texture when the gold version is owned
sr_preview_out:
    mr. 6, 4                        # r6 the model it is to show
    beqlr
    lhz 4, 0xa6(3)
    cmplwi 4, {HOST_CLASS}
    bnelr
    lbz 4, 0x20(3)
    cmplwi 4, 0x80
    bgelr
    lis 5, {STATE_HA}
    addi 5, 5, {STATE_LO}
    lwz 4, 0x24(3)
    cmplw 4, 6
    beqlr                           # (ours already: the update left it)
    stw 4, {S_MORPH_MODEL}(5)
    rlwinm 7, 3, 24, 30, 31
    mulli 7, 7, 0x30
    addi 7, 7, {S_PREVIEWS}
    add 7, 5, 7
    stw 3, 0(7)
""" + "".join(f"""    lwz 8, {0x50 + 4 * k}(3)
    stw 8, {4 + 4 * k}(7)
""" for k in range(8)) + """    lwz 8, 0x7c(3)
    stw 8, 0x24(7)
    stw 6, 0x24(3)
    li 8, 0
    stw 8, 0x50(3)
    lwz 7, {S_BLOCK}(5)
    lis 8, {GOLD_HA}
    addi 8, 8, {GOLD_LO}
    lbz 8, {ITEM_MORPH_O_RAY}(8)
    addi 9, 7, {B_ENTRY}
    cmpwi 8, 0
    beq spo_set
    addi 9, 7, {B_GOLD_ENTRY}
spo_set:
    lwz 4, 0(6)
    lwz 4, 8(4)
    stw 9, 0(4)
    b {FRAME_POINTERS}              # (r3 the moby; it returns for us)

# sr_coil_setup (r3 a copy of the model, r30 the heap block): its coil and switch groups (1, 2) take
# the shrink colour; below R_LOOK 1 / 2 they are left out (their triangle counts 0) (leaf)
sr_coil_setup:
    lwz 5, 0(3)
    lwz 5, 8(5)
    addis 8, 30, {B_COILS_HA}
    addi 8, 8, {B_COILS_LO}
    stw 8, 0x10(5)
    stw 8, 0x20(5)
    lis 6, {TUNE_HA}
    addi 6, 6, {TUNE_LO}
    lwz 7, {R_LOOK}(6)
    li 9, 0
    cmpwi 7, 1
    bge scs_coils
    stw 9, 0x18(5)
scs_coils:
    cmpwi 7, 2
    bgelr
    stw 9, 0x28(5)
    blr

# sr_coil_tint (r31 STATE): with R_LOOK, the coils and the switch of every copy take the beam's look's
# colour (S_LOOK) (leaf)
sr_coil_tint:
    lis 6, {TUNE_HA}
    addi 6, 6, {TUNE_LO}
    lwz 7, {R_LOOK}(6)
    cmpwi 7, 0
    beqlr
    lwz 8, {S_BLOCK}(31)
    cmpwi 8, 0
    beqlr
    lwz 9, {S_LOOK}(31)
    cmplwi 9, 2
    ble sct_look
    li 9, 0
sct_look:
    slwi 9, 9, 6
    addis 8, 8, {B_COILS_HA}
    addi 8, 8, {B_COILS_LO}
    add 8, 8, 9
""" + "".join(f"""    lwz 3, {{{field}}}(31)
    cmpwi 3, 0
    beq sct_{k}
    lwz 3, 0(3)
    lwz 3, 8(3)
    stw 8, 0x10(3)
    stw 8, 0x20(3)
sct_{k}:
""" for k, field in enumerate(("S_MODEL", "S_FIT_MODEL", "S_SHOW_MODEL"))) + """    blr

# sr_holding -> r3 the Morph-o-Ray's moby in his hand, or 0 (leaf; r3..r5)
sr_holding:
    lis 4, {HERO_HA}
    addi 4, 4, {HERO_LO}
    lwz 3, {HERO_HAND_ITEM}(4)
    cmpwi 3, {ITEM_MORPH_O_RAY}
    bne shl_none
    lwz 3, {HERO_HAND_MOBY}(4)
    cmpwi 3, 0
    beq shl_none
    lbz 5, 0x20(3)
    cmplwi 5, 0x80
    bge shl_none
    lhz 5, 0xa6(3)
    cmplwi 5, {HOST_CLASS}
    beqlr
shl_none:
    li 3, 0
    blr

# sr_carrier -> r3 the carrier, or 0 (forgotten when its record is no longer ours) (leaf; r3..r5)
sr_carrier:
    lis 4, {STATE_HA}
    addi 4, 4, {STATE_LO}
    lwz 3, {S_CARRIER}(4)
    cmpwi 3, 0
    beqlr
    lwz 5, 0x24(3)
    lwz 6, {S_MODEL}(4)
    cmplw 5, 6
    bne scr_lost
    lhz 5, 0xa6(3)
    cmplwi 5, {CARRIER}
    bne scr_lost
    lbz 5, 0x20(3)
    cmplwi 5, 0x80
    bltlr
scr_lost:
    li 3, 0
    stw 3, {S_CARRIER}(4)
    blr

# sr_held_frame: once a frame; a carrier while the Morph-o-Ray is in his hand
sr_held_frame:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    lwz 3, {S_MODEL}(31)
    cmpwi 3, 0
    beq shf_out
    bl sr_holding
    cmpwi 3, 0
    beq shf_out
    bl sr_carrier
    cmpwi 3, 0
    bne shf_out
    lis 3, {CLASS_SLOT_MAP_HA}      # the carrier's class has a model in this level
    addi 3, 3, {CLASS_SLOT_MAP_LO}
    lbz 3, {CARRIER}(3)
    cmplwi 3, {MODEL_SLOTS}
    bge shf_out
    slwi 3, 3, 2
    lis 4, {MODEL_TABLE_HA}
    addi 4, 4, {MODEL_TABLE_LO}
    lwzx 3, 4, 3
    cmpwi 3, 0
    beq shf_out
    li 3, {CARRIER}
    bl {SPAWN}
    mr. 30, 3
    beq shf_out
    lwz 3, {S_MODEL}(31)
    stw 3, 0x24(30)
    li 3, 0xff                      # updated at any distance, drawn, in the moby loop's list
    stb 3, 0x30(30)
    li 3, 1
    stb 3, 0x31(30)
    li 3, 0                         # nothing to see before its first placing
    sth 3, 0x32(30)
    stw 3, 0x2c(30)
    stw 3, 0x50(30)                 # its one still frame
    lhz 3, 0x34(30)
    li 4, -{SKIP_UPDATE} - 1
    and 3, 3, 4
    sth 3, 0x34(30)
    mr 3, 30
    bl {FRAME_POINTERS}
    stw 30, {S_CARRIER}(31)
    lwz 3, {S_SPAWNS}(31)
    addi 3, 3, 1
    stw 3, {S_SPAWNS}(31)
shf_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr

# sr_held_place: at HUD_HOOK; the carrier in the host's place, the host hidden
sr_held_place:
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x80(1)
    std 31, 0x70(1)
    std 30, 0x78(1)
    std 29, 0x68(1)
    lis 31, {STATE_HA}
    addi 31, 31, {STATE_LO}
    bl sr_coil_tint
    bl sr_carrier
    mr. 30, 3
    beq shp_out
    bl sr_holding
    mr. 29, 3
    beq shp_hide
    li 3, 0                         # the host: not drawn
    sth 3, 0x32(29)
    lhz 3, 0x34(29)
    ori 3, 3, {HIDE_BIT}
    sth 3, 0x34(29)
    lis 5, {TUNE_HA}
    addi 5, 5, {TUNE_LO}
    addi 6, 5, {T_FIX}              # the rows: row i = sum_j T_FIX[i][j] x the host's row j
    addi 7, 30, 0xc0
    li 8, 3
    mtctr 8
shp_row:
    lfs 1, 0(6)
    lfs 2, 4(6)
    lfs 3, 8(6)
""" + "".join(f"""    lfs 4, {0xc0 + c:#x}(29)
    fmuls 0, 1, 4
    lfs 4, {0xd0 + c:#x}(29)
    fmadds 0, 2, 4, 0
    lfs 4, {0xe0 + c:#x}(29)
    fmadds 0, 3, 4, 0
    stfs 0, {c}(7)
""" for c in (0, 4, 8)) + """    li 3, 0
    stw 3, 12(7)
    addi 6, 6, 12
    addi 7, 7, 16
    bdnz shp_row
""" + "".join(f"""    lwz 3, {0xf0 + c:#x}(29)
    stw 3, {0xf0 + c:#x}(30)
""" for c in (0, 4, 8, 12)) + """    lfs 1, {T_OFFSET}(5)            # the place: the host's, moved by T_OFFSET (x mini-Ratchet's size) along its rows
    lfs 2, {T_OFFSET} + 4(5)
    lfs 3, {T_OFFSET} + 8(5)
    lfs 0, {S_SELF_FACTOR}(31)
    fmuls 1, 1, 0
    fmuls 2, 2, 0
    fmuls 3, 3, 0
""" + "".join(f"""    lfs 0, {0x10 + c:#x}(29)
    lfs 4, {0xc0 + c:#x}(29)
    fmadds 0, 1, 4, 0
    lfs 4, {0xd0 + c:#x}(29)
    fmadds 0, 2, 4, 0
    lfs 4, {0xe0 + c:#x}(29)
    fmadds 0, 3, 4, 0
    stfs 0, {0x10 + c:#x}(30)
""" for c in (0, 4, 8)) + """    lwz 3, 0x1c(29)
    stw 3, 0x1c(30)
    lwz 3, 0x40(29)                 # the euler and the light
    stw 3, 0x40(30)
    lwz 3, 0x44(29)
    stw 3, 0x44(30)
    lwz 3, 0x48(29)
    stw 3, 0x48(30)
    lwz 3, 0x38(29)
    stw 3, 0x38(30)
    lwz 3, 0x24(30)                 # the texture: gold with the gold version
    lwz 3, 0(3)
    lwz 3, 8(3)
    lwz 4, {S_BLOCK}(31)
    lis 6, {GOLD_HA}
    addi 6, 6, {GOLD_LO}
    lbz 6, {ITEM_MORPH_O_RAY}(6)
    cmpwi 6, 0
    beq shp_plain
    addi 4, 4, {B_GOLD_ENTRY}
shp_plain:
    stw 4, 0(3)
    lfs 1, {T_SCALE}(5)             # the size (with mini-Ratchet's)
    lfs 2, 0x2c(29)
    fmuls 1, 1, 2
    lfs 2, {S_SELF_FACTOR}(31)
    fmuls 1, 1, 2
    stfs 1, 0x2c(30)
    li 3, {HELD_DRAW_DISTANCE}
    sth 3, 0x32(30)
    lwz 3, {S_PLACED}(31)
    addi 3, 3, 1
    stw 3, {S_PLACED}(31)
    b shp_out
shp_hide:
    li 3, 0
    stw 3, 0x2c(30)
    sth 3, 0x32(30)
shp_out:
    ld 31, 0x70(1)
    ld 30, 0x78(1)
    ld 29, 0x68(1)
    addi 1, 1, 0x80
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
