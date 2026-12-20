#!/usr/bin/env python3
"""PE-2 Stage 4.14 Route C (owner's decision docs/340 section 5; preregistration docs/342): DIRECT reproof of KL-4's two premises, the lifecycle list (`S4_L`) and
S42_DR, on the D-K' intermediate pe2/stage4.7/dk/mx_stream_pk.v, at 4x4, in the live-write environment formal/pe2_p1/fc_top_lwk.sv (E2's formal/pe2_s45/fc_top_lw.sv with
the engine replaced and NA-K's a_shape0 / a_shape1 removed; the docs/325 inert draft, byte for byte), the reset environment of E2's evidence (PD_RST_FREE), L-1a, and
the grant `g` a free cut point. The four groups mirror E2's established Stage 4.6 groups (tools/pe2_s46_formal.py GROUPS46 drc, drcv, drcv_c) plus the lifecycle
list's negative control under the same cut:

    python3 tools/pe2_s414_c.py plan          -> results/pe2_s4/plan_formal_s414c.json (builds and runs nothing)
    python3 tools/pe2_s414_c.py run S414-C    the five checks, each ONCE, through tools/pe2_exec.py policy 2

Allocation S414-C: 140 solver-seconds, 4 model elaborations (docs/330 Route C ceiling). Patches nothing. No retry. Does not establish KL-1, KL-2, S, T or M-11."""
import json, os, re, shutil, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import pe2_s42_formal as T  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
import pe2_s49_formal as S49  # noqa: E402
import pe2_s411_formal as S411  # noqa: E402
V, CP, X, F, S4 = T.V, T.CP, T.X, T.F, T.S4

STAGE = "4.14-C"; ALLOC = "S414-C"; CAP = 140; ELAB_CAP = 4; PER_JOB = 60
ALLOCD = {ALLOC: dict(total=CAP, per_job=PER_JOB)}
TOPLWK = "formal/pe2_p1/fc_top_lwk.sv"; DRAFT = "docs/fragments/325_p1b_draft/fc_top_lwk.sv.txt"; PK = S411.PK
BUILDD = os.path.join(ROOT, "build", T.STAGE, "formal414c"); ELAB = S411.ELAB
PLAND = os.path.join(T.RES, "plan_formal_s414c.json"); PREREG = "docs/342_pe2_stage4_14_route_c_preregistration.md"
INCLUDES = [T.PROPS, T.PROPS42, S46.M8PROPS, S46.PROPS45, S46.PROPS46]            # E2's Stage 4.6 single-engine instrumentation (S46.inst46("single")), same files
SRCD = [TOPLWK, PK, T.STUBS, "tools/pe2_s414_c.py"] + INCLUDES
NL = 2 * T.NLIST
# group -> defines (after PD_RST_FREE), (asserts, unnamed assumes, covers), the control's own line, the E2 group it mirrors
GROUPS = {
    "drc":    dict(defines=["S4_LC", "S4_ANY", "S42_DR"], counts=(NL + 2 * 8 + 2 * 14, 0, 2 * 3 + 2 * 2), mirrors="g46:drc"),
    "drcv":   dict(defines=["S4_ANY", "S42_DR", "S45_LW"], counts=(2 * 14, NL, 2 * 2 + 2), mirrors="g46:drcv + g46:lwcw (the live-write covers c_lw_wr, c_lw_lb; review R-24 C-3)"),
    "drcv_c": dict(defines=["S4_ANY", "S42_DR", "S42_CANARY"], counts=(2 * 14 + 2, NL, 2 * 2), ctrl="formal/pe2_s42/s42_props.vh:67", mirrors="g46:drcv_c"),
    "lwc":    dict(defines=["S4_LC", "S4_ANY", "S45_LW", "S45_CANARY"], counts=(NL + 2 * 8 + 1, 0, 2 * 3 + 2), ctrl="formal/pe2_s45/s45_props.vh:32", mirrors="g45:lw_canary (review R-24 C-2, C-3), with the grant cut"),
}
NAMED = sorted(["a_reset"] + T.SYM + S45.LWN)                                  # E2's named assumptions without NA-K's a_shape0 / a_shape1
CUTS = ["g"]


