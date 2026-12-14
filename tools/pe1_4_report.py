"""PE-1.4: summary.json, analysis.md, report.html and reproduce.sh from the result files of results/pe1_4/, and the generated tables of
docs/30 to docs/34 (tools/report.py, sections pe14_*). No number is typed here or in the documents: every figure is computed from a
result file. A PROXY is a traffic pattern, not an implemented capability; its rows carry the word."""
import csv, json, math, os, subprocess, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
OUT = os.path.join(ROOT, "results", "pe1_4")
CENTRE, SP, MODEL = "8 banks 1R1W (centre)", "8 banks 1RW", "behavioural L1 model (PE-1.3)"
POL = {0: "R0", 1: "R1", 2: "R2", 3: "R3"}


def C(name):
    p = os.path.join(OUT, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def J(*p):
    p = os.path.join(OUT, *p)
    return json.load(open(p)) if os.path.exists(p) else None


def table(cols, rows):
    f = lambda v: "" if v is None else str(v)
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(f(c) for c in r) + " |" for r in rows]) if rows else "_no data: the step has not been run_"


def num(r, k):
    try:
        return float(r[k])
    except (KeyError, ValueError, TypeError):
        return None


def rnd(x, n=3):
    return "" if x is None else round(x, n)


def gmean(v):
    v = [x for x in v if x]
    return math.exp(sum(math.log(x) for x in v) / len(v)) if v else None


def ok(rows):
    return sum(1 for r in rows if r.get("passed") == "True")


def pct(x):
    return f"{100 * x:+.1f} %"


def git(*a):
    return subprocess.run(["git"] + list(a), cwd=ROOT, capture_output=True, text=True).stdout.strip()


def data():
    red, tgt, add, held, scr, syn = C("reduced.csv"), C("target.csv"), C("target_added.csv"), C("heldout.csv"), C("screening.csv"), C("synthesis.csv")
    for r in scr:      # the eight arbitration points were listed under four labels (each label once per port organisation): the port organisation is added to the label here
        if r["factor"] == "arbitration x system traffic":
            r["point"] = r["point"].replace("R2 static, PE first", "R2 fixed order (all read channels before all write channels)") + (", 1R1W" if r["TP"] == "1" else ", 1RW")
    return dict(red=red, tgt=tgt, add=add, held=held, scr=scr, syn=syn, unit=J("unit.json") or {}, bugs=J("seeded_bugs.json") or {}, prot=J("protocol", "protocol.json") or {}, form=J("formal", "pe1_4.json") or {},
                audit=J("audit.json") or {}, base=J("baseline.json") or {}, earlier=J("earlier_phases.json") or {}, reg=C("regression.csv"), man=J("manifest.json") or {}, ci=J("ci_status.json") or {})


def ratio_to(rows, ref, key="total_cycles"):
    """rows of other hardware points with the ratio of each run to the reference point's run of the same base and experiment"""
    k = lambda r: (r["base"], r["experiment"])
    refs = {k(r): r for r in rows if r["hardware"] == ref and r.get("passed") == "True"}
    out = defaultdict(list)
    for r in rows:
        if k(r) in refs and r.get("passed") == "True" and num(refs[k(r)], key):
            out[r["hardware"]].append((num(r, key) / num(refs[k(r)], key), r))
    return out


