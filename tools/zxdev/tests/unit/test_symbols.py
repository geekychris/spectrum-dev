import pytest

from zxdev.symbols import Symbols

MAP = """\
_main                           = $8CEB ; addr, public, , hello_c, code_compiler, hello.c:5
_helper                         = $8D00 ; addr, local, , hello_c, code_compiler, hello.c:20
l_main_00116                    = $8CF0 ; addr, local, , hello_c, code_compiler, hello.c:9
CONST_X                         = $0010 ; const, public, def, , ,
_bankfn                         = $0A0034 ; addr, public, , m, BANK_5, b.c:1
_bankhi                         = $0B2010 ; addr, public, , m, BANK_5_H, b.c:2
"""
SYM = """\
loop: EQU 0x9000
data  equ 0x9100
"""


@pytest.fixture
def syms(tmp_path):
    m = tmp_path / "a.map"
    m.write_text(MAP)
    s = tmp_path / "a.sym"
    s.write_text(SYM)
    sy = Symbols.load(m)
    sy.add_file(s)
    return sy


def test_parse_skips_constants(syms):
    assert syms.lookup("CONST_X") is None
    assert syms.lookup("main") == 0x8CEB       # underscore optional
    assert syms.lookup("_main") == 0x8CEB
    assert syms.lookup("loop") == 0x9000 and syms.lookup("data") == 0x9100
    assert len(syms) == 7


def test_missing_file_is_ignored(tmp_path):
    assert len(Symbols.load(tmp_path / "nope.map")) == 0


def test_public_wins_over_local(tmp_path):
    p = tmp_path / "x.map"
    p.write_text("_f = $8000 ; addr, public, , m, code, a.c:1\n_f = $9000 ; addr, local, , m, code, b.c:1\n")
    assert Symbols.load(p).lookup("f") == 0x8000


def test_resolve(syms):
    assert syms.resolve(0x1234) == 0x1234
    assert syms.resolve("main") == 0x8CEB
    assert syms.resolve("main+0x10") == 0x8CFB
    assert syms.resolve("main - 1") == 0x8CEA
    assert syms.resolve("$8000") == 0x8000
    assert syms.resolve("pc", {"PC": 0x4242}) == 0x4242
    assert syms.resolve("1234") == 1234
    with pytest.raises(ValueError, match="unknown symbol"):
        syms.resolve("zzz_nope")
    with pytest.raises(ValueError, match="64K"):
        syms.resolve(0x20000)


def test_banked(syms):
    assert syms.banked("main") is None
    assert syms.banked("bankfn") == 2 * 5 * 8192 + 0x34
    assert syms.banked("bankhi") == (2 * 5 + 1) * 8192 + 0x10
    assert syms.resolve("bankfn") == 0x34
    cpu, lin = syms.locate("bankfn+4")
    assert (cpu, lin) == (0x38, 2 * 5 * 8192 + 0x38)
    assert syms.locate("main") == (0x8CEB, None)


def test_name_of_prefers_named(syms):
    assert syms.name_of(0x8CEB) == "_main"
    assert syms.name_of(0x8CEE) == "_main+0x3"
    assert syms.name_of(0x8CF0) == "_main+0x5"      # l_ label loses to named symbol
    assert syms.name_of(0x10) is None


def test_search(syms):
    r = syms.search("^_(main|helper)$")
    assert [d["name"] for d in r] == ["_main", "_helper"]
    assert r[0]["hex"] == "$8CEB" and r[0]["scope"] == "public"
    assert len(syms.search("", limit=2)) == 2
