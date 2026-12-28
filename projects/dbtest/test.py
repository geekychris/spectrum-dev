"""dbtest tests (./zx test dbtest): boots, logs, and the debugger works on its C source:
line info in the map, break at a C line, step over/out of the recursive fib, a conditional
breakpoint, a write watchpoint on `counter`, a watch expression."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))

from zxdev.dbginfo import DebugInfo  # noqa: E402
from zxdev.devtools import DevTools  # noqa: E402
from zxdev.emu import Emulator  # noqa: E402

HERE = Path(__file__).resolve().parent
TAP = HERE / "build" / "dbtest.tap"
SRC = (HERE / "src" / "main.c").read_text().splitlines()
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def ln(text):
    return next(i for i, s in enumerate(SRC, 1) if text in s)


from zxdev.emu import emulator_binary  # noqa: E402
if not emulator_binary().exists():
    print("SKIP: dbtest (emulator not built: scripts/build-emulator.sh)")
    sys.exit(0)
if not TAP.exists():
    print("SKIP: dbtest (not built: ./zx build dbtest needs z88dk or docker)")
    sys.exit(0)

dbg = DebugInfo.load(TAP.with_suffix(".map"))
check("map has C line info (built with -debug)", bool(dbg) and any(f.endswith("main.c") for f in dbg.files))
check("fib is a function with lines", dbg.fn_of(dbg.addrs_of("main.c", ln("return fib(n - 1)"))[0]) == "_fib"
      if dbg.addrs_of("main.c", ln("return fib(n - 1)")) else False)

with Emulator(machine="48k") as emu:
    emu.load(TAP)
    check("boots and logs ready", emu.run_until("dbtest: ready", 2000))
    t = DevTools(emu)
    fib_line = ln("return fib(n - 1)")
    t.break_line("main.c", fib_line)
    r = t.dbg_resume(300)
    check("break at a C line", r["why"] == "breakpoint" and r["line"].endswith(f"main.c:{fib_line}"), str(r))
    s = t.debug_state()
    check("source and function in the state", s["source"]["function"] == "_fib" and s["source"]["line"] == fib_line)
    check("call stack shows fib called from tick", any("tick" in (f.get("symbol") or "") for f in s["callstack"]), str(s["callstack"][:4]))
    sp = emu.regs()["SP"]
    emu.delete()                    # the line's breakpoint would stop the step out in fib(n - 1)
    t.step_out()
    check("step out of fib returns to the caller", emu.regs()["SP"] > sp)
    t.break_if("fib", "byte(counter) == 3")         # (sdcc passes n on the stack: use the global)
    r = t.dbg_resume(300)
    check("conditional breakpoint stops only when true", r["why"] == "breakpoint" and emu.peek16("counter") == 3, str(r))
    emu.delete()
    t.watch_ex("counter", 2, "w")
    r = t.dbg_resume(100)
    check("write watchpoint on counter", r["why"] == "watchpoint", str(r))
    emu.delete()
    t.watch_expr("word(counter) + 1")
    check("watch expression", t.debug_state()["watches"][0]["value"] == emu.peek16("counter") + 1)

print(f"{'FAIL' if failures else 'PASS'}: dbtest")
sys.exit(1 if failures else 0)
