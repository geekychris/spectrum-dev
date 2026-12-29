# Rock Blaster - walkthrough

Vector rock shooter: turn, thrust and blast the drifting rocks before they smash your ship.

## Controls

O/P rotate, Q thrust, SPACE fire

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough rock_blaster`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough rock_blaster --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/rock_blaster/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: high scores and controls
2. SPACE starts level 1
3. Hold P to rotate, SPACE fires, Q thrusts
4. The ship drifts on among the rocks

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![flying](screenshots/wt_flying.png)

![drifting](screenshots/wt_drifting.png)
