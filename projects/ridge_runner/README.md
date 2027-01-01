# Ridge Runner (Spectrum Next)

The port of `amiga_mcp/examples/ridge_runner` (`tools/orig`): its rules (`src/rr_core.c`, checked against the
original's by `tools/check_core.sh`) and its scene as polygons on Layer 2.

Controls: O / P steer, Q throttle, A brake, SPACE boost, B autopilot (also cursor keys, Sinclair, Kempston).

## Memory (Next banking, `sdk/include/zxbank.h`)

| Where | What |
|---|---|
| bank 16 at 0x0000 | the rules (`rr_core.c`) |
| bank 17 at 0x0000 | the view (`view.c`); its 6.8K of work arrays in 8K page 40 at 0x4000 while it runs |
| bank 18 at 0x0000 | the front end (`front.c`) |
| 0x8000-0xEFFF | the frame loop, the ground's heights (`rr_ground.c`), the SDK, the variables |

## Where it differs from the original

- Three lives: a race lost (the clock, or finishing fourth) costs one, and the track is raced again.
- The ground window is 3 cells each side (the original's 68k has 4), the picture is drawn 96 rows high and line
  doubled, and the bikes are flat polygons.
- About 3 frames drawn a second; the rules keep their 25 ticks a second.
- No sound but the beeper's blips; no pause or help pages.
