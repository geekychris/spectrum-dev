# Debugger (RETROKIT-10)

Parity with c64_dev's DevBench debugger, adapted to this kit's architecture: there is no embedded core, a
patched ZEsarUX is driven over ZRCP. Every feature is a pure-Python module (unit-tested against a fake Z80
machine), a session command (`DevTools.commands()`), a thin REST route and an MCP tool.
(The c64_dev design was adapted from the RETROKIT-10 plan; its PR was not re-read line by line.)

## Use

    ./zx devbench                      # http://127.0.0.1:3580/debug
    /debug?project=dbtest&ready=dbtest:%20ready        # then Attach

The page attaches to a program (headless, paused) and shows registers/flags, the disassembly around PC,
the C/asm source at PC with its line, a call stack, watch expressions, breakpoints/watchpoints, a memory
view and the hardware inspectors. Buttons: Continue, Step, Over, Out, Line (into/over), Run to, Rewind.

## Features and where they live

| Feature | Command (session) | MCP tool |
|---|---|---|
| Source-line breakpoint | `break_line` | `emu_break_line` |
| Conditional breakpoint (`byte(counter) == 3`; auto-resumes when false) | `break_if` | `emu_break_if` |
| Step over (SP-checked: recursion safe), step out, step line, run to addr/line | `step_over` `step_out` `step_line` `run_to_addr` `run_to_line` | `emu_step_over` `emu_step_out` `emu_step_line` `emu_run_to_addr` |
| Watchpoint with a value filter | `watch_ex` | `emu_watch_ex` |
| Watch expressions shown at each stop | `watch_expr` `unwatch_expr` | `emu_watch_expr` `emu_unwatch_expr` |
| State: regs, source, call stack, stops | `debug_state` `dbg_resume` | `emu_debug_state` `emu_resume_debug` |
| Hardware inspectors | `hw_inspect` | `emu_hw_inspect` |
| Rewind (instruction / frame) | `rewind_enable` `rewind` `rewind_status` | `emu_rewind_enable` `emu_rewind` `emu_rewind_status` |
| Expressions, call stack, source lookup | `eval` `callstack` `source_at` | `emu_eval` `emu_callstack` `emu_source_at` |

Existing `break`/`watch`/`stepi`/`step_over`/`backtrace` are unchanged and cooperate with the new ones.
Expressions: no `eval`; `$FF`/`0xFF`, symbols, registers (`a f b c d e h l af bc de hl ix iy sp pc`, shadows,
flags `fz fc ...`), `byte(e)`, `word(e)`, `*e`, arithmetic/logic/compare.

## Hardware inspectors

48K/128K: border/ULA (port FE), 7FFD paging (ROM/screen/bank), AY registers with decoded tone/noise/mixer/envelope.
Next: NextReg groups, MMU slots, Layer 2, sprites (decoded), copper, turbo. The Spectrum data comes from ZEsarUX's
`get-io-ports` (no emulator patch needed).

## Rewind

ZEsarUX has no cheap in-memory history, so the ring is snapshot files (`.zsf`) every 5 frames, max 120 (the last 24 s).
Reverse-instruction is a binary search over the T-state window of the frame. Any host write, load or reset
invalidates the ring (stated in `rewind_status`). Plain `run` feeds the ring when rewind is on.
Limits found by testing: after a `.zsf` load the frame counter is not restored (the debugger keeps an offset), IM reads 0
and R may drift; registers/memory are restored exactly. The Next can only be snapshotted as `.zsf`.

## Findings that shaped the implementation

- ZRCP round trips took 41 ms (server Nagle x client delayed ACK); `TCP_QUICKACK` after each recv in `zrcp.py` makes them
  ~0.1 ms, which speeds up everything, not only the debugger.
- HALT: ZEsarUX reports PC = HALT+1 at once while the CPU spins; single steps spin and a breakpoint after HALT fires early.
  The debugger runs to the next frame start, then to the return into pc+1.
- A snapshot load leaves breakpoints disabled, and `delete` fails unless enabled: both are handled.
- The call stack is best effort (stale stack words are dropped when they name nothing).

## Tests

Unit (`tools/zxdev/tests/unit`, run in CI): `test_debugger_logic.py`, `test_hwinspect.py`, routes, MCP surface.
Local only (need ZEsarUX + sjasmplus; wired into `./zx selftest`): `tests/test_debugger.py` (`fixtures/dbasm.asm`),
`tests/ui/test_debugger_ui.py` (Playwright: `pip install -e tools/zxdev[ui]`, Chromium).

CI (`cloudstack.build.yaml`): `setup` runs `scripts/ci-provision.sh` (native sjasmplus and ZEsarUX+zxh built from pinned
sources; z88dk unpacked from the pinned toolchain image by `scripts/fetch-z88dk.py`; Chromium via Playwright; no docker) and `verify` runs `PRCHECK_STRICT=1 bash scripts/ci-prcheck.sh`: unit tests, sdk tools,
the debugger / disassembler round-trip / coverage tests (the programs are built before the round trip), dbtest, the asm48 walkthrough replay and test, and the Playwright UI tests. In strict
mode a tool that did not provision turns its test's SKIP into a failure. `bin/zx-make` builds natively when docker is unusable.
Without a toolchain (agent sandbox) tests print `SKIP: <test> (<reason>)`; `PRCHECK_FAST=1` runs only the unit part.

`projects/dbtest` is the C + asm version of the same program (`-O0 -debug` through `DEBUG=1`).
Run it with `./zx build dbtest && ./zx test dbtest`.

## DevBench HTTP guards

The REST API is reachable from any page the user's browser opens, so it is locked down: session commands that
change state (everything except a read-only allowlist, `READONLY_CMDS` in `devbench.py`) answer `405` to GET and
need POST; a non-GET `/api/*` request whose `Origin` is present and is not `http://127.0.0.1:<port>` /
`http://localhost:<port>` gets `403`; a `Host` header that is not one of those (DNS rebinding) gets `403` for every
request. Requests with no `Origin` (curl, MCP clients, the CLI) are unaffected. An explicit `--host` is added to
the allowed hosts.
