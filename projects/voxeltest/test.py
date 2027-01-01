"""voxeltest (./zx test voxeltest): the SDK's voxel terrain (voxel.h, voxel_draw.asm) on the Next.

A tech demo, so it checks its own output: each of the three views' row checksum must equal what
voxel.c's C reference draws on the host (tools/host_ref.c, built here), the Layer 2 back buffer
must match the host's picture pixel for pixel, each view must draw in under a frame budget, and
the whole run (SPACE between views) is recorded from reset and replayed twice with every frame
hash matching. The 16K height map lives in bank 20 (Makefile BANKED_BSS, sdk/include/zxbank.h).
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "zxdev" / "src"))

from zxdev.emu import Emulator  # noqa: E402

NEX = HERE / "build" / "voxeltest.nex"
TRACE = HERE / "build-trace"
REC = HERE / "build" / "views.json"
SHOTS = HERE / "screenshots"
SDK = ROOT / "sdk"
failures = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'} {name}{f'  ({detail})' if detail and not ok else ''}")
    if not ok:
        failures.append(name)


def host_reference():
    """build tools/host_ref.c with the host's cc; returns ({view: sum}, {view: pixels})"""
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc:
        return None, None
    TRACE.mkdir(exist_ok=True)
    exe = TRACE / "host_ref"
    src = [HERE / "tools" / "host_ref.c", HERE / "src" / "scene.c", HERE / "src" / "heights.c",
           SDK / "src" / "next" / "voxel.c", SDK / "src" / "fix16.c", SDK / "src" / "fix16_tab.c"]
    subprocess.run([cc, "-O1", "-I", str(HERE / "src"), "-I", str(SDK / "include"), "-I", str(SDK / "vendor" / "retro-cores" / "z80" / "include"), *map(str, src), "-o", str(exe)],
                   check=True)
    out = subprocess.run([str(exe), str(TRACE)], check=True, capture_output=True, text=True).stdout
    sums = {int(k): int(s) for k, s in re.findall(r"view (\d+) sum (\d+)", out)}
    pics = {k: (TRACE / f"view{k}.pgm").read_bytes()[-256 * 96:] for k in sums}
    return sums, pics


def back_buffer(e):
    """the 96 rows drawn, read from Layer 2's back buffer (3 8K pages from bank l2_back)"""
    b = e.read_mem("l2_back", 1)[0]
    return b"".join(e.read_mem(0, 8192, page=2 * b + k) for k in range(3))


if not NEX.exists():
    print(f"FAIL: {NEX} not built (./zx build voxeltest)")
    sys.exit(1)

ref_sums, ref_pics = host_reference()
check("host reference builds and draws three views", ref_sums is not None and len(ref_sums) == 3, str(ref_sums))

SHOTS.mkdir(exist_ok=True)
with Emulator(machine="next") as e:
    e.load(NEX)
    e.record_input("start", from_reset=True)
    check("boots: the landscape is made", e.run_until("vox: ready", 300))
    m = re.search(r"^_heights\s+= \$([0-9A-F]+) .*BANK_20", (HERE / "build" / "voxeltest.map").read_text(), re.M)
    check("the height map is in bank 20 at 0x0000 (page 40 << 16)", m is not None and int(m.group(1), 16) == 0x280000,
          m.group(1) if m else "not in the map")
    views = []
    for k in range(3):
        check(f"view {k} drawn", e.run_until(f"vox: view {k} ", 600))
        fb = back_buffer(e)                          # before vox_sky paints the sky
        e.run(1)                                     # the rest of the log line
        m = re.search(rf"vox: view {k} slices (\d+) sum (\d+) lines (\d+)", e.log(0))
        if not m:
            check(f"view {k} logged", False)
            continue
        slices, s, lines = (int(v) for v in m.groups())
        views.append((slices, s, lines))
        if ref_sums:
            check(f"view {k}: the checksum is the C reference's ({ref_sums.get(k)})", s == ref_sums.get(k), str(s))
            diff = sum(1 for a, b in zip(fb, ref_pics[k]) if a != b)
            check(f"view {k}: every pixel is the C reference's", diff == 0, f"{diff} pixels differ")
        check(f"view {k}: {slices} slices", slices == 30)
        check(f"view {k}: drawn in under 16 frames ({lines} raster lines)", 0 < lines < 16 * 312, str(lines))
        check(f"view {k} shown", e.run_until(f"vox: shown {k}", 10))
        e.run(2)
        e.screenshot(SHOTS / f"view{k}.png", border=False)
        if k < 2:
            e.press("SPACE")
    check("done after the third view", e.run_until("vox: done", 300))
    rec = e.record_input("save", REC)
    print(f"  recorded {rec['frames']} frames, {rec['events']} input changes")

seqs = []
for i in range(2):
    with Emulator(machine="next") as e:
        r = e.replay(REC)
        seqs.append([h for _, h in r["hashes"]])
        check(f"replay {i + 1}: every frame hash matches the recording", r["ok"],
              f"{r.get('mismatches')} mismatches, first at {r.get('first_mismatch')}")
check("two replays give identical screens", len(seqs) == 2 and seqs[0] == seqs[1] and len(seqs[0]) > 100)

print(f"{'FAIL' if failures else 'PASS'}: voxeltest")
sys.exit(1 if failures else 0)
