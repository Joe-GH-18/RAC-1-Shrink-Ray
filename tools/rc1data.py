"""Ratchet & Clank 1 HD's own data files, read from the player's copy of the game (rc1/ps3data next to
the executable, on the Trilogy disc and in the PSN version alike).

Only the 0x50 bytes of a model's joint list are needed (smdata._joints_tail); nothing of the game is
in this repository. Python standard library only, like patch.py.
"""
import lzma
import os
import struct


class Missing(Exception):
    """The game's data is not there."""


def find(near):
    """rc1/ps3data in the folder of the executable at near, or None."""
    folder = os.path.join(os.path.dirname(os.path.abspath(near)), "rc1", "ps3data")
    return folder if os.path.isfile(os.path.join(folder, "PS3arc.psarc")) else None


class Rc1:
    """The game's data folder: PS3arc.psarc (a PSARC with LZMA blocks)."""

    def __init__(self, folder):
        self.folder, self.archive, self.cache = folder, os.path.join(folder, "PS3arc.psarc"), {}
        if not os.path.isfile(self.archive):
            raise Missing(f"{folder}: no PS3arc.psarc (this is not RC1's ps3data folder)")

    def read(self, name):
        """A file by its path below ps3data, e.g. 'level1/engine.ps3'."""
        if name not in self.cache:
            with open(self.archive, "rb") as f:
                magic, _, kind, toc_len, entry_size, entries, self.block = struct.unpack(">4sI4sIIII", f.read(28))
                if magic != b"PSAR" or kind != b"lzma":
                    raise Missing(f"{self.archive}: not an archive of the expected kind")
                f.read(4)
                toc = f.read(toc_len - 32)
                table = []                                  # (first block, length, offset); entry 0 lists the names
                for i in range(entries):
                    e = toc[i * entry_size:(i + 1) * entry_size]
                    table.append((struct.unpack(">I", e[16:20])[0], int.from_bytes(e[20:25], "big"), int.from_bytes(e[25:30], "big")))
                count = (toc_len - 32 - entries * entry_size) // 2
                self.blocks = struct.unpack(f">{count}H", toc[entries * entry_size:entries * entry_size + 2 * count])
                files = dict(zip(self._entry(f, table[0]).decode("latin1").split("\n"), table[1:]))
                path = "/rc1/ps3data/" + name
                if path not in files:
                    raise Missing(f"{self.archive}: no {path}")
                self.cache[name] = self._entry(f, files[path])
        return self.cache[name]

    def _entry(self, f, entry):
        block, length, offset = entry
        out = bytearray()
        f.seek(offset)
        while len(out) < length:
            size = self.blocks[block] or self.block
            data = f.read(size)
            block += 1
            try:
                out += data if size == self.block else lzma.decompress(data)
            except lzma.LZMAError:
                out += data
        return bytes(out[:length])


def model(rc1, level, cls):
    """A class's model in a level's engine.ps3 -> (the level file, the model's offset, its size)."""
    data = rc1.read(f"level{level}/engine.ps3")
    table = struct.unpack_from(">I", data, 0)[0]
    count = struct.unpack_from(">I", data, table)[0]
    models = dict(struct.unpack_from(">II", data, table + 4 + 8 * i) for i in range(count))
    start = models[cls]
    return data, start, min([offset for offset in models.values() if offset > start] + [len(data)]) - start
