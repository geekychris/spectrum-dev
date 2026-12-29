#!/usr/bin/env bash
# Provision the native toolchains pr-check needs (no docker): sjasmplus, z88dk, ZEsarUX (+zxh patches), Chromium for
# Playwright. Idempotent; installs under third_party/ci-tools (bin/ is prepended to PATH by ci-prcheck.sh).
# Each step logs and continues on failure, so ci-prcheck.sh (PRCHECK_STRICT=1 in Jenkins) names exactly what is missing.
source "$(dirname "$0")/lib.sh"
set +e
TOOLS="$THIRD_PARTY/ci-tools"; mkdir -p "$TOOLS/bin" "$ZX_ROOT/build"
SUDO=""; [ "$(id -u)" = 0 ] || { have sudo && sudo -n true 2>/dev/null && SUDO="sudo -n"; }
CAN_APT=0; { [ "$(id -u)" = 0 ] || [ -n "$SUDO" ]; } && have apt-get && CAN_APT=1

if ! have sjasmplus && [ ! -x "$TOOLS/bin/sjasmplus" ]; then
  step "sjasmplus $SJASMPLUS_REF"
  d="$TOOLS/src/sjasmplus"; rm -rf "$d"
  git clone -q --depth 1 --branch "$SJASMPLUS_REF" --recurse-submodules https://github.com/z00m128/sjasmplus.git "$d" \
    && make -C "$d" -j"$(ncpu)" >"$ZX_ROOT/build/sjasmplus.log" 2>&1 \
    && install -m 755 "$d/sjasmplus" "$TOOLS/bin/sjasmplus" && ok "sjasmplus" || warn "sjasmplus build failed (build/sjasmplus.log)"
fi

# z88dk: there is no prebuilt Linux release and a source build needs root packages and 30-100 min, so the toolchain's
# pinned image (Z88DK_IMAGE, lib.sh) is unpacked from the registry. No guard on an earlier unpack: fetch-z88dk.py
# skips the download when its .image marker matches, so a bumped pin is refetched.
if ! have zcc; then
  step "z88dk from $Z88DK_IMAGE"
  python3 "$ZX_ROOT/scripts/fetch-z88dk.py" "$Z88DK_IMAGE" "$TOOLS/z88dk" >"$ZX_ROOT/build/z88dk.log" 2>&1 \
    && ok "z88dk" || { warn "z88dk fetch failed (build/z88dk.log)"; tail -n 15 "$ZX_ROOT/build/z88dk.log" >&2; }
fi

if [ ! -x "$ZESARUX_BIN" ]; then
  step "ZEsarUX + zxh"
  "$ZX_ROOT/scripts/build-emulator.sh" >"$ZX_ROOT/build/zesarux-ci.log" 2>&1 && ok "ZEsarUX" \
    || warn "ZEsarUX build failed (build/zesarux-ci.log)"
fi

py="$ZX_ROOT/.venv/bin/python"; [ -x "$py" ] || py=python3
if "$py" -c 'import playwright' 2>/dev/null; then
  step "Chromium for Playwright"
  # a browser cache the job owns (the agent's home may be read-only or shared); ci-prcheck.sh exports the same path
  export PLAYWRIGHT_BROWSERS_PATH="$TOOLS/playwright-browsers"; mkdir -p "$PLAYWRIGHT_BROWSERS_PATH"
  : >"$ZX_ROOT/build/playwright.log"
  if [ "$CAN_APT" = 1 ]; then $SUDO env "PATH=$PATH" "PLAYWRIGHT_BROWSERS_PATH=$PLAYWRIGHT_BROWSERS_PATH" "$py" -m playwright install-deps chromium >>"$ZX_ROOT/build/playwright.log" 2>&1; fi
  if "$py" -m playwright install chromium-headless-shell >>"$ZX_ROOT/build/playwright.log" 2>&1; then :
  elif "$py" -m playwright install chromium >>"$ZX_ROOT/build/playwright.log" 2>&1; then :
  else warn "playwright browser install failed (build/playwright.log)"; fi
  rm -f "$ZX_ROOT/build/chromium-missing-libs.txt"
  if "$py" "$ZX_ROOT/tools/zxdev/tests/browser_launch.py" >>"$ZX_ROOT/build/playwright.log" 2>&1; then ok "chromium"
  else
    warn "chromium does not start (build/ui/chromium-launch.log)"
    # missing shared libraries are the one failure we can prove and cannot fix without root
    for b in $(find "$PLAYWRIGHT_BROWSERS_PATH" -type f \( -name chrome -o -name headless_shell \) 2>/dev/null); do
      have ldd && ldd "$b" 2>&1 | grep 'not found' >>"$ZX_ROOT/build/chromium-missing-libs.txt"
    done
    [ -s "$ZX_ROOT/build/chromium-missing-libs.txt" ] && warn "missing libs: $(sort -u "$ZX_ROOT/build/chromium-missing-libs.txt" | tr -s ' \t\n' ' ')"
  fi
fi
exit 0
