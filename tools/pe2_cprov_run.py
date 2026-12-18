#!/usr/bin/env python3
"""The counted elaboration-only passes of the configuration-provenance work package (docs/201 section 4; docs/203 item 7: six passes, no solver, no simulation) and its acceptance dry run.

    python3 tools/pe2_cprov_run.py passes      the six passes, each once; evidence in results/pe2_cprov/pass_*.json; every attempt in results/pe2_cprov/attempts.jsonl
    python3 tools/pe2_cprov_run.py dryrun      from the recorded passes only (nothing elaborated): the configuration records and labels of the TW = 10 plan's three sizes"""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import cprov as CP, vinfra as V, pe2_pd as PD

OUT = os.path.join(ROOT, "results", "pe2_cprov"); ENG = "rtl/matrix/mx_stream.v"
SIZES = {"4x4k4": (4, 4, 4), "16x16k128": (16, 16, 128), "64x64k128": (64, 64, 128)}
lg = lambda x: (x - 1).bit_length() + 1


def plan_params(size, tw):
    """what a runner passes to the harness top, with the SOURCE of every value it sets. tw = None: every engine parameter the top names is taken from the candidate map.
    tw = 8: the value the earlier tools typed in (tools/pe2_fc.py line 20)."""
    r, c, k = SIZES[size]; cv = CP.candidate()["values"]["mx_stream"]; p = {}; intent = {}; dd = {}
    for name, val in (("R", r), ("C", c), ("KMAX", k), ("RW", lg(r)), ("CW", lg(c)), ("KW", lg(k))):
        p[name] = val
        if val == cv[name]:
            intent[name] = ("candidate", "equals the candidate value; taken through the parameter map")
        else:
            intent[name] = ("override", f"reduced size {size}"); dd[name] = f"declared reduced size {size}"
    if k != cv["KMAX"]:
        dd["AW"] = "module default AW = KMAX follows the declared reduced KMAX"
    for name in ("NC", "NCB", "CARB", "NBW"):
        p[name] = cv[name]; intent[name] = ("candidate", "taken through the parameter map")
    if tw is None:
        p["TW"] = cv["TW"]; intent["TW"] = ("candidate", "taken through the parameter map")
    else:
        p["TW"] = tw; intent["TW"] = ("override", "typed into the runner (as tools/pe2_fc.py line 20, CAND = dict(..., TW=8)); no plan entry declares it")
    return p, intent, dd


def one(name, size, tw):
    PD.instrumented(); p, intent, dd = plan_params(size, tw); reads = ["formal/pe2_fc/fc_top.sv", PD.INST, "formal/pe2_pd/stubs.sv"]
    res, script = CP.record_pass("yosys", name, lambda: CP.resolved_yosys(reads, "fc_top", p, ["PD_S1"]))
    assert len(res["mx_stream"]) == 1, res.keys()
    json.dump(dict(name=name, tool="yosys", top="fc_top", size=size, passed=p, intent=intent, declared_differences=dd, resolved=res["mx_stream"][0], all_modules={m: v for m, v in res.items()}, script=script,
                   sources={os.path.relpath(s, ROOT): CP.sha(s) for s in CP.sources_closure(reads)}, tools=V.tool_versions()), open(os.path.join(OUT, f"pass_{name}.json"), "w"), indent=1, sort_keys=True)
    return res["mx_stream"][0]


