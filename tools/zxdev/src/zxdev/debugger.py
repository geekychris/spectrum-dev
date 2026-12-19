"""Source-level debugger logic over a small machine interface.

Ported in design from c64_dev's debugger (step over/out/line, run to,
conditional breakpoints, watchpoints with value filters, watch expressions,
reverse-step through snapshots) and adapted to ZEsarUX-over-ZRCP: the machine
is driven through ``EmuMachine`` (below), so the logic here is unit-testable
with a fake machine (tests/unit/test_debugger_logic.py).

Machine interface (all addresses 16-bit):
    regs() -> {"PC": int, "SP": int, "AF": int, ... "IX": int}
    read(addr, n) -> bytes
    step()                      one instruction (no hold needed by callers)
    go(max_frames) -> {"reason": "break"|"frames", "pc": int, "break": str?}
    set_bp(addr) -> id ; clear_bp(id)
    set_wp(addr, length, kind) ; clear_wp(addr, length)
    position() -> (frame, tstate)
    run_to_position(frame, tstate) -> None   (first instruction boundary at/after)
    frame_tstates : int
    save(path) ; load(path)
    hold() -> context manager (the CPU held for a burst of steps)
    name_of(addr) -> str | None
"""
from __future__ import annotations

import contextlib
import shutil
import tempfile
from pathlib import Path

from .callstack import build_callstack, ix_frames
from .dbginfo import DebugInfo
from .emu import EmulatorError
from .expr import Context, ExprError, evaluate
from .z80tables import decode

STEP_LIMIT = 4000          # instructions single-stepped by step_line before giving up
RUN_LIMIT = 200            # frames a step_over/out/run_to may run
REWIND_EVERY = 5           # frames between snapshots
REWIND_MAX = 120
FRAME_TSTATES = {"48k": 69888, "16k": 69888, "128k": 70908, "plus2": 70908, "plus2a": 70908,
                 "plus3": 70908, "pentagon": 71680, "next": 69888}
FLAG_BITS = (("S", 0x80), ("Z", 0x40), ("H", 0x10), ("P", 0x04), ("N", 0x02), ("C", 0x01))


class DebugError(EmulatorError):
    pass


