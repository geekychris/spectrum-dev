"""Execution trace for the disassembler on a real emulator (zxh-cov): the debugger fixture's
code is marked executed, data is not, the trace-derived listing differs from the static one only
where expected, and a reset clears it. Needs the emulator built with zxh-cov and sjasmplus/Docker.

    python tools/zxdev/tests/test_disasm_coverage.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dbfixture  # noqa: E402
from zxdev import disasm  # noqa: E402
from zxdev.devtools import DevTools  # noqa: E402
from zxdev.emu import Emulator, emulator_binary  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="zxcov-"))
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


if not emulator_binary().exists():
    print("SKIP: test_disasm_coverage (emulator not built)")
    sys.exit(0)
SNA = dbfixture.build(TMP)
if SNA is None:
    print("SKIP: test_disasm_coverage (no sjasmplus or docker)")
    sys.exit(0)

with Emulator(machine="48k") as emu:
    emu.load(SNA)
    emu.run_until("dbtest: ready", 400)
    t = DevTools(emu)
    st = t.coverage("status")
    if not st["emulator_has_zxh_cov"]:
        print("SKIP: test_disasm_coverage (emulator has no zxh-cov: scripts/build-emulator.sh)")
        sys.exit(0)
    r = t.coverage("capture", frames=20)
    check("capture reports an exact trace", r["trace_quality"] == "exact" and r["addresses"] > 20, str(r))
    pcs = t._cov()["pcs"]
    sym = emu.symbols.lookup
    fib, helper, counter = sym("fib"), sym("helper"), sym("counter")
    check("fib and helper bytes are executed code", fib in pcs and helper in pcs)
    check("the data bytes are not executed", counter not in pcs and counter + 1 not in pcs)
    check("a mid-instruction address is not a start", (fib + 1) not in pcs)

    # the trace-driven listing: executed addresses are code from the trace even without a static path
    img = disasm.Image.flat(0, emu.read_mem(0, 0x10000))
    traced = disasm.analyze(img, entries=[], trace=pcs, symbols={})
    static_only = disasm.analyze(img, entries=[], symbols={})
    tcode = {it.addr for it in traced.items if it.kind == "code" and it.source == "trace"}
    check("trace marks main/fib code with no entry point", fib in tcode and sym("main_loop") in tcode)
    check("without a trace and entry nothing is found in user memory",
          not any(it.kind == "code" and 0x8000 <= it.addr < 0x9000 for it in static_only.items))
    lst, _, _ = t._listing()
    check("the session listing has the counter as data", not any(it.kind == "code" and it.addr == counter for it in lst.items))

    t.coverage("clear")
    check("clear empties the trace", t.coverage("status")["addresses"] == 0)
    t.coverage("capture", frames=3)
    emu.reset(hard=True)
    t.reset_coverage()
    check("a reset clears coverage", t.coverage("status")["addresses"] == 0)

print(f"{'FAIL' if failures else 'PASS'}: disasm coverage")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if failures else 0)
