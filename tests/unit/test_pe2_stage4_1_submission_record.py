"""Record checks of the Stage 4.1 submission (docs/277) against the ledgers at the FIXED revision de23bda (the last ledger change before the submission): pure Python, nothing is built or run."""
import collections, hashlib, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REV = "de23bda"
show = lambda p, rev=REV: subprocess.run(["git", "show", f"{rev}:{p}"], cwd=ROOT, capture_output=True, check=True).stdout
L = lambda p: [json.loads(l) for l in show(p).decode().splitlines() if l.strip()]

def test_formal_ledger_matches_the_submission():
    f = L("results/pe2_s4/formal_ledger.jsonl"); att = [e["name"] for e in f if e["event"] == "attempt"]; res = {e["name"]: e for e in f if e["event"] == "result"}
    a41 = att[att.index("pm2_ind_4x4k4__trace"):]
    assert len(att) - len(a41) == 56 and len(a41) == 124
    assert collections.Counter(res[n]["class"] for n in a41) == {"PASS": 78, "EXPECTED_NEGATIVE": 22, "TIMEOUT": 15, "DUT_FAILURE": 6, "VACUOUS": 3}
    assert round(sum(res[n]["cost"] for n in a41), 1) == 2413.2 and max(res[n]["cost"] for n in a41) == 373.2
    for g in ("e2_pm1", "e2_lc2", "e2_fl", "s41_gh4", "s41_sca"):
        for s in ("4x4k4", "16x16k128", "64x64k128"):
            for m in ("base", "ind"): assert res[f"{g}_{m}_{s}"]["class"] == "PASS", (g, m, s)
    for n in ("e2_pm2m_ind_4x4k4__r2", "s41_relm_ind_4x4k4__r2", "s41_scc_cover_4x4k4__r2", "s41_scd_ind_4x4k4", "s41_scb_ind_16x16k128", "s41_scc_ind_16x16k128"): assert res[n]["class"] == "PASS", n
    assert res["s41_relm_canary_4x4k4__r3"]["class"] == "EXPECTED_NEGATIVE" and res["s41_relm_canary_4x4k4__r3"]["data"]["asserts_failed"] == ["u_obs.e_data"]
    for n in ("e2_pm2m_ind_16x16k128__r2", "s41_relm_base_16x16k128__r2", "s41_scb_ind_64x64k128", "s41_scc_ind_64x64k128", "s41_scd_ind_16x16k128"): assert res[n]["class"] == "TIMEOUT", n

def test_simulation_ledger_and_engine():
    s = L("results/pe2_s4/sim_ledger.jsonl"); att = [e["name"] for e in s if e["event"] == "attempt"]; res = {e["name"]: e["class"] for e in s if e["event"] == "result"}
    assert len(att) == 262 and collections.Counter(res[n] for n in att[236:]) == {"PASS": 24, "DUT_FAILURE": 1, "EXPECTED_NEGATIVE": 1}
    assert hashlib.sha256(show("pe2/stage4/rtl/mx_stream_p.v")).hexdigest() == "aced694c132cbb3af3b1acea15439eaf982d4b4595eeaf7f43f49e5b4061500d"
    assert subprocess.run(["git", "diff", "--quiet", "b1e0f11", REV, "--", "pe2/"], cwd=ROOT).returncode == 0
    assert hashlib.sha256(show("pe2/stage3/rtl/mx_stream_r.v")).hexdigest().startswith("2cd7c9f3")