class Debugger:
    def __init__(self, m, dbg: DebugInfo | None = None, resolve=None, tmpdir=None):
        self.m = m
        self.dbg = dbg or DebugInfo()
        self.resolve = resolve or (lambda name: None)
        self.bps: dict[int, dict] = {}       # addr -> {addr, cond, id, hits, line}
        self.wps: list[dict] = []            # {addr, length, kind, value, hits}
        self.exprs: list[str] = []
        self.last_stop: dict = {}
        self.ring: list[dict] = []           # {frame, ts, path}
        self.rewind_on = False
        self.off = 0                         # live frame counter - timeline frame (a load does not restore it)
        self._tmp = Path(tmpdir) if tmpdir else None
        self._own_tmp = False

    # ---------------------------------------------------------- helpers
    def rd(self, a: int) -> int:
        return self.m.read(a & 0xFFFF, 1)[0]

    def ctx(self, regs=None) -> Context:
        def resolve(n):
            v = self.resolve(n)
            if v is None:
                raise KeyError(n)
            return v & 0xFFFF
        return Context(regs or self.m.regs(), self.rd, resolve)

    def evaluate(self, expr: str, regs=None) -> int:
        return evaluate(expr, self.ctx(regs))

    def _instr(self, pc: int):
        buf = self.m.read(pc, 6)                      # one read for the whole instruction
        return decode(lambda a: buf[(a - pc) & 0xFFFF] if (a - pc) & 0xFFFF < len(buf) else 0, pc,
                      getattr(self.m, "z80n", False))

    @staticmethod
    def _stays(ins) -> bool:
        """HALT and the repeating block instructions keep PC until they finish (or an interrupt comes)"""
        d = ins.data
        return (len(d) == 2 and d[0] == 0xED and d[1] in (0xB0, 0xB1, 0xB2, 0xB3, 0xB8, 0xB9, 0xBA, 0xBB))

    # ---------------------------------------------------------- breakpoints
    def break_at(self, addr: int, cond: str | None = None, line=None) -> dict:
        if cond:
            self.evaluate(cond)               # syntax/symbol check now, not at the stop
        old = self.bps.get(addr)
        if old:
            old["cond"] = cond
            return old
        bp = {"addr": addr, "cond": cond, "hits": 0, "line": line, "id": self.m.set_bp(addr)}
        self.bps[addr] = bp
        return bp

    def break_line(self, file: str, line: int, cond: str | None = None) -> dict:
        addrs = self.dbg.addrs_of(file, int(line))
        if not addrs:
            raise DebugError(f"no code at {file}:{line} (is the program built with -debug?)")
        bp = self.break_at(addrs[0], cond, f"{file}:{line}")
        return {**bp, "addrs": addrs}

    def clear_break(self, addr: int | None = None):
        for a in list(self.bps if addr is None else [addr]):
            bp = self.bps.pop(a, None)
            if bp:
                self.m.clear_bp(bp["id"])

    def watch(self, addr: int, length: int = 1, kind: str = "w", value=None) -> dict:
        if kind not in ("r", "w", "rw"):
            raise DebugError("kind must be r, w or rw")
        w = {"addr": addr, "length": length, "kind": kind, "value": value, "hits": 0}
        self.wps.append(w)
        self.m.set_wp(addr, length, kind)
        return w

    def unwatch(self, addr: int | None = None):
        for w in list(self.wps):
            if addr is None or w["addr"] == addr:
                self.wps.remove(w)
                self.m.clear_wp(w["addr"], w["length"])

    def watch_expr(self, expr: str) -> list[str]:
        self.evaluate(expr)
        if expr not in self.exprs:
            self.exprs.append(expr)
        return self.exprs

    def unwatch_expr(self, expr: str | None = None):
        self.exprs = [] if expr is None else [e for e in self.exprs if e != expr]

    def watch_values(self) -> list[dict]:
        out = []
        for e in self.exprs:
            try:
                v = self.evaluate(e)
                out.append({"expr": e, "value": v, "hex": f"${v & 0xFFFF:04X}"})
            except (ExprError, KeyError, ValueError) as ex:
                out.append({"expr": e, "error": str(ex)})
        return out

    # ---------------------------------------------------------- running
    def _classify(self, res: dict):
        """None to keep going, or the stop record: conditions, watch filters."""
        pc = res["pc"]
        text = res.get("break") or ""
        if "Memory Breakpoint" in text or (pc not in self.bps and self.wps):
            # a data watchpoint: value filter and hit counts host-side
            hit = None
            for w in self.wps:
                v = int.from_bytes(self.m.read(w["addr"], 1), "little")
                if w["value"] is not None and v != w["value"]:
                    continue
                w["hits"] += 1
                hit = w
            if hit is None and self.wps:
                return None
            return {"why": "watchpoint", "pc": pc, "watch": hit and {k: hit[k] for k in ("addr", "length", "kind", "value")}}
        bp = self.bps.get(pc)
        if bp is None:
            return {"why": "breakpoint", "pc": pc}
        if bp["cond"]:
            try:
                if not self.evaluate(bp["cond"]):
                    return None
            except (ExprError, KeyError, ValueError) as ex:
                return {"why": "breakpoint", "pc": pc, "cond_error": str(ex)}
        bp["hits"] += 1
        return {"why": "breakpoint", "pc": pc}

    def _go(self, max_frames: int, stop_at=None) -> dict:
        """Run until a user stop or ``stop_at(regs)`` (a temporary breakpoint
        test) or the frame limit. Conditions that evaluate false auto-resume."""
        frames_left = max_frames
        while True:
            chunk = min(frames_left, REWIND_EVERY) if self.rewind_on else frames_left
            res = self.m.go(chunk)
            if res["reason"] != "break":
                frames_left -= max(1, res.get("frames", chunk))
                if frames_left <= 0:
                    return self._stop({"why": "frame_limit", "pc": res["pc"]})
                self._rewind_tick()
                continue
            pc = res["pc"]
            if stop_at is not None and stop_at(pc):
                return self._stop({"why": "step", "pc": pc})
            st = self._classify(res)
            if st is not None:
                return self._stop(st)
            # a false condition / filtered watch: step off the breakpoint and go on
            if pc in self.bps:
                self._step1(pc, self.m.regs()["SP"])
            frames_left -= 1
            if frames_left <= 0:
                return self._stop({"why": "frame_limit", "pc": self.m.regs()["PC"]})

    def _stop(self, st: dict) -> dict:
        r = self.m.regs()
        st = {**st, "pc": r["PC"], "symbol": self.m.name_of(r["PC"]), "line": self.dbg.line_str(r["PC"])}
        self.last_stop = st
        return st

    def resume(self, max_frames: int = 500) -> dict:
        self._rewind_tick(force=True)
        r = self.m.regs()
        if r["PC"] in self.bps:               # leave the breakpoint we are on
            self._step1(r["PC"], r["SP"])
        return self._go(max_frames)

    def run_frames(self, n: int) -> dict:
        """advance n frames in rewind-sized chunks (a snapshot every 5 frames); stops at a breakpoint
        like the plain run command and returns its result shape"""
        left, total, res = int(n), 0, {}
        self._rewind_tick(force=True)
        while left > 0:
            res = self.m.go(min(left, REWIND_EVERY))
            total += res.get("frames", 0)
            left -= max(1, res.get("frames", 1))
            if res["reason"] == "break":
                break
            self._rewind_tick()
        return {**res, "frames": total}

    def stepi(self) -> dict:
        self._rewind_tick()
        r = self.m.regs()
        self._step1(r["PC"], r["SP"], self._instr(r["PC"]))
        return self._stop({"why": "step"})

    def _over(self):
        """step over one instruction; None, or the stop record when something else stopped us"""
        r = self.m.regs()
        pc, sp = r["PC"], r["SP"]
        ins = self._instr(pc)
        if ins.flow == "halt":
            st = self._past_halt(pc, sp)
            return None if st["why"] == "step" else st
        if self._stays(ins):                  # LDIR & co: run to the next instruction instead of stepping them
            nxt = (pc + len(ins.data)) & 0xFFFF
            st = self._with_temp({nxt}, lambda a, s: a == nxt)
            return None if st["why"] == "step" else st
        is_call = ins.flow in ("call", "rst")
        self._step1(pc, sp, ins)
        if is_call:
            r2 = self.m.regs()
            if r2["SP"] == (sp - 2) & 0xFFFF and r2["PC"] != (pc + len(ins.data)) & 0xFFFF:
                ret = (pc + len(ins.data)) & 0xFFFF       # the call was taken: run to its return
                st = self._with_temp({ret}, lambda a, s: a == ret and s >= sp)
                if st["why"] != "step":
                    return st
        return None

    def _step1(self, pc: int, sp: int, ins=None):
        """One instruction. ZEsarUX reports PC = HALT + 1 the moment HALT executes (the CPU then
        spins until the interrupt), so a breakpoint on the instruction after a HALT fires early and a
        plain step would only spin: when the step leaves PC unchanged right after a HALT, wake the CPU
        (run to the interrupt and back) and step the real instruction."""
        self.m.step()
        if self.rd(pc - 1) == 0x76 and self.m.regs()["PC"] == pc and not (ins is not None and ins.target == pc):
            self._wake(pc, sp)
            self.m.step()

    def _wake(self, nxt: int, sp: int) -> dict:
        for k in range(40):
            f, ts = self.m.position()
            self.m.run_to_position(f + 1, 0) if k == 0 else self.m.run_to_position(f, ts + 8)
            if self.m.regs()["PC"] != nxt:
                break
        return self._with_temp({nxt}, lambda a, s: a == nxt and s >= sp)

    def _past_halt(self, pc: int, sp: int) -> dict:
        """ZEsarUX reports PC = HALT + 1 while the CPU is halted (single steps would spin for a whole
        frame): run to the next frame start so the interrupt is taken, then to the return into pc + 1."""
        nxt = (pc + 1) & 0xFFFF
        self.m.step()
        return self._wake(nxt, sp)

    def step_over(self) -> dict:
        self._rewind_tick()
        return self._over() or self._stop({"why": "step"})

    def step_out(self) -> dict:
        self._rewind_tick()
        r = self.m.regs()
        regs = {k: v for k, v in r.items() if isinstance(v, int)}
        stack = build_callstack(regs, self.rd, lambda a: self.m.name_of(a) or "", self.dbg.fn_of,
                                items=2, line_of=self.dbg.line_str)
        if len(stack) > 1:
            ret, slot = stack[1]["return"], stack[1]["sp"]
        else:                                    # no frame found: assume SP points at the return address
            slot = r["SP"]
            ret = self.rd(slot) | self.rd(slot + 1) << 8
        return self._run_to_ret(ret, slot + 2)

    def _run_to_ret(self, ret: int, sp_after: int) -> dict:
        return self._with_temp({ret}, lambda a, s: a == ret and s >= sp_after)

    def run_to(self, addr: int) -> dict:
        self._rewind_tick(force=True)
        r = self.m.regs()
        if r["PC"] in self.bps or r["PC"] == addr:
            self._step1(r["PC"], r["SP"])
        return self._with_temp({addr}, lambda a, s: a == addr)

    def _with_temp(self, addrs, pred, max_frames: int = RUN_LIMIT) -> dict:
        ids = {}
        for a in addrs:
            if a not in self.bps:
                ids[a] = self.m.set_bp(a)
        try:
            return self._go_temp(pred, max_frames)
        finally:
            for i in ids.values():
                self.m.clear_bp(i)

    def _go_temp(self, pred, max_frames):
        """Run to a temporary breakpoint where pred(pc, sp) holds. User
        breakpoints/watchpoints that fire on the way stop us (conditions apply);
        a temp breakpoint reached at the wrong depth (recursion) is stepped off."""
        frames_left = max_frames
        while True:
            res = self.m.go(min(frames_left, REWIND_EVERY) if self.rewind_on else frames_left)
            if res["reason"] != "break":
                frames_left -= max(1, res.get("frames", 1))
                if frames_left <= 0:
                    return self._stop({"why": "frame_limit"})
                self._rewind_tick()
                continue
            pc = res["pc"]
            if pred(pc, self.m.regs()["SP"]):
                return self._stop({"why": "step"})
            if pc in self.bps or "Memory Breakpoint" in (res.get("break") or ""):
                st = self._classify(res)
                if st is not None:
                    return self._stop(st)
            self._step1(pc, self.m.regs()["SP"])     # wrong depth, or a false condition: carry on
            frames_left -= 1
            if frames_left <= 0:
                return self._stop({"why": "frame_limit"})

    def step_line(self, mode: str = "over") -> dict:
        if mode not in ("into", "over"):
            raise DebugError("mode must be into or over")
        self._rewind_tick()
        r = self.m.regs()
        start = self.dbg.line_at(r["PC"])
        fn0, sp0 = self.dbg.fn_of(r["PC"]), r["SP"]
        starts = set(self.dbg.lines)
        done = False
        with self.m.hold():
            for _ in range(STEP_LIMIT):
                if mode == "over":
                    st = self._over()
                    if st is not None:
                        return st
                else:
                    r1 = self.m.regs()
                    self._step1(r1["PC"], r1["SP"], self._instr(r1["PC"]))
                pc = self.m.regs()["PC"]
                here = self.dbg.line_at(pc)
                if here is None:
                    if not self.dbg:          # no line info at all: one instruction
                        done = True
                        break
                    continue                  # library code without lines: keep stepping
                if pc in starts and (here != start or self.dbg.fn_of(pc) != fn0):
                    done = True
                    break
        return self._stop({"why": "step" if done else "step_limit"})

    # ---------------------------------------------------------- state
    def flags(self, f: int) -> dict:
        return {n: bool(f & b) for n, b in FLAG_BITS}

    def state(self) -> dict:
        r = self.m.regs()
        regs = {k: v for k, v in r.items() if isinstance(v, int)}
        stack = build_callstack(regs, self.rd, lambda a: self.m.name_of(a) or "", self.dbg.fn_of, 12,
                                self.dbg.line_str)
        # words below SP that look like a return address but call into nothing we know (ROM data,
        # stale stack) are noise once the program has symbols
        stack = [f for f in stack if "call" not in f or f["symbol"] or not self.dbg.funcs]
        ln = self.dbg.line_at(r["PC"])
        return {
            "regs": r, "flags": self.flags(r.get("AF", 0) & 0xFF),
            "pc": r["PC"], "symbol": self.m.name_of(r["PC"]),
            "source": {"file": ln[0], "line": ln[1], "function": self.dbg.fn_of(r["PC"])} if ln else None,
            "callstack": stack, "ix_frames": ix_frames(r.get("IX", 0), self.rd, lambda a: self.m.name_of(a) or ""),
            "watches": self.watch_values(),
            "breakpoints": [{**{k: v for k, v in b.items() if k != "id"}, "src": self.dbg.line_str(b["addr"])}
                            for b in self.bps.values()],
            "watchpoints": [dict(w) for w in self.wps],
            "last_stop": self.last_stop,
            "rewind": self.rewind_status(),
        }

    # ---------------------------------------------------------- rewind
    def _dir(self) -> Path:
        if self._tmp is None:
            self._tmp = Path(tempfile.mkdtemp(prefix="zxrewind-"))
            self._own_tmp = True
        self._tmp.mkdir(parents=True, exist_ok=True)
        return self._tmp

    def rewind_enable(self, on: bool = True) -> dict:
        self.rewind_on = bool(on)
        if on:
            self._rewind_tick(force=True)
        else:
            self.invalidate()
        return self.rewind_status()

    def invalidate(self):
        self.off = 0
        """The host changed the machine (memory write, input, reset, load): old
        snapshots no longer replay to the same future."""
        for e in self.ring:
            Path(e["path"]).unlink(missing_ok=True)
            Path(e["path"] + ".beam").unlink(missing_ok=True)
        self.ring.clear()

    def tpos(self) -> tuple[int, int]:
        """position on the recorded timeline (the live frame counter minus the offset loads leave)"""
        f, t = self.m.position()
        return (f - self.off, t)

    def _rewind_tick(self, force: bool = False):
        if not self.rewind_on:
            return
        frame, ts = self.tpos()
        if self.ring and (frame, ts) <= (self.ring[-1]["frame"], self.ring[-1]["ts"]):
            return                       # replaying over recorded time: deterministic, already there
        if not force and self.ring and frame - self.ring[-1]["frame"] < REWIND_EVERY:
            return
        path = str(self._dir() / f"rw{frame:08d}_{ts:06d}.zsf")
        self.m.save(path)
        self.ring.append({"frame": frame, "ts": ts, "path": path})
        while len(self.ring) > REWIND_MAX:
            old = self.ring.pop(0)
            Path(old["path"]).unlink(missing_ok=True)
            Path(old["path"] + ".beam").unlink(missing_ok=True)

    def rewind_status(self) -> dict:
        return {"enabled": self.rewind_on, "snapshots": len(self.ring), "max": REWIND_MAX,
                "every_frames": REWIND_EVERY,
                "oldest": self.ring[0]["frame"] if self.ring else None,
                "newest": self.ring[-1]["frame"] if self.ring else None}

    def _restore_to(self, frame: int, ts: int) -> bool:
        """load the nearest snapshot at/before (frame, ts) and replay to it"""
        cands = [e for e in self.ring if (e["frame"], e["ts"]) <= (frame, ts)]
        if not cands:
            return False
        e = cands[-1]
        self.m.load(e["path"])
        cur = self.m.position()
        # the frame counter is not part of a snapshot: remember the offset, replay by the delta
        self.off = cur[0] - e["frame"]
        self.m.run_to_position(frame + self.off, ts)
        return True

    def rewind(self, unit: str = "frame", count: int = 1) -> dict:
        if not self.rewind_on:
            raise DebugError("rewind is off: rewind_enable first")
        if not self.ring:
            raise DebugError("no snapshots yet: run the program with rewind enabled")
        count = max(1, int(count))
        frame, ts = self.tpos()
        if unit == "frame":
            tf = frame - count
            if not self._restore_to(tf, ts):
                raise DebugError(f"cannot go back {count} frame(s): oldest snapshot is frame {self.ring[0]['frame']}")
        elif unit == "instruction":
            for _ in range(count):
                if not self._back_one():
                    raise DebugError("cannot go back further: oldest snapshot reached")
        else:
            raise DebugError("unit must be frame or instruction")
        return {**self._stop({"why": "rewind"}), "position": list(self.tpos())}

    def _back_one(self) -> bool:
        """to the start of the previous instruction: replay to the latest
        instruction boundary strictly before here (binary search on the T-state)"""
        frame, ts = self.tpos()
        fl = self.m.frame_tstates
        lo, hi = 1, 40                      # no Z80 instruction (+ interrupt) takes longer

        def landed(k):
            tf, tt = (frame, ts - k) if ts - k >= 0 else (frame - 1, fl + ts - k)
            if not self._restore_to(tf, tt):
                return None
            return self.tpos()

        while lo < hi:                      # smallest k whose window [cur-k, cur) holds a boundary
            k = (lo + hi) // 2
            p = landed(k)
            if p is None:
                return False
            if p < (frame, ts):
                hi = k
            else:
                lo = k + 1
        p = landed(lo)
        return p is not None and p < (frame, ts)

    def close(self):
        self.invalidate()
        if self._own_tmp and self._tmp:
            shutil.rmtree(self._tmp, ignore_errors=True)


