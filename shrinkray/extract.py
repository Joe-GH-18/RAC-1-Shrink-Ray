"""Size Matters' data in what the mod embeds (plan D7): a data() of the package may give a list of
pieces, bytes of its own and Extract for data made from the player's Size Matters ISO (tools/smdata.py
EXTRACTS). build.py embeds them for a local build and, for a patch file (--export), writes zeros in
their place and only their names, arguments and SHA-256; patch.py makes them again from the player's
own ISO and checks the hashes. Nothing of either game is in a patch file.
"""
import functools
import hashlib
import os


@functools.lru_cache(None)
def make(name, *args):
    """The bytes of one extract, from the ISO of sm_iso.path / SM_ISO."""
    import smdata
    import rc1data
    from ppu import RC1_ELF, _local
    path = os.environ.get("SM_ISO") or _local("sm_iso.path", "")
    if not path:
        raise SystemExit("Size Matters' disc image is not known: set SM_ISO or write its path into sm_iso.path")
    folder = os.environ.get("RC1_DATA") or rc1data.find(RC1_ELF)
    if not folder:
        raise SystemExit(f"RC1's own data (rc1/ps3data) is not next to {RC1_ELF}: set RC1_DATA to that folder")
    return smdata.EXTRACTS[name](smdata.SmIso(path, _rc1(folder)), *args)


@functools.lru_cache(None)
def _rc1(folder):
    import rc1data
    return rc1data.Rc1(folder)


class Extract:
    def __init__(self, name, *args):
        self.name, self.args = name, list(args)
        self.data = make(name, *args)
        self.sha256 = hashlib.sha256(self.data).hexdigest()

    def __len__(self):
        return len(self.data)


def flatten(pieces):
    """bytes, or a list of bytes and Extract -> (the bytes with the extracts in them, [(offset, Extract)])."""
    if isinstance(pieces, (bytes, bytearray)):
        return bytes(pieces), []
    out, extracts = bytearray(), []
    for piece in pieces:
        if isinstance(piece, Extract):
            extracts.append((len(out), piece))
            out += piece.data
        else:
            out += piece
    return bytes(out), extracts
