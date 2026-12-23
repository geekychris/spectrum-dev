"""Source-level debug info: address <-> (file, line) tables and function ranges.

Sources:
  * z88dk ``.map`` built with ``zcc -debug``: ``__C_LINE_<n>_<module>`` /
    ``__ASM_LINE_<n>_<module>`` marker symbols whose last field is ``file:line``;
    functions are the ``addr`` symbols in a code section (range = up to the next).
  * sjasmplus ``--sld`` (source level debugging) files: ``file|line|defline|page|value|type|data``
    rows of type ``T`` (instruction) give asm line addresses; ``L`` rows are labels.
"""
from __future__ import annotations

import bisect
import re
from pathlib import Path

_MAP = re.compile(r"^(\S+)\s*=\s*\$([0-9A-Fa-f]+)\s*;\s*(.*)$")


class DebugInfo:
    def __init__(self):
        self.lines: dict[int, tuple[str, int]] = {}      # addr -> (file, line)
        self.by_line: dict[tuple[str, int], list[int]] = {}
        self.funcs: list[tuple[int, str]] = []            # sorted (addr, name)
        self.func_end: dict[str, int] = {}
        self.globals: dict[str, int] = {}                 # data symbols -> addr
        self.files: set[str] = set()
        self._addrs: list[int] = []

    def __bool__(self):
        return bool(self.lines)

    @classmethod
    def load(cls, *paths) -> "DebugInfo":
        d = cls()
        for p in paths:
            p = Path(p)
            if not p.exists():
                continue
            if p.suffix == ".sld":
                d._add_sld(p.read_text(errors="replace"))
            else:
                d._add_map(p.read_text(errors="replace"))
        d._finish()
        return d

    def _add_line(self, addr, file, line):
        self.lines.setdefault(addr, (file, line))
        self.files.add(file)

    def _add_map(self, text: str):
        code = []
        for ln in text.splitlines():
            m = _MAP.match(ln)
            if not m:
                continue
            name, addr = m.group(1), int(m.group(2), 16)
            f = [x.strip() for x in m.group(3).split(",")] + [""] * 6
            kind, scope, section, src = f[0], f[1], f[4], f[5]
            if kind != "addr":
                continue
            if name.startswith(("__C_LINE_", "__ASM_LINE_")):
                # "main.c:24", or (z88dk 2.3+, zcc -debug) "main.c::fib::10000::142:24":
                # file::function::scope level::?:line
                mm = re.match(r"(.+?)(?:::.*)?:(\d+)$", src)
                if mm:
                    self._add_line(addr & 0xFFFF, mm.group(1), int(mm.group(2)))
                continue
            if not section or name.startswith(("l_", "i_", "__")) or name[:1].isdigit():
                continue
            if section.startswith(("code", "CODE")) or section in ("code_compiler", "code_user"):
                code.append((addr & 0xFFFF, name))
            elif section.startswith(("data", "bss", "BSS", "DATA", "rodata")):
                self.globals[name] = addr & 0xFFFF
        self.funcs += code

    def _add_sld(self, text: str):
        """sjasmplus --sld: file|line|defFile|defLine|page|value|type|data
        (type T = code line, F = function label, L = label, Z = device info)"""
        for ln in text.splitlines():
            p = ln.split("|")
            if len(p) < 7 or p[6] not in ("T", "F"):
                continue
            try:
                addr = int(p[5]) & 0xFFFF
            except ValueError:
                continue
            if p[6] == "T":
                self._add_line(addr, p[0], int(p[1]))
            elif len(p) > 7 and p[7] and not re.search(r"[>.]", p[7]):   # not macro/local labels
                self.funcs.append((addr, p[7]))

    def _finish(self):
        self.funcs = sorted(set(self.funcs))
        for i, (a, n) in enumerate(self.funcs):
            self.func_end[n] = self.funcs[i + 1][0] if i + 1 < len(self.funcs) else a + 1
        self._addrs = sorted(self.lines)
        if self.funcs and self._addrs and self._addrs[-1] >= self.funcs[-1][0]:
            n = self.funcs[-1][1]       # the last function runs to its last known source line
            self.func_end[n] = max(self.func_end[n], self._addrs[-1] + 1)
        self.by_line = {}
        for a in self._addrs:
            self.by_line.setdefault(self.lines[a], []).append(a)

    # -- queries ---------------------------------------------------------
    def line_at(self, pc: int) -> tuple[str, int] | None:
        """the source line whose code contains pc (nearest marker at or below, within its function)"""
        i = bisect.bisect_right(self._addrs, pc) - 1
        if i < 0:
            return None
        a = self._addrs[i]
        fn = self.function_at(pc)
        if fn is not None and a < fn[1]:
            return None
        if fn is None and pc - a > 0x100:
            return None
        return self.lines[a]

    def line_str(self, pc: int) -> str | None:
        r = self.line_at(pc)
        return f"{r[0]}:{r[1]}" if r else None

    def addrs_of(self, file: str, line: int) -> list[int]:
        """code addresses of file:line (file matched by basename or suffix)"""
        out = []
        for (f, n), a in self.by_line.items():
            if n == line and (f == file or f.endswith("/" + file) or Path(f).name == Path(file).name):
                out += a
        return sorted(out)

    def function_at(self, pc: int) -> tuple[str, int, int] | None:
        """(name, start, end) of the function containing pc"""
        i = bisect.bisect_right([a for a, _ in self.funcs], pc) - 1
        if i < 0:
            return None
        a, n = self.funcs[i]
        end = self.func_end[n]
        return (n, a, end) if a <= pc < end else None

    def fn_of(self, pc: int) -> str | None:
        f = self.function_at(pc)
        return f[0] if f else None

    def asm_files(self) -> list[str]:
        return sorted(f for f in self.files if f.lower().endswith((".asm", ".s", ".inc")))
