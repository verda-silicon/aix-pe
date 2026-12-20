"""Stage 4.7 (docs/304, docs/305): the plan stays inside the two new allocations (30 + 190 = 220 s), every name is new and was not attempted before the preregistration
(the first 1,319 ledger lines), the diagnostic runs the identical recorded model, the Q-1 group is one chain with every reduced-size check before the 64 x 64 checks, the
Q-1 property block restates the Stage 4.5 I-l block with only the declared reads replaced, and the runner patches nothing. Pure Python: builds and runs nothing."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s47_formal as Z  # noqa: E402

LEDGER_LINES_AT_PREREG = 1319


def _led():
    return [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]


def test_allocations():
    P = Z.plan47()
    assert Z.CAPS == {"R47-T": 30, "R47-Q": 190} and sum(Z.CAPS.values()) == 220
    assert {a: sum(p["limit"] for p in P if p["allocation"] == a) for a in Z.CAPS} == Z.CAPS
    assert Z.RESERVE == dict(before=1985.2, released=220, after=1765.2)
    assert len(P) == 15 and all(p["stage"] == "4.7" for p in P)
    assert not (set(Z.ALLOC47) & set(Z.T.ALLOC)) and not (set(Z.ALLOC47) & set(Z.S46.ALLOC46))      # new allocations; no expired E2 allocation reused


def test_names_new_and_prerequisites():
    P = Z.plan47(); names = [p["name"] for p in P]; led = _led()
    assert not (set(names) & {e["name"] for e in led if e.get("event") in ("attempt", "not_run")})
    good = {e["name"] for e in led if e.get("event") == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    for p in P:
        for d in p["needs"]: assert d in names or d in good, (p["name"], d)


def test_diagnostic_is_the_identical_failed_check():
    led = _led(); r = [e for e in led if e.get("event") == "result" and e["name"] == "s46_m8t_ind_4x4k4"]
    assert len(r) == 1 and r[0]["class"] == "DUT_FAILURE" and r[0]["data"]["asserts_failed"] == ["formal/pe2_s44/m8_props.vh:80.9-80.68"]
    a = [e for e in led if e.get("event") == "attempt" and e["name"] == "s46_m8t_ind_4x4k4"][0]
    t = [p for p in Z.plan47() if p["allocation"] == "R47-T"]
    assert len(t) == 1 and t[0]["name"] == "s46_m8t_ind_4x4k4__trace" and t[0]["trace"] and t[0]["limit"] == 30
    assert t[0]["model"] == a["info"]["model"] and t[0]["mode"] == a["info"]["mode"] and t[0]["depth"] == a["info"]["depth"]
    assert t[0]["recorded_model_sha256"] == r[0]["data"]["model_sha256"] == Z.TRACE_SHA


def test_q1_chain_and_order():
    Q = [p for p in Z.plan47() if p["allocation"] == "R47-Q"]
    for i, p in enumerate(Q): assert [q["name"] for q in Q[:i]] == [n for n in p["needs"] if n.startswith("s47_")], p["name"]      # one chain: stop at the first failure
    order = [p["name"] for p in Q]
    assert order[:4] == ["s47_m5qx_base_4x4k4", "s47_m5qx_ind_4x4k4", "s47_m5qx_canary_4x4k4", "s47_m5qx_canaryr_4x4k4"] and order[-2:] == ["s47_m5q_base_64x64k128", "s47_m5q_ind_64x64k128"]
    big = Q[-1]["needs"]
    for n in order[:-1]: assert n in big
    assert {"s45_m5r_base_64x64k128", "s45_m5r_ind_64x64k128", "e2_lc2_base_64x64k128", "e2_lc2_ind_64x64k128", "s42_m5h3_base_64x64k128", "s42_m5h3_ind_64x64k128"} <= set(big)
    L = {p["name"]: p["limit"] for p in Q}
    assert L["s47_m5q_base_64x64k128"] == 30 and L["s47_m5q_ind_64x64k128"] == 60 and sum(L.values()) == 190
    assert [p["name"] for p in Q if p.get("expect") == "NEGATIVE"] == ["s47_m5qx_canary_4x4k4", "s47_m5qx_canaryr_4x4k4", "s47_m5q_canary_4x4k4"]
    assert all(p["mode"] == "induction" for p in Q if p["name"].startswith("s47_m5qx_canary"))          # review R-13 finding 1: the CR-1 controls see a free state
    assert not any(d.endswith("__trace") for p in Z.plan47() for d in p["needs"])                        # review R-13 finding 9: a diagnostic is never a prerequisite


def _code(lines):
    return [l for l in (re.sub(r"//.*", "", x).strip() for x in lines) if l and not l.startswith("`")]


REN = ["s45_vl1", "s45_fl1", "s45_vl", "s45_fl", "s45_f0i", "s45_avi", "s45_l1", "s45_lr", "s45_l", "s45_en", "s45_rci", "s45_y", "s45_qp", "s45_qc", "s45_n"]
NEW = {"s45_vl1": "s47_vl1", "s45_fl1": "s47_fl1", "s45_vl": "s47_vl", "s45_fl": "s47_fl", "s45_f0i": "s47_f0", "s45_avi": "s47_avr"}


def test_q1_restates_the_stage45_block():
    s45 = open(os.path.join(ROOT, Z.PROPS45)).read().splitlines()
    assert s45[197] == "`ifdef S45_Q_ON" and s45[218] == "`ifdef S45_M5L" and s45[241] == "`endif" and s45[243] == "`endif"
    drop = re.compile(r"^(\(\* anyconst \*\) reg \[CW:0\] s45_l;|always @\(posedge clk\) a_l45:|wire s45_avi =|wire s45_vl =|wire s45_vl1 =|wire s45_f0i =)")
    a = [l for l in _code(s45[197:244]) if not drop.match(l)]
    for n in REN: a = [re.sub(rf"\b{n}\b", NEW.get(n, n.replace("s45_", "s47_")), l) for l in a]
    s47 = open(os.path.join(ROOT, Z.PROPS47)).read().splitlines()
    i = max(k for k, l in enumerate(s47) if l == "`ifdef S47_M5Q")
    b = _code(s47[i:])
    assert a == b
    sel = "\n".join(_code(s47))                                                   # the replaced reads: exactly the AND-OR selections of docs/301 section 2.1
    for w in ("wire s47_avr = |(s47_ro & s45_av);", "wire s47_fl = |(s47_lo & s47_frow);", "wire s47_vl1 = |(s47_lo1 & s47_vrow), s47_fl1 = |(s47_lo1 & s47_frow);", "wire s47_f0 = s47_frow[0];",
              "wire [C:0] s47_lo1 = s47_lo >> 1;", "assume ($onehot(s47_ro) && s47_ro[s45_r]);", "assume ($onehot(s47_lo) && s47_lo[s47_l]);"):
        assert w in sel, w
    assert sel.count("wire s47_vl = |(s47_lo & s47_vrow);") == 2 and sel.count("wire s47_vl = |(s47_lo1 & s47_vrow);") == 1      # the CR-1 control is the only wrong selection


def test_prelude_defines_only():
    t = _code(open(os.path.join(ROOT, Z.PRE47)).read().splitlines())
    assert t == []
    raw = [l.strip() for l in open(os.path.join(ROOT, Z.PRE47)) if l.strip().startswith("`")]
    assert raw == ["`ifdef S47_M5Q", "`define S45_M5_ON", "`define S45_PR assume", "`endif", "`ifdef S47_M5QX", "`define S45_M5_ON", "`define S45_Q_ON", "`endif"]


def test_runner_patches_nothing():
    src = open(os.path.join(ROOT, "tools", "pe2_s47_formal.py")).read()
    assert not re.search(r"^\s*(T|S4|S44|S45|S46|X|V|CP|F)\.\w+(\.\w+)*\s*=[^=]", src, re.M)
    assert not re.search(r"setattr\(", src)
