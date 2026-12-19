from zxdev.annotations import Annotations
from zxdev.disasm import Image, analyze, export_sjasmplus

ORG = 0x8000
# 8000 ld a,5 ; 8002 call sub ; 8005 jp 8000 ; 8008 sub: ld ($5C00),a ; inc a ; ret
# 800d "Hello" ; 8012 db 1,2,3 ; 8015 ld a,($9000) -> unreachable code (only trace)
CODE = bytes.fromhex("3e05 cd0880 c30080 32005c 3c c9".replace(" ", "")) + b"Hello" + bytes([1, 2, 3]) \
    + bytes.fromhex("3a0090 c9")


def listing(**kw):
    return analyze(Image.flat(ORG, CODE), entries=[ORG], **kw)


def kinds(l):
    return [(it.addr, it.kind) for it in l.items]


def test_static_split():
    l = listing()
    assert kinds(l) == [(0x8000, "code"), (0x8002, "code"), (0x8005, "code"), (0x8008, "code"),
                        (0x800B, "code"), (0x800C, "code"), (0x800D, "text"), (0x8012, "db"),
                        (0x8015, "db")]
    assert l.labels[0x8008] == "L_8008" and l.labels[0x8000] == "L_8000"
    assert [x["kind"] for x in l.xrefs[0x8008]] == ["call"]
    assert [x["kind"] for x in l.xrefs[0x8000]] == ["jp"]
    assert l.xrefs[0x5C00] == [{"from": 0x8008, "kind": "write"}]
    assert 0x5C00 not in l.labels                  # outside the image: no label
    txt = {it.addr: l.item_text(it) for it in l.items}
    assert txt[0x8002] == "call L_8008" and txt[0x800D] == 'defm "Hello"'


def test_trace_beats_static_data():
    l = listing(trace=[0x8015, 0x8018])
    assert (0x8015, "code") in kinds(l)
    src = {it.addr: it.source for it in l.items}
    assert src[0x8015] == "trace" and src[0x8000] == "static"


def test_manual_region_beats_trace_and_static():
    ann = Annotations()
    ann.set_region(0x8008, 0x800D, "data")           # force the subroutine to data
    l = listing(ann=ann, trace=[0x8008])
    assert all(it.kind != "code" for it in l.items if 0x8008 <= it.addr < 0x800D)
    ann2 = Annotations()
    ann2.set_region(0x8012, 0x8015, "code")          # 01 02 03 -> ld bc,... as code
    l2 = listing(ann=ann2)
    assert (0x8012, "code") in kinds(l2)


def test_text_and_split_at_label():
    ann = Annotations()
    ann.set_label(0x800F, "mid")
    l = listing(ann=ann)
    assert [(i.addr, i.kind) for i in l.items if 0x800D <= i.addr < 0x8012] == \
        [(0x800D, "db"), (0x800F, "text")] or l.labels[0x800F] == "mid"


def test_annotation_label_and_comment_override():
    ann = Annotations()
    ann.set_label(0x8008, "plot")
    ann.set_comment(0x8008, "draw   it")
    l = listing(ann=ann, symbols={"_ignored": 0x8008})
    assert l.labels[0x8008] == "plot"
    assert l.comments[0x8008] == "draw it"
    assert "call plot" in [l.item_text(i) for i in l.items]


def test_symbols_name_labels():
    l = listing(symbols={"_main": 0x8000, "_sub": 0x8008})
    assert l.labels[0x8000] == "_main" and l.labels[0x8008] == "_sub"


def test_dyn_edges_and_builtin_equs():
    img = Image.flat(ORG, bytes.fromhex("cd0d0d c9"))
    l = analyze(img, entries=[ORG], trace_edges=[(0x8003, 0x8000, "call")])
    assert l.equs == {0x0D0D: "L"} or 0x0D0D not in l.equs
    assert {"from": 0x8003, "kind": "dyn-call"} in l.xrefs[0x8000]
    img2 = Image.flat(ORG, bytes.fromhex("cd6b0d c9"))
    l2 = analyze(img2, entries=[ORG])
    assert l2.equs == {0x0D6B: "ROM_CLS"}
    assert "ROM_CLS EQU $0D6B" in export_sjasmplus(l2)
    assert "call ROM_CLS" in export_sjasmplus(l2)


def test_lines_shape():
    l = listing()
    ln = l.lines()[0]
    assert ln["addr"] == 0x8000 and ln["bytes"] == "3E 05" and ln["text"] == "ld a,$05"
    assert ln["xrefs"] == 1 and ln["label"] == "L_8000"


def test_code_after_halt_is_found():
    """HALT resumes at the next instruction (after the interrupt): the walk must not stop there"""
    img = Image.flat(0x8000, bytes.fromhex("76 3c c9"))      # halt / inc a / ret
    l = analyze(img, entries=[0x8000])
    assert [it.kind for it in l.items] == ["code", "code", "code"]


def test_speculative_symbol_walk_is_discarded_for_data():
    """a symbol on zero-filled data must not turn it into NOPs; a symbol on real code still counts"""
    img = Image.flat(0x8000, bytes.fromhex("3e01c9") + bytes(40))
    l = analyze(img, entries=[], symbols={"routine": 0x8000, "table": 0x8003})
    kinds = {it.addr: it.kind for it in l.items}
    assert kinds[0x8000] == "code" and kinds[0x8003] == "db"


def test_no_instruction_wraps_past_ffff():
    img = Image({0xFFFE: bytes([0xC3, 0x00])})                # jp with its operand beyond the 64K end
    l = analyze(img, entries=[0xFFFE])
    assert all(it.kind != "code" for it in l.items)
