#!/usr/bin/env bash
# Jenkins pr-check gate (cloudstack.build.yaml `verify`).
#
#   stage 1 (always, hard fail): zxdev unit tests + sdk/tools tests
#   stage 2 (heavy): debugger / disassembler round trip / coverage, dbtest, asm48 walkthrough replay and test,
#     the build and walkthrough replay of every other project with a walkthrough.inputs (not WIP), Playwright UI tests.
#     Each runs only if its toolchain is present (sjasmplus, z88dk, or a working docker daemon; the built ZEsarUX; Playwright+Chromium),
#     otherwise it prints "SKIP: <name> (<reason>)". Nothing here needs a docker daemon or requests docker-cli.
#
# PRCHECK_FAST=1    stage 1 only (agent sandbox)
# PRCHECK_STRICT=1  any SKIP fails the script (set it in Jenkins when the image provides the toolchains)
# PRCHECK_ALLOW_UI_SKIP_NO_LIBS=1  allow the "ui" skip, but only when Chromium's launch log (build/ui/chromium-launch.log) shows
#                   "error while loading shared libraries" (or ci-provision.sh's ldd marker is non-empty). Needs root to fix: CS-821.
#                   TEMPORARY: remove the flag once CS-821 is rolled out. Any other Chromium failure stays fatal. The launch log (build/ui/chromium-launch.log) is printed on any ui skip.
# PRCHECK_PARALLEL=N walkthrough games built and replayed at once (default 4)
# PRCHECK_JOBS=N     make -j for each of those builds (default 2)
# PRCHECK_ALLOW_SKIP="name,name"  heavy tests whose SKIP does not fail strict mode. They are still reported as
#                   "SKIP (allowed)" with their reason, never as PASS. cloudstack.build.yaml allows none.
# The log shows what ran: each PASS row carries its count, skips inside a passing suite are printed as "partial skip:",
# and a full run lists every test file the gate does not run as "not run: <path> (<reason>)".
# The programs (asm48, hello48, sdktestnext, dbtest) are built before the disassembler round trip. With zcc available, or in
# strict mode, a missing C build fails that row (ZX_REQUIRE_C_ROUNDTRIP).
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
[ "${PRCHECK_NO_VENV:-0}" = "1" ] || export PATH="$PWD/.venv/bin:$PATH"
# native toolchains installed by scripts/ci-provision.sh
# (PRCHECK_NO_TOOLS=1 ignores them: the unit test of this script simulates a toolchain-less machine)
TOOLS="$PWD/third_party/ci-tools"
if [ "${PRCHECK_NO_TOOLS:-0}" != "1" ]; then
  export PATH="$TOOLS/bin:$TOOLS/z88dk/bin:$PATH"
  [ -d "$TOOLS/z88dk/lib/config" ] && export ZCCCFG="$TOOLS/z88dk/lib/config"
  [ -d "$TOOLS/z88dk" ] && export Z88DK_PATH="$TOOLS/z88dk"
fi
# Chromium installed by ci-provision.sh lives in a job-owned cache
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$TOOLS/playwright-browsers}"
export PYTHONPATH="$PWD/tools/zxdev/src${PYTHONPATH:+:$PYTHONPATH}"
LOGDIR="${TMPDIR:-/tmp}/prcheck.$$"
mkdir -p "$LOGDIR"
ZX="${PRCHECK_ZX:-./zx}"   # PRCHECK_ZX: stub for the unit test of this script
declare -a ROWS=()
FAILED=0
SKIPPED=0

row() { ROWS+=("$(printf '%-6s %s' "$1" "$2")"); }

fail() { FAILED=1; row FAIL "$1"; echo "FAIL: $1"; [ -f "$2" ] && tail -n 40 "$2"; }

# pass <name> <log>: PASS row with the count from the log (pytest's summary, else the script test's "  PASS" lines),
# then whatever the suite skipped itself
pass() {
  local n
  n=$(grep -E '^[0-9]+ (passed|skipped)' "$2" | tail -n 1 | sed -E 's/ in [0-9.]+s.*$//')
  if [ -z "$n" ]; then n=$(grep -cE '^[[:space:]]+PASS ' "$2"); [ "$n" = 0 ] && n="" || n="$n checks"; fi
  row PASS "$1${n:+ ($n)}"
  sed -n -E 's/^SKIPPED /        partial skip: &/p; s/^[[:space:]]+skip /        partial skip: /p' "$2"
}