def sim(name, r, c, k):
    """the Stage 1 / Stage 2 simulation bench exactly as tools/pe2_s1.py builds it (legacy/tb/p51.py build(), configuration full_streaming), elaboration only"""
    leg = os.path.join(V.SNAP, "legacy"); sys.path.insert(0, os.path.join(leg, "tb")); import p51
    par = dict(R=r, C=c, KMAX=k, RW=p51._log2(r) + 1, CW=p51._log2(c) + 1, KW=p51._log2(k) + 1, OVL=2, F=4, FW=p51._log2(4 + 1))
    work = os.path.join(ROOT, "build", "pe2_cprov", "sim_" + name); os.makedirs(work, exist_ok=True)
    flags = [f for f in p51.VFLAGS if f not in ("--binary", "-j", "0", "-CFLAGS", "-std=gnu++20")]
    args = flags + ["-DMXS"] + [f"-G{a}={b}" for a, b in par.items()] + ["--Mdir", os.path.join(work, "obj"), "--top-module", "tb_mxs", "tb/mx/tb_mxs.sv"] + p51.SRC[2] + p51.COMMON
    res, cmd = CP.record_pass("verilator", name, lambda: CP.resolved_verilator(args, leg, os.path.join(work, "tree.json")))
    json.dump(dict(name=name, tool="verilator --json-only", top="tb_mxs", passed=par, resolved=res.get("mx_stream"), bench=res.get("tb_mxs"), modules=sorted(res), command=cmd, tools=V.tool_versions()),
              open(os.path.join(OUT, f"pass_{name}.json"), "w"), indent=1, sort_keys=True)
    return res.get("mx_stream")


def passes():
    raise SystemExit("the six passes of docs/208 were made on 2026-12-17 and are frozen (results/pe2_cprov/attempts.jsonl); the second authorization is `passes2`")
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (("tw8_4x4k4", lambda: one("tw8_4x4k4", "4x4k4", 8)), ("tw10_4x4k4", lambda: one("tw10_4x4k4", "4x4k4", None)), ("tw10_16x16k128", lambda: one("tw10_16x16k128", "16x16k128", None)),
                     ("tw10_64x64k128", lambda: one("tw10_64x64k128", "64x64k128", None)), ("sim_8x8k16", lambda: sim("sim_8x8k16", 8, 8, 16)), ("sim_64x64k128", lambda: sim("sim_64x64k128", 64, 64, 128))):
        if os.path.exists(os.path.join(OUT, f"pass_{name}.json")):
            print(name, "already recorded"); continue
        try:
            print(name, json.dumps(fn(), sort_keys=True)[:600], flush=True)
        except Exception as e:
            print(name, "FAILED", f"{type(e).__name__}: {e}"[-700:], flush=True)
            if name.startswith("tw"):
                break                 # added AFTER the counted run of 2026-12-17: in that run the loop went on after the first failure and spent passes 2 to 4 on the same defect (results/pe2_cprov/attempts.jsonl)
    print("passes used:", CP.passes_used(), "of", CP.PASS_LIMIT)


