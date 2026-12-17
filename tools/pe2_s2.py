#!/usr/bin/env python3
"""PE-2 stage 2: accumulator widening W = 48 against W = 56 at S = 24, an isolated and reversible feasibility investigation (docs/137 items 5 to 7;
preregistration docs/139). The engine sources are the pinned, UNMODIFIED files of the read-only snapshot; nothing under rtl/ is written or changed.

    python3 tools/pe2_s2.py list                       the preregistered matrices -> results/pe2_s2/plan.json
    python3 tools/pe2_s2.py sim [ids...]               simulation runs (each once; ledgered; budget 64 runs)
    python3 tools/pe2_s2.py formal [names...]          formal checks (ledgered; budget 4 solver-hours; a timeout is never rerun)
    python3 tools/pe2_s2.py cone                       structural control-cone lemma (Yosys elaboration; its seconds are charged to the solver budget)
    python3 tools/pe2_s2.py synth [jobs...]            synthesis runs (ledgered; budget 12 runs)
    python3 tools/pe2_s2.py paths [jobs...]            gate-level path classes from the saved netlists (post-processing; no run)
    python3 tools/pe2_s2.py dev-sim <id> | dev-formal <name> <depth> <timeout>      development runs: LEDGERED AND COUNTED

How W = 56 reaches the engine. Formal and synthesis: the unmodified modules are instantiated with the parameter W. Simulation: the pinned bench
legacy/tb/mx/tb_mxs.sv does not pass W, so the engine source of the W = 56 builds is a GENERATED copy of the snapshot's rtl/matrix/mx_stream.v in which
the default `parameter W = 48` is replaced by `parameter W = 56` (exactly one substitution, checked; build/pe2_s2/src/; its sha256 and the original's are
in every manifest). mx_cell.v and win2f32.v are the snapshot's files: mx_stream passes W to both."""
import hashlib, json, os, re, subprocess, sys, threading, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT, os.path.join(ROOT, "synth")]
import vinfra as V  # noqa: E402
STAGE = "pe2_s2"
RES = os.path.join(ROOT, "results", STAGE)
BUILD = os.path.join(ROOT, "build", STAGE)
BUDGET = dict(sim=64, formal=4 * 3600, synth=12)
CFG = "full_streaming"
S1 = os.path.join(ROOT, "results", "pe2_s1")
SIM_SOURCES = ["rtl/matrix/mx_stream.v", "rtl/matrix/mx_feed.v", "rtl/matrix/mx_cell.v", "rtl/matrix/win2f32.v", "rtl/epilogue/drain_fwd.v", "legacy/tb/mx/tb_mxs.sv", "legacy/tb/p51.py", "legacy/model/aixv2/numerics.py"]
SNAPR = "build/pin_pe1_5/rtl/matrix/"
SYNTH_TIMEOUT, SYNTH_RSS_GB = 7200, 20

# ------------------------------------------------------------------ simulation
EDGE = {"e1_max_positive": "every product +255 x 255 at zero deficit: 128 terms, the accumulator ends at 65,025 x 2^31 (just below 2^47)",
        "e2_max_negative": "the same with negative products: the accumulator ends just above -2^47",
        "e3_largest_finite": "every operand the largest finite BF16 (0x7F7F): the conversion overflows to infinity",
        "e4_max_cancelling": "products of the largest magnitude with random signs: cancellation at the top of the window"}


def w56_source():
    src = os.path.join(V.SNAP, "rtl", "matrix", "mx_stream.v"); t = open(src).read()
    assert t.count("parameter W = 48") == 1
    d = os.path.join(BUILD, "src"); os.makedirs(d, exist_ok=True); p = os.path.join(d, "mx_stream.v"); new = t.replace("parameter W = 48", "parameter W = 56")
    if not os.path.exists(p) or open(p).read() != new:
        open(p, "w").write(new)
    return p, dict(original_sha256=V.sha(src), derived_sha256=V.sha(p), substitution="parameter W = 48 -> parameter W = 56", occurrences=1,
                   differing_lines=sum(1 for a, b in zip(t.splitlines(), new.splitlines()) if a != b))


def child(payload):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_child", json.dumps(payload)], capture_output=True, text=True, cwd=V.SNAP)
    for l in r.stdout.splitlines()[::-1]:
        if l.startswith("@@"):
            return json.loads(l[2:])
    return dict(error=(r.stdout + r.stderr)[-1500:])