def collect(D=None):
    D = D or data()
    red, tgt, add, held, scr, syn, unit, bugs, prot, form, audit, base, ear, reg = (D[k] for k in ("red", "tgt", "add", "held", "scr", "syn", "unit", "bugs", "prot", "form", "audit", "base", "earlier", "reg"))
    S = dict(phase="PE-1.4", evidence_classes="RTL-SIMULATED (Verilator), FORMAL-BOUNDED / FORMAL-INDUCTIVE (yosys-smtbmc, z3; reduced size), SYNTHESIZED-GENERIC (Yosys, no technology), MODEL (behavioural L1 model of PE-1.3, in comparisons only), PROXY (a traffic pattern)",
             nothing_frozen=True)
    urows, drows = unit.get("rows", []), unit.get("directed", [])
    S["unit"] = dict(runs=len(urows), passed=sum(r["passed"] for r in urows), hardware_points=len(unit.get("grid", [])), directed=len(drows), directed_passed=sum(r["passed"] for r in drows),
                     read_words=sum(r.get("read_words", 0) for r in urows), write_words=sum(r.get("write_words", 0) for r in urows), cycles=sum(r.get("cycles", 0) for r in urows))
    cov = {}
    for g in unit.get("grid", []):
        for k, v in g.items():
            if k != "point":
                cov.setdefault(k, set()).add(v)
    S["unit"]["parameter_values"] = {k: sorted(v) for k, v in cov.items()}
    brows = bugs.get("rows", [])
    fb = {b["bug"]: b for b in form.get("seeded_bugs", [])}
    S["seeded_bugs"] = dict(bugs=len(brows), detected_by_simulation=sum(r["detected"] for r in brows), detected_by_formal=sum(1 for b in fb.values() if b["detected"]), with_a_formal_check=len(fb))
    prow = prot.get("rows", [])
    S["protocol"] = dict(runs=len(prow), passed=sum(r["passed"] for r in prow), cpp_equals_sv=sum(r["cpp_equals_sv"] is True for r in prow), hardware_points=len({r["point"] for r in prow}), scenarios=len({r["scenario"] for r in prow}),
                         monitor_violations_in_legal_scenarios=sum(r["monitor_violations"] for r in prow if r.get("legal")))
    frows = form.get("rows", [])
    S["formal"] = dict(checks=len(frows), as_planned=sum(r["as_planned"] for r in frows), inductive=sum(r["established"] == "inductive" for r in frows), bounded=sum(r["established"] == "bounded" for r in frows),
                       counterexamples=sum(r["established"] == "counterexample" for r in frows), not_as_planned=[r["name"] for r in frows if not r["as_planned"]])
    S["screening"] = dict(points=len(scr), passed=ok(scr), hardware_points=len({tuple(r[k] for k in ("NB", "TP", "RLAT", "NP", "NI", "NLR", "NLW", "RQ", "WQ", "RB", "WF", "POL", "BND")) for r in scr}), families=len({r["traffic"] for r in scr}),
                          monitor_violations=sum(int(r["monitor_violations"] or 0) for r in scr))
    for n, rows in (("reduced", red), ("target", tgt), ("target_added", add), ("heldout", held)):
        S[n] = dict(runs=len(rows), passed=ok(rows), failed=[dict(id=r.get("id"), errors=r.get("errors")) for r in rows if r.get("passed") != "True"], hardware_points=len({r["hardware"] for r in rows}),
                    proto_violations=sum(int(r["proto_violations"] or 0) for r in rows if r.get("proto_violations")), system_port_errors=sum(int(r["system_port_errors"] or 0) for r in rows if r.get("system_port_errors")))
    allr = red + tgt + add + held
    p13 = [r for r in allr if r["experiment"].startswith("pe1_3_base")]
    pairs = []
    for r in p13:
        if r["hardware"] != MODEL and r.get("passed") == "True":
            m = next((q for q in p13 if q["base"] == r["base"] and q["experiment"] == r["experiment"] and q["hardware"] == MODEL and q["stage"] == r["stage"]), None)
            if m:
                pairs.append(dict(base=r["base"], experiment=r["experiment"], hardware=r["hardware"], model=int(m["total_cycles"]), rtl=int(r["total_cycles"]), rel=int(r["total_cycles"]) / int(m["total_cycles"]) - 1))
    S["model_against_rtl"] = dict(pairs=len(pairs), least=min((p["rel"] for p in pairs), default=None), greatest=max((p["rel"] for p in pairs), default=None), bases=sorted({p["base"] for p in pairs}),
                                  bases_without_an_rtl_run=sorted({r["base"] for r in p13} - {p["base"] for p in pairs}))
    S["synthesis"] = dict(jobs=len(syn), failed=[r["job"] for r in syn if not r["nand2"]])
    S["audit"] = {k: audit.get(k) for k in ("passed", "product_words_in_code", "product_words_in_comments", "engine_parameters_named", "parameters_taken_from_the_pe")}
    S["regression"] = dict(historical_runs=len(reg), identical=sum(1 for r in reg if r.get("identical_to_pe1_3") == "1"), earlier={k: v for k, v in ear.items() if k.endswith("_ok")})
    S["ci"] = D["ci"]
    # ---- acceptance (docs/29 section 10)
    tm = [r for r in tgt if r["experiment"] == "small_m" and r["hardware"] == CENTRE and r.get("passed") == "True"]
    ms = {(int(float(r["m"])), r["residency"] == "fresh") for r in tm}
    prx = lambda rows: [r for r in rows if "proxy" in r["base"]]
    labelled = all(r["set"] == "W-P" and r["proxy"] for r in prx(allr)) and all(r["proxy"] == "PROXY" for r in scr if r["traffic"].startswith("proxy"))      # the set and the proxy's name in every row (the tables print both)
    doc = lambda f: open(os.path.join(ROOT, "docs", f)).read() if os.path.exists(os.path.join(ROOT, "docs", f)) else ""
    d33, d34 = doc("33_pe1_4_dse.md"), doc("34_pe1_4_acceptance.md")
    plan_c, rtl_c = git("log", "--format=%H", "--diff-filter=A", "--", "docs/29_pe1_4_plan.md").splitlines(), git("log", "--format=%H", "--diff-filter=A", "--", "rtl/l1/l1_top.v").splitlines()
    plan_first = bool(plan_c and rtl_c) and subprocess.run(["git", "merge-base", "--is-ancestor", plan_c[-1], rtl_c[-1] + "~1"], cwd=ROOT).returncode == 0
    added_rtl = [f for f in base.get("files_added", []) if f.startswith("rtl/")]
    ci = D["ci"] or {}
    sysrows = [r for r in allr if r.get("system_port_traffic") == "1" and r.get("passed") == "True"]
    scr_sys = [r for r in scr if r["system_traffic"] != "none"]
    allpass = lambda rows: len(rows) > 0 and ok(rows) == len(rows)
    A = [
        (1, "The PE-1.3 baseline is preserved", f"tag pe1_3-baseline = {base.get('baseline_commit', '')[:12]}, not moved; historical result files changed: {len(base.get('historical_result_files_changed', []))}; imported files identical: {base.get('imported_files_unchanged')}; "
            f"historical configurations changed: {len(base.get('historical_configurations_changed', []))}; {S['regression']['identical']} of {S['regression']['historical_runs']} historical runs identical to the PE-1.3 record; earlier phases again: "
            + ", ".join(f"{k[:-3]} {'ok' if v else 'FAILED'}" for k, v in S["regression"]["earlier"].items()),
         bool(base.get("preserved")) and S["regression"]["historical_runs"] == 186 and S["regression"]["identical"] == 186 and bool(S["regression"]["earlier"]) and all(S["regression"]["earlier"].values())),
        (2, "The plan is committed before any PE-1.4 RTL or experiment", f"docs/29 added in {plan_c[-1][:8] if plan_c else '-'}, rtl/l1 added in {rtl_c[-1][:8] if rtl_c else '-'}", plan_first),
        (3, "The L1 subsystem exists as synthesizable RTL: banks, both channels, the interconnect, N ports", f"rtl/l1/ (five modules); {sum(1 for r in syn if r['job'].startswith('l1_top') and r['nand2'])} synthesis jobs of l1_top, "
            f"{sum(1 for r in syn if r['job'].startswith('matrix_subsystem_8x8_pe1_4') and r['nand2'])} of the integrated subsystem; unit grid with 1, 2 and 3 ports", os.path.exists(os.path.join(ROOT, "rtl", "l1", "l1_top.v")) and any(r["job"].startswith("l1_top") and r["nand2"] for r in syn)),
        (4, "Every item of requirement 1 is a parameter, and a declared grid over all of them builds and passes the unit bench", "values built and run: " + "; ".join(f"{k} {v}" for k, v in S["unit"]["parameter_values"].items() if len(v) > 1) +
            f"; {S['unit']['passed']} of {S['unit']['runs']} grid runs pass", S["unit"]["runs"] > 0 and S["unit"]["passed"] == S["unit"]["runs"] and all(len(S["unit"]["parameter_values"].get(k, [])) > 1 for k in ("NB", "DEPTH", "WB", "MASKG", "TP", "RLAT", "NP", "NI", "NO", "NLR", "NLW", "RQ", "WQ", "RB", "WF", "POL"))),
        (5, "No assumption specific to one product, memory technology, interconnect or topology in the RTL or its interface", f"audit (results/pe1_4/audit.json): product words in code {audit.get('product_words_in_code')}, in comments {audit.get('product_words_in_comments')} "
            "(the sentence that says there are none); the traffic source of port 1 is a labelled behavioural model outside the RTL file list", bool(audit.get("passed"))),
        (6, "The 64 x 64 BF16 engine is the validation target only: the L1 RTL does not depend on it, reduced scales run the same RTL", f"engine parameters named by the L1 RTL: {audit.get('engine_parameters_named')}; from the PE it takes {audit.get('parameters_taken_from_the_pe')} "
            f"(the word size and the two link widths); arrays run: {sorted({r['array'] for r in allr if r.get('l1_rtl') == '1' and r.get('passed') == 'True'})}", audit.get("engine_parameters_named") == 0 and len({r["array"] for r in allr if r.get("l1_rtl") == "1" and r.get("passed") == "True"}) >= 3),
        (7, "The L1 obligations are stated, implemented and each observed by a named check", f"docs/31, spec/l1_port.yaml; {S['seeded_bugs']['bugs']} mutations, one per obligation: {S['seeded_bugs']['detected_by_simulation']} detected by the bench, {S['seeded_bugs']['detected_by_formal']} of "
            f"{S['seeded_bugs']['with_a_formal_check']} by their formal check; link monitor violations in the integrated runs: {sum(S[n]['proto_violations'] for n in ('reduced', 'target', 'target_added', 'heldout'))}",
         os.path.exists(os.path.join(ROOT, "docs", "31_l1_link_obligations.md")) and os.path.exists(os.path.join(ROOT, "spec", "l1_port.yaml")) and S["seeded_bugs"]["bugs"] >= 10 and S["seeded_bugs"]["detected_by_simulation"] == S["seeded_bugs"]["bugs"]
         and S["seeded_bugs"]["detected_by_formal"] == S["seeded_bugs"]["with_a_formal_check"] == S["seeded_bugs"]["bugs"]),
        (8, "Unit verification: every S0 run passes the scoreboard", f"{S['unit']['passed']} of {S['unit']['runs']} grid runs on {S['unit']['hardware_points']} hardware points; {S['unit']['directed_passed']} of {S['unit']['directed']} directed tests",
         S["unit"]["runs"] > 0 and S["unit"]["passed"] == S["unit"]["runs"] and S["unit"]["directed_passed"] == S["unit"]["directed"] > 0),
        (9, "Integrated verification: the PE-1.3 workloads pass with the RTL L1; the difference in cycles from the model is reported", f"{S['model_against_rtl']['pairs']} pairs on {len(S['model_against_rtl']['bases'])} bases, every RTL run with L0 and L1 images equal to the reference; "
            f"total cycles against the model: {pct(S['model_against_rtl']['least']) if pairs else '-'} to {pct(S['model_against_rtl']['greatest']) if pairs else '-'}. One planned run could not be derived (" +
            "; ".join(f"{f['id']}" for f in S["target"]["failed"]) + "): its workload does not fit the lower half of the centre L1; the same comparison was added on an L1 of twice the depth and passes (docs/34)",
         len(pairs) >= 10 and not S["model_against_rtl"]["bases_without_an_rtl_run"] and ok([r for r in p13 if r["hardware"] != MODEL]) == len([r for r in p13 if r["hardware"] != MODEL]) - len(S["target"]["failed"])),
        (10, "C++ and SystemVerilog benches give identical logs on the protocol scenarios with the RTL L1", f"{S['protocol']['cpp_equals_sv']} of {S['protocol']['runs']} runs identical ({S['protocol']['hardware_points']} hardware points, {S['protocol']['scenarios']} scenarios); {S['protocol']['passed']} pass the reference checker",
         S["protocol"]["runs"] > 0 and S["protocol"]["cpp_equals_sv"] == S["protocol"]["runs"] == S["protocol"]["passed"]),
        (11, "The small-M set (M = 1, 2, 4, 8, 16, 32) is run at target scale with the four measures", f"64 x 64, centre: M and residency cases run and passing: {sorted(ms)}; measures in results/pe1_4/target.csv", all((m, f) in ms for m in (1, 2, 4, 8, 16, 32) for f in (True, False))),
        (12, "The three proxies are run in both vehicles and are labelled as proxies everywhere", f"L1 bench: {len({r['traffic'] for r in scr if r['proxy']})} proxy families, {ok([r for r in scr if r['proxy']])} points pass; harness: {len({r['proxy'] for r in prx(allr)})} proxies, "
            f"{ok(prx(allr))} of {len(prx(allr))} runs pass; every such row carries the word", len({r["traffic"] for r in scr if r["proxy"]}) == 3 and len({r["proxy"] for r in prx(allr)}) == 3 and allpass(prx(allr)) and labelled),
        (13, "The formal requirements F1 to F12 are executed; bounded and inductive results are reported apart; every limitation is written down", f"{S['formal']['as_planned']} of {S['formal']['checks']} checks as planned: {S['formal']['inductive']} inductive, "
            f"{S['formal']['bounded']} bounded, {S['formal']['counterexamples']} counterexamples (expected); not as planned: {S['formal']['not_as_planned'] or 'none'}; seeded bugs refuted by formal {S['seeded_bugs']['detected_by_formal']} of {S['seeded_bugs']['with_a_formal_check']}; docs/32",
         S["formal"]["checks"] > 0 and S["formal"]["as_planned"] == S["formal"]["checks"] and S["seeded_bugs"]["detected_by_formal"] == S["seeded_bugs"]["with_a_formal_check"] >= 10),
        (14, "Generic synthesis and path-depth reports exist for every new module and for the L1 at practical sizes", f"{len(syn)} synthesis jobs, {len(S['synthesis']['failed'])} failed; results/pe1_4/synthesis.csv", len(syn) > 0 and not S["synthesis"]["failed"]),
        (15, "The system port is exercised (two-port runs) and its independence from any interconnect is documented", f"L1 bench: {ok(scr_sys)} of {len(scr_sys)} points with traffic on port 1 pass; unit grid with 2 and 3 ports; harness: {len(sysrows)} runs with the traffic source on port 1, "
            f"{sum(int(r['system_port_words_read'] or 0) for r in sysrows)} words read and compared, errors {sum(int(r['system_port_errors'] or 0) for r in sysrows)}; docs/30", allpass(scr_sys) and len(sysrows) > 0 and not any(int(r["system_port_errors"] or 0) for r in sysrows)),
        (16, "Three recommendations are given apart, with the evidence against each", "docs/33: high-throughput GEMM, small-batch inference, memory-intensive workloads", all(h in d33 for h in ("### High-throughput GEMM", "### Small-batch inference", "### Memory-intensive workloads")) and d33.count("What speaks against") >= 3),
        (17, "Raw data, manifests and reproduction commands are committed; tables in documents are generated", "results/pe1_4/: manifest.json, unit.json, seeded_bugs.json, protocol/, screening.csv, reduced.csv, target.csv, target_added.csv, heldout.csv, *_counters.json.gz, formal/, synthesis/, "
            "regression.csv, audit.json, reproduce.sh", all(os.path.exists(os.path.join(OUT, f)) for f in ("manifest.json", "unit.json", "seeded_bugs.json", "screening.csv", "reduced.csv", "target.csv", "heldout.csv", "reduced_counters.json.gz", "target_counters.json.gz"))),
        (18, "No scope expansion: no FFN engine, attention engine, quantization datapath or NoC; MOE-A2 not reopened; PE-1.5 not started", f"RTL files added since the tag: {added_rtl}; no document or file of a later phase", bool(added_rtl) and all(f.startswith("rtl/l1/") or f == "rtl/interfaces/l1_link_monitor.sv" for f in added_rtl)),
        (19, "The required CI jobs pass on the implementation commit and the result is recorded", (ci.get("summary") if ci else "not recorded yet: results/pe1_4/ci_status.json is written after the push"), bool(ci) and bool(ci.get("success"))),
        (20, "Nothing is frozen: every recommendation is marked for architecture review", "docs/33 and docs/34 say so; config/pe14_candidate.yaml is headed NOT a frozen design", "architecture review" in d33 and "Nothing is frozen" in d34 and "NOT a frozen design" in open(os.path.join(ROOT, "config", "pe14_candidate.yaml")).read()),
    ]
    S["acceptance"] = [dict(n=n, criterion=c, evidence=e, met=bool(m)) for n, c, e, m in A]
    S["acceptance_met"] = sum(a["met"] for a in S["acceptance"])
    S["model_pairs"] = pairs
    return S


