#!/usr/bin/env python3
"""PE-2 Stage 4.4 compositional verification packages (owner's decision docs/290; preregistration docs/291): the new models, their preflight audit and their execution.

    python3 tools/pe2_s44_formal.py plan                 -> results/pe2_s4/plan_formal_s44.json (builds and runs nothing)
    python3 tools/pe2_s44_formal.py build <MODEL>        builds one model and prints its audit (no solver)
    python3 tools/pe2_s44_formal.py run <ALLOC> [PREFIX] the Stage 4.4 checks of ONE allocation, each ONCE, through tools/pe2_exec.py policy 2

It reuses the Stage 4.2 runner (tools/pe2_s42_formal.py) for execution, the ledger and the audit, and adds the Stage 4.4 packages. Each package is one module
tools/pe2_s44_<pkg>.py providing:
    ALLOC  the existing allocation it is charged to;  CAP  its Stage 4.4 ceiling (docs/290 section 2)
    plan(j, lc, est)  adds its checks through j(name, alloc, model, mode, depth, limit, needs, **kw)
    BUILDERS = {model prefix: build function(ident) -> the audit dict of tools/pe2_s42_formal.py}
    NEG_OK / NEG_MUST  the negative-control rule for its model kinds;  GROUPS  single-engine property groups (build_g44);  SRC  its source files
No transfer between allocations, no retry: a reformulation is a NEW name committed before it is started."""
import json, os, re, shutil, subprocess, sys, time, importlib
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
V, CP, X, F, S4 = T.V, T.CP, T.X, T.F, T.S4
_PLAN42 = T.plan42                                                   # the Stage 4.2 plan, captured before run44 patches T.plan42 (erratum E-8, docs/291 section 9)

STAGE44 = "4.4"
CAPS = {"MA-8": 290, "MA-1": 150, "MA-6": 180, "MA-3": 130, "MA-7": 220}          # docs/290 section 2: 970 s in all, charged only to these existing allocations
MARGIN = 2                                                                          # per package: the limits leave this margin under the cap (a timeout's cost is its wall time)
PKG_NAMES = ["pe2_s44_m8", "pe2_s44_m6", "pe2_s44_m11", "pe2_s44_m7", "pe2_s44_m2"]
PKGS = [importlib.import_module(n) for n in PKG_NAMES if os.path.exists(os.path.join(ROOT, "tools", n + ".py"))]
F44 = "formal/pe2_s44/"; BUILD44 = os.path.join(ROOT, "build", T.STAGE, "formal44")
PLAN44 = os.path.join(T.RES, "plan_formal_s44.json")


# ---------------------------------------------------------------- single-engine property groups (g44:<group>[_canary]:<size>)
def groups():
    g = {}
    for m in PKGS: g.update(getattr(m, "GROUPS", {}))
    return g


def includes44():
    return sorted({m.PROPS44 for m in PKGS if getattr(m, "PROPS44", None)})


