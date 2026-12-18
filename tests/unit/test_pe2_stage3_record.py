"""Record checks of the Stage 3 submission (docs/224 to docs/229): text, arithmetic, the recorded ledger and read-only git; no tool is run here."""
import collections, hashlib, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import pe2_s3_plan as PL
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
L = [json.loads(l) for l in open(os.path.join(ROOT, "results/pe2_s3/ledger.jsonl"))]
PLN = {(e["id"], e["key"]): e for e in L if e["event"] == "planned"}; RES = {(e["id"], e["key"]): e for e in L if e["event"] == "result"}
ENGR = "pe2/stage3/rtl/mx_stream_r.v"

def test_the_production_tree_is_the_tags_and_the_refined_engine_is_isolated():
    assert git("diff", "--name-only", "pe1_5-conditional-closure", "--", "rtl").strip() == ""                 # nothing modified, nothing added under rtl/
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").strip().startswith("be36f63")
    blob = subprocess.run(["git", "show", "e7e330d:rtl/matrix/mx_stream_r.v"], cwd=ROOT, capture_output=True).stdout
    assert hashlib.sha256(blob).hexdigest() == hashlib.sha256(open(os.path.join(ROOT, ENGR), "rb").read()).hexdigest()      # the bytes every run used; moved, not edited (S3-A6)
    assert git("grep", "-l", "mx_stream_r", "--", "rtl", "sim", "synth", "config").strip() == ""              # nothing of the design instantiates it
    for f in ("legacy", "spec", "model", "provenance", "tools/vinfra.py", "tools/pe2_fr.py", "tools/pe2_fc.py", "tools/pe2_cc.py", "tools/cprov_parameter_map.yaml", "results/pe2_cc", "results/pe2_cprov", "results/pe2_s1", "results/pe2_s2"):
        assert git("diff", "--name-only", "d315f5d", "--", f).strip() == "", f
    t = rd(ENGR); assert "module mx_stream_r" in t and "mx_cell #(.W(W), .S(S)) u_cell" in t and "UNUSABLE" not in t

def test_contract_and_preregistration_precede_rtl_and_every_result():
    first = lambda p: git("log", "--format=%H", "--diff-filter=A", "--follow", "--", p).split()[-1]
    pre = first("docs/227_pe2_stage3_preregistration.md"); assert pre.startswith("81b0445") and first("docs/226_pe2_stage3_governing_contract.md") == pre
    for later in ("e7e330d", first("results/pe2_s3/ledger.jsonl"), first("tools/pe2_s3.py"), first("tb/pe2_s3/engr_mon.vh"), first("tools/cprov_parameter_map_s3.yaml")):
        assert subprocess.run(["git", "merge-base", "--is-ancestor", pre, later], cwd=ROOT).returncode == 0 and not later.startswith(pre[:7]), later
    assert subprocess.run(["git", "merge-base", "--is-ancestor", first("docs/224_pe2_stage3_contract_approval_and_implementation_release.md"), pre], cwd=ROOT).returncode == 0
    assert git("show", "--stat", "--format=", "e7e330d").split("|")[0].strip() == "rtl/matrix/mx_stream_r.v"   # the functional RTL commit holds that one file

def test_simulation_ledger_against_the_plan_and_the_limits():
    sim = {k: p for k, p in PLN.items() if p["kind"] == "sim"}; out = collections.Counter((RES[k]["outcome"] if k in RES else "INCOMPLETE") for k in sim)
    assert len(sim) == 233 <= 235 and out == collections.Counter({"PASS": 184, "OBSERVED": 4, "ERROR": 43, "FAIL": 1, "INCOMPLETE": 1})
    good = {p["name"].split("__")[0] for k, p in sim.items() if k in RES and RES[k]["outcome"] in ("PASS", "OBSERVED")}
    assert good == {p["name"] for p in PL.sim()} and len(good) == 188                                       # every planned run has exactly its passing execution
    names = [p["name"] for p in sim.values()]; assert len(names) == len(set(names))                           # no name twice
    for k, p in sim.items():
        r = RES.get(k)
        if r and r["outcome"] == "PASS":
            assert re.fullmatch(r"[0-9a-f]{16}", p["config_hash"]) and not (r.get("obs", {}).get("mon_negdef") or r.get("obs", {}).get("mon_accdom")), p["name"]
            if p["group"] in ("S-H1", "S-H2", "S-C2") or p["name"].startswith("c1r_"): assert r["differs_from_reference"] == [], p["name"]
            eng = p["read_back"]["engine"]; assert (eng["TW"], eng["CARB"], eng["NBW"]) == ((10, 0, 1) if p["baseline"] == "H" else (10, 1, 2)), p["name"]
    assert sum(RES[k]["obs"]["ob_ref_jobs"] for k, p in sim.items() if p["group"] == "S-B" and RES[k]["outcome"] == "PASS") == 1017
    assert sum(1 for k, p in sim.items() if p["config_label"] == "CANDIDATE" and RES[k]["outcome"] == "PASS") == 4