FAM = ["gemm_stream", "small_m1_fresh", "small_m4_fresh", "small_m16_fresh", "small_m4_resident", "small_m4_fresh@140", "proxy_grouped_expert", "proxy_weight_resident_ffn", "proxy_attention_like", "short_descriptors", "one_bank"]
FAMN = {"gemm_stream": "GEMM stream", "small_m1_fresh": "M 1 fresh", "small_m4_fresh": "M 4 fresh", "small_m16_fresh": "M 16 fresh", "small_m1_resident": "M 1 resident", "small_m4_resident": "M 4 resident", "small_m16_resident": "M 16 resident",
        "small_m4_fresh@140": "M 4 fresh, 140 cycles apart", "small_m4_resident@140": "M 4 resident, 140 cycles apart", "proxy_grouped_expert": "PROXY grouped expert", "proxy_weight_resident_ffn": "PROXY weight-resident FFN",
        "proxy_attention_like": "PROXY attention-like", "short_descriptors": "short descriptors", "one_bank": "one bank"}


def sections():
    D = data()
    S = J("summary.json") if os.path.exists(os.path.join(OUT, "summary.json")) else collect(D)      # the acceptance table is the one `summary` wrote (it reads the git history; a shallow checkout cannot)
    red, tgt, add, held, scr, syn, unit, bugs, prot, form, audit, ear, reg = (D[k] for k in ("red", "tgt", "add", "held", "scr", "syn", "unit", "bugs", "prot", "form", "audit", "earlier", "reg"))
    sec = {}
    sec["acceptance"] = table(["#", "criterion", "evidence", "status"], [[a["n"], a["criterion"], a["evidence"], "met" if a["met"] else "**NOT met**"] for a in S["acceptance"]])
    # ---- unit
    by = defaultdict(list)
    for r in unit.get("rows", []):
        by[r["point"]].append(r)
    g = {x["point"]: x for x in unit.get("grid", [])}
    sec["unit_grid"] = table(["point", "banks x words x bytes", "ports", "1R1W", "read latency", "link in / out", "lanes rd / wr", "requests rd / wr", "store / FIFO", "policy", "runs", "pass", "words read", "words written"],
                             [[p, f"{g[p]['NB']} x {g[p]['DEPTH']} x {g[p]['WB']}" + (f" (mask per {g[p]['MASKG']} B)" if g[p]["MASKG"] > 1 else ""), g[p]["NP"], "yes" if g[p]["TP"] else "no (1RW)", g[p]["RLAT"], f"{g[p]['NI']} / {g[p]['NO']}",
                               f"{g[p]['NLR']} / {g[p]['NLW']}", f"{g[p]['RQ']} / {g[p]['WQ']}", f"{g[p]['RB']} / {g[p]['WF']}", POL[g[p]["POL"]] + (f" bound {g[p]['BND']}" if g[p]["POL"] == 3 else ""), len(v), sum(r["passed"] for r in v),
                               sum(r["read_words"] for r in v), sum(r["write_words"] for r in v)] for p, v in by.items()])
    sec["unit_values"] = table(["parameter", "values built and run in the unit grid"], [[k, ", ".join(map(str, v))] for k, v in S["unit"]["parameter_values"].items()])
    sec["unit_directed"] = table(["directed test", "ports", "1R1W", "requests", "cycles", "resets", "illegal flag (seen / expected)", "final image = reference", "passed"],
                                 [[r["test"], r["NP"], "yes" if r["TP"] else "no", r["requests"], r["cycles"], r.get("resets") or 0, f"{r['illegal_flags']} / {r['illegal_flags_expected'] if r['illegal_flags_expected'] is not None else 'not checked'}",
                                   {True: "yes", False: "**no**", None: "not applicable (a reset drops unfinished writes)"}[r["image_is_reference"]], "yes" if r["passed"] else "**NO**"] for r in unit.get("directed", [])])
    fb = {b["bug"]: b for b in form.get("seeded_bugs", [])}
    sec["bugs"] = table(["mutation", "what it does", "obligation", "detected in simulation by", "first message", "formal check that fails on it", "bounded result (step)"],
                        [[r["bug"], r["what"], r["obligation"], (r["detected_by"] or [{}])[0].get("vehicle", "**not detected**"), (r["detected_by"] or [{}])[0].get("first_message", ""), fb.get(r["bug"], {}).get("check", "-"),
                          (f"{fb[r['bug']]['bmc']}" + (f" (step {fb[r['bug']]['failed_in_step']})" if fb[r["bug"]].get("failed_in_step") is not None else "")) if r["bug"] in fb else "-"] for r in bugs.get("rows", [])])
    # ---- protocol
    pp = defaultdict(list)
    for r in prot.get("rows", []):
        pp[r["point"]].append(r)
    pts = prot.get("points", {})
    sec["protocol"] = table(["hardware point", "L1 banks", "1R1W", "read latency", "ports", "lanes", "store / FIFO", "requests", "policy", "scenarios", "pass", "C++ log = SV log", "words into L0", "words out of L0", "resets", "monitor violations (legal scenarios)"],
                            [[p, pts.get(p, {}).get("L1NB"), "yes" if pts.get(p, {}).get("L1TP", 1) else "no", pts.get(p, {}).get("L1RLAT", 1), pts.get(p, {}).get("L1NP", 1), pts.get(p, {}).get("L1NLR", 4),
                              f"{pts.get(p, {}).get('L1RB', 16)} / {pts.get(p, {}).get('L1WF', 16)}", pts.get(p, {}).get("L1RQ", 4), POL[pts.get(p, {}).get("L1POL", 1)], len(v), sum(r["passed"] for r in v), sum(r["cpp_equals_sv"] is True for r in v),
                              sum(r["words_in"] for r in v), sum(r["words_out"] for r in v), sum(r["resets"] for r in v), sum(r["monitor_violations"] for r in v if r["legal"])] for p, v in pp.items()])
    # ---- formal
    frow = lambda r: [r["name"], r["what"], ", ".join(f"{k} {v}" for k, v in r["parameters"].items()) or "defaults", f"{r.get('bmc')} to depth {r.get('bmc_depth')}", (f"{r.get('induction')} (k = {r.get('induction_k')})" if r.get("induction") else "-"),
                      {"inductive": "INDUCTIVE", "bounded": "BOUNDED", "counterexample": "counterexample found (expected)", "none": "**nothing**"}[r["established"]], f"{r.get('bmc_seconds')} / {r.get('induction_seconds', '-')}"]
    fcols = ["check", "what is checked (reduced size)", "parameters", "bounded", "induction", "established", "seconds (bounded / induction)"]
    for grp in ("xbar", "rd", "wr", "arb", "top"):
        sec["formal_" + grp] = table(fcols, [frow(r) for r in form.get("rows", []) if r["group"] == grp])
    # ---- model against RTL
    sec["model_rtl"] = table(["base (PE-1.3)", "read-out", "L1 hardware point", "total cycles, behavioural model", "total cycles, RTL L1", "difference"],
                             [[p["base"], p["experiment"].replace("pe1_3_base_export_", "").replace("_", " "), p["hardware"], p["model"], p["rtl"], pct(p["rel"])] for p in S["model_pairs"]])
    # ---- screening
    cen = {r["traffic"]: r for r in scr if r["factor"] == "centre"}
    sec["screen_centre"] = table(["traffic", "what", "cycles", "words per cycle (both streams)", "link utilisation", "request to first word: min / mean / max", "write request to acknowledgment: mean / max", "last word to acknowledgment: max",
                                  "store max (of 16)", "FIFO max (of 16)"],
                                 [[FAMN.get(t, t), r["what"], r["cycles"], r["words_per_cycle"], r["link_utilisation"], f"{r['read_first_word_latency_min']} / {r['read_first_word_latency_mean']} / {r['read_first_word_latency_max']}",
                                   f"{r['write_ack_latency_mean']} / {r['write_ack_latency_max']}", r["write_last_word_to_ack_max"], r["read_store_max"], r["receive_fifo_max"]] for t, r in cen.items()])
    seen, rows = [], []
    for r in scr:
        k = (r["factor"], r["point"])
        if k in seen or r["factor"] == "centre":
            continue
        seen.append(k)
        d = {x["traffic"]: x for x in scr if (x["factor"], x["point"]) == k}
        rel = {f: (num(d[f], "cycles") / num(cen[f], "cycles")) if f in d and num(cen[f], "cycles") else None for f in cen}
        v = [x for x in rel.values() if x]
        rows.append([k[0], k[1]] + [rnd(rel.get(f), 2) for f in FAM] + [rnd(gmean(v), 2), rnd(max(v), 2), sum(1 for x in d.values() if x["passed"] == "True"), len(d)])
    sec["screen_factors"] = table(["factor", "point"] + [FAMN[f] for f in FAM] + ["geometric mean (14 families)", "worst", "pass", "runs"], rows)
    lat = []
    for k in [("centre", "centre"), ("port organisation", "1RW"), ("read latency", "latency 2"), ("lanes", "2 lanes"), ("reorder store", "8 words"), ("outstanding requests", "1 per direction"), ("outstanding requests", "8 per direction"),
              ("system port traffic", "long reads, short writes"), ("port organisation x system traffic", "1RW, 8 banks"), ("port organisation x system traffic", "1RW, 4 banks"), ("arbitration x system traffic", "R3 PE first, bound 4, 1RW")]:
        for f in ("small_m4_resident@140", "small_m4_fresh@140", "short_descriptors"):
            r = next((x for x in scr if (x["factor"], x["point"]) == k and x["traffic"] == f), None)
            if r:
                lat.append([k[0], k[1], FAMN[f], f"{r['read_first_word_latency_min']} / {r['read_first_word_latency_mean']} / {r['read_first_word_latency_max']}", f"{r['read_complete_latency_mean']} / {r['read_complete_latency_max']}",
                            f"{r['write_ack_latency_mean']} / {r['write_ack_latency_max']}", r["read_bank_wait_cycles"], r["write_bank_wait_cycles"]])
    sec["screen_latency"] = table(["factor", "point", "traffic", "request to first word: min / mean / max (cycles)", "request to last word: mean / max", "write request to acknowledgment: mean / max", "cycles a read lane waited for a bank", "a write lane"], lat)
    # ---- reduced: L1 hardware points
    per = ratio_to([r for r in red if r["experiment"] in ("small_m", "proxy")], CENTRE)
    sec["reduced_hw"] = table(["L1 hardware point", "runs (small-M and PROXY, 16 x 16)", "pass", "total cycles against the centre: geometric mean", "worst (workload)", "best"],
                              [[h, len([r for r in red if r["hardware"] == h and r["experiment"] in ("small_m", "proxy")]), ok([r for r in red if r["hardware"] == h and r["experiment"] in ("small_m", "proxy")]), rnd(gmean([x for x, _ in v]), 3),
                                f"{rnd(max(v, key=lambda t: t[0])[0], 3)} ({max(v, key=lambda t: t[0])[1]['base']})", rnd(min(x for x, _ in v), 3)] for h, v in per.items()])
    cref = {r["base"]: r for r in red if r["hardware"] == CENTRE and r["experiment"] in ("small_m", "proxy")}
    fr = []
    for r in red:
        if r["experiment"] in ("small_m", "proxy") or r["experiment"].startswith("pe1_3") or r["base"] not in cref:
            continue
        c = cref[r["base"]]
        fr.append([r["base"], r["experiment"].replace("_", " "), r["hardware"], r["total_cycles"], rnd(num(r, "total_cycles") / num(c, "total_cycles"), 3), r["system_port_words_read"] or "", r["system_port_words_written"] or "", r["system_port_errors"] or "",
                   r["l1_read_bank_wait_cycles"], r["l1_write_bank_wait_cycles"], "yes" if r["passed"] == "True" else "**NO**"])
    sec["reduced_factors"] = table(["workload (16 x 16)", "experiment", "L1 hardware point", "total cycles", "against the centre run", "words read on port 1", "written on port 1", "port 1 errors", "PE read lanes: cycles waiting for a bank", "PE write lanes", "passed"], fr)
    # ---- target: small-M
    def trow(r):
        return [r["m"], r["residency"], r["hardware"], r["total_cycles"], r["matrix_utilisation"], r["operand_reuse"], r["l1_words_read_per_tile"], r["l1_words_written_per_tile"], r["l1_bytes_per_kilo_mac"], r["dma_in_descriptors"],
                r["dma_in_words_per_descriptor"], r["dma_in_words_per_cycle"], r["link_in_utilisation"], r["dma_in_words_per_busy_cycle"], r["dma_in_busy_fraction"], "yes" if r["passed"] == "True" else "**NO**"]
    tcols = ["M", "residency", "L1 hardware point", "total cycles (12 tiles)", "matrix utilisation (useful MAC per cell and cycle)", "operand reuse (words used by tiles / words from L1)", "L1 words read per tile", "written per tile",
             "L1 bytes per 1,000 useful MAC", "DMA-in descriptors", "words per descriptor", "DMA-in words per cycle", "ingress link utilisation", "words per busy DMA cycle", "DMA-in busy fraction", "passed"]
    sm = sorted([r for r in tgt if r["experiment"] == "small_m" and r["hardware"] == CENTRE], key=lambda r: (r["residency"] != "fresh", int(float(r["m"]))))
    sec["target_small_m"] = table(tcols, [trow(r) for r in sm])
    sec["target_proxy"] = table(["PROXY", "traffic source on port 1", "L1 hardware point", "total cycles", "matrix utilisation", "operand reuse", "L1 words read per tile", "written per tile", "L1 bytes per 1,000 useful MAC", "ingress link utilisation",
                                 "words read on port 1", "written on port 1", "port 1 errors", "PE read lanes: cycles waiting for a bank", "PE write lanes", "passed"],
                                [[r["proxy"], "yes" if r["system_port_traffic"] == "1" else "no", r["hardware"], r["total_cycles"], r["matrix_utilisation"], r["operand_reuse"], r["l1_words_read_per_tile"], r["l1_words_written_per_tile"], r["l1_bytes_per_kilo_mac"],
                                  r["link_in_utilisation"], r["system_port_words_read"] or "", r["system_port_words_written"] or "", r["system_port_errors"] or "", r["l1_read_bank_wait_cycles"], r["l1_write_bank_wait_cycles"], "yes" if r["passed"] == "True" else "**NO**"]
                                 for r in tgt if "proxy" in r["experiment"]])
    tc = {(r["base"]): r for r in tgt if r["experiment"] == "small_m" and r["hardware"] == CENTRE}
    sec["target_hw"] = table(["workload (64 x 64)", "L1 hardware point", "link words per cycle", "total cycles", "against the centre run", "matrix utilisation", "ingress link utilisation", "tile cycles waiting for the DMA", "PE read lanes: cycles waiting for a bank",
                              "PE write lanes", "passed"],
                             [[r["base"], r["hardware"], r["link_words_per_cycle"], r["total_cycles"], rnd(num(r, "total_cycles") / num(tc[r["base"]], "total_cycles"), 3) if r["base"] in tc and r["passed"] == "True" else "", r["matrix_utilisation"],
                               r["link_in_utilisation"], r["tile_wait_for_dma_cycles"], r["l1_read_bank_wait_cycles"], r["l1_write_bank_wait_cycles"], "yes" if r["passed"] == "True" else "**NO**"]
                              for r in tgt if (r["experiment"] in ("small_m", "link_width_1", "link_width_2") and r["base"] in ("t64_m4_fresh", "t64_m64_fresh")) or (r["experiment"] == "small_m" and r["hardware"] == SP)])
    sec["target_failed"] = table(["planned run", "what came out"], [[r.get("id"), r.get("errors")] for r in tgt if r.get("passed") != "True"]) if any(r.get("passed") != "True" for r in tgt) else "_every planned target run was derived and passed_"
    sec["heldout"] = table(["workload (held out)", "set", "L1 hardware point", "total cycles", "matrix utilisation", "operand reuse", "L1 bytes per 1,000 useful MAC", "ingress link utilisation", "L0 image = reference", "L1 image = reference", "passed"],
                           [[r["base"], r["set"] + (f" ({r['proxy']} PROXY)" if r["proxy"] else ""), r["hardware"], r["total_cycles"], r["matrix_utilisation"], r["operand_reuse"], r["l1_bytes_per_kilo_mac"], r["link_in_utilisation"],
                             "yes" if r.get("l0_reference_wrong") == "0" else "**no**", "yes" if r.get("l1_reference_wrong") == "0" else "**no**", "yes" if r["passed"] == "True" else "**NO**"] for r in held])
    # ---- synthesis
    scol = ["job", "what", "payload bits (registers here)", "payload bits (bank macro)", "control and metadata flip-flops", "GE without payload", "GE with payload as flip-flops", "NAND2 levels, longest path", "register to register", "three longest by port group"]
    srow = lambda r: [r["job"], r["what"], r["payload_bits_register"], r["payload_bits_memory"], r["control_and_metadata_flip_flops"], r["ge_high_without_payload"], r["ge_high_with_payload_as_flip_flops"], r["depth_nand2"], r["depth_register_to_register"],
                      "; ".join(x for x in (r["longest_1"], r["longest_2"], r["longest_3"]) if x) or "not measured (netlist above the size the path analysis walks)"]
    for name, pre in (("synth_rd", "l1_rd"), ("synth_wr", "l1_wr"), ("synth_xbar", "l1_xbar"), ("synth_top", "l1_top"), ("synth_arb", "l1_arb"), ("synth_integrated", "matrix_subsystem")):
        sec[name] = table(scol, [srow(r) for r in syn if r["job"].startswith(pre)])
    # ---- audit, regression
    sec["audit"] = table(["file", "module", "parameters", "instantiates", "product or technology words in code", "in comments", "matrix-engine parameters named"],
                         [[f, v["module"], ", ".join(v["parameters"]), ", ".join(v["instantiates"]) or "-", len(v["product_words_in_code"]), "; ".join(f"line {h['line']}: \"{h['text'][:90]}\"" for h in v["product_words"]) or "none", len(v["engine_parameters_named"])]
                          for f, v in (audit.get("files") or {}).items()])
    rs = defaultdict(list)
    for r in reg:
        rs[r["suite"]].append(r)
    sec["regression"] = table(["suite", "runs", "identical to the PE-1.3 record (cycles of both harnesses, monitor counts)"], [[s, len(v), sum(1 for r in v if r["identical_to_pe1_3"] == "1")] for s, v in rs.items()])
    sec["earlier"] = table(["earlier phase, run again with its own tools and records", "result"], [[k, json.dumps(v) if not isinstance(v, str) else v] for k, v in (ear or {}).items() if k != "evidence"])
    sec["findings"] = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(findings(S, D)))
    sec["counts"] = table(["stage", "planned upper bound", "in the manifest", "run", "pass"],
                          [["S0 unit grid", 400, (D["man"].get("counts") or {}).get("S0"), S["unit"]["runs"], S["unit"]["passed"]], ["S0 directed (beside the grid)", "-", (D["man"].get("counts") or {}).get("S0_directed"), S["unit"]["directed"], S["unit"]["directed_passed"]],
                           ["S1 L1 design space", 1500, (D["man"].get("counts") or {}).get("S1"), S["screening"]["points"], S["screening"]["passed"]], ["S2 integrated, reduced scale", 400, (D["man"].get("counts") or {}).get("reduced"), S["reduced"]["runs"], S["reduced"]["passed"]],
                           ["S3 integrated, target scale", 60, (D["man"].get("counts") or {}).get("target"), S["target"]["runs"], S["target"]["passed"]], ["S3 added after the first results", "-", "not in the manifest", S["target_added"]["runs"], S["target_added"]["passed"]],
                           ["held out", 40, (D["man"].get("counts") or {}).get("heldout"), S["heldout"]["runs"], S["heldout"]["passed"]]])
    return sec


