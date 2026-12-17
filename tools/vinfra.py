#!/usr/bin/env python3
"""Verification infrastructure for the PE-2 implementation stages (docs/131; authorized by docs/131 section 1, item 3 of the owner's Gate C decision).

  snapshot()        the read-only source snapshot (a git worktree of a tag): revision, cleanliness
  manifest()        automatic source and configuration manifest of one run: sha256 of every source file, snapshot and repository revisions, tool
                    versions, parameters, the exact command; its key identifies the run
  Ledger            automatic run ledger with budgets: a line BEFORE every run (planned), a line after (result). A planned line without a result is an
                    INCOMPLETE run and stays in the ledger. A run that would exceed a budget is refused BEFORE it starts. A TIMEOUT is a result and
                    its key is never run again.
  formal_check()    one formal check with: expected against ELABORATED property counts; formal-block activation (properties exist only when the
                    block is compiled in); assumption provenance (every elaborated assumption is declared with its source); non-vacuity (cover mode:
                    every cover reached; canary mode: a deliberately false assertion must FAIL under the same assumptions)
  report helpers    acceptance tables from the ledger

Tools: yosys, yosys-smtbmc, z3 (formal); whatever the stage's own runner uses for simulation. Nothing here runs a design by itself.
"""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT]
from formal import solver as SOLVER  # noqa: E402  (a timeout ends that job's own process group only)
SNAP = os.path.join(ROOT, "build", "pin_pe1_5")
TAG = "pe1_5-conditional-closure"


class InfraError(Exception):
    pass


def sh(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True).stdout.strip()


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def tool_versions():
    v = lambda c: (sh(c).splitlines() or ["absent"])[0]
    return dict(verilator=v(["verilator", "--version"]), yosys=v(["yosys", "-V"]), z3=v(["z3", "--version"]), python=sys.version.split()[0])


def snapshot(require_clean=True):
    rev, tag = sh(["git", "rev-parse", "HEAD"], SNAP), sh(["git", "rev-parse", TAG + "^{commit}"])
    clean = sh(["git", "status", "--short"], SNAP) == ""
    if rev != tag or (require_clean and not clean):
        raise InfraError(f"snapshot not at {TAG} or not clean: {rev[:8]} against {tag[:8]}, clean {clean}")
    return dict(tag=TAG, revision=rev, clean=clean, path=os.path.relpath(SNAP, ROOT))


def repository(paths=None):
    """revision of the main repository and whether the given paths (default: everything tracked) differ from it"""
    dirty = sh(["git", "status", "--short", "--"] + list(paths or ["."]))
    return dict(revision=sh(["git", "rev-parse", "HEAD"]), dirty=[l for l in dirty.splitlines() if l])


def manifest(stage, name, sources, config, command, out=None):
    files = {os.path.relpath(p, ROOT): sha(p) for p in sorted(sources)}
    m = dict(stage=stage, name=name, sources=files, config=config, command=command if isinstance(command, str) else " ".join(command), snapshot=snapshot(), tools=tool_versions(),
             repository=repository([p for p in files if not p.startswith("build/")]))
    m["key"] = hashlib.sha256(json.dumps([files, config, m["command"]], sort_keys=True).encode()).hexdigest()[:16]
    d = out or os.path.join(ROOT, "results", stage, "manifests"); os.makedirs(d, exist_ok=True)
    json.dump(m, open(os.path.join(d, name + ".json"), "w"), indent=1, sort_keys=True)
    return m


