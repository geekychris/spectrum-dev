# Spectral Keep - walkthrough

Isometric adventure: find the relics in three keeps and carry them to the throne. Mind the ghosts.

## Controls

Q/A/O/P walk, SPACE jump, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough spectral_keep`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough spectral_keep --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/spectral_keep/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title screen
2. SPACE starts in The Gatehouse
3. Hold P to walk, SPACE jumps
4. Then O to walk back

![title](screenshots/wt_title.png)

![gate](screenshots/wt_gate.png)

![walked](screenshots/wt_walked.png)