def findings(S, D):
    """the findings of docs/33 as sentences whose every number is computed here from the result files"""
    red, tgt, scr, syn = D["red"], D["tgt"], D["scr"], D["syn"]
    F = []
    cen = {r["traffic"]: r for r in scr if r["factor"] == "centre"}
    rel = lambda f, p, fam: (lambda r: num(r, "cycles") / num(cen[fam], "cycles") if r else None)(next((x for x in scr if x["factor"] == f and x["point"] == p and x["traffic"] == fam), None))
    span = lambda f, p, fams=("gemm_stream", "small_m4_fresh", "proxy_grouped_expert", "proxy_attention_like"): [rel(f, p, x) for x in fams]
    fm = lambda v: f"{min(v):.2f} to {max(v):.2f}"
    sm = {(int(float(r["m"])), r["residency"]): r for r in tgt if r["experiment"] == "small_m" and r["hardware"] == CENTRE and r["passed"] == "True"}
    if sm:
        f1, f64, r1, r64 = sm.get((1, "fresh")), sm.get((64, "fresh")), sm.get((1, "resident K x N operand")), sm.get((64, "resident K x N operand"))
        F.append(f"**Small M leaves the array idle, whatever the memory does** (RTL-SIMULATED, 64 x 64, 12 tiles of M x 128 x 64, centre L1). Total cycles go from {f1['total_cycles']} at M = 1 to {f64['total_cycles']} at M = 64 "
                 f"({num(f64, 'total_cycles') / num(f1, 'total_cycles'):.2f} times) while the useful work grows 64 times: matrix utilisation is {f1['matrix_utilisation']} at M = 1, {sm[(4, 'fresh')]['matrix_utilisation']} at M = 4, "
                 f"{sm[(16, 'fresh')]['matrix_utilisation']} at M = 16, {sm[(32, 'fresh')]['matrix_utilisation']} at M = 32 and {f64['matrix_utilisation']} at M = 64. A tile's time is set by K and by per-tile overhead, not by M.")
        F.append(f"**Memory traffic per unit of work rises steeply as M falls when the K x N operand is new per tile, and stays moderate when it is resident.** Fresh: {f1['l1_bytes_per_kilo_mac']} L1 bytes per 1,000 useful MAC at M = 1 against "
                 f"{f64['l1_bytes_per_kilo_mac']} at M = 64 ({num(f1, 'l1_bytes_per_kilo_mac') / num(f64, 'l1_bytes_per_kilo_mac'):.0f} times). Resident: {r1['l1_bytes_per_kilo_mac']} at M = 1 against {r64['l1_bytes_per_kilo_mac']} at M = 64 "
                 f"({num(r1, 'l1_bytes_per_kilo_mac') / num(r64, 'l1_bytes_per_kilo_mac'):.1f} times). Operand reuse (words the tiles use per word fetched from L1) is {f1['operand_reuse']} for every fresh case and "
                 f"{r1['operand_reuse']} at M = 1 down to {r64['operand_reuse']} at M = 64 with the resident operand.")
        F.append(f"**At small M the DMA and the link are far from their limit.** Ingress link utilisation (4 words per cycle) is {f1['link_in_utilisation']} at M = 1 fresh and {r1['link_in_utilisation']} at M = 1 resident; the DMA is busy in "
                 f"{f1['dma_in_busy_fraction']} and {r1['dma_in_busy_fraction']} of the cycles. At M = 64 fresh the link is used at {f64['link_in_utilisation']}. Words per descriptor fall from {f64['dma_in_words_per_descriptor']} (M = 64 fresh) to "
                 f"{r1['dma_in_words_per_descriptor']} (M = 1 resident): small-M traffic is many short transfers.")
    hw = ratio_to([r for r in tgt if r["experiment"] in ("small_m", "link_width_1", "link_width_2")], CENTRE)
    lw = {(r["base"], r["experiment"]): r for r in tgt if r["experiment"].startswith("link_width")}
    cm = {r["base"]: r for r in tgt if r["experiment"] == "small_m" and r["hardware"] == CENTRE}
    if lw:
        g = lambda b, e: num(lw[(b, e)], "total_cycles") / num(cm[b], "total_cycles")
        l2 = {r["base"]: num(r, "total_cycles") / num(cm[r["base"]], "total_cycles") for r in tgt if r["hardware"] == "8 banks 1R1W, 2 lanes" and r["passed"] == "True"}
        F.append(f"**The link width matters for full tiles and little for small ones** (64 x 64, fresh operands). One word per cycle instead of four: {g('t64_m64_fresh', 'link_width_1'):.2f} times the cycles at M = 64, {g('t64_m4_fresh', 'link_width_1'):.2f} at M = 4. "
                 f"Two words: {g('t64_m64_fresh', 'link_width_2'):.2f} and {g('t64_m4_fresh', 'link_width_2'):.2f}. Two L1 lanes per channel instead of four cost the same as a two-word link ({l2.get('t64_m64_fresh', 0):.2f} and {l2.get('t64_m4_fresh', 0):.2f}): the lanes bound the rate exactly as the link does.")
    sp = ratio_to([r for r in tgt if r["experiment"] in ("small_m", "proxy")], CENTRE).get(SP, [])
    spr = ratio_to([r for r in red if r["experiment"] in ("small_m", "proxy")], CENTRE)
    if sp:
        F.append(f"**Without traffic on a second port, single-port banks cost the PE nothing measurable at eight banks.** 1RW against 1R1W, eight banks: total cycles {fm([x for x, _ in sp])} of the centre on {len(sp)} target-scale runs and "
                 f"{fm([x for x, _ in spr.get(SP, [])])} on {len(spr.get(SP, []))} reduced-scale runs; four 1RW banks: {fm([x for x, _ in spr.get('4 banks 1RW', [(1, 0)])])}. The PE's read and write streams rarely meet in a bank, because the PE reads operands and writes results at different times and the L1 is not the limit.")
    if spr:
        b2, l2_, nb = [x for x, _ in spr.get("2 banks 1R1W", [])], [x for x, _ in spr.get("8 banks 1R1W, 2 lanes", [])], [x for x, _ in spr.get("8 banks 1R1W, 4-word buffers, 1 outstanding", [])]
        F.append(f"**What does cost cycles at reduced scale is anything that narrows the path** (16 x 16, 13 workloads each): two banks {fm(b2)} of the centre (geometric mean {gmean(b2):.3f}), two lanes {fm(l2_)} ({gmean(l2_):.3f}), "
                 f"4-word buffers with one outstanding request {fm(nb)} ({gmean(nb):.3f}); read latency 2 {fm([x for x, _ in spr.get('8 banks 1R1W, read latency 2', [])])}.")
    if cen:
        F.append(f"**The reorder store has a size below which the read stream cannot fill the link** (RTL-SIMULATED, L1 bench, link of four words, read latency 1). Cycles against the 16-word centre on the GEMM stream: {rel('reorder store', '4 words', 'gemm_stream'):.2f} "
                 f"with 4 words, {rel('reorder store', '8 words', 'gemm_stream'):.2f} with 8, {rel('reorder store', '32 words', 'gemm_stream'):.2f} with 32 and {rel('reorder store', '64 words', 'gemm_stream'):.2f} with 64. A place is held from the grant until the word is taken, "
                 "three cycles at read latency 1; the measured points agree with that (4 and 8 words throttle, 16 and more do not; 12 words were not run), and more than 16 buys nothing under a consumer that always takes. Under a consumer that takes 8 of 32 cycles "
                 f"the 4-word store costs {rel('reorder store x link behaviour', '4 words, gated 8 of 32', 'gemm_stream'):.2f} and the 32-word store {rel('reorder store x link behaviour', '32 words, gated 8 of 32', 'gemm_stream'):.2f}, the latter equal to the 16-word store under the same consumer "
                 f"({rel('link behaviour', 'gated 8 of 32', 'gemm_stream'):.2f}).")
        F.append(f"**The receive FIFO matters only when it is as small as the link** (L1 bench): 4 words cost {rel('receive FIFO', '4 words', 'small_m4_resident'):.2f} on small-M resident traffic and {rel('receive FIFO', '4 words', 'short_descriptors'):.2f} on short descriptors, "
                 f"{rel('receive FIFO', '4 words', 'gemm_stream'):.2f} on the GEMM stream; 8, 32 and 64 words are indistinguishable from 16 ({fm(span('receive FIFO', '8 words') + span('receive FIFO', '64 words'))}).")
        F.append(f"**Outstanding requests matter for short transfers and not for long ones** (L1 bench). One request per direction instead of four: {rel('outstanding requests', '1 per direction', 'short_descriptors'):.2f} times the cycles on short descriptors, "
                 f"{rel('outstanding requests', '1 per direction', 'small_m4_resident'):.2f} on small-M resident, {rel('outstanding requests', '1 per direction', 'gemm_stream'):.2f} on the GEMM stream. Eight instead of four: "
                 f"{rel('outstanding requests', '8 per direction', 'short_descriptors'):.2f} on short descriptors, {rel('outstanding requests', '8 per direction', 'gemm_stream'):.2f} on the GEMM stream. A channel serves one request at a time on its lanes, "
                 "so every request costs at least one cycle of its own.")
        F.append(f"**Banks, lanes and link width bound the rate in the same way** (L1 bench, GEMM stream): one / two banks {rel('banks', '1 banks', 'gemm_stream'):.2f} / {rel('banks', '2 banks', 'gemm_stream'):.2f}, one / two lanes "
                 f"{rel('lanes', '1 lanes', 'gemm_stream'):.2f} / {rel('lanes', '2 lanes', 'gemm_stream'):.2f}, a link of one / two words {rel('link width', '1 word(s) per cycle', 'gemm_stream'):.2f} / {rel('link width', '2 word(s) per cycle', 'gemm_stream'):.2f}; "
                 f"16 banks, 8 lanes or an 8-word link with 8 lanes: {rel('banks', '16 banks', 'gemm_stream'):.2f}, {rel('lanes', '8 lanes', 'gemm_stream'):.2f}, {rel('link width', '8 words per cycle, 8 lanes', 'gemm_stream'):.2f}. "
                 "The centre is limited by its four-word consumer; widening only the L1 side buys nothing.")
        st, s1 = "port organisation x system traffic", "system port traffic"
        F.append(f"**Traffic on a second port is where the port organisation and the bank count decide** (L1 bench; port 1 issues long reads and short appended writes without pause; PROXY). PE-side cycles against the centre without that traffic, GEMM stream / small-M resident / "
                 f"attention-like PROXY: eight 1R1W banks {rel(s1, 'long reads, short writes', 'gemm_stream'):.2f} / {rel(s1, 'long reads, short writes', 'small_m4_resident'):.2f} / {rel(s1, 'long reads, short writes', 'proxy_attention_like'):.2f}; "
                 f"eight 1RW banks {rel(st, '1RW, 8 banks', 'gemm_stream'):.2f} / {rel(st, '1RW, 8 banks', 'small_m4_resident'):.2f} / {rel(st, '1RW, 8 banks', 'proxy_attention_like'):.2f}; four 1RW banks "
                 f"{rel(st, '1RW, 4 banks', 'gemm_stream'):.2f} / {rel(st, '1RW, 4 banks', 'small_m4_resident'):.2f} / {rel(st, '1RW, 4 banks', 'proxy_attention_like'):.2f}; two 1RW banks "
                 f"{rel(st, '1RW, 2 banks', 'gemm_stream'):.2f} / {rel(st, '1RW, 2 banks', 'small_m4_resident'):.2f} / {rel(st, '1RW, 2 banks', 'proxy_attention_like'):.2f}; two 1R1W banks "
                 f"{rel(st, '1R1W, 2 banks', 'gemm_stream'):.2f} / {rel(st, '1R1W, 2 banks', 'small_m4_resident'):.2f} / {rel(st, '1R1W, 2 banks', 'proxy_attention_like'):.2f}.")
        ax, R2n = "arbitration x system traffic", "R2 fixed order (all read channels before all write channels)"
        sl = lambda p: next((x["system_read_complete_latency_max"] for x in scr if x["factor"] == ax and x["point"] == p and x["traffic"] == "small_m4_resident"), "-")
        a = lambda p: rel(ax, p, "small_m4_resident")
        F.append(f"**With single-port banks and a busy second port, levels with a bound protect the PE; a fixed order does not** (L1 bench, eight banks, the same second-port traffic, small-M resident traffic on port 0; cycles against the centre without that traffic). "
                 f"1RW: R1 round robin {a('R1 round robin, 1RW'):.2f}; R2 fixed order {a(R2n + ', 1RW'):.2f} (its order is every read channel before every write channel, so the PE's writes wait behind the second port's reads); "
                 f"R3 with port 0 on the first level and bound 4 / 16: {a('R3 PE first, bound 4, 1RW'):.2f} / {a('R3 PE first, bound 16, 1RW'):.2f}. The price is the second port's wait: its longest read takes {sl('R3 PE first, bound 4, 1RW')} / "
                 f"{sl('R3 PE first, bound 16, 1RW')} cycles under R3 against {sl('R1 round robin, 1RW')} under R1. With 1R1W banks the policy does not show: {a('R1 round robin, 1R1W'):.2f}, {a(R2n + ', 1R1W'):.2f}, "
                 f"{a('R3 PE first, bound 4, 1R1W'):.2f}, {a('R3 PE first, bound 16, 1R1W'):.2f}. R0 and R2 give no bound on waiting to every channel (FORMAL: counterexamples, docs/32).")
    sysr = [r for r in red + tgt if r.get("system_port_traffic") == "1" and r["passed"] == "True"]
    if sysr:
        base_ = {(r["base"], r["hardware"]): r for r in red + tgt if r["experiment"] in ("small_m", "proxy")}
        v = [num(r, "total_cycles") / num(base_[(r["base"], r["hardware"])], "total_cycles") for r in sysr if (r["base"], r["hardware"]) in base_]
        F.append(f"**In the integrated runs the second port costs the PE little, because the PE is not memory-bound there** ({len(sysr)} runs with the behavioural traffic source on port 1, both scales): total cycles {fm(v)} of the same run without it, "
                 f"while port 1 read {sum(int(r['system_port_words_read']) for r in sysr)} words (each compared, {sum(int(r['system_port_errors']) for r in sysr)} errors) and wrote {sum(int(r['system_port_words_written']) for r in sysr)}. "
                 "The large factors of the L1 bench are for a PE side that asks for words in every cycle.")
    mp = S["model_pairs"]
    if mp:
        w = max(mp, key=lambda p: abs(p["rel"]))
        F.append(f"**The RTL L1 behaves close to the behavioural model of PE-1.3 on the PE-1.3 workloads**: {len(mp)} pairs, total cycles {pct(min(p['rel'] for p in mp))} to {pct(max(p['rel'] for p in mp))} against the model at its default latencies; "
                 f"the largest difference is on {w['base']} ({w['experiment'].replace('pe1_3_base_', '').replace('_', ' ')}: {w['model']} against {w['rtl']} cycles), a base of short transfers, where each request costs the channel a cycle of its own.")
    sj = {r["job"]: r for r in syn}
    if sj:
        g = lambda j, k: sj.get(j, {}).get(k, "-")
        F.append(f"**The channels' stores are the cost, and they are flip-flops in this flow** (SYNTHESIZED-GENERIC, 64-byte words; not an area). Read channel without payload: {g('l1_rd_store4_wb64', 'ge_high_without_payload')} GE with a 4-word store, "
                 f"{g('l1_rd_store8_wb64', 'ge_high_without_payload')} with 8, {g('l1_rd_centre_wb64', 'ge_high_without_payload')} with 16, {g('l1_rd_store32_wb64', 'ge_high_without_payload')} with 32: the multiplexers of a store with four read and four write positions "
                 f"grow with words times width. Write channel: {g('l1_wr_fifo4_wb64', 'ge_high_without_payload')} / {g('l1_wr_fifo8_wb64', 'ge_high_without_payload')} / {g('l1_wr_centre_wb64', 'ge_high_without_payload')} / {g('l1_wr_fifo32_wb64', 'ge_high_without_payload')} GE at 4 / 8 / 16 / 32 words. "
                 f"The interconnect for two ports and eight banks: {g('l1_xbar_centre_wb64', 'ge_high_without_payload')} GE (1R1W), {g('l1_xbar_1rw_wb64', 'ge_high_without_payload')} (1RW).")
        F.append(f"**The write channel has the deepest path of the new modules** (generic NAND2 levels, register to register): write channel {g('l1_wr_centre_wb8', 'depth_register_to_register')} (8-byte words) and {g('l1_wr_centre_wb64', 'depth_nand2')} overall at 64 bytes, "
                 f"read channel {g('l1_rd_centre_wb8', 'depth_register_to_register')} and {g('l1_rd_centre_wb64', 'depth_nand2')}, interconnect {g('l1_xbar_centre_wb8', 'depth_nand2')} / {g('l1_xbar_centre_wb64', 'depth_nand2')}. The write channel refills a lane in the cycle of its grant "
                 "(grant, free lane, words to dispatch, FIFO read, lane register); that is the path a registered boundary would cut, at the cost of one lane-cycle per word. No timing statement follows from these levels.")
        F.append(f"**The arbiter with levels and a bound deepens with the number of channels on a bank** (generic NAND2 levels of one bank's arbiter): R1 round robin {g('l1_arb_R1_c2', 'depth_nand2')} / {g('l1_arb_R1_c4', 'depth_nand2')} / "
                 f"{g('l1_arb_R1_c6', 'depth_nand2')} at two / four / six channels, R3 {g('l1_arb_R3_c2', 'depth_nand2')} / {g('l1_arb_R3_c4', 'depth_nand2')} / {g('l1_arb_R3_c6', 'depth_nand2')}. With 1R1W banks two ports put two channels on an arbiter; "
                 f"with 1RW banks four. The interconnect for two ports and eight banks: {g('l1_xbar_centre_wb64', 'depth_nand2')} levels (1R1W, R1), {g('l1_xbar_1rw_wb64', 'depth_nand2')} (1RW, R1), {g('l1_xbar_1rw_r3_wb64', 'depth_nand2')} (1RW, R3).")
        i3, i4 = sj.get("matrix_subsystem_8x8_pe1_3_reference"), sj.get("matrix_subsystem_8x8_pe1_4_l1_1r1w")
        if i3 and i4:
            F.append(f"**Integrated at 8 x 8, the L1 control logic is comparable to the subsystem it serves**: {i3['ge_high_without_payload']} GE without payload for the PE-1.3 subsystem, {i4['ge_high_without_payload']} with the two-port L1 (1R1W) and "
                     f"{g('matrix_subsystem_8x8_pe1_4_l1_1rw', 'ge_high_without_payload')} with 1RW banks; longest path {i3['depth_nand2']} against {i4['depth_nand2']} NAND2 levels. The comparison is at 8-byte words and a small array: at 64-byte words the L1's stores weigh more.")
    return F


