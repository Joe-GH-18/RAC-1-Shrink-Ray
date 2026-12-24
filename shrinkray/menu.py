"""The Shrink Ray's names and texts in the Morph-o-Ray's place (plan Phase 1 step 4).

The game's text table ([TEXT_TABLE], TEXT_COUNT entries of 16 bytes {string, id, -1, 0}; looked up by
id in order, TEXT_LOOKUP and the help messages alike) gets the strings of NAMES in place of the
Morph-o-Ray's: sr_names, once a frame, points every entry with one of those ids at the mod's string.
It scans the table only when the first id's entry (kept in S_TEXT_AT) does not point at the mod's
string any more, i.e. at the first frame and whenever the game loads its text again.
The ids were read from the running game (tools/text.py, NOTES.md S2).
"""
import struct

# \x0c .. \x08 highlight a word; \x01 a line break; \x11 Circle (the Morph-o-Ray's own text: "Hold
# down \x11"); \x12 the vendor's button. Our own words, nothing of either game's text.
NAMES = (
    (0x4E44, "Shrink Ray"),                     # item table +0 (the weapon's name)
    (0x4E55, "Shrink Ray"),                     # item table +0x48
    (0x4E9A, "Gold Shrink Ray"),                # item table +4 / +0x4c (the gold version's)
    (0x4F7F, "Gadgetron reverse-engineered the \x0cShrink Ray\x08 from a very small planet. Hold the beam "
             "on a foe and watch it shrink, then stomp it flat. Keep the beam on a tiny foe and it pops, "
             "taking its tiny friends with it."),
    (0x4F98, "The \x0cGold Shrink Ray\x08 shrinks faster and pops harder. Gadgetron accepts no "
             "responsibility for anything that ends up the wrong size."),
    (0x36B0, "This is it, the \x0cShrink Ray\x08! Hold \x11 so that the beam stays locked on "
             "an enemy until it is really tiny, then run into it and squash it flat."),
    (0x36B2, "You found the \x0cShrink Ray\x08!"),
    (0x3FB, "You will need a\x01\x0cShrink Ray\x08 first, its gold version comes next"),
    (0x407, "\x12 Golden \x0cShrink Ray\x08 upgrade:\x01%d bolts plus 4 \x0cGold Bolts\x08"),
    (0x53D4, "You got the Gold \x0cShrink Ray\x08!"),
    (0x53F8, "The Golden \x0cShrink Ray\x08 costs 20,000 bolts\x01and also 4 \x0cGold Bolts\x08"),
)


def names_data(vaddr):
    """{u32 id, u32 string} per name, then the mode texts' two pointers (MODE_TEXTS), then the strings."""
    from .weapon import MODE_TEXTS
    table = bytearray()
    strings = bytearray()
    at = vaddr + 8 * len(NAMES) + 8
    for tid, text in NAMES:
        table += struct.pack(">II", tid, at + len(strings))
        strings += text.encode("latin1") + b"\0"
    for text in MODE_TEXTS:
        table += struct.pack(">I", at + len(strings))
        strings += text.encode("latin1") + b"\0"
    return bytes(table + strings)


def mode_texts_at(vaddr):
    return vaddr + 8 * len(NAMES)


ASM_NAMES = """
# sr_names (r31 = STATE): the mod's strings in the game's text table (leaf; r3..r12, ctr)
sr_names:
    lis 11, {NAMES_HA}
    addi 11, 11, {NAMES_LO}
    lwz 3, {S_TEXT_AT}(31)
    cmpwi 3, 0
    beq sn_scan
    lwz 4, 0(3)
    lwz 5, 4(11)                    # the first name's string
    cmplw 4, 5
    beqlr
sn_scan:
    lis 3, {TEXT_TABLE_HA}
    lwz 3, {TEXT_TABLE_LO}(3)       # the entries
    cmpwi 3, 0
    beqlr
    lis 4, {TEXT_COUNT_HA}
    lwz 4, {TEXT_COUNT_LO}(4)
    cmpwi 4, 0
    blelr
    mtctr 4
sn_entry:
    lwz 8, 4(3)                     # its id
    mr 5, 11
    li 9, {NAME_COUNT}
sn_ours:
    lwz 10, 0(5)
    cmpw 10, 8
    bne sn_other
    lwz 10, 4(5)
    stw 10, 0(3)
    cmplw 5, 11
    bne sn_next
    stw 3, {S_TEXT_AT}(31)
    b sn_next
sn_other:
    addi 5, 5, 8
    addic. 9, 9, -1
    bne sn_ours
sn_next:
    addi 3, 3, 16
    bdnz sn_entry
    lwz 3, {S_NAME_SCANS}(31)
    addi 3, 3, 1
    stw 3, {S_NAME_SCANS}(31)
    blr
"""
NAME_COUNT = len(NAMES)

