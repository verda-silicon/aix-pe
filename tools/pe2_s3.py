#!/usr/bin/env python3
"""PE-2 Stage 3 runner (governing contract docs/226; preregistration docs/227; plan tools/pe2_s3_plan.py -> results/pe2_s3/plan.json).

    python3 tools/pe2_s3.py sim name [...]      the named simulation runs, each ONCE (ledger results/pe2_s3/ledger.jsonl; budget 235 runs)
    python3 tools/pe2_s3.py sim-retry name      a contingency rerun of a run that failed, under the name <name>__r<n> (counted)

Every started run is counted, also one that fails for an infrastructure reason. The engine sources of a simulation are GENERATED COPIES (build/pe2_s3/src/), each derived from a
tracked file by checked textual substitutions that are recorded with both hashes:
  orig   the pinned mx_stream.v + one include line (monitors)                       module mx_stream
  tied   rtl/matrix/mx_stream_r.v renamed to mx_stream, its refinement ports removed from the port list and declared inside, inputs at zero + monitors
  auto   as tied, with the refinement inputs driven by tb/pe2_s3/autoref.vh (references = block maxima through WRITE and COMMIT)
The body of ENG-R is the same text in `tied`, `auto` and in the directed bench. Configuration provenance: the simulator's elaboration of every distinct build is read back
(verilator --json-only) and compared with the candidate through the Stage 3 parameter map before the build's runs are used."""
import hashlib, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import vinfra as V, cprov as CP, pe2_s3_plan as PL  # noqa: E402

STAGE = "pe2_s3"; RES = os.path.join(ROOT, "results", STAGE); BUILD = os.path.join(ROOT, "build", STAGE); CFG = "full_streaming"
BUDGET = dict(sim=PL.BUDGET["sim"], formal=PL.BUDGET["formal"], synth=PL.BUDGET["synth"])
ENGR = os.path.join(ROOT, "pe2", "stage3", "rtl", "mx_stream_r.v"); MON = os.path.join(ROOT, "tb", "pe2_s3", "engr_mon.vh"); AUTO = os.path.join(ROOT, "tb", "pe2_s3", "autoref.vh")      # ENGR: until the commit of docs/229 the file was rtl/matrix/mx_stream_r.v (same bytes; amendment S3-A6): the recorded manifests name that path. The S3-A6 edit had left the definitions of MON and AUTO inside this comment: corrected, docs/232
FEED = {"H": {}, "C": dict(PF=2, BWR=2, CARB=1)}                  # bench parameters of the two baselines (docs/226 section 4); H is the bench's own default
CMP = ("ok", "errors", "cnt", "sha_events", "sha_cycles", "sha_vectors")
BASE_H = "Baseline H: the historical simulation configuration (docs/226 section 4)"
PORTS_A = "  output wire [3:0] a_use, output wire [3:0] b_use,\n  // ---- Stage 3 refinement"
INTERNAL = """  output wire [3:0] a_use, output wire [3:0] b_use
);
  // GENERATED (tools/pe2_s3.py): the refinement ports of ENG-R as internal signals of a copy that keeps the original module's name and port list
  wire [1:0] uref; wire [1:0] abort; wire [1:0] cf_op; wire cf_part; wire cf_axis; wire [((RW > CW) ? RW : CW):0] cf_idx; wire [7:0] cf_val; wire [RW:0] cf_m; wire [CW:0] cf_n;
  wire cf_ok, cf_refused; wire [1:0] st_refused; reg [1:0] lc_fail; reg [1:0] abt_done; wire [3:0] cfg_state; reg [1:0] slk_valid; reg [15:0] slk_row; reg [15:0] slk_col;
"""
TIE = "  assign uref = 2'b00; assign abort = 2'b00; assign cf_op = 2'b00; assign cf_part = 1'b0; assign cf_axis = 1'b0; assign cf_idx = 0; assign cf_val = 8'd0; assign cf_m = 0; assign cf_n = 0;      // TIED OFF\n"


