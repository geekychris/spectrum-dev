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
    p = tmp_path / "a.sld"
    p.write_text("|SLD.data.version|0\nmain.asm|3|0|0|32768|T|\nmain.asm|4|0|0|32771|T|\n")
    d = DebugInfo.load(p)
    assert d.line_at(32771) == ("main.asm", 4)
