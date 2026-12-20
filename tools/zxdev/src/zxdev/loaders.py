"""Memory images for the disassembler from the files the kit builds or people have:
.sna (48K/128K), .tap (CODE blocks), .nex (the default 48K view of banks 5, 2, 0), raw .bin with a
load address. Only the 64K CPU view is produced (banked content beyond it is listed in ``notes``)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .disasm import Image


class LoadError(ValueError):
    pass


@dataclass
class Loaded:
    image: Image
    entry: int | None = None
    z80n: bool = False
    kind: str = ""
    notes: list[str] = field(default_factory=list)


def _sna(d: bytes) -> Loaded:
    if len(d) == 49179:
        sp = d[23] | d[24] << 8
        ram = d[27:]
        pc = None
        if 0x4000 <= sp <= 0xFFFE:
            pc = ram[sp - 0x4000] | ram[sp - 0x4000 + 1] << 8      # a 48K .sna keeps PC on the stack
        return Loaded(Image({0x4000: bytes(ram)}), pc, False, "sna48")
    if len(d) in (131103, 147487):
        ram = d[27:27 + 49152]
        pc = d[27 + 49152] | d[27 + 49152 + 1] << 8
        p7ffd = d[27 + 49152 + 2]
        banks = d[27 + 49152 + 4:]
        cur = p7ffd & 7
        im = {0x4000: ram[:16384], 0x8000: ram[16384:32768]}
        # the third 16K of the first block is the bank paged at 0xC000
        im[0xC000] = ram[32768:49152]
        n = []
        if cur not in (5, 2):
            n.append(f"bank {cur} is at 0xC000 (the file stores it once, in the first block)")
        _ = banks
        return Loaded(Image(im), pc, False, "sna128", n)
    raise LoadError(f".sna of {len(d)} bytes is neither 48K (49179) nor 128K (131103/147487)")


def _tap(d: bytes) -> Loaded:
    blocks, i = [], 0
    while i + 2 <= len(d):
        n = d[i] | d[i + 1] << 8
        blocks.append(d[i + 2:i + 2 + n])
        i += 2 + n
    ranges, entry, notes = {}, None, []
    k = 0
    while k < len(blocks):
        b = blocks[k]
        if len(b) == 19 and b[0] == 0:
            typ, name, ln, p1 = b[1], bytes(b[2:12]).decode("latin-1").strip(), b[12] | b[13] << 8, b[14] | b[15] << 8
            data = blocks[k + 1][1:-1] if k + 1 < len(blocks) and len(blocks[k + 1]) > 2 and blocks[k + 1][0] == 0xFF else b""
            if typ == 3:
                ranges[p1] = bytes(data)
                entry = p1 if entry is None else entry
            else:
                notes.append(f"skipped {['PROGRAM', 'NUM ARRAY', 'CHAR ARRAY', 'CODE'][typ] if typ < 4 else typ} block {name!r} ({len(data)} bytes)")
            k += 2
        else:
            k += 1
    if not ranges:
        raise LoadError("no CODE blocks in the tape")
    return Loaded(Image(ranges), entry, False, "tap", notes)


def _nex(d: bytes) -> Loaded:
    if d[:4] != b"Next" or len(d) < 512:
        raise LoadError("not a .nex file")
    sp, pc = d[12] | d[13] << 8, d[14] | d[15] << 8
    flags = d[10]
    present = [n for n in range(112) if d[18 + n]]
    pos = 512
    if flags & 0x80 == 0 and flags & 0x3F:
        pos += 512                                    # palette
    for bit, size in ((1, 49152), (2, 6912), (4, 12288), (8, 12288), (16, 12288)):
        if flags & bit:
            pos += size
    if flags & 0x20:
        pos += 81920 - 49152 if flags & 1 else 0
    banks = {}
    for n in present:
        banks[n] = d[pos:pos + 16384]
        pos += 16384
    im = {}
    for n, base in ((5, 0x4000), (2, 0x8000), (0, 0xC000)):
        if n in banks:
            im[base] = bytes(banks[n].ljust(16384, b"\0"))
    notes = [f"bank {n} is outside the 64K view (not listed)" for n in banks if n not in (5, 2, 0)]
    return Loaded(Image(im), pc, True, "nex", notes)


def load_file(path, load: int | None = None) -> Loaded:
    p = Path(path)
    ext = p.suffix.lower()
    if ext not in (".sna", ".tap", ".nex", ".bin", ".rom", ".raw", ".bin48"):
        raise LoadError(f"cannot disassemble {ext or 'this file'} (.sna .tap .nex or a raw .bin with load=)")
    d = p.read_bytes()
    if ext == ".sna":
        return _sna(d)
    if ext == ".tap":
        return _tap(d)
    if ext == ".nex":
        return _nex(d)
    if ext in (".bin", ".rom", ".raw", ".bin48"):
        if load is None:
            raise LoadError("a raw .bin needs load=<address>")
        return Loaded(Image({load & 0xFFFF: d[:0x10000 - (load & 0xFFFF)]}), load & 0xFFFF, False, "bin")
    raise LoadError(f"cannot disassemble {ext or 'this file'} (.sna .tap .nex or a raw .bin with load=)")
