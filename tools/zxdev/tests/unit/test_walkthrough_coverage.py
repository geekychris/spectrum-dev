"""Every game that has a walkthrough has all of its parts (docs/WALKTHROUGHS.md).

Scope: only games that HAVE a walkthrough are checked (a game counts as having one as soon as it
has a WALKTHROUGH.md or walkthrough.inputs). Per-game walkthroughs for the rest are RETROKIT-28.
The test makes no claim about how many games are covered.
"""
from pathlib import Path

import pytest

from zxdev import walkthrough_run as wr

ROOT = Path(__file__).resolve().parents[4] / "projects"
FILES = ("WALKTHROUGH.md", "walkthrough.inputs", "test_walkthrough.py")


def _has(g):
    return (ROOT / g / "WALKTHROUGH.md").exists() or (ROOT / g / "walkthrough.inputs").exists()


def _complete(g):
    d = ROOT / g
    shots = list((d / "screenshots").glob("wt_*")) if (d / "screenshots").is_dir() else []
    return all((d / f).exists() for f in FILES) and bool(shots)


def games():
    """every project directory that has any walkthrough file (arcade or not)"""
    return sorted(d.name for d in ROOT.iterdir() if _has(d.name))


def test_at_least_asm48_recorded():
    assert "asm48" in games()


@pytest.mark.parametrize("game", games())
def test_walkthroughs_complete(game):
    assert _complete(game), f"incomplete walkthrough: {game} (needs {', '.join(FILES)} and screenshots/wt_*)"
