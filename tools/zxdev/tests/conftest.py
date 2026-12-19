"""ZX_CI_STRICT=1 (set by scripts/ci-prcheck.sh): a skipped test is a failure, so a pr-check that
lacks the toolchain, emulator or browser fails visibly instead of passing vacuously."""
import os

import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if os.environ.get("ZX_CI_STRICT") == "1" and rep.skipped:
        rep.outcome = "failed"
        rep.longrepr = f"ZX_CI_STRICT=1: skipped test treated as failure: {rep.longrepr}"
