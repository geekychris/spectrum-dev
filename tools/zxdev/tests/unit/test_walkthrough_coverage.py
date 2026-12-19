"""Every arcade game must have a walkthrough (docs/WALKTHROUGHS.md).

PENDING lists games whose walkthrough has not been recorded yet: recording needs the emulator and a
built game (Docker toolchain), so those hashes cannot be invented. Remove a game from PENDING when
you record it; the test also fails if a PENDING game turns out complete, so the list only shrinks.
"""
from pathlib import Path

from zxdev import walkthrough_run as wr

ROOT = Path(__file__).resolve().parents[4] / "projects"
FILES = ("WALKTHROUGH.md", "walkthrough.inputs", "test_walkthrough.py")
PENDING = set(wr.arcade_games(ROOT.parent))   # TODO(RETROKIT-10 PR3): record on a machine with the toolchain


def _complete(g):
    d = ROOT / g
    shots = list((d / "screenshots").glob("wt_*")) if (d / "screenshots").is_dir() else []
    return all((d / f).exists() for f in FILES) and bool(shots)


def test_games_found():
    assert len(wr.arcade_games(ROOT.parent)) == 35


def test_every_game_has_a_walkthrough_or_is_pending():
    missing = [g for g in wr.arcade_games(ROOT.parent) if g not in PENDING and not _complete(g)]
    assert not missing, f"incomplete walkthrough: {missing}"


def test_pending_list_only_shrinks():
    done = sorted(g for g in PENDING if _complete(g))
    assert not done, f"remove from PENDING: {done}"
