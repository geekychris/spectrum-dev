# Ace Pilot 2 (Spectrum Next)

The port of `amiga_mcp/examples/ace_pilot2`: the original's `ap_core.c`, every function, with a new cockpit view
(`src/render.c`) and front end (`src/front.c`).

Controls: O / P bank, A nose up, Q nose down, SPACE fire, W / S throttle, B autopilot (also cursor keys,
Sinclair, Kempston).

## Memory (Next banking, `sdk/include/zxbank.h`)

| Where | What |
|---|---|
| banks 16, 17, 18, 19, 21, 23 at 0x0000 | the rules: flying, the pilots, the autopilot, the missions, the guns, the tick |
| bank 20 at 0x0000 | the view and its variables |
| bank 22 at 0x0000 | the front end and the briefings' text |
| 8K page 48 at 0x4000 | the game (`APGame`, about 5K) |
| 0x8000-0xEFFF | the frame loop, tables, the bank wrappers (`src/ap_tramp.c`), the SDK |

A call from one part of the rules into another goes through a wrapper in main memory (`src/ap_tramp.c`).

## The rules on a 16-bit int

The original's `int` is 32 bits and zsdcc's is 16, so the values the rules compute with are `int32_t` (loop
counters stay `int`). `tools/host_check.c` runs the original's 20,000-tick campaign on the host to its state hash;
`tools/trace.c` prints the hashes `test.py` compares with the Next's.

## Where it differs from the original

- The view is new: sky and rolling horizon, flat map features, simple solids for targets and aeroplanes.
- The rules keep near 25 ticks a second; the picture is drawn less often, and slows with more to draw.
- No music or effects; no pause or help pages.
