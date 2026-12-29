#!/usr/bin/env python3
"""Unpack the pinned z88dk Docker image into a directory, without docker, root or a source build.

    fetch-z88dk.py <repo:tag@sha256:hex> <dest>

z88dk publishes no prebuilt Linux release, so CI takes the toolchain image's binaries straight from the Docker Hub
registry (stdlib only). They are musl-linked: the image's own musl loader and the few libraries they need come along,
and each ELF binary gets an sh wrapper in bin/. <dest>/.image records the image; if it matches, nothing is fetched.
Use with ZCCCFG=<dest>/lib/config and <dest>/bin on PATH.
"""
import hashlib
import json
import os
import platform
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

AUTH = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull"
REGISTRY = "https://registry-1.docker.io/v2/{repo}/{kind}/{digest}"
ACCEPT = ", ".join((
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
))
ARCHES = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}

# what is taken from the image: z88dk itself (libsrc: headers include from it), musl, m4 and their libraries
Z88DK = "opt/z88dk/"
KEEP = ("bin/", "lib/", "libsrc/", "include/", "src/m4/", "LICENSE")
LIBS = ("libgcc_s.so.1", "libgmp.so.10", "libstdc++.so.6", "libxml2.so.2", "libz.so.1", "liblzma.so.5")

# --argv0: zcc finds z88dk-ucpp, zsdcc etc. next to argv[0]
WRAPPER = """#!/bin/sh
d=$(dirname "$(readlink -f "$0")")/..
m=$(ls "$d"/musl/lib/ld-musl-*.so.1)
exec "$m" --argv0 "$d/bin/{name}" --library-path "$d/musl/lib:$d/musl/usr/lib" "$d/libexec/{name}" "$@"
"""


class FetchError(Exception):
    pass


def parse_ref(ref):
    m = re.fullmatch(r"([\w./-]+):([\w.-]+)@(sha256:[0-9a-f]{64})", ref)
    if not m:
        raise FetchError(f"image ref must be repo:tag@sha256:<hex>, got {ref!r}")
    return m.groups()


def arch(machine):
    if machine not in ARCHES:
        raise FetchError(f"no z88dk image for machine {machine!r}")
    return ARCHES[machine]


def verify_digest(hexdigest, digest):
    if f"sha256:{hexdigest}" != digest:
        raise FetchError(f"digest mismatch: expected {digest}, got sha256:{hexdigest}")


def request(url, headers=None):
    req = urllib.request.Request(url)
    for k, v in (headers or {}).items():
        # blobs redirect to a CDN, which must not get the registry token: unredirected headers stay behind
        (req.add_unredirected_header if k == "Authorization" else req.add_header)(k, v)
    return req


def open_url(url, headers=None):
    return urllib.request.urlopen(request(url, headers), timeout=120)


def retry(what, fn, attempts=3):
    for n in range(attempts):
        try:
            return fn()
        except (OSError, FetchError) as e:  # URLError and HTTPError are OSErrors
            if n + 1 == attempts:
                limited = isinstance(e, urllib.error.HTTPError) and e.code == 429
                why = "Docker Hub rate limit (HTTP 429)" if limited else str(e)
                raise FetchError(f"{what}: {why}") from e
            time.sleep(2 ** (n + 1))


def get_json(url, token, digest):
    def once():
        with open_url(url, {"Authorization": f"Bearer {token}", "Accept": ACCEPT}) as r:
            data = r.read()
        verify_digest(hashlib.sha256(data).hexdigest(), digest)
        return json.loads(data)

    return retry(f"manifest {digest[:19]}", once)


def download(url, token, digest, path):
    def once():
        h = hashlib.sha256()
        with open_url(url, {"Authorization": f"Bearer {token}"}) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 20):
                h.update(chunk)
                f.write(chunk)
        verify_digest(h.hexdigest(), digest)

    retry(f"blob {digest[:19]}", once)


def member_name(m):
    name = posixpath.normpath(m.name)
    if m.name.startswith("/") or ".." in m.name.split("/"):
        raise FetchError(f"unsafe path in image: {m.name}")
    return name


