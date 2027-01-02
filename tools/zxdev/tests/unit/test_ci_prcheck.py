"""scripts/ci-prcheck.sh: fast mode passes, toolchain-less heavy tests SKIP with a reason, strict mode fails on SKIP."""
import os
import re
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
    fake.write_text(f'#!/bin/sh\ncase "$*" in *"import playwright"*) [ -n "${{FAKE_UI_REASON+x}}" ] && exit 0; exit 1;; *tests/ui*) if [ "${{FAKE_UI_RC:-0}}" != 0 ]; then echo "1 failed"; exit 1; fi; [ -n "${{FAKE_UI_REASON:-}}" ] && {{ echo "SKIPPED [1] conftest.py:30: $FAKE_UI_REASON"; echo "1 skipped"; }}; exit 0;; *pytest*|*test_tools*) exit 0;; esac\nexec {sys.executable} "$@"\n')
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
    assert any(s.startswith("SKIP: asm48 test (") for s in skips), skips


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


# every game with a walkthrough, discovered as the script does it
WALKTHROUGHS = sorted(p.parent.name for p in (ROOT / "projects").glob("*/walkthrough.inputs"))
ALL_HEAVY = ",".join(["debugger", "disasm round trip", "disasm coverage", "dbtest", "asm48 test", "ui",
                      *(f"{g} walkthrough replay" for g in WALKTHROUGHS)])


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


def _ui_run(tmp_path, libs, log=None, reason="no Chromium (full stderr in build/ui/chromium-launch.log)", ui_rc=0, **env):
    marker = ROOT / "build" / "chromium-missing-libs.txt"
    llog = ROOT / "build" / "ui" / "chromium-launch.log"
    had = marker.read_text() if marker.exists() else None
    hadlog = llog.read_text() if llog.exists() else None
    marker.parent.mkdir(exist_ok=True)
    llog.parent.mkdir(parents=True, exist_ok=True)
    fakebin = tmp_path / "bin"
    fakebin.mkdir(exist_ok=True)
    for n in ("sjasmplus", "zesarux"):
        (fakebin / n).write_text("#!/bin/sh\nexit 0\n")
        (fakebin / n).chmod(0o755)
    try:
        if log is None:
            llog.unlink(missing_ok=True)
        else:
            llog.write_text(log)
        env["FAKE_UI_REASON"], env["FAKE_UI_RC"] = reason, str(ui_rc)
        if libs is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_text(libs)
        return run(tmp_path, PRCHECK_STRICT="1", PRCHECK_ONLY="ui", PRCHECK_NO_TOOLS="0", PRCHECK_ZESARUX=str(fakebin / "zesarux"), **env)
    finally:
        if had is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_text(had)
        if hadlog is None:
            llog.unlink(missing_ok=True)
        else:
            llog.write_text(hadlog)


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


LIBS_LOG = "chrome-headless-shell: error while loading shared libraries: libglib-2.0.so.0\n"
OTHER_LOG = "BrowserType.launch: Target page, context or browser has been closed\n"


def test_ui_skip_allowed_when_log_has_missing_libs(tmp_path):
    r = _ui_run(tmp_path, None, log=LIBS_LOG, PRCHECK_ALLOW_UI_SKIP_NO_LIBS="1")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SKIP*" in r.stdout and "allowed by PRCHECK_ALLOW_UI_SKIP_NO_LIBS" in r.stdout


def test_ui_skip_fatal_other_chromium_failure(tmp_path):
    r = _ui_run(tmp_path, None, log=OTHER_LOG, PRCHECK_ALLOW_UI_SKIP_NO_LIBS="1")
    assert r.returncode == 1
    assert "SKIPs are failures" in r.stdout


def test_ui_skip_fatal_without_flag_even_with_libs_log(tmp_path):
    r = _ui_run(tmp_path, None, log=LIBS_LOG)
    assert r.returncode == 1


def test_ui_skip_fatal_when_reason_not_chromium(tmp_path):
    r = _ui_run(tmp_path, None, log=LIBS_LOG, reason="something else", PRCHECK_ALLOW_UI_SKIP_NO_LIBS="1")
    assert r.returncode == 1


def test_ui_failure_still_fails(tmp_path):
    r = _ui_run(tmp_path, None, log=LIBS_LOG, ui_rc=1, PRCHECK_ALLOW_UI_SKIP_NO_LIBS="1")
    assert r.returncode == 1
    assert "FAIL" in r.stdout


