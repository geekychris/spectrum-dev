#!/usr/bin/env bash
# Jenkins pr-check gate (cloudstack.build.yaml `verify`).
#
#   stage 1 (always, hard fail): zxdev unit tests + sdk/tools tests
#   stage 2 (heavy): debugger / disassembler round trip / coverage, dbtest, asm48 walkthrough replay, Playwright UI tests.
#     Each runs only if its toolchain is present (sjasmplus or z88dk or docker; the built ZEsarUX; Playwright+Chromium),
#     otherwise it prints "SKIP: <name> (<reason>)". Nothing here needs a docker daemon or requests docker-cli.
#
# PRCHECK_FAST=1    stage 1 only (agent sandbox)
# PRCHECK_STRICT=1  any SKIP fails the script (set it in Jenkins when the image provides the toolchains)
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
[ "${PRCHECK_NO_VENV:-0}" = "1" ] || export PATH="$PWD/.venv/bin:$PATH"
LOGDIR="${TMPDIR:-/tmp}/prcheck.$$"
mkdir -p "$LOGDIR"
declare -a ROWS=()
FAILED=0
SKIPPED=0

row() { ROWS+=("$(printf '%-6s %s' "$1" "$2")"); }

fail() { FAILED=1; row FAIL "$1"; echo "FAIL: $1"; [ -f "$2" ] && tail -n 40 "$2"; }

stage1() {
  python -m pytest -q tools/zxdev/tests/unit -c tools/zxdev/pyproject.toml --rootdir tools/zxdev >"$LOGDIR/unit.log" 2>&1
  if [ $? -ne 0 ]; then fail "unit tests" "$LOGDIR/unit.log"; else row PASS "unit tests"; fi
  python sdk/tools/test_tools.py >"$LOGDIR/sdk.log" 2>&1
  if [ $? -ne 0 ]; then fail "sdk tools" "$LOGDIR/sdk.log"; else row PASS "sdk tools"; fi
}

have_asm() { command -v sjasmplus >/dev/null 2>&1 || command -v docker >/dev/null 2>&1; }
have_c()   { command -v z88dk-zcc >/dev/null 2>&1 || command -v zcc >/dev/null 2>&1 || command -v docker >/dev/null 2>&1; }
have_emu() { [ -x third_party/zesarux/src/zesarux ]; }
have_ui()  { python -c 'import playwright' >/dev/null 2>&1; }

# run_heavy <name> <reason-if-missing-or-empty> <cmd...>   (reason empty = prerequisites present)
run_heavy() {
  local name="$1" why="$2"; shift 2
  if [ -n "$why" ]; then SKIPPED=1; row SKIP "$name ($why)"; echo "SKIP: $name ($why)"; return; fi
  local log="$LOGDIR/$(echo "$name" | tr -c 'A-Za-z0-9' _).log"
  "$@" >"$log" 2>&1
  local rc=$?
  if [ $rc -ne 0 ]; then fail "$name" "$log"; return; fi
  # a test that skips itself prints "SKIP: ..." and exits 0; pytest -rs prints "SKIPPED"
  local s
  s=$(grep -E '^(SKIP: |SKIPPED )' "$log" | head -n 1)
  if [ -n "$s" ]; then SKIPPED=1; row SKIP "$name (${s#SKIP*: })"; echo "SKIP: $name (${s#SKIP*: })"
  else row PASS "$name"; fi
}

reason_asm() { have_asm || echo "missing sjasmplus/docker"; }
reason_emu() { have_emu || echo "ZEsarUX not built (scripts/build-emulator.sh)"; }
reason_both() { local r; r="$(reason_asm)"; [ -n "$r" ] && { echo "$r"; return; }; reason_emu; }

stage1
if [ "${PRCHECK_FAST:-0}" != "1" ]; then
  run_heavy "debugger"           "$(reason_both)" python tools/zxdev/tests/test_debugger.py
  run_heavy "disasm round trip"  "$(reason_asm)"  python tools/zxdev/tests/test_disasm_roundtrip.py
  run_heavy "disasm coverage"    "$(reason_both)" python tools/zxdev/tests/test_disasm_coverage.py

  r="$(reason_emu)"; [ -z "$r" ] && ! have_c && r="missing z88dk-zcc/docker"
  if [ -z "$r" ]; then ./zx build dbtest >"$LOGDIR/build-dbtest.log" 2>&1 || { fail "build dbtest" "$LOGDIR/build-dbtest.log"; r="build failed"; }; fi
  run_heavy "dbtest" "$r" python projects/dbtest/test.py

  r="$(reason_both)"
  if [ -z "$r" ]; then ./zx build asm48 >"$LOGDIR/build-asm48.log" 2>&1 || { fail "build asm48" "$LOGDIR/build-asm48.log"; r="build failed"; }; fi
  run_heavy "asm48 walkthrough replay" "$r" python projects/asm48/test_walkthrough.py

  r="$(reason_both)"; [ -z "$r" ] && ! have_ui && r="playwright not installed"
  run_heavy "ui tests" "$r" python -m pytest -q -rs tools/zxdev/tests/ui -c tools/zxdev/pyproject.toml --rootdir tools/zxdev
fi

echo; echo "pr-check summary:"; printf '  %s\n' "${ROWS[@]}"
if [ "$FAILED" -ne 0 ]; then echo "pr-check: FAILED"; exit 1; fi
if [ "${PRCHECK_STRICT:-0}" = "1" ] && [ "$SKIPPED" -ne 0 ]; then echo "pr-check: SKIPs are failures in strict mode"; exit 1; fi
echo "pr-check: ok"