def inst44():
    """a copy of ENG-P with the include lines before `endmodule`: the Stage 4 property file, the Stage 4.2 property file and each Stage 4.4 package property file"""
    src = open(os.path.join(ROOT, T.ENGP)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    inc = "".join(f'`include "{p}"\n' for p in [T.PROPS, T.PROPS42] + includes44())
    out = src[:i] + inc + src[i:]; p = os.path.join(BUILD44, "src", "props44", "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def build_g44(ident):
    """g44:<group>[_canary]:<size>: ENG-P on the control abstraction under the Stage 4 environment, the lifecycle list assumed, the group asserted, its established lemmas
    assumed (Stage 4.2 groups through their _A defines, Stage 4.4 groups through theirs). GROUPS[g] = dict(define, counts(size, canary) -> (asserts, unnamed assumes,
    covers), assumes=[defines], named=[extra named assumptions], cut=bool, lc=bool: the lifecycle list assumed (default) or not)"""
    _, g, size = ident.split(":"); canary = g.endswith("_canary"); g = g.replace("_canary", ""); G = groups()[g]; cuts = S4.CUTS[size] if G.get("cut", True) else []
    work = os.path.join(BUILD44, "models", ident.replace(":", "_")); memo = os.path.join(work, "built.json")
    defs = (["S4_ANY"] if G.get("lc", True) else []) + ["PD_RST_FREE", G["define"]] + list(G.get("assumes", [])) + (["S44_CANARY"] if canary else [])
    key = CP.cache_key(CP.sources_closure([T.TOP, T.ENGP, T.STUBS, "formal/pe2_pd/cell_ctl.vh", T.PROPS, T.PROPS42] + includes44()), T.TOOLS + [os.path.abspath(__file__)] + [os.path.abspath(m.__file__) for m in PKGS], CP.H([F.params(size), defs, cuts]))
    if os.path.exists(memo) and json.load(open(memo))["key"] == key and CP.sha(os.path.join(work, "model.smt2")) == json.load(open(memo))["sha"]:
        d = json.load(open(memo))
    else:
        if os.path.exists(work): shutil.rmtree(work)
        os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log"); t0 = time.time()
        post = [f"write_json {rb}", "flatten"] + ([f"select -assert-count 1 w:dut.{c}" for c in cuts] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in cuts)] if cuts else []) + ["opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[T.TOP, inst44(), T.STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        d = dict(key=key, sha=CP.sha(model), el=el, rb=CP.parse_yosys_json(rb), cut_made=re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read()) if cuts else [], build_seconds=round(time.time() - t0, 1)); os.remove(rb); json.dump(d, open(memo, "w"))
        S4.rec_build(ident, d["build_seconds"], d["sha"])
    a, u, c = G["counts"](size, canary)
    named = sorted(x for x in d["el"]["assumes"] if "props.vh:" not in x); want_named = sorted(T.ENV + T.SYM + list(G.get("named", [])))
    exp = dict(asserts=a, assumes=len(want_named) + (2 * T.NLIST if G.get("lc", True) else 0) + u, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(d['el'][kk])}" for kk in exp if len(d["el"][kk]) != exp[kk]]
    if named != want_named: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {want_named}")
    if sorted(d["cut_made"]) != sorted(cuts): f.append(f"{ident}: cut points made {d['cut_made']}, expected {cuts}")
    if not any(os.path.basename(i_) + ":" in x for x in d["el"]["asserts"] for i_ in includes44()): f.append(f"{ident}: no Stage 4.4 assertion elaborated")
    label = h = "-"
    try: h, label = CP.combine(S4.records(d["rb"], size))
    except CP.Refused as e: f.append(f"{ident}: CONFIGURATION REFUSED: {str(e)[-300:]}")
    return dict(model=os.path.join(work, "model.smt2"), sha=d["sha"], el={kk: len(v) for kk, v in d["el"].items()}, label=label, hash=h, cuts=cuts, defines=defs, size=size, findings=f, kind="props",
                asserts=d["el"]["asserts"])


def tags44(path):
    """{line number: [tag]} of a Stage 4.4 property file"""
    return {i + 1: m.group(1) for i, l in enumerate(open(os.path.join(ROOT, path))) for m in [re.search(r"//.*\[(\w+)\]", l)] if m}


def negative_ok44(model, failed):
    k = model.split(":")[0]
    if k == "g44":                                                  # a g44 control is FOUND only if every failed assertion is a [p_canary44] line of a Stage 4.4 property file
        def tag(a):
            mm = re.search(r"(formal/pe2_s44/\w+\.vh):(\d+)", a)
            return tags44(mm.group(1)).get(int(mm.group(2))) if mm else None
        return bool(failed) and all(tag(a) == "p_canary44" for a in failed)
    for m in PKGS:
        kk = k.replace("_canary", "")
        if kk in getattr(m, "NEG_OK", {}):
            ok = m.NEG_OK[kk]; must = getattr(m, "NEG_MUST", {}).get(kk, set()); hit = lambda a, x: a == x or a.endswith("." + x.split(".")[-1])
            return bool(failed) and all(any(hit(a, x) for x in ok) for a in failed) and all(any(hit(a, x) for a in failed) for x in must)
    return T.negative_ok(model, failed)


# ---------------------------------------------------------------- the plan (docs/291)
def plan44():
    P = []
    def j(name, alloc, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=alloc, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE44, release="docs/290", preregistration="docs/291", **kw))
    lc = lambda s: [f"e2_lc2_base_{s}", f"e2_lc2_ind_{s}"]
    est = lambda pre: (lambda s: [f"{pre}_base_{s}", f"{pre}_ind_{s}"])
    for m in PKGS: m.plan(j, lc, est)
    names = [p["name"] for p in P]; assert len(set(names)) == len(names)
    old = {p["name"] for p in _PLAN42()}; assert not (set(names) & old), set(names) & old
    for a in {p["allocation"] for p in P}:
        assert a in CAPS, a
        L = [p["limit"] for p in P if p["allocation"] == a]; assert max(L) <= 300 and sum(L) <= CAPS[a] - MARGIN, (a, sum(L))
    assert not S4.check_plan_depths(P)
    return P


