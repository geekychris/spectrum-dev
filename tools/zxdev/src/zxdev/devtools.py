"""Session commands for expression evaluation, call stacks, the disassembler and walkthroughs.

Thin glue between an Emulator and the pure-Python modules (expr, callstack,
dbginfo, disasm, annotations, walkthrough). ``DevTools(emu).commands()`` returns
``{name: (fn, help)}`` merged into ``Session.commands()``.
"""
from __future__ import annotations

from pathlib import Path

from . import annotations as ann_mod
from . import disasm, walkthrough
from .callstack import build_callstack, ix_frames
from .dbginfo import DebugInfo
from .emu import EmulatorError, repo_root
from .expr import Context, ExprError, evaluate


class DevTools:
    def __init__(self, emu, root: Path | None = None):
        self.emu = emu
        self.root = Path(root) if root else repo_root()

    # -- helpers --------------------------------------------------------
    def _dbg(self) -> DebugInfo:
        p = self.emu.program
        return DebugInfo.load(Path(p).with_suffix(".map")) if p else DebugInfo()

    def _ctx(self, regs=None) -> Context:
        e = self.emu
        regs = regs or e.regs()

        def resolve(n):
            v = e.symbols.lookup(n)
            if v is None:
                raise KeyError(n)
            return v & 0xFFFF
        return Context(regs, lambda a: e.read_mem(a, 1)[0], resolve)

    def _project_dir(self) -> Path | None:
        p = self.emu.program
        if not p:
            return None
        pp = Path(p).resolve()
        for par in pp.parents:
            if par.parent.name == "projects":
                return par
        return None

    def _ann_path(self):
        d = self._project_dir()
        return (d / "disasm.json") if d else None

    def _image(self) -> disasm.Image:
        return disasm.Image.flat(0, self.emu.read_mem(0, 0x10000))

    # -- commands -------------------------------------------------------
    def eval(self, expr):
        try:
            v = evaluate(expr, self._ctx())
        except ExprError as ex:
            raise ValueError(f"{expr!r}: {ex}") from None
        return {"expr": expr, "value": v, "hex": f"${v & 0xFFFFFFFF:04X}"}

    def callstack(self, items=8):
        e, dbg = self.emu, self._dbg()
        r = e.regs()
        rd = lambda a: e.read_mem(a & 0xFFFF, 1)[0]
        st = build_callstack(r, rd, e.symbols.name_of, dbg.fn_of, items, dbg.line_str)
        return {"frames": st, "ix_frames": ix_frames(r.get("IX", 0), rd, e.symbols.name_of, items),
                "note": "best effort: interrupts, tail jumps and pushed data are not understood"}

    def source_at(self, addr="pc"):
        a = self.emu.addr(addr)
        dbg = self._dbg()
        ln = dbg.line_at(a)
        return {"addr": a, "file": ln[0] if ln else None, "line": ln[1] if ln else None,
                "function": dbg.fn_of(a)}

    def _listing(self, z80n=None, trace=()):
        e = self.emu
        ap = self._ann_path()
        img = self._image()
        sha = ann_mod.image_sha1(img.blob())
        an = ann_mod.load(ap, sha) if ap else ann_mod.Annotations()
        z = e.machine == "next" if z80n is None else z80n
        syms = {n: a for n, a in e.symbols.addr.items() if a <= 0xFFFF and not n.startswith(("l_", "i_", "__"))}
        pc = e.regs()["PC"]
        return disasm.analyze(img, entries=[pc], ann=an, symbols=syms, z80n=z), an, sha

    def disasm_range(self, start="pc", count=40, z80n=None):
        lst, _, _ = self._listing(z80n)
        a = self.emu.addr(start)
        lines = [ln for ln in lst.lines() if ln["addr"] >= a][:int(count)]
        return {"lines": lines, "z80n": lst.z80n}

    def disasm_xrefs(self, addr):
        lst, _, _ = self._listing()
        a = self.emu.addr(addr)
        return {"addr": a, "label": lst.labels.get(a), "xrefs": lst.xrefs.get(a, [])}

    def disasm_annotate(self, addr=None, label=None, comment=None, start=None, end=None, region=None):
        _, an, sha = self._listing()
        ap = self._ann_path()
        if ap is None:
            raise EmulatorError("no project for the loaded program: annotations need projects/<name>/")
        if addr is not None:
            a = self.emu.addr(addr)
            if label is not None:
                an.set_label(a, label)
            if comment is not None:
                an.set_comment(a, comment)
        if region is not None:
            an.set_region(self.emu.addr(start), self.emu.addr(end), None if region == "clear" else region)
        ann_mod.save(ap, sha, an)
        return an.to_json()

    def disasm_export(self, path=None, z80n=None):
        lst, _, _ = self._listing(z80n)
        text = disasm.export_sjasmplus(lst, Path(self.emu.program or "").name)
        if path:
            p = Path(path)
            p = p if p.is_absolute() else self.root / p
            p.write_text(text)
        return {"path": str(path) if path else None, "lines": text.count("\n"), "text": text if not path else None}

    def walkthrough_list(self):
        return {"walkthroughs": walkthrough.list_games(self.root)}

    def walkthrough(self, game, action="captions", until_frame=None):
        d = self.root / "projects" / game
        events = walkthrough.load(d)
        if action == "captions":
            return {"game": game, "captions": walkthrough.captions(events), "frames": walkthrough.duration(events)}
        if action == "play":
            return {"game": game, **walkthrough.play(self.emu, events, until_frame=until_frame)}
        raise ValueError("action must be captions or play")

    def commands(self):
        return {
            "eval": (self.eval, "eval(expr): expression over regs/flags/symbols/byte()/word(), e.g. 'a == 3 && byte(score) > 10'"),
            "callstack": (self.callstack, "callstack(items=8): best-effort frames from SP (+ IX chain) with source lines"),
            "source_at": (self.source_at, "source_at(addr=pc): file/line/function from the map's debug info (zcc -debug)"),
            "disasm_range": (self.disasm_range, "disasm_range(start=pc, count=40, z80n?): listing with labels/xrefs of live memory"),
            "disasm_xrefs": (self.disasm_xrefs, "disasm_xrefs(addr): who calls/jumps/reads/writes it"),
            "disasm_annotate": (self.disasm_annotate,
                                "disasm_annotate(addr?, label?, comment?, start?, end?, region=code|data|text|word|clear)"),
            "disasm_export": (self.disasm_export, "disasm_export(path?, z80n?): sjasmplus source of live memory"),
            "walkthrough_list": (self.walkthrough_list, "walkthrough_list(): games with a walkthrough.inputs"),
            "walkthrough": (self.walkthrough, "walkthrough(game, action=captions|play, until_frame?)"),
        }
