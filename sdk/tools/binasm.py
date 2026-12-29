#!/usr/bin/env python3
"""Assemble a .asm that includes data with BINARY, in little memory: `binasm.py SRC OBJ -- zcc FLAGS... -c`.

The pinned z88dk-z80asm takes about 10 KB of memory (and 150 us) per byte of BINARY: 1 MB of pictures
needs over 8 GB. So it is given `DEFS size` in place of each BINARY, twice with different fill bytes:
the bytes that differ between the two objects are where the data goes. The object is the one z80asm
would have written. A file without BINARY, or one this can't do safely, is assembled as it is.
"""

import os
import re
import subprocess
import sys
import tempfile

BINARY = re.compile(r'^(\s*)BINARY\s+"([^"]+)"\s*(;.*)?$', re.IGNORECASE)
SECTION = re.compile(r"^\s*SECTION\s+(\w+)", re.IGNORECASE)


def find(name, dirs):
    """The file z80asm would read for BINARY "name", or None."""
    for d in dirs:
        path = os.path.join(d, name)
        if os.path.isfile(path):
            return path
    return None


def parse(src, include_dirs):
    """(lines, {line number: data}), or None when the plain assembler must do it."""
    with open(src, encoding="latin-1") as f:
        lines = f.read().split("\n")
    data, sections = {}, []
    for i, line in enumerate(lines):
        section = SECTION.match(line)
        if section:
            # a reopened section would put the data out of source order in the object
            if section.group(1) in sections:
                return None
            sections.append(section.group(1))
        binary = BINARY.match(line)
        if binary:
            path = find(binary.group(2), ["."] + include_dirs + [os.path.dirname(src) or "."])
            if path is None:
                return None
            with open(path, "rb") as f:
                data[i] = f.read()
    return (lines, data) if data else None


def assemble(command, src, lines, data, fill):
    """The object of `src` with every BINARY replaced by `fill` bytes. The object records the source's
    path as given, so the stub has the same relative path, in a directory of its own."""
    command = ["-I" + os.path.abspath(a[2:]) if a.startswith("-I") and len(a) > 2 else a for a in command]
    with tempfile.TemporaryDirectory() as tmp:
        stub, obj = os.path.join(tmp, src), os.path.join(tmp, "stub.o")
        os.makedirs(os.path.dirname(stub), exist_ok=True)
        with open(stub, "w", encoding="latin-1") as f:
            f.write("\n".join("DEFS %d, %d" % (len(data[i]), fill) if i in data else line
                              for i, line in enumerate(lines)))
        rc = subprocess.call(command + ["-I" + os.getcwd(), src, "-o", obj], cwd=tmp)
        if rc != 0:
            sys.exit(rc)
        with open(obj, "rb") as f:
            return f.read()


def main(argv):
    if len(argv) < 4 or argv[2] != "--":
        sys.exit("usage: binasm.py SRC OBJ -- ASSEMBLER...")
    src, out, command = argv[0], argv[1], argv[3:]
    parsed = parse(src, [a[2:] for a in command if a.startswith("-I") and len(a) > 2])
    # the stub needs a path of its own that reads the same: relative, below the current directory
    if parsed is None or os.path.isabs(src) or os.path.normpath(src).startswith(".."):
        return subprocess.call(command + [src, "-o", out])
    lines, data = parsed
    low = assemble(command, src, lines, data, 0)
    high = assemble(command, src, lines, data, 255)
    blob = b"".join(data[i] for i in sorted(data))
    where = [i for i, (a, b) in enumerate(zip(low, high)) if a != b]
    if len(low) != len(high) or len(where) != len(blob):
        sys.exit("binasm.py: %s: cannot place its %d bytes of data (%d found)" % (src, len(blob), len(where)))
    obj = bytearray(low)
    for position, byte in zip(where, blob):
        obj[position] = byte
    with open(out, "wb") as f:
        f.write(obj)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
