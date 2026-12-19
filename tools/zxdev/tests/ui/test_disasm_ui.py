"""Drive the disassembler page against the debugger test program: upload an image, labels,
xrefs, annotations, export, and the live view with a captured execution trace."""
import json
import re
import urllib.parse
import urllib.request

from conftest import ROOT, SHOTS


def post(url, data=b"", ctype="application/json"):
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": ctype})
    return json.load(urllib.request.urlopen(req, timeout=120))


def idle(page):
    page.wait_for_function("document.querySelectorAll('#rows .dl').length > 0", timeout=60000)


def test_disasm_offline_and_live(browser, devbench, program):
    SHOTS.mkdir(parents=True, exist_ok=True)
    up = post(f"{devbench}/api/disasm/upload?name=dbasm_ui.sna", program.read_bytes(), "application/octet-stream")
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    try:
        page.goto(f"{devbench}/disasm?file={urllib.parse.quote(up['file'])}")
        idle(page)
        assert "dbasm_ui.sna" in page.inner_text("#meta")
        # jump to the code and look at it
        page.fill("#goto", "$803F")
        page.click("#gobtn")
        page.wait_for_function("document.querySelector('#rows .dl.sel')")
        text = page.inner_text("#rows")
        assert "halt" in text and "ld a,$06" in text
        assert re.search(r"call\s+\S+", text)
        # xrefs of the selected line, clicking a branch operand jumps to its target
        page.click("#rows .dl .tx a >> nth=0")
        page.wait_for_function("document.querySelector('#xrefs .x')")
        assert page.inner_text("#selinfo").startswith("$")
        # a label annotation is saved next to the image and shows in the listing
        page.once("dialog", lambda d: d.accept("my_target"))
        page.click("#blabel")
        page.wait_for_function("document.querySelector('#rows').innerText.includes('my_target')")
        saved = ROOT / "build" / "disasm-uploads" / "dbasm_ui.sna.disasm.json"
        assert "my_target" in saved.read_text()
        # export is sjasmplus source with the label
        text = urllib.request.urlopen(page.get_attribute("#export", "href").replace("/api", devbench + "/api", 1)
                                      if page.get_attribute("#export", "href").startswith("/api")
                                      else page.get_attribute("#export", "href")).read().decode()
        assert "DEVICE ZXSPECTRUM48" in text and "my_target:" in text
        page.screenshot(path=str(SHOTS / "disasm.png"))

        # live: boot the program, capture a trace, the executed code is marked
        post(f"{devbench}/api/debug/attach", json.dumps({"program": str(program), "ready": "dbtest: ready"}).encode())
        page.goto(f"{devbench}/disasm?live=true")
        idle(page)
        page.click("#capture")
        page.wait_for_function("document.querySelector('#meta').innerText.includes('trace exact')", timeout=60000)
        page.fill("#goto", "$8000")
        page.click("#gobtn")
        page.wait_for_function("document.querySelector('#rows .dl.trace')")
        page.screenshot(path=str(SHOTS / "disasm-live.png"))
    finally:
        page.close()
        (ROOT / "build" / "disasm-uploads" / "dbasm_ui.sna.disasm.json").unlink(missing_ok=True)
        (ROOT / "build" / "disasm-uploads" / "dbasm_ui.sna").unlink(missing_ok=True)
