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

import pytest
from PIL import Image

from zxdev import arcade, cli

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


def test_update_docs_writes_the_list_and_pictures_once(tmp_path):
    proj = tmp_path / "projects" / "demo"
    put(proj / "Makefile", b"NAME := demo\nTARGET := zxn\n")
    put(proj / "arcade.json", json.dumps({"title": "Demo", "description": "A demo.", "controls": "SPACE",
                                          "picture": "shot.png", "ready": "demo: ready"}).encode())
    Image.new("RGB", (352, 304), (255, 0, 0)).save(proj / "shot.png")
    pic = tmp_path / "docs" / "images" / "arcade" / "demo.png"
    page = tmp_path / "docs" / "arcade.md"

    assert arcade.update_docs(tmp_path, log=lambda *a: None) == [pic, page]
    with Image.open(pic) as img:
        assert img.size == (320, 240)
        assert img.convert("RGB").getpixel((0, 0)) == (255, 0, 0)
    assert "**[Demo]" in page.read_text()

    # the same pixels encoded differently (another Pillow) are left as they are
    with Image.open(pic) as img:
        same = img.convert("RGB")
    same.save(pic, compress_level=0)
    encoded = pic.read_bytes()
    assert arcade.update_docs(tmp_path, log=lambda *a: None) == []
    assert pic.read_bytes() == encoded

    Image.new("RGB", (352, 304), (0, 0, 255)).save(proj / "shot.png")
    assert arcade.update_docs(tmp_path, log=lambda *a: None) == [pic]


def test_update_docs_option_does_not_build(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(arcade, "update_docs", lambda **kw: calls.append("docs") or [])
    monkeypatch.setattr(arcade, "build", lambda **kw: calls.append("build"))
    assert cli.main(["arcade", "--update-docs"]) == 0
    assert calls == ["docs"]
    assert "up to date" in capsys.readouterr().out


def test_update_docs_reports_a_missing_picture(tmp_path):
    proj = tmp_path / "projects" / "demo"
    put(proj / "Makefile", b"NAME := demo\n")
    put(proj / "arcade.json", json.dumps({"title": "Demo", "description": "A demo.", "controls": "SPACE",
                                          "picture": "nope.png", "ready": "demo: ready"}).encode())

    with pytest.raises(arcade.ArcadeError, match="demo: no picture .*nope.png"):
        arcade.update_docs(tmp_path, log=lambda *a: None)
