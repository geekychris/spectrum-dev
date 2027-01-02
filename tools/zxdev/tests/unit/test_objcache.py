"""sdk/tools/objcache.py: games share the SDK's compiled objects; a change to what is compiled is a miss."""

import subprocess
import sys
from pathlib import Path

OBJCACHE = Path(__file__).resolve().parents[4] / "sdk" / "tools" / "objcache.py"

# A stand-in for zcc: -E "preprocesses" (source + the header found through -I), -c "compiles" and counts itself
FAKE = """
import os, sys
a = sys.argv[2:]
src, out = a[a.index("-o") - 1], a[a.index("-o") + 1]
inc = next(x[2:] for x in a if x.startswith("-I"))
text = open(os.path.join(inc, "h.h")).read() + open(src).read()
if "-E" not in a:
    open(sys.argv[1], "a").write("compiled\\n")
    text = "OBJ " + " ".join(x for x in a if x.startswith("-S")) + text
    if "BROKEN" in text:
        sys.exit(3)
open(out, "w").write(text)
"""


def _game(tmp_path, name, header="h1\n", flag="-SO3", source="int x;\n", toolchain="t1"):
    d = tmp_path / name
    (d / "src").mkdir(parents=True, exist_ok=True)
    (d / "src" / "h.h").write_text(header)
    (tmp_path / "sdk.c").write_text(source)
    (tmp_path / "fake.py").write_text(FAKE)
    log = tmp_path / "compiles.log"
    r = subprocess.run(
        [sys.executable, str(OBJCACHE), sys.executable, str(tmp_path / "fake.py"), str(log), flag, "-Isrc", "-c",
         "../sdk.c", "-o", "sdk.o"],
        cwd=d, capture_output=True, text=True,
        env={"ZX_OBJ_CACHE": str(tmp_path / "cache"), "ZX_TOOLCHAIN_ID": toolchain, "PATH": "/usr/bin:/bin"})
    compiles = len(log.read_text().splitlines()) if log.exists() else 0
    out = d / "sdk.o"
    return r, compiles, out.read_text() if out.exists() else None


def test_second_game_takes_the_first_games_object(tmp_path):
    _, first_compiles, first = _game(tmp_path, "one")
    r, compiles, second = _game(tmp_path, "two")
    assert r.returncode == 0, r.stderr
    assert (first_compiles, compiles, second) == (1, 1, first)


def test_a_change_to_header_flags_source_or_toolchain_compiles_again(tmp_path):
    _game(tmp_path, "one")
    changes = [{"header": "h2\n"}, {"flag": "-SO2"}, {"source": "int y;\n"}, {"toolchain": "t2"}]
    for n, change in enumerate(changes, start=2):
        assert _game(tmp_path, f"g{n}", **change)[1] == n, change


def test_a_failed_compile_is_not_cached(tmp_path):
    r, _, out = _game(tmp_path, "one", source="BROKEN\n")
    assert r.returncode == 3 and out is None
    assert _game(tmp_path, "two", source="BROKEN\n")[1] == 2
