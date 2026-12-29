# ScAIry Fun - walkthrough

Your car drives itself and scores on autopilot, but it has blind spots: take the wheel just before it gets something wrong.

## Controls

O/P steer, A brake, Q drive, SPACE autopilot, V view, H rules

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough scairy_fun`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough scairy_fun --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/scairy_fun/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title of Scairy Fun
2. SPACE rides route 1
3. The ride is under way: Q drives, O and P steer
4. Further along, the score multiplier goes up

![title](screenshots/wt_title.png)

![intro](screenshots/wt_intro.png)

![driving](screenshots/wt_driving.png)

![multiplier](screenshots/wt_multiplier.png)
