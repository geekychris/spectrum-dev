# Nova Defense - walkthrough

Defend the base against a swarm of 48 aliens and the bonus comet, behind crumbling crystal shields.

## Controls

O/P move, SPACE fire, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough nova_defense`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough nova_defense --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/nova_defense/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts wave 1
3. Hold O to move left, SPACE fires
4. Move right with P and fire again
5. Two aliens down

![title](screenshots/wt_title.png)

![wave1](screenshots/wt_wave1.png)

![scoring](screenshots/wt_scoring.png)