def _child(x):
    sys.path.insert(0, os.path.join(V.SNAP, "legacy", "tb"))
    import numpy as np
    import p51
    run = x["run"]; work = x["work"]; os.makedirs(work, exist_ok=True); os.makedirs(x["obj"], exist_ok=True)
    if x.get("edge"):                                       # directed operands of the edge runs: the generator's BF16 conversion is replaced, nothing else
        e = x["edge"]; rng = np.random.default_rng(7)

        def conv(v):
            a_block = v.shape[1] == run["KMAX"] and v.shape[0] <= run["R"]            # A blocks are m x k, B blocks k x n
            if e == "e3_largest_finite":
                return np.full(v.shape, 0x7F7F, np.uint16)
            if e == "e1_max_positive" or a_block:
                return np.full(v.shape, 0x3FFF, np.uint16)
            if e == "e2_max_negative":
                return np.full(v.shape, 0xBFFF, np.uint16)
            return np.where(rng.random(v.shape) < 0.5, 0x3FFF, 0xBFFF).astype(np.uint16)
        p51.f32_to_bf16 = conv
    w = x["W"]; tag = f"w{w}_{run['R']}x{run['C']}x{run['KMAX']}_f{run.get('F', 4)}"
    exe = p51.build(run["R"], run["C"], run["KMAX"], p51.CONFIGS[CFG], run.get("F", 4), mdir=os.path.join(x["obj"], "obj_" + tag), stream_src=x.get("stream_src"))
    r = p51.run_one(run, CFG, work, exe=exe)
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
    pfx = os.path.join(work, f"{run['id']}.{CFG}")
    print("@@" + json.dumps(dict(ok=r["ok"], errors=r["errors"], cnt=r["cnt"], wall=r["wall"], overflow=r["wl"].get("overflow"), jobs=len(r["wl"].get("jobs", [])),
                                 sha_events=h(pfx + ".ev"), sha_cycles=h(pfx + ".cyc"), sha_vectors=h(os.path.join(work, run["id"] + ".vec")), sim_cmd=r["sim_cmd"])))


def s1_suite():
    import pe2_s1
    return {s["id"]: s for s in pe2_s1.suite()}


def s1_baseline():
    L = [json.loads(l) for l in open(os.path.join(S1, "ledger.jsonl"))]
    st = {(e["id"], e["key"]) for e in L if e["event"] == "planned" and e["kind"] == "sim" and e.get("run_kind") == "study"}
    return {e["name"]: e for e in L if e["event"] == "result" and (e["id"], e["key"]) in st}


def edge_run(name, w):
    wl = dict(seed=71, segs=[dict(full=1, parts={"0": [dict(count=3, m=8, k=128, n=8, res="fresh")]})])
    return dict(id=f"{name}_w{w}", R=8, C=8, KMAX=128, F=4, workload=wl, opts={}, seed=1, cyc=True)


def sim_plan():
    P = [dict(id=f"a_{n}", block="T2-A", W=56, base=n, compare="stage 1 record of the same run at W = 48") for n in json.load(open(os.path.join(S1, "plan.json")))["simulation"] for n in [n["id"]]]
    for e in EDGE:
        P.append(dict(id=f"b_{e}_w48", block="T2-B", W=48, edge=e, compare="the reference model (bench)"))
        P.append(dict(id=f"b_{e}_w56", block="T2-B", W=56, edge=e, compare=f"b_{e}_w48 of this stage"))
    return P


CMP = ("ok", "errors", "cnt", "sha_events", "sha_cycles", "sha_vectors")


def sim(ids, kind="study"):
    led = V.Ledger(STAGE, BUDGET); P = {p["id"]: p for p in sim_plan()}; S = s1_suite(); base = s1_baseline()
    src56, deriv = w56_source()
    done = {e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "sim" and e.get("run_kind") == "study"}
    for i in (ids or list(P)):
        p = P[i]
        if kind == "study" and i in done:
            continue
        run = dict(S[p["base"]]) if "base" in p else edge_run(p["edge"], p["W"])
        srcs = [os.path.join(V.SNAP, q) for q in SIM_SOURCES] + ([src56] if p["W"] == 56 else [])
        m = V.manifest(STAGE, "sim__" + i + ("" if kind == "study" else "__dev"), srcs, dict(run={k: run[k] for k in ("id", "R", "C", "KMAX", "opts", "seed")}, F=run.get("F", 4), configuration=CFG, workload=run["workload"],
                       W=p["W"], S=24, edge=p.get("edge"), w56_derivation=deriv if p["W"] == 56 else None), f"python3 tools/pe2_s2.py sim {i}")
        rid = led.plan("sim", m["key"], 1, dict(name=i, run_kind=kind, manifest=m["name"], W=p["W"], block=p["block"]))
        r = child(dict(run=run, W=p["W"], edge=p.get("edge"), stream_src=src56 if p["W"] == 56 else None, work=os.path.join(BUILD, "sim", kind, f"w{p['W']}"), obj=os.path.join(BUILD, "obj")))
        if "error" in r:
            out, diff = "ERROR", None
        else:
            if "base" in p:
                ref = base[p["base"]]
            else:
                rr = {e["name"]: e for e in led.lines() if e["event"] == "result"}; ref = rr.get(i.replace("_w56", "_w48")) if p["W"] == 56 else None
            diff = None if ref is None else [k for k in CMP if r.get(k) != ref.get(k)]
            out = "FAIL" if not (r["ok"] and not r["errors"]) else "MISMATCH" if diff else "PASS"
            if p["W"] == 56 and ref is None:
                out = "ERROR"; r["error"] = "no baseline record to compare with"
        led.result(rid, m["key"], out, 1, dict(name=i, W=p["W"], differs_from_baseline=diff, **r))
        print(i, out, diff, r.get("wall"), (r.get("error") or "")[-300:], flush=True)