def dryrun():
    cand = CP.candidate(); decl = CP.declared_parameters(os.path.join(ROOT, ENG), "mx_stream"); out = {}
    for name in ("tw8_4x4k4", "tw10_4x4k4", "tw10_16x16k128", "tw10_64x64k128"):
        if not os.path.exists(os.path.join(OUT, f"pass_{name}.json")):
            out[name] = dict(outcome="NO READ-BACK: the counted elaboration attempt failed (results/pe2_cprov/attempts.jsonl); no configuration record, no label"); print(name, out[name]["outcome"]); continue
        d = json.load(open(os.path.join(OUT, f"pass_{name}.json")))
        try:
            rec = CP.consistency("mx_stream", d["resolved"], {a: tuple(b) for a, b in d["intent"].items()}, decl, cand, d["declared_differences"]); out[name] = dict(outcome="ACCEPTED", label=rec["label"], config_hash=rec["config_hash"], record=rec)
        except CP.Refused as e:
            out[name] = dict(outcome="REFUSED", reasons=e.record["refused"], label=e.record["label"], config_hash=e.record["config_hash"], record=e.record)
        print(name, out[name]["outcome"], out[name]["label"], out[name]["config_hash"], out[name].get("reasons", ""))
    for name in ("sim_8x8k16", "sim_64x64k128"):
        p = os.path.join(OUT, f"pass_{name}.json")
        if os.path.exists(p):
            d = json.load(open(p)); res = d["resolved"][0] if d["resolved"] else None
            local = sorted(set(res or {}) - set(decl)); res = {q: v for q, v in (res or {}).items() if q in decl} or None      # the simulator's tree also lists the module's local parameters (recorded, not compared)
            if res is None:
                out[name] = dict(outcome="NO READ-BACK"); print(name, "NO READ-BACK"); continue
            r, c, k = d["passed"]["R"], d["passed"]["C"], d["passed"]["KMAX"]; cv = cand["values"]["mx_stream"]
            dd = {q: "the bench run's size" for q in ("R", "C", "KMAX", "RW", "CW", "KW", "AW") if res.get(q) != cv[q]}
            try:
                rec = CP.consistency("mx_stream", res, {q: ("override", "set by the bench build (-G)") for q in ("R", "C", "KMAX", "RW", "CW", "KW")}, decl, cand, dd); out[name] = dict(outcome="ACCEPTED", label=rec["label"], config_hash=rec["config_hash"], record=rec, local_parameters_not_compared=local)
            except CP.Refused as e:
                out[name] = dict(outcome="REFUSED AS CANDIDATE", reasons=e.record["refused"], label=e.record["label"], config_hash=e.record["config_hash"], record=e.record, local_parameters_not_compared=local)
            print(name, out[name]["outcome"], out[name]["label"], out[name].get("reasons", ""))
    json.dump(out, open(os.path.join(OUT, "dryrun.json"), "w"), indent=1, sort_keys=True)


# ---------------------------------------------------------------- second authorization (docs/210 item 2): four passes, cumulative maximum ten; stop at the first unexpected failure
R2 = [("r2_tw8_4x4k4", "4x4k4", 8), ("r2_cand_4x4k4", "4x4k4", None), ("r2_cand_16x16k128", "16x16k128", None), ("r2_cand_64x64k128", "64x64k128", None)]      # new names: the names of the failed passes 1 to 4 are not reused
EXPECT_R2 = {"r2_tw8_4x4k4": dict(outcome="REFUSED", undeclared=["TW"], label_not="CANDIDATE", note="the negative control: TW = 8 typed in as the earlier tools did; must be refused on the ELABORATED value, with TW the only undeclared difference"),
             "r2_cand_4x4k4": dict(outcome="ACCEPTED", label="CANDIDATE-REDUCED(AW, C, CW, KMAX, KW, R, RW)"), "r2_cand_16x16k128": dict(outcome="ACCEPTED", label="CANDIDATE-REDUCED(C, CW, R, RW)"),
             "r2_cand_64x64k128": dict(outcome="ACCEPTED", label="CANDIDATE")}
MODS = {"mx_stream": "rtl/matrix/mx_stream.v", "mx_cell": "rtl/matrix/mx_cell.v", "win2f32": "rtl/matrix/win2f32.v"}


