#!/usr/bin/env python3
"""The established PE-1.5 Docker regression (docs/95 section 10) on an immutable snapshot of the tag; record: results/pe1_5_docker/ (docs/138).

    python3 tools/pe1_5_docker.py snapshot          # clone of the repository at the tag, build/docker_pe1_5/snap (no run)
    python3 tools/pe1_5_docker.py run established   # invocation 1: the commands exactly as established
    python3 tools/pe1_5_docker.py run retry         # the ONE retry, only after a documented infrastructure failure: the same commands, image with git

Budget: 2 invocations (one, and at most one retry). Nothing here is charged to a PE-2 stage."""
import hashlib, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V  # noqa: E402
TAG, REV = "pe1_5-conditional-closure", "be36f63"
SNAP = os.path.join(ROOT, "build", "docker_pe1_5", "snap")
RES = os.path.join(ROOT, "results", "pe1_5_docker")
ENV = {"established": dict(image="aix-pe-verilator-5.020", dockerfile="tools/docker/verilator-5.020.Dockerfile"),
       "retry": dict(image="aix-pe-verilator-5.020-git", dockerfile="tools/docker/verilator-5.020-git.Dockerfile")}
STEPS = [("lint_unit", ["make", "lint", "unit"]), ("pe1_5d_reports", ["make", "pe1_5d-reports"])]
sh = lambda cmd, cwd=ROOT: subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def snap_state():
    return dict(revision=sh(["git", "rev-parse", "HEAD"], SNAP).stdout.strip(), tree=sh(["git", "rev-parse", "HEAD^{tree}"], SNAP).stdout.strip(),
                dirty=sh(["git", "status", "--porcelain"], SNAP).stdout.splitlines(), tag=sh(["git", "rev-parse", TAG + "^{commit}"], SNAP).stdout.strip())


def snapshot():
    if not os.path.exists(SNAP):
        os.makedirs(os.path.dirname(SNAP), exist_ok=True)
        assert sh(["git", "clone", "-q", "--no-hardlinks", ROOT, SNAP]).returncode == 0
        assert sh(["git", "checkout", "-q", "--detach", TAG], SNAP).returncode == 0
    s = snap_state()
    assert s["revision"].startswith(REV) and s["tag"] == s["revision"] and not s["dirty"], s
    return s


def run(which):
    env = ENV[which]; led = V.Ledger("pe1_5_docker", dict(invocation=2)); L = led.lines()
    if which == "retry":
        assert any(e["event"] == "result" and e.get("env") == "established" and e["outcome"] != "PASS" for e in L), "a retry needs a failed first invocation"
    assert not any(e["event"] == "planned" and e.get("env") == which for e in L), f"{which}: already invoked; not run again"
    before = snapshot(); logs = os.path.join(RES, "logs"); os.makedirs(logs, exist_ok=True)
    cmds = [["docker", "build", "-t", env["image"], "-f", env["dockerfile"], "tools/docker"]] + [["docker", "run", "--rm", "-v", f"{SNAP}:/w", "-w", "/w", env["image"]] + c for _, c in STEPS]
    key = hashlib.sha256(json.dumps([which, before["revision"], cmds]).encode()).hexdigest()[:16]
    id = led.plan("invocation", key, 1, dict(name=f"docker_regression__{which}", env=which, commands=[" ".join(c).replace(SNAP, "$SNAPSHOT") for c in cmds], snapshot=before,
                                              docker=sh(["docker", "version", "--format", "{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"]).stdout.strip()))
    steps = []; t0 = time.time()
    for (name, _), c in zip([("build", None)] + STEPS, cmds):
        t = time.time(); r = sh(c); out = r.stdout + ("\n--- stderr ---\n" + r.stderr if r.stderr.strip() else "")
        open(os.path.join(logs, f"{which}__{name}.log"), "w").write(out)
        steps.append(dict(step=name, returncode=r.returncode, seconds=round(time.time() - t, 1), log=f"results/pe1_5_docker/logs/{which}__{name}.log", sha256=hashlib.sha256(out.encode()).hexdigest()[:16], tail=out.strip().splitlines()[-3:]))
        if name == "build" and r.returncode:
            break
    after = snap_state(); image = sh(["docker", "image", "inspect", env["image"], "--format", "{{.Id}}"]).stdout.strip()
    inside = sh(["docker", "run", "--rm", env["image"], "sh", "-c", "verilator --version; python3 --version; (git --version || echo 'git: not installed'); uname -m"]).stdout.strip().splitlines()
    ok = len(steps) == 3 and all(s["returncode"] == 0 for s in steps)
    led.result(id, key, "PASS" if ok else "FAIL", 1, dict(name=f"docker_regression__{which}", env=which, steps=steps, image=image, inside=inside, snapshot_after=after,
                                                         snapshot_unchanged=after["revision"] == before["revision"] and not after["dirty"], seconds=round(time.time() - t0, 1)))
    print(which, "PASS" if ok else "FAIL", [(s["step"], s["returncode"], s["seconds"]) for s in steps], "snapshot dirty:", after["dirty"][:5])


if __name__ == "__main__":
    if sys.argv[1] == "snapshot":
        print(json.dumps(snapshot(), indent=1))
    elif sys.argv[1] == "run":
        run(sys.argv[2])
