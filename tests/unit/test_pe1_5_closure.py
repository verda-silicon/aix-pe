"""PE-1.5 conditional architectural closure (docs/90 to docs/95): consistency of the documentation package. No solver, no simulation."""
import json, os, re, subprocess
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
R = lambda *p: os.path.join(ROOT, *p)
D = lambda n: open(R("docs", n)).read()


def test_status_and_what_is_not_claimed():
    c = D("95_pe1_5_conditional_closure.md")
    assert "CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN" in c and "NOT an overall PASS" in c and "NOT an\n> authorization to start PE-2" in c
    ob = {o["id"]: o["status"] for o in yaml.safe_load(open(R("spec", "pe1_5", "proof_obligations.yaml")))["obligations"]}
    assert ob["OB-3"] == "COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING" and ob["OB-8"] == "NOT ESTABLISHED"      # as the owner set them (docs/90)
    assert "TIMEOUT" in D("91_pe1_5_ob3_composition.md") and "NOT claimed that the two-port property was proved by one solver run" in D("91_pe1_5_ob3_composition.md")
    for name in ("own_l1_1r1w", "own_l1_1rw_latency_2", "own_l1_l1_reset", "agent_progress_within_7", "agent_progress_within_8", "rdown_2_ports"):      # the six timeouts
        assert name in c


def test_the_amendment_is_quoted_verbatim_and_not_applied():
    a = D("93_pe1_5_ac70_amendment.md"); c = D("95_pe1_5_conditional_closure.md")
    text = a[a.index("## 3. The amendment: exact text"):a.index("## 4. Arbitration service")].split("\n", 1)[1].strip()
    assert text in c
    for doc, new in (("39_l1_dma_contract_v3.md", "local ARBITRATION bounds under round robin"), ("30_l1_memory_subsystem.md", "Per LANE REQUEST it is")):
        assert new not in D(doc)                                             # the contract documents are unchanged until the text is approved
    assert "NOT MET" in a and "4 cycles" in a                                # the original failed result is preserved


def test_every_lemma_cited_for_ob3_is_a_recorded_inductive_check():
    rec = {}
    for st in ("pe1_5f3",):
        d = R("results", st, "formal")
        for f in os.listdir(d):
            if f.endswith(".json") and f != "revisions.json" and "_first_run_" not in f:
                for r in json.load(open(os.path.join(d, f))).get("rows", []):
                    rec[r["name"]] = r
    doc = D("91_pe1_5_ob3_composition.md")
    rows = re.findall(r"^\| `([a-z0-9_]+)` \| ([A-Z]+)", doc, re.M)
    assert len(rows) >= 30
    for n, cls in rows:
        assert rec[n]["result_class"].startswith(cls), n
        if n != "rdown_2_ports":
            assert rec[n]["as_planned"] and rec[n]["bmc"] == "PASS" and rec[n]["induction"] == "PASS", n
    assert rec["rdown_2_ports"]["result_class"] == "TIMEOUT"


