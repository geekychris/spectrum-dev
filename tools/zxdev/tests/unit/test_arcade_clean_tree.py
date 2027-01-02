"""RETROKIT-48: a normal arcade build must not modify tracked files.

The build runs on a throwaway git repo holding this checkout's arcade inputs, with
stand-ins for the built programs, the 48K snapshots and the SD image (no toolchain or
emulator needed). The committed docs pictures and list there are placeholders, so any
write to them shows up in git status, whatever Pillow encodes the PNGs as.
"""
import json
import shutil
import subprocess
from pathlib import Path

from zxdev import arcade

ROOT = Path(__file__).resolve().parents[4]


def git(repo, *args):
    cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
           "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args]
    return subprocess.run(cmd, cwd=repo, check=True, capture_output=True, text=True).stdout


def put(path, data=b"stand-in"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def copy(src, repo):
    dst = repo / src.relative_to(ROOT)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def test_normal_build_leaves_tracked_files_alone(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    copy(ROOT / ".gitignore", repo)
    for g in arcade.games(ROOT):
        proj = ROOT / "projects" / g["project"]
        for src in (proj / "arcade.json", proj / "Makefile", Path(g["picture"])):
            copy(src, repo)
        put(repo / "docs" / "images" / "arcade" / f"{g['short']}.png", b"committed picture")
    put(repo / "docs" / "arcade.md", b"committed list\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "inputs")

    gs = arcade.games(repo)
    for g in gs:
        put(Path(g["program"]))
    for name in ("arcade.bin", "arcade.map"):
        put(repo / "projects" / "arcade" / "build" / name)
    assert git(repo, "status", "--porcelain") == "", "the stand-in build outputs must be ignored"

    monkeypatch.setattr(arcade, "ROOT", repo)
    monkeypatch.setattr(arcade, "cached_snapshot", lambda tap, out, log=print: put(out))
    monkeypatch.setattr(arcade, "make_image", lambda gs, menu, files, out, keep_stats_from=None: put(out))
    out_dir = repo / "build" / "arcade"
    for _ in range(2):
        arcade.build(do_build=False, log=lambda *a: None, out_dir=out_dir)
        assert git(repo, "status", "--porcelain") == "", "the arcade build modified tracked files"

    built = json.loads((out_dir / "games.json").read_text())["games"]
    assert [g["project"] for g in built] == [g["project"] for g in gs]
    assert all(Path(g["image_picture"]).is_file() for g in built)
