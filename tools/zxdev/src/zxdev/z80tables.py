"""Z80 / Z80N instruction decoder (table driven, sjasmplus syntax).

``decode(read, addr, z80n=False)`` -> ``Instr``. ``read(a)`` returns the byte at ``a``.

Undocumented/redundant encodings (IXH/IXL forms, DDCB register copies, ED NOP
slots, a DD/FD prefix that changes nothing) are not decoded as instructions:
they come back as a one-byte ``db`` (``undoc=True`` when the bytes are a
recognised undocumented form), so the listing stays byte-identical when
re-assembled. Z80N ED opcodes decode only with ``z80n=True``.

Templates use ``{A}`` for a 16-bit address/immediate, ``{N}`` for an 8-bit
immediate and ``{D}`` for an index displacement; ``Instr.text(namer)`` fills them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

R = ["b", "c", "d", "e", "h", "l", "(hl)", "a"]
RP = ["bc", "de", "hl", "sp"]
RP2 = ["bc", "de", "hl", "af"]
CC = ["nz", "z", "nc", "c", "po", "pe", "p", "m"]
ALU = ["add a,", "adc a,", "sub ", "sbc a,", "and ", "xor ", "or ", "cp "]
ROT = ["rlc", "rrc", "rl", "rr", "sla", "sra", "sll", "srl"]
BLI = [["ldi", "ldd", "ldir", "lddr"], ["cpi", "cpd", "cpir", "cpdr"],
       ["ini", "ind", "inir", "indr"], ["outi", "outd", "otir", "otdr"]]

# Z80N: ED opcode -> (template, operand bytes: '' | 'N' | 'NN' | 'N,N' | 'BE16')
Z80N = {
    0x23: ("swapnib", ""), 0x24: ("mirror a", ""), 0x27: ("test {N}", "N"),
    0x28: ("bsla de,b", ""), 0x29: ("bsra de,b", ""), 0x2A: ("bsrl de,b", ""),
    0x2B: ("bsrf de,b", ""), 0x2C: ("brlc de,b", ""), 0x30: ("mul d,e", ""),
    0x31: ("add hl,a", ""), 0x32: ("add de,a", ""), 0x33: ("add bc,a", ""),
    0x34: ("add hl,{A}", "NN"), 0x35: ("add de,{A}", "NN"), 0x36: ("add bc,{A}", "NN"),
    0x8A: ("push {A}", "BE16"), 0x90: ("outinb", ""), 0x91: ("nextreg {N},{N2}", "N,N"),
    0x92: ("nextreg {N},a", "N"), 0x93: ("pixeldn", ""), 0x94: ("pixelad", ""),
    0x95: ("setae", ""), 0x98: ("jp (c)", ""), 0xA4: ("ldix", ""), 0xA5: ("ldws", ""),
    0xAC: ("lddx", ""), 0xB4: ("ldirx", ""), 0xB7: ("ldpirx", ""), 0xBC: ("lddrx", ""),
}


@dataclass
class Instr:
    addr: int
    data: bytes
    tmpl: str                      # e.g. "ld a,({A})"
    flow: str = ""                 # '' | jp | jr | call | ret | rst | halt | djnz | jpind
    cond: bool = False             # conditional flow
    target: int | None = None      # branch/call/rst target
    mem: tuple | None = None       # (address, 'r'|'w') for ld a,(nn) etc.
    imm16: int | None = None       # a 16-bit immediate that may be an address
    undoc: bool = False
    is_db: bool = False
    # operand values for re-encoding
    ops: dict = field(default_factory=dict)

    @property
    def length(self):
        return len(self.data)

    @property
    def addr_operand(self):
        """the value that fills {A}, if any"""
        return self.target if self.target is not None else (self.mem[0] if self.mem else self.imm16)

    def text(self, namer=None) -> str:
        """assembly text; namer(addr)->label|None names {A}"""
        if self.is_db:
            return "db " + ",".join(f"${b:02X}" for b in self.data)
        a = self.addr_operand
        s = self.tmpl
        if "{A}" in s:
            nm = namer(a) if namer else None
            s = s.replace("{A}", nm if nm else f"${a:04X}")
        if "{N}" in s:
            s = s.replace("{N}", f"${self.ops['n']:02X}")
        if "{N2}" in s:
            s = s.replace("{N2}", f"${self.ops['n2']:02X}")
        if "{D}" in s:
            d = self.ops["d"]
            s = s.replace("{D}", f"+${d:02X}" if d < 128 else f"-${256 - d:02X}")
        return s


def _db(addr, read, n=1, undoc=False):
    return Instr(addr, bytes(read(addr + i) & 0xFF for i in range(n)), "", is_db=True, undoc=undoc)


def _w(read, a):
    return read(a) | read(a + 1) << 8


def decode(read, addr: int, z80n: bool = False) -> Instr:
    addr &= 0xFFFF
    b0 = read(addr)
    if b0 in (0xDD, 0xFD):
        return _decode_idx(read, addr, "ix" if b0 == 0xDD else "iy")
    if b0 == 0xED:
        return _decode_ed(read, addr, z80n)
    if b0 == 0xCB:
        op = read(addr + 1)
        x, y, z = op >> 6, op >> 3 & 7, op & 7
        if x == 0 and y == 6:   # sll: undocumented
            return _db(addr, read, 2, True)
        t = f"{ROT[y]} {R[z]}" if x == 0 else f"{('bit', 'res', 'set')[x - 1]} {y},{R[z]}"
        return Instr(addr, bytes([0xCB, op]), t)
    return _base(read, addr, None)


def _base(read, addr, idx):
    """unprefixed (idx None) or DD/FD-prefixed decoding of a base-table opcode."""
    o = 0 if idx is None else 1            # prefix length
    op = read(addr + o)
    x, y, z, p, q = op >> 6, op >> 3 & 7, op & 7, op >> 4 & 3, op >> 3 & 1
    used = [False]
    dd = [None]
    n = o + 1                              # bytes consumed so far

    def hl():
        if idx:
            used[0] = True
            return idx
        return "hl"

    def r(i, other_is_mem=False):
        """register name; with idx, (hl) -> (ix+d), h/l -> ixh/ixl (rejected)"""
        nonlocal n
        if i == 6:
            if idx:
                used[0] = True
                if dd[0] is None:
                    dd[0] = read(addr + n)
                    n += 1
                return f"({idx}{{D}})"
            return "(hl)"
        if idx and i in (4, 5) and not other_is_mem:
            raise _Undoc()
        return R[i]

    def imm8():
        nonlocal n
        v = read(addr + n)
        n += 1
        return v

    def imm16():
        nonlocal n
        v = _w(read, addr + n)
        n += 2
        return v

    fl, cond, tgt, mem, i16, ops = "", False, None, None, None, {}
    try:
        if x == 0:
            if z == 0:
                if y == 0:
                    t = "nop"
                elif y == 1:
                    t = "ex af,af'"
                else:
                    d = imm8()
                    tgt = (addr + n + (d - 256 if d >= 128 else d)) & 0xFFFF
                    fl = "djnz" if y == 2 else "jr"
                    cond = y > 3
                    t = ("djnz {A}" if y == 2 else "jr {A}" if y == 3 else f"jr {CC[y - 4]},{{A}}")
            elif z == 1:
                if q == 0:
                    rp = hl() if p == 2 else RP[p]
                    i16 = imm16()
                    t = f"ld {rp},{{A}}"
                else:
                    t = f"add {hl()},{hl() if p == 2 else RP[p]}"
            elif z == 2:
                if y < 4:
                    t = ("ld (bc),a", "ld a,(bc)", "ld (de),a", "ld a,(de)")[y]
                else:
                    a = imm16()
                    h = hl() if y < 6 else "hl"
                    mem = (a, "w" if y in (4, 6) else "r")
                    t = ("ld ({A}),%s" % h, "ld %s,({A})" % h, "ld ({A}),a", "ld a,({A})")[y - 4]
            elif z == 3:
                rp = hl() if p == 2 else RP[p]
                t = f"{'inc' if q == 0 else 'dec'} {rp}"
            elif z in (4, 5):
                t = f"{'inc' if z == 4 else 'dec'} {r(y)}"
            elif z == 6:
                dst = r(y)
                ops["n"] = imm8()
                t = f"ld {dst},{{N}}"
            else:
                t = ("rlca", "rrca", "rla", "rra", "daa", "cpl", "scf", "ccf")[y]
        elif x == 1:
            if op == 0x76:
                t, fl = "halt", "halt"
            elif y == 6 or z == 6:
                # one side is (hl)/(ix+d); the other register is never ixh/ixl
                a_ = r(y, other_is_mem=(z == 6)) if y != 6 else r(6)
                b_ = r(z, other_is_mem=(y == 6)) if z != 6 else r(6)
                t = f"ld {a_},{b_}"
            else:
                t = f"ld {r(y)},{r(z)}"
        elif x == 2:
            t = f"{ALU[y]}{r(z)}"
        else:
            if z == 0:
                t, fl, cond = f"ret {CC[y]}", "ret", True
            elif z == 1:
                if q == 0:
                    t = f"pop {hl() if p == 2 else RP2[p]}"
                else:
                    t = ("ret", "exx", "jp ({H})", "ld sp,{H}")[p]
                    if "{H}" in t:
                        t = t.replace("{H}", hl())
                    if p == 0:
                        fl = "ret"
                    if p == 2:
                        fl = "jpind"
            elif z == 2:
                tgt = imm16()
                t, fl, cond = f"jp {CC[y]},{{A}}", "jp", True
            elif z == 3:
                if y == 0:
                    tgt = imm16()
                    t, fl = "jp {A}", "jp"
                elif y == 1:                       # CB prefix (DD CB handled by caller)
                    raise _Undoc()
                elif y == 2:
                    ops["n"] = imm8()
                    t = "out ({N}),a"
                elif y == 3:
                    ops["n"] = imm8()
                    t = "in a,({N})"
                elif y == 4:
                    t = f"ex (sp),{hl()}"
                elif y == 5:
                    t = "ex de,hl"
                elif y == 6:
                    t = "di"
                else:
                    t = "ei"
            elif z == 4:
                tgt = imm16()
                t, fl, cond = f"call {CC[y]},{{A}}", "call", True
            elif z == 5:
                if q == 0:
                    t = f"push {hl() if p == 2 else RP2[p]}"
                elif p == 0:
                    tgt = imm16()
                    t, fl = "call {A}", "call"
                else:
                    raise _Undoc()                  # DD / ED / FD prefix chain
            elif z == 6:
                ops["n"] = imm8()
                t = f"{ALU[y]}{{N}}"
            else:
                tgt, fl, t = y * 8, "rst", f"rst ${y * 8:02X}"
    except _Undoc:
        return _db(addr, read, 1, True) if idx is None else _db(addr, read, 1)
    if idx and not used[0]:
        return _db(addr, read, 1)           # prefix that changes nothing: keep as data
    if dd[0] is not None:
        ops["d"] = dd[0]
    ins = Instr(addr, bytes(read(addr + i) & 0xFF for i in range(n)), t, fl, cond, tgt, mem, i16,
                ops=ops)
    return ins


class _Undoc(Exception):
    pass


def _decode_idx(read, addr, idx):
    if read(addr + 1) == 0xCB:
        d, op = read(addr + 2), read(addr + 3)
        x, y, z = op >> 6, op >> 3 & 7, op & 7
        if z != 6 or (x == 0 and y == 6):
            return _db(addr, read, 4, True)
        t = (f"{ROT[y]} ({idx}{{D}})" if x == 0 else
             f"{('bit', 'res', 'set')[x - 1]} {y},({idx}{{D}})")
        return Instr(addr, bytes([read(addr), 0xCB, d, op]), t, ops={"d": d})
    return _base(read, addr, idx)


def _decode_ed(read, addr, z80n):
    op = read(addr + 1)
    if z80n and op in Z80N:
        t, shape = Z80N[op]
        ops, i16, n = {}, None, 2
        if shape == "N":
            ops["n"] = read(addr + 2); n = 3
        elif shape == "N,N":
            ops["n"], ops["n2"] = read(addr + 2), read(addr + 3); n = 4
        elif shape == "NN":
            i16 = _w(read, addr + 2); n = 4
        elif shape == "BE16":
            i16 = read(addr + 2) << 8 | read(addr + 3); n = 4
        flow = "jpind" if op == 0x98 else ""
        return Instr(addr, bytes(read(addr + i) for i in range(n)), t, flow, imm16=i16, ops=ops)
    x, y, z, p, q = op >> 6, op >> 3 & 7, op & 7, op >> 4 & 3, op >> 3 & 1
    two = lambda t, **k: Instr(addr, bytes([0xED, op]), t, **k)
    if x == 1:
        if z == 0:
            return _db(addr, read, 2, True) if y == 6 else two(f"in {R[y]},(c)")
        if z == 1:
            return _db(addr, read, 2, True) if y == 6 else two(f"out (c),{R[y]}")
        if z == 2:
            return two(f"{'sbc' if q == 0 else 'adc'} hl,{RP[p]}")
        if z == 3:
            a = _w(read, addr + 2)
            ins = Instr(addr, bytes([0xED, op, read(addr + 2), read(addr + 3)]),
                        f"ld ({{A}}),{RP[p]}" if q == 0 else f"ld {RP[p]},({{A}})",
                        mem=(a, "w" if q == 0 else "r"))
            return ins
        if z == 4:
            return two("neg") if y == 0 else _db(addr, read, 2, True)
        if z == 5:
            if y == 0:
                return two("retn", flow="ret")
            if y == 1:
                return two("reti", flow="ret")
            return _db(addr, read, 2, True)
        if z == 6:
            return two(f"im {(0, 0, 1, 2, 0, 0, 1, 2)[y]}") if y in (0, 2, 3) else _db(addr, read, 2, True)
        if y < 4:
            return two(("ld i,a", "ld r,a", "ld a,i", "ld a,r")[y])
        if y in (4, 5):
            return two(("rrd", "rld")[y - 4])
        return _db(addr, read, 2, True)
    if x == 2 and y >= 4 and z < 4:
        return two(BLI[z][y - 4])
    return _db(addr, read, 2, True)
