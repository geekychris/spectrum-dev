# Bullion Dash - walkthrough

Grab the gold, dig holes to trap the guards, climb out. 150 levels and a level editor.

## Controls

QAOP, FIRE+O/P dig, E editor, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough bullion_dash`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough bullion_dash --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/bullion_dash/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: controls, high scores and the start level
2. SPACE starts at level 1
3. Hold P to run right past the guard's ladder
4. Hold O to run back left
5. The guard catches the runner
6. Back at the start with four lives

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![life-lost](screenshots/wt_life-lost.png)