def variant(kind, w):
    """-> (path of the generated engine source, derivation record)"""
    d = os.path.join(BUILD, "src", f"{kind}_w{w}"); os.makedirs(d, exist_ok=True); p = os.path.join(d, "mx_stream.v"); subs = []
    if kind == "orig":
        src = os.path.join(V.SNAP, "rtl", "matrix", "mx_stream.v"); t = open(src).read(); defs = "`define S3_ACC (start & ready)\n"
    elif kind == "dir":                                             # the directed bench instantiates ENG-R under its own name and port list: only the monitors are added
        src = ENGR; t = open(src).read(); defs = "`define S3_REFS\n`define S3_ACC (acc)\n"
    else:
        src = ENGR; t = open(src).read(); defs = "`define S3_REFS\n`define S3_ACC (acc)\n"
        assert t.count("module mx_stream_r #(") == 1; t = t.replace("module mx_stream_r #(", "module mx_stream #("); subs.append("module mx_stream_r -> module mx_stream")
        i = t.index(PORTS_A); j = t.index(");", i) + 2; assert t.count(PORTS_A) == 1 and "slk_col" in t[i:j]
        t = t[:i] + INTERNAL + (TIE if kind == "tied" else "") + t[j:]; subs.append("refinement ports -> internal signals" + (", inputs tied to zero" if kind == "tied" else ", driven by tb/pe2_s3/autoref.vh"))
        if kind == "auto":                                          # the bench's start / ready pass through the driver: the body's own `start` and `ready` become start_i / ready_i
            k = t.index("  // GENERATED"); head, body = t[:k], t[k:]
            body = re.sub(r"\bstart\b", "start_i", body); body = re.sub(r"\bready\b", "ready_i", body)
            t = head + "  wire [1:0] start_i; wire [1:0] ready_i;\n" + body; subs.append("body: start -> start_i, ready -> ready_i")
    assert t.count("parameter W = 48") == 1
    if w == 56:
        t = t.replace("parameter W = 48", "parameter W = 56"); subs.append("parameter W = 48 -> parameter W = 56")
    i = t.rindex("endmodule"); assert t.count("endmodule") == 1
    inc = (f'`include "{AUTO}"\n' if kind == "auto" else "") + f'`include "{MON}"\n'
    t = defs + t[:i] + inc + t[i:]; subs.append("defines; include of the monitors" + (" and of the auto-reference driver" if kind == "auto" else "") + " before endmodule")
    if not os.path.exists(p) or open(p).read() != t:
        open(p, "w").write(t)
    return p, dict(kind=kind, W=w, derived_from=os.path.relpath(src, ROOT), original_sha256=V.sha(src), derived_sha256=V.sha(p), substitutions=subs,
                   includes={os.path.relpath(x, ROOT): V.sha(x) for x in ([AUTO] if kind == "auto" else []) + [MON]})


# ---------------------------------------------------------------- child process: runs in the snapshot directory with the pinned bench
def child(payload):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_child", json.dumps(payload)], capture_output=True, text=True, cwd=V.SNAP)
    for l in r.stdout.splitlines()[::-1]:
        if l.startswith("@@"):
            return json.loads(l[2:])
    return dict(error=(r.stdout + r.stderr)[-2500:])


