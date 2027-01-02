# Block Breaker 3D - walkthrough

Breakout down a tunnel: steer the ball into bricks 3 deep. 8 levels, capsules, tough and steel.

## Controls

QAOP/joystick move, SPACE serve, H help

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough block_breaker_3d`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough block_breaker_3d --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/block_breaker_3d/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen, with the autopilot's demo behind it
2. SPACE starts level 1
3. SPACE serves the ball
4. Hold O and P to move the bat
5. The ball got past: one life is gone, serve again

![title](screenshots/wt_title.png)

![level1](screenshots/wt_level1.png)

![lost-a-ball](screenshots/wt_lost-a-ball.png)