stage1() {
  python -m pytest -q -rs tools/zxdev/tests/unit -c tools/zxdev/pyproject.toml --rootdir tools/zxdev >"$LOGDIR/unit.log" 2>&1
  if [ $? -ne 0 ]; then fail "unit tests" "$LOGDIR/unit.log"; else pass "unit tests" "$LOGDIR/unit.log"; fi
  python sdk/tools/test_tools.py >"$LOGDIR/sdk.log" 2>&1
  if [ $? -ne 0 ]; then fail "sdk tools" "$LOGDIR/sdk.log"; else pass "sdk tools" "$LOGDIR/sdk.log"; fi
}

# docker only counts when its daemon answers (pr-check has no docker-cli capability)
have_docker() { command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; }
have_asm() { command -v sjasmplus >/dev/null 2>&1 || have_docker; }
have_c()   { { command -v zcc >/dev/null 2>&1 && command -v sjasmplus >/dev/null 2>&1; } || have_docker; }
have_emu() { [ "${PRCHECK_NO_TOOLS:-0}" != "1" ] && [ -x "${PRCHECK_ZESARUX:-third_party/zesarux/src/zesarux}" ]; }
have_ui()  { python -c 'import playwright' >/dev/null 2>&1; }

# ui_skip_allowed_no_libs <reason>: the ui skip is allowed only with PRCHECK_ALLOW_UI_SKIP_NO_LIBS=1, a "no Chromium" reason
# and proof that system libraries are missing: "error while loading shared libraries" in the browser launch log written by
# this run (tools/zxdev/tests/browser_launch.py), or the ldd marker from ci-provision.sh. Any other Chromium failure is fatal.
ui_skip_allowed_no_libs() {
  [ "${PRCHECK_ALLOW_UI_SKIP_NO_LIBS:-0}" = "1" ] || return 1
  case "$1" in "no Chromium"*) ;; *) return 1 ;; esac
  grep -qs 'error while loading shared libraries' build/ui/chromium-launch.log || [ -s build/chromium-missing-libs.txt ]
}

# skip <name> <reason>: counts against strict mode unless the name is in PRCHECK_ALLOW_SKIP
skip() {
  if [ "$1" = ui ] && ui_skip_allowed_no_libs "$2"; then
    row "SKIP*" "$1 (allowed: $2)"; echo "SKIP: $1 ($2) [allowed by PRCHECK_ALLOW_UI_SKIP_NO_LIBS]"; return
  fi
  case ",${PRCHECK_ALLOW_SKIP:-}," in
    *",$1,"*) row "SKIP*" "$1 (allowed: $2)"; echo "SKIP: $1 ($2) [allowed by PRCHECK_ALLOW_SKIP]" ;;
    *) SKIPPED=1; row SKIP "$1 ($2)"; echo "SKIP: $1 ($2)" ;;
  esac
}

# run_heavy <name> <reason-if-missing-or-empty> <cmd...>   (reason empty = prerequisites present)
run_heavy() {
  local name="$1" why="$2"; shift 2
  if [ -n "$why" ]; then skip "$name" "$why"; return; fi
  local log="$LOGDIR/$(echo "$name" | tr -c 'A-Za-z0-9' _).log"
  "$@" >"$log" 2>&1
  judge "$name" "$log" $?
}

# judge <name> <log> <exit status>: the row of a heavy test that has run
judge() {
  local name="$1" log="$2"
  if [ "$3" -ne 0 ]; then fail "$name" "$log"; return; fi
  # a script test that skips itself prints "SKIP: ..." and exits 0. For pytest, only "no test passed" is a SKIP:
  # a partial skip (some tests passed) is a pass, its skips are listed in the log tail.
  local s
  s=$(grep -E '^SKIP: ' "$log" | head -n 1)
  if [ -z "$s" ] && grep -qE '^[0-9]+ skipped' "$log" && ! grep -qE '[0-9]+ passed' "$log"; then s=$(grep -E '^SKIPPED ' "$log" | head -n 1); fi
  if [ -n "$s" ]; then skip "$name" "${s#SKIP*: }"
  else pass "$name" "$log"; fi
}

