"""Tests for compose_health.py, run against a fake `docker` binary."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "ansible" / "playbooks" / "files" / "compose_health.py"

FAKE_DOCKER = """#!/usr/bin/env python3
import json, os, sys
state_file = os.environ["FAKE_DOCKER_STATE"]
frames = json.load(open(state_file))
counter = state_file + ".n"
n = int(open(counter).read()) if os.path.exists(counter) else 0
frame = frames[min(n, len(frames) - 1)]
if sys.argv[1:3] == ["compose", "ps"]:
    print("\\n".join(c["Id"] for c in frame))
elif sys.argv[1] == "inspect":
    open(counter, "w").write(str(n + 1))
    print(json.dumps(frame))
"""


def container(name, status="running", health=None, restarts=0, exit_code=0, policy="unless-stopped"):
    state = {"Status": status, "ExitCode": exit_code}
    if health:
        state["Health"] = {"Status": health}
    return {"Id": name, "Name": "/" + name, "State": state, "RestartCount": restarts,
            "HostConfig": {"RestartPolicy": {"Name": policy}}}


class ComposeHealth(unittest.TestCase):
    def run_health(self, frames, timeout=3):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d, "docker")
            fake.write_text(FAKE_DOCKER)
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            state = Path(d, "state.json")
            state.write_text(json.dumps(frames))
            env = dict(os.environ, PATH=f"{d}:{os.environ['PATH']}", FAKE_DOCKER_STATE=str(state),
                       HEALTH_STABLE="0", HEALTH_POLL="0")
            p = subprocess.run([sys.executable, str(SCRIPT), d, str(timeout)],
                               capture_output=True, text=True, env=env)
        return p.returncode, p.stdout

    def test_healthy_and_no_healthcheck_containers_pass(self):
        rc, out = self.run_health([[container("web", health="healthy"), container("worker")]])
        self.assertEqual(rc, 0)
        self.assertIn("RESULT=OK", out)

    def test_one_shot_container_that_exited_zero_passes(self):
        rc, out = self.run_health([[container("web", health="healthy"),
                                    container("migrate", status="exited", exit_code=0, policy="no")]])
        self.assertEqual(rc, 0)

    def test_unhealthy_container_fails(self):
        rc, out = self.run_health([[container("web", health="unhealthy")]])
        self.assertEqual(rc, 1)
        self.assertIn("RESULT=FAIL", out)

    def test_exited_with_error_fails(self):
        rc, out = self.run_health([[container("web", status="exited", exit_code=1, policy="no")]])
        self.assertEqual(rc, 1)

    def test_growing_restart_count_is_a_crash_loop(self):
        rc, out = self.run_health([[container("web", restarts=0)], [container("web", restarts=2)]])
        self.assertEqual(rc, 1)
        # caught either while polling ("crash loop") or in the stability window
        self.assertRegex(out, r"(crash loop|unstable after start): web")
        self.assertIn("RESULT=FAIL", out)

    def test_starting_then_healthy_passes(self):
        rc, out = self.run_health([[container("web", health="starting")],
                                   [container("web", health="healthy")]])
        self.assertEqual(rc, 0)

    def test_still_starting_at_timeout_fails(self):
        rc, out = self.run_health([[container("web", health="starting")]], timeout=0)
        self.assertEqual(rc, 1)
        self.assertIn("timeout", out)

    def test_no_containers_fails(self):
        rc, out = self.run_health([[]])
        self.assertEqual(rc, 1)
        self.assertIn("no containers", out)


if __name__ == "__main__":
    unittest.main()