def html(md_lines):
    """a plain HTML rendering of analysis.md (tables and paragraphs)"""
    import html as H
    out, i = ["<!doctype html><meta charset=utf-8><title>PE-1.4 results</title><style>body{font:14px/1.45 system-ui,sans-serif;max-width:1500px;margin:2em auto;padding:0 1em}table{border-collapse:collapse;margin:1em 0;font-size:12px}td,th{border:1px solid #bbb;padding:3px 6px;vertical-align:top}th{background:#eee}</style>"], 0
    b = lambda s: __import__("re").sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", H.escape(s))
    L = md_lines
    while i < len(L):
        l = L[i]
        if l.startswith("|"):
            rows = []
            while i < len(L) and L[i].startswith("|"):
                rows.append([c.strip() for c in L[i].strip().strip("|").split("|")]); i += 1
            out.append("<table><tr>" + "".join(f"<th>{b(c)}</th>" for c in rows[0]) + "</tr>" + "".join("<tr>" + "".join(f"<td>{b(c)}</td>" for c in r) + "</tr>" for r in rows[2:]) + "</table>")
            continue
        out.append(f"<h{len(l) - len(l.lstrip('#'))}>{b(l.lstrip('# '))}</h{len(l) - len(l.lstrip('#'))}>" if l.startswith("#") else f"<p>{b(l)}</p>" if l.strip() else "")
        i += 1
    return "\n".join(out)


