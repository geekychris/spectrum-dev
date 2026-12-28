"""Whole-memory Z80/Z80N listing: code discovery, code/data split, xrefs, export.

``Image`` holds the bytes (one or more ranges). ``analyze`` classifies every
byte as code or data with the precedence manual region > execution trace >
static recursive descent > data, builds cross-references and names, and
returns a ``Listing``; ``export_sjasmplus`` turns that into assembler source
that assembles back to the same bytes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .annotations import Annotations
from .z80tables import Instr, decode

BUILTIN_NAMES = {   # 48K ROM entry points and I/O ports (names only, never emitted as labels in the image)
    0x0000: "ROM_RESET", 0x0008: "ROM_ERROR_1", 0x0010: "ROM_PRINT_A_1", 0x0018: "ROM_GET_CHAR",
    0x0020: "ROM_NEXT_CHAR", 0x0028: "ROM_CALCULATE", 0x0030: "ROM_BC_SPACES", 0x0038: "ROM_MASK_INT",
    0x0066: "ROM_NMI", 0x0D6B: "ROM_CLS", 0x1601: "ROM_CHAN_OPEN", 0x15EF: "ROM_OUT_SP_NO",
    0x229B: "ROM_BORDER", 0x22AA: "ROM_PIXEL_ADDR", 0x03B5: "ROM_BEEPER", 0x028E: "ROM_KEY_SCAN",
    0x09F4: "ROM_PRINT_OUT", 0x0C0A: "ROM_PO_MSG", 0x1B17: "ROM_STMT_RET",
}
PORT_NAMES = {0xFE: "PORT_ULA", 0x7FFD: "PORT_7FFD", 0xFFFD: "PORT_AY_REG", 0xBFFD: "PORT_AY_DATA",
              0x243B: "PORT_NEXTREG_SEL", 0x253B: "PORT_NEXTREG_DATA", 0x1F: "PORT_KEMPSTON"}
NEXTREGS = {0x00: "REG_MACHINE_ID", 0x01: "REG_CORE_VERSION", 0x02: "REG_RESET", 0x03: "REG_MACHINE_TYPE",
            0x07: "REG_TURBO", 0x15: "REG_SPRITE_LAYERS", 0x12: "REG_L2_ACTIVE_BANK",
            0x14: "REG_GLOBAL_TRANSPARENCY", 0x40: "REG_PAL_INDEX", 0x41: "REG_PAL_VALUE_8",
            0x43: "REG_PAL_CTRL", 0x50: "REG_MMU0", 0x51: "REG_MMU1", 0x52: "REG_MMU2",
            0x53: "REG_MMU3", 0x54: "REG_MMU4", 0x55: "REG_MMU5", 0x56: "REG_MMU6", 0x57: "REG_MMU7",
            0x69: "REG_DISPLAY_CTRL", 0x6B: "REG_TILEMAP_CTRL"}


class Image:
    """sparse memory: {start: bytes} ranges"""

    def __init__(self, ranges: dict[int, bytes] | None = None):
        self.ranges = dict(ranges or {})
        self.mem = bytearray(0x10000)
        self.has = bytearray(0x10000)
        for s, b in self.ranges.items():
            for i, v in enumerate(b):
                self.mem[(s + i) & 0xFFFF] = v
                self.has[(s + i) & 0xFFFF] = 1

    @classmethod
    def flat(cls, org: int, data: bytes) -> "Image":
        return cls({org: bytes(data)})

    def read(self, a: int) -> int:
        return self.mem[a & 0xFFFF]

    def present(self, a: int) -> bool:
        return 0 <= a <= 0xFFFF and bool(self.has[a])

    def blob(self) -> bytes:
        return b"".join(self.ranges[k] for k in sorted(self.ranges))

    def segments(self):
        """contiguous present runs as (start, end_exclusive)"""
        out, a = [], 0
        while a < 0x10000:
            if self.has[a]:
                s = a
                while a < 0x10000 and self.has[a]:
                    a += 1
                out.append((s, a))
            else:
                a += 1
        return out


@dataclass
class Item:
    addr: int
    kind: str                   # code | db | dw | text
    data: bytes
    instr: Instr | None = None
    source: str = ""            # manual | trace | static | '' (data)


@dataclass
class Listing:
    items: list[Item]
    labels: dict[int, str]
    xrefs: dict[int, list[dict]]
    comments: dict[int, str]
    image: Image
    z80n: bool
    equs: dict[int, str] = field(default_factory=dict)   # external names used by operands

    def namer(self, a):
        return self.labels.get(a) or self.equs.get(a)

    def lines(self) -> list[dict]:
        out = []
        for it in self.items:
            out.append({"addr": it.addr, "label": self.labels.get(it.addr), "kind": it.kind,
                        "bytes": it.data.hex(" ").upper(), "text": self.item_text(it),
                        "comment": self.comments.get(it.addr), "source": it.source,
                        "xrefs": len(self.xrefs.get(it.addr, [])),
                        "target": it.instr.target if it.instr and it.instr.target is not None else None})
        return out

    def item_text(self, it: Item) -> str:
        if it.kind == "code":
            return it.instr.text(self.namer)
        if it.kind == "text":
            return "defm " + _quote(it.data)
        if it.kind == "dw":
            return "dw " + ",".join(f"${it.data[i] | it.data[i + 1] << 8:04X}" for i in range(0, len(it.data), 2))
        return "db " + ",".join(f"${b:02X}" for b in it.data)


def _quote(b: bytes) -> str:
    return '"' + b.decode("ascii") + '"'


def _printable(b: int) -> bool:
    return 0x20 <= b < 0x7F and b not in (0x22, 0x5C)


_SYM_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")


def analyze(image: Image, entries=(), trace=(), ann: Annotations | None = None, symbols: dict | None = None,
            z80n: bool = False, trace_edges=(), rst_vectors: bool = True) -> Listing:
    """symbols: {name: addr} from the program map. trace: executed instruction start addresses.
    trace_edges: (from, to, 'call'|'jump') indirect transfers seen in the trace."""
    ann = ann or Annotations()
    symbols = {n: a for n, a in (symbols or {}).items() if _SYM_OK.match(n)}   # macro locals like 0>loop are not names
    owner: dict[int, int] = {}          # byte address -> start of the item owning it
    code: dict[int, tuple[Instr, str]] = {}
    manual_data: dict[int, str] = {}    # byte -> region type (data/text/word)

    def claim(ins: Instr, src: str) -> bool:
        if any(not image.present(ins.addr + i) or (ins.addr + i) in owner or (ins.addr + i) in manual_data
               for i in range(ins.length)):
            return False
        for i in range(ins.length):
            owner[ins.addr + i] = ins.addr
        code[ins.addr] = (ins, src)
        return True

    forced_code = []
    for r in ann.regions:
        for a in range(r["start"], r["end"]):
            if r["type"] != "code":
                manual_data[a] = r["type"]
        if r["type"] == "code":
            forced_code.append(r)
    dec = lambda a: decode(image.read, a, z80n)

    def walk(start: int, src: str, lo=0, hi=0x10000, speculative=False) -> bool:
        """Recursive descent from start. A speculative walk (from a symbol that might be data) is kept
        only if every path ends cleanly (RET/JP/JR, or joins known code): bytes that do not decode,
        overlaps, running off the image or into a long run of 00s throw the whole walk away."""
        work, claimed, ok = [start], [], True
        while work:
            a = work.pop()
            nops = 0
            while True:
                if not (lo <= a < hi and image.present(a)):
                    ok = ok and a in code            # ran off the image: only fine if it joins known code
                    break
                if a in code:
                    break
                if a in owner:
                    ok = False
                    break
                ins = dec(a)
                if ins.is_db or a + ins.length > 0x10000 or not claim(ins, src):
                    ok = False
                    break
                claimed.append(ins.addr)
                nops = nops + 1 if ins.data == b"\x00" else 0
                if nops >= 16:                       # 00 00 00 ...: padding or data, not code
                    for _ in range(nops):
                        k = claimed.pop()
                        for i in range(code[k][0].length):
                            owner.pop(k + i, None)
                        del code[k]
                    ok = ok and not speculative
                    break
                if ins.flow in ("jp", "jr", "call", "djnz", "rst") and ins.target is not None:
                    if src != "trace" and image.present(ins.target):
                        work.append(ins.target)
                    elif speculative and ins.flow in ("jp", "jr", "djnz") and not image.present(ins.target):
                        ok = False
                if ins.flow == "ret" and not ins.cond:      # HALT resumes at the next instruction
                    break
                if ins.flow in ("jp", "jr", "jpind") and not ins.cond:
                    break
                a += ins.length
        if speculative and not ok:
            for k in claimed:
                if k in code:
                    for i in range(code[k][0].length):
                        owner.pop(k + i, None)
                    del code[k]
        return ok

    for r in forced_code:
        walk(r["start"], "manual", r["start"], r["end"])
    for pc in sorted(set(trace)):
        if image.present(pc) and pc not in code and pc not in owner:
            ins = dec(pc)
            if not ins.is_db:
                claim(ins, "trace")
    for h in sorted(set(list(entries) + list(ann.entries))):
        walk(h, "static")
    weak = [v for k, v in (symbols or {}).items() if image.present(v)]
    if rst_vectors:
        weak += [v for v in range(0, 0x40, 8) if image.present(v)]
    for h in sorted(set(weak)):                    # symbols may label data: only keep what decodes cleanly
        if h not in code and h not in owner:
            walk(h, "static", speculative=True)

    # ---- data items -----------------------------------------------------
    items: list[Item] = []
    xrefs: dict[int, list[dict]] = {}

    def xref(to, frm, kind):
        xrefs.setdefault(to, []).append({"from": frm, "kind": kind})

    for a, (ins, src) in code.items():
        if ins.target is not None and ins.flow:
            xref(ins.target, a, {"call": "call", "rst": "call", "jp": "jp", "jr": "jr", "djnz": "jr"}[ins.flow])
        if ins.mem:
            xref(ins.mem[0], a, "read" if ins.mem[1] == "r" else "write")
        elif ins.imm16 is not None and image.present(ins.imm16):
            xref(ins.imm16, a, "ptr")
    for frm, to, kind in trace_edges:
        xref(to, frm, "dyn-call" if kind == "call" else "dyn-jump")

    label_at: dict[int, str] = {}
    reserve = set(ann.labels.values())
    for n, v in (symbols or {}).items():
        if image.present(v) and v not in label_at and n not in reserve:
            label_at[v] = n
    for a, n in ann.labels.items():
        label_at[a] = n
    split = set(label_at) | {t for t in xrefs if image.present(t)}
    for t in xrefs:
        if image.present(t) and t not in label_at:
            label_at[t] = f"L_{t:04X}"
    comments = dict(ann.comments)

    for s, e in image.segments():
        a = s
        while a < e:
            if a in code:
                ins, src = code[a]
                items.append(Item(a, "code", ins.data, ins, src))
                a += ins.length
                continue
            rt = manual_data.get(a, "data")
            b = a
            while b < e and b not in code and b not in owner and manual_data.get(b, "data") == rt \
                    and (b == a or b not in split):
                b += 1
            if b == a:                     # inside an instruction we cannot split (should not happen)
                b = a + 1
            _emit_data(items, image, a, b, rt, split)
            a = b
    equs: dict[int, str] = {}
    for it in items:
        ins = it.instr
        if ins and ins.addr_operand is not None and not image.present(ins.addr_operand):
            v = ins.addr_operand
            nm = BUILTIN_NAMES.get(v)
            if nm and (ins.flow in ("call", "jp", "rst") or ins.mem):
                equs[v] = nm
    return Listing(items, label_at, {k: sorted(v, key=lambda x: x["from"]) for k, v in xrefs.items()},
                   comments, image, z80n, equs)


def _emit_data(items, image, a, b, rt, split):
    """split [a,b) into text / dw / db items"""
    while a < b:
        if rt in ("data", "text"):
            n = a
            while n < b and n - a < 64 and _printable(image.read(n)) and (n == a or n not in split):
                n += 1                       # (sjasmplus allows 128 bytes per DEFM line)
            varied = len({image.read(i) for i in range(a, n)}) >= 3     # 8888888 is fill, not text
            if (n - a >= 4 and varied) or (rt == "text" and n > a):
                items.append(Item(a, "text", bytes(image.read(i) for i in range(a, n))))
                a = n
                continue
        if rt == "word" and b - a >= 2:
            n = min(b, a + 16) & ~1 if (b - a) >= 2 else a + 1
            n = a + ((min(b - a, 16)) // 2) * 2
            items.append(Item(a, "dw", bytes(image.read(i) for i in range(a, n))))
            a = n
            continue
        n = a + 1
        while n < b and n - a < 8 and n not in split and not _printable(image.read(n)):
            n += 1
        items.append(Item(a, "db", bytes(image.read(i) for i in range(a, n))))
        a = n


def export_sjasmplus(lst: Listing, title: str = "") -> str:
    """sjasmplus source assembling to the image's bytes (one ORG per contiguous range)."""
    out = [f"; generated by zxdev disassembler{' - ' + title if title else ''}"]
    out.append("    DEVICE ZXSPECTRUMNEXT" if lst.z80n else "    DEVICE ZXSPECTRUM48")
    for a, n in sorted(lst.equs.items()):
        out.append(f"{n} EQU ${a:04X}")
    # a label inside an instruction (a 16-bit constant that points there, hello48's ld hl,$8085)
    # has no line of its own: give it its value
    starts = {it.addr for it in lst.items}
    for a, n in sorted(lst.labels.items()):
        if a not in starts and lst.image.present(a):
            out.append(f"{n} EQU ${a:04X}")
    prev_end = None
    for it in lst.items:
        if prev_end != it.addr:
            out.append(f"    ORG ${it.addr:04X}")
        lab = lst.labels.get(it.addr)
        if lab:
            out.append(f"{lab}:")
        cm = lst.comments.get(it.addr)
        out.append(f"    {lst.item_text(it)}" + (f"    ; {cm}" if cm else ""))
        prev_end = it.addr + len(it.data)
    return "\n".join(out) + "\n"


def indirect_edges(ring, read, z80n: bool = False) -> set:
    """(from, to, 'jump') for JP (HL)/(IX)/(IY) taken in a PC trace (consecutive PCs, oldest first)"""
    out = set()
    for p, q in zip(ring, ring[1:]):
        ins = decode(read, p, z80n)
        if ins.flow == "jpind" and q != (p + ins.length) & 0xFFFF:
            out.add((p, q, "jump"))
    return out
