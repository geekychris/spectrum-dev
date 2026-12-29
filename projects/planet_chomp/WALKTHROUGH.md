# Planet Chomp - walkthrough

A maze chase round a tiny planet in 3D: eat every crumb, dodge four spooks, grab a golden key to turn the tables.

## Controls

QAOP steer, Z/X spin, C planet, H pause

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough planet_chomp`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough planet_chomp --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/planet_chomp/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title, with the planet turning behind it
2. SPACE starts a game
3. Hold P, then Q, then O to steer round the planet eating crumbs
4. Four crumbs eaten: the score reads 40

![title](screenshots/wt_title.png)

![ready](screenshots/wt_ready.png)

![eating](screenshots/wt_eating.png)

![crumbs](screenshots/wt_crumbs.png)
