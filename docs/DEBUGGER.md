# Debugger building blocks (RETROKIT-10, part 1)

Adapted from c64_dev PR #6 (`expr.py`, `callstack.py`, `dbgfile.py` -> `dbginfo.py`). Unlike c64_dev, this
kit does not embed its own core: it drives a patched ZEsarUX over ZRCP, so every operation is a pure-Python
module (unit-testable with fakes), a session command (`Session.commands()`), and a thin REST/MCP wrapper.

## Landed

| Module | What |
|---|---|
| `expr.py` | No-`eval` expression parser: `$FF`/`0xFF`, symbols (with or without `_`), `a f b c d e h l af bc de hl ix iy sp pc`, shadow `af' bc' de' hl'` (`af_` also), flags `fs fz fh fp fn fc`, `byte(e)`, `word(e)`, `*e`, arithmetic/logic/compare. |
| `dbginfo.py` | Address <-> (file, line) and function ranges from the z88dk `.map` (`__C_LINE_*`/`__ASM_LINE_*` markers, produced by `zcc -debug`) and sjasmplus `--sld`. |
| `callstack.py` | Words on the stack preceded by `CALL nn` / `CALL cc,nn` / `RST n`, plus the `sdcc_ix` IX frame chain. Limits: interrupt frames, tail `JP`s, pushed data that follows a CALL, banked code. |
| `devtools.py` | Session commands `eval`, `callstack`, `source_at` (MCP: `emu_eval`, `emu_callstack`, `emu_source_at`); REST `GET /api/source?project=&file=` (repo-confined). |

## Not yet done (follow-up PRs)

`debugger.py` (step out/line, run to, conditional breakpoints, value-filtered watchpoints, watch expressions
at each stop), the `/debug` page, hardware inspectors (AY, 7FFD paging, NextREGs), the rewind ring
(ZEsarUX has no in-memory snapshots, so snapshot files via `save_state`/`load_state`), `projects/dbtest`,
and the emulator/Playwright tests. Existing `break`/`watch`/`stepi`/`step_over`/`backtrace` are unchanged.
