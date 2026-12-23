import re

from zxdev.annotations import Annotations, image_sha1, load, save, valid_name
from zxdev.disasm import Image, analyze, export_sjasmplus
from zxdev.z80tables import Z80N, decode

import pytest


def test_export_stable_and_shaped():
    img = Image({0x8000: bytes.fromhex("3e05cd0580c9") + b"Hi!!!", 0xA000: bytes([9, 8, 7])})
    l = analyze(img, entries=[0x8000])
    a, b = export_sjasmplus(l), export_sjasmplus(analyze(img, entries=[0x8000]))
    assert a == b
    assert "DEVICE ZXSPECTRUM48" in a and a.count("ORG") == 2
    assert "ORG $A000" in a and "    db $09,$08,$07" in a and 'defm "Hi!!!"' in a


def test_export_labels_regions_honoured():
    img = Image.flat(0x8000, bytes.fromhex("cd0480 c9 c9"))
    ann = Annotations()
    ann.set_label(0x8004, "helper")
    ann.set_comment(0x8000, "go")
    ann.set_region(0x8004, 0x8005, "data")
    out = export_sjasmplus(analyze(img, entries=[0x8000], ann=ann))
    assert "helper:\n    db $C9" in out
    assert "call helper    ; go" in out


def test_label_inside_an_instruction_gets_its_value():
    # ld hl,$8004 points into the second byte of `ld a,5` (3e 05 at 8003): no line starts there
    img = Image.flat(0x8000, bytes.fromhex("210480 3e05 c9"))
    out = export_sjasmplus(analyze(img, entries=[0x8000]))
    assert "ld hl,L_8004" in out and "L_8004 EQU $8004" in out
    assert "L_8004:" not in out


def test_z80n_device_header():
    l = analyze(Image.flat(0x8000, bytes.fromhex("ed23c9")), entries=[0x8000], z80n=True)
    out = export_sjasmplus(l)
    assert "ZXSPECTRUMNEXT" in out and "swapnib" in out


def _reencode(i):
    """inverse encoder: rebuild the instruction bytes from its decoded fields"""
    d = bytearray(i.data)
    if i.flow in ("jr", "djnz"):
        d[-1] = (i.target - (i.addr + i.length)) & 0xFF
    elif "{A}" in i.tmpl:
        v = i.addr_operand
        if i.data[:2] == b"\xed\x8a":
            d[-2:] = bytes([v >> 8, v & 0xFF])
        else:
            d[-2:] = bytes([v & 0xFF, v >> 8])
    out = bytes(d)
    ops = i.ops
    if "{N}" in i.tmpl and "n" in ops:
        pos = 3 if "{N2}" in i.tmpl else len(i.data) - 1
        pos = 2 if i.data[:1] == b"\xed" else pos
        if i.data[0] in (0xDD, 0xFD) and "{D}" in i.tmpl:
            pos = 3
        assert out[pos] == ops["n"]
    if "{N2}" in i.tmpl:
        assert out[3] == ops["n2"]
    return out


def _text_numbers_match(i):
    """hex numbers printed in the text agree with the decoded operands"""
    nums = [int(x, 16) for x in re.findall(r"\$([0-9A-Fa-f]+)", i.text())]
    if i.flow in ("jr", "djnz"):
        assert nums == [i.target]
    elif i.addr_operand is not None and "{A}" in i.tmpl:
        assert nums[-1] == i.addr_operand


def test_reencode_every_decoded_instruction():
    seen = 0
    for z80n in (False, True):
        for pre in ((), (0xDD,), (0xFD,), (0xED,), (0xCB,), (0xDD, 0xCB, 0x7F), (0xFD, 0xCB, 0x80)):
            for op in range(256):
                for tail in ((0x34, 0x12, 0x56), (0xFE, 0x80, 0x01), (0x00, 0x00, 0x00)):
                    raw = bytes(pre) + bytes([op]) + bytes(tail)
                    if pre[:2] in ((0xDD, 0xCB), (0xFD, 0xCB)):
                        raw = bytes(pre) + bytes([op]) + bytes(tail)
                    m = {0x8000 + k: v for k, v in enumerate(raw)}
                    i = decode(lambda a: m.get(a & 0xFFFF, 0), 0x8000, z80n)
                    assert i.data == raw[:i.length]
                    if not i.is_db:
                        assert _reencode(i) == i.data, (raw.hex(), i.text())
                        _text_numbers_match(i)
                        seen += 1
    assert seen > 2500


def test_every_listing_byte_covered_once():
    import random
    rnd = random.Random(5)
    data = bytes(rnd.randrange(256) for _ in range(3000))
    img = Image.flat(0x6000, data)
    l = analyze(img, entries=[0x6000] + list(range(0x6000, 0x6000 + 3000, 37)), z80n=True)
    covered = b"".join(it.data for it in l.items)
    assert covered == data
    pos = 0x6000
    for it in l.items:
        assert it.addr == pos
        pos += len(it.data)


def test_annotation_store_roundtrip(tmp_path):
    p = tmp_path / "disasm.json"
    sha = image_sha1(b"abc")
    a = Annotations()
    a.set_label(0x8000, "main")
    a.set_comment(0x8000, "x")
    a.set_region(0x8010, 0x8020, "data")
    a.set_region(0x8014, 0x8016, "code")
    assert [(r["start"], r["end"], r["type"]) for r in a.regions] == \
        [(0x8010, 0x8014, "data"), (0x8014, 0x8016, "code"), (0x8016, 0x8020, "data")]
    save(p, sha, a)
    b = load(p, sha)
    assert b.labels == {0x8000: "main"} and b.comments == {0x8000: "x"} and len(b.regions) == 3
    assert load(p, image_sha1(b"other")).labels == {}


def test_label_validation():
    assert valid_name("main_loop") and not valid_name("hl") and not valid_name("1abc") and not valid_name("a b")
    a = Annotations()
    a.set_label(1, "x1")
    with pytest.raises(ValueError):
        a.set_label(2, "x1")
    with pytest.raises(ValueError):
        a.set_region(5, 5, "data")