# ------------------------------------------------------------------ formal
PROV_RST = {"a_reset": "harness: reset in the first cycle (S2_RST_FREE: and again at any time)"}
PROV_SHAPE = {"a_shape0": "the engine's job contract: 1 <= m <= R (FULL) or R/2 (SPLIT), 1 <= k <= KMAX, 1 <= n <= C (as in stage 1, docs/132)", "a_shape1": "the same contract for partition 1"}
PROV_TERMS = {"a_terms": "the engine's job contract K <= KMAX <= 128: at most 128 terms between two `first` (S2_B56: at most 32,768, the CANDIDATE product length of docs/125; a capacity hypothesis, not an approved contract)"}


def formal_plan():
    f = lambda name, top, srcs, mode, depth, timeout, a, u, c, prov, defines=(), want=None, post=None: dict(
        name=name, top=top, sources=[f"formal/pe2_s2/{top}.sv"] + [SNAPR + s for s in srcs], params={}, defines=list(defines), mode=mode, depth=depth, timeout=timeout,
        expect=dict(asserts=a, assumes=u, covers=c), provenance=prov, **({"want": want} if want else {}), **({"post_prep": post} if post else {}))
    cell = ["mx_cell.v"]; eng = ["mx_stream.v", "mx_cell.v", "win2f32.v"]; mrg = ["flatten", "opt_merge", "opt_clean"]
    pc = dict(PROV_RST, **PROV_TERMS); pm = dict(PROV_RST, **PROV_SHAPE)
    return [f("conv_equiv", "conv_eq", ["win2f32.v"], "bmc", 1, 1200, 1, 0, 4, {}),
            f("conv_cover", "conv_eq", ["win2f32.v"], "cover", 1, 300, 1, 0, 4, {}),
            f("conv_canary", "conv_eq", ["win2f32.v"], "bmc", 1, 300, 2, 0, 4, {}, ["S2_CANARY"], "FAIL"),
            f("cell_base", "cell_eq", cell, "bmc", 6, 300, 5, 2, 3, pc, post=mrg),
            f("cell_induction", "cell_eq", cell, "induction", 1, 600, 5, 2, 3, pc, post=mrg),
            f("cell_cover", "cell_eq", cell, "cover", 6, 300, 5, 2, 3, pc, post=mrg),
            f("cell_canary", "cell_eq", cell, "bmc", 6, 300, 6, 2, 3, pc, ["S2_CANARY"], "FAIL", post=mrg),
            f("bound56_base", "cell_eq", cell, "bmc", 6, 300, 2, 2, 2, pc, ["S2_B56"]),
            f("bound56_induction", "cell_eq", cell, "induction", 1, 600, 2, 2, 2, pc, ["S2_B56"]),
            f("miter_bmc_d12", "mxs_eq", eng, "bmc", 12, 3600, 9, 3, 4, pm),
            f("miter_cover_d12", "mxs_eq", eng, "cover", 12, 900, 9, 3, 4, pm),
            f("miter_canary", "mxs_eq", eng, "bmc", 12, 600, 10, 3, 4, pm, ["S2_CANARY"], "FAIL"),
            f("miter_rst_bmc_d10", "mxs_eq", eng, "bmc", 10, 3600, 9, 3, 5, pm, ["S2_RST_FREE"])]


def formal_contingency():
    """docs/145 amendment A-2 (recorded before execution): the two induction checks again at k = 2, after the preregistered k = 1 checks were NOT ESTABLISHED.
    Not part of plan.json; the k = 1 records stay."""
    P = {f["name"]: f for f in formal_plan()}
    return [dict(P[n], name=n + "_k2", depth=2) for n in ("cell_induction", "bound56_induction")]


