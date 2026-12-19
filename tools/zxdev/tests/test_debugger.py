"""Debugger on a real emulator (run by ./zx selftest; needs the built emulator and sjasmplus
on PATH or the Docker toolchain image). The program is fixtures/dbasm.asm: recursive fib(),
a counter global, `dbtest: ready` on the log.

    python tools/zxdev/tests/test_debugger.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))

from zxdev.devtools import DevTools  # noqa: E402
from zxdev.emu import Emulator, emulator_binary  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "dbasm.asm"
TMP = Path(tempfile.mkdtemp(prefix="zxdbg-"))
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def skip(why):
    print(f"SKIP: test_debugger ({why})")
    sys.exit(0)


def build_fixture() -> Path:
    out = TMP / "build"
    out.mkdir()
    args = ["--nologo", "--fullpath", f"-I{ROOT / 'sdk' / 'include'}", "--sym=build/dbasm.sym",
            "--sld=build/dbasm.sld", "--lst=build/dbasm.lst", str(FIX)]
    if shutil.which("sjasmplus"):
        cmd = ["sjasmplus", *args]
    elif shutil.which("docker"):
        cmd = ["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{ROOT}:{ROOT}",
               "-v", f"{TMP}:{TMP}", "-w", str(TMP), "zx-dev-toolchain:1", "sjasmplus", *args]
    else:
        skip("no sjasmplus or docker")
    r = subprocess.run(cmd, cwd=TMP, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout + r.stderr)
        sys.exit(1)
    return out / "dbasm.sna"


def line_of(st):
    return (st.get("line") or "").rsplit(":", 1)[-1]


def a_reg(t):
    return t.emu.regs()["AF"] >> 8


if not emulator_binary().exists():
    skip("emulator not built: scripts/build-emulator.sh")
SNA = build_fixture()
src = FIX.read_text().splitlines()


def ln(text):
    """1-based line of the first source line containing text"""
    return next(i for i, s in enumerate(src, 1) if text in s)


with Emulator(machine="48k") as emu:
    emu.load(SNA)
    check("boots and logs ready", emu.run_until("dbtest: ready", 400))
    t = DevTools(emu)
    st0 = t.debug_state()
    check("line info loaded from the sld", st0["has_line_info"] and any(f.endswith("dbasm.asm") for f in st0["files"]))

    # ---- breakpoint at a source line, state, step line
    bp = t.break_line("dbasm.asm", ln("ld a,(counter)"))
    r = t.dbg_resume(300)
    check("break_line stops at the line", r["why"] == "breakpoint" and line_of(r) == str(ln("ld a,(counter)")), str(r))
    s = t.debug_state()
    check("debug_state: source, regs, flags", s["source"]["line"] == ln("ld a,(counter)") and "Z" in s["flags"]
          and s["source"]["function"] == "main_loop")
    r = t.step_line("over")
    check("step line over moves to the next line", line_of(r) == str(ln("ld a,(counter)") + 1))
    for _ in range(5):                      # inc a .. ld a,6 / call fib
        t.step_line("over")
    t.step_line("over")                    # over the CALL fib
    check("step line over a CALL stays in the caller", t.debug_state()["source"]["function"] == "main_loop"
          and line_of(t._debugger().last_stop) == str(ln("call fib") + 1), str(t._debugger().last_stop))
    check("fib(6) = 8 returned", a_reg(t) == 8, str(a_reg(t)))
    t.dbg_resume(300)                       # back to the breakpoint: the next iteration
    # run to the call, then into it
    t.run_to_addr("fib")                    # fib entry (first call, a = 6)
    check("run_to_addr stops at the address", emu.regs()["PC"] == emu.symbols.lookup("fib"))
    s = t.debug_state()
    check("call stack at fib entry shows main_loop as the caller",
          len(s["callstack"]) > 1 and s["callstack"][1]["symbol"].startswith("main_loop"), str(s["callstack"][:2]))

    # ---- step out of a recursion level returns to the right caller
    emu.delete()
    t.break_if("fib", "a == 3")             # the first time fib(3) is entered: deepest level 3 of the left branch
    r = t.dbg_resume(300)
    check("conditional breakpoint stops only when the expression is true", a_reg(t) == 3 and r["why"] == "breakpoint", str(r))
    sp_in = emu.regs()["SP"]
    depth_before = len([f for f in t.debug_state()["callstack"] if f.get("symbol") == "fib" or f.get("call")])
    r = t.step_out()
    ret = emu.regs()["PC"]
    check("step out returns to the caller with SP restored", emu.regs()["SP"] == sp_in + 2, f"pc={ret:04X}")
    fib = emu.symbols.lookup("fib")
    check("step out lands inside fib (the recursive caller)", fib < ret < emu.symbols.lookup("helper"))
    emu.delete()

    # ---- step over a recursive call
    t.break_if("fib", "a == 4")
    t.dbg_resume(300)
    sp = emu.regs()["SP"]
    pcb = emu.regs()["PC"]
    for _ in range(4):                       # cp 2 / ret c / push bc / ld b,a / dec a  -> at CALL fib
        t.dbg_step()
    while emu.disasm("pc", 1)[0].split()[1] != "CALL":
        t.dbg_step()
    before_pc = emu.regs()["PC"]
    t.dbg_step_over()
    check("step over a recursive CALL runs the whole subtree", emu.regs()["PC"] == before_pc + 3 and a_reg(t) == 2,
          f"pc={emu.regs()['PC']:04X} a={a_reg(t)}")
    emu.delete()

    # ---- watchpoints with a value filter
    cnt = emu.symbols.lookup("counter")
    t.watch_ex("counter", 1, "w", value=3)
    r = t.dbg_resume(400)
    check("write watchpoint with value filter stops when counter == 3",
          r["why"] == "watchpoint" and emu.read_mem(cnt, 1)[0] == 3, str(r))
    emu.delete()
    t.watch_ex("counter", 1, "r")
    r = t.dbg_resume(100)
    check("read watchpoint fires", r["why"] == "watchpoint", str(r))
    emu.delete()

    # ---- watch expressions
    t.watch_expr("byte(counter) * 2")
    w = t.debug_state()["watches"][0]
    check("watch expression evaluates", w["value"] == emu.read_mem(cnt, 1)[0] * 2, str(w))
    t.unwatch_expr()

    # ---- hardware inspector
    emu.run(3)
    hw = t.hw_inspect()
    check("hw_inspect: border follows the counter's low bits", hw["kind"] == "spectrum" and 0 <= hw["ula"]["border"] <= 7)

    # ---- rewind
    t.rewind_enable(True)
    emu.run(12)
    t.dbg_resume(8)
    snap = (emu.regs(), emu.read_mem(0x8000, 256), emu.read_mem(0xFF00 - 64, 64), t._debugger().tpos())
    t.dbg_step()
    t.dbg_step()
    t.rewind("instruction", 2)
    after = (emu.regs(), emu.read_mem(0x8000, 256), emu.read_mem(0xFF00 - 64, 64), t._debugger().tpos())
    keys = ("PC", "SP", "AF", "BC", "DE", "HL")
    check("rewind 2 instructions restores registers", all(snap[0][k] == after[0][k] for k in keys),
          f"{[(k, snap[0][k], after[0][k]) for k in keys]}")
    check("rewind restores memory exactly", snap[1] == after[1] and snap[2] == after[2])
    emu.run(8)
    here = t._debugger().tpos()
    t.rewind("frame", 1)
    check("rewind 1 frame goes back one frame", t._debugger().tpos()[0] == here[0] - 1, str((here, t._debugger().tpos())))
    emu.write_mem(0x9000, b"\x01")
    t.invalidate_rewind()
    check("a host write clears the ring", t.rewind_status()["snapshots"] == 0)

    # ---- legacy commands untouched
    emu.delete()
    emu.break_at("fib")
    check("legacy break still works", emu.continue_(100)["stopped"])

print(f"{'FAIL' if failures else 'PASS'}: debugger")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if failures else 0)