class Ledger:
    """budgets: {kind: limit}. Units are the caller's (simulation: runs; formal: solver seconds). `reserve` is what a run may cost at most."""

    def __init__(self, stage, budgets, path=None):
        self.stage, self.budgets = stage, dict(budgets)
        self.path = path or os.path.join(ROOT, "results", stage, "ledger.jsonl"); os.makedirs(os.path.dirname(self.path), exist_ok=True)

    def lines(self):
        return [json.loads(l) for l in open(self.path)] if os.path.exists(self.path) else []

    def used(self, kind):
        """results at their cost; a planned run without a result (INCOMPLETE) at its full reserve"""
        L = self.lines(); res = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}             # a result belongs to the planned line with its id AND key
        return sum((res[(e["id"], e["key"])]["cost"] if (e["id"], e["key"]) in res else e["reserve"]) for e in L if e["event"] == "planned" and e["kind"] == kind)

    def incomplete(self):
        L = self.lines(); done = {(e["id"], e["key"]) for e in L if e["event"] == "result"}
        return [e for e in L if e["event"] == "planned" and (e["id"], e["key"]) not in done]

    def plan(self, kind, key, reserve, info):
        L = self.lines()
        if any(e["event"] == "result" and e["key"] == key and e["outcome"] == "TIMEOUT" for e in L):
            raise InfraError(f"{key}: a timed-out run is never run again")
        if self.used(kind) + reserve > self.budgets[kind]:
            raise InfraError(f"budget {kind}: used {self.used(kind)} + reserve {reserve} > {self.budgets[kind]}: STOP before exceeding")
        import fcntl
        with open(self.path, "a+") as f:                    # two runners may write one ledger: the identifier is taken under a file lock
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0); n = sum(1 for _ in f)
            e = dict(event="planned", id=n, kind=kind, key=key, reserve=reserve, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **info)
            f.write(json.dumps(e, sort_keys=True) + "\n"); f.flush()
            fcntl.flock(f, fcntl.LOCK_UN)
        return e["id"]

    def result(self, id, key, outcome, cost, data):
        open(self.path, "a").write(json.dumps(dict(event="result", id=id, key=key, outcome=outcome, cost=cost, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **data), sort_keys=True) + "\n")


