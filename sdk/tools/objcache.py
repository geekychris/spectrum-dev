#!/usr/bin/env python3
"""Share the SDK's compiled objects between projects: `objcache.py zcc FLAGS... -c SRC -o OBJ`.

Every project compiles all of sdk/src, mostly to the same objects. The key is the command, the
toolchain and the preprocessed source (so every header the unit sees, wherever -I found it). Used only
when ZX_OBJ_CACHE names a directory (sdk/project.mk; pr-check empties it at the start of each run).
Only for C files without #pragma: a compile's side effects are not replayed.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

LINE = re.compile(rb'^(#(?:line)? \d+ ")(.*)(")', re.MULTILINE)


def key(command, out, tmp):
    """The cache key of `command`, or None when preprocessing fails (the compile then says why)."""
    i = os.path.join(tmp, "unit.i")
    preprocess = ["-E" if a == "-c" else i if a == out else a for a in command]
    if subprocess.call(preprocess) != 0:
        return None
    with open(i, "rb") as f:
        # z88dk's headers are found through each project's ../../: the same file under different names
        text = LINE.sub(lambda m: m[1] + os.path.normpath(m[2]) + m[3], f.read())
    h = hashlib.sha256()
    for part in [os.environ.get("ZX_TOOLCHAIN_ID", "")] + [a for a in command if a != out]:
        h.update(part.encode() + b"\0")
    h.update(text)
    return h.hexdigest()


def main(command):
    cache = os.environ.get("ZX_OBJ_CACHE")
    if not cache or "-c" not in command or "-o" not in command[:-1]:
        return subprocess.call(command)
    out = command[command.index("-o") + 1]
    with tempfile.TemporaryDirectory() as tmp:
        k = key(command, out, tmp)
    if k is None:
        return subprocess.call(command)
    cached = os.path.join(cache, k + ".o")
    if os.path.isfile(cached):
        shutil.copyfile(cached, out)
        return 0
    rc = subprocess.call(command)
    if rc == 0:
        os.makedirs(cache, exist_ok=True)
        fd, partial = tempfile.mkstemp(dir=cache)
        os.close(fd)
        shutil.copyfile(out, partial)
        os.replace(partial, cached)   # builds run side by side: never a half-written object
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
