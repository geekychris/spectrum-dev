# Frank the Frog - walkthrough

Hop Frank across the traffic and the river's logs and rafts into the four ponds.

## Controls

Q/A/O/P hop, SPACE start, Kempston

## Watch it

DevBench: `./zx devbench`, open `/arcade` and press **Watch walkthrough** on the game's card, or replay it
headless: `./zx walkthrough frank_the_frog`. The captioned input script is `walkthrough.inputs`; the screenshots and the
GIF below are made from it by `./zx walkthrough frank_the_frog --record`.

![walkthrough](screenshots/wt_walkthrough.gif)

## Replay test

`python projects/frank_the_frog/test_walkthrough.py` boots the game in a fresh process, plays the script, checks the
`expect` log lines and every checkpoint's screen hash, and plays it again to prove the run is deterministic.

## What the walkthrough does

1. The title: cross the road and the river into the four ponds
2. SPACE starts
3. Q hops up a row, 10 points for each new one
4. Keep hopping into the traffic
5. Splat: back at the start with one life fewer

![title](screenshots/wt_title.png)

![start](screenshots/wt_start.png)

![splat](screenshots/wt_splat.png)
