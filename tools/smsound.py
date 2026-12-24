#!/usr/bin/env python3
"""smsound.py: Size Matters' named sounds (tools/smdata.py: sound_catalog), for choosing the Shrink Ray's.

    smsound.py list [WORD]        the named sounds (all, or those whose name has WORD): bank, index, loop, tones
    smsound.py wav NAME... [-o DIR]   render them to DIR/NAME.wav (default build/smsounds), as the bank would play them
    smsound.py play NAME          render and play one (pw-play)
    smsound.py check              the mod's picks (shrinkray/audio.py SOUNDS): the bank built, each rendered
"""
import os
import struct
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import smdata  # noqa: E402
from ppu import _local  # noqa: E402

RATE = 48000
FILTERS = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60))


def decode(data, loops=False, seconds=3.0):
    """SPU ADPCM -> 16-bit samples; a loop is played round until seconds."""
    frames = [data[at:at + 16] for at in range(0, len(data) - 15, 16)]
    out, a, b, i, loop_at = [], 0, 0, 0, None
    while i < len(frames) and len(out) < seconds * RATE * 2:
        f = frames[i]
        shift, which, flags = f[0] & 15, f[0] >> 4, f[1]
        if flags & 4:
            loop_at = i
        f0, f1 = FILTERS[which] if which < 5 else (0, 0)
        for byte in f[2:16]:
            for nib in (byte & 15, byte >> 4):
                v = ((nib - 16 if nib & 8 else nib) << 12 >> shift if shift <= 12 else 0) + ((a * f0 + b * f1) >> 6)
                v = max(-32768, min(32767, v))
                out.append(v)
                a, b = v, a
        i += 1
        if flags & 1:
            if loops and loop_at is not None and flags & 2:
                i = loop_at
            else:
                break
    return out


def rate_of(note, fine):
    return 48000 * 2 ** ((60 - (-note + fine / 128)) / 12) if note < 0 else 44100 * 2 ** ((60 - (note + fine / 128)) / 12)


def render(tones, loops, seconds=3.0):
    mix = []
    for ticks, sample, volume, note, fine, *_ in tones:
        pcm = decode(sample, loops, seconds)
        step = rate_of(note, fine) / RATE
        start = ticks * RATE // 240
        n = int(len(pcm) / step)
        mix += [0.0] * max(0, start + n - len(mix))
        for k in range(n):
            mix[start + k] += pcm[int(k * step)] * volume / 127
    if not mix:
        return b""
    peak = max(1.0, max(abs(v) for v in mix) / 32767)
    return struct.pack(f"<{len(mix)}h", *(int(v / peak) for v in mix))


def write(path, pcm):
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm)


def iso():
    return smdata.SmIso(os.environ.get("SM_ISO") or _local("sm_iso.path", ""))


def main(argv):
    if not argv:
        sys.exit(__doc__)
    sm = iso()
    if argv[0] == "list":
        word = argv[1].upper() if len(argv) > 1 else ""
        for name, (bwd, bank, index, loops, volume) in sorted(smdata.sound_catalog(sm).items()):
            if word in name.upper():
                try:
                    tones = smdata._bank(sm, bwd, bank).tones(index)
                    secs = sum(len(t[1]) // 16 * 28 / rate_of(t[3], t[4]) for t in tones)
                except (KeyError, ValueError, struct.error) as e:
                    tones, secs = [], 0
                print(f"{name:45s} {bwd:11s} {bank.split(chr(92))[-1]:28s} {index:3d} {'loop' if loops else '    '} vol {volume:.2f} tones {len(tones)} {secs:.2f} s")
    elif argv[0] in ("wav", "play"):
        out = os.path.join(ROOT, "build", "smsounds")
        names = argv[1:]
        if "-o" in names:
            out = names[names.index("-o") + 1]
            names = names[:names.index("-o")]
        os.makedirs(out, exist_ok=True)
        for name in names:
            tones, loops = smdata.sm_sound(sm, name)
            path = os.path.join(out, name + ".wav")
            write(path, render(tones, loops))
            print(path)
            if argv[0] == "play":
                subprocess.run(["pw-play", path])
    elif argv[0] == "check":
        from shrinkray import audio
        bank = smdata.shrinkray_sounds(sm, *audio.bank_names())
        out = os.path.join(ROOT, "build", "smsounds")
        os.makedirs(out, exist_ok=True)
        for k, (event, name, _volume) in enumerate(audio.SOUNDS):
            tones, loops = smdata.sm_sound(sm, name)
            write(os.path.join(out, f"{k}_{event}.wav"), render(tones, loops))
        print(f"bank {len(bank)} bytes for {len(audio.SOUNDS)} sounds; rendered to {out}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
