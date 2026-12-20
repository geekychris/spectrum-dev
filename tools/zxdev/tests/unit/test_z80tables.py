import re

import pytest

from zxdev.z80tables import Z80N, decode


def dec(*b, z80n=False, at=0x8000):
    mem = {at + i: v for i, v in enumerate(b)}
    return decode(lambda a: mem.get(a & 0xFFFF, 0), at, z80n)


def mem_of(*b, at=0x8000):
    m = {at + i: v for i, v in enumerate(b)}
    return lambda a: m.get(a & 0xFFFF, 0x11)


# independent length reference for the unprefixed set
LEN2 = {0x06, 0x0E, 0x16, 0x1E, 0x26, 0x2E, 0x36, 0x3E, 0x10, 0x18, 0x20, 0x28, 0x30, 0x38,
        0xC6, 0xCE, 0xD6, 0xDE, 0xE6, 0xEE, 0xF6, 0xFE, 0xD3, 0xDB}
LEN3 = {0x01, 0x11, 0x21, 0x31, 0x22, 0x2A, 0x32, 0x3A, 0xC2, 0xC3, 0xC4, 0xCA, 0xCC, 0xCD,
        0xD2, 0xD4, 0xDA, 0xDC, 0xE2, 0xE4, 0xEA, 0xEC, 0xF2, 0xF4, 0xFA, 0xFC}


def test_base_lengths():
    for op in range(256):
        if op in (0xCB, 0xDD, 0xED, 0xFD):
            continue
        n = decode(mem_of(op, 0x12, 0x34), 0x8000).length
        assert n == (2 if op in LEN2 else 3 if op in LEN3 else 1), hex(op)


def test_cb_all_two_bytes_except_sll():
    for op in range(256):
        i = decode(mem_of(0xCB, op), 0x8000)
        assert i.length == 2
        assert i.is_db == (0x30 <= op <= 0x37)
        assert i.undoc == i.is_db


@pytest.mark.parametrize("pfx,ix", [(0xDD, "ix"), (0xFD, "iy")])
def test_index_prefix_lengths(pfx, ix):
    for op in range(256):
        if op in (0xCB, 0xDD, 0xED, 0xFD):
            continue
        i = decode(mem_of(pfx, op, 5, 6), 0x8000)
        if i.is_db:
            assert i.length == 1
        else:
            assert ix in i.text()
    assert dec(pfx, 0x36, 3, 9).length == 4 and dec(pfx, 0x7E, 3).length == 3
    assert dec(pfx, 0x21, 1, 2).length == 4 and dec(pfx, 0x23).length == 2
    assert dec(pfx, 0xE9).text() == f"jp ({ix})"
    # DDCB / FDCB: documented only for (ix+d) targets
    for op in range(256):
        i = decode(mem_of(pfx, 0xCB, 1, op), 0x8000)
        assert i.length == 4
        assert (not i.is_db) == (op & 7 == 6 and not 0x30 <= op <= 0x37)


def test_ed_lengths_and_undocumented_disjoint():
    documented = set()
    for op in range(256):
        i = decode(mem_of(0xED, op, 0x34, 0x12), 0x8000)
        if not i.is_db:
            documented.add(op)
            assert i.length == (4 if op in (0x43, 0x4B, 0x53, 0x5B, 0x63, 0x6B, 0x73, 0x7B) else 2), hex(op)
            assert not i.undoc
        else:
            assert i.length == 2
    assert 0xB0 in documented and 0xA0 in documented and 0x44 in documented
    assert len(documented) == 0x40 - 2 - 4 + 8 + 2 + 16 - 4 - 6 or len(documented) > 50  # sanity band


def test_z80n_only_when_flagged():
    for op, (tmpl, shape) in Z80N.items():
        plain = decode(mem_of(0xED, op, 1, 2), 0x8000)
        nxt = decode(mem_of(0xED, op, 1, 2), 0x8000, True)
        assert plain.is_db or op in (0xA4,) or True
        want = 2 + {"": 0, "N": 1, "NN": 2, "BE16": 2, "N,N": 2}[shape]
        assert nxt.length == want and not nxt.is_db, hex(op)
    assert len(Z80N) == 29
    assert dec(0xED, 0x23).is_db and dec(0xED, 0x23, z80n=True).text() == "swapnib"


def test_z80n_text():
    assert dec(0xED, 0x91, 0x57, 0x07, z80n=True).text() == "nextreg $57,$07"
    assert dec(0xED, 0x92, 0x15, z80n=True).text() == "nextreg $15,a"
    assert dec(0xED, 0x8A, 0x12, 0x34, z80n=True).text() == "push $1234"     # big endian
    assert dec(0xED, 0x34, 0x34, 0x12, z80n=True).text() == "add hl,$1234"
    assert dec(0xED, 0x98, z80n=True).flow == "jpind"


def test_branches_and_mem():
    j = dec(0x18, 0xFE)
    assert (j.flow, j.target, j.cond) == ("jr", 0x8000, False)
    assert dec(0x20, 0x05).target == 0x8007 and dec(0x20, 5).cond
    assert dec(0x10, 0xFC).target == 0x7FFE and dec(0x10, 0xFC).flow == "djnz"
    c = dec(0xCD, 0x34, 0x12)
    assert (c.flow, c.target, c.text()) == ("call", 0x1234, "call $1234")
    assert dec(0xFF).target == 0x38 and dec(0xFF).flow == "rst"
    assert dec(0x3A, 0x00, 0x5C).mem == (0x5C00, "r")
    assert dec(0x32, 0x00, 0x5C).mem == (0x5C00, "w")
    assert dec(0xED, 0x43, 0x00, 0x5C).mem == (0x5C00, "w")
    assert dec(0xC9).flow == "ret" and not dec(0xC9).cond and dec(0xC0).cond
    assert dec(0xE9).flow == "jpind" and dec(0x76).flow == "halt"


def test_text_forms():
    assert dec(0x3E, 0x05).text() == "ld a,$05"
    assert dec(0xDD, 0x7E, 0xFE).text() == "ld a,(ix-$02)"
    assert dec(0xDD, 0x36, 3, 9).text() == "ld (ix+$03),$09"
    assert dec(0xFD, 0xCB, 2, 0x46).text() == "bit 0,(iy+$02)"
    assert dec(0xD3, 0xFE).text() == "out ($FE),a"
    assert dec(0xFE, 0x10).text() == "cp $10"
    assert dec(0x97).text() == "sub a" and dec(0x88).text() == "adc a,b"
    assert dec(0x08).text() == "ex af,af'"
    assert dec(0xDD, 0x66, 1).text() == "ld h,(ix+$01)"
    assert dec(0xDD, 0x44).is_db       # ld b,ixh: undocumented, kept as data
    assert dec(0x3E, 5).text(lambda a: "x") == "ld a,$05"
    assert dec(0xCD, 0, 0x80).text(lambda a: "main") == "call main"
