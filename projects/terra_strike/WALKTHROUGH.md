# Terra Strike - walkthrough

Fly over a fractal island and destroy the tanks, buildings and ships; land on the pad to refuel.

## Controls

5-8 fly, A/Z throttle, SPACE fire

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough terra_strike`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough terra_strike --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/terra_strike/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts level 1, landed on the pad
3. Hold 7 to lift off
4. Hold A for the throttle
5. SPACE fires while the fighter heads for its targets

![title](screenshots/wt_title.png)

![takeoff](screenshots/wt_takeoff.png)

![flying](screenshots/wt_flying.png)

![away](screenshots/wt_away.png)