def formal(names, dev=None):
    led = V.Ledger(STAGE, BUDGET)
    done = {e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "formal"}
    for f in formal_plan() + [c for c in formal_contingency() if c["name"] in names]:
        if names and f["name"] not in names:
            continue
        if dev:
            f = dict(f, name=f["name"] + f"__dev_d{dev[0]}", depth=dev[0], timeout=dev[1])
        elif f["name"] in done:
            continue
        r = V.formal_check(led, f)
        print(f["name"], r["outcome"], r.get("seconds"), r.get("findings") or r.get("asserts_failed") or r.get("covers_unreached") or (r.get("error") or "")[-400:] or "", flush=True)


CTRL = ["ready", "busy", "done", "mode", "out_valid", "out_row", "out_last", "out_tag", "out1_row", "out1_last", "out1_tag", "a_use", "b_use"]
DATA = ["acc", "a_sel", "out_data", "out1_data"]


def cone():
    """Structural lemma: at both widths the transitive fan-in cone of every CONTROL output of mx_stream (through registers) contains no accumulator,
    read-out selection or converter signal, and the cone has the same public signals and the same cell-type counts at W = 48 and at W = 56."""
    led = V.Ledger(STAGE, BUDGET); work = os.path.join(BUILD, "cone"); os.makedirs(work, exist_ok=True)
    srcs = [os.path.join(ROOT, SNAPR + s) for s in ("mx_stream.v", "mx_cell.v", "win2f32.v")]
    m = V.manifest(STAGE, "formal__control_cone", srcs, dict(control_outputs=CTRL, widths=[48, 56], R=4, C=4, KMAX=4), "python3 tools/pe2_s2.py cone")
    rid = led.plan("formal", m["key"], 300, dict(name="control_cone", manifest=m["name"], mode="structural", depth=0)); t0 = time.time(); out = {}
    try:
        for w in (48, 56):
            sel = " ".join("o:" + c for c in CTRL); f = {k: os.path.join(work, f"{k}_{w}.txt") for k in ("wires", "cells", "data", "all")}
            ys = "".join(f"read_verilog -sv {p}\n" for p in srcs) + f"chparam -set W {w} -set R 4 -set C 4 -set KMAX 4 -set RW 3 -set CW 3 -set KW 3 -set TW 4 mx_stream\nhierarchy -top mx_stream\nproc\nflatten\nopt_clean\n" \
                f"select -set cone {sel} %ci*\n" f"tee -q -o {f['wires']} select -list @cone w:* %i\n" f"tee -q -o {f['cells']} stat @cone\n" \
                f"tee -q -o {f['data']} select -list @cone " + " ".join(f"w:*{d}*" for d in DATA) + " %u %i\n" f"tee -q -o {f['all']} select -count c:*\n"
            open(os.path.join(work, f"run_{w}.ys"), "w").write(ys)
            r = subprocess.run(["yosys", "-q", "-s", os.path.join(work, f"run_{w}.ys")], capture_output=True, text=True, cwd=ROOT, timeout=300)
            if r.returncode:
                raise V.InfraError((r.stdout + r.stderr)[-800:])
            rd = lambda p: [l.strip() for l in open(p) if l.strip()] if os.path.exists(p) else []
            st = open(f["cells"]).read()
            out[w] = dict(public_wires=sorted(x.split("/")[-1] for x in rd(f["wires"]) if "$" not in x), auto_wires=sum(1 for x in rd(f["wires"]) if "$" in x), data_signals_in_cone=rd(f["data"]),
                          cell_types={a: int(n) for n, a in re.findall(r"^\s+(\d+)\s+(\$\w+)\s*$", st, re.M)}, design_cells=open(f["all"]).read().strip()[-60:])
    except (V.InfraError, subprocess.TimeoutExpired) as e:
        led.result(rid, m["key"], "ERROR", round(time.time() - t0, 1), dict(name="control_cone", error=str(e)[-600:])); print("control_cone ERROR", str(e)[-600:]); return
    ok = not out[48]["data_signals_in_cone"] and not out[56]["data_signals_in_cone"] and out[48]["public_wires"] == out[56]["public_wires"] and out[48]["cell_types"] == out[56]["cell_types"] and len(out[48]["public_wires"]) > 20
    led.result(rid, m["key"], "ESTABLISHED" if ok else "NOT ESTABLISHED", round(time.time() - t0, 1), dict(name="control_cone", solver_status="structural (Yosys select; no solver)",
               cone={str(w): dict(public_wires=len(o["public_wires"]), auto_wires=o["auto_wires"], cells=sum(o["cell_types"].values()), cell_types=o["cell_types"], data_signals_in_cone=o["data_signals_in_cone"][:10], design=o["design_cells"]) for w, o in out.items()},
               same_public_wires=out[48]["public_wires"] == out[56]["public_wires"], same_cell_types=out[48]["cell_types"] == out[56]["cell_types"]))
    print("control_cone", "ESTABLISHED" if ok else "NOT ESTABLISHED", {w: (len(o["public_wires"]), sum(o["cell_types"].values()), o["data_signals_in_cone"][:4]) for w, o in out.items()})



