"""Drive the debugger page (/debug) in a browser against the small debug-test program
(tests/fixtures/dbasm.asm: recursive fib, a counter global). Screenshots go to build/ui/.

    .venv/bin/pip install playwright && .venv/bin/python -m pytest tools/zxdev/tests/ui
"""
import re
import urllib.parse

import pytest

from conftest import SHOTS, ROOT

FIX = ROOT / "tools" / "zxdev" / "tests" / "fixtures" / "dbasm.asm"
SRC = FIX.read_text().splitlines()


def ln(text, nth=1):
    return [i for i, s in enumerate(SRC, 1) if text in s][nth - 1]


def idle(page):
    page.wait_for_function("!document.body.dataset.busy", timeout=60000)


def click(page, sel):
    page.click(sel)
    idle(page)


def cur_line(page):
    return int(page.inner_text(".source .ln.cur .gut"))


@pytest.fixture()
def page(browser, devbench, program):
    pg = browser.new_page(viewport={"width": 1500, "height": 1000})
    q = urllib.parse.urlencode({"program": str(program), "ready": "dbtest: ready"})
    pg.goto(f"{devbench}/debug?{q}")
    pg.click("#attach")
    pg.wait_for_selector(".source .ln", timeout=90000)
    idle(pg)
    yield pg
    pg.close()


def test_debugger_page(page):
    SHOTS.mkdir(parents=True, exist_ok=True)
    assert page.inner_text("#msg")
    assert "PC" in page.inner_text("#regs")

    # a gutter breakpoint, then Run stops there with the line highlighted
    target = ln("ld a,(counter)")
    page.click(f".source .ln[data-line='{target}'] .gut")
    idle(page)
    assert page.query_selector(f".source .ln.bp[data-line='{target}']")
    click(page, "#run")
    assert cur_line(page) == target
    assert "main_loop" in page.inner_text("#where")
    assert "breakpoint" in page.inner_text("#msg")
    page.screenshot(path=str(SHOTS / "debugger-break.png"))

    # step a line, then run to the cursor on the line that stores the result
    click(page, "#lover")
    assert cur_line(page) == target + 1
    dest = ln("ld (result),a")
    page.click(f".source .ln[data-line='{dest}'] .code")
    click(page, "#runto")
    assert cur_line(page) == dest
    assert int(re.search(r"AF\s+([0-9A-F]{4})", page.inner_text("#regs")).group(1), 16) >> 8 == 8   # fib(6)

    # step into fib from the call: the call stack shows the caller; step out comes back
    page.click(f".source .ln[data-line='{ln('call fib')}'] .gut")      # a breakpoint on the CALL ...
    idle(page)
    click(page, "#run")                       # (the first breakpoint, on the next loop, comes first)
    if cur_line(page) != ln("call fib"):
        click(page, "#run")
    assert cur_line(page) == ln("call fib")
    click(page, "#linto")
    assert "fib" in page.inner_text("#where")
    assert "main_loop" in page.inner_text("#stack")
    click(page, "#over")
    click(page, "#out")
    assert cur_line(page) == ln("call fib") + 1
    page.screenshot(path=str(SHOTS / "debugger-stack.png"))

    # a watch expression and the memory viewer with symbols
    page.fill("#wexpr", "byte(counter) * 2")
    click(page, "#wadd")
    assert re.search(r"byte\(counter\) \* 2", page.inner_text("#watches"))
    page.fill("#memaddr", "counter")
    page.click("#memgo")
    page.wait_for_function("document.querySelector('#mem').innerText.includes('counter')")

    # hardware inspector
    page.click("#hwrefresh")
    page.wait_for_function("document.querySelector('#hw').innerText.includes('border')")

    # reverse: rewind a frame / an instruction restores the registers
    page.check("#rewind")
    idle(page)
    click(page, "#run")
    def main_regs():      # PC SP AF BC DE HL IX IY (a .zsf load does not restore IM, R drifts)
        return page.inner_text("#regs").splitlines()[:4]
    before = main_regs()
    click(page, "#stepi")
    assert main_regs() != before
    click(page, "#rwi")
    assert main_regs() == before
    page.evaluate("cmd('break_clear')")                # breakpoints would stop the run early
    page.evaluate("cmd('run', {frames: 12})")
    click(page, "#stepi")
    frame0 = page.inner_text("#msg")
    click(page, "#rwf")
    assert "rewind" in page.inner_text("#msg") and page.inner_text("#msg") != frame0
    page.screenshot(path=str(SHOTS / "debugger-rewind.png"), full_page=True)
