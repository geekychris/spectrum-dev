# Tank Duel - walkthrough

A tank fight in a walled arena, seen from the turret: scouts, mortars and shielded bulwarks.

## Controls

Q/A drive, O/P turn, SPACE fire

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough tank_duel`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough tank_duel --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/tank_duel/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts round 1
3. B hands the tank to the autopilot
4. The autopilot destroys the enemies and clears the round
5. Round 2 is under way

![title](screenshots/wt_title.png)

![round1](screenshots/wt_round1.png)

![cleared](screenshots/wt_cleared.png)

![round2](screenshots/wt_round2.png)