def _c_run(tmp_path, failing="", zx=""):
    """full heavy stage with fake tools: `python` and zx only log their calls"""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    calls = tmp_path / "calls.log"
    scripts = {
        "python": f'echo "python $* [C=${{ZX_REQUIRE_C_ROUNDTRIP:-}}]" >>"{calls}"',
        "zx": f'echo "zx $*" >>"{calls}"; {zx.replace("{calls}", str(calls)) or ":"}; [ "$2" != "{failing}" ]',
        "zcc": "exit 0", "sjasmplus": "exit 0", "zesarux": "exit 0",
    }
    for name, body in scripts.items():
        (bindir / name).write_text(f"#!/bin/sh\n{body}\n")
        (bindir / name).chmod(0o755)
    e = {"PRCHECK_NO_VENV": "1", "PATH": f"{bindir}:/usr/bin:/bin", "TMPDIR": str(tmp_path), "HOME": str(tmp_path),
         "PRCHECK_STRICT": "1", "PRCHECK_ZESARUX": str(bindir / "zesarux"), "PRCHECK_ZX": str(bindir / "zx")}
    r = subprocess.run(["bash", str(SCRIPT)], cwd=ROOT, env=e, capture_output=True, text=True)
    return r, calls.read_text().splitlines()


def test_c_projects_built_before_round_trip(tmp_path):
    r, calls = _c_run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    trip = next(i for i, c in enumerate(calls) if "test_disasm_roundtrip.py" in c)
    for p in ("hello48", "sdktestnext", "dbtest", "asm48"):
        assert calls.index(f"zx build {p}") < trip
    assert calls[trip].endswith("[C=1]")
    assert any("projects/dbtest/test.py" in c for c in calls)
    assert any("projects/asm48/test.py" in c for c in calls)
    assert "SKIP" not in r.stdout


@pytest.mark.parametrize("project", ["hello48", "dbtest", "asm48"])
def test_c_build_failure_fails_gate(tmp_path, project):
    r, calls = _c_run(tmp_path, failing=project)
    assert r.returncode == 1
    assert f"FAIL: build {project}" in r.stdout
    assert any("projects/dbtest/test.py" in c for c in calls) == (project != "dbtest")


def test_every_walkthrough_is_built_and_replayed(tmp_path):
    r, calls = _c_run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "SKIP" not in r.stdout
    for g in WALKTHROUGHS:
        build = next(i for i, c in enumerate(calls) if c == f"zx build {g}" or c.startswith(f"zx build {g} "))
        replay = next(i for i, c in enumerate(calls) if f"projects/{g}/test_walkthrough.py" in c)
        assert build < replay, g


def test_walkthrough_games_run_side_by_side_and_share_sdk_objects(tmp_path):
    r, calls = _c_run(tmp_path, zx='echo "start $2 $ZX_OBJ_CACHE" >>"{calls}"; sleep 0.2; echo "end $2" >>"{calls}"')
    assert r.returncode == 0, r.stdout + r.stderr
    events = [c.split() for c in calls if c.split()[0] in ("start", "end") and c.split()[1] in WALKTHROUGHS
              and c.split()[1] != "asm48"]
    running = peak = 0
    for event in events:
        running += 1 if event[0] == "start" else -1
        peak = max(peak, running)
    assert 1 < peak <= 4
    assert {e[2] for e in events if e[0] == "start"} == {str(ROOT / "build" / "objcache")}
    rows = re.findall(r"PASS\s+(\S+) walkthrough replay", r.stdout)
    assert rows == ["asm48", *(g for g in WALKTHROUGHS if g != "asm48")], "rows stay in one order"


def test_walkthrough_build_failure_fails_gate(tmp_path):
    r, calls = _c_run(tmp_path, failing="dot_chase")
    assert r.returncode == 1
    assert "FAIL: build dot_chase" in r.stdout
    assert not any("projects/dot_chase/test_walkthrough.py" in c for c in calls)
    assert any("projects/emberkeep/test_walkthrough.py" in c for c in calls)


def test_verify_has_no_allow_skip():
    verify = next(ln for ln in (ROOT / "cloudstack.build.yaml").read_text().splitlines() if ln.strip().startswith("verify:"))
    assert "PRCHECK_STRICT=1" in verify
    assert "PRCHECK_ALLOW_SKIP" not in verify


