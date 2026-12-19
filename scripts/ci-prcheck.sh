#!/usr/bin/env bash
# Jenkins pr-check: host unit tests, then every test that needs the toolchain / emulator / browser.
# Strict: ZX_CI_STRICT=1 makes pytest skips failures, and the script tests below must not print SKIP,
# so a missing toolchain fails the build instead of passing vacuously.
#   PRCHECK_FAST=1  run only the host unit tests (no network, no toolchain)
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
export ZX_CI_STRICT=1
fails=()
LOG=$(mktemp -d)

run() {   # run <name> <cmd...>: own subprocess, fail on non-zero exit or on any SKIP line
  local name=$1; shift
  echo "=== $name"
  "$@" >"$LOG/$name.log" 2>&1; local rc=$?
  cat "$LOG/$name.log"
  if [ $rc -ne 0 ]; then fails+=("$name (exit $rc)")
  elif grep -qiE '^\s*SKIP[: ]' "$LOG/$name.log"; then fails+=("$name (skipped part of its checks)"); fi
}

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q --disable-pip-version-check --cache-dir .pip-cache pytest pillow numpy mcp starlette uvicorn httpx || { echo "pip install failed"; exit 1; }
export PATH="$ROOT/.venv/bin:$PATH"
run unit python -m pytest -q tools/zxdev/tests/unit -c tools/zxdev/pyproject.toml --rootdir tools/zxdev
run sdk-tools python sdk/tools/test_tools.py

if [ "${PRCHECK_FAST:-0}" != 1 ]; then
  # toolchain: z88dk + sjasmplus via the repo's Docker image, else assume they are on PATH
  if command -v docker >/dev/null 2>&1; then ./scripts/build-toolchain-image.sh || fails+=(toolchain-image)
  elif ! { command -v zcc && command -v sjasmplus; } >/dev/null 2>&1; then fails+=("toolchain: neither docker nor z88dk+sjasmplus found"); fi
  ./scripts/build-emulator.sh || fails+=(emulator-build)
  { .venv/bin/pip install -q playwright && { python -m playwright install --with-deps chromium || python -m playwright install chromium; }; } || fails+=(playwright-install)

  for p in dbtest asm48 hello48 sdktestnext; do run "build-$p" ./zx build "$p"; done
  run test-debugger python tools/zxdev/tests/test_debugger.py
  run test-disasm-roundtrip python tools/zxdev/tests/test_disasm_roundtrip.py
  run test-disasm-coverage python tools/zxdev/tests/test_disasm_coverage.py
  run test-dbtest ./zx test dbtest
  run walkthrough-asm48 python projects/asm48/test_walkthrough.py
  run ui python -m pytest -q tools/zxdev/tests/ui -c tools/zxdev/pyproject.toml --rootdir tools/zxdev
fi

if [ ${#fails[@]} -gt 0 ]; then printf 'pr-check FAILED:\n'; printf '  - %s\n' "${fails[@]}"; exit 1; fi
echo "pr-check OK"