def cone_post():
    """POST-PROCESSING of the files saved by cone() (no run, no ledger line; the recorded outcome of `control_cone` is not changed). cone() has two defects: it drops every wire as non-public because the
    flattened module's own name contains `$`, and its data selection (`@cone w:*a* w:*b* ... %u %i`) unites only the last two patterns before intersecting, so the list it stored is not the intersection.
    Here the saved wire list of the cone is read again with the module prefix removed, and the data names are matched on it directly."""
    work = os.path.join(BUILD, "cone"); out = {}
    for w in (48, 56):
        f = os.path.join(work, f"wires_{w}.txt"); names = [l.strip().split("mx_stream/", 1)[-1] for l in open(f) if l.strip()]; pub = sorted(n for n in names if not n.startswith("$"))
        out[str(w)] = dict(wires_file_sha256=V.sha(f), wires=len(names), public_wires=pub, data_named_public_wires=[n for n in pub if any(d in n for d in DATA)],
                           cell_stat_sha256=V.sha(os.path.join(work, f"cells_{w}.txt")), script_sha256=V.sha(os.path.join(work, f"run_{w}.ys")))
    out["same_public_wires"] = out["48"]["public_wires"] == out["56"]["public_wires"]; out["data_patterns"] = DATA; out["control_outputs"] = CTRL
    out["note"] = "post-processing of build/pe2_s2/cone/wires_{48,56}.txt as written by the recorded run (ledger name control_cone); not a preregistered check"
    json.dump(out, open(os.path.join(ROOT, "results", STAGE, "cone_post.json"), "w"), indent=1, sort_keys=True)
    print({w: (len(out[w]["public_wires"]), out[w]["data_named_public_wires"]) for w in ("48", "56")}, "same:", out["same_public_wires"])


def eng64_stat():
    """POST-PROCESSING (no run): the final `stat` block of the 64 x 64 logs, verbatim. At this size Yosys prints large counts in scientific notation, which synth_one() does not parse (docs/145 section 6)."""
    out = {}
    for n in ("eng64_w48", "eng64_w56", "eng64_w48_rep"):
        log = os.path.join(BUILD, "synth", n, "yosys.log")
        if not os.path.exists(log):
            continue
        t = open(log, errors="replace").read(); i = t.rfind("Printing statistics")
        if i < 0 or "End of script" not in t:
            out[n] = dict(log_sha256=V.sha(log), complete=False); continue
        tail = t[i:]; g = lambda pat: (re.search(pat, tail, re.M) or [None, None])[1]
        out[n] = dict(log_sha256=V.sha(log), complete=True, cells_printed=g(r"^\s+(\S+) cells$"), nand_printed=g(r"^\s+(\S+)\s+\$_NAND_\s*$"), not_printed=g(r"^\s+(\S+)\s+\$_NOT_\s*$"),
                      ff=sum(int(x) for x in re.findall(r"^\s+(\d+)\s+\$_DFF\w*_\s*$", tail, re.M)), stat_lines=[l.rstrip() for l in tail.splitlines() if re.match(r"^\s+\S+\s+(cells|\$_\w+_|wires|wire bits)\s*$", l)])
    json.dump(out, open(os.path.join(ROOT, "results", STAGE, "eng64_stat.json"), "w"), indent=1, sort_keys=True); print(json.dumps(out)[:900])

# ------------------------------------------------------------------ synthesis
def eng(r, k=128):
    lg = lambda x: x.bit_length() - 1
    return dict(R=r, C=r, KMAX=k, RW=lg(r) + 1, CW=lg(r) + 1, KW=lg(k) + 1, NC=2)


