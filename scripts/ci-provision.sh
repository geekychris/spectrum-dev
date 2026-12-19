#!/usr/bin/env bash
# Provision the native toolchains pr-check needs (no docker): sjasmplus, z88dk, ZEsarUX (+zxh patches), Chromium for
# Playwright. Idempotent; installs under third_party/ci-tools (bin/ is prepended to PATH by ci-prcheck.sh).
# Each step logs and continues on failure, so ci-prcheck.sh (PRCHECK_STRICT=1 in Jenkins) names exactly what is missing.
source "$(dirname "$0")/lib.sh"
set +e
TOOLS="$THIRD_PARTY/ci-tools"; mkdir -p "$TOOLS/bin" "$ZX_ROOT/build"
# apt packages z88dk (from source) and Chromium need; installed only when we can (root, or passwordless sudo).
SUDO=""; [ "$(id -u)" = 0 ] || { have sudo && sudo -n true 2>/dev/null && SUDO="sudo -n"; }
CAN_APT=0; { [ "$(id -u)" = 0 ] || [ -n "$SUDO" ]; } && have apt-get && CAN_APT=1
if [ "$CAN_APT" = 1 ] && ! have zcc && [ ! -x "$TOOLS/z88dk/bin/zcc" ]; then
  $SUDO apt-get install -y --no-install-recommends libgmp-dev libxml2-dev bison flex m4 re2c dos2unix texinfo \
    cpanminus libboost-dev zlib1g-dev ragel >"$ZX_ROOT/build/apt.log" 2>&1 || warn "apt install of z88dk prerequisites failed (build/apt.log)"
fi
Z88DK_REF="${Z88DK_REF:-v2.3}"

if ! have sjasmplus && [ ! -x "$TOOLS/bin/sjasmplus" ]; then
  step "sjasmplus $SJASMPLUS_REF"
  d="$TOOLS/src/sjasmplus"; rm -rf "$d"
  git clone -q --depth 1 --branch "$SJASMPLUS_REF" --recurse-submodules https://github.com/z00m128/sjasmplus.git "$d" \
    && make -C "$d" -j"$(ncpu)" >"$ZX_ROOT/build/sjasmplus.log" 2>&1 \
    && install -m 755 "$d/sjasmplus" "$TOOLS/bin/sjasmplus" && ok "sjasmplus" || warn "sjasmplus build failed (build/sjasmplus.log)"
fi

if ! have zcc && [ ! -x "$TOOLS/z88dk/bin/zcc" ]; then
  step "z88dk $Z88DK_REF (from source; takes a while)"
  d="$TOOLS/z88dk"; rm -rf "$d"
  git clone -q --depth 1 --branch "$Z88DK_REF" --recurse-submodules https://github.com/z88dk/z88dk.git "$d" \
    && ( cd "$d" && export BUILD_SDCC=1 BUILD_SDCC_HTTP=1 && chmod +x build.sh && ./build.sh -k ) >"$ZX_ROOT/build/z88dk.log" 2>&1 \
    && ok "z88dk" || warn "z88dk build failed (build/z88dk.log)"
fi

if [ ! -x "$ZESARUX_BIN" ]; then
  step "ZEsarUX + zxh"
  "$ZX_ROOT/scripts/build-emulator.sh" >"$ZX_ROOT/build/zesarux-ci.log" 2>&1 && ok "ZEsarUX" \
    || warn "ZEsarUX build failed (build/zesarux-ci.log)"
fi

py="$ZX_ROOT/.venv/bin/python"; [ -x "$py" ] || py=python3
if "$py" -c 'import playwright' 2>/dev/null; then
  step "Chromium for Playwright"
  # --with-deps needs root/sudo (it would prompt for a password otherwise): only then
  { [ "$CAN_APT" = 1 ] && $SUDO env "PATH=$PATH" "$py" -m playwright install --with-deps chromium >"$ZX_ROOT/build/playwright.log" 2>&1; } \
    || "$py" -m playwright install chromium >>"$ZX_ROOT/build/playwright.log" 2>&1 \
    && ok "chromium" || warn "playwright chromium install failed (build/playwright.log)"
fi
exit 0
