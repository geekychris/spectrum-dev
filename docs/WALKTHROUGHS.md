# Walkthroughs (RETROKIT-10)

A walkthrough is `projects/<game>/walkthrough.inputs`: JSON lines `{frame, action?, keys?, caption?, expect?, checkpoint?,
screen_hash?}` (`action` = press/hold/release/type/joystick; `expect` = guest log text that must have appeared by then;
`checkpoint` + `screen_hash` = the screen must hash to it). `walkthrough.py` parses/plays/records; unhashed checkpoints are
only allowed while recording.

    ./zx walkthrough <game>              play, print captions and results
    ./zx walkthrough <game> --check      play twice, each in its own process, must pass and be identical
    ./zx walkthrough <game> --record     fill hashes, write screenshots/wt_<checkpoint>.png and wt_walkthrough.gif (< 1 MiB)
    ./zx walkthrough <game> --scaffold   write WALKTHROUGH.md, a script skeleton and test_walkthrough.py

Replay test per game: `projects/<g>/test_walkthrough.py` (a few lines calling `projects/_walkthrough_test.py`); it is run by
`./zx selftest`. DevBench: `/arcade` shows **Watch walkthrough** on every game that has a script (boots it, plays it with caption
overlay, then hands over); `POST /api/walkthrough/{game}/play`; MCP `walkthrough_list`, `walkthrough_play`.

## Status

Done and verified (real emulator): **asm48** (`WALKTHROUGH.md`, script, hashes, screenshots, GIF, replay test
pass twice and are identical) and the UI button (Playwright test with a throwaway game).

**Other games** are tracked in RETROKIT-28: for each, `./zx build g && ./zx walkthrough g --scaffold`, edit the
captions/inputs, `./zx walkthrough g --record`, commit. No hashes or inputs are invented.

`./zx walkthrough --all --scaffold|--record|--check` runs one subprocess per game and prints a PASS/FAIL table.
`tests/unit/test_walkthrough_coverage.py` checks only games that have a walkthrough (it makes no claim about how many).
Jenkins pr-check (`scripts/ci-prcheck.sh`) replays the asm48 walkthrough in strict mode.
