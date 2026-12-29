# RJ's Birthday Bash - walkthrough

RJ Mical's 70th: keep the guests happy across six party rooms and dodge the pot police.

## Controls

Q/A/O/P or cursor move, SPACE fire

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough rj_birthday`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough rj_birthday --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/rj_birthday/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: RJ's 70th birthday bash
2. SPACE starts the party in the foyer
3. A present is caught: 100 points
4. P walks right
5. Walking right leads into the next room

![title](screenshots/wt_title.png)

![foyer](screenshots/wt_foyer.png)

![catch](screenshots/wt_catch.png)

![later](screenshots/wt_later.png)
