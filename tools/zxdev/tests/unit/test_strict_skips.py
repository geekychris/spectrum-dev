"""ZX_CI_STRICT=1 (Jenkins pr-check) turns pytest skips into failures; script tests print SKIP."""
import subprocess
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFTEST = (HERE.parent / "conftest.py").read_text()

TEST = "import pytest\ndef test_a():\n    pytest.skip('no toolchain')\n"


def run(tmp_path, strict):
    (tmp_path / "conftest.py").write_text(CONFTEST)
    (tmp_path / "test_x.py").write_text(TEST)
    env = {"PATH": "/usr/bin:/bin", "ZX_CI_STRICT": "1" if strict else "0", "HOME": str(tmp_path)}
    return subprocess.run([sys.executable, "-I", "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tmp_path)],
                          capture_output=True, text=True, env=env, cwd=tmp_path)


def test_skip_stays_skip_by_default(tmp_path):
    r = run(tmp_path, False)
    assert r.returncode == 0 and "1 skipped" in r.stdout, r.stdout


def test_skip_fails_in_strict_mode(tmp_path):
    r = run(tmp_path, True)
    assert r.returncode != 0 and "ZX_CI_STRICT" in r.stdout, r.stdout
