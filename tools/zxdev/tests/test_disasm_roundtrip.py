"""Disassembler round trip: image -> sjasmplus source -> sjasmplus -> the same bytes.

Cases: the asm programs (asm48, the debugger fixture) always; hello48, sdktestnext, dbtest (C, z88dk)
when their build outputs exist (./zx build <p>; needs z88dk or Docker). With ZX_REQUIRE_C_ROUNDTRIP=1 a
missing C build is a failure. Needs sjasmplus on PATH or the Docker toolchain image, else it is skipped.

    python tools/zxdev/tests/test_disasm_roundtrip.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dbfixture  # noqa: E402
from zxdev import disasm  # noqa: E402
from zxdev.loaders import load_file  # noqa: E402
from zxdev.symbols import Symbols  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="zxrt-"))
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def sjasm(args, cwd):
    if shutil.which("sjasmplus"):
        cmd = ["sjasmplus", *args]
    elif shutil.which("docker"):
        cmd = ["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{TMP}:{TMP}",
               "-w", str(cwd), dbfixture.toolchain_image(), "sjasmplus", *args]
    else:
        print("SKIP: test_disasm_roundtrip (no sjasmplus or docker)")
        sys.exit(0)
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def trim(img):
    """the program part of a memory image: first to last non-zero byte of the first loaded range"""
    out = {}
    for start, data in sorted(img.ranges.items()):
        nz = [i for i, b in enumerate(data) if b]
        if nz:
            out[start + nz[0]] = bytes(data[nz[0]:nz[-1] + 1])
    return disasm.Image(out)


def roundtrip(name, path, symbols=None):
    L = load_file(path)
    img = trim(L.image)
    syms = symbols.addr if symbols else {}
    syms = {n: a for n, a in syms.items() if a <= 0xFFFF and img.present(a) and not n.startswith(("l_", "i_", "__"))}
    lst = disasm.analyze(img, entries=[L.entry] if L.entry is not None else [], symbols=syms, z80n=L.z80n)
    d = TMP / "work" / name
    d.mkdir(parents=True)
    text = disasm.export_sjasmplus(lst, name)
    segs = img.segments()
    for s, e in segs:
        text += f'    SAVEBIN "seg_{s:04X}.bin", ${s:04X}, {e - s}\n'
    (d / "out.asm").write_text(text)
    r = sjasm(["--nologo", "out.asm"], d)
    errs = [ln for ln in (r.stdout + r.stderr).splitlines() if "error" in ln.lower()][:5]
    check(f"{name}: exported source assembles", r.returncode == 0, "; ".join(errs))
    if r.returncode:
        return
    for s, e in segs:
        got = (d / f"seg_{s:04X}.bin").read_bytes()
        want = bytes(img.read(a) for a in range(s, e))
        check(f"{name}: ${s:04X}-${e - 1:04X} is byte-identical ({len(want)} bytes)", got == want,
              f"first difference at +{next((i for i, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))}")
    code = sum(1 for it in lst.items if it.kind == "code")
    check(f"{name}: code was found (not all db)", code > 0, f"{code} instructions")


# the asm programs built here
fx = dbfixture.build(TMP / "fixture")
if fx is None:
    print("SKIP: test_disasm_roundtrip (no sjasmplus or docker)")
    sys.exit(0)
roundtrip("dbasm", fx, Symbols.load(fx.with_suffix(".sym")))

asm48 = ROOT / "projects" / "asm48" / "build" / "asm48.sna"
if asm48.exists():
    roundtrip("asm48", asm48, Symbols.load(asm48.with_suffix(".sym")))
else:
    print("  skip asm48 (./zx build asm48 first)")

# the C programs (z88dk builds)
for proj, ext in (("hello48", ".tap"), ("sdktestnext", ".nex"), ("dbtest", ".tap")):
    img = ROOT / "projects" / proj / "build" / f"{proj}{ext}"
    if img.exists():
        roundtrip(proj, img, Symbols.load(img.with_suffix(".map")))
    elif os.environ.get("ZX_REQUIRE_C_ROUNDTRIP") == "1":
        check(f"{proj}: built", False, f"./zx build {proj} first")
    else:
        print(f"  skip {proj} (./zx build {proj} first)")

print(f"{'FAIL' if failures else 'PASS'}: disasm round trip")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if failures else 0)
