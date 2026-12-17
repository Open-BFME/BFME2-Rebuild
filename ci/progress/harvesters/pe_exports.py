"""The pinned retail image and its export directory.

    python3 -B ci/progress/harvesters/pe_exports.py baseline/game.dat

`Image` opens `baseline/game.dat` only after its SHA-256 equals the pinned retail value, maps relative virtual
addresses to file offsets, and reads C strings and 32-bit words. `exports()` returns every named export of the
export directory as (name, ordinal, rva), sorted by name: 1,964 names over 1,396 distinct RVAs on retail 1.06.
`data_roots()` is the sorted set of export names, the same list the nightly forcer audit binds as its retail data
roots (`ci/nightly/coff_audit.py:pe_exports`).
"""
from collections import namedtuple
import hashlib
from pathlib import Path
import struct
import sys

RETAIL_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"
RETAIL_SIZE = 10969600
IMAGE_BASE = 0x400000
EXPECTED_NAMES = 1964
EXPECTED_RVAS = 1396

Section = namedtuple("Section", "name rva vsize offset rawsize characteristics")
Export = namedtuple("Export", "name ordinal rva")


class Image:
    """A 32-bit PE image read from bytes whose SHA-256 is checked first (unless `pinned` is False, for fixtures)."""

    def __init__(self, data, *, pinned=True):
        if pinned:
            digest = hashlib.sha256(data).hexdigest()
            if digest != RETAIL_SHA256:
                raise ValueError(f"expected the pinned retail image (SHA-256 {RETAIL_SHA256}), found {digest}")
        if data[:2] != b"MZ":
            raise ValueError("expected a PE image (MZ)")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            raise ValueError("expected a PE signature")
        count, optsize = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
        self.opt = pe + 24
        if struct.unpack_from("<H", data, self.opt)[0] != 0x10B:
            raise ValueError("expected a 32-bit PE image")
        self.data = data
        self.base = struct.unpack_from("<I", data, self.opt + 28)[0]
        self.sections = []
        for k in range(count):
            at = self.opt + optsize + 40 * k
            name = data[at:at + 8].split(b"\0", 1)[0].decode("latin-1")
            vsize, rva, rawsize, offset = struct.unpack_from("<IIII", data, at + 8)
            chars = struct.unpack_from("<I", data, at + 36)[0]
            self.sections.append(Section(name, rva, vsize, offset, rawsize, chars))

    @classmethod
    def open(cls, path):
        return cls(Path(path).read_bytes())

    def section(self, name):
        for s in self.sections:
            if s.name == name:
                return s
        raise ValueError(f"expected a {name} section")

    def offset(self, rva):
        """File offset of RVA, or None when RVA has no file bytes."""
        for s in self.sections:
            if s.rva <= rva < s.rva + s.rawsize:
                return s.offset + rva - s.rva
        return None

    def section_of(self, rva):
        for s in self.sections:
            if s.rva <= rva < s.rva + max(s.vsize, s.rawsize):
                return s.name
        return None

    def u32(self, rva):
        at = self.offset(rva)
        if at is None or at + 4 > len(self.data):
            return None
        return struct.unpack_from("<I", self.data, at)[0]

    def bytes_at(self, rva, size):
        at = self.offset(rva)
        return None if at is None else self.data[at:at + size]

    def cstring(self, rva, limit=256):
        """The NUL-terminated Latin-1 string at RVA (None when unmapped or longer than LIMIT)."""
        at = self.offset(rva)
        if at is None:
            return None
        end = self.data.find(b"\0", at, at + limit + 1)
        return None if end < 0 else self.data[at:end].decode("latin-1")

    def va_to_rva(self, va):
        return va - self.base if va >= self.base else None


def exports(image):
    """Every named export as Export(name, ordinal, rva), sorted by (name, ordinal)."""
    directory = struct.unpack_from("<I", image.data, image.opt + 96)[0]
    if not directory:
        return []
    at = image.offset(directory)
    base, functions, names = struct.unpack_from("<III", image.data, at + 16)
    table, names_rva, ordinals_rva = struct.unpack_from("<III", image.data, at + 28)
    out = []
    for k in range(names):
        name = image.cstring(image.u32(names_rva + 4 * k), limit=4096)
        index = struct.unpack_from("<H", image.data, image.offset(ordinals_rva + 2 * k))[0]
        if index >= functions:
            raise ValueError(f"export {name!r}: expected an ordinal index below {functions}, found {index}")
        out.append(Export(name, base + index, image.u32(table + 4 * index)))
    return sorted(out)


def data_roots(image):
    """The sorted set of export names (the nightly audit's retail data roots)."""
    return sorted({e.name for e in exports(image)})


def check_counts(found):
    names, rvas = len(found), len({e.rva for e in found})
    if (names, rvas) != (EXPECTED_NAMES, EXPECTED_RVAS):
        raise ValueError(f"expected {EXPECTED_NAMES} retail exports over {EXPECTED_RVAS} RVAs, "
                         f"found {names} over {rvas}")
    return names, rvas


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    image = Image.open(argv[0] if argv else "baseline/game.dat")
    found = exports(image)
    names, rvas = check_counts(found)
    print(f"{names} exports over {rvas} distinct RVAs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
