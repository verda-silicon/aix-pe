"""PE-1.5 stage f.3 (docs/85, 86): what the stage's records must satisfy. Nothing here runs a solver."""
import json, os, re, subprocess, sys
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
F2 = "945b0d3"      # the final commit of stage f.2


def strip_formal(text):
    """the text without every `ifdef FORMAL... block (nested conditionals followed); an `else branch of such a block is kept"""
    out = []; stack = []
    for line in text.split("\n"):
        t = line.strip()
        if t.startswith("`ifdef") or t.startswith("`ifndef"):
            stack.append("drop" if t.startswith("`ifdef FORMAL") else "keep"); 
            if stack[-1] == "keep" and "drop" not in stack: out.append(line)
            continue
        if t.startswith("`else") and stack:
            if stack[-1] in ("drop", "else_of_drop"): stack[-1] = "else_of_drop" if stack[-1] == "drop" else "drop"
            elif "drop" not in stack: out.append(line)
            continue
        if t.startswith("`endif") and stack:
            k = stack.pop()
            if k == "keep" and "drop" not in stack: out.append(line)
            continue
        if "drop" not in stack: out.append(line)
    return "\n".join(out)


def test_no_design_logic_changed_in_stage_f3():
    """Every RTL file is, outside its `ifdef FORMAL...` blocks, byte-identical to stage f.2's final commit: the stage changed formal statements and observation
    ports only (docs/87 section 4)."""
    changed = subprocess.run(["git", "diff", "--name-only", F2, "--", "rtl"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert set(changed) <= {"rtl/l1/l1_rd.v", "rtl/l1/l1_wr.v", "rtl/l1/l1_own.v", "rtl/l1/l1_front.v", "rtl/l1/l1_guard.v", "rtl/sys/sys_agent.v"}
    for f in changed:
        old = subprocess.run(["git", "show", f"{F2}:{f}"], cwd=ROOT, capture_output=True, text=True).stdout
        assert strip_formal(old).rstrip() == strip_formal(open(R(f)).read()).rstrip(), f


def test_no_recorded_check_is_vacuous_and_the_five_of_stage_f2_are_named():
    v = json.load(open(R("results", "pe1_5f3", "vacuity_pe1_5f3.json")))
    assert v["without_any_assertion"] == [] and v["built"] >= 40
    v2 = json.load(open(R("results", "pe1_5f3", "vacuity_pe1_5f2.json")))
    assert sorted(v2["without_any_assertion"]) == ["guard_invariant_latency_1_wq3", "guard_invariant_latency_2", "guard_invariant_latency_3", "guard_invariant_latency_4", "guard_invariant_latency_4_wq3"]


def test_budget_and_ledger():
    led = [json.loads(l) for l in open(R("results", "pe1_5f3", "formal", "ledger.jsonl")) if l.strip()]
    assert sum(e["seconds"] for e in led) <= 20 * 3600 and max(e["seconds"] for e in led) <= 3605
    sys.path.insert(0, R("tools")); import pe1_5f3_report as P
    cont = json.load(open(R("results", "pe1_5f3", "contingency.json")))["checks"]
    used = {}
    for e in led:
        ln = "contingency" if (e["check"] in cont and not e.get("dev")) else P.line_of(e["check"]); used[ln] = used.get(ln, 0) + e["seconds"]
    for ln, _, hours in P.LINES:
        assert used.get(ln, 0) <= hours * 3600, (ln, used.get(ln))
    # the closed record of stage d.1, to which two lines were appended by mistake and removed again, is the repository's
    assert subprocess.run(["git", "diff", "--stat", F2, "--", "results/pe1_5d1", "results/pe1_5f2", "results/pe1_5a", "results/pe1_5d"], cwd=ROOT, capture_output=True, text=True).stdout.strip() == ""


def test_reports_and_matrices_are_generated_from_the_records():
    for t in ("pe1_5f3_report.py", "pe1_5_assumptions.py", "pe1_5_obligations.py"):
        assert subprocess.run([sys.executable, R("tools", t), "--check"], cwd=ROOT, capture_output=True).returncode == 0, t


def test_statuses_and_no_closure_claim():
    # the obligation list as it was at the end of stage f.3 (the owner's final review, docs/90, set OB-3's status afterwards)
    at_f3 = subprocess.run(["git", "show", "8f3f0ef:spec/pe1_5/proof_obligations.yaml"], cwd=ROOT, capture_output=True, text=True).stdout
    ob = {o["id"]: o["status"] for o in yaml.safe_load(at_f3)["obligations"]}
    assert ob["OB-8"] == "NOT ESTABLISHED"                      # the composition is written, not machine-checked (docs/85 item 3)
    assert ob["OB-3"] in ("ESTABLISHED-COMPOSED", "NOT ESTABLISHED")
    a = open(R("docs", "89_pe1_5_closure_addendum.md")).read()
    assert "No PASS" in a and "AC-70" in a and "PARTIALLY SATISFIED" in a and "NO CI RESULT" in a
    cfg = yaml.safe_load(open(R("config", "schema.yaml")))      # production defaults unchanged: every candidate switch still defaults to the reference
    txt = open(R("rtl", "matrix_subsystem_top.sv")).read()
    for p in ("L1CFGV", "L1OWN", "L1OWNRC", "L1OWNPR", "L1OWNRB", "SARSRR", "L1ORG"):
        assert re.search(r"parameter\s+" + p + r"\s*=\s*0\b", txt), p
