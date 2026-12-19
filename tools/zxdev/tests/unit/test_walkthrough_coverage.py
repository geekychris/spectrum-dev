"""Every game that has a walkthrough (walkthrough.inputs) must have it complete (docs/WALKTHROUGHS.md).

Scope: games discovered by the presence of walkthrough.inputs. Per-game walkthroughs for the other
arcade games are tracked in RETROKIT-28; this test does not claim they exist.
"""
from pathlib import Path

import pytest

from zxdev import walkthrough as wt
from zxdev import walkthrough_run as wr

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"
FILES = ("WALKTHROUGH.md", "walkthrough.inputs", "test_walkthrough.py")
GAMES = wr.games_with_walkthrough(ROOT)


def test_at_least_one_walkthrough():
    assert "asm48" in GAMES


@pytest.mark.parametrize("game", GAMES)
def test_game_has_walkthrough(game):
    d = PROJECTS / game
    for f in FILES:
        assert (d / f).exists(), f"{game}: missing {f}"
    assert list((d / "screenshots").glob("wt_*")), f"{game}: no wt_* screenshot"
    wt.load(d)


def test_no_orphans():
    orphans = [d.name for d in PROJECTS.iterdir()
               if d.is_dir() and not (d / "walkthrough.inputs").exists()
               and ((d / "WALKTHROUGH.md").exists() or (d / "test_walkthrough.py").exists())]
    assert not orphans, f"walkthrough files without walkthrough.inputs: {orphans}"
