"""PE-1.4: the steps of tools/pe1_4.py that are not experiment stages: formal, synth, regression, audit, summary."""
import csv, json, os, re, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
RES = os.path.join(ROOT, "results", "pe1_4")
PY = sys.executable


def sh(*a, **k):
    return subprocess.run(list(a), cwd=ROOT, **k)


def formal(jobs=None, only=None):
    """the five groups of formal/pe1_4.py and its seeded bugs side by side (each is one solver process at a time), merged into results/pe1_4/formal/pe1_4.json.
    only: run these parts again and merge them with the results of the others that are still in build/pe1_4_formal (development aid)"""
    tmp = os.path.join(ROOT, "build", "pe1_4_formal")
    G = ("xbar", "rd", "wr", "arb", "top", "bugs")
    if not only:
        shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    P_ = [subprocess.Popen([PY, "-u", "formal/pe1_4.py"] + (["--bugs"] if g == "bugs" else ["--only", g]) + ["--out", tmp], cwd=ROOT, stdout=open(os.path.join(tmp, g + ".log"), "w"), stderr=subprocess.STDOUT) for g in (only or G)]
    for p in P_:
        p.wait()
    rows, bugs = [], []
    for g in G:
        print(open(os.path.join(tmp, g + ".log")).read().rstrip())
        d = json.load(open(os.path.join(tmp, f"pe1_4_{g}.json")))
        rows += d["rows"]; bugs += d["seeded_bugs"]
    doc = dict(tools="yosys + yosys-smtbmc + z3", quick=False, checks=len(rows), as_planned=sum(r["as_planned"] for r in rows), inductive=sum(r["established"] == "inductive" for r in rows), bounded=sum(r["established"] == "bounded" for r in rows),
               counterexamples=sum(r["established"] == "counterexample" for r in rows), rows=rows, seeded_bugs=bugs, seeded_bugs_detected=sum(b["detected"] for b in bugs))
    os.makedirs(os.path.join(RES, "formal"), exist_ok=True)
    json.dump(doc, open(os.path.join(RES, "formal", "pe1_4.json"), "w"), indent=1)
    print(f"formal: {doc['as_planned']} of {len(rows)} checks as planned ({doc['inductive']} inductive, {doc['bounded']} bounded, {doc['counterexamples']} counterexamples); seeded bugs detected: {doc['seeded_bugs_detected']} of {len(bugs)}")
    return doc["as_planned"] == len(rows) and doc["seeded_bugs_detected"] == len(bugs) and len(bugs) > 0


def synth(jobs=None):
    return sh(PY, "synth/pe1_4.py").returncode == 0


