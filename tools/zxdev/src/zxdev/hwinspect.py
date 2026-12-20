"""Hardware inspectors: ULA/paging/AY (48K/128K, from ZRCP ``get-io-ports``) and
Spectrum Next NextRegs (MMU, Layer 2, sprites, copper, turbo).

Parsers are pure functions over text/ints so they can be unit-tested.
"""
from __future__ import annotations

import re

COLORS = ("black", "blue", "red", "magenta", "green", "cyan", "yellow", "white")


def parse_io_ports(text: str) -> dict:
    """ZRCP get-io-ports -> {"fe": int|None, "p7ffd": int|None, "ay": [ {regs:[16], selected:int} ]}"""
    out: dict = {"fe": None, "p7ffd": None, "ay": []}
    m = re.search(r"Spectrum FE port:\s*([0-9A-Fa-f]{2})", text)
    if m:
        out["fe"] = int(m.group(1), 16)
    m = re.search(r"Spectrum 7FFD port:\s*([0-9A-Fa-f]{2})", text)
    if m:
        out["p7ffd"] = int(m.group(1), 16)
    for blk in re.split(r"(?=AY-3-8912 chip \d+:)", text):
        if not blk.startswith("AY-3-8912"):
            continue
        sel = re.search(r"Selected register:\s*(\d+)", blk)
        regs = [int(v, 16) for _, v in re.findall(r"^([0-9A-Fa-f]{2}):\s+([0-9A-Fa-f]{2})\s*$", blk, re.M)]
        if len(regs) >= 16:
            out["ay"].append({"selected": int(sel.group(1)) if sel else 0, "regs": regs[:16]})
    return out


def decode_fe(v: int) -> dict:
    return {"value": v, "border": v & 7, "border_name": COLORS[v & 7], "mic": bool(v & 8), "ear": bool(v & 16)}


def decode_7ffd(v: int) -> dict:
    return {"value": v, "ram_bank": v & 7, "screen": 7 if v & 8 else 5, "rom": (v >> 4) & 1,
            "paging_locked": bool(v & 32)}


def decode_ay(regs: list[int], clock: int = 1773400) -> dict:
    """tone/noise/mixer/envelope/volume of one AY-3-8912"""
    mix = regs[7]
    chans = []
    for i, name in enumerate("ABC"):
        period = regs[2 * i] | (regs[2 * i + 1] & 15) << 8
        vol = regs[8 + i]
        chans.append({"channel": name, "period": period,
                      "hz": round(clock / (16 * period), 1) if period else None,
                      "tone": not (mix >> i) & 1, "noise": not (mix >> (3 + i)) & 1,
                      "volume": vol & 15, "envelope": bool(vol & 16)})
    env = regs[11] | regs[12] << 8
    return {"channels": chans, "noise_period": regs[6] & 31, "mixer": mix,
            "envelope": {"period": env, "shape": regs[13] & 15}, "regs": regs}


def inspect_spectrum(io_text: str, machine: str = "48k") -> dict:
    p = parse_io_ports(io_text)
    out = {"machine": machine, "kind": "spectrum",
           "ula": decode_fe(p["fe"]) if p["fe"] is not None else None,
           "note": "FE shows the last value written to port $FE (border bits 0-2)"}
    if machine not in ("16k", "48k", "48k+"):
        out["paging"] = decode_7ffd(p["p7ffd"]) if p["p7ffd"] is not None else None
        out["ay"] = [decode_ay(c["regs"]) | {"selected": c["selected"]} for c in p["ay"]]
    return out


NEXT_REGS = {
    "machine": (0x00, 0x01, 0x02, 0x03, 0x07, 0x08, 0x09),
    "mmu": tuple(range(0x50, 0x58)),
    "layer2": (0x12, 0x13, 0x14, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x70, 0x71, 0x43, 0x4A),
    "sprites": (0x15, 0x34, 0x4B, 0x09),
    "copper": (0x60, 0x61, 0x62, 0x63, 0x64, 0x1E, 0x1F),
    "dma_ctc": (0x06, 0xC0, 0xC4, 0xCC, 0xD8),
}
TURBO = {0: "3.5 MHz", 1: "7 MHz", 2: "14 MHz", 3: "28 MHz"}


def decode_sprite(b: bytes) -> dict:
    """one 5-byte sprite attribute record"""
    x = b[0] | (b[2] & 1) << 8
    y = b[1] | (b[4] & 1) << 8 if len(b) > 4 else b[1]
    return {"x": x, "y": y, "pattern": b[3] & 63, "visible": bool(b[3] & 0x80),
            "palette_offset": b[2] >> 4, "xmirror": bool(b[2] & 8), "ymirror": bool(b[2] & 4),
            "rotate": bool(b[2] & 2)}


def inspect_next(read_reg, read_sprites=None, turbo=None) -> dict:
    """read_reg(n) -> int; read_sprites() -> 640 bytes (128 x 5) or None"""
    groups = {}
    for g, regs in NEXT_REGS.items():
        groups[g] = {f"{r:02X}": read_reg(r) for r in regs}
    mmu = [read_reg(0x50 + i) for i in range(8)]
    r07 = groups["machine"]["07"]
    out = {"kind": "next", "regs": groups,
           "mmu_slots": [{"slot": i, "page": p, "cpu": f"${i * 0x2000:04X}-${i * 0x2000 + 0x1FFF:04X}",
                          "rom": p == 0xFF} for i, p in enumerate(mmu)],
           "layer2": {"enabled": None, "active_bank": groups["layer2"]["12"],
                      "shadow_bank": groups["layer2"]["13"], "scroll_x": groups["layer2"]["16"],
                      "scroll_y": groups["layer2"]["17"], "mode": (groups["layer2"]["70"] >> 4) & 3,
                      "fallback_colour": groups["layer2"]["4A"]},
           "turbo": {"nextreg_07": r07, "setting": TURBO.get(r07 & 3), "mhz_reported": turbo}}
    if read_sprites:
        raw = read_sprites()
        out["sprites"] = [{"index": i, **decode_sprite(raw[i * 5:i * 5 + 5])}
                          for i in range(len(raw) // 5) if raw[i * 5 + 3] & 0x80][:64]
    return out