def _child(x):
    sys.path.insert(0, os.path.join(V.SNAP, "legacy", "tb"))
    import p51
    if x["what"] == "readback":                                    # the simulator's elaboration of the build, nothing built or run: the command of p51._build with --json-only
        r, feed = x["run"], x["feed"]; par = dict(R=r["R"], C=r["C"], KMAX=r["KMAX"], RW=p51._log2(r["R"]) + 1, CW=p51._log2(r["C"]) + 1, KW=p51._log2(r["KMAX"]) + 1, OVL=2, F=r.get("F", 4), FW=p51._log2(r.get("F", 4) + 1))
        par.update(feed); os.makedirs(x["work"], exist_ok=True)
        srcs = ["tb/mx/tb_mxs.sv"] + [(x["stream_src"] if s.endswith("mx_stream.v") else s) for s in p51.SRC[2]] + p51.COMMON
        flags = [f for f in p51.VFLAGS if f not in ("--binary", "-j", "0", "-CFLAGS", "-std=gnu++20")]
        args = flags + ["-DMXS"] + [f"-G{a}={b}" for a, b in par.items()] + ["--Mdir", os.path.join(x["work"], "obj"), "--top-module", "tb_mxs"] + srcs
        try:
            res, cmd = CP.resolved_verilator(args, os.path.join(V.SNAP, "legacy"), os.path.join(x["work"], "tree.json"))
        except Exception as e:
            print("@@" + json.dumps(dict(error=f"{type(e).__name__}: {e}"[-1500:]))); return
        g = CP.parse_verilator_tree(os.path.join(x["work"], "tree.json"), gparam_only=True); os.remove(os.path.join(x["work"], "tree.json"))
        print("@@" + json.dumps(dict(modules={m: g[m] for m in ("mx_stream", "mx_cell", "win2f32", "mx_feed") if m in g}, bench=(res.get("tb_mxs") or [{}])[0], command=cmd[:400]))); return
    run = x["run"]; work = x["work"]; os.makedirs(work, exist_ok=True); os.makedirs(os.path.dirname(x["mdir"]), exist_ok=True)
    try:
        exe = p51.build(run["R"], run["C"], run["KMAX"], p51.CONFIGS[CFG], run.get("F", 4), mdir=x["mdir"], stream_src=x["stream_src"], feed=x["feed"])
    except Exception as e:
        print("@@" + json.dumps(dict(error="BUILD: " + str(e)[-2200:]))); return
    r = p51.run_one(run, CFG, work, exe=exe)
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
    pfx = os.path.join(work, f"{run['id']}.{CFG}"); obs = {}
    if os.path.exists(pfx + ".obs"):
        obs = {a: int(b) for a, b in (l.split() for l in open(pfx + ".obs") if l.strip())}
    print("@@" + json.dumps(dict(ok=r["ok"], errors=r["errors"], cnt=r["cnt"], wall=r["wall"], jobs=len(r["wl"].get("jobs", [])) if isinstance(r["wl"], dict) else None,
                                 sha_events=h(pfx + ".ev"), sha_cycles=h(pfx + ".cyc"), sha_vectors=h(os.path.join(work, run["id"] + ".vec")), obs=obs, sim_cmd=r["sim_cmd"])))


# ---------------------------------------------------------------- provenance of a build
def provenance(tag, run, kind, w, cfg, src):
    """read back once per build (cached with the hash of the engine source); -> (label, hash, brief) or raises CP.Refused"""
    memo = os.path.join(BUILD, "readback", tag + ".json"); os.makedirs(os.path.dirname(memo), exist_ok=True); key = V.sha(src)
    if os.path.exists(memo) and json.load(open(memo))["key"] == key:
        rb = json.load(open(memo))["rb"]
    else:
        rb = child(dict(what="readback", run={k: run[k] for k in ("R", "C", "KMAX", "F") if k in run}, feed=FEED[cfg], stream_src=src, work=os.path.join(BUILD, "readback", tag)))
        if "error" in rb:
            raise V.InfraError("read-back: " + rb["error"][-800:])
        json.dump(dict(key=key, rb=rb), open(memo, "w"))
    cand = CP.candidate(map_file=CP.MAP_FILE_S3); cv = cand["values"]["mx_stream"]; res = rb["modules"]["mx_stream"][0]; it = {}; dd = {}
    assert len(rb["modules"]["mx_stream"]) == 1
    for q in ("R", "C", "KMAX", "RW", "CW", "KW", "AW"):
        if res[q] != cv[q]:
            dd[q] = f"declared reduced size of the workload ({run['R']} x {run['C']}, KMAX {run['KMAX']})"
        it[q] = ("override" if res[q] != cv[q] else "candidate", "the workload's size, set by the bench build")
    for q in ("NC", "TW", "NAW", "NBW", "SW", "NCB", "CARB"):
        it[q] = ("harness", "set by the pinned bench from its own parameters")
    if cfg == "H":
        dd["CARB"] = BASE_H; dd["NBW"] = BASE_H
    if w == 56:
        dd["W"] = "the selected design direction under test: W = 56 (B56); the candidate and production default is W = 48"; it["W"] = ("override", "generated engine source with the default W = 56")
    decl = CP.declared_parameters(os.path.join(V.SNAP, "rtl", "matrix", "mx_stream.v"), "mx_stream"); recs = [CP.consistency("mx_stream", res, it, decl, cand, dd)]
    for mod, f in (("mx_cell", "mx_cell.v"), ("win2f32", "win2f32.v")):
        for v in rb["modules"].get(mod, []):
            recs.append(CP.consistency(mod, v, {"W": it["W"]} if "W" in it else {}, CP.declared_parameters(os.path.join(V.SNAP, "rtl", "matrix", f), mod), cand, {k: v_ for k, v_ in dd.items() if k == "W"}))
    h, lab = CP.combine(recs)
    return lab, h, dict(engine=res, feeder={k: rb["modules"]["mx_feed"][0].get(k) for k in ("BWR", "PF", "BW", "NP", "TOPO", "DENSE")} if rb["modules"].get("mx_feed") else None,
                        not_equal={a: b["status"] for a, b in recs[0]["parameters"].items() if b["status"] != "EQUAL"})


