# Lunar Rider - walkthrough

Drive the moon buggy over craters, rocks and mines, shooting UFOs, through 26 zones.

## Controls

O/P speed, Q/SPACE jump, A/fire shoot

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough lunar_rider`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough lunar_rider --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/lunar_rider/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title and the high scores
2. SPACE starts the patrol
3. Q jumps, A shoots
4. A mine, then a crater: each costs a life
5. With no lives left the game is over and the title returns

![title](screenshots/wt_title.png)

![zone1](screenshots/wt_zone1.png)

![crater](screenshots/wt_crater.png)

![back](screenshots/wt_back.png)
