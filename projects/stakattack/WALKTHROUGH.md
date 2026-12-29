# StakAttack - walkthrough

Gem pieces fall into the well: rotate and slide them to fill rows. Every ten rows it gets faster.

## Controls

O/P move, Q rotate, A drop, SPACE slam

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough stakattack`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough stakattack --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/stakattack/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts a game
3. Q rotates and O/P move the falling piece; SPACE slams it down
4. Three pieces locked

![title](screenshots/wt_title.png)

![start](screenshots/wt_start.png)

![stacked](screenshots/wt_stacked.png)