def write_member(tar, m, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    with tar.extractfile(m) as src, open(path, "wb") as f:
        shutil.copyfileobj(src, f)
    path.chmod((m.mode & 0o777) | 0o600)


def wrap(dest, name, binary):
    """move an ELF binary to libexec/<name> and put the wrapper at bin/<name>"""
    target = dest / "libexec" / name
    target.parent.mkdir(exist_ok=True)
    if binary != target:
        binary.replace(target)
    wrapper = dest / "bin" / name
    wrapper.write_text(WRAPPER.replace("{name}", name))
    wrapper.chmod(0o755)


def install_layers(layers, dest):
    """extract what is needed from the layer files (in image order) into dest and wrap the binaries"""
    dest = Path(dest)
    links = {}  # library symlinks: soname or intermediate name -> target name
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        libdir = Path(tmp)
        for layer in layers:
            with tarfile.open(layer, "r:gz") as tar:
                for m in tar:
                    name = member_name(m)
                    base = posixpath.basename(name)
                    if name.startswith(Z88DK):
                        rel = name[len(Z88DK):]
                        if not (rel + "/").startswith(KEEP):
                            continue
                        if base.startswith(".wh."):  # deleted by this layer
                            gone = dest / posixpath.dirname(rel) / base[4:]
                            shutil.rmtree(gone) if gone.is_dir() else gone.unlink(missing_ok=True)
                        elif m.isfile():
                            write_member(tar, m, dest / rel)
                        elif not m.isdir():
                            raise FetchError(f"unsafe link or device in image: {m.name}")
                    elif re.fullmatch(r"lib/ld-musl-[\w.-]+\.so\.1", name) and m.isfile():
                        write_member(tar, m, dest / "musl" / "lib" / base)
                    elif name == "usr/bin/m4" and m.isfile():
                        write_member(tar, m, dest / "libexec" / "m4")
                    elif posixpath.dirname(name) == "usr/lib" and base.startswith(LIBS):
                        if m.issym():
                            links[base] = posixpath.basename(m.linkname)
                        elif m.isfile():
                            links.pop(base, None)
                            write_member(tar, m, libdir / base)

        for soname in LIBS:
            name = soname
            for _ in range(8):
                name = links.get(name, name)
            if not (libdir / name).is_file():
                raise FetchError(f"{soname} not found in the image")
            out = dest / "musl" / "usr" / "lib" / soname
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(libdir / name, out)

    if not list(dest.glob("musl/lib/ld-musl-*.so.1")):
        raise FetchError("musl loader not found in the image")
    if not (dest / "libexec" / "m4").is_file():
        raise FetchError("m4 not found in the image")
    for f in sorted((dest / "bin").iterdir()):
        with open(f, "rb") as fh:
            elf = fh.read(4) == b"\x7fELF"
        if elf:
            wrap(dest, f.name, f)
    wrap(dest, "m4", dest / "libexec" / "m4")


def smoke_test(dest, tag):
    want = tag.removeprefix("sha-")
    env = dict(os.environ, ZCCCFG=str(dest / "lib" / "config"), PATH=f"{dest / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}")
    r = subprocess.run([str(dest / "bin" / "zcc")], env=env, capture_output=True, text=True, errors="replace", timeout=60)
    if want not in r.stdout + r.stderr:
        last = (r.stdout + r.stderr).strip().splitlines()[-1:]
        raise FetchError(f"unpacked zcc does not report {want}: {' '.join(last)}")


def fetch(ref, dest):
    repo, tag, digest = parse_ref(ref)
    dest = Path(dest).resolve()
    marker = dest / ".image"
    if marker.is_file() and marker.read_text().strip() == ref:
        print(f"{dest} already has {ref}")
        return
    cpu = arch(platform.machine())
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)

    def token_once():
        with open_url(AUTH.format(repo=repo)) as r:
            return json.load(r)["token"]

    token = retry("registry token", token_once)
    manifest = get_json(REGISTRY.format(repo=repo, kind="manifests", digest=digest), token, digest)
    if "manifests" in manifest:  # multi-arch index
        found = [m["digest"] for m in manifest["manifests"]
                 if m.get("platform", {}).get("os") == "linux" and m["platform"].get("architecture") == cpu]
        if not found:
            raise FetchError(f"{ref} has no linux/{cpu} image")
        manifest = get_json(REGISTRY.format(repo=repo, kind="manifests", digest=found[0]), token, found[0])
    try:
        with tempfile.TemporaryDirectory(dir=dest.parent) as blobs:
            layers = []
            for i, layer in enumerate(manifest["layers"]):
                path = Path(blobs) / f"{i}.tar.gz"
                print(f"layer {i + 1}/{len(manifest['layers'])}: {layer.get('size', 0) // 1000000} MB", flush=True)
                download(REGISTRY.format(repo=repo, kind="blobs", digest=layer["digest"]), token, layer["digest"], path)
                layers.append(path)
            tmp.mkdir()
            install_layers(layers, tmp)
        smoke_test(tmp, tag)
        (tmp / ".image").write_text(ref + "\n")
        shutil.rmtree(dest, ignore_errors=True)
        tmp.rename(dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"z88dk from {ref} in {dest}")


def main(argv):
    if len(argv) != 2:
        print("usage: fetch-z88dk.py <repo:tag@sha256:hex> <dest>", file=sys.stderr)
        return 2
    try:
        fetch(*argv)
    except (FetchError, OSError, tarfile.TarError, subprocess.SubprocessError, ValueError, KeyError) as e:
        print(f"fetch-z88dk: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
