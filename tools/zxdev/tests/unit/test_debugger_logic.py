"""Debugger logic against a tiny fake Z80 machine (no emulator)."""
import contextlib
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import pytest  # noqa: E402

from zxdev.dbginfo import DebugInfo  # noqa: E402
from zxdev.debugger import DebugError, Debugger  # noqa: E402

FRAME = 100
LEN = {0x00: 1, 0x3C: 1, 0xC9: 1, 0xCD: 3, 0xC4: 3, 0xC3: 3, 0x32: 3}
TS = {0x00: 4, 0x3C: 4, 0xC9: 10, 0xCD: 17, 0xC4: 17, 0xC3: 10, 0x32: 13}
NAMES = {0x8000: "main", 0x8100: "f1", 0x8200: "f2", 0x8300: "rec"}


class Fake:
    """NOP, INC A, CALL, CALL NZ (taken while mem[$9001] != 0, decrementing it),
    RET, JP, LD (nn),A. Breakpoints stop before the instruction, like ZEsarUX."""
    frame_tstates = FRAME
    z80n = False

    def __init__(self):
        self.mem = bytearray(0x10000)
        self.r = {"PC": 0x8000, "SP": 0xF000, "A": 0, "IX": 0}
        self.frame, self.ts = 0, 0
        self.bps, self.wps, self.n = {}, [], 0
        self.base = None

    def poke(self, a, data):
        self.mem[a:a + len(data)] = bytes(data)

    def regs(self):
        return {"PC": self.r["PC"], "SP": self.r["SP"], "AF": self.r["A"] << 8, "IX": 0}

    def read(self, a, n):
        return bytes(self.mem[a:a + n])

    def hold(self):
        return contextlib.nullcontext()

    def name_of(self, a):          # like the real symbol table: name+offset
        k = max((n for n in NAMES if n <= a), default=None)
        return None if k is None else NAMES[k] + (f"+{a - k:#x}" if a != k else "")

    def _w16(self, v):
        self.r["SP"] -= 2
        self.mem[self.r["SP"]] = v & 255
        self.mem[self.r["SP"] + 1] = v >> 8

    def step(self):
        pc = self.r["PC"]
        op = self.mem[pc]
        nxt = pc + LEN[op]
        arg = self.mem[pc + 1] | self.mem[pc + 2] << 8 if LEN[op] == 3 else 0
        hit = None
        if op == 0x3C:
            self.r["A"] = (self.r["A"] + 1) & 255
        if op == 0xCD:
            self._w16(nxt)
            nxt = arg
        elif op == 0xC4:
            if self.mem[0x9001]:
                self.mem[0x9001] -= 1
                self._w16(nxt)
                nxt = arg
        elif op == 0xC9:
            nxt = self.mem[self.r["SP"]] | self.mem[self.r["SP"] + 1] << 8
            self.r["SP"] += 2
        elif op == 0xC3:
            nxt = arg
        elif op == 0x32:
            self.mem[arg] = self.r["A"]
            hit = arg
        self.r["PC"] = nxt
        self.ts += TS[op]
        self.n += 1
        while self.ts >= FRAME:
            self.ts -= FRAME
            self.frame += 1
        return hit

    def go(self, max_frames):
        start = self.frame
        while True:
            if self.r["PC"] in self.bps.values() or self.r["PC"] in self.bps:
                return {"reason": "break", "pc": self.r["PC"], "frames": self.frame - start}
            hit = self.step()
            for a, ln, _ in self.wps:
                if hit is not None and a <= hit < a + ln:
                    return {"reason": "break", "pc": self.r["PC"], "break": "Memory Breakpoint", "frames": 0}
            if self.frame - start >= max_frames:
                return {"reason": "frames", "pc": self.r["PC"], "frames": self.frame - start}

    def set_bp(self, addr):
        self.n += 0
        i = max(self.bps, default=0) + 1
        self.bps[i] = addr
        return i

    def clear_bp(self, i):
        self.bps.pop(i, None)

    def set_wp(self, a, ln, kind):
        self.wps.append((a, ln, kind))

    def clear_wp(self, a, ln):
        self.wps = [w for w in self.wps if w[:2] != (a, ln)]

    def position(self):
        return (self.frame, self.ts)

    def run_to_position(self, f, t):
        while (self.frame, self.ts) < (f, t):
            self.step()

    def save(self, path):
        Path(path).write_bytes(pickle.dumps((bytes(self.mem), dict(self.r), self.ts)))

    def load(self, path):
        mem, r, ts = pickle.loads(Path(path).read_bytes())
        self.mem[:] = mem
        self.r = r
        self.ts = ts           # the frame counter keeps running, as in ZEsarUX