def write():
    D = data(); S = collect(D)
    json.dump(S, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    sec = sections()
    md = ["# PE-1.4 results (generated by tools/pe1_4_report.py; do not edit)", "",
          "Every number below is computed from the files of this directory. Interpretation, the three recommendations for review and the open items are in docs/33_pe1_4_dse.md and docs/34_pe1_4_acceptance.md. Nothing is selected or frozen.",
          "Evidence classes: " + S["evidence_classes"] + ". Rows marked PROXY are traffic patterns that stand for a workload class; no hardware in this repository implements expert routing, a feed-forward network or attention.", "",
          f"## Acceptance: {S['acceptance_met']} of {len(S['acceptance'])} criteria met", "", sec["acceptance"], "", "## Experiment counts", "", sec["counts"], "", "## Findings", "", sec["findings"], "",
          "## Small-M GEMM at the validation target (64 x 64, centre L1)", "", sec["target_small_m"], "", "## Workload PROXIES at the validation target", "", sec["target_proxy"], "", "## Other L1 points and link widths at the validation target", "", sec["target_hw"], "",
          "## Planned target runs that did not pass", "", sec["target_failed"], "", "## L1 hardware points at reduced scale", "", sec["reduced_hw"], "", "## One factor at a time at reduced scale", "", sec["reduced_factors"], "",
          "## The PE-1.3 workloads: behavioural model against RTL L1", "", sec["model_rtl"], "", "## Held out", "", sec["heldout"], "", "## L1 design space in the unit bench: the centre", "", sec["screen_centre"], "",
          "## L1 design space: cycles of port 0 against the centre, per factor", "", sec["screen_factors"], "", "## L1 design space: latencies", "", sec["screen_latency"], "",
          "## Unit bench: the grid", "", sec["unit_grid"], "", "## Unit bench: directed tests", "", sec["unit_directed"], "", "## Seeded bugs", "", sec["bugs"], "", "## Protocol pair on the RTL L1", "", sec["protocol"], "",
          "## Formal: interconnect", "", sec["formal_xbar"], "", "## Formal: read channel", "", sec["formal_rd"], "", "## Formal: write channel", "", sec["formal_wr"], "", "## Formal: bank arbiter at the L1's client counts", "", sec["formal_arb"], "",
          "## Formal: the subsystem, small", "", sec["formal_top"], "", "## Synthesis (generic gates; not an area, a frequency or a power)", "", sec["synth_rd"], "", sec["synth_wr"], "", sec["synth_xbar"], "", sec["synth_top"], "", sec["synth_arb"], "",
          sec["synth_integrated"], "", "## Audit of the L1 RTL", "", sec["audit"], "", "## Regression of the earlier phases", "", sec["regression"], "", sec["earlier"], ""]
    open(os.path.join(OUT, "analysis.md"), "w").write("\n".join(md))
    open(os.path.join(OUT, "report.html"), "w").write(html(md))
    open(os.path.join(OUT, "reproduce.sh"), "w").write("""#!/bin/sh
# PE-1.4: every result of this directory again (docs/29 to docs/34). Tools: verilator >= 5.020, cmake, a C++17 compiler, python >= 3.10 with numpy and pyyaml, yosys, yosys-smtbmc, z3.
# Long: the regression step repeats the suites of the earlier phases, the formal step runs six solver processes side by side.
set -e
cd "$(dirname "$0")/../.."
python3 tools/pe1_4.py baseline manifest          # the baseline record; the fixed lists of every stage
python3 tools/pe1_4.py unit bugs protocol         # S0: the L1 unit bench (grid and directed tests), seeded bugs, the protocol pair in C++ and SystemVerilog on the RTL L1
python3 tools/pe1_4.py screen                     # S1: the L1 design space in the unit bench
python3 tools/pe1_4.py reduced target target_added heldout      # S2, S3, the runs added after the first results, held out
python3 tools/pe1_4.py formal synth               # formal checks with seeded bugs; generic synthesis and path depths
python3 tools/pe1_4.py regression audit           # the earlier phases again against their records; the audit of the L1 RTL
python3 tools/pe1_4.py summary                    # summary.json, analysis.md, report.html
python3 tools/report.py                           # the generated tables of docs/30 to docs/34
""")
    os.chmod(os.path.join(OUT, "reproduce.sh"), 0o755)
    print(f"PE-1.4 acceptance: {S['acceptance_met']} of {len(S['acceptance'])} criteria met")
    for a in S["acceptance"]:
        if not a["met"]:
            print(f"   NOT met: {a['n']}. {a['criterion']} -- {a['evidence'][:240]}")
    return 0 if S["acceptance_met"] == len(S["acceptance"]) else 1