def synth_plan():
    J = []
    for w in (48, 56):
        J += [dict(name=f"cell_w{w}", top="mx_cell", sources=["mx_cell.v"], params=dict(W=w), scale="one cell", json=True, group="matched"),
              dict(name=f"eng8_w{w}", top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=dict(eng(8), W=w), scale="8 x 8, KMAX 128", json=True, group="matched"),
              dict(name=f"eng16_w{w}", top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=dict(eng(16), W=w), scale="16 x 16, KMAX 128", json=True, group="matched"),
              dict(name=f"eng64_w{w}", top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=dict(eng(64), W=w), scale="64 x 64, KMAX 128", json=False, group="matched"),
              dict(name=f"conv_w{w}", top="win2f32", sources=["win2f32.v"], params=dict(W=w), scale="one converter", json=True, group="diagnostic"),
              dict(name=f"eng64k16_w{w}", top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=dict(eng(64, 16), W=w), scale="64 x 64, KMAX 16", json=False, group="contingency")]
    # amendment A-3 (docs/145 section 6): contingency (b) of docs/139 section 4, ONE repetition of the 64 x 64 W = 48 run that ended in a tool failure; identical job, new name, the failed record stays
    J += [dict(name="eng64_w48_rep", top="mx_stream", sources=["mx_stream.v", "mx_cell.v", "win2f32.v"], params=dict(eng(64), W=48), scale="64 x 64, KMAX 128", json=False, group="contingency-b")]
    return sorted(J, key=lambda j: ("cell", "conv", "eng8_", "eng16", "eng64_", "eng64k").index(next(p for p in ("cell", "conv", "eng8_", "eng16", "eng64_", "eng64k") if j["name"].startswith(p))))


GEW = {"$_AND_": 1.33, "$_OR_": 1.33, "$_NOR_": 1.0, "$_ANDNOT_": 1.33, "$_ORNOT_": 1.33, "$_XOR_": 2.33, "$_XNOR_": 2.33, "$_MUX_": 2.33}


def synth_one(job, srcroot=None, work=None):
    """the repository's generic flow (synth/aix_arch_synth.py run(), parameters applied as synth/run.py does), with the log and, for the smaller jobs, the mapped netlist kept"""
    import run as SR
    work = work or os.path.join(BUILD, "synth", job["name"]); os.makedirs(work, exist_ok=True); paths = []
    for s in job["sources"]:
        text, _ = SR.apply_params(open(os.path.join(srcroot or os.path.join(ROOT, SNAPR), s)).read(), job["params"])
        p = os.path.join(work, s); open(p, "w").write(text); paths.append(p)
    reads = "\n".join(f"read_verilog -sv {q}" for q in paths); top = job["top"]; js = os.path.join(work, "netlist.json")
    script = f"{reads}\nhierarchy -top {top}\nproc\nflatten\nsynth -top {top}\nabc -g NAND\nopt_clean\nltp -noff\nstat\n" + (f"write_json {js}\n" if job.get("json") else "")
    open(os.path.join(work, "run.ys"), "w").write(script); log = os.path.join(work, "yosys.log"); t0 = time.time(); peak = [0]; why = [None]
    with open(log, "w") as lf:
        pr = subprocess.Popen(["yosys", "-s", os.path.join(work, "run.ys")], stdout=lf, stderr=subprocess.STDOUT, cwd=work)

        def watch():
            while pr.poll() is None:
                try:
                    rss = int(subprocess.run(["ps", "-o", "rss=", "-p", str(pr.pid)], capture_output=True, text=True).stdout.strip() or 0) / 1048576
                except ValueError:
                    rss = 0
                peak[0] = max(peak[0], rss)
                if rss > SYNTH_RSS_GB:
                    why[0] = f"resident memory above {SYNTH_RSS_GB} GB"; pr.kill()
                elif time.time() - t0 > SYNTH_TIMEOUT:
                    why[0] = f"timeout {SYNTH_TIMEOUT} s"; pr.kill()
                time.sleep(2)
        th = threading.Thread(target=watch); th.start(); pr.wait(); th.join()
    sec = round(time.time() - t0, 1); out = open(log, errors="replace").read()
    last_pass = (re.findall(r"^\d+(?:\.\d+)*\. (?:Executing|Printing) .*$", out, re.M) or [""])[-1]
    if why[0]:
        return dict(outcome="INCOMPLETE", reason=why[0], seconds=sec, peak_rss_gb=round(peak[0], 2), last_pass=last_pass[:120])
    if pr.returncode:
        return dict(outcome="ERROR", returncode=pr.returncode, reason=([l for l in out.splitlines() if "ERROR" in l] or ["yosys failed"])[-1][:300], seconds=sec, peak_rss_gb=round(peak[0], 2), last_pass=last_pass[:120])
    tail = out[out.rfind("Printing statistics"):]
    cells = {m.group(2): int(m.group(1)) for m in re.finditer(r"^\s+(\d+)\s+(\$_\w+_)\s*$", tail, re.M)}
    ff = sum(v for k, v in cells.items() if "DFF" in k); comb = {k: v for k, v in cells.items() if "DFF" not in k}
    ge_comb = sum((1.0 if k == "$_NAND_" else 0.67 if k == "$_NOT_" else GEW.get(k, 1.5)) * v for k, v in comb.items())
    m = re.search(r"Longest topological path in .* \(length=(\d+)\):\n((?:.*\n)*?)\n", out)
    pl = [l.strip() for l in (m.group(2).splitlines() if m else [])]
    return dict(outcome="DONE", seconds=sec, peak_rss_gb=round(peak[0], 2), cells=cells, ff=ff, comb_cells=sum(comb.values()), nand2=cells.get("$_NAND_", 0), inv=cells.get("$_NOT_", 0), ge_comb=round(ge_comb),
                ge_high=round(ge_comb + 5.5 * ff), ge_low=round(ge_comb / 1.6 + 4.5 * ff), depth_nand2=int(m.group(1)) if m else None, ltp_start=pl[0][:160] if pl else None, ltp_end=pl[-1][:160] if pl else None,
                netlist_sha256=V.sha(js) if job.get("json") and os.path.exists(js) else None, log_sha256=V.sha(log),
                conflicting_drivers="conflicting drivers" in out or "onflicting with a constant" in out)