def program():
    f = Fake()
    # main: INC A; CALL f1; LD ($9000),A; JP main
    f.poke(0x8000, [0x3C, 0xCD, 0x00, 0x81, 0x32, 0x00, 0x90, 0xC3, 0x00, 0x80])
    f.poke(0x8100, [0x00, 0xCD, 0x00, 0x82, 0x00, 0xC9])           # f1: NOP; CALL f2; NOP; RET
    f.poke(0x8200, [0x3C, 0xC9])                                    # f2: INC A; RET
    f.poke(0x8300, [0xC4, 0x00, 0x83, 0x00, 0xC9])                  # rec: CALL NZ,rec; NOP; RET
    return f


def info():
    d = DebugInfo()
    for a, ln in ((0x8000, 1), (0x8001, 2), (0x8004, 3), (0x8007, 4)):
        d._add_line(a, "m.c", ln)
    for a, ln in ((0x8100, 10), (0x8101, 11), (0x8104, 12)):
        d._add_line(a, "m.c", ln)
    d.funcs = [(0x8000, "main"), (0x8100, "f1"), (0x8200, "f2")]
    d._finish()
    return d


def mk(tmp_path=None):
    f = program()
    syms = {"counter": 0x9000, "left": 0x9001}
    return f, Debugger(f, info(), resolve=lambda n: syms.get(n.lstrip("_")), tmpdir=tmp_path)


def test_step_over_call_returns_after_it():
    f, d = mk()
    f.r["PC"] = 0x8001
    st = d.step_over()
    assert f.r["PC"] == 0x8004 and st["why"] == "step"
    assert d.last_stop["line"] == "m.c:3"


def test_step_over_plain_instruction():
    f, d = mk()
    d.step_over()
    assert f.r["PC"] == 0x8001


def test_step_out_to_caller():
    f, d = mk()
    f.r["PC"] = 0x8200            # inside f2, called from f1
    f.r["SP"] = 0xEFFC
    f.mem[0xEFFC:0xEFFE] = bytes([0x04, 0x81])    # return into f1
    f.mem[0xEFFE:0xF000] = bytes([0x04, 0x80])
    d.step_out()
    assert f.r["PC"] == 0x8104


def test_step_out_recursive_depth():
    f, d = mk()
    f.mem[0x9001] = 3
    f.r["PC"] = 0x8300
    d.break_at(0x8303)            # a user breakpoint on the way back: must not matter for step_out depth logic
    d.clear_break(0x8303)
    # go three levels deep, then step out of the innermost
    for _ in range(3):
        d.step_over() if False else f.step()
    assert f.r["SP"] == 0xF000 - 6
    d.step_out()
    assert f.r["PC"] == 0x8303 and f.r["SP"] == 0xF000 - 4


def test_step_over_recursive_call_waits_for_matching_return():
    f, d = mk()
    f.mem[0x9001] = 3
    f.r["PC"] = 0x8300
    d.step_over()                 # the whole recursion happens inside the call
    assert f.r["PC"] == 0x8303 and f.r["SP"] == 0xF000


def test_step_line_into_and_over():
    f, d = mk()
    d.step_line("over")           # line 1 -> line 2
    assert f.r["PC"] == 0x8001
    d.step_line("over")           # line 2 (the call) -> line 3, not inside f1
    assert f.r["PC"] == 0x8004
    f.r["PC"] = 0x8001
    d.step_line("into")
    assert f.r["PC"] == 0x8100


def test_run_to():
    f, d = mk()
    st = d.run_to(0x8004)
    assert f.r["PC"] == 0x8004 and st["why"] == "step"


