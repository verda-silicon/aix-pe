"""Stage 4.2 (decision docs/278 section 14): runner and evidence-integrity validation over the RECORDED Stage 4.1 campaign at the fixed revision 8808da4.
Pure Python over the committed ledgers and manifests; nothing is built or run."""
import collections, hashlib, json, os, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REV = "8808da4"
show = lambda p, rev=REV: subprocess.run(["git", "show", f"{rev}:{p}"], cwd=ROOT, capture_output=True, check=True).stdout
E2, E1 = "aced694c132cbb3af3b1acea15439eaf982d4b4595eeaf7f43f49e5b4061500d", "339281682e9b94afa6abedeb60dfe64004628cbb431f0168802ab828e785ba57"

def _ledger():
    L = [json.loads(l) for l in show("results/pe2_s4/formal_ledger.jsonl").decode().splitlines() if l.strip()]
    att = [e["name"] for e in L if e["event"] == "attempt"]; res = {e["name"]: e for e in L if e["event"] == "result"}
    return L, att, res, att[att.index("pm2_ind_4x4k4__trace"):]

def test_candidate_and_property_hashes():
    """every Stage 4.1 attempt ran on E2 (the first, the M-2 trace diagnostic, on E1 before AM-31), from a clean tree, with the property file of its recorded revision"""
    _, _, _, a41 = _ledger(); props = {}; eng = collections.Counter()
    for n in a41:
        m = json.loads(show(f"results/pe2_s4/manifests/formal__{n}.json")); rev = m["repository"]["revision"]; eng[m["sources"]["pe2/stage4/rtl/mx_stream_p.v"]] += 1
        assert m["repository"]["dirty"] == [], n
        props.setdefault(rev, hashlib.sha256(show("formal/pe2_s4/engp_props.vh", rev)).hexdigest()); assert m["sources"]["formal/pe2_s4/engp_props.vh"] == props[rev], n
    assert eng == {E2: len(a41) - 1, E1: 1}

def test_solver_log_association():
    """each kept solver log agrees with its own check's class (its status line, or none for a kill), except the two entries of erratum E-4: a TIMEOUT whose kept
    log carries another check's status. (Byte-identical logs of different checks are legitimate: a short log holds only timestamps and step lines.)"""
    _, att, res, _ = _ledger(); wrong = []
    for n in att:
        d = res[n]["data"]; lp = d.get("solver_log")
        if not lp: continue
        lg = show(lp).decode(); assert hashlib.sha256(show(lp)).hexdigest() == d["solver_log_sha256"], n
        st = "PASS" if ("Status: PASSED" in lg or "Status: passed" in lg) else "FAIL" if ("Status: FAILED" in lg or "Status: failed" in lg) else None
        want = {"PASS": "PASS", "VACUOUS": None, "DUT_FAILURE": "FAIL", "EXPECTED_NEGATIVE": "FAIL", "TIMEOUT": None}[res[n]["class"]]
        if res[n]["class"] == "VACUOUS": continue                   # erratum E-3: the solver passed; the runner's cover count decided
        if st != want: wrong.append(n)
    assert sorted(wrong) == ["e2_pm2m_ind_4x4k4", "s41_relm_base_4x4k4"]
    assert res["e2_pm2m_ind_4x4k4"]["class"] == "TIMEOUT" and res["s41_relm_base_4x4k4"]["class"] == "TIMEOUT"

def test_negative_control_models_differ_from_their_plain_models():
    """every Stage 4.1 control model differs from the plain model of its group and size, except the two relation controls of erratum E-5 (not evidence)"""
    _, _, res, a41 = _ledger(); plain = collections.defaultdict(set); ctl = {}
    for n in a41:
        d = res[n]["data"]; m = res[n].get("info", {}) or {}
        mdl = json.loads(show(f"results/pe2_s4/manifests/formal__{n}.json"))["config"]; mdl = eval(mdl)["model"] if isinstance(mdl, str) else mdl["model"]
        if "model_sha256" not in d: continue
        (ctl.__setitem__(n, (mdl.replace("_canary", ""), d["model_sha256"])) if "_canary:" in mdl else plain[mdl].add(d["model_sha256"]))
    same = sorted(n for n, (p, h) in ctl.items() if h in plain[p]); assert same == ["s41_relm_canary_4x4k4", "s41_relm_canary_4x4k4__r2"]
    assert res["s41_relm_canary_4x4k4__r3"]["class"] == "EXPECTED_NEGATIVE" and res["s41_relm_canary_4x4k4__r3"]["data"]["asserts_failed"] == ["u_obs.e_data"]
    # the corrected control applies to the accepted relation proof: the proof's model is the plain model the control was derived from (same harness, same size)
    assert res["s41_relm_ind_4x4k4__r2"]["data"]["model_sha256"] == res["s41_relm_base_4x4k4__r2"]["data"]["model_sha256"] == res["s41_relm_canary_4x4k4"]["data"]["model_sha256"]

def test_preflight_refusal_starts_nothing():
    """after a refused preflight no job of that batch is attempted before the next accepted preflight (erratum E-6 batches included)"""
    L, _, _, _ = _ledger(); refused = []; ok_after = {}
    for i, e in enumerate(L):
        if e["event"] == "preflight" and e["outcome"] != "OK": refused.append((i, set(e["jobs"])))
    for i, jobs in refused:
        for e in L[i + 1:]:
            if e["event"] == "preflight": break
            assert not (e["event"] == "attempt" and e["name"] in jobs), (i, e["name"])
    E6 = [e for e in L if e["event"] == "preflight" and e.get("n") in (607, 643)]
    assert len(E6) == 2 and all(e["outcome"] != "OK" for e in E6)

def test_classification_and_accounting():
    """every attempt has exactly one result; classes are the policy's; TIMEOUT costs equal their limits (killed); Stage 4.1 cost and class totals as submitted"""
    L, att, res, a41 = _ledger(); lim = {e["name"]: e["limit"] for e in L if e["event"] == "attempt"}
    assert len(att) == len(set(att)) and set(att) <= set(res)
    for n in att:
        c = res[n]["class"]; assert c in ("PASS", "EXPECTED_NEGATIVE", "TIMEOUT", "DUT_FAILURE", "VACUOUS", "ERROR", "NEGATIVE_NOT_FOUND"), (n, c)
        if c == "TIMEOUT": assert abs(res[n]["cost"] - lim[n]) <= 1.0, n
        assert res[n]["cost"] <= lim[n] + 1.0, n
    assert round(sum(res[n]["cost"] for n in a41), 1) == 2413.2
    assert collections.Counter(res[n]["class"] for n in a41) == {"PASS": 78, "EXPECTED_NEGATIVE": 22, "TIMEOUT": 15, "DUT_FAILURE": 6, "VACUOUS": 3}
