# Miner Meteor - walkthrough

Collect every key in the cavern and reach the exit before the air runs out, past spikes, conveyors, collapsing floors and guardians. Six caverns.

## Controls

O/P walk, Q or SPACE jump, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough miner_meteor`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough miner_meteor --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/miner_meteor/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: collect the keys, then reach the exit
2. SPACE starts in the First Shaft
3. Hold P to walk right
4. Q jumps
5. The miner stands at the right-hand wall while the air runs down

![title](screenshots/wt_title.png)

![shaft](screenshots/wt_shaft.png)

![jumping](screenshots/wt_jumping.png)

![right-side](screenshots/wt_right-side.png)