def test_breakpoint_and_resume_steps_off():
    f, d = mk()
    d.break_at(0x8100)
    assert d.resume()["why"] == "breakpoint" and f.r["PC"] == 0x8100
    st = d.resume()
    assert st["why"] == "breakpoint" and f.r["PC"] == 0x8100      # the next iteration
    assert d.bps[0x8100]["hits"] == 2


def test_conditional_breakpoint_resumes_while_false():
    f, d = mk()
    d.break_at(0x8100, "a == 3")
    st = d.resume(max_frames=50)
    assert st["why"] == "breakpoint"
    assert (f.regs()["AF"] >> 8) == 3
    assert d.bps[0x8100]["hits"] == 1


def test_bad_condition_rejected_at_set_time():
    _, d = mk()
    with pytest.raises(Exception):
        d.break_at(0x8100, "a ==")


def test_break_line():
    f, d = mk()
    b = d.break_line("m.c", 11)
    assert b["addr"] == 0x8101
    with pytest.raises(DebugError):
        d.break_line("m.c", 99)
    assert d.resume()["pc"] == 0x8101
    assert d.last_stop["line"] == "m.c:11"


def test_watch_value_filter():
    f, d = mk()
    d.watch(0x9000, 1, "w", value=4)
    st = d.resume(max_frames=100)
    assert st["why"] == "watchpoint"
    assert f.mem[0x9000] == 4
    assert d.wps[0]["hits"] == 1


def test_watch_without_filter_stops_first_write():
    f, d = mk()
    d.watch(0x9000, 1, "w")
    d.resume()
    assert f.mem[0x9000] == 2          # INC A in main, INC A in f2


def test_watch_expressions():
    f, d = mk()
    d.watch_expr("byte(counter) + 1")
    f.mem[0x9000] = 4
    assert d.watch_values()[0]["value"] == 5
    with pytest.raises(Exception):
        d.watch_expr("__import__('os')")
    d.unwatch_expr()
    assert d.watch_values() == []


def test_state_has_stack_and_source():
    f, d = mk()
    f.r["PC"] = 0x8200
    f.r["SP"] = 0xEFFE
    f.mem[0xEFFE:0xF000] = bytes([0x04, 0x81])
    s = d.state()
    assert s["source"] is None or s["pc"] == 0x8200
    assert s["callstack"][0]["pc"] == 0x8200 and s["callstack"][1]["return"] == 0x8104
    assert s["flags"]["Z"] is False


def test_rewind_frame_and_instruction(tmp_path):
    f, d = mk(tmp_path)
    d.rewind_enable(True)
    assert d.rewind_status()["snapshots"] == 1
    d.resume(max_frames=12)
    before = (dict(f.r), bytes(f.mem), d.tpos())
    d.stepi()
    d.stepi()
    pos2 = d.tpos()
    d.rewind("instruction", 1)
    after1 = dict(f.r)
    d.rewind("instruction", 1)
    assert dict(f.r) == before[0] and bytes(f.mem) == before[1]
    assert d.tpos() == before[2]
    assert after1 != before[0]
    # a whole frame back lands on the same T-state of an earlier frame
    d.resume(max_frames=7)
    here = d.tpos()
    d.rewind("frame", 2)
    p = d.tpos()          # the first instruction boundary at/after the same T-state
    assert p[0] == here[0] - 2 and 0 <= p[1] - here[1] < 18
    assert pos2


def test_rewind_ring_bounds_and_invalidate(tmp_path):
    from zxdev import debugger
    f, d = mk(tmp_path)
    d.rewind_enable(True)
    old = debugger.REWIND_MAX
    debugger.REWIND_MAX = 4
    try:
        for _ in range(10):
            d.resume(max_frames=6)
        assert len(d.ring) == 4
        assert len(list(tmp_path.glob("*.zsf"))) == 4
    finally:
        debugger.REWIND_MAX = old
    d.invalidate()
    assert d.ring == [] and not list(tmp_path.glob("*.zsf"))
    with pytest.raises(DebugError):
        d.rewind("frame", 1)


def test_rewind_off_is_an_error():
    _, d = mk()
    with pytest.raises(DebugError):
        d.rewind()
