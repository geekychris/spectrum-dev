#!/usr/bin/env bash
# Build the toolchain image: z88dk (official image, pinned) + sjasmplus.
# Native for the host architecture (z88dk publishes amd64 and arm64).
source "$(dirname "$0")/lib.sh"

step "toolchain image $TOOLCHAIN_IMAGE (z88dk + sjasmplus $SJASMPLUS_REF)"
have docker || die "Docker is required (Docker Desktop, Rancher Desktop, OrbStack, colima, or docker-ce)"
docker info >/dev/null 2>&1 || die "Docker is installed but not running – start it and retry"
# `docker image prune -a` (which something on a shared machine may run) removes
# images no container uses; a stopped placeholder container keeps ours "in use".
keep_image() {
  # one per version: another checkout (or cpc-dev's fallback) may still use an older one
  local name="zx-dev-toolchain-keep-${TOOLCHAIN_IMAGE##*:}"
  local want; want="$(docker image inspect -f '{{.Id}}' "$TOOLCHAIN_IMAGE")"
  if [ "$(docker inspect -f '{{.Image}}' "$name" 2>/dev/null)" != "$want" ]; then
    docker rm -f "$name" >/dev/null 2>&1 || true
    docker create --name "$name" "$TOOLCHAIN_IMAGE" true >/dev/null
  fi
}

if docker image inspect "$TOOLCHAIN_IMAGE" >/dev/null 2>&1 && [ "${1:-}" != "--force" ]; then
  keep_image
  ok "$TOOLCHAIN_IMAGE present (--force to rebuild)"
  exit 0
fi
mkdir -p "$ZX_ROOT/build"
log="$ZX_ROOT/build/toolchain-image.log"
# run_commit: the Dockerfile's steps in a plain container with an explicit resolver, committed (as
# cpc-dev and mtx-dev do): on the dev Mac the BuildKit sandbox sometimes can't resolve the Alpine
# mirrors ("DNS: transient error") while `docker run --dns` can.
run_commit() {
  local name="zx-dev-toolchain-build-$$"
  docker rm -f "$name" >/dev/null 2>&1 || true
  docker run --name "$name" --dns "${ZX_DNS:-1.1.1.1}" "$Z88DK_IMAGE" sh -c "
    apk add --no-cache git g++ make cmake libstdc++ python3 >/dev/null &&
    git clone -q --depth 1 --branch $SJASMPLUS_REF --recurse-submodules https://github.com/z00m128/sjasmplus.git /tmp/sjasmplus &&
    make -C /tmp/sjasmplus -j2 >/dev/null && install -m 755 /tmp/sjasmplus/sjasmplus /usr/local/bin/sjasmplus &&
    rm -rf /tmp/sjasmplus && apk del git g++ cmake >/dev/null" >>"$log" 2>&1 \
    || { docker rm -f "$name" >/dev/null 2>&1; return 1; }
  docker commit --change 'WORKDIR /work' --change "LABEL org.spectrum-dev.toolchain=${TOOLCHAIN_IMAGE##*:}" \
    "$name" "$TOOLCHAIN_IMAGE" >/dev/null
  docker rm "$name" >/dev/null
}
docker build -t "$TOOLCHAIN_IMAGE" \
  --build-arg Z88DK_IMAGE="$Z88DK_IMAGE" --build-arg SJASMPLUS_REF="$SJASMPLUS_REF" \
  "$ZX_ROOT/docker" >"$log" 2>&1 \
|| { warn "docker build failed (log: $log); trying a run + commit with --dns ${ZX_DNS:-1.1.1.1}"; run_commit; } \
|| { tail -30 "$log"; die "docker build failed (full log: $log)"; }
docker run --rm "$TOOLCHAIN_IMAGE" sh -c 'zcc 2>&1 | head -1; sjasmplus --version | head -1' | sed 's/^/    /'
keep_image
ok "built $TOOLCHAIN_IMAGE"
