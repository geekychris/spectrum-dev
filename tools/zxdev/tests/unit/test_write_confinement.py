"""RETROKIT-10 rework 3: nothing a web page or a tool argument says can write outside build/ or projects/."""
import pytest

from zxdev import devbench, disasm, disasm_service as ds
from zxdev.devtools import DevTools
from zxdev.emu import EmulatorError


def _tools(tmp_path):
    t = DevTools(None, root=tmp_path)
    lst = disasm.analyze(disasm.Image.flat(0x8000, bytes.fromhex("3e05c9")), entries=[0x8000])
    t._listing = lambda z80n=None: (lst, None, None)
    t.emu = type("E", (), {"program": "x.nex"})()
    return t


def test_disasm_export_relative_lands_in_build(tmp_path):
    r = _tools(tmp_path).disasm_export(path="out/a.asm")
    assert "ORG" in (tmp_path / "build" / "out" / "a.asm").read_text()
    assert r["path"] == "out/a.asm"


@pytest.mark.parametrize("bad", ["/abs/evil.asm", "../evil.asm", "build/../../evil.asm", "..", ".", "a\0b"])
def test_disasm_export_refuses_escape(tmp_path, bad):
    with pytest.raises(EmulatorError):
        _tools(tmp_path).disasm_export(path=bad)
    assert not (tmp_path.parent / "evil.asm").exists() and not (tmp_path / "evil.asm").exists()


def test_disasm_export_refuses_symlink_escape(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / "root").mkdir()
    (tmp_path / "root" / "build").mkdir()
    (tmp_path / "root" / "build" / "ln").symlink_to(outside)
    with pytest.raises(EmulatorError):
        _tools(tmp_path / "root").disasm_export(path="ln/x.asm")
    assert not (outside / "x.asm").exists()


@pytest.mark.parametrize("bad", ["../x", "/abs", "a/b", ".h", "", "a\\b"])
def test_live_annotate_refuses_bad_project(tmp_path, bad):
    live = lambda: {"hex": "00" * 16, "pc": 0, "z80n": False, "program": None}
    with pytest.raises(ds.SourceError):
        ds.annotate(tmp_path, {"live": True, "project": bad}, {"addr": 0, "label": "x"}, live)
    assert not list(tmp_path.rglob("disasm.json"))


def test_ann_path_inside_projects(tmp_path):
    assert ds.ann_path(tmp_path, None, "demo").parent.parent == (tmp_path / "projects").resolve()
    with pytest.raises(ds.SourceError):
        ds.ann_path(tmp_path, None, "..")


def test_mcp_disasm_export_refuses_abs(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from zxdev import mcp_server as m
    monkeypatch.setattr(m, "repo_root", lambda: tmp_path)
    (tmp_path / "projects" / "demo" / "build").mkdir(parents=True)
    (tmp_path / "projects" / "demo" / "build" / "a.sna").write_bytes(b"\0" * 49179)
    target = tmp_path.parent / "mcp-evil.asm"
    for bad in (str(target), "../mcp-evil.asm"):
        with pytest.raises(ValueError):
            m.disasm_export(path=bad, project="demo")
    assert not target.exists()
    # live branch goes to the session, which confines the same way (DevTools above); the tool must not pre-write
    ok = m.disasm_export(path="demo.asm", project="demo")
    assert (tmp_path / "build" / "demo.asm").exists() and "lines" in ok


def test_readonly_cmds_consistent():
    import re
    from pathlib import Path
    src = (Path(devbench.__file__).parent / "session.py").read_text()
    cmds = set(DevTools(None).commands())
    cmds |= set(re.findall(r'^\s+"([a-z_0-9]+)": \(', src, re.M))
    assert devbench.READONLY_CMDS <= cmds
    mutating = {"load", "reset", "reload", "power_cycle", "reboot", "run_to", "checkpoint", "save_replay", "replay",
                "record_input", "record_video", "machine", "pause", "resume", "run", "run_until", "press", "hold",
                "release", "type", "joystick", "sequence", "set_reg", "write_mem", "break", "watch", "delete",
                "continue", "stepi", "step_over", "save_state", "load_state", "zrcp", "arcade_play", "quit",
                "disasm_export", "disasm_annotate", "coverage", "walkthrough", "dbg_resume", "dbg_step", "rewind",
                "screenshot"}
    assert not (devbench.READONLY_CMDS & mutating)


# ---- HTTP: method and origin guards
pytest.importorskip("starlette")
pytest.importorskip("httpx")
from starlette.applications import Starlette  # noqa: E402
from starlette.middleware import Middleware  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

PORT = 3580


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(devbench, "ROOT", tmp_path)
    calls = []
    monkeypatch.setattr(devbench.bench, "call", lambda pid, cmd, a: calls.append((cmd, a)) or {"ok": 1})
    app = Starlette(routes=devbench.ROUTES, middleware=[Middleware(devbench.GuardMiddleware, port=PORT)])
    c = TestClient(app, base_url=f"http://127.0.0.1:{PORT}")
    c.calls = calls
    return c


def test_get_refused_for_mutating_command(client, tmp_path):
    r = client.get("/api/cmd/disasm_export", params={"path": "/abs/evil.asm"})
    assert r.status_code == 405 and client.calls == []
    assert client.get("/api/sessions/1/cmd/write_mem", params={"addr": 1}).status_code == 405
    assert client.get("/api/cmd/regs").status_code == 200 and client.calls == [("regs", {})]


def test_post_allowed_same_origin_or_none(client):
    assert client.post("/api/cmd/regs", json={}).status_code == 200
    assert client.post("/api/cmd/regs", json={}, headers={"Origin": f"http://localhost:{PORT}"}).status_code == 200
    assert client.post("/api/cmd/regs", json={}, headers={"Origin": f"http://127.0.0.1:{PORT}"}).status_code == 200


@pytest.mark.parametrize("origin", ["http://evil.example", f"http://127.0.0.1:{PORT + 1}", "null",
                                    f"https://127.0.0.1:{PORT}", f"http://127.0.0.1.evil.example:{PORT}"])
def test_cross_origin_post_refused(client, origin):
    r = client.post("/api/cmd/disasm_export", json={"path": "x"}, headers={"Origin": origin})
    assert r.status_code == 403 and client.calls == []


def test_bad_host_refused(client):
    assert client.get("/api/health", headers={"Host": "evil.example:3580"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "127.0.0.1:9"}).status_code == 403
    assert client.get("/api/health").status_code == 200