def _fast_run_with_output(tmp_path, unit, sdk):
    """fast mode with a fake `python` that prints the given pytest and script-test output"""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (tmp_path / "unit.txt").write_text(unit)
    (tmp_path / "sdk.txt").write_text(sdk)
    fake = bindir / "python"
    fake.write_text(f'#!/bin/sh\ncase "$*" in *pytest*) cat "{tmp_path}/unit.txt";; *) cat "{tmp_path}/sdk.txt";; esac\n')
    fake.chmod(0o755)
    e = {"PRCHECK_NO_VENV": "1", "PRCHECK_NO_TOOLS": "1", "PATH": f"{bindir}:/usr/bin:/bin", "TMPDIR": str(tmp_path),
         "HOME": str(tmp_path), "PRCHECK_FAST": "1", "PRCHECK_STRICT": "1"}
    return subprocess.run(["bash", str(SCRIPT)], cwd=ROOT, env=e, capture_output=True, text=True)


def test_summary_reports_counts(tmp_path):
    r = _fast_run_with_output(tmp_path, "5 passed, 1 skipped in 0.10s\n", "  PASS a\n  PASS b\nPASS: sdk tools\n")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "unit tests (5 passed, 1 skipped)" in r.stdout
    assert "sdk tools (2 checks)" in r.stdout


def test_skips_inside_passing_suites_are_printed(tmp_path):
    r = _fast_run_with_output(tmp_path, "SKIPPED [1] t.py:1: no httpx\n4 passed, 1 skipped in 0.10s\n",
                              "  skip hello48 (build first)\n  PASS a\n")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "partial skip: SKIPPED [1] t.py:1: no httpx" in r.stdout
    assert "partial skip: hello48 (build first)" in r.stdout


def test_every_test_file_is_run_or_listed(tmp_path):
    r = run(tmp_path)
    gate = {"sdk/tools/test_tools.py", "projects/dbtest/test.py", "projects/asm48/test.py", "projects/asm48/test_walkthrough.py",
            "tools/zxdev/tests/test_debugger.py", "tools/zxdev/tests/test_disasm_roundtrip.py",
            "tools/zxdev/tests/test_disasm_coverage.py",
            *(f"projects/{g}/test_walkthrough.py" for g in WALKTHROUGHS)}
    listed = dict(re.findall(r"^not run: (\S+\.py) \((.+)\)$", r.stdout, re.M))
    found = set()
    for top in ("projects", "sdk", "tools/zxdev/tests"):
        for f in (ROOT / top).rglob("test*.py"):
            rel = f.relative_to(ROOT)
            if rel.parts[:4] in (("tools", "zxdev", "tests", "unit"), ("tools", "zxdev", "tests", "ui")):
                continue
            if not any(part.startswith("build") for part in rel.parts):
                found.add(rel.as_posix())
    assert set(listed) == found - gate
    wip = {t for t in listed if t.startswith("projects/") and (ROOT / t).with_name("WIP").exists()}
    assert {t for t, why in listed.items() if why.startswith("work in progress: ")} == wip
    assert f"not run: {len(listed)} test files" in r.stdout


def _build_commands():
    """the `commands:` of cloudstack.build.yaml, one single-line string per step"""
    lines = (ROOT / "cloudstack.build.yaml").read_text().splitlines()
    return dict(re.findall(r"^  (setup|build|test|lint|verify): (.+)$", "\n".join(lines), re.M))


def test_build_file_runs_the_strict_gate():
    lines = [ln for ln in (ROOT / "cloudstack.build.yaml").read_text().splitlines() if not ln.lstrip().startswith("#")]
    assert "stack: python-library" in lines
    verify = _build_commands()["verify"]
    assert "PRCHECK_STRICT=1" in verify and "scripts/ci-prcheck.sh" in verify
    assert not any("docker" in ln or "privileged" in ln for ln in lines)


def test_build_file_overrides_every_template_command():
    # an unset step is inherited from the python-library template, whose root `pytest` cannot run here
    cmds = _build_commands()
    assert set(cmds) == {"setup", "build", "test", "lint", "verify"}
    assert cmds["test"] == "PRCHECK_FAST=1 bash scripts/ci-prcheck.sh"
    for step in ("build", "lint"):
        assert cmds[step].startswith("echo "), "a string: a bare `true` is a YAML boolean and fails validation"


def test_readme_local_run_matches_build_file():
    readme = (ROOT / "README.md").read_text()
    section = readme.split("## Continuous integration", 1)[1].split("\n## ", 1)[0].splitlines()
    assert "cws build run setup verify" in section  # without step names cws runs only verify, on an unprovisioned clone
    cmds = _build_commands()
    assert cmds["setup"] in section and cmds["verify"] in section