def synth(names):
    led = V.Ledger(STAGE, BUDGET); done = {e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "synth"}
    for j in synth_plan():
        if j["name"] not in names or j["name"] in done:
            continue
        m = V.manifest(STAGE, "synth__" + j["name"], [os.path.join(ROOT, SNAPR + s) for s in j["sources"]] + [os.path.join(ROOT, "synth", "run.py"), os.path.join(ROOT, "synth", "aix_arch_synth.py")],
                       dict(top=j["top"], params=j["params"], flow="read_verilog -sv; hierarchy -top; proc; flatten; synth -top; abc -g NAND; opt_clean; ltp -noff; stat", timeout=SYNTH_TIMEOUT, rss_limit_gb=SYNTH_RSS_GB), f"python3 tools/pe2_s2.py synth {j['name']}")
        rid = led.plan("synth", m["key"], 1, dict(name=j["name"], manifest=m["name"], group=j["group"], scale=j["scale"], W=j["params"]["W"]))
        r = synth_one(j); led.result(rid, m["key"], r.pop("outcome"), 1, dict(name=j["name"], W=j["params"]["W"], **r))
        print(j["name"], {k: r.get(k) for k in ("ff", "comb_cells", "depth_nand2", "seconds", "peak_rss_gb", "reason", "last_pass")}, flush=True)