def test_formal_and_synthesis_ledger_against_the_limits():
    fo = {k: p for k, p in PLN.items() if p["kind"] == "formal"}; cost = collections.Counter(); 
    for k, p in fo.items(): cost[p["obligation"]] += RES[k]["cost"]; assert RES[k]["cost"] <= 900
    assert round(sum(cost.values()), 1) == 3661.8 <= 9900 and {o: round(v, 1) for o, v in cost.items()} == {"F-1": 476.5, "F-6": 0.9, "F-4": 198.9, "F-3": 624.5, "F-5": 10.5, "F-2": 2350.5}
    assert cost["F-2"] <= 2400 and cost["F-3"] <= 1800 and cost["F-4"] <= 600 and cost["F-5"] <= 900 and cost["F-6"] <= 300 and cost["F-1"] <= 900
    by = {p["name"]: RES[k]["outcome"] for k, p in fo.items()}
    to = [n for n, o in by.items() if o == "TIMEOUT"]; assert sorted(to) == ["f3_ind_64x64k128", "f4_ind_64x64k128"] and not any(n.startswith(t + "__") for t in to for n in by)      # a timed-out check is never rerun
    for n in ("f1_eq_base_4x4k4__r5", "f1_eq_ind_4x4k4__r3", "f1_eq_base_16x16k128", "f1_eq_ind_16x16k128", "f1_eq_base_64x64k128", "f1_eq_ind_64x64k128", "f6_cell_ind_w56", "f6_cell_ind_w48", "f4_ind_4x4k4", "f4_ind_rst_4x4k4",
              "f4_ind_16x16k128", "f3_ind_4x4k4", "f3_ind_16x16k128", "f5_ind_64x64k128", "f2_jl_ind_4x4k4", "f2_jl_ind_rst_4x4k4", "f2_jd_part_64x64k128", "f2_jd_g0_ind_64x64k128"): assert by[n] == "ESTABLISHED", n
    rows = [n for n, o in by.items() if "_jd_row" in n]; assert len(rows) == 125 and all(by[n] == "ESTABLISHED" for n in rows)
    notrun = {"f2_jd_row62_ind_64x64k128", "f2_jd_row63_base_64x64k128", "f2_jd_row63_ind_64x64k128"} | {p["name"] for p in PL.formal() if p["kind"] == "f2s1"}
    assert not (notrun & {n.split("__")[0] for n in by}) and len(notrun) == 11
    sy = {p["name"]: RES[k]["outcome"] for k, p in PLN.items() if p["kind"] == "synth"}; assert len(sy) == 6 and sorted(sy.values()) == ["ERROR", "ERROR"] + ["REPORTED"] * 4

def test_documents_say_what_the_ledger_says():
    r = rd("docs/228_pe2_stage3_implementation_and_verification_results.md"); a = rd("docs/229_pe2_stage3_acceptance_dispositions_and_submission.md"); q = rd("docs/225_pe2_stage3_prerequisite_reconciliation.md")
    for s in ("**233 of 235**", "**43 simulation runs ERROR**", "used 3,661.8", "**TIMEOUT** at 180 s", "**TIMEOUT** at 600 s", "NOT RUN: F-2's planned allocation of 2,400 s was reached", "22 passed", "2,454,557", "2,520,650",
              "No conclusion about timing is drawn", "none on a defect of ENG-R", "@@"): assert (s in r) == (s != "@@"), s
    for s in ("NOT A FULL ACCEPTANCE.**", "**NOT FULLY ESTABLISHED**", "**NO RESULT**", "The binding chain is not established", "full-range W 56 converter correctness OPEN", "IO-K OPEN", "NO RESULT — ACCOUNT BILLING REFUSAL",
              "Unresolved defects of ENG-R: none known", "@@"): assert (s in a) == (s != "@@"), s
    assert "E3-19, the UNUSABLE state of E3-4, and the second half of E3-24 are NOT implemented" in q and "The provenance tests were NOT re-established at `d315f5d`" in q
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 20.")[1]; assert "NOT A FULL ACCEPTANCE" in reg and "NOT FULLY ESTABLISHED" in reg and "Stage 4 | NOT STARTED; NOT AUTHORIZED" in reg
    assert 2474411 - 2454557 == 19854 and 2520650 - 2502933 == 17717 and 2502933 - 2454557 == 48376 and 258978 - 258343 == 635
    assert all(f"| **S3-A{i}** |" in rd("docs/227_pe2_stage3_preregistration.md") or f"| S3-A{i} |" in rd("docs/227_pe2_stage3_preregistration.md") for i in range(1, 7))