# walk_one <game>: build it and replay its walkthrough; runs beside other games, so it only writes files
walk_one() {
  local g="$1" t0=$SECONDS
  if ! "$ZX" build "$g" -j"${PRCHECK_JOBS:-2}" >"$LOGDIR/build-$g.log" 2>&1; then echo "walkthrough $g: build failed"; return; fi
  ZX_REQUIRE_WALKTHROUGH_MATCH="${ZX_REQUIRE_WALKTHROUGH_MATCH:-1}" \
    python "projects/$g/test_walkthrough.py" >"$LOGDIR/walk-$g.log" 2>&1
  echo $? >"$LOGDIR/walk-$g.rc"
  echo "walkthrough $g: done in $((SECONDS - t0)) s"
}

reason_asm() { have_asm || echo "missing sjasmplus (scripts/ci-provision.sh)"; }
reason_emu() { have_emu || echo "ZEsarUX not built (scripts/ci-provision.sh)"; }
reason_both() { local r; r="$(reason_asm)"; [ -n "$r" ] && { echo "$r"; return; }; reason_emu; }

# test files the heavy and fast stages run (unit/ and ui/ run as pytest directories)
GATE_FILES=(sdk/tools/test_tools.py tools/zxdev/tests/test_debugger.py tools/zxdev/tests/test_disasm_roundtrip.py
  tools/zxdev/tests/test_disasm_coverage.py projects/dbtest/test.py projects/asm48/test_walkthrough.py projects/asm48/test.py)

# list every other test file with why it does not run here
list_not_run() {
  local f why n=0
  while IFS= read -r f; do
    case " ${GATE_FILES[*]} " in *" $f "*) continue ;; esac
    if [ -f "$(dirname "$f")/WIP" ]; then why="work in progress: $(head -n 1 "$(dirname "$f")/WIP" | cut -c1-100)"
    else
      case "$f" in
        projects/rolling_steel/tools/test_rsmath.py) why="host model with no assertions; used by projects/rolling_steel/test.py" ;;
        sdk/template/test.py) why="template, instantiated by tools/zxdev/tests/test_template.py" ;;
        *) why="not in the pr-check gate; run ./zx selftest" ;;
      esac
    fi
    echo "not run: $f ($why)"; n=$((n + 1))
  done < <(find projects sdk tools/zxdev/tests -name 'test*.py' -not -path '*/build*' \
             -not -path 'tools/zxdev/tests/unit/*' -not -path 'tools/zxdev/tests/ui/*' | LC_ALL=C sort)
  echo "not run: $n test files"
}