# ------------------------------------------------------------------ gate-level path classes (post-processing of a saved netlist)
def paths_of(js):
    """Longest paths, in combinational cells (the unit of `ltp`), between classes of start and end points of the mapped netlist."""
    mod = next(iter(json.load(open(js))["modules"].values())); alias = {}
    for n, w in mod["netnames"].items():                     # a net of the flattened design has several names (the cell's `acc`, the engine's `acc_w`): classify by ALL of them
        for i, b in enumerate(w["bits"]):
            if isinstance(b, int):
                alias.setdefault(b, []).append((n, i))
    ACC = re.compile(r"(^|\.)acc$"); OPD = re.compile(r"(^|\.)(a_q|b_q|v_q|first_q)$|bufA|bufB")
    pref = lambda L: min(L, key=lambda x: (x[0].startswith("$"), not ACC.search(x[0]), not OPD.search(x[0]), len(x[0]), x[0]))
    name = {b: pref(L) for b, L in alias.items()}
    drv = {}; ffq = {}; ffd = []; indeg_src = set()
    for p, d in mod["ports"].items():
        if d["direction"] == "input":
            indeg_src.update(b for b in d["bits"] if isinstance(b, int))
    for c in mod["cells"].values():
        t = c["type"]
        if "DFF" in t:
            q = c["connections"]["Q"][0]; ffq[q] = True; ffd.append((q, [b for k, v in c["connections"].items() if k not in ("Q", "C") for b in v if isinstance(b, int)]))
        else:
            if not any(d == "output" for d in c["port_directions"].values()):          # $scopeinfo: names of the flattened hierarchy, no logic
                continue
            o = [k for k, d in c["port_directions"].items() if d == "output"][0]
            drv[c["connections"][o][0]] = [b for k, v in c["connections"].items() if k != o for b in v if isinstance(b, int)]
    cls = lambda b: "acc" if any(ACC.search(n) for n, _ in alias.get(b, [])) else "operand" if any(OPD.search(n) for n, _ in alias.get(b, [])) else "other"
    starts = {b: cls(b) for b in ffq}; starts.update({b: "input" for b in indeg_src})
    order = []; state = {}
    for root in list(drv):                                   # iterative topological order of the combinational cells
        if root in state:
            continue
        stack = [(root, iter(drv[root]))]; state[root] = 1
        while stack:
            b, it = stack[-1]
            for x in it:
                if x in drv and x not in state:
                    state[x] = 1; stack.append((x, iter(drv[x]))); break
            else:
                order.append(b); stack.pop()
    res = {}
    for sc in ("any", "acc", "operand", "input", "other"):
        dep = {}; frm = {}
        for b in order:
            best, src = None, None
            for x in drv[b]:
                if x in drv:
                    d, s0 = dep.get(x), frm.get(x)
                elif x in starts and (sc == "any" or starts[x] == sc):
                    d, s0 = 0, x
                else:
                    d, s0 = None, None
                if d is not None and (best is None or d > best):
                    best, src = d, s0
            if best is not None:
                dep[b] = best + 1; frm[b] = src
        ends = {}
        for q, ins in ffd:
            for x in ins:
                if x in dep:
                    e = cls(q); cur = ends.get(e)
                    if cur is None or dep[x] > cur[0]:
                        ends[e] = (dep[x], name.get(frm[x], ("?", 0)), name.get(q, ("?", 0)))
        for p, d in mod["ports"].items():
            if d["direction"] == "output":
                for b in d["bits"]:
                    if b in dep and (ends.get("output") is None or dep[b] > ends["output"][0]):
                        ends["output"] = (dep[b], name.get(frm[b], ("?", 0)), (p, d["bits"].index(b)))
        res[sc] = {e: dict(depth=v[0], start=f"{v[1][0]}[{v[1][1]}]", end=f"{v[2][0]}[{v[2][1]}]") for e, v in ends.items()}
    ffn = {}
    for q in ffq:
        ffn[cls(q)] = ffn.get(cls(q), 0) + 1
    return dict(paths=res, ff_by_class=ffn, comb_cells=len(drv))


def paths(names):
    out = os.path.join(RES, "paths.json"); doc = json.load(open(out)) if os.path.exists(out) else {}
    for j in synth_plan():
        js = os.path.join(BUILD, "synth", j["name"], "netlist.json")
        if j["name"] in names and os.path.exists(js):
            doc[j["name"]] = dict(netlist_sha256=V.sha(js), **paths_of(js)); json.dump(doc, open(out, "w"), indent=1, sort_keys=True)
            print(j["name"], {k: {e: v["depth"] for e, v in d.items()} for k, d in doc[j["name"]]["paths"].items()}, doc[j["name"]]["ff_by_class"], flush=True)


def plan():
    os.makedirs(RES, exist_ok=True); _, deriv = w56_source()
    json.dump(dict(what="stage 2: preregistered simulation runs, formal checks and synthesis runs, written before any stage 2 run", budget=BUDGET, configuration=CFG, w56_engine_source_for_simulation=deriv,
                   simulation=sim_plan(), edge_patterns=EDGE, formal=[{k: v for k, v in f.items() if k != "provenance"} for f in formal_plan()] + [dict(name="control_cone", mode="structural", timeout=300, control_outputs=CTRL, data_signals=DATA)],
                   assumption_provenance=dict(PROV_RST, **PROV_SHAPE, **PROV_TERMS), synthesis=synth_plan(), synthesis_limits=dict(timeout_seconds=SYNTH_TIMEOUT, resident_memory_gb=SYNTH_RSS_GB)), open(os.path.join(RES, "plan.json"), "w"), indent=1)
    print(len(sim_plan()), "simulation runs;", len(formal_plan()) + 1, "formal checks;", len(synth_plan()), "synthesis jobs (12 budgeted)")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "_child":
        _child(json.loads(a[1]))
    elif a[0] == "list":
        plan()
    elif a[0] == "sim":
        sim(a[1:])
    elif a[0] == "dev-sim":
        sim([a[1]], kind="dev")
    elif a[0] == "formal":
        formal(a[1:])
    elif a[0] == "dev-formal":
        formal([a[1]], dev=(int(a[2]), int(a[3])))
    elif a[0] == "eng64-stat":
        eng64_stat()
    elif a[0] == "cone-post":
        cone_post()
    elif a[0] == "cone":
        cone()
    elif a[0] == "synth":
        synth(a[1:])
    elif a[0] == "paths":
        paths(a[1:])
