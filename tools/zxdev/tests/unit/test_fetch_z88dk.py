"""scripts/fetch-z88dk.py: unpack the pinned z88dk image without docker. Offline: synthetic tar.gz layers."""
import hashlib
import importlib.util
import io
import os
import subprocess
import tarfile
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location("fetch_z88dk", ROOT / "scripts" / "fetch-z88dk.py")
fz = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fz)

ELF = b"\x7fELF\x02\x01\x01"
LIBS = ["libgcc_s.so.1", "libgmp.so.10", "libstdc++.so.6", "libxml2.so.2", "libz.so.1", "liblzma.so.5"]


def layer(path, files=(), links=()):
    with tarfile.open(path, "w:gz") as t:
        for name, data, mode in files:
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode = len(data), mode
            t.addfile(ti, io.BytesIO(data))
        for name, target in links:
            ti = tarfile.TarInfo(name)
            ti.type, ti.linkname = tarfile.SYMTYPE, target
            t.addfile(ti)
    return path


def image_layers(tmp_path):
    base = layer(
        tmp_path / "base.tar.gz",
        files=[("lib/ld-musl-x.so.1", b'#!/bin/sh\nprintf "%s\\n" "$@"\n', 0o755), ("etc/passwd", b"x", 0o644),
               ("usr/lib/libgcc_s.so.1", b"gcc_s", 0o644)]
        + [(f"usr/lib/{n}.9", n.encode(), 0o755) for n in LIBS[1:]],
        links=[(f"usr/lib/{n}", f"{n}.9") for n in LIBS[1:]] + [("bin/sh", "/bin/busybox")],
    )
    top = layer(
        tmp_path / "top.tar.gz",
        files=[("opt/z88dk/bin/zcc", ELF + b"zcc", 0o755), ("opt/z88dk/bin/z88dk-perl", b"#!/usr/bin/env perl\n", 0o755),
               ("opt/z88dk/lib/config/zx.cfg", b"cfg", 0o644), ("opt/z88dk/libsrc/a.h", b"h", 0o644),
               ("opt/z88dk/include/stdio.h", b"h", 0o644), ("opt/z88dk/src/m4/z88dk.m4", b"m4", 0o644),
               ("opt/z88dk/LICENSE", b"l", 0o644), ("opt/z88dk/src/other/x.c", b"no", 0o644),
               ("usr/bin/m4", ELF + b"m4", 0o755), ("usr/bin/gcc", ELF, 0o755)],
    )
    return [base, top]


def test_install_layout_and_wrappers(tmp_path):
    dest = tmp_path / "z88dk"
    fz.install_layers(image_layers(tmp_path), dest)
    for name in ("zcc", "m4"):
        assert (dest / "libexec" / name).read_bytes() == ELF + name.encode()
        assert (dest / "bin" / name).read_text().startswith("#!/bin/sh\n")
        assert os.access(dest / "bin" / name, os.X_OK)
    assert (dest / "bin" / "z88dk-perl").read_text() == "#!/usr/bin/env perl\n"
    assert not (dest / "libexec" / "z88dk-perl").exists()
    for n in LIBS:
        p = dest / "musl" / "usr" / "lib" / n
        assert p.is_file() and not p.is_symlink(), n
    assert (dest / "musl" / "usr" / "lib" / "libgmp.so.10").read_bytes() == b"libgmp.so.10"
    for rel in ("lib/config/zx.cfg", "libsrc/a.h", "include/stdio.h", "src/m4/z88dk.m4", "LICENSE"):
        assert (dest / rel).is_file(), rel
    assert not (dest / "src" / "other").exists()
    assert not (dest / "bin" / "gcc").exists()
    assert not (dest / "etc").exists() and not (dest / "musl" / "etc").exists()

    out = subprocess.run([str(dest / "bin" / "zcc"), "a b", "-v"], capture_output=True, text=True, check=True).stdout
    args = out.splitlines()
    d = f"{dest}/bin/.."
    assert args == ["--argv0", f"{d}/bin/zcc", "--library-path", f"{d}/musl/lib:{d}/musl/usr/lib",
                    f"{d}/libexec/zcc", "a b", "-v"]


def test_missing_library_is_an_error(tmp_path):
    with pytest.raises(fz.FetchError, match="libgcc_s"):
        fz.install_layers(image_layers(tmp_path)[1:] + [layer(
            tmp_path / "ld.tar.gz", files=[("lib/ld-musl-x.so.1", b"ld", 0o755)])], tmp_path / "z88dk")


@pytest.mark.parametrize("bad", ["dotdot", "absolute", "symlink"])
def test_rejects_unsafe_members(tmp_path, bad):
    work = tmp_path / "work"
    work.mkdir()
    if bad == "symlink":
        evil = layer(tmp_path / "evil.tar.gz", links=[("opt/z88dk/lib/out", str(tmp_path))])
    else:
        name = "opt/z88dk/lib/../../../../escaped" if bad == "dotdot" else str(tmp_path / "escaped")
        evil = layer(tmp_path / "evil.tar.gz", files=[(name, b"x", 0o644)])
    with pytest.raises(fz.FetchError, match="unsafe"):
        fz.install_layers(image_layers(tmp_path) + [evil], work / "z88dk")
    assert not (tmp_path / "escaped").exists()


def test_rejects_digest_mismatch(tmp_path, monkeypatch):
    good = "sha256:" + hashlib.sha256(b"good").hexdigest()
    with pytest.raises(fz.FetchError, match="digest"):
        fz.verify_digest(hashlib.sha256(b"bad").hexdigest(), good)
    monkeypatch.setattr(fz, "open_url", lambda url, headers=None: io.BytesIO(b'{"token": "t"}' if "token" in url else b"bad"))
    monkeypatch.setattr(fz.time, "sleep", lambda s: None)
    dest = tmp_path / "out" / "z88dk"
    with pytest.raises(fz.FetchError, match="digest"):
        fz.fetch(f"z88dk/z88dk:sha-a12bc07@{good}", dest)
    with pytest.raises(fz.FetchError, match="digest"):
        fz.download("u", "t", good, tmp_path / "blob")
    assert not dest.exists() and not list(dest.parent.iterdir())


def test_platform_and_ref():
    assert fz.arch("x86_64") == "amd64"
    assert fz.arch("aarch64") == fz.arch("arm64") == "arm64"
    with pytest.raises(fz.FetchError):
        fz.arch("riscv64")
    line = next(ln for ln in (ROOT / "scripts" / "lib.sh").read_text().splitlines() if ln.startswith("Z88DK_IMAGE="))
    repo, tag, digest = fz.parse_ref(line.split("=", 1)[1].strip('"'))
    assert repo == "z88dk/z88dk" and tag.startswith("sha-") and digest.startswith("sha256:")
    with pytest.raises(fz.FetchError):
        fz.parse_ref("z88dk/z88dk:latest")


def test_marker_skips_network(tmp_path, monkeypatch):
    ref = "z88dk/z88dk:sha-abc@sha256:" + "0" * 64
    (tmp_path / ".image").write_text(ref + "\n")

    def no_network(*a, **k):
        raise AssertionError("network used")

    monkeypatch.setattr(fz, "open_url", no_network)
    assert fz.main([ref, str(tmp_path)]) == 0


def test_token_is_not_forwarded_on_redirect():
    req = fz.request("https://registry.example/blob", {"Authorization": "Bearer placeholder", "Accept": "x"})
    assert req.has_header("Authorization")
    new = urllib.request.HTTPRedirectHandler().redirect_request(req, None, 307, "", {}, "https://cdn.example/blob")
    assert not new.has_header("Authorization")
