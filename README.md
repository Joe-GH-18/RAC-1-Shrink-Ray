# Shrink Ray for Ratchet & Clank 1 HD

Size Matters' Shrink Ray in the Morph-o-Ray's place, for Ratchet & Clank 1 HD (PS3, NPEA00385) on
RPCS3: shrink enemies and stomp them, overload them until they pop in a chain, reverse the beam and
make them giants, shrink or grow NPCs, crates and the vendor, suck shrunken enemies up with the Suck
Cannon, and shrink (or grow) Ratchet himself.

**Download:** the zip on the [newest release](../../releases/latest). [Video](https://www.youtube.com/watch?v=bd9Cf9WHAlg)

| ![The beam works on enemies and crates](docs/images/shrink-beam.jpg) | ![Ratchet as a giant](docs/images/shrink-giant.jpg) |
|---|---|
| The beam works on enemies and crates | Ratchet as a giant |

## Patching

You need: the game's decrypted executable (RPCS3: Utilities > Decrypt PS3 Binaries on the game's
`USRDIR/EBOOT.BIN`), the game's own data folder `rc1/ps3data` (it is in the same `USRDIR`), your own
Ratchet & Clank: Size Matters (PS2, Europe/Australia) disc image, and Python 3. Nothing of either game is in this repository or in the patch file: the Shrink Ray's model,
texture and icon are made from your disc image when you patch.

    python patch.py                         finds the executable (or asks), asks for the disc image
    python patch.py EBOOT.elf --sm SM.iso   writes EBOOT_SR.elf next to it
    python patch.py ... --give              the Shrink Ray unlocked in every level (for any save)
    python patch.py ... --rc1 FOLDER        rc1/ps3data, if it is not next to the executable
    python patch.py --rules                 the rules you can change with --set NAME=VALUE

Boot the result in RPCS3 with File > Boot SELF/ELF, or name it `EBOOT.BIN` in the game's `USRDIR` (keep
the original). The patched file contains game data, so keep it to yourself.

Made and tested on RPCS3 under Linux. It has not been tested on a console.

## Playing

With the Shrink Ray (the Morph-o-Ray's slot) in hand:

- **Circle (hold):** the beam takes the nearest enemy, crate, NPC or the vendor ahead of you. Held on
  it, it shrinks (down to 0.2) or, in grow mode, grows (up to 3). A small enemy dies when you run
  into it; one held at its smallest pulses, swells and pops, and other small enemies near it pop
  after it. Small enemies are slower and do a fraction of their damage; giants are faster.
- **R2 tap:** shrink or grow.
- **R2 hold (half a second):** Ratchet himself shrinks (shrink mode) or grows (grow mode); again to
  return. Small, he is slower, jumps lower and the camera comes down to him; giant, his steps crush
  what is under his feet.
- **Suck Cannon:** shrunken enemies can be sucked up like the small ones.

## Building (for development)

`.venv/bin/python build.py` (keystone and capstone, see `requirements.txt`) builds `build/EBOOT.elf`
from the untouched executable (its path in a file `rc1_elf.path` or the variable `RC1_ELF`, with
`rc1/ps3data` next to it) and the disc image (`sm_iso.path` or `SM_ISO`); `--install` copies
it to `USRDIR/EBOOT_SR.elf` (`usrdir.path`), `--export` writes `patches/shrinkray-npea00385.srpatch`.

## Licence

The code is under the Apache License 2.0, see `LICENSE`. The icons in `art/` were drawn for this
mod. Ratchet & Clank is a trademark of Sony Interactive Entertainment; this project is not
affiliated with Sony or Insomniac Games.
