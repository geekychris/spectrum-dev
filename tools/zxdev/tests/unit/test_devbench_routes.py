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