# ---------------------------------------------------------------- simulation through the pinned bench (groups S-H1, S-H2, S-C1, S-C2, S-B)
def s1_suite():
    import pe2_s1
    return {s["id"]: s for s in pe2_s1.suite()}


def baseline(stage):
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results", stage, "ledger.jsonl"))]
    st = {(e["id"], e["key"]) for e in L if e["event"] == "planned" and e["kind"] == "sim" and e.get("run_kind") == "study"}
    return {e["name"]: e for e in L if e["event"] == "result" and (e["id"], e["key"]) in st}


KIND = {"S-H1": "tied", "S-H2": "tied", "S-C2": "tied", "S-B": "auto"}


def legacy_run(led, p, name, S, refs):
    kind = KIND.get(p["group"]) or ("orig" if p["name"].startswith("c1o_") else "tied"); w, cfg = p["W"], p["config"]; run = dict(S[p["workload"]]); run["cyc"] = True
    src, deriv = variant(kind, w); tag = f"{kind}_w{w}_{cfg.lower()}_{run['R']}x{run['C']}x{run['KMAX']}_f{run.get('F', 4)}"
    srcs = [os.path.join(V.SNAP, q) for q in ("rtl/matrix/mx_feed.v", "rtl/matrix/mx_cell.v", "rtl/matrix/win2f32.v", "rtl/epilogue/drain_fwd.v", "legacy/tb/mx/tb_mxs.sv", "legacy/tb/p51.py", "legacy/model/aixv2/numerics.py",
                                              "rtl/matrix/mx_stream.v")] + [src, MON, os.path.join(ROOT, "tools", "pe2_s3.py"), os.path.join(ROOT, CP.MAP_FILE_S3)] + ([ENGR] if kind != "orig" else []) + ([AUTO] if kind == "auto" else [])
    m = V.manifest(STAGE, "sim__" + name, srcs, dict(run={k: run[k] for k in ("id", "R", "C", "KMAX", "opts", "seed")}, F=run.get("F", 4), configuration=CFG, workload=run["workload"], W=w, baseline=cfg, feed=FEED[cfg],
                                                    engine_source=deriv, group=p["group"]), f"python3 tools/pe2_s3.py sim {name}", out=os.path.join(RES, "manifests"))
    try:
        lab, h, pb = provenance(tag, run, kind, w, cfg, src)
    except CP.Refused as e:
        rid = led.plan("sim", m["key"], 1, dict(name=name, group=p["group"], manifest=m["name"], config_label="REFUSED", config_hash="-"))
        led.result(rid, m["key"], "REFUSED: CONFIGURATION", 1, dict(name=name, reasons=str(e)[-900:])); return "REFUSED: CONFIGURATION", str(e)[-300:]
    except Exception as e:
        rid = led.plan("sim", m["key"], 1, dict(name=name, group=p["group"], manifest=m["name"], config_label="NONE: no read-back", config_hash="-"))
        led.result(rid, m["key"], "ERROR", 1, dict(name=name, error=f"{type(e).__name__}: {e}"[-1500:])); return "ERROR", str(e)[-1200:]
    rid = led.plan("sim", m["key"], 1, dict(name=name, group=p["group"], manifest=m["name"], config_label=lab, config_hash=h, baseline=cfg, W=w, design=p["design"], read_back=pb, tool_version=CP.VERSION))
    r = child(dict(what="run", run=run, feed=FEED[cfg], stream_src=src, work=os.path.join(BUILD, "sim", tag), mdir=os.path.join(BUILD, "obj", "obj_" + tag)))
    if "error" in r:
        led.result(rid, m["key"], "ERROR", 1, dict(name=name, error=r["error"][-2000:])); return "ERROR", r["error"][-1500:]
    ref = refs(p); diff = None if ref is None else [k for k in CMP if r.get(k) != ref.get(k)]; obs = r.get("obs", {}); why = []
    if not (r["ok"] and not r["errors"]):
        out = "FAIL"; why.append("bench: " + "; ".join(r["errors"][:3]))
    elif ref is not None and diff:
        out = "MISMATCH"; why.append("differs from the reference record in: " + ", ".join(diff))
    elif ref is None and p["group"] in ("S-H1", "S-H2", "S-C2") or (p["name"].startswith("c1r_") and ref is None):
        out = "ERROR"; why.append("no reference record to compare with")
    else:
        out = "PASS"
    if out == "PASS" and (obs.get("mon_negdef") or obs.get("mon_accdom")):
        out = "FAIL"; why.append(f"monitor: negative deficit {obs.get('mon_negdef')}, accumulator outside the 48-bit domain {obs.get('mon_accdom')}")
    if out == "PASS" and p["group"] == "S-B":
        if obs.get("ob_cf_refused") or obs.get("ob_st_refused") or obs.get("ob_lc_fail") or not obs.get("ob_ref_jobs"):
            out = "FAIL"; why.append(f"auto-reference: refused actions {obs.get('ob_cf_refused')}, refused starts {obs.get('ob_st_refused')}, failed launch checks {obs.get('ob_lc_fail')}, jobs with references {obs.get('ob_ref_jobs')}")
    if out == "PASS" and kind == "tied" and (obs.get("ob_ref_jobs") or obs.get("ob_cf_ok") or obs.get("ob_cf_refused") or obs.get("ob_st_refused")):
        out = "FAIL"; why.append("tied-off build saw refinement activity")
    led.result(rid, m["key"], out, 1, dict(name=name, differs_from_reference=diff, reference=p["reference"], why=why, **r)); return out, "; ".join(why) + f" wall {r.get('wall')} obs {json.dumps(obs)[:500]}"


