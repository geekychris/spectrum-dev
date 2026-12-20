"""Session commands for expression evaluation, call stacks, the disassembler and walkthroughs.

Thin glue between an Emulator and the pure-Python modules (expr, callstack,
dbginfo, disasm, annotations, walkthrough). ``DevTools(emu).commands()`` returns
``{name: (fn, help)}`` merged into ``Session.commands()``.
"""
from __future__ import annotations

from pathlib import Path

from . import annotations as ann_mod
from . import disasm, disasm_service, hwinspect, walkthrough
from .debugger import Debugger, EmuMachine
from .callstack import build_callstack, ix_frames
from .dbginfo import DebugInfo
from .emu import EmulatorError, repo_root
from .expr import Context, ExprError, evaluate


class DevTools:
    def __init__(self, emu, root: Path | None = None):
        self.emu = emu
        self.root = Path(root) if root else repo_root()

    # -- helpers --------------------------------------------------------
    def _debugger(self) -> Debugger:
        """one Debugger per emulator (breakpoints, watches and the rewind ring live in it)"""
        e = self.emu
        p = e.program
        key = (p, Path(p).with_suffix(".map").stat().st_mtime if p and Path(p).with_suffix(".map").exists() else None)
        d = getattr(e, "_dbgr", None)
        if d is None:
            d = Debugger(EmuMachine(e), self._dbg(), lambda n: e.symbols.lookup(n))
            d.key = key
            e._dbgr = d
        elif d.key != key:                      # another program: new line tables
            d.dbg, d.key = self._dbg(), key
        # forget what the legacy break/watch/delete commands removed behind our back
        live = {b["index"] for b in e._bps.values()}
        for a, b in list(d.bps.items()):
            if b["id"] not in live:
                d.bps.pop(a)
        d.wps = [w for w in d.wps if w["addr"] in e._watches]
        return d

    def _dbg(self) -> DebugInfo:
        p = self.emu.program
        if not p:
            return DebugInfo()
        pp = Path(p)
        return DebugInfo.load(pp.with_suffix(".map"), pp.with_suffix(".sld"))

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

    # -- debugger -------------------------------------------------------
    def dbg_resume(self, max_frames=500):
        return self._debugger().resume(int(max_frames))

    def dbg_step(self):
        return self._debugger().stepi()

    def dbg_step_over(self):
        return self._debugger().step_over()

    def step_out(self):
        return self._debugger().step_out()

    def step_line(self, mode="over"):
        return self._debugger().step_line(mode)

    def run_to_addr(self, addr):
        return self._debugger().run_to(self.emu.addr(addr))

    def break_line(self, file, line, condition=None):
        return self._debugger().break_line(file, int(line), condition)

    def break_if(self, addr, condition=None):
        return self._debugger().break_at(self.emu.addr(addr), condition)

    def break_clear(self, addr=None):
        d = self._debugger()
        d.clear_break(None if addr is None else self.emu.addr(addr))
        return {"breakpoints": len(d.bps)}

    def unwatch_ex(self, addr=None):
        d = self._debugger()
        d.unwatch(None if addr is None else self.emu.addr(addr))
        return {"watchpoints": len(d.wps)}

    def run_to_line(self, file, line):
        addrs = self._dbg().addrs_of(file, int(line))
        if not addrs:
            raise ValueError(f"no code at {file}:{line}")
        return self._debugger().run_to(addrs[0])

    def mem_view(self, addr="pc", length=256):
        """rows of 16 bytes with the symbol each row starts in (the debugger's memory viewer)"""
        e = self.emu
        a = e.addr(addr)
        n = max(16, min(int(length), 1024))
        data = e.read_mem(a, min(n, 0x10000 - a))
        rows = []
        for i in range(0, len(data), 16):
            c = data[i:i + 16]
            rows.append({"addr": a + i, "hex": c.hex(" "), "bytes": list(c),
                         "ascii": "".join(chr(b) if 32 <= b < 127 else "." for b in c),
                         "symbol": e.symbols.name_of(a + i)})
        return {"addr": a, "symbol": e.symbols.name_of(a), "rows": rows}

    def watch_ex(self, addr, length=1, kind="w", value=None):
        if isinstance(value, str):
            value = self.emu.addr(value)
        return self._debugger().watch(self.emu.addr(addr), int(length), kind, value)

    def watch_expr(self, expr):
        return {"exprs": self._debugger().watch_expr(expr)}

    def unwatch_expr(self, expr=None):
        self._debugger().unwatch_expr(expr)
        return {"exprs": self._debugger().exprs}

    def debug_state(self):
        d = self._debugger()
        s = d.state()
        s.update({"machine": self.emu.machine, "program": self.emu.program,
                  "has_line_info": bool(d.dbg), "files": sorted(d.dbg.files),
                  "frame": self.emu.position()["frame"]})
        return s

    def rewind_enable(self, on=True):
        return self._debugger().rewind_enable(on)

    def rewind(self, unit="frame", count=1):
        return self._debugger().rewind(unit, count)

    def rewind_status(self):
        return self._debugger().rewind_status()

    def hw_inspect(self):
        e = self.emu
        if e.machine == "next":
            def sprites():
                return e._zone_read(31, 0, 640)
            turbo = None
            try:
                turbo = int(e._cmd("get-cpu-turbo-speed").strip().split()[0])
            except (ValueError, IndexError, EmulatorError):
                pass
            return {"machine": e.machine, **hwinspect.inspect_next(e._reg, sprites, turbo)}
        return hwinspect.inspect_spectrum(e._cmd("get-io-ports"), e.machine)

    def reset_coverage(self):
        """the program changed (load/reset): earlier traces describe other code"""
        c = getattr(self.emu, "_cov", None)
        if c is not None:
            c.update(pcs=set(), edges=set(), quality=None)
        try:
            self.emu._cmd("zxh-cov clear")
        except Exception:
            pass

    def invalidate_rewind(self):
        d = getattr(self.emu, "_dbgr", None)
        if d is not None:
            d.invalidate()

    # -- execution trace (zxh-cov) ---------------------------------------
    def _cov(self) -> dict:
        c = getattr(self.emu, "_cov", None)
        if c is None:
            c = self.emu._cov = {"pcs": set(), "edges": set(), "quality": None, "instructions": 0}
        return c

    def _cov_take(self) -> dict:
        e, c = self.emu, self._cov()
        ranges = e._cmd("zxh-cov dump")
        for ln in ranges.split():
            if "-" in ln and ln != "end":
                a, b = ln.split("-")
                for pc in range(int(a, 16), int(b, 16) + 1):
                    c["pcs"].add(pc)
        ring = [int(w, 16) for w in e._cmd("zxh-cov ring 4096").split()]
        c["edges"] |= disasm.indirect_edges(ring, lambda a: e.read_mem(a, 1)[0], e.machine == "next")
        c["quality"] = "exact"
        return c

    def _cov_sample(self, steps: int) -> dict:
        """fallback for an emulator without zxh-cov: PCs from cpu-step (slow, flagged sampled)"""
        e, c = self.emu, self._cov()
        with e.held():
            for _ in range(int(steps)):
                out = e._cmd("cpu-step")
                c["pcs"].add(int(out.split()[0].split("=")[1], 16))
        c["quality"] = "sampled"
        return c

    def coverage(self, action="status", frames=300, steps=20000):
        """coverage(action=capture|start|stop|take|clear|status, frames=300): which addresses executed.
        capture = clear, record `frames` frames, take. Needs the emulator built with zxh-cov
        (scripts/build-emulator.sh); without it `capture` samples `steps` instructions (trace_quality: sampled)."""
        e, c = self.emu, self._cov()
        try:
            have = e._cmd("zxh-cov status").startswith("cov=")
        except Exception:                   # ZrcpError: unknown zxh command (an old emulator build)
            have = False
        if action == "clear":
            c.update(pcs=set(), edges=set(), quality=None)
            if have:
                e._cmd("zxh-cov clear")
        elif action == "capture":
            if have:
                e._cmd("zxh-cov clear")
                e._cmd("zxh-cov on")
                try:
                    e.run(int(frames))
                finally:
                    e._cmd("zxh-cov off")
                self._cov_take()
            else:
                self._cov_sample(steps)
        elif action in ("start", "stop", "take"):
            if not have:
                raise EmulatorError("this emulator build has no zxh-cov: rebuild it (scripts/build-emulator.sh)")
            if action == "start":
                e._cmd("zxh-cov on")
            elif action == "stop":
                e._cmd("zxh-cov off")
            else:
                self._cov_take()
        elif action != "status":
            raise ValueError("action: capture|start|stop|take|clear|status")
        return {"addresses": len(c["pcs"]), "edges": len(c["edges"]), "trace_quality": c["quality"],
                "emulator_has_zxh_cov": have}

    def memdump(self):
        e = self.emu
        c = self._cov()
        return {"hex": e.read_mem(0, 0x10000).hex(), "machine": e.machine, "z80n": e.machine == "next",
                "program": e.program, "pc": e.regs()["PC"], "trace": sorted(c["pcs"]),
                "edges": sorted(c["edges"]), "trace_quality": c["quality"]}

    def _listing(self, z80n=None, trace=()):
        e = self.emu
        ap = self._ann_path()
        img = self._image()
        sha = disasm_service._file_sha(e.program) or ann_mod.image_sha1(img.blob())
        an = ann_mod.load(ap, sha) if ap else ann_mod.Annotations()
        z = e.machine == "next" if z80n is None else z80n
        syms = {n: a for n, a in e.symbols.addr.items() if a <= 0xFFFF and not n.startswith(("l_", "i_", "__"))}
        pc = e.regs()["PC"]
        c = self._cov()
        return disasm.analyze(img, entries=[pc], ann=an, symbols=syms, z80n=z, trace=c["pcs"],
                              trace_edges=c["edges"]), an, sha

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
            from .disasm_service import SourceError, confine_build_path
            try:
                p = confine_build_path(self.root, path)
            except SourceError as ex:
                raise EmulatorError(str(ex)) from None
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        return {"path": str(path) if path else None, "lines": text.count("\n"), "text": text if not path else None}

    def walkthrough_list(self):
        return {"walkthroughs": walkthrough.list_games(self.root)}

    def walkthrough(self, game, action="captions", until_frame=None, frames=25):
        d = self.root / "projects" / game
        events = walkthrough.load(d)
        if action in ("start", "advance"):
            pl = getattr(self.emu, "_wt", None)
            if action == "start" or pl is None or pl.game != game:
                pl = self.emu._wt = walkthrough.Player(self.emu, events)
                pl.game = game
                if action == "start":
                    return {"game": game, "captions": walkthrough.captions(events), "total": walkthrough.duration(events)}
            return {"game": game, **pl.advance(frames)}
        if action == "captions":
            return {"game": game, "captions": walkthrough.captions(events), "frames": walkthrough.duration(events)}
        if action == "play":
            return {"game": game, **walkthrough.play(self.emu, events, until_frame=until_frame)}
        raise ValueError("action must be captions or play")

    def commands(self):
        return {
            "dbg_resume": (self.dbg_resume, "dbg_resume(max_frames=500): run; conditions/value filters auto-resume"),
            "dbg_step": (self.dbg_step, "dbg_step(): one instruction (returns the stop record)"),
            "dbg_step_over": (self.dbg_step_over, "dbg_step_over(): step over CALL/RST, recursion-safe (SP checked)"),
            "step_out": (self.step_out, "step_out(): run to the return address of the current function"),
            "step_line": (self.step_line, "step_line(mode=over|into): to the next source line (needs zcc -debug)"),
            "run_to_addr": (self.run_to_addr, "run_to_addr(addr): temporary breakpoint and run"),
            "break_line": (self.break_line, "break_line(file, line, condition?): breakpoint at a source line"),
            "break_if": (self.break_if, "break_if(addr, condition?): breakpoint with a host-side expression, e.g. 'a == 3'"),
            "break_clear": (self.break_clear, "break_clear(addr?): remove a debugger breakpoint (all without addr)"),
            "unwatch_ex": (self.unwatch_ex, "unwatch_ex(addr?): remove a watchpoint (all without addr)"),
            "run_to_line": (self.run_to_line, "run_to_line(file, line): run to a source line (run to cursor)"),
            "mem_view": (self.mem_view, "mem_view(addr=pc, length=256): 16-byte rows with the symbol each starts in"),
            "watch_ex": (self.watch_ex, "watch_ex(addr, length=1, kind=w|r|rw, value?): watchpoint with an optional value filter"),
            "watch_expr": (self.watch_expr, "watch_expr(expr): evaluated at every stop (debug_state)"),
            "unwatch_expr": (self.unwatch_expr, "unwatch_expr(expr?)"),
            "debug_state": (self.debug_state, "debug_state(): regs, flags, source line, call stack, watches, breakpoints, rewind"),
            "rewind_enable": (self.rewind_enable, "rewind_enable(on=true): snapshot ring (every 5 frames, 120 max)"),
            "rewind": (self.rewind, "rewind(unit=frame|instruction, count=1): go back in time (deterministic replay)"),
            "rewind_status": (self.rewind_status, "rewind_status()"),
            "hw_inspect": (self.hw_inspect, "hw_inspect(): ULA/border, 128K paging, AY registers; Next: MMU, Layer 2, sprites, copper, turbo"),
            "coverage": (self.coverage, "coverage(action=capture|start|stop|take|clear|status, frames=300): executed-instruction trace (zxh-cov) for the disassembler"),
            "memdump": (self.memdump, "memdump(): the 64K CPU view as hex (+ machine, program, pc)"),
            "eval": (self.eval, "eval(expr): expression over regs/flags/symbols/byte()/word(), e.g. 'a == 3 && byte(score) > 10'"),
            "callstack": (self.callstack, "callstack(items=8): best-effort frames from SP (+ IX chain) with source lines"),
            "source_at": (self.source_at, "source_at(addr=pc): file/line/function from the map's debug info (zcc -debug)"),
            "disasm_range": (self.disasm_range, "disasm_range(start=pc, count=40, z80n?): listing with labels/xrefs of live memory"),
            "disasm_xrefs": (self.disasm_xrefs, "disasm_xrefs(addr): who calls/jumps/reads/writes it"),
            "disasm_annotate": (self.disasm_annotate,
                                "disasm_annotate(addr?, label?, comment?, start?, end?, region=code|data|text|word|clear)"),
            "disasm_export": (self.disasm_export, "disasm_export(path?, z80n?): sjasmplus source of live memory; path is relative to build/"),
            "walkthrough_list": (self.walkthrough_list, "walkthrough_list(): games with a walkthrough.inputs"),
            "walkthrough": (self.walkthrough, "walkthrough(game, action=captions|play|start|advance, until_frame?, frames=25): start/advance play it in steps (the DevBench page)"),
        }
