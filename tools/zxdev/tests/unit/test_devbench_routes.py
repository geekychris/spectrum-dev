import json

import pytest

pytest.importorskip("starlette")
pytest.importorskip("httpx")
from starlette.applications import Starlette  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from zxdev import devbench  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "projects" / "demo" / "src").mkdir(parents=True)
    (tmp_path / "projects" / "demo" / "src" / "main.c").write_text("int main(){\n return 0;\n}\n")
    (tmp_path / "projects" / "demo" / "walkthrough.inputs").write_text(
        '{"frame": 5, "action": "press", "keys": "A", "caption": "hi"}\n')
    (tmp_path / "secret.key").write_text("x")
    monkeypatch.setattr(devbench, "ROOT", tmp_path)
    return TestClient(Starlette(routes=devbench.ROUTES))


def test_source_ok_and_rejections(client, tmp_path):
    r = client.get("/api/source", params={"project": "demo", "file": "src/main.c"})
    assert r.status_code == 200 and r.json()["lines"][0] == "int main(){"
    for bad in ("../../etc/passwd", "/etc/passwd", "secret.key", "src/nope.c", ""):
        assert client.get("/api/source", params={"project": "demo", "file": bad}).status_code == 404


def test_walkthrough_routes(client):
    assert client.get("/api/walkthroughs").json()["walkthroughs"][0]["game"] == "demo"
    r = client.get("/api/walkthrough/demo").json()
    assert r["captions"] == [{"frame": 5, "text": "hi"}]
    assert client.get("/api/walkthrough/missing").status_code == 404


def test_debug_pages_and_assets(client):
    assert client.get("/debug").status_code == 200
    assert "ZX Debugger" in client.get("/debug").text
    assert client.get("/web/debugger.js").status_code == 200
    assert client.get("/web/debugger.css").headers["content-type"].startswith("text/css")
    for bad in ("..%2Fdevbench.py", "debugger.html", "nope.js", ".hidden.js"):
        assert client.get(f"/web/{bad}").status_code == 404


def _bin(tmp_path, data, name="p.bin"):
    d = tmp_path / "build"
    d.mkdir(exist_ok=True)
    (d / name).write_bytes(data)
    return f"build/{name}"


def test_disasm_routes_file_source(client, tmp_path):
    f = _bin(tmp_path, bytes.fromhex("3e05cd0680c9c9") + b"Hello!")
    q = {"file": f, "load": "0x8000"}
    r = client.get("/api/disasm/range", params={**q, "count": 50}).json()
    assert r["meta"]["source"] == "p.bin" and r["total"] >= 4
    first = r["lines"][0]
    assert first["addr"] == 0x8000 and first["text"] == "ld a,$05" and first["kind"] == "code"
    call = r["lines"][1]
    assert call["target"] == 0x8006 and call["text"].startswith("call ")
    x = client.get("/api/disasm/xrefs", params={**q, "addr": 0x8006}).json()
    assert x["xrefs"] == [{"from": 0x8002, "kind": "call"}]
    # annotate, then the label shows in the listing and the export
    a = client.post("/api/disasm/annotate", json={**q, "addr": 0x8006, "label": "helper", "comment": "ret"})
    assert a.status_code == 200 and a.json()["labels"] == {"8006": "helper"}
    r = client.get("/api/disasm/range", params={**q, "count": 50}).json()
    assert any(l["label"] == "helper" for l in r["lines"])
    e = client.get("/api/disasm/export", params=q)
    assert e.headers["content-disposition"].startswith("attachment") and "helper:" in e.text
    assert "DEVICE ZXSPECTRUM48" in e.text
    assert (tmp_path / "build" / "p.bin.disasm.json").exists()


def test_disasm_routes_reject_bad_sources(client, tmp_path):
    assert client.get("/api/disasm/range", params={"file": "../x.sna"}).status_code == 404
    assert client.get("/api/disasm/range", params={"file": "secret.key"}).status_code == 404   # not an image
    assert client.get("/api/disasm/range", params={"project": "nothing"}).status_code == 404
    assert client.get("/api/disasm/range", params={"project": "../x"}).status_code == 404
    assert client.get("/api/disasm/range").status_code == 404
    f = _bin(tmp_path, b"\xc9")
    assert client.get("/api/disasm/range", params={"file": f}).status_code == 404            # .bin needs load=


def test_disasm_upload(client, tmp_path):
    r = client.post("/api/disasm/upload?name=x.bin", content=b"\xc9")
    assert r.status_code == 200 and (tmp_path / r.json()["file"]).read_bytes() == b"\xc9"
    assert client.post("/api/disasm/upload?name=x.exe", content=b"MZ").status_code == 400
    assert client.post("/api/disasm/upload?name=../../x.bin", content=b"\xc9").json()["file"] == "build/disasm-uploads/x.bin"
