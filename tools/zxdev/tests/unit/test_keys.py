import pytest

from zxdev import keys


def test_parse_aliases_and_prefixes():
    assert keys.parse("shift+z") == ["CAPS", "Z"]
    assert keys.parse("ss") == ["SYM"]
    assert keys.parse("return") == ["ENTER"]
    assert keys.parse("up fire") == ["J:UP", "J:FIRE"]
    assert keys.parse("J:l") == ["J:LEFT"]
    assert keys.parse(["Q", "O"]) == ["Q", "O"]
    assert keys.parse("del") == ["N:DELETE"]


def test_parse_unknown_raises():
    with pytest.raises(ValueError):
        keys.parse("nonsense")
    with pytest.raises(ValueError):
        keys.parse("J:x")


def test_ports_hex_idle_and_keys():
    assert keys.ports_hex([]) == "1f" * 8 + "00"
    # Z = row 0 bit 1 -> 0x1F & ~0x02
    assert keys.ports_hex(["Z"]) == "1d" + "1f" * 7 + "00"
    # SPACE = row 7 bit 0
    assert keys.ports_hex(["SPACE"]).startswith("1f" * 7 + "1e")
    # joystick: UP bit 3, FIRE bit 4
    assert keys.ports_hex(["J:UP", "J:FIRE"]).endswith("18")


def test_ports_hex_next_key_presses_combo():
    h = keys.ports_hex(["N:CURSOR_UP"])  # CAPS + 7
    assert h[0:2] == "1e"            # CAPS: row 0 bit 0
    assert h[8:10] == "17"           # 7: row 4 (EFFE) bit 3


def test_next_ext_bits():
    assert keys.next_ext([]) == (0, 0)
    assert keys.next_ext(["N:SEMICOLON"]) == (0x80, 0)
    assert keys.next_ext(["N:EXTEND", "N:DELETE", "N:CURSOR_RIGHT"]) == (0x01, 0x81)


def test_chord_for_char():
    assert keys.chord_for_char("a") == ["A"]
    assert keys.chord_for_char("A") == ["CAPS", "A"]
    assert keys.chord_for_char("5") == ["5"]
    assert keys.chord_for_char(" ") == ["SPACE"]
    assert keys.chord_for_char('"') == ["SYM", "P"]
    assert keys.chord_for_char("\n") == ["ENTER"]
    with pytest.raises(ValueError):
        keys.chord_for_char("~")