# ---------------------------------------------------------------- formal
def elaborate(spec, work):
    """Yosys: read, elaborate, lower the formal cells, list them, write the SMT2 model. -> dict(asserts, assumes, covers: [names]), path of the model"""
    os.makedirs(work, exist_ok=True)
    defs = " ".join("-D" + d for d in spec.get("defines", []))
    par = "".join(f"chparam -set {k} {v} {spec['top']}\n" for k, v in spec.get("params", {}).items())
    lst = {k: os.path.join(work, k + ".txt") for k in ("assert", "assume", "cover")}
    ys = "".join(f"read_verilog -formal -sv {defs} {p}\n" for p in spec["sources"]) + par + f"prep -top {spec['top']}\n" + "".join(c + "\n" for c in spec.get("post_prep", [])) + "async2sync\nchformal -lower\ndffunmap\n" + \
        "".join(f"tee -q -o {p} select -list t:${k}\n" for k, p in lst.items()) + f"write_smt2 -wires {os.path.join(work, 'model.smt2')}\n"
    open(os.path.join(work, "run.ys"), "w").write(ys)
    r = subprocess.run(["yosys", "-q", "-s", os.path.join(work, "run.ys")], capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise InfraError("yosys failed: " + (r.stdout + r.stderr)[-1500:])
    names = lambda p: sorted(l.strip().split("/")[-1] for l in open(p) if l.strip()) if os.path.exists(p) else []
    return dict(asserts=names(lst["assert"]), assumes=names(lst["assume"]), covers=names(lst["cover"])), os.path.join(work, "model.smt2")


def audit(spec, el):
    """expected against elaborated property counts; activation; assumption provenance. -> list of findings (empty: passed)"""
    f = []
    exp = spec["expect"]
    for k in ("asserts", "assumes", "covers"):
        if len(el[k]) != exp[k]:
            f.append(f"PROPERTY COUNT: {k} expected {exp[k]}, elaborated {len(el[k])}")
    if exp["asserts"] + exp["covers"] > 0 and len(el["asserts"]) + len(el["covers"]) == 0:
        f.append("FORMAL BLOCK INACTIVE: no property was elaborated (is the formal block compiled in?)")
    prov = spec.get("provenance", {})
    for a in el["assumes"]:
        if not any(a == n or a.startswith(n) for n in prov):
            f.append(f"ASSUMPTION WITHOUT PROVENANCE: {a}")
    for n in prov:
        if not any(a == n or a.startswith(n) for a in el["assumes"]):
            f.append(f"DECLARED ASSUMPTION NOT ELABORATED: {n}")
    return f


def smtbmc(model, mode, depth, timeout):
    """mode: bmc | induction | cover. -> (status PASS | FAIL | TIMEOUT | ERROR, seconds, detail)"""
    cmd = ["yosys-smtbmc", "-s", "z3", "-t", str(depth)] + (["-i"] if mode == "induction" else ["-c"] if mode == "cover" else []) + [model]
    t0 = time.time()
    try:
        r = SOLVER.run(cmd, timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", round(time.time() - t0, 1), dict(command=" ".join(cmd))
    out = r.stdout; sec = round(time.time() - t0, 1)
    open(os.path.join(os.path.dirname(model), f"smtbmc_{mode}.log"), "w").write(out)            # the solver's own output is kept beside the model
    steps = {n: int(st_) for st_, n in re.findall(r"Reached cover statement in step (\d+) at \S+: (\S+)", out)}
    reached = sorted(set(re.findall(r"Reached cover statement (?:in step \d+ )?at \S+: (\S+)", out))); unreached = sorted(set(re.findall(r"Unreached cover statement at \S+: (\S+)", out)))
    failed = sorted(set(re.findall(r"Assert failed in \S+: (\S+)", out)))
    st = "PASS" if "Status: passed" in out or "Status: PASSED" in out else "FAIL" if "Status: failed" in out or "Status: FAILED" in out else "ERROR"
    return st, sec, dict(command=" ".join(cmd), covers_reached=reached, covers_unreached=unreached, asserts_failed=failed, cover_steps=steps, tail=out[-400:] if st == "ERROR" else "")


def formal_check(ledger, spec, kind="formal"):
    """One check, ledgered. spec: name, top, sources, defines, params, mode, depth, timeout, expect {asserts, assumes, covers}, provenance {name: source},
    want: PASS (bmc / induction: the properties hold; cover: every cover reached) or FAIL (canary: the false assertion must be found)."""
    stage = ledger.stage
    work = os.path.join(ROOT, "build", stage, "formal", spec["name"])
    cfg = {k: spec[k] for k in ("top", "defines", "params", "mode", "depth", "timeout", "expect", "want", "post_prep") if k in spec}
    m = manifest(stage, "formal__" + spec["name"], [os.path.join(ROOT, s) if not os.path.isabs(s) else s for s in spec["sources"]], cfg, f"vinfra.formal_check {spec['name']}")
    rid = ledger.plan(kind, m["key"], spec["timeout"], dict(name=spec["name"], manifest=m["name"], mode=spec["mode"], depth=spec["depth"]))
    try:
        el, model = elaborate(spec, work)
        findings = audit(spec, el)
        if findings:
            ledger.result(rid, m["key"], "AUDIT FAILED", 0, dict(name=spec["name"], findings=findings, elaborated={k: len(v) for k, v in el.items()}))
            return dict(name=spec["name"], outcome="AUDIT FAILED", findings=findings)
        st, sec, d = smtbmc(model, spec["mode"], spec["depth"], spec["timeout"])
    except InfraError as e:
        ledger.result(rid, m["key"], "ERROR", 0, dict(name=spec["name"], error=str(e)[-600:]))
        return dict(name=spec["name"], outcome="ERROR", error=str(e))
    want = spec.get("want", "PASS")
    if st in ("TIMEOUT", "ERROR"):
        outcome = st
    elif spec["mode"] == "cover":
        outcome = "ESTABLISHED" if (st == "PASS" and not d["covers_unreached"] and len(d["covers_reached"]) == spec["expect"]["covers"]) else "VACUITY: COVER NOT REACHED"
    elif want == "FAIL":
        outcome = "CANARY FOUND (non-vacuous)" if st == "FAIL" else "VACUITY: CANARY NOT FOUND"
    else:
        outcome = "ESTABLISHED" if st == "PASS" else "NOT ESTABLISHED"
    ledger.result(rid, m["key"], outcome, sec, dict(name=spec["name"], solver_status=st, elaborated={k: len(v) for k, v in el.items()}, assumptions=el["assumes"], **d))
    return dict(name=spec["name"], outcome=outcome, seconds=sec, solver_status=st, elaborated=el, **d)
