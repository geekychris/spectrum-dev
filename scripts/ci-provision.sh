#!/usr/bin/env bash
# Provision the native toolchains pr-check needs (no docker): sjasmplus, ZEsarUX (z88dk only if opted in, see below) (+zxh patches), Chromium for
# Playwright. Idempotent; installs under third_party/ci-tools (bin/ is prepended to PATH by ci-prcheck.sh).
# Each step logs and continues on failure, so ci-prcheck.sh (PRCHECK_STRICT=1 in Jenkins) names exactly what is missing.
source "$(dirname "$0")/lib.sh"
set +e
TOOLS="$THIRD_PARTY/ci-tools"; mkdir -p "$TOOLS/bin" "$ZX_ROOT/build"
# apt packages the opt-in z88dk source build needs; installed only when we can (root, or passwordless sudo).
SUDO=""; [ "$(id -u)" = 0 ] || { have sudo && sudo -n true 2>/dev/null && SUDO="sudo -n"; }
CAN_APT=0; { [ "$(id -u)" = 0 ] || [ -n "$SUDO" ]; } && have apt-get && CAN_APT=1
if [ "$CAN_APT" = 1 ] && [ "${ZX_CI_BUILD_Z88DK:-0}" = 1 ] && ! have zcc && [ ! -x "$TOOLS/z88dk/bin/zcc" ]; then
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

# z88dk: there is no prebuilt Linux release (releases are osx/win32/source, the nightly tarball is source-only), and a
# source build needs gmp, m4, bison, flex, re2c, texinfo and Perl modules (Modern::Perl, Path::Tiny, ...) and takes
# 30-100 min, far over the setup budget. So it is opt-in (ZX_CI_BUILD_Z88DK=1, for an image/host that has those) and
# otherwise skipped with a warning; ci-prcheck.sh then reports "SKIP: dbtest (missing z88dk zcc)", which
# cloudstack.build.yaml allows explicitly (PRCHECK_ALLOW_SKIP=dbtest). build.sh exits 0 even when make failed, so
# success is judged only by bin/zcc existing.
if ! have zcc && [ ! -x "$TOOLS/z88dk/bin/zcc" ]; then
  if [ "${ZX_CI_BUILD_Z88DK:-0}" = 1 ]; then
    step "z88dk $Z88DK_REF (from source; takes a long time)"
    d="$TOOLS/z88dk"; rm -rf "$d"
    git clone -q --depth 1 --branch "$Z88DK_REF" --recurse-submodules https://github.com/z88dk/z88dk.git "$d" \
      && ( cd "$d" && export BUILD_SDCC=1 BUILD_SDCC_HTTP=1 && chmod +x build.sh && ./build.sh -k ) >"$ZX_ROOT/build/z88dk.log" 2>&1
    if [ -x "$d/bin/zcc" ]; then ok "z88dk"
    else warn "z88dk build failed: no $d/bin/zcc; last log lines:"; tail -n 15 "$ZX_ROOT/build/z88dk.log" >&2; fi
  else
    warn "z88dk not provisioned (no prebuilt Linux release; set ZX_CI_BUILD_Z88DK=1 to build from source): C projects (dbtest) will SKIP"
  fi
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
