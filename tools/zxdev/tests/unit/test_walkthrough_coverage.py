"""Every project has a complete walkthrough (walkthrough.inputs), or is listed with the reason in the
root WALKTHROUGH.md (docs/WALKTHROUGHS.md).
"""
import re
from pathlib import Path

import pytest

from zxdev import walkthrough as wt
from zxdev import walkthrough_run as wr

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"
FILES = ("WALKTHROUGH.md", "walkthrough.inputs", "test_walkthrough.py")
GAMES = wr.games_with_walkthrough(ROOT)


def _listed(section):
    """{project: reason} of the table rows under '## <section>' in the root WALKTHROUGH.md"""
    text = (ROOT / "WALKTHROUGH.md").read_text()
    body = text.split(f"\n## {section}\n", 1)[1].split("\n## ", 1)[0]
    return {m[1]: m[2].strip() for m in re.finditer(r"^\| `([A-Za-z0-9_-]+)` \|([^|\n]*)\|$", body, re.M)}


def _projects():
    return sorted(d.name for d in PROJECTS.iterdir() if (d / "Makefile").exists() or (d / "WIP").exists())


def test_every_project_is_covered_or_listed():
    not_covered, not_games = _listed("Not covered"), _listed("Not games")
    listed = {**not_covered, **not_games}
    missing = [p for p in _projects() if p not in GAMES and not listed.get(p)]
    assert not missing, f"no walkthrough and no reason in WALKTHROUGH.md: {missing}"
    assert not set(listed) & set(GAMES), "listed as uncovered but has a walkthrough"
    assert set(listed) <= set(_projects()), "lists a project that does not exist"
    assert not [p for p in not_games if (PROJECTS / p / "arcade.json").exists()], "an arcade game is a game"
    assert {p for p in _projects() if (PROJECTS / p / "WIP").exists()} <= set(not_covered)


@pytest.mark.parametrize("game", GAMES)
def test_walkthrough_is_substantive(game):
    d = PROJECTS / game
    events = wt.load(d)
    expects = [e.expect for e in events if e.expect]
    points = [e for e in events if e.checkpoint]
    assert len(set(expects)) >= 2, "needs a ready/title expect and one that proves play"
    assert len({e.screen_hash for e in points}) >= 2, "needs two different screens"
    assert any(e.action for e in events), "needs an input"
    for e in points:
        assert re.fullmatch(r"[A-Za-z0-9_-]+", e.checkpoint), e.checkpoint
        assert (d / "screenshots" / f"wt_{e.checkpoint}.png").is_file(), e.checkpoint


@pytest.mark.parametrize("game", GAMES)
def test_no_stale_screenshots(game):
    checkpoints = {f"wt_{e.checkpoint}.png" for e in wt.load(PROJECTS / game) if e.checkpoint}
    stale = sorted(p.name for p in (PROJECTS / game / "screenshots").glob("wt_*.png") if p.name not in checkpoints)
    assert not stale, "left from an earlier recording: no checkpoint makes them"


def test_at_least_one_walkthrough():
    assert "asm48" in GAMES


@pytest.mark.parametrize("game", GAMES)
def test_game_has_walkthrough(game):
    d = PROJECTS / game
    for f in FILES:
        assert (d / f).exists(), f"{game}: missing {f}"
    assert list((d / "screenshots").glob("wt_*")), f"{game}: no wt_* screenshot"
    wt.load(d)
    main = re.findall(r'_walkthrough_test\.main\("([^"]+)"\)', (d / "test_walkthrough.py").read_text())
    assert main == [game], "replays another game"


def test_no_orphans():
    orphans = [d.name for d in PROJECTS.iterdir()
               if d.is_dir() and not (d / "walkthrough.inputs").exists()
               and ((d / "WALKTHROUGH.md").exists() or (d / "test_walkthrough.py").exists())]
    assert not orphans, f"walkthrough files without walkthrough.inputs: {orphans}"
