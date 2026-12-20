"""Record of the Stage 4.13 submission (docs/339) at the fixed revision 72927b1: the soundness gate stopped the recovery with nothing run; both ledgers unchanged
from Stage 4.12 (b30791a); the comparator, runners, harnesses, E2 and the intermediate unchanged; the retained hashes as docs/329 / docs/334; nothing merged."""
import subprocess, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REV, BASE, LEDGER_REV = "72927b1", "e711483", "b30791a"
show = lambda p, r=REV: subprocess.run(["git", "show", f"{r}:{p}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def test_nothing_ran():
    for p in ("results/pe2_s4/formal_ledger.jsonl", "results/pe2_s4/p1d_elaborations.jsonl", "results/pe2_s4/s412_csr_4x4k4_report.json"):
        assert show(p) == show(p, LEDGER_REV)


def test_only_documents_changed():
    d = subprocess.run(["git", "diff", "--name-only", BASE, REV], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert d and all(x.startswith("docs/") or x == "README.md" for x in d), d
    assert {"docs/337_pe2_stage4_13_decision.md", "docs/338_pe2_undefined_bit_semantics.md", "docs/339_pe2_stage4_13_submission.md"} <= set(d)


def test_gate_record_states_the_stop():
    t = show("docs/338_pe2_undefined_bit_semantics.md")
    assert "the U-2 premise is not established" in t and "R-22" in t and "5628c13240f670b97aaaca3d47940c4afb8ff572" in t
    sys.path.insert(0, os.path.join(ROOT, "tools")); import pe2_s412_formal as D
    for n, h in D.RETAINED.items(): assert h[:8] in t
