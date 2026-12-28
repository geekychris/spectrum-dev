# voxeltest - walkthrough

A tech demo of the SDK's voxel terrain (`sdk/include/voxel.h`, the slice loop in `sdk/src/next/voxel_draw.asm`):
rolling hills from sines, a colour per 4 x 4 cells, a striped road as the ribbon, drawn from three cameras. Each
view's checksum is logged and `test.py` compares it, and every pixel, with `voxel.c`'s C reference built on the host.
The 16K height map is in 16K bank 20 at 0x0000 (`BANKED_BSS := heights.c:20`, `sdk/include/zxbank.h`).

## Controls

SPACE: the next view.

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough voxeltest`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough voxeltest --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/voxeltest/test_walkthrough.py` boots the demo in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.