# The icon (plan Phase 1 step 4; NOTES.md S4): the Morph-o-Ray's item icon 0xea75 has five versions,
# 64 x 64 DXT5 textures of the level's (0 black on blue, 1..3 white on blue, 4 black on gold). Once
# per level (S_ICONS_DONE, cleared by sr_level), sr_icons finds them, the icon list [ICON_LIST]
# ({u16 id, u16 versions, u16 first sprite, u16} ended by id 0xffff) -> sprites -> texture indices
# [ICON_SPRITES] -> entries [TEX_TABLE_PTR] + 0x24 x index -> pixels at the entry's offset from the
# graphics memory base, and copies smdata.shrinkray_icons over them: every menu, the Quick Select
# and the HUD draw the Shrink Ray from then on.
ICON_ID = 0xEA75
ICON_LIST, ICON_SPRITES = 0xA1BFDC, 0xA1BFE0
TEX_TABLE_PTR = 0xA15F68           # [0xa15f4c + 0x1c]: the level's texture entries
ICON_VERSIONS = 5
ICON_BYTES = 0x1000
GCM_BASE_OFF = 0x4AC

ASM_ICONS = """
# sr_icons (r31 STATE): once a level, the Shrink Ray's icon over the Morph-o-Ray's
sr_icons:
    lwz 3, {S_ICONS_DONE}(31)
    cmpwi 3, 0
    bnelr
    mflr 0
    std 0, 0x10(1)
    stdu 1, -0x90(1)
    std 29, 0x70(1)
    std 28, 0x78(1)
    std 27, 0x80(1)
    lis 3, {ICON_LIST_HA}
    lwz 3, {ICON_LIST_LO}(3)
    cmpwi 3, 0
    beq sic_out
    li 4, 0x100                     # find the icon (at most 0x100 of them)
    mtctr 4
    lis 5, 0
    ori 5, 5, {ICON_ID}
sic_find:
    lhz 4, 0(3)
    cmplwi 4, 0xffff
    beq sic_out
    cmplw 4, 5
    beq sic_found
    addi 3, 3, 8
    bdnz sic_find
    b sic_out
sic_found:
    lhz 4, 2(3)                     # all five versions there?
    cmpwi 4, {ICON_VERSIONS}
    blt sic_out
    lhz 28, 4(3)                    # r28 its first sprite
    li 29, 0                        # r29 the version
sic_version:
    lis 3, {ICON_SPRITES_HA}
    lwz 3, {ICON_SPRITES_LO}(3)
    add 4, 28, 29
    slwi 4, 4, 2
    lwzx 4, 3, 4                    # its texture index
    lis 3, {TEX_TABLE_PTR_HA}
    lwz 3, {TEX_TABLE_PTR_LO}(3)
    mulli 4, 4, 0x24
    lwzx 4, 3, 4                    # its pixels' offset
    lis 3, {GCM_PTR_HA}
    lwz 3, {GCM_PTR_LO}(3)
    lwz 3, {GCM_BASE_OFF}(3)
    add 3, 3, 4
    lis 4, {SR_ICONS_HA}
    addi 4, 4, {SR_ICONS_LO}
    slwi 5, 29, 12
    add 4, 4, 5
    li 5, {ICON_BYTES}
    bl {COPY}
    addi 29, 29, 1
    cmpwi 29, {ICON_VERSIONS}
    blt sic_version
    li 3, 1
    stw 3, {S_ICONS_DONE}(31)
sic_out:
    ld 29, 0x70(1)
    ld 28, 0x78(1)
    ld 27, 0x80(1)
    addi 1, 1, 0x90
    ld 0, 0x10(1)
    mtlr 0
    blr
"""
