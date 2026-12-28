"""Build tests/fixtures/dbasm.asm (the debugger test program) with sjasmplus from PATH or the
Docker toolchain image. Returns the .sna path, or None when neither is available."""
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).resolve().parent / "fixtures" / "dbasm.asm"


def toolchain_image() -> str:
    """TOOLCHAIN_IMAGE from scripts/lib.sh (the image bin/zx-make builds with)"""
    for line in (ROOT / "scripts" / "lib.sh").read_text().splitlines():
        if line.startswith("TOOLCHAIN_IMAGE="):
            return line.split("=", 1)[1].strip().strip('"')
    raise RuntimeError("no TOOLCHAIN_IMAGE in scripts/lib.sh")


def build(tmp: Path) -> Path | None:
    out = tmp / "build"
    out.mkdir(parents=True, exist_ok=True)
    args = ["--nologo", "--fullpath", f"-I{ROOT / 'sdk' / 'include'}", "--sym=build/dbasm.sym",
            "--sld=build/dbasm.sld", "--lst=build/dbasm.lst", str(FIX)]
    if shutil.which("sjasmplus"):
        cmd = ["sjasmplus", *args]
    elif shutil.which("docker"):
        cmd = ["docker", "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-v", f"{ROOT}:{ROOT}",
               "-v", f"{tmp}:{tmp}", "-w", str(tmp), toolchain_image(), "sjasmplus", *args]
    else:
        return None
    r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    return out / "dbasm.sna"
