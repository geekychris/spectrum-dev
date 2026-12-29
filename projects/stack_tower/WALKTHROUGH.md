# Stack Tower - walkthrough

Falling blocks round a 3D tower of 16 columns: turn the tower, fill whole rings to clear them.

## Controls

O/P turn, Q/X Z rotate, A drop, SPACE, C hold, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough stack_tower`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough stack_tower --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/stack_tower/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen: the tower's painting, the mode and level choice
2. SPACE starts a Marathon game at level 1
3. The first piece hangs at the top of the tower
4. P turns the tower under the piece
5. Q rotates the piece
6. A drops it
7. Turn the other way for the next piece
8. and drop it beside the first
9. Two pieces are stacked and the score has moved

![title](screenshots/wt_title.png)

![playing](screenshots/wt_playing.png)

![stacked](screenshots/wt_stacked.png)