def inst():
    """a copy of the intermediate with E2's Stage 4.6 include lines before `endmodule` (verification only, in build/)"""
    src = open(os.path.join(ROOT, PK)).read(); assert src.count("endmodule") == 1; i = src.rindex("endmodule")
    out = src[:i] + "".join(f'`include "{p}"\n' for p in INCLUDES) + src[i:]
    p = os.path.join(BUILDD, "src", "props_single", "mx_stream_pk.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p) or open(p).read() != out: open(p, "w").write(out)
    return os.path.relpath(p, ROOT)


def _elab_begin(ident):
    used = [e for e in S411.elaborations() if e["event"] == "begin" and e["alloc"] == ALLOC]
    if len(used) >= ELAB_CAP: raise V.InfraError(f"ELABORATION CAP: {ALLOC} {len(used)} of {ELAB_CAP} used; {ident} refused")
    if [e for e in S411.elaborations() if e["event"] == "begin" and e["ident"] == ident]: raise V.InfraError(f"{ident}: already elaborated once")
    with open(ELAB, "a") as f: f.write(json.dumps(dict(event="begin", alloc=ALLOC, ident=ident, n=len(used) + 1, time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")


def _elab_end(ident, outcome, **kw):
    with open(ELAB, "a") as f: f.write(json.dumps(dict(event="end", alloc=ALLOC, ident=ident, outcome=outcome, time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw)) + "\n")


def build(ident):
    """c:<group>:4x4k4 -> model dict; audit of the property counts, the named assumptions, the cut point and the configuration read-back"""
    _, g, size = ident.split(":"); G = GROUPS[g]; assert size == "4x4k4"
    work = os.path.join(BUILDD, "models", ident.replace(":", "_")); defs = ["PD_RST_FREE"] + G["defines"]
    _elab_begin(ident); t0 = time.time()
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work); rb = os.path.join(work, "rb.json"); cl = os.path.join(work, "cut.log")
    try:
        post = [f"write_json {rb}", "flatten"] + [f"select -assert-count 1 w:dut.{c}" for c in CUTS] + [f"tee -o {cl} cutpoint " + " ".join(f"w:dut.{c}" for c in CUTS), "opt_clean -purge"]
        el, model = V.elaborate(dict(top="fc_top", sources=[TOPLWK, inst(), T.STUBS], params=F.params(size), defines=defs, post_prep=post), work)
        rbp = CP.parse_yosys_json(rb); subprocess.run(["gzip", "-9", "-f", rb], check=True)
        cut_made = re.findall(r"Making wire fc_top\.dut\.(\w+) a cutpoint", open(cl).read())
    except Exception as e:
        _elab_end(ident, "FAILED", error=f"{type(e).__name__}: {e}"[-600:], wall_s=round(time.time() - t0, 1)); raise
    a, u, c = G["counts"]; named = sorted(x for x in el["assumes"] if "props.vh:" not in x)
    exp = dict(asserts=a, assumes=len(NAMED) + u, covers=c)
    f = [f"{ident}: PROPERTY COUNT {kk}: expected {exp[kk]}, elaborated {len(el[kk])}" for kk in exp if len(el[kk]) != exp[kk]]
    if named != NAMED: f.append(f"{ident}: NAMED ASSUMPTIONS {named}, expected {NAMED}")
    if sorted(cut_made) != sorted(CUTS): f.append(f"{ident}: cut points made {cut_made}, expected {CUTS}")
    if "ctrl" in G and not any(x.startswith(os.path.basename(G["ctrl"]) + "$") for x in el["asserts"]): f.append(f"{ident}: the control line {G['ctrl']} was not elaborated")
    pf, label, h = S49.provenance(rbp, size, ("mx_stream_pk",)); f += [f"{ident}: {x}" for x in pf]
    if "mx_stream_p" in rbp: f.append(f"{ident}: E2 elaborated in a model of the intermediate")
    sha = CP.sha(model); S4.rec_build(ident, round(time.time() - t0, 1), sha)
    json.dump(dict(el=el, cut_made=cut_made, defines=defs, findings=f, sha=sha), open(os.path.join(work, "built.json"), "w"), indent=1)
    _elab_end(ident, "OK" if not f else "FINDINGS", findings=f[:6], sha=sha, wall_s=round(time.time() - t0, 1), engines=["mx_stream_pk"], counted=1)
    return dict(model=model, sha=sha, el={k: len(v) for k, v in el.items()}, label=label, hash=h, cuts=CUTS, defines=defs, size=size, findings=f, asserts=el["asserts"])


def negative_ok(model, failed):
    """a control is FOUND only if it failed and every failed assertion is the control's own line"""
    ctrl = GROUPS[model.split(":")[1]].get("ctrl")
    return bool(ctrl) and bool(failed) and all(ctrl in x for x in failed)


def pland():
    P = []; s = "4x4k4"
    def j(name, model, mode, depth, limit, needs=(), **kw):
        P.append(dict(name=name, allocation=ALLOC, model=model, mode=mode, depth=depth, limit=limit, needs=list(needs), stage=STAGE, release="docs/340", preregistration="docs/342", **kw))
    j("s414c_drc_base_4x4k4", f"c:drc:{s}", "bmc", 10, 50, mirrors="s46_drc_base_4x4k4 (E2: 25.8 s of 28)")
    j("s414c_drc_ind_4x4k4", f"c:drc:{s}", "induction", 2, 35, ["s414c_drc_base_4x4k4"], mirrors="s46_drc_ind_4x4k4 (E2: 2.5 s of 20)")
    j("s414c_drc_cover_4x4k4", f"c:drcv:{s}", "cover", 16, 25, ["s414c_drc_base_4x4k4", "s414c_drc_ind_4x4k4"], mirrors="s46_drc_cover_4x4k4 (E2: 2.3 s of 15) + s46_lcw_covw_4x4k4 (E2: 1.9 s of 20)")
    j("s414c_drc_canary_4x4k4", f"c:drcv_c:{s}", "bmc", 16, 15, ["s414c_drc_base_4x4k4", "s414c_drc_ind_4x4k4"], expect="NEGATIVE", mirrors="s46_drc_canary_4x4k4 (E2: 0.7 s of 15)")
    j("s414c_lw_canary_4x4k4", f"c:lwc:{s}", "bmc", 10, 15, ["s414c_drc_base_4x4k4", "s414c_drc_ind_4x4k4"], expect="NEGATIVE", mirrors="s45_lcw_canary_4x4k4 (E2: failed at step 3, 0.4 s of 25), with the grant cut")
    assert sum(p["limit"] for p in P) <= CAP and max(p["limit"] for p in P) <= PER_JOB and len({p["model"] for p in P}) <= ELAB_CAP
    return P


def pre_committedd():
    f = []
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        if r.returncode: f.append(f"git {' '.join(a[:3])}: exit {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout
    try:
        if json.loads(g("show", "HEAD:results/pe2_s4/plan_formal_s414c.json"))["checks"] != json.loads(json.dumps(pland())): f.append("the Route C plan in HEAD is not the plan of this runner")
    except Exception:
        f.append("results/pe2_s4/plan_formal_s414c.json is not committed")
    if not g("log", "--format=%H", "-1", "--", PREREG).strip(): f.append(f"the preregistration {PREREG} is not committed")
    dirty = g("status", "--porcelain", "--", "tools", "formal", "pe2", PREREG, "results/pe2_s4/plan_formal_s414c.json").strip()
    if dirty: f.append(f"uncommitted runner, harness, engine or preregistration changes: {dirty[:300]}")
    if open(os.path.join(ROOT, TOPLWK)).read() != open(os.path.join(ROOT, DRAFT)).read(): f.append(f"{TOPLWK} is not the docs/325 draft byte for byte")
    try: V.snapshot()
    except Exception as e: f.append(f"pinned snapshot: {e}")
    return f + [f"source missing: {x}" for x in SRCD if not os.path.exists(os.path.join(ROOT, x))]


def rund():
    P = pland(); b = X.Batch(T.STAGE, T.LEDGER, ALLOCD); started = set(b.started())
    P = [p for p in P if p["name"] not in started]
    if not P: print("nothing left to start"); return {}
    if b.used(ALLOC) != 0: print(f"STOP: {ALLOC} already used {b.used(ALLOC)} s"); return {}
    built = {}
    def model(m):
        if m not in built: built[m] = build(m)
        return built[m]
    def job(p):
        def execute(ctx):
            try: m = model(p["model"])
            except Exception as e: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FAILED: {type(e).__name__}: {e}"[-700:])
            if m["findings"]: return "ERROR", 0.0, dict(detail=f"model {p['model']}: BUILD FINDINGS: {m['findings'][:4]}"[-700:])
            man = V.manifest(T.STAGE, "formal__" + p["name"], [os.path.join(ROOT, x) for x in SRCD], dict({k: v for k, v in p.items() if k != "name"}, model_sha256=m["sha"], cuts=m["cuts"], defines=m["defines"]), "python3 tools/pe2_s414_c.py run S414-C", out=os.path.join(T.RES, "manifests"))
            kept = os.path.join(T.RES, "solver_logs", p["name"] + ".log"); os.makedirs(os.path.dirname(kept), exist_ok=True)
            stt, cost, d = S4.smtbmc_kept(m["model"], p["mode"], p["depth"], p["limit"], kept, None)
            d["solver_log"] = os.path.relpath(kept, ROOT); d["solver_log_sha256"] = CP.sha(kept)
            if stt in ("PASS", "FAIL"):
                lg = open(kept).read()
                if S4.log_status(lg) != stt: stt = "ERROR"; d["tail"] = f"runner status disagrees with the solver log ({S4.log_status(lg)})"
                elif p["mode"] == "cover":
                    rc, uc, _ = S4.cover_cells(lg); d["covers_reached"] = rc; d["covers_unreached"] = uc
            if p.get("expect") == "NEGATIVE" and stt == "FAIL" and not negative_ok(p["model"], d["asserts_failed"]):
                stt = "ERROR"; d["tail"] = f"negative control: assertions other than the control's own line failed: {d['asserts_failed'][:6]}"
            if p["mode"] == "cover" and (stt == "FAIL" or (stt == "PASS" and (d.get("covers_unreached") or len(d.get("covers_reached", [])) != m["el"]["covers"]))): stt = "VACUOUS"
            return stt, cost, dict(manifest=man["name"], model_sha256=m["sha"], config_label=m["label"], config_hash=m["hash"], elaborated=m["el"], cuts=m["cuts"], defines=m["defines"], size=m["size"],
                                   mode=p["mode"], depth=p["depth"], detail=str(d.get("asserts_failed") or d.get("covers_unreached") or d.get("tail") or ""),
                                   **{k: d[k] for k in ("command", "covers_reached", "covers_unreached", "asserts_failed", "solver_log", "solver_log_sha256", "last_step") if k in d})
        return dict(name=p["name"], allocation=ALLOC, limit=p["limit"], kind="formal", expect=p.get("expect", "PASS"), essential=True, needs=p["needs"], execute=execute,
                    info=dict(model=p["model"], mode=p["mode"], depth=p["depth"]))
    out = b.run([job(p) for p in P], checks=[lambda: S4.C.pre_tools() + pre_committedd()])
    print(json.dumps(b.accounting()[ALLOC]))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["plan"]:
        os.makedirs(T.RES, exist_ok=True); P = pland()
        json.dump(dict(stage=STAGE, release="docs/340", preregistration="docs/342", policy=X.POLICY, allocation=ALLOCD, elaboration_cap=ELAB_CAP, groups=GROUPS, named=NAMED, cuts=CUTS, checks=P), open(PLAND, "w"), indent=1)
        print(len(P), sum(p["limit"] for p in P))
    elif a == ["run", ALLOC]:
        rund()
    else:
        sys.exit(__doc__)
