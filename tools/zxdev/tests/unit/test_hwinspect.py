import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from zxdev import hwinspect as h  # noqa: E402

IO = """ULA Data Bus value: FFH
Spectrum FE port: 1D
Spectrum 7FFD port: 1B

AY-3-8912 chip 0:

Selected register: 7
""" + "\n".join(f"{i:02X}:  {v:02X}" for i, v in enumerate(
    [0x1C, 0x01, 0, 0, 0, 0, 0x05, 0x38, 0x0F, 0x10, 0, 0x20, 0x03, 0x0E, 0xFF, 0xFF])) + "\n"


def test_parse_and_decode():
    p = h.parse_io_ports(IO)
    assert p["fe"] == 0x1D and p["p7ffd"] == 0x1B and len(p["ay"]) == 1
    fe = h.decode_fe(p["fe"])
    assert fe["border"] == 5 and fe["border_name"] == "cyan" and fe["ear"] and fe["mic"]
    pg = h.decode_7ffd(p["p7ffd"])
    assert pg == {"value": 0x1B, "ram_bank": 3, "screen": 7, "rom": 1, "paging_locked": False}


def test_ay_decode():
    r = h.inspect_spectrum(IO, "128k")
    a = r["ay"][0]
    assert a["channels"][0]["period"] == 0x11C and a["channels"][0]["tone"] and not a["channels"][0]["noise"]
    assert a["channels"][1]["envelope"] and a["noise_period"] == 5
    assert a["envelope"] == {"period": 0x0320, "shape": 14}
    assert r["paging"]["ram_bank"] == 3


def test_48k_has_no_paging_or_ay():
    r = h.inspect_spectrum(IO, "48k")
    assert "paging" not in r and "ay" not in r and r["ula"]["border"] == 5


def test_next():
    regs = {0x50 + i: (0xFF if i < 2 else 10 + i) for i in range(8)}
    r = h.inspect_next(lambda n: regs.get(n, 3 if n == 7 else 0),
                       lambda: bytes([10, 20, 0x11, 0x85, 0]) + bytes(5), turbo=28)
    assert r["mmu_slots"][0]["rom"] and r["mmu_slots"][2]["page"] == 12
    assert r["turbo"]["setting"] == "28 MHz"
    assert r["sprites"] == [{"index": 0, "x": 266, "y": 20, "pattern": 5, "visible": True,
                             "palette_offset": 1, "xmirror": False, "ymirror": False, "rotate": False}]