def sim(names, retry=False):
    import pe2_exec; pe2_exec.closed(STAGE)                         # docs/230 section 2, docs/231: the Stage 3 budgets have expired; this runner starts nothing any more
    led = V.Ledger(STAGE, BUDGET, os.path.join(RES, "ledger.jsonl")); P = {p["name"]: p for p in PL.sim()}; S = None; s1b = s2b = None
    for n in names:
        p = P[n]; done = [e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "sim"]; name = n
        if retry:
            k = 2
            while f"{n}__r{k}" in done:
                k += 1
            name = f"{n}__r{k}"; assert n in done, "a retry needs a first run"
        elif n in done:
            print(n, "already run once"); continue
        if p["bench"].startswith("legacy"):
            S = S or s1_suite(); s1b = s1b or baseline("pe2_s1"); s2b = s2b or baseline("pe2_s2")
            def refs(p):
                if p["group"] == "S-H1": return s1b.get(p["workload"])
                if p["group"] == "S-H2": return s2b.get("a_" + p["workload"])
                if p["group"] == "S-C2" or p["name"].startswith("c1r_"):
                    mine = [e for e in led.lines() if e["event"] == "result" and e["name"].split("__")[0] == "c1o_" + p["workload"] and e["outcome"] == "PASS"]
                    return mine[-1] if mine else None
                return None
            out, info = legacy_run(led, p, name, S, refs)
        else:
            import pe2_s3_directed as D
            out, info = D.run(led, p, name)
        print(name, out, info[:900], flush=True)
        if out not in ("PASS", "OBSERVED"):                         # FAIL-FAST (added after 43 runs of one batch were lost to one defect of verification code, 2026-12-18): a batch stops at its first run that is not a pass
            print("BATCH STOPPED at", name, "- the remaining names were not started"); break
    print("simulation runs used:", led.used("sim"), "of", BUDGET["sim"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "_child":
        _child(json.loads(a[1]))
    elif a[0] == "sim":
        sim(a[1:])
    elif a[0] == "sim-retry":
        sim(a[1:], retry=True)
