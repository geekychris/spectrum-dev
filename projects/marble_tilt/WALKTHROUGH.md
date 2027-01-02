# Marble Tilt - walkthrough

Tilt a floating 3D maze to roll the marble to the exit against the clock: holes, gates, bumpers and sand over eight levels.

## Controls

Q/A/O/P or cursor tilt, ENTER pause, B autopilot, H help, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough marble_tilt`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough marble_tilt --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/marble_tilt/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title, with level 1's board behind it
2. SPACE starts level 1, First Roll
3. B turns on the autopilot, which tilts the board
4. The marble is well on its way

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![rolling](screenshots/wt_rolling.png)
