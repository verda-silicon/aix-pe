"""Record checks of the Stage 4 acceptance submission (docs/273) against the ledgers: pure Python, nothing is built or run."""
import collections, hashlib, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subprocess
REV = "1f3cb3d"                                                     # the submission revision: a record test compares a FIXED revision (Stage 4.1 grows the ledgers and changed the engine)
show = lambda p: subprocess.run(["git", "show", f"{REV}:{p}"], cwd=ROOT, capture_output=True, check=True).stdout
rd = lambda p: show(p).decode()
L = lambda p: [json.loads(l) for l in rd(p).splitlines() if l.strip()]

def test_ledgers_match_the_submission():
    s = L("results/pe2_s4/sim_ledger.jsonl"); att = [e for e in s if e["event"] == "attempt"]; res = {e["name"]: e["class"] for e in s if e["event"] == "result"}
    assert len(att) == 236 and collections.Counter(res[e["name"]] for e in att) == {"PASS": 231, "INFRA_FAILURE": 2, "DUT_FAILURE": 3}
    f = L("results/pe2_s4/formal_ledger.jsonl"); fa = [e for e in f if e["event"] == "attempt"]; fr = {e["name"]: e for e in f if e["event"] == "result"}
    assert len(fa) == 56 and collections.Counter(fr[e["name"]]["class"] for e in fa) == {"PASS": 41, "EXPECTED_NEGATIVE": 7, "TIMEOUT": 4, "DUT_FAILURE": 3, "VACUOUS": 1}
    assert round(sum(fr[e["name"]]["cost"] for e in fa), 1) == 897.3 and max(fr[e["name"]]["cost"] for e in fa) == 487.5 and fr["pm1_ind_64x64k128"]["class"] == "PASS"
    for n in ("lc_ind_64x64k128", "k_ind_64x64k128", "fl_ind_64x64k128", "cb_ind__r2", "st_ref_64x64k128", "st_xc_64x64k128", "st_inst_64x64k128"): assert fr[n]["class"] == "PASS", n
    for n in ("sc_base_4x4k4", "sc_cover_4x4k4", "sc_canary_4x4k4"): assert fr[n]["class"] == "TIMEOUT"
    assert fr["pm2_ind_4x4k4__r2"]["class"] == "DUT_FAILURE"

def test_submission_text_and_engine():
    d = rd("docs/" + [x for x in os.listdir(os.path.join(ROOT, "docs")) if x.startswith("273_")][0])
    for x in ("NOT A FULL ACCEPTANCE", "No unconditional verification closure is declared", "**Met: M-1, M-3 (listed properties), M-10, M-12. Partly met: M-4, M-8, M-9. Not met by required type: M-2, M-5, M-6, M-7, M-11.**", "62,529 VALIDATED", "57 OBSERVED-ONLY", "The Stage 3 limitation VL-1 is NOT discharged", "no human sign-off", "CI: NO RESULT"): assert x in d, x
    assert hashlib.sha256(show("pe2/stage4/rtl/mx_stream_p.v")).hexdigest() == "339281682e9b94afa6abedeb60dfe64004628cbb431f0168802ab828e785ba57"
    assert hashlib.sha256(show("pe2/stage3/rtl/mx_stream_r.v")).hexdigest().startswith("2cd7c9f3")
    assert "## 28." in rd("docs/101_pe2_inherited_obligations.md")
