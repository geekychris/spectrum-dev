"""Replay test: ./zx walkthrough block_breaker_3d --check (own process per emulator run)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _walkthrough_test  # noqa: E402

sys.exit(_walkthrough_test.main("block_breaker_3d"))
