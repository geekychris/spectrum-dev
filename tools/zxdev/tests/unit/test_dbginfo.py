from pathlib import Path

from zxdev.dbginfo import DebugInfo

FIX = Path(__file__).parent / "fixtures"


def test_lines_and_functions():
    d = DebugInfo.load(FIX / "mini.map")
    assert d.line_at(0x8000) == ("m.c", 3)
    assert d.line_at(0x8006) == ("m.c", 4)
    assert d.line_str(0x8009) == "m.c:5"
    assert d.line_at(0x8021) == ("m.c", 10)
    assert d.function_at(0x8022)[0] == "_fib"
    assert d.fn_of(0x8040) == "_helper"
    assert d.addrs_of("m.c", 11) == [0x8026]
    assert d.addrs_of("src/m.c", 4) == [0x8004]
    assert d.asm_files() == ["helper.asm"]
    assert d.globals["_counter"] == 0x9000


def test_unknown_pc():
    d = DebugInfo.load(FIX / "mini.map")
    assert d.line_at(0x0100) is None
    assert d.line_at(0x9000) is None
    assert not DebugInfo.load(FIX / "nope.map")


def test_sld(tmp_path):
    """real sjasmplus 1.24 --sld output"""
    p = tmp_path / "a.sld"
    p.write_text("|SLD.data.version|1\n"
                 "a.asm|1||0|-1|-1|Z|pages.size:16384,pages.count:4,slots.count:4,slots.adr:0,16384,32768,49152\n"
                 "a.asm|3||0|2|32768|F|start\na.asm|3||0|2|32768|L|,start,,+used\na.asm|3||0|2|32768|T|\n"
                 "a.asm|4||0|2|32770|T|\na.asm|5||0|2|32773|T|\n"
                 "a.asm|6||0|2|32775|F|sub\na.asm|6||0|2|32775|T|\na.asm|7||0|2|32776|T|\n")
    d = DebugInfo.load(p)
    assert d.line_at(32771) == ("a.asm", 3 + 1)
    assert d.fn_of(32776) == "sub" and d.fn_of(32771) == "start"
    assert d.addrs_of("a.asm", 6) == [32775]


def test_z88dk_scoped_line_symbols(tmp_path):
    """zcc -debug on z88dk 2.3+ (sha-1ead955, sha-a12bc07) writes file::function::scope::?:line"""
    m = tmp_path / "s.map"
    m.write_text(
        "_fib                            = $88C2 ; addr, public, , src_main_c, code_compiler, main.c::x::0::142:20\n"
        "__C_LINE_20_main_2ec_3a_3ax_3a_3a0_3a_3a142 = $88C2 ; addr, local, , src_main_c, code_compiler, main.c::x::0::142:20\n"
        "__C_LINE_24_main_2ec_3a_3ax_3a_3a10000_3a_3a142 = $88D8 ; addr, local, , src_main_c, code_compiler, main.c::x::10000::142:24\n")
    d = DebugInfo.load(m)
    assert d.addrs_of("main.c", 24) == [0x88D8]
    assert d.line_at(0x88C2) == ("main.c", 20)
    assert d.fn_of(0x88D8) == "_fib"
