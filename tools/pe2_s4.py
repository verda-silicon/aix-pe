#!/usr/bin/env python3
"""PE-2 Stage 4 simulation runner (contract S4C r3 docs/268; matrix docs/269; release docs/270; preregistration docs/271; plan tools/pe2_s4_plan.py -> results/pe2_s4/plan_sim.json).

    python3 tools/pe2_s4.py sim <group or name> [...]     the named planned runs, each ONCE, through the shared fail-fast policy tools/pe2_exec.py (policy 2)

Ledger results/pe2_s4/sim_ledger.jsonl; ceiling 236 attempts (allocation SIM-M 230: 206 planned mandatory + 24 contingency; SIM-S 6 supporting). Every started run is counted.
Three benches:
  legacy      the pinned bench of the snapshot with a GENERATED copy of ENG-P that keeps the original module name and port list: `tied` (every refinement and product input at
              zero) or `auto` (references = block maxima through WRITE and COMMIT, tb/pe2_s3/autoref.vh; product inputs at zero). Compared with a RECORDED result.
  directed3   a Stage 3 directed script (generators and check of tools/pe2_s3_directed.py, unchanged) on the Stage 4 bench: compared with the Stage 3 expectations AND with
              the hash of the log that the same script gave on ENG-R in Stage 3 (cycle identity of every logged event).
  directed4   a Stage 4 scenario (tools/pe2_s4_directed.py) checked against the verification-only checker tools/pe2_s4_ref.py: tuples and validated results.
The Stage 3 runner tools/pe2_s3.py is CLOSED and its `sim` entry is never called; its helper functions `child` and `provenance` (the pinned bench in the snapshot and the
read-back of a build's parameters) are used as library code with this stage's build directory. Configuration provenance: the simulator's elaboration of every distinct
build is read back and compared with the candidate through the Stage 3 parameter map; ENG-P has exactly the parameter list of ENG-R and is checked against that entry."""
import hashlib, json, os, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import vinfra as V, cprov as CP, pe2_exec as EX, pe2_s3 as S3, pe2_s3_directed as D3, pe2_s4_plan as PL, pe2_s4_directed as D4  # noqa: E402

STAGE = "pe2_s4"; RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE); LEDGER = os.path.join(RES, "sim_ledger.jsonl"); BUILDS = os.path.join(RES, "builds.jsonl")
ENGP = os.path.join(ROOT, "pe2", "stage4", "rtl", "mx_stream_p.v"); TB = os.path.join(ROOT, "tb", "pe2_s4", "tb_s4.sv"); MON = S3.MON; AUTO = S3.AUTO
CELL = os.path.join(V.SNAP, "rtl/matrix/mx_cell.v"); CONV = os.path.join(V.SNAP, "rtl/matrix/win2f32.v")
S3.BUILD = BUILD                                                  # library use of S3.child / S3.provenance: their work and read-back directories are this stage's
INT4 = "  wire [3:0] pos; wire [15:0] kt0; wire [15:0] kt1; wire [1:0] ack; wire [1:0] ack_ok; wire [1:0] ack_refused; wire [3:0] prod_state; wire [31:0] ka_state;\n"
TIE4 = "  assign pos = 4'b0000; assign kt0 = 16'd0; assign kt1 = 16'd0; assign ack = 2'b00;      // STAGE 4 PRODUCT INPUTS TIED OFF\n"
lg = D3.lg


def record_build(**kw):
    os.makedirs(RES, exist_ok=True)
    with open(BUILDS, "a") as f: f.write(json.dumps(dict(event="build", time=time.strftime("%Y-%m-%dT%H:%M:%S"), **kw)) + "\n")


