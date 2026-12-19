"""scripts/ci-prcheck.sh: fast mode passes, toolchain-less heavy tests SKIP with a reason, strict mode fails on SKIP."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "scripts" / "ci-prcheck.sh"


def run(tmp_path, **env):
    # stage 1 is stubbed with a fake `python` so this test does not recurse into the unit suite
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    fake = bindir / "python"
    fake.write_text(f'#!/bin/sh\ncase "$*" in *playwright*) exit 1;; *pytest*|*test_tools*) exit 0;; esac\nexec {sys.executable} "$@"\n')
    fake.chmod(0o755)
    e = {"PRCHECK_NO_VENV": "1", "PRCHECK_NO_TOOLS": "1", "PATH": f"{bindir}:/usr/bin:/bin", "TMPDIR": str(tmp_path), "HOME": str(tmp_path)}
    e.update(env)
    return subprocess.run(["bash", str(SCRIPT)], cwd=ROOT, env=e, capture_output=True, text=True)


@pytest.mark.skipif(not SCRIPT.exists(), reason="script missing")
def test_fast_mode_passes(tmp_path):
    r = run(tmp_path, PRCHECK_FAST="1")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SKIP" not in r.stdout


def test_missing_toolchain_skips_with_reason(tmp_path):
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    skips = [ln for ln in r.stdout.splitlines() if ln.startswith("SKIP: ")]
    assert len(skips) >= 5
    assert not any("docker" in s for s in skips), "docker is not a toolchain requirement"
    assert all("(" in s and s.endswith(")") for s in skips), skips


def test_strict_turns_skip_into_failure(tmp_path):
    r = run(tmp_path, PRCHECK_STRICT="1")
    assert r.returncode == 1
    assert "strict" in r.stdout


def test_failing_stage1_fails(tmp_path):
    r = run(tmp_path, PRCHECK_FAST="1")
    assert r.returncode == 0
    bindir = tmp_path / "bin"
    (bindir / "python").write_text("#!/bin/sh\nexit 1\n")
    e = {"PRCHECK_NO_VENV": "1", "PATH": f"{bindir}:/usr/bin:/bin", "TMPDIR": str(tmp_path), "PRCHECK_FAST": "1"}
    r = subprocess.run(["bash", str(SCRIPT)], cwd=ROOT, env=e, capture_output=True, text=True)
    assert r.returncode == 1


ALL_HEAVY = "debugger,disasm round trip,disasm coverage,dbtest,asm48 walkthrough replay,ui"


def test_allowed_skip_is_reported_but_not_fatal_in_strict(tmp_path):
    r = run(tmp_path, PRCHECK_STRICT="1", PRCHECK_ALLOW_SKIP=ALL_HEAVY)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SKIP: dbtest (" in r.stdout and "allowed by PRCHECK_ALLOW_SKIP" in r.stdout
    assert "SKIP*" in r.stdout and "dbtest (allowed:" in r.stdout


def test_allow_list_is_per_name(tmp_path):
    allow = ALL_HEAVY.replace("debugger,", "")  # debugger not allowed -> still fatal
    r = run(tmp_path, PRCHECK_STRICT="1", PRCHECK_ALLOW_SKIP=allow)
    assert r.returncode == 1
    assert "SKIPs are failures in strict mode" in r.stdout


def _ui_run(tmp_path, libs, **env):
    marker = ROOT / "build" / "chromium-missing-libs.txt"
    had = marker.read_text() if marker.exists() else None
    marker.parent.mkdir(exist_ok=True)
    try:
        if libs is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_text(libs)
        return run(tmp_path, PRCHECK_STRICT="1", PRCHECK_ALLOW_SKIP=ALL_HEAVY.replace(",ui", ""), **env)
    finally:
        if had is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_text(had)


def test_ui_skip_fatal_in_strict(tmp_path):
    r = _ui_run(tmp_path, None)
    assert r.returncode == 1
    assert "SKIPs are failures" in r.stdout


def test_ui_allow_requires_marker(tmp_path):
    r = _ui_run(tmp_path, None, PRCHECK_ALLOW_UI_SKIP_NO_LIBS="1")
    assert r.returncode == 1


def test_ui_allow_with_marker(tmp_path):
    r = _ui_run(tmp_path, "\tlibnss3.so => not found\n", PRCHECK_ALLOW_UI_SKIP_NO_LIBS="1")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SKIP*" in r.stdout and "libnss3" in r.stdout
