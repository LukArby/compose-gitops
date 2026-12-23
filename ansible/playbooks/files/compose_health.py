#!/usr/bin/env python3
"""compose_health.py <compose-directory> <timeout-seconds>

Checks that the containers of a Compose project are healthy after a deploy.
Exits 0 and prints RESULT=OK if, within the timeout, every container is:
  - running and healthy, or running without a healthcheck;
  - or exited with code 0 and restart policy "no" (one-shot containers, e.g. migrations);
and stays that way for a stability interval (no restarts in the meantime).
Exits 1 and prints RESULT=FAIL if a container is unhealthy, restarting or dead, if the
restart counter grows (crash loop), or if it is still "starting" at the timeout.
Standard library only: runs with the python3 of the host.
"""
import json
import os
import subprocess
import sys
import time

STABLE = int(os.environ.get("HEALTH_STABLE", 15))   # seconds of stability after everything is ok
POLL = int(os.environ.get("HEALTH_POLL", 5))


def state(d):
    ps = subprocess.run(["docker", "compose", "ps", "-aq"], cwd=d, capture_output=True, text=True)
    ids = ps.stdout.split()
    if not ids:
        return []
    ins = subprocess.run(["docker", "inspect", *ids], capture_output=True, text=True)
    out = []
    for c in json.loads(ins.stdout or "[]"):
        st = c.get("State", {})
        health = (st.get("Health") or {}).get("Status", "none")
        policy = ((c.get("HostConfig") or {}).get("RestartPolicy") or {}).get("Name") or "no"
        status = st.get("Status", "?")
        if status == "running" and health in ("healthy", "none"):
            verdict = "ok"
        elif status == "running" and health == "starting":
            verdict = "wait"
        elif status == "exited" and st.get("ExitCode") == 0 and policy == "no":
            verdict = "ok"
        elif status in ("created",):
            verdict = "wait"
        else:
            verdict = "fail"    # restarting, exited with an error, dead, unhealthy
        out.append({"name": c.get("Name", "?").lstrip("/"), "status": status, "health": health,
                    "restarts": c.get("RestartCount", 0), "verdict": verdict})
    return out


def show(s):
    for c in s:
        print(f"  {c['name']}: {c['status']}/{c['health']} restarts={c['restarts']} -> {c['verdict']}")


def main():
    d, timeout = sys.argv[1], int(sys.argv[2])
    deadline = time.time() + timeout
    base = None
    while True:
        s = state(d)
        if not s:
            print("no containers in the project")
            print("RESULT=FAIL")
            return 1
        if base is None:
            base = {c["name"]: c["restarts"] for c in s}
        loop = [c["name"] for c in s if c["restarts"] > base.get(c["name"], c["restarts"])]
        if loop or any(c["verdict"] == "fail" for c in s):
            show(s)
            if loop:
                print("  crash loop: " + ", ".join(loop))
            print("RESULT=FAIL")
            return 1
        if all(c["verdict"] == "ok" for c in s):
            time.sleep(STABLE)
            s2 = state(d)
            loop2 = [c["name"] for c in s2 if c["restarts"] > base.get(c["name"], c["restarts"])]
            if s2 and not loop2 and all(c["verdict"] == "ok" for c in s2):
                show(s2)
                print("RESULT=OK")
                return 0
            show(s2)
            print("  unstable after start" + (": " + ", ".join(loop2) if loop2 else ""))
            print("RESULT=FAIL")
            return 1
        if time.time() > deadline:
            show(s)
            print(f"  timeout after {timeout}s: containers still starting")
            print("RESULT=FAIL")
            return 1
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
