# Rotoball - walkthrough

Split-screen ball sport: carry the ball over the other goal line. 1 player v CPU, or 2.

## Controls

P1 WASD, P2 IJKL, joysticks, SPACE

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough rotoball`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough rotoball --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/rotoball/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: one player against the CPU, or two players
2. SPACE starts a one-player match
3. Hold D to strafe right
4. The CPU scores a goal

![title](screenshots/wt_title.png)

![kickoff](screenshots/wt_kickoff.png)

![tackle](screenshots/wt_tackle.png)

![goal](screenshots/wt_goal.png)
