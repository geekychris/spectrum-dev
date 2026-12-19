import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest  # noqa: E402

from zxdev.loaders import LoadError, load_file  # noqa: E402


def test_sna48_entry_from_stack(tmp_path):
    ram = bytearray(49152)
    ram[0x8000 - 0x4000:0x8000 - 0x4000 + 3] = bytes([0x3E, 1, 0xC9])
    sp = 0xFF00
    ram[sp - 0x4000:sp - 0x4000 + 2] = struct.pack("<H", 0x8000)       # PC is on the stack
    hdr = bytearray(27)
    hdr[23:25] = struct.pack("<H", sp)
    p = tmp_path / "a.sna"
    p.write_bytes(bytes(hdr) + bytes(ram))
    L = load_file(p)
    assert L.entry == 0x8000 and L.image.read(0x8000) == 0x3E and not L.z80n


def tape_block(flag, payload):
    body = bytes([flag]) + payload
    x = 0
    for b in body:
        x ^= b
    body += bytes([x])
    return struct.pack("<H", len(body)) + body


def test_tap_code_blocks(tmp_path):
    hdr = bytes([3]) + b"code      " + struct.pack("<HHH", 4, 0x9000, 0x8000)
    p = tmp_path / "a.tap"
    p.write_bytes(tape_block(0, hdr) + tape_block(0xFF, bytes([1, 2, 3, 4])))
    L = load_file(p)
    assert L.entry == 0x9000 and L.image.read(0x9003) == 4
    p.write_bytes(tape_block(0, bytes([0]) + b"prog      " + struct.pack("<HHH", 2, 10, 2)) + tape_block(0xFF, b"ab"))
    with pytest.raises(LoadError):
        load_file(p)


def test_nex_banks(tmp_path):
    h = bytearray(512)
    h[:4] = b"Next"
    h[12:14] = struct.pack("<H", 0xFF00)
    h[14:16] = struct.pack("<H", 0x8000)
    h[18 + 2] = 1
    h[18 + 5] = 1
    b5, b2 = bytes([5]) * 16384, bytes([2]) * 16384
    p = tmp_path / "a.nex"
    p.write_bytes(bytes(h) + b5 + b2)          # banks are stored in number order: 2 then 5
    p.write_bytes(bytes(h) + b2 + b5)
    L = load_file(p)
    assert L.entry == 0x8000 and L.z80n and L.image.read(0x8000) == 2 and L.image.read(0x4000) == 5


def test_bin_needs_load(tmp_path):
    p = tmp_path / "a.bin"
    p.write_bytes(b"\xc9")
    with pytest.raises(LoadError):
        load_file(p)
    assert load_file(p, 0x8000).image.read(0x8000) == 0xC9
    with pytest.raises(LoadError):
        load_file(tmp_path / "x.tzx")
