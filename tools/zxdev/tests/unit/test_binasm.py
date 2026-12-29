"""sdk/tools/binasm.py: assemble BINARY data without z80asm's ~10 KB of memory per byte, to the same object."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
BINASM = REPO / "sdk" / "tools" / "binasm.py"
Z88DK = REPO / "third_party" / "ci-tools" / "z88dk"

# A stand-in for `zcc -c`: "assembles" DEFS n,fill and BINARY, keeps every other line's text, logs what it saw
FAKE = """
import os, re, sys
o = sys.argv.index("-o")
src, out = sys.argv[o - 1], sys.argv[o + 1]
dirs = ["."] + [a[2:] for a in sys.argv if a.startswith("-I")]
data = b""
for line in open(src):
    d = re.match(r"\\s*DEFS\\s+(\\d+)\\s*,\\s*(\\d+)", line)
    b = re.match(r'\\s*BINARY\\s+"([^"]+)"', line)
    if d:
        data += bytes([int(d[2])]) * int(d[1])
    elif b:
        data += open(next(p for p in (os.path.join(d, b[1]) for d in dirs) if os.path.isfile(p)), "rb").read()
    else:
        data += line.encode()
open(out, "wb").write(data)
open(sys.argv[1], "a").write(open(src).read() + "--\\n")
"""


def _run(tmp_path, asm, **files):
    (tmp_path / "src" / "gfx").mkdir(parents=True)
    for name, data in files.items():
        (tmp_path / "src" / "gfx" / (name + ".bin")).write_bytes(data)
    (tmp_path / "src" / "d.asm").write_text(asm)
    (tmp_path / "fake.py").write_text(FAKE)
    log = tmp_path / "seen.log"
    r = subprocess.run([sys.executable, str(BINASM), "src/d.asm", "out.o", "--", sys.executable,
                        str(tmp_path / "fake.py"), str(log), "-Isrc", "-c"], cwd=tmp_path, capture_output=True, text=True)
    return r, log.read_text() if log.exists() else ""


def test_binary_data_is_patched_in_without_the_assembler_reading_it(tmp_path):
    a, b = bytes(range(256)), b"\x00\xff" * 50
    r, seen = _run(tmp_path, 'SECTION BANK_1\nBINARY "gfx/a.bin"\nSECTION BANK_2\n  binary "gfx/b.bin" ; two\n',
                   a=a, b=b)
    assert r.returncode == 0, r.stderr
    assert "BINARY" not in seen.upper()
    assert (tmp_path / "out.o").read_bytes() == b"SECTION BANK_1\n" + a + b"SECTION BANK_2\n" + b


@pytest.mark.parametrize("asm", [
    "SECTION BANK_1\nnop\n",                                                                   # no BINARY
    'SECTION A\nBINARY "gfx/a.bin"\nSECTION B\nnop\nSECTION A\nBINARY "gfx/a.bin"\n',          # a section reopened
    'SECTION A\nBINARY "gfx/missing.bin"\n',                                                   # the assembler's error
])
def test_anything_else_goes_to_the_assembler_unchanged(tmp_path, asm):
    r, seen = _run(tmp_path, asm, a=b"abc")
    if "missing" in asm:
        assert r.returncode != 0 and not (tmp_path / "out.o").exists()
    else:
        assert r.returncode == 0, r.stderr
        assert seen == asm + "--\n"


@pytest.mark.skipif(not (Z88DK / "bin" / "z88dk-z80asm").exists(), reason="z88dk not provisioned")
def test_object_is_identical_to_z80asms_own(tmp_path):
    env = dict(os.environ, PATH=f"{Z88DK / 'bin'}{os.pathsep}{os.environ['PATH']}",
               ZCCCFG=str(Z88DK / "lib" / "config"))
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.bin").write_bytes(os.urandom(3000))
    (tmp_path / "src" / "d.asm").write_text(
        'SECTION BANK_16\nPUBLIC _a\n_a:\nBINARY "a.bin"\nDEFB 1, 2\nBINARY "a.bin"\n'
        'SECTION BANK_17\nALIGN 256\nBINARY "a.bin"\n')
    zcc = [shutil.which("zcc", path=env["PATH"]) or "zcc", "+zxn", "-vn", "-clib=sdcc_ix", "-Isrc", "-c"]
    subprocess.run(zcc + ["src/d.asm", "-o", "plain.o"], cwd=tmp_path, env=env, check=True)
    subprocess.run([sys.executable, str(BINASM), "src/d.asm", "patched.o", "--"] + zcc,
                   cwd=tmp_path, env=env, check=True)
    assert (tmp_path / "patched.o").read_bytes() == (tmp_path / "plain.o").read_bytes()
