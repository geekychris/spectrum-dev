"""The arcade page's "Watch walkthrough" button: boots the game, plays its captioned script, shows the
captions over the live screen. Uses a throwaway game (projects/zz_wt_demo: asm48's image + its walkthrough)."""
import json
import shutil

from conftest import ROOT, SHOTS

DEMO = ROOT / "projects" / "zz_wt_demo"


def test_watch_walkthrough(browser, devbench, program):
    asm48 = ROOT / "projects" / "asm48"
    if not (asm48 / "build" / "asm48.sna").exists() or not (asm48 / "walkthrough.inputs").exists():
        import pytest
        pytest.skip("build asm48 first (./zx build asm48)")
    shutil.rmtree(DEMO, ignore_errors=True)
    (DEMO / "build").mkdir(parents=True)
    shutil.copy(asm48 / "build" / "asm48.sna", DEMO / "build" / "zz_wt_demo.sna")
    shutil.copy(asm48 / "walkthrough.inputs", DEMO / "walkthrough.inputs")
    (DEMO / "Makefile").write_text("NAME := zz_wt_demo\nTARGET := zx\n")
    (DEMO / "arcade.json").write_text(json.dumps({
        "title": "WT Demo", "ready": "asm48: ready", "description": "throwaway", "controls": "SPACE",
        "picture": "screenshots/none.png"}))
    page = browser.new_page(viewport={"width": 1300, "height": 900})
    try:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.goto(f"{devbench}/arcade")
        card = page.locator(".card", has_text="WT Demo")
        card.wait_for(timeout=30000)
        btn = card.locator("button.wt")
        assert btn.is_visible()
        btn.click()
        page.wait_for_function("document.querySelector('#cap').classList.contains('on')", timeout=60000)
        assert "asm48" in page.inner_text("#cap")
        page.screenshot(path=str(SHOTS / "walkthrough.png"))
        page.wait_for_function("document.querySelector('#pstat').innerText.includes('finished')", timeout=90000)
        assert "checkpoint did not match" not in page.inner_text("#pstat")
    finally:
        page.close()
        shutil.rmtree(DEMO, ignore_errors=True)