def rev_source(rev):
    """an earlier engine revision as a file (Stage 4.1 discriminating control): git show <rev>:pe2/stage4/rtl/mx_stream_p.v"""
    p = os.path.join(BUILD, "src_rev", rev, "mx_stream_p.v"); os.makedirs(os.path.dirname(p), exist_ok=True)
    t = subprocess.run(["git", "show", f"{rev}:pe2/stage4/rtl/mx_stream_p.v"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    if not os.path.exists(p) or open(p).read() != t: open(p, "w").write(t)
    return p


def variant(kind, w, engine=None):
    """-> (path of the generated engine source, derivation record). Checked textual substitutions of pe2/stage4/rtl/mx_stream_p.v, recorded with both hashes."""
    eng = engine or ENGP; d = os.path.join(BUILD, "src", f"{kind}_w{w}" + ("" if engine is None else "_" + os.path.basename(os.path.dirname(engine)))); os.makedirs(d, exist_ok=True); p = os.path.join(d, "mx_stream.v" if kind != "dir" else "mx_stream_p.v"); subs = []; t = open(eng).read()
    defs = "`define S3_REFS\n`define S3_ACC (acc)\n"
    if kind != "dir":
        assert t.count("module mx_stream_p #(") == 1; t = t.replace("module mx_stream_p #(", "module mx_stream #("); subs.append("module mx_stream_p -> module mx_stream")
        i = t.index(S3.PORTS_A); j = t.index(");", i) + 2; assert t.count(S3.PORTS_A) == 1 and "ka_state" in t[i:j] and "slk_col" in t[i:j]
        t = t[:i] + S3.INTERNAL + INT4 + (S3.TIE if kind == "tied" else "") + TIE4 + t[j:]; subs.append("refinement and product ports -> internal signals; product inputs tied to zero" + ("; refinement inputs tied to zero" if kind == "tied" else "; refinement inputs driven by tb/pe2_s3/autoref.vh"))
        if kind == "auto":
            import re
            k = t.index("  // GENERATED"); head, body = t[:k], t[k:]; body = re.sub(r"\bstart\b", "start_i", body); body = re.sub(r"\bready\b", "ready_i", body)
            t = head + "  wire [1:0] start_i; wire [1:0] ready_i;\n" + body; subs.append("body: start -> start_i, ready -> ready_i")
    assert t.count("parameter W = 48") == 1
    if w == 56: t = t.replace("parameter W = 48", "parameter W = 56"); subs.append("parameter W = 48 -> parameter W = 56")
    i = t.rindex("endmodule"); assert t.count("endmodule") == 1
    t = defs + t[:i] + (f'`include "{AUTO}"\n' if kind == "auto" else "") + f'`include "{MON}"\n' + t[i:]; subs.append("defines; include of the Stage 3 monitors" + (" and of the auto-reference driver" if kind == "auto" else "") + " before endmodule")
    if not os.path.exists(p) or open(p).read() != t: open(p, "w").write(t)
    return p, dict(kind=kind, W=w, derived_from=os.path.relpath(eng, ROOT), original_sha256=V.sha(eng), derived_sha256=V.sha(p), substitutions=subs, includes={os.path.relpath(x, ROOT): V.sha(x) for x in ([AUTO] if kind == "auto" else []) + [MON]})


def s3_record(stage, name):
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results", stage, "ledger.jsonl"))]
    if stage in ("pe2_s1", "pe2_s2"): return S3.baseline(stage).get(name)
    r = [e for e in L if e["event"] == "result" and e["name"].split("__")[0] == name and e["outcome"] == "PASS"]
    return r[-1] if r else None


# ---------------------------------------------------------------- legacy bench
def run_legacy(p):
    S = run_legacy.S = getattr(run_legacy, "S", None) or S3.s1_suite(); kind, w, cfg = p["kind"], p["W"], p["config"]; run = dict(S[p["workload"]]); run["cyc"] = True
    src, deriv = variant(kind, w); tag = f"{kind}_w{w}_{cfg.lower()}_{run['R']}x{run['C']}x{run['KMAX']}_f{run.get('F', 4)}"; ref = s3_record(*p["reference"])
    if ref is None: raise EX.Infra(f"no reference record {p['reference']}")
    try:
        lab, h, pb = S3.provenance(tag, run, kind, w, cfg, src)
    except CP.Refused as e:
        raise EX.Infra("CONFIGURATION REFUSED: " + str(e)[-600:])
    r = S3.child(dict(what="run", run=run, feed=S3.FEED[cfg], stream_src=src, work=os.path.join(BUILD, "sim", tag), mdir=os.path.join(BUILD, "obj", "obj_" + tag)))
    if "error" in r: raise EX.Infra(r["error"][-1200:])
    diff = [k for k in S3.CMP if r.get(k) != ref.get(k)]; obs = r.get("obs", {}); why = []
    if not (r["ok"] and not r["errors"]): why.append("bench: " + "; ".join(r["errors"][:3]))
    if diff: why.append("differs from the reference record in: " + ", ".join(diff))
    if obs.get("mon_negdef") or obs.get("mon_accdom"): why.append(f"monitor: negative deficit {obs.get('mon_negdef')}, accumulator outside the 48-bit domain {obs.get('mon_accdom')}")
    if kind == "tied" and (obs.get("ob_ref_jobs") or obs.get("ob_cf_ok") or obs.get("ob_cf_refused") or obs.get("ob_st_refused")): why.append("tied-off build saw refinement activity")
    if kind == "auto" and (obs.get("ob_cf_refused") or obs.get("ob_st_refused") or obs.get("ob_lc_fail") or not obs.get("ob_ref_jobs")): why.append("auto-reference: refused actions, refused starts, failed launch checks or no job with references")
    return ("PASS" if not why else "FAIL"), 1, dict(detail="; ".join(why), config_label=lab, config_hash=h, read_back=pb, engine_source=deriv, reference=p["reference"], differs_from_reference=diff, **{k: r.get(k) for k in S3.CMP}, obs=obs, wall=r.get("wall"), jobs=r.get("jobs"))


# ---------------------------------------------------------------- directed bench (Stage 3 scripts and Stage 4 scenarios)
def dir_build(R, C, KMAX, cfg, rev=None):
    """the directed bench for one size and baseline: read-back (provenance), then the simulator binary. -> (exe, label, hash, parameters, derivation). Cached by source hashes."""
    par = dict(R=R, C=C, KMAX=KMAX, RW=lg(R), CW=lg(C), KW=lg(KMAX), TW=10, W=56, NCB=1, **D3.ENGP[cfg]); tag = f"dir_{cfg.lower()}_{R}x{C}x{KMAX}" + (f"_{rev}" if rev else ""); src, deriv = variant("dir", 56, rev_source(rev) if rev else None)
    base = ["--timing", "-Wno-fatal", "-Wno-WIDTH", "-Wno-UNOPTFLAT", "-Wno-UNUSED", "-Wno-CASEINCOMPLETE", "-Wno-MULTIDRIVEN", "-Wno-BLKSEQ", "-Wno-LATCH"] + [f"-G{a}={b}" for a, b in par.items()] + ["--top-module", "tb_s4", TB, src, CELL, CONV]
    mdir = os.path.join(BUILD, "obj", "obj_" + tag); exe = os.path.join(mdir, "sim"); stamp = os.path.join(mdir, "stamp"); key = CP.H([V.sha(s) for s in (TB, src, MON, CELL, CONV)] + [par]); work = os.path.join(BUILD, "directed", tag); os.makedirs(work, exist_ok=True)
    memo = os.path.join(BUILD, "readback", tag + ".json"); os.makedirs(os.path.dirname(memo), exist_ok=True)
    if os.path.exists(memo) and json.load(open(memo))["key"] == key:
        rb = json.load(open(memo))["rb"]
    else:
        tree = os.path.join(work, "tree.json"); t0 = time.time(); CP.resolved_verilator(base + ["--Mdir", os.path.join(work, "rb_obj")], ROOT, tree); rb = CP.parse_verilator_tree(tree, gparam_only=True); os.remove(tree)
        rb = {k: rb[k] for k in ("mx_stream_p", "mx_cell", "win2f32") if k in rb}; json.dump(dict(key=key, rb=rb), open(memo, "w")); record_build(kind="read-back elaboration (verilator --json-only)", build=tag, outcome="OK", wall_s=round(time.time() - t0, 1), key=key)
    cand = CP.candidate(map_file=CP.MAP_FILE_S3); cv = cand["values"]["mx_stream_r"]; res = rb["mx_stream_p"][0]; dd = {}
    for q in ("R", "C", "KMAX", "RW", "CW", "KW", "AW"):
        if res[q] != cv[q]: dd[q] = f"declared reduced size of the directed run ({R} x {C}, KMAX {KMAX})"
    it = {q: ("harness", "set by the directed bench") for q in res if q in par}
    if cfg == "H": dd["CARB"] = S3.BASE_H; dd["NBW"] = S3.BASE_H
    dd["W"] = "the stage's width W = 56 (B56); the candidate and production default is W = 48"
    recs = [CP.consistency("mx_stream_r", res, it, CP.declared_parameters(ENGP, "mx_stream_p"), cand, dd)]
    for mod, fn in (("mx_cell", CELL), ("win2f32", CONV)):
        for v in rb.get(mod, []): recs.append(CP.consistency(mod, v, {"W": ("harness", "passed by the engine")}, CP.declared_parameters(fn, mod), cand, {"W": dd["W"]}))
    h, lab = CP.combine(recs)
    if not (os.path.exists(exe) and os.path.exists(stamp) and open(stamp).read() == key):
        os.makedirs(mdir, exist_ok=True)                        # the simulator's generator does not create the parents of its output directory (attempts 1 and 2 failed on this)
        t0 = time.time(); r = subprocess.run(["verilator", "--binary", "-j", "0", "-CFLAGS", "-std=gnu++20"] + base + ["--Mdir", mdir, "-o", "sim"], cwd=ROOT, capture_output=True, text=True)
        record_build(kind="simulator build (verilator --binary)", build=tag, outcome="OK" if not r.returncode else "FAILED", wall_s=round(time.time() - t0, 1), key=key, parameters=par)
        if r.returncode: raise EX.Infra("BUILD: " + (r.stdout + r.stderr)[-1500:])
        open(stamp, "w").write(key)
    return exe, lab, h, par, deriv, work, res


def run_directed(p, name):
    if p["bench"] == "directed3":
        g = D3.gen_sc(p["profile"], p["config"]) if "profile" in p else D3.gen_sd(p["case"], p["config"]); R, C, KMAX = g.R, g.C, g.KMAX
    else:
        g = D4.generate(p); R, C, KMAX = g.R, g.C, g.KMAX
    try:
        exe, lab, h, par, deriv, work, res = dir_build(R, C, KMAX, p["config"], p.get("engine_rev"))
    except CP.Refused as e:
        raise EX.Infra("CONFIGURATION REFUSED: " + str(e)[-600:])
    script = os.path.join(work, name + ".script"); open(script, "w").write(g.text()); pfx = os.path.join(work, name)
    for x in (".log", ".tup", ".obs"):
        if os.path.exists(pfx + x): os.remove(pfx + x)
    t0 = time.time(); r = subprocess.run([exe, f"+script={script}", f"+out={pfx}"], cwd=ROOT, capture_output=True, text=True); wall = round(time.time() - t0, 2)
    if not os.path.exists(pfx + ".log"): raise EX.Infra("no log: " + (r.stdout + r.stderr)[-1000:])
    obs = {a: int(b) for a, b in (l.split() for l in open(pfx + ".obs") if l.strip())} if os.path.exists(pfx + ".obs") else {}; ok = "RESULT: PASS" in r.stdout; bench = (r.stdout.strip().splitlines() or ["no result line"])[-1][:200]
    data = dict(config_label=lab, config_hash=h, read_back=dict(engine=res), engine_source=deriv, parameters=par, script_sha256=V.sha(script), log_sha256=V.sha(pfx + ".log"), obs=obs, wall=wall, bench_result=bench, checker="tools/pe2_s4_ref.py " + V.sha(os.path.join(ROOT, "tools/pe2_s4_ref.py"))[:12])
    if p["bench"] == "directed3":
        f, summ = D3.check(g, pfx + ".log"); ref = s3_record(*p["reference"])
        if ref is None: raise EX.Infra(f"no Stage 3 record {p['reference']}")
        if ref["script_sha256"] != data["script_sha256"]: raise EX.Infra("the regenerated Stage 3 script differs from the recorded one: the comparison would mean nothing")
        if ref["log_sha256"] != data["log_sha256"]: f.append("the log differs from the log of the same script on ENG-R recorded in Stage 3 (cycle identity of logged events)")
        if obs.get("mon_negdef") or obs.get("mon_accdom"): f.append(f"monitor: negative deficit {obs.get('mon_negdef')}, accumulator outside the 48-bit domain {obs.get('mon_accdom')}")
        data.update(reference=p["reference"], reference_log_sha256=ref["log_sha256"])
    else:
        f, summ = D4.check(g, pfx)
        if obs.get("mon_negdef"): f.append(f"monitor: {obs.get('mon_negdef')} cycles with a term of reference-using work aligned below its operand's exponent")
        if g.observe: f = [x for x in f if x.startswith("monitor")]      # observation runs: no pass criterion on what the engine did with an illegal shape
        if p.get("expect") == "NEGATIVE":                         # Stage 4.1 discriminating control: FAIL (= control found) exactly when the monitor fires; the other findings are recorded, not deciding
            data.update(findings=f[:12], summary=summ, detail=f"monitor events {obs.get('mon_negdef')}; other findings {len(f)}"); return ("FAIL" if obs.get("mon_negdef") else "PASS"), 1, data
    if not ok and not (p["bench"] == "directed4" and g.observe): f.append("bench: " + bench)
    data.update(findings=f[:12], summary=summ, detail="; ".join(f[:3]))
    return ("PASS" if not f else "FAIL"), 1, data


def sim(sel):
    P = PL.sim(); b = EX.Batch(STAGE, LEDGER, PL.ALLOC); done = set(b.started())
    names = [p for p in P if (p["name"] in sel or p["group"] in sel or "rest" in sel) and not ("rest" in sel and p["name"] in done)]; assert names, "nothing selected"      # `rest`: every planned name not started yet
    def job(p):
        return dict(name=p["name"], allocation=p["allocation"], limit=1, kind="sim", needs=[], expect=p.get("expect", "PASS"), info=dict(group=p["group"], serves=p["serves"], bench=p["bench"], config=p["config"]),
                    execute=(lambda ctx, p=p: run_legacy(p)) if p["bench"] == "legacy" else (lambda ctx, p=p: run_directed(p, p["name"])))
    def tools():
        f = [] if subprocess.run(["verilator", "--version"], capture_output=True).returncode == 0 else ["verilator not runnable"]
        f += [f"missing source {x}" for x in (ENGP, TB, MON, AUTO, CELL, CONV) if not os.path.exists(x)]
        if V.sha(os.path.join(ROOT, "pe2/stage3/rtl/mx_stream_r.v")) != "2cd7c9f35f988603b56e39b691d8c198fa64bcf8e6f542c9c30700fdef51456c": f.append("the immutable Stage 3 engine has changed")
        used = len([n for n in b.started() if n in {q["name"] for q in P if q.get("stage") != "4.1"}]); used41 = len([n for n in b.started() if n in {q["name"] for q in P if q.get("stage") == "4.1"}])      # every started attempt counts, whatever its result
        new = [p for p in names if p.get("stage") != "4.1"]; new41 = [p for p in names if p.get("stage") == "4.1"]
        if used + len(new) > PL.CEILING: f.append(f"Stage 4 ceiling: {used} attempts + {len(new)} > {PL.CEILING}")
        if used41 + len(new41) > PL.CEILING_S41: f.append(f"Stage 4.1 ceiling: {used41} attempts + {len(new41)} > {PL.CEILING_S41}")
        for key in sorted({(D4.SIZES[p["size"]] if p["bench"] == "directed4" else D3.SIZES[(p.get("profile") or "8").split("_")[0]]) + (p["config"], p.get("engine_rev")) for p in names if p["bench"] != "legacy"}, key=str):
            try: dir_build(*key)                                    # PREFLIGHT BUILD of every directed bench the batch needs: a build failure starts nothing and consumes no attempt
            except Exception as e: f.append(f"preflight build {key}: {type(e).__name__}: {str(e)[-300:]}")
        return f
    out = b.run([job(p) for p in names], checks=[tools])
    from collections import Counter
    print(Counter(out.values()), "| attempts started so far:", len(b.started()), "of ceiling", PL.CEILING)


if __name__ == "__main__":
    if sys.argv[1] == "sim": sim(set(sys.argv[2:]))