def build44(m):
    k = m.split(":")[0]
    if k == "g44": return build_g44(m)
    for pk in PKGS:
        for pre, fn in getattr(pk, "BUILDERS", {}).items():
            if k == pre or k == pre + "_canary": return fn(m)
    return T.build(m)


def pre_committed44():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s44.json"))["checks"] != json.loads(json.dumps(plan44())): f.append("results/pe2_s4/plan_formal_s44.json in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s44.json is not committed")
    if not g("log", "--format=%H", "-1", "--", "docs/291_pe2_stage4_4_preregistration.md").strip(): f.append("the preregistration docs/291 is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "results/pe2_s4/plan_formal_s44.json").strip()
    if dirty: f.append(f"uncommitted runner or harness changes: {dirty[:300]}")
    return f


def run44(alloc, prefix=None):
    P44 = plan44(); mine = [p for p in P44 if p["allocation"] == alloc and (prefix is None or p["name"].startswith(prefix))]
    if not mine: print(alloc, "has no Stage 4.4 checks"); return {}
    b = X.Batch(T.STAGE, T.LEDGER, T.ALLOC); started = set(b.started()); res = b.results()
    pend = [p for p in mine if p["name"] not in started]; want = sum(p["limit"] for p in pend)
    spent = round(sum(res[p["name"]]["cost"] for p in P44 if p["allocation"] == alloc and p["name"] in res), 1)
    left = round(T.ALLOC[alloc]["total"] - b.used(alloc), 1)
    if spent + want > CAPS[alloc] or left < want + MARGIN:
        print(f"{alloc}: STOP before starting: Stage 4.4 recorded {spent} s + pending {want} s vs cap {CAPS[alloc]} s; ledger balance {left} s"); return {}
    print(f"{alloc}: Stage 4.4 recorded {spent} s + pending {want} s <= cap {CAPS[alloc]} s; ledger balance {left} s")
    # execute through the Stage 4.2 runner with the Stage 4.4 plan, builders, control rule and preflight (the Stage 4.2 plan's other checks of this allocation are excluded)
    old = (T.plan42, T.build, T.negative_ok, T.pre_committed, T.SRC)
    T.plan42 = lambda: [p for p in P44 if p["allocation"] == alloc]; T.build = build44; T.negative_ok = negative_ok44; T.pre_committed = pre_committed44
    T.SRC = T.SRC + ["tools/pe2_s44_formal.py"] + [f"tools/{n}.py" for n in PKG_NAMES if os.path.exists(os.path.join(ROOT, "tools", n + ".py"))] + sorted({s for m in PKGS for s in getattr(m, "SRC", [])})
    try: return T.run(alloc, None, prefix)
    finally: T.plan42, T.build, T.negative_ok, T.pre_committed, T.SRC = old


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = plan44()
        json.dump(dict(stage=STAGE44, release="docs/290", preregistration="docs/291", policy=X.POLICY, caps=CAPS, margin=MARGIN, checks=P), open(PLAN44, "w"), indent=1)
        print(len(P), {x: sum(p["limit"] for p in P if p["allocation"] == x) for x in CAPS})
    elif len(a) == 2 and a[0] == "build":
        b = build44(a[1]); print(json.dumps({k: v for k, v in b.items() if k not in ("mods", "asserts")}, indent=1, default=str)[:4000])
    elif len(a) in (2, 3) and a[0] == "run" and a[1] in CAPS:
        run44(a[1], a[2] if len(a) == 3 else None)
    else:
        sys.exit(__doc__)