def evaluate(d):
    """from a recorded pass file only (nothing elaborated): the consistency record of the engine and of the two leaf modules, and whether it is the declared expectation"""
    cand = CP.candidate(); out = dict(name=d["name"], modules={}); exp = EXPECT_R2[d["name"]]; bad = []
    extra = sorted(set(d["all_modules"]) - set(MODS) - {d["top"]})
    if extra or sorted(set(MODS) - set(d["all_modules"])):
        bad.append(f"modules read back: unexpected {extra}, missing {sorted(set(MODS) - set(d['all_modules']))}")
    for mod, src in MODS.items():
        decl = CP.declared_parameters(os.path.join(ROOT, src), mod); vs = d["all_modules"].get(mod, [])
        if len(vs) != 1:
            bad.append(f"{mod}: {len(vs)} elaborated variants, one expected"); continue
        intent = {a: tuple(b) for a, b in d["intent"].items()} if mod == "mx_stream" else {}; dd = d["declared_differences"] if mod == "mx_stream" else {}
        try:
            rec = CP.consistency(mod, vs[0], intent, decl, cand, dd); out["modules"][mod] = dict(outcome="ACCEPTED", label=rec["label"], config_hash=rec["config_hash"], record=rec)
        except CP.Refused as e:
            out["modules"][mod] = dict(outcome="REFUSED", reasons=e.record["refused"], label=e.record["label"], config_hash=e.record["config_hash"], record=e.record)
    e_ = out["modules"].get("mx_stream")
    if e_:
        und = sorted(q for q, r in e_["record"]["parameters"].items() if r["status"] not in ("EQUAL", "DIFFERENT BY DECLARATION"))
        if e_["outcome"] != exp["outcome"] or ("label" in exp and e_["label"] != exp["label"]) or ("label_not" in exp and e_["label"].startswith(exp["label_not"])) or ("undeclared" in exp and (und != exp["undeclared"] or len(e_["reasons"]) != len(und))) or (exp["outcome"] == "ACCEPTED" and und):
            bad.append(f"mx_stream: {e_['outcome']} {e_['label']} undeclared {und}; expected {exp}")
    for mod in ("mx_cell", "win2f32"):
        if mod in out["modules"] and (out["modules"][mod]["outcome"], out["modules"][mod]["label"]) != ("ACCEPTED", "CANDIDATE"):
            bad.append(f"{mod}: {out['modules'][mod]['outcome']} {out['modules'][mod]['label']}")
    out["expected"] = exp; out["as_expected"] = not bad; out["unexpected"] = bad
    return out


def passes2():
    os.makedirs(OUT, exist_ok=True); json.dump(dict(passes=[n for n, _, _ in R2], expect=EXPECT_R2, tool_version=CP.VERSION, limit=CP.PASS_LIMIT, used_before=CP.passes_used()), open(os.path.join(OUT, "expect_r2.json"), "w"), indent=1, sort_keys=True) if not os.path.exists(os.path.join(OUT, "expect_r2.json")) else None
    for name, size, tw in R2:
        f = os.path.join(OUT, f"pass_{name}.json")
        if os.path.exists(f):
            print(name, "already recorded"); continue
        try:
            one(name, size, tw)
        except Exception as e:
            print(name, "FAILED; STOP", f"{type(e).__name__}: {e}"[-700:], flush=True)
            if CP.stopped() is None:
                CP.mark_unexpected(name, f"after the elaboration: {type(e).__name__}: {e}")
            break
        ev = evaluate(json.load(open(f))); print(name, {m: (v["outcome"], v["label"], v["config_hash"]) for m, v in ev["modules"].items()}, "as expected" if ev["as_expected"] else "UNEXPECTED", ev["unexpected"], flush=True)
        if not ev["as_expected"]:
            CP.mark_unexpected(name, "; ".join(ev["unexpected"])); print("STOP: unexpected outcome; no further pass"); break
    print("passes used:", CP.passes_used(), "of", CP.PASS_LIMIT, "| stopped:", CP.stopped())


def dryrun2():
    out = {}
    for name, _, _ in R2:
        f = os.path.join(OUT, f"pass_{name}.json")
        out[name] = evaluate(json.load(open(f))) if os.path.exists(f) else dict(outcome="NO READ-BACK")
        print(name, {m: (v["outcome"], v["label"], v["config_hash"]) for m, v in out[name].get("modules", {}).items()} or out[name], out[name].get("unexpected", ""))
    c = CP.candidate(); json.dump(dict(tool_version=CP.VERSION, map_version=c["map_version"], candidate_sha256=c["candidate_sha256"], map_sha256=c["map_sha256"], passes_used=CP.passes_used(), stopped=CP.stopped(), runs=out), open(os.path.join(OUT, "dryrun_r2.json"), "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    {"passes": passes, "dryrun": dryrun, "passes2": passes2, "dryrun2": dryrun2}[sys.argv[1]]()
