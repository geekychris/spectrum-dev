"""browser_launch: every attempt gets the container-safe flags, failures fall through, stderr is kept."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import browser_launch as bl  # noqa: E402


class FakeChromium:
    def __init__(self, fail_first):
        self.calls, self.fail_first = [], fail_first

    def launch(self, **kw):
        self.calls.append(kw)
        if len(self.calls) <= self.fail_first:
            raise RuntimeError(f"boom {len(self.calls)}: Target closed")
        return "browser"


def fake(n):
    return SimpleNamespace(chromium=FakeChromium(n))


def test_args_in_every_attempt(tmp_path):
    p = fake(99)
    with pytest.raises(bl.LaunchError):
        bl.launch(p, log=tmp_path / "l.log")
    assert p.chromium.calls
    for kw in p.chromium.calls:
        assert "--no-sandbox" in kw["args"] and "--disable-dev-shm-usage" in kw["args"]


def test_falls_through_attempts(tmp_path):
    p = fake(1)
    assert bl.launch(p, log=tmp_path / "l.log") == "browser"
    assert len(p.chromium.calls) == 2


def test_all_fail_reports_stderr(tmp_path):
    p = fake(99)
    with pytest.raises(bl.LaunchError) as ei:
        bl.launch(p, log=tmp_path / "l.log")
    n = len(p.chromium.calls)
    assert all(f"boom {i}" in str(ei.value) for i in range(1, n + 1))
    assert "boom 1" in (tmp_path / "l.log").read_text()