class EmuMachine:
    """The Machine interface over a zxdev Emulator (ZEsarUX via ZRCP)."""

    def __init__(self, emu):
        self.e = emu

    @property
    def z80n(self):
        return self.e.machine == "next"

    @property
    def frame_tstates(self):
        return FRAME_TSTATES.get(self.e.machine, 69888)

    def regs(self):
        return self.e.regs()

    def read(self, a, n):
        a &= 0xFFFF
        return self.e.read_mem(a, min(n, 0x10000 - a))

    def hold(self):
        return self.e.held()

    def step(self):
        with self.e.held():
            self.e._cmd("cpu-step")

    def go(self, max_frames):
        r = self.e._run(max_frames)
        r["reason"] = "break" if r["reason"] == "break" else "frames"
        return r

    def set_bp(self, addr):
        return self.e.break_if(f"PC={addr}", desc=f"tmp ${addr:04X}", addr=addr)["index"]

    def clear_bp(self, i):
        self.e.delete(index=i)

    def set_wp(self, addr, length, kind):
        self.e.watch(addr, length, kind)

    def clear_wp(self, addr, length):
        self.e.delete(addr=addr)

    def position(self):
        p = self.e.position()
        return (p["frame"], p["tstates"])

    def run_to_position(self, frame, ts):
        self.e.run_to(frame - self.e.load_frame, ts)

    def save(self, path):
        self.e.save_state(path)

    def load(self, path):
        self.e.load_state(path)
        if self.e._bps or self.e._watches:       # a snapshot load leaves breakpoints switched off
            self.e._enable_breakpoints()

    def name_of(self, a):
        return self.e.symbols.name_of(a)