def test_candidate_configuration_and_unchanged_defaults():
    c = yaml.safe_load(open(R("spec", "pe1_5", "candidate_configuration.yaml"))); run = c["set_by_the_recorded_run"]
    assert (run["L1CFGV"], run["L1OWN"], run["L1OWNRC"], run["L1OWNPR"], run["L1OWNRB"], run["L1POL"], run["SARSRR"], run["SACRM"], run["L1RLAT"], run["L1ORG"]) == (1, 1, 1, 0, 0, 1, 1, 1, 1, 0)
    top = open(R("rtl", "matrix_subsystem_top.sv")).read()
    for p in ("L1CFGV", "L1OWN", "L1OWNRC", "L1OWNPR", "L1OWNRB", "SARSRR", "L1ORG", "SYSA"):
        assert re.search(r"parameter\s+" + p + r"\s*=\s*0\b", top), p         # production defaults unchanged
    # no design logic, no record and no model changed since the stage-f.3 pin
    # (--diff-filter=MD: nothing that existed is modified or deleted; PE-2 planning ADDS model/pe2 and results/pe2, which are not PE-1.5's)
    out = subprocess.run(["git", "diff", "--stat", "--diff-filter=MD", "8f3f0ef", "--", "rtl", "model", "sim", "formal", "results", "synth", "config"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == "", out


def test_after_the_package_review_nothing_is_upgraded_and_nothing_of_pe2_exists():
    """docs/96: OB-2 qualified, OB-3 pending, OB-8 not established; the amendment still not applied; no PE-2 implementation in the repository."""
    ob = {o["id"]: o["status"] for o in yaml.safe_load(open(R("spec", "pe1_5", "proof_obligations.yaml")))["obligations"]}
    assert ob["OB-2"].startswith("ESTABLISHED-COMPOSED — QUALIFIED") and ob["OB-3"].startswith("COMPOSITIONAL PROOF PROPOSED") and ob["OB-8"] == "NOT ESTABLISHED"
    assert "NOT authorized" in D("98_pe2_planning_proposal.md") and "Nothing of PE-2 is started" in D("98_pe2_planning_proposal.md")
    tag = subprocess.run(["git", "rev-parse", "--short", "pe1_5-conditional-closure^{commit}"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    assert tag == "be36f63"                                                  # the reproducibility pin is where it was accepted
    out = subprocess.run(["git", "diff", "--stat", "--diff-filter=MD", "pe1_5-conditional-closure", "--", "rtl", "model", "sim", "formal", "results", "synth", "config", "docs/93_pe1_5_ac70_amendment.md",
                          "docs/30_l1_memory_subsystem.md", "docs/39_l1_dma_contract_v3.md", "docs/60_pe1_5d_ownership_contract_proposed.md"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == "", out


def test_pe2_planning_is_documents_only_and_stops_at_gate_a():
    """docs/99 to docs/104: P0 and P1 only. No PE-2 model code, RTL, result or run exists; the PE-1.5 pin and its contracts are untouched."""
    for n, must in (("99_pe2_planning_authorization.md", "Only P0 and P1 are authorized"), ("100_pe2_architecture_brief.md", "It selects no architecture"),
                    ("103_pe2_workloads_validation_and_simulation_plan.md", "NOTHING IN THIS DOCUMENT HAS BEEN RUN"), ("104_pe2_gate_a_submission.md", "Stopped at Gate A")):
        assert must in D(n), n
    reg = D("101_pe2_inherited_obligations.md")
    for o in ("OB-2", "OB-3", "OB-8", "AC-70", "AC-73", "AC-76", "AC-38, AC-81", "AC-57", "AC-75", "AC-79", "AC-80", "C1", "C2", "C3", "C5", "C6", "C7"):
        assert f"| **{o}**" in reg, o
    assert reg.count("UNCONFIRMED") >= 3 and "NOT ESTABLISHED" in reg and "PARTIALLY SATISFIED" in reg
    assert not os.path.exists(R("rtl", "pe2"))                               # no PE-2 RTL (the models of P2 / P3 are in model/pe2, their records in results/pe2)
    out = subprocess.run(["git", "diff", "--stat", "--diff-filter=MD", "pe1_5-conditional-closure", "--", "rtl", "model/cycle", "model/analytical", "model/planner", "model/config.py", "sim", "formal", "synth", "config",
                          "results/pe1_5f2", "results/pe1_5f3", "results/pe1_5b"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == "", out                                            # the pinned design, the existing models and the PE-1.5 records are untouched (no file of the tag modified or deleted; the Stage 1 observer harness formal/pe2_s1, docs/131, is a new file)
    assert subprocess.run(["git", "diff", "--name-only", "--diff-filter=A", "pe1_5-conditional-closure", "--", "rtl", "sim", "synth", "config"], cwd=ROOT, capture_output=True, text=True).stdout.strip() == ""