stage1
if [ "${PRCHECK_FAST:-0}" != "1" ]; then
  # PRCHECK_ONLY=ui runs just the ui row (unit tests of this script use it)
  if [ -z "${PRCHECK_ONLY:-}" ]; then
  run_heavy "debugger"           "$(reason_both)" python tools/zxdev/tests/test_debugger.py
  # projects share the SDK's compiled objects, within this run only
  export ZX_OBJ_CACHE="$PWD/build/objcache"
  rm -rf "$ZX_OBJ_CACHE"
  dbtest_build_failed=0
  asm48_build_failed=0
  if [ -z "$(reason_asm)" ]; then "$ZX" build asm48 >"$LOGDIR/build-asm48.log" 2>&1 || { fail "build asm48" "$LOGDIR/build-asm48.log"; asm48_build_failed=1; }; fi
  if [ -z "$(reason_asm)" ] && have_c; then
    for p in hello48 sdktestnext dbtest; do
      "$ZX" build "$p" >"$LOGDIR/build-$p.log" 2>&1 && continue
      fail "build $p" "$LOGDIR/build-$p.log"
      [ "$p" = dbtest ] && dbtest_build_failed=1
    done
  fi
  c_req=0; { have_c || [ "${PRCHECK_STRICT:-0}" = "1" ]; } && c_req=1
  run_heavy "disasm round trip"  "$(reason_asm)"  env ZX_REQUIRE_C_ROUNDTRIP="${ZX_REQUIRE_C_ROUNDTRIP:-$c_req}" \
    python tools/zxdev/tests/test_disasm_roundtrip.py
  run_heavy "disasm coverage"    "$(reason_both)" python tools/zxdev/tests/test_disasm_coverage.py

  r="$(reason_emu)"; [ -z "$r" ] && ! have_c && r="missing z88dk zcc (scripts/ci-provision.sh)"
  [ -z "$r" ] && [ "$dbtest_build_failed" = 1 ] && r="build failed"
  run_heavy "dbtest" "$r" python projects/dbtest/test.py

  r="$(reason_both)"
  [ -z "$r" ] && [ "$asm48_build_failed" = 1 ] && r="build failed"
  # once asm48 is built, its walkthrough must replay and match (ZX_REQUIRE_WALKTHROUGH_MATCH: no silent skip)
  run_heavy "asm48 walkthrough replay" "$r" env ZX_REQUIRE_WALKTHROUGH_MATCH="${ZX_REQUIRE_WALKTHROUGH_MATCH:-1}" \
    python projects/asm48/test_walkthrough.py
  run_heavy "asm48 test" "$r" python projects/asm48/test.py

  # every other walkthrough: build the game, replay it (a new walkthrough.inputs is gated without editing this script).
  # PRCHECK_PARALLEL games at a time; the rows are written afterwards, in name order.
  walk=()
  for d in $(printf '%s\n' projects/*/walkthrough.inputs | LC_ALL=C sort); do
    g="$(basename "$(dirname "$d")")"
    [ "$g" = asm48 ] && continue
    [[ "$g" =~ ^[A-Za-z0-9_-]+$ ]] || { fail "walkthrough: bad project name" /dev/null; continue; }
    [ -f "projects/$g/WIP" ] && continue
    GATE_FILES+=("projects/$g/test_walkthrough.py")
    walk+=("$g")
  done
  r="$(reason_both)"; [ -z "$r" ] && ! have_c && r="missing z88dk zcc (scripts/ci-provision.sh)"
  if [ -z "$r" ]; then
    export ZX LOGDIR
    export -f walk_one
    printf '%s\n' "${walk[@]}" | xargs -P "${PRCHECK_PARALLEL:-4}" -I{} bash -c 'walk_one "$1"' _ {}
  fi
  for g in "${walk[@]}"; do
    name="$g walkthrough replay"
    if [ -n "$r" ]; then skip "$name" "$r"
    elif [ -f "$LOGDIR/walk-$g.rc" ]; then judge "$name" "$LOGDIR/walk-$g.log" "$(cat "$LOGDIR/walk-$g.rc")"
    else fail "build $g" "$LOGDIR/build-$g.log"; skip "$name" "build failed"
    fi
  done

  fi
  r="$(reason_both)"; [ -z "$r" ] && ! have_ui && r="playwright not installed"
  run_heavy "ui" "$r" python -m pytest -q -rs tools/zxdev/tests/ui -c tools/zxdev/pyproject.toml --rootdir tools/zxdev
  case "${ROWS[${#ROWS[@]}-1]}" in SKIP*)
    for f in build/ui/chromium-launch.log build/chromium-missing-libs.txt; do [ -f "$f" ] && { echo "--- $f"; cat "$f"; }; done ;; esac
fi

if [ "${PRCHECK_FAST:-0}" != "1" ] && [ -z "${PRCHECK_ONLY:-}" ]; then echo; list_not_run; fi

echo; echo "pr-check summary:"; printf '  %s\n' "${ROWS[@]}"
if [ "$FAILED" -ne 0 ]; then echo "pr-check: FAILED"; exit 1; fi
if [ "${PRCHECK_STRICT:-0}" = "1" ] && [ "$SKIPPED" -ne 0 ]; then echo "pr-check: SKIPs are failures in strict mode"; exit 1; fi
echo "pr-check: ok"