def regression(jobs=6):
    """The historical suites (PE-0) on the unchanged default subsystem (L1 = 0), both harnesses, monitors on, against the PE-0 and PE-1.3 records; then the
    experiments of PE-1.2 and PE-1.3 again with their own tools and their committed records, and the formal sets of PE-1.1 to PE-1.3 at the depth CI runs them.
    Nothing is written into results/pe0 .. results/pe1_3."""
    out = os.path.join(RES, "regression")
    rc = sh(PY, "tools/reproduce.py", "suites", "baseline", "regress", "validate", "pe_point", "--jobs", str(jobs), "--out", out).returncode
    import pe1_1 as Q
    Q.OUT = RES
    rows, bad = Q.regression_table()      # against results/pe0/reproduction
    old = {(r["suite"], r["config_id"]): r for r in csv.DictReader(open(os.path.join(ROOT, "results", "pe1_3", "regression.csv")))}
    res = []
    for r in rows:
        o = old[(r["suite"], r["config_id"])]
        same = str(r["pe1_1_cycles_cpp"]) == o["pe1_3_cycles_cpp"] and str(r["pe1_1_cycles_sv"]) == o["pe1_3_cycles_sv"] and str(r["contract_monitor_violations"]) == o["contract_monitor_violations"] and \
            str(r["contract_monitor_transfers"]) == o["contract_monitor_transfers"]
        bad += not same
        d = {("pe1_4" + k[5:] if k.startswith("pe1_1") else k): v for k, v in r.items()}
        d.update(pe1_3_cycles_cpp=o["pe1_3_cycles_cpp"], identical_to_pe1_3=int(same))
        res.append(d)
    with open(os.path.join(RES, "regression.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(res[0]), lineterminator="\n"); w.writeheader(); w.writerows(res)
    print(f"regression: {len(res)} historical runs, {bad} not as PE-0 / PE-1.3")
    last = lambda r: r.stdout.strip().splitlines()[-1] if r.stdout.strip() else (r.stderr or "")[-300:]
    env = dict(os.environ, PE_NO_GIT="1")      # the quick steps of the earlier phases write their baseline record with git: not here (their records stay as committed)
    tmp = os.path.join(ROOT, "build", "pe1_4_earlier")
    shutil.rmtree(tmp, ignore_errors=True)
    u = sh(PY, "tools/ingress_unit.py", capture_output=True, text=True)
    c = sh(PY, "tools/ingress_dse.py", "ci", "--out", tmp, capture_output=True, text=True)
    p = sh(PY, "tools/ingress_dse.py", "protocol", "--out", tmp, capture_output=True, text=True)
    prows = list(csv.DictReader(open(os.path.join(tmp, "protocol.csv")))) if os.path.exists(os.path.join(tmp, "protocol.csv")) else []
    prec = list(csv.DictReader(open(os.path.join(ROOT, "results", "pe1_2", "protocol.csv"))))
    q3 = sh(PY, "tools/pe1_3.py", "quick", "--jobs", str(jobs), capture_output=True, text=True, env=env)      # unit bench against the cycle model, protocol pair against its record, interconnect equivalence, reduced-scale subset against its record
    d3 = sh(PY, "tools/dmao_unit.py", "--out", os.path.join(tmp, "dmao_unit.json"), capture_output=True, text=True)
    doc = dict(evidence="RTL-SIMULATED again with the tools and the committed records of the earlier phases; nothing written into their result directories",
               historical_runs=len(res), historical_runs_not_as_recorded=bad, reproduce_suites_ok=rc == 0,
               pe1_2_unit=last(u), pe1_2_unit_ok=u.returncode == 0, pe1_2_reduced_ci_subset=last(c), pe1_2_reduced_ci_ok=c.returncode == 0, pe1_2_protocol_runs=len(prows),
               pe1_2_protocol_ok=p.returncode == 0 and len(prows) == len(prec) and all(x == y for x, y in zip(prows, prec)),
               pe1_3_quick=[l for l in q3.stdout.strip().splitlines()][-8:], pe1_3_quick_ok=q3.returncode == 0, pe1_3_unit=last(d3), pe1_3_unit_ok=d3.returncode == 0)
    for name, cmd in (("formal_pe1_1_quick", ["formal/contracts.py", "--quick"]), ("formal_pe1_2_quick", ["formal/contracts.py", "--set", "pe1_2", "--quick"])):
        o = os.path.join(tmp, name)
        r = sh(PY, *cmd, "--out", o, capture_output=True, text=True)
        d = json.load(open(os.path.join(o, "contracts.json"))) if os.path.exists(os.path.join(o, "contracts.json")) else {}
        doc[name + "_ok"] = r.returncode == 0
        doc[name] = f"{sum(1 for x in d.get('checks', {}).values() if x.get('bmc') == 'PASS')} of {len(d.get('checks', {}))} checks pass, {sum(1 for b in d.get('seeded_bugs', []) if b.get('detected'))} of {len(d.get('seeded_bugs', []))} seeded bugs detected"
    f3 = []
    for g in ("rarb", "dmao_invariants", "miter_lemma_8_2", "miter_outputs_8_2"):      # what CI runs of formal/pe1_3.py
        r = sh(PY, "formal/pe1_3.py", "--only", g, "--out", os.path.join(tmp, "formal_pe1_3"), capture_output=True, text=True)
        f3.append(dict(group=g, ok=r.returncode == 0, last=last(r)))
    r = sh(PY, "formal/run.py", "--quick", "--out", os.path.join(tmp, "formal_pe0"), capture_output=True, text=True)
    doc.update(formal_pe1_3_ci_groups=f3, formal_pe1_3_ci_ok=all(x["ok"] for x in f3), formal_pe0_quick_ok=r.returncode == 0, formal_pe0_quick=last(r))
    doc.update(ci_equivalents(jobs, write=False))
    json.dump(doc, open(os.path.join(RES, "earlier_phases.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in doc.items() if k.endswith("_ok") or k.startswith("historical")}))
    return rc == 0 and not bad and len(res) == 186 and all(v for k, v in doc.items() if k.endswith("_ok"))


def ci_equivalents(jobs=6, write=True):
    """what the CI jobs of PE-0 to PE-1.2 run on the top this phase changed, locally: the PE-1.1 protocol tests and scenarios against their record, the
    differential tests (C++ harness, SV bench, models, seeded bugs). (The parts of the PE-1.2 and PE-1.3 quick steps are in regression().) With write: merged into results/pe1_4/earlier_phases.json."""
    last = lambda r: r.stdout.strip().splitlines()[-1] if r.stdout.strip() else (r.stderr or "")[-300:]
    env = dict(os.environ, PE_NO_GIT="1")
    tmp = os.path.join(ROOT, "build", "pe1_4_earlier_ci")
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    d = {}
    r = sh(PY, "-m", "pytest", "tests/protocol", "-q", capture_output=True, text=True); d.update(pe1_1_protocol_tests=last(r), pe1_1_protocol_tests_ok=r.returncode == 0)
    r = sh(PY, "tools/protocol.py", "--out", os.path.join(tmp, "protocol"), capture_output=True, text=True)
    r2 = sh(PY, "tools/check_protocol_record.py", os.path.join(tmp, "protocol"), capture_output=True, text=True)
    d.update(pe1_1_protocol_scenarios=last(r), pe1_1_protocol_record=last(r2), pe1_1_protocol_scenarios_ok=r.returncode == 0 and r2.returncode == 0)
    r = sh(PY, "-m", "pytest", "tests/integration", "-q", capture_output=True, text=True); d.update(differential_tests=last(r), differential_tests_ok=r.returncode == 0)
    if write:
        p = os.path.join(RES, "earlier_phases.json")
        doc = json.load(open(p)) if os.path.exists(p) else {}
        doc.update(d)
        json.dump(doc, open(p, "w"), indent=1)
        print(json.dumps(d))
    return d if not write else all(v for k, v in d.items() if k.endswith("_ok"))


# ---------------------------------------------------------------- audit (acceptance criteria 5 and 6): what the L1 RTL names and depends on
PRODUCT_WORDS = ["nvlink", "pcie", "pci express", "rdma", "infiniband", "ethernet", "cxl", "hbm", "lpddr", "ddr5", "b300", "gb300", "dgx", "nvl72", "ffn", "feed-forward", "expert", "attention", "moe", "softmax", "transformer", "token", "die", "chiplet", "interposer", "noc ", "mesh"]
ENGINE_PARAMETERS = ["R", "C", "KMAX", "NC", "BW", "PF", "BWR", "TOPO", "DENSE", "L0NB", "L0DEPTH", "DMAO", "INGQ", "GVU"]
L1_RTL = ["rtl/l1/l1_top.v", "rtl/l1/l1_guard.v", "rtl/l1/l1_rd.v", "rtl/l1/l1_rd_lb.v", "rtl/l1/l1_wr_ll.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_xbar.v", "rtl/l1/l1_arb4.v", "rtl/l1/l1_bank.v"]


def audit(jobs=None):
    """A text and interface audit of the L1 RTL. It reports; the reading of each hit is in docs/30."""
    files = {}
    for f in L1_RTL:
        src = open(os.path.join(ROOT, f)).read()
        code = "\n".join(l.split("//")[0] for l in src.splitlines())
        m = re.search(r"module\s+(\w+)\s*#\((.*?)\)\s*\((.*?)\);", code, re.S)
        params = re.findall(r"parameter\s+(\w+)\s*=", m.group(2)) if m else []
        ports = re.findall(r"(?:input|output)\s+(?:wire|reg)?\s*(?:\[[^\]]*\])?\s*(\w+)", m.group(3)) if m else []
        hits = []
        for n, line in enumerate(src.splitlines(), 1):
            low = line.lower()
            for w in PRODUCT_WORDS:
                if re.search(r"(?<![a-z0-9_])" + re.escape(w.strip()) + r"(?![a-z0-9_])", low):
                    hits.append(dict(line=n, word=w.strip(), in_code=w.strip() in line.split("//")[0].lower(), text=line.strip()[:160]))
        files[f] = dict(module=m.group(1) if m else None, parameters=params, ports=ports, engine_parameters_named=[p for p in params if p in ENGINE_PARAMETERS],
                        product_words=hits, product_words_in_code=[h for h in hits if h["in_code"]], instantiates=sorted(set(re.findall(r"^\s*(l[01]_\w+)\s+#", code, re.M))))
    top = open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read()
    inst = re.search(r"l1_top\s+#\((.*?)\)\s*u_l1", top, re.S)
    wiring = dict(re.findall(r"\.(\w+)\(([^()]+)\)", inst.group(1))) if inst else {}
    sim_only = dict(l1_sys_traffic_in_rtl_file_list="l1_sys_traffic" in open(os.path.join(ROOT, "rtl", "files.f")).read(),
                    l1_sys_traffic_labelled_behavioural=open(os.path.join(ROOT, "sim", "models", "l1_sys_traffic.sv")).read().startswith("// BEHAVIOURAL MODEL - NOT HARDWARE"),
                    l1_link_monitor_in_rtl_file_list="l1_link_monitor" in open(os.path.join(ROOT, "rtl", "files.f")).read())
    doc = dict(note="criteria 5 and 6 of docs/29: no assumption specific to one product, memory technology, interconnect or topology; no dependence on the matrix engine",
               words_searched=[w.strip() for w in PRODUCT_WORDS], engine_parameters_searched=ENGINE_PARAMETERS, files=files,
               parameters_the_top_gives_the_l1=wiring, parameters_taken_from_the_pe=sorted(k for k, v in wiring.items() if not v.strip().startswith("L1")),
               simulation_only=sim_only,
               product_words_in_code=sum(len(v["product_words_in_code"]) for v in files.values()), product_words_in_comments=sum(len(v["product_words"]) - len(v["product_words_in_code"]) for v in files.values()),
               engine_parameters_named=sum(len(v["engine_parameters_named"]) for v in files.values()))
    doc["passed"] = doc["product_words_in_code"] == 0 and doc["engine_parameters_named"] == 0 and not sim_only["l1_sys_traffic_in_rtl_file_list"] and sim_only["l1_sys_traffic_labelled_behavioural"] and not sim_only["l1_link_monitor_in_rtl_file_list"]
    json.dump(doc, open(os.path.join(RES, "audit.json"), "w"), indent=1)
    print(f"audit: product words in code {doc['product_words_in_code']}, in comments {doc['product_words_in_comments']}; engine parameters named by the L1 RTL {doc['engine_parameters_named']}; from the PE: {doc['parameters_taken_from_the_pe']}")
    for f, v in files.items():
        for h in v["product_words"]:
            print(f"   {f}:{h['line']} [{h['word']}] {'CODE' if h['in_code'] else 'comment'}: {h['text'][:110]}")
    return doc["passed"]


def versions(jobs=None):
    """the quick set (unit bench, protocol pair, a subset of the reduced-scale stage, each against the committed record) under Verilator 5.020, the CI
    version, in the container of tools/docker. Without Docker: recorded as not verified."""
    out = os.path.join(RES, "verilator_5_020.json")
    img = "aix-pe-verilator-5.020"
    if subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode:
        json.dump(dict(verified=False, reason="no Docker image " + img), open(out, "w"), indent=1)
        print("versions: no container image; not verified")
        return True
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{ROOT}:/w", "-w", "/w", "-e", "PE_BUILD=/tmp/b", "-e", "PE_COMMITTED_BASES=1", "-e", "PE_NO_GIT=1", img, "sh", "-c", "verilator --version && python3 tools/pe1_4.py quick --jobs 4 2>&1"],
                       capture_output=True, text=True)
    L = r.stdout.strip().splitlines()
    doc = dict(verified=r.returncode == 0, verilator=L[0] if L else "", output=L[1:][-12:], note="tools/pe1_4.py quick: the L1 unit bench with its stimuli and cycle counts compared with the committed record, the protocol pair on the RTL L1 "
               "with its logs compared with the committed record, and a subset of the reduced-scale stage with its cycle counts compared with the committed record")
    json.dump(doc, open(out, "w"), indent=1)
    print(json.dumps(doc)[:500])
    return doc["verified"]


def summary(jobs=None):
    import pe1_4_report as RP
    return RP.write() == 0
