"""Record checks of the Stage 3 final scoped acceptance and the Stage 4 contract proposal (docs/249 to docs/253): committed text, committed ledgers and read-only git at fixed revisions; nothing is built or run."""
import json, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
BASE, DEC = "14ba93d", "2a50d0c"
D = {n: rd(f) for n, f in ((249, "docs/249_pe2_stage3_final_scoped_acceptance_and_stage4_contract_preparation_decision.md"), (250, "docs/250_pe2_stage3_final_scoped_acceptance_record.md"),
                           (251, "docs/251_pe2_stage4_persistent_accumulation_implementation_contract_proposed.md"), (252, "docs/252_pe2_stage4_acceptance_and_dependency_matrix_proposed.md"),
                           (253, "docs/253_pe2_stage4_implementation_sequence_verification_plan_budgets_and_open_decisions.md"))}

def test_documentation_only_nothing_executed_or_changed_since_the_residual_submission():
    assert git("diff", "--name-only", BASE, DEC).split() == ["docs/249_pe2_stage3_final_scoped_acceptance_and_stage4_contract_preparation_decision.md"]
    for f in ("rtl", "pe2", "formal", "tb", "tools", "results", "model", "spec", "legacy", "provenance", "sim", "synth", "config") + tuple(n for n in git("ls-tree", "--name-only", BASE, "docs/").split() if "/101_" not in n):
        assert git("diff", "--name-only", BASE, DEC, "--", f) == "", f                                       # at the decision record
    assert git("ls-tree", "-r", "--name-only", DEC, "--", "pe2").split() == ["pe2/stage3/rtl/mx_stream_r.v"]                                # no Stage 4 RTL exists
    assert git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63")
    used = 0.0
    for st in ("pe2_s3c", "pe2_s3f", "pe2_s3g"):
        used += sum(e["cost"] for e in map(json.loads, git("show", BASE + f":results/{st}/ledger.jsonl").splitlines()) if e["event"] == "result" and not str(e.get("allocation", "")).startswith("RP"))
    assert round(used + 3661.8, 1) == 5416.8 and "| solver-seconds in all | | | | 5,416.8 |" in D[250]

def test_final_record_says_what_the_owner_decided_and_no_more():
    r = D[250]
    for x in ("**STAGE 3 ACCEPTED WITHIN THE APPROVED ISOLATED SINGLE-JOB CONTRACT AND EXPLICIT ASSUMPTIONS, WITH TWO RECORDED FORMAL VERIFICATION LIMITATIONS.**", "**Unconditional verification closure is not claimed.**",
              "| **VL-1** |", "| **VL-2** |", "**NOT ESTABLISHED**", "**is not a substitute**", "**No.** A-7's own sentence", "**Yes, by reference, and only so:**", "acceptance exception AX-1", "**S4-SA**", "**S4-FL**", "**OPEN**",
              "not complete integrated fault reporting", "not established across aborts", "**3 established, 4 TIMEOUT**", "**1,204.7**", "322 passed, 1 FAILED", "323 passed", "the excluded tests are not re-established", "**Stage 3 execution is closed.**",
              "not independent toolchain verification, not human sign-off", "an **observed common feature**", "**not supported**"): assert x in r, x
    assert D[249].count("Stage 4 implementation is not yet authorized") >= 2 and "No original acceptance criterion and no preregistration is rewritten" in r
    assert git("diff", "--name-only", "cb2eeb2", "HEAD", "--", "docs/226_pe2_stage3_governing_contract.md", "docs/227_pe2_stage3_preregistration.md") == ""        # the original criterion and preregistration are untouched
    a7 = [l for l in rd("docs/226_pe2_stage3_governing_contract.md").split("\n") if l.startswith("| **A-7**")][0]; assert "the launch gate itself is proved" in a7 and "snapshot" not in a7
    f3 = [l for l in rd("docs/227_pe2_stage3_preregistration.md").split("\n") if l.startswith("| 4 | **F-3**")][0]; assert "its slot's scale snapshot equals the references" in f3

def test_stage4_proposal_is_a_proposal_and_keeps_the_classes_apart():
    c, m, p = D[251], D[252], D[253]
    assert "**Stage 4 implementation is NOT authorized; nothing here is approved.**" in c and "Nothing is approved, built or run" in m and "Nothing of this plan has been executed" in p
    for x in ("KPRODUCT_MAX = 32,768, PROVISIONAL", "**with no spare bit**", "**The Stage 3 invariant A-8 does not establish product-level safety.**", "**Reference-configuration validity alone does not give L-3, L-4, L-5.**", "obligation S4-SA", "obligation S4-FL",
              "**the whole product is invalidated**", "**No global prohibition on a completion in the cycle of a fault**", "129 x 65,025 = 8,388,225 < 2^23", "**Stage 4 pulls no converter RTL and no converter proof forward**", "**at most one live logical product per independently operating partition**",
              "**nothing is converted, rounded, narrowed or drained between FIRST and LAST.**", "**IO-K OPEN**", "Local fault semantics are not integrated fault reporting"): assert x in c, x
    assert 129 * 65025 == 8388225 < 2 ** 23 < 130 * 65025 == 8453250 and 32768 * 65025 * 2 ** 24 < 2 ** 55 and 15 + 16 + 24 == 56 - 1
    ids = lambda pre, t: re.findall(r"^\| \*?\*?(" + pre + r"-\d+)\*?\*? ", t, re.M)
    assert re.findall(r"^\| \*\*(M-\d+)\*\* ", m, re.M) == [f"M-{i}" for i in range(1, 13)] and ids("V", m) == [f"V-{i}" for i in range(1, 8)] and ids("P", m) == [f"P-{i}" for i in range(1, 10)] and ids("S", m) == [f"S-{i}" for i in range(1, 5)]
    assert "**Stage 4 acceptance needs M-1 to M-12.** Nothing else is a condition." in m and "A criterion never cites a proof-plan item by name" in m and "**A group whose cover or negative control did not finish is not established**" in m
    crit = m[m.index("## 2. Mandatory criteria"):m.index("## 3. Verification obligations")]; assert not re.search(r"\bP-\d", crit) and "| **M-6**" in crit and "(VL-1)" in crit and "(VL-2)" in crit and "AE-1" in m
    assert ids("U", p) == [f"U-{i}" for i in range(1, 19)] and all(f"[U-{i}]" in c + m + p for i in range(1, 15))
    assert "| | | planned | **176** |" in p and 44 + 30 + 32 + 36 + 30 + 4 == 176 and "total proposed | **14,100** |" in p and 1500 + 1500 + 900 + 300 + 3000 + 2400 + 2400 + 1200 + 900 == 14100 and "**Not executed.**" in p
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 24.")[1]
    for x in ("**S4-SA** (new)", "**S4-FL** (new)", "**NOT AUTHORIZED; NOT STARTED.**", "**IO-K** | OPEN", "IO-F1 to IO-F5", "OB-2, OB-3, OB-8; C1 to C3", "AE-1 full-range W 56 converter correctness"): assert x in reg, x
