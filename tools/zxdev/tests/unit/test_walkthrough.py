import pytest

from zxdev import walkthrough as wt

SCRIPT = """# comment
{"frame": 10, "action": "press", "keys": "ENTER", "caption": "Start"}

{"frame": 20, "action": "hold", "keys": "RIGHT"}
{"frame": 30, "action": "release"}
{"frame": 30, "action": "type", "keys": "HI"}
{"frame": 40, "action": "joystick", "keys": "Kempston", "caption": "Go"}
{"frame": 50, "checkpoint": "end", "screen_hash": "abc"}
"""


class FakeEmu:
    def __init__(self, hash_="abc"):
        self.calls, self.hash_ = [], hash_

    def run_to(self, f): self.calls.append(("run_to", f))
    def press(self, k): self.calls.append(("press", k))
    def hold(self, k): self.calls.append(("hold", k))
    def release(self, k=None): self.calls.append(("release", k))
    def type(self, k): self.calls.append(("type", k))
    def joystick(self, k): self.calls.append(("joystick", k))
    def screen_hash(self): return self.hash_


def test_parse_and_captions():
    ev = wt.parse(SCRIPT)
    assert [e.frame for e in ev] == [10, 20, 30, 30, 40, 50]
    assert wt.captions(ev) == [{"frame": 10, "text": "Start"}, {"frame": 40, "text": "Go"}]
    assert wt.caption_at(ev, 5) is None and wt.caption_at(ev, 39) == "Start" and wt.caption_at(ev, 99) == "Go"
    assert wt.duration(ev) == 50


@pytest.mark.parametrize("bad", [
    "not json", '{"action": "press"}', '{"frame": -1, "action": "press", "keys": "A"}',
    '{"frame": 5, "action": "dance", "keys": "A"}', '{"frame": 5, "action": "press"}',
    '{"frame": 9, "action": "press", "keys": "A"}\n{"frame": 3, "action": "press", "keys": "A"}',
    '{"frame": 5, "checkpoint": "x"}', '{"frame": 5}', '[1]',
])
def test_parse_rejects(bad):
    with pytest.raises(wt.WalkthroughError):
        wt.parse(bad)


def test_play_calls_and_checkpoints():
    emu, seen = FakeEmu(), []
    res = wt.play(emu, wt.parse(SCRIPT), on_caption=lambda f, t: seen.append((f, t)))
    assert emu.calls == [("run_to", 10), ("press", "ENTER"), ("run_to", 20), ("hold", "RIGHT"),
                         ("run_to", 30), ("release", None), ("run_to", 30), ("type", "HI"),
                         ("run_to", 40), ("joystick", "Kempston"), ("run_to", 50)]
    assert seen == [(10, "Start"), (40, "Go")]
    assert res["ok"] and res["checkpoints"][0]["name"] == "end" and res["frames"] == 50


def test_play_reports_hash_mismatch_and_until():
    res = wt.play(FakeEmu("zzz"), wt.parse(SCRIPT))
    assert not res["ok"] and res["checkpoints"][0]["got"] == "zzz"
    emu = FakeEmu()
    wt.play(emu, wt.parse(SCRIPT), until_frame=20)
    assert emu.calls[-1] == ("hold", "RIGHT")


def test_list_games(tmp_path):
    g = tmp_path / "projects" / "demo"
    g.mkdir(parents=True)
    (g / "walkthrough.inputs").write_text(SCRIPT)
    (tmp_path / "projects" / "none").mkdir()
    assert wt.list_games(tmp_path) == [{"game": "demo", "title": "demo", "has_doc": False, "has_gif": False, "frames": 50}]


def test_expect_and_dump_roundtrip():
    text = '{"frame": 5, "expect": "game: ready"}\n{"frame": 9, "checkpoint": "a", "screen_hash": "x", "caption": "c"}\n'
    ev = wt.parse(text)
    assert ev[0].expect == "game: ready"
    assert wt.dump(ev, "head\nline2").splitlines()[:2] == ["# head", "# line2"]
    assert wt.parse(wt.dump(ev)) == ev

    class E(FakeEmu):
        def __init__(self, logtxt):
            super().__init__()
            self.logtxt = logtxt

        def log_text(self): return self.logtxt
    assert wt.play(E("xx game: ready"), ev[:1])["ok"]
    r = wt.play(E("nothing"), ev[:1])
    assert not r["ok"] and r["expects"] == [{"text": "game: ready", "frame": 5, "ok": False}]


def test_unhashed_checkpoints_only_for_recording(tmp_path):
    text = '{"frame": 5, "checkpoint": "a"}\n'
    with pytest.raises(wt.WalkthroughError):
        wt.parse(text)
    ev = wt.parse(text, allow_unhashed=True)

    class Shots(FakeEmu):
        def screenshot(self, path, border=True, scale=1):
            path.write_bytes(b"png")
    em = Shots("h1")
    wt.record_pass(em, ev, tmp_path / "shots")
    assert ev[0].screen_hash == "h1" and (tmp_path / "shots" / "wt_a.png").exists()
    assert wt.parse(wt.dump(ev))[0].screen_hash == "h1"


def test_record_gif(tmp_path):
    from PIL import Image

    class G(FakeEmu):
        def screenshot(self):
            return Image.new("RGB", (8, 8), (len(self.calls) % 255, 0, 0))
    ev = wt.parse('{"frame": 4, "action": "press", "keys": "A"}\n')
    em = G()
    r = wt.record_gif(em, ev, tmp_path / "x" / "w.gif", start=0, frames=12, every=4)
    assert r["pictures"] == 4 and (tmp_path / "x" / "w.gif").exists()
    assert ("press", "A") in em.calls


def test_player_steps_and_reports():
    ev = wt.parse('{"frame": 10, "action": "press", "keys": "A", "caption": "go"}\n'
                  '{"frame": 30, "checkpoint": "c", "screen_hash": "abc"}\n{"frame": 30, "expect": "x"}\n')

    class E(FakeEmu):
        def log_text(self): return "x"
    em = E()
    pl = wt.Player(em, ev)
    a = pl.advance(20)
    assert a == {"frame": 20, "caption": "go", "done": False, "total": 30, "ok": True}
    assert ("press", "A") in em.calls
    b = pl.advance(20)
    assert b["done"] and b["ok"] and pl.checkpoints[0]["name"] == "c" and pl.expects[0]["ok"]
