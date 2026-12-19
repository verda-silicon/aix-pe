#!/usr/bin/env python3
"""PE-2 Stage 4.1 (docs/274 section 2): the EVIDENCE APPLICABILITY MATRIX, computed from the ledgers, the plan and the recorded scripts. Nothing is run.
Engines: E0 = first ENG-P (b2047b0, sha256 661e1eea...); E1 = corrected (d3c2d56, 33928168...); E2 = Stage 4.1 AM-31 (b1e0f11, aced694c...).
Change E0 -> E1: cleanup-flag race at slot retirement; product slot released by an abort out of LIVE / FINAL. Change E1 -> E2: reference storage protected after the abort of a
LIVE / FINAL product with a launched slot. Both changes are enabled ONLY by an abort or an acknowledgment while a persistent product exists.
    python3 tools/pe2_s41_applicability.py   -> results/pe2_s4/applicability.json"""
import collections, glob, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
import pe2_s4_plan as PL  # noqa: E402

def _pm1_e2():
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results/pe2_s4/formal_ledger.jsonl"))]; res = {e["name"]: e["class"] for e in L if e["event"] == "result"}
    return all(res.get(f"e2_pm1_{m}_{s}") == "PASS" for s in ("4x4k4", "16x16k128", "64x64k128") for m in ("base", "ind"))


PM1_E2 = _pm1_e2()


def sim():
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results/pe2_s4/sim_ledger.jsonl"))]; res = {e["name"]: e for e in L if e["event"] == "result"}
    P = {p["name"]: p for p in PL.sim()}; scripts = {os.path.basename(f)[:-7]: f for f in glob.glob(os.path.join(ROOT, "build/pe2_s4/directed/*/*.script"))}
    E1 = {n for n, p in P.items() if p.get("rerun_reason", "").startswith("repetition")} | {"px_abort_staged_resident_8_c"}; out = []
    for e in L:
        if e["event"] != "attempt": continue
        n = e["name"]; p = P[n]; r = res[n]; eng = "E1" if n in E1 else "E0"
        if p.get("stage") == "4.1":                                 # version 2: the Stage 4.1 runs are on E2 unless the plan names an earlier engine (the monitor control)
            eng = "E0" if p.get("engine_rev") == "b2047b0" else "E2"
            cat = "NEGATIVE CONTROL ON E0: the monitor discrepancy found, as expected" if (eng == "E0" and r["class"] == "EXPECTED_NEGATIVE") else "FINAL-ENGINE (E2) EVIDENCE" if (eng == "E2" and r["class"] == "PASS") else "SUPERSEDED or OPEN (not passing: its own disposition in docs/273, docs/276)"
            out.append(dict(name=n, engine=eng, kind="stage 4.1", result=r["class"], category=cat)); continue
        if p["bench"] in ("legacy", "directed3"): kind = "single-job"
        else:
            s = scripts.get(n); txt = open(s).read().splitlines() if s else None
            kind = "no script" if txt is None else "abort/ack" if any(l.startswith(("X ", "Y ")) for l in txt) else "no abort/ack"
        if r["class"] != "PASS": cat = "SUPERSEDED or OPEN (not passing: its own disposition in docs/273, docs/276)"
        elif kind == "single-job": cat = PM1_E2 and "REUSABLE ON E2: no product input; both changes unreachable; condition met: the pm1 product machine (ENG-P tied off = ENG-R) established on E2 at 4 x 4, 16 x 16, 64 x 64" or "CONDITIONALLY REUSABLE: no product input; both changes unreachable; condition: the pm1 product machine established on E2"
        elif kind == "no abort/ack": cat = "UNAFFECTED WITH JUSTIFIED CORRESPONDENCE: neither change is enabled without an abort or acknowledgment"
        elif eng == "E0": cat = "AFFECTED: re-establishment required (repeated on E1 or E2 where listed)"
        else: cat = "AFFECTED BY E1 -> E2 ONLY IF a configuration action follows an abort of a LIVE / FINAL product while its slot remains: CONDITIONALLY REUSABLE; the AM-31 behaviour itself re-established on E2 by the S41-LIFE runs (7 PASS, 1 scenario defect)"
        out.append(dict(name=n, engine=eng, kind=kind, result=r["class"], category=cat))
    return out

def formal():
    L = [json.loads(l) for l in open(os.path.join(ROOT, "results/pe2_s4/formal_ledger.jsonl"))]; res = {e["name"]: e for e in L if e["event"] == "result"}; out = []
    for e in L:
        if e["event"] != "attempt": continue
        n = e["name"]; r = res[n]["class"]
        e2 = n.startswith(("e2_", "s41_"))                          # version 2: the Stage 4.1 checks are on E2 (the engine has not changed since b1e0f11)
        if e2 and n.endswith("__trace"): cat = "DIAGNOSTIC: never evidence"
        elif e2: cat = "FINAL-ENGINE (E2) EVIDENCE" if r in ("PASS", "EXPECTED_NEGATIVE") else "SUPERSEDED or OPEN (not established)"
        elif n.startswith("cb_"): cat = "UNAFFECTED: the pinned cell only; engine-independent"
        elif n.endswith("__trace"): cat = "DIAGNOSTIC: never evidence"
        elif r not in ("PASS", "EXPECTED_NEGATIVE"): cat = "SUPERSEDED or OPEN (not established)"
        else: cat = "ON E1: the E1 -> E2 change is in the control cone; re-establishment on the final engine required (T9)"
        out.append(dict(name=n, engine="E2" if e2 else "cell" if n.startswith("cb_") else "E0/E1", result=r, category=cat))
    return out

if __name__ == "__main__":
    s, f = sim(), formal(); json.dump(dict(simulation=s, formal=f), open(os.path.join(ROOT, "results/pe2_s4/applicability.json"), "w"), indent=1)
    for k, v in sorted(collections.Counter((x["engine"], x["category"]) for x in s).items()): print("sim", v, k)
    for k, v in sorted(collections.Counter((x["engine"], x["category"]) for x in f).items()): print("formal", v, k)
