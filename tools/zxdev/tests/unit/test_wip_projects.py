"""RETROKIT-36: the projects merged as work in progress must build, and drop their WIP markers.

A projects/<p>/WIP file makes ./zx selftest skip the project, so each test first requires the
marker gone, then (where z88dk + sjasmplus, or docker, are present) that the program links.
Without a toolchain the link half is reported as skipped, not passed.
"""
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TOOLS = ROOT / "third_party" / "ci-tools"  # scripts/ci-provision.sh


def toolchain_env():
    """Environment for bin/zx-make, or None if nothing here can build a C project."""
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(TOOLS / "bin"), str(TOOLS / "z88dk" / "bin"), env.get("PATH", "")])
    if (TOOLS / "z88dk" / "lib" / "config").is_dir():
        env["ZCCCFG"] = str(TOOLS / "z88dk" / "lib" / "config")
        env["Z88DK_PATH"] = str(TOOLS / "z88dk")
    if shutil.which("zcc", path=env["PATH"]) and shutil.which("sjasmplus", path=env["PATH"]):
        return env
    if shutil.which("docker") and subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
        return env
    return None


class WipProjectsBuild(unittest.TestCase):
    def check(self, name):
        project = ROOT / "projects" / name
        wip = project / "WIP"
        if wip.exists():
            self.fail(f"projects/{name} is still marked work in progress: {wip.read_text().strip()}")
        env = toolchain_env()
        if env is None:
            self.skipTest("no z88dk + sjasmplus or docker: the link was not checked")
        build = subprocess.run([str(ROOT / "bin" / "zx-make"), "-C", str(project)], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(build.returncode, 0, f"{name} does not build:\n{build.stdout[-3000:]}")
        self.assertTrue((project / "build" / f"{name}.nex").is_file(), f"no build/{name}.nex")

    def test_ace_pilot2_builds(self):
        self.check("ace_pilot2")

    def test_ridge_runner_builds(self):
        self.check("ridge_runner")


if __name__ == "__main__":
    unittest.main()
