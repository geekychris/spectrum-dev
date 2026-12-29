# Boing Pinball - walkthrough

The Comet Tour table with the Boing ball: bumpers, drop targets, ramp, orbit, missions, multiball.

## Controls

Z/M flippers, SPACE plunger, Q nudge

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough boing_pinball`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough boing_pinball --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/boing_pinball/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title plays an attract demo on the Comet Tour table
2. SPACE starts a game
3. Hold SPACE to draw the plunger, let go to launch
4. Z and M work the flippers
5. The ball hits the bumpers and scores
6. Drained: the bonus for ball 1 is counted

![title](screenshots/wt_title.png)

![ball1](screenshots/wt_ball1.png)

![bonus](screenshots/wt_bonus.png)
