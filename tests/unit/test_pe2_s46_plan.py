"""Stage 4.6 (docs/299, docs/300): the plan stays inside the eight separate allocations (200 + 165 + 80 + 50 + 70 + 120 + 88 + 65 = 838 s), every name is new and was
not attempted before the preregistration (the first 1,238 ledger lines), the two existing allocations are capped at their Stage 4.6 release over the ledger use recorded
before it, every dependency named by docs/299 is present, the new harness files differ from the files they copy only as declared, and the runner patches nothing.
Pure Python: builds and runs nothing."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s46_formal as Z  # noqa: E402

LEDGER_LINES_AT_PREREG = 1238


def _led():
    return [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]


def test_allocations():
    P = Z.plan46(); assert sum(Z.CAPS.values()) == 838
    assert Z.CAPS == {"MA-7": 200, "R46-L": 165, "R46-D": 80, "R46-X4": 50, "R46-X16": 70, "R46-X64": 120, "R46-O": 88, "R45-I": 65}
    use = {a: sum(p["limit"] for p in P if p["allocation"] == a) for a in Z.CAPS}
    assert use == {"MA-7": 200, "R46-L": 165, "R46-D": 78, "R46-X4": 45, "R46-X16": 65, "R46-X64": 120, "R46-O": 88, "R45-I": 65}
    assert {p["allocation"] for p in P} == set(Z.CAPS) and all(p["stage"] == "4.6" for p in P) and len(P) == 40
    m8 = {p["name"].split("_")[1]: 0 for p in P if p["allocation"] == "MA-7"}
    for p in P:
        if p["allocation"] == "MA-7": m8[p["name"].split("_")[1]] += p["limit"]
    assert m8 == {"m8t": 72, "m8l": 94, "m8a": 34}                                    # the docs/291 limits (docs/299 section 2)
    o = {p["name"]: p["limit"] for p in P if p["allocation"] == "R46-O"}
    assert o == {"s46_m11_outctl0_4x4k4": 20, "s46_m11_out0_4x4k4": 24, "s46_m11_outctl1_4x4k4": 20, "s46_m11_out1_4x4k4": 24}
    assert Z.RESERVE == dict(before=2558.2, released=573, after=1985.2)
    assert Z.T.ALLOC is not Z.ALLOC46 and "R46-L" not in Z.T.ALLOC and "R46-L" not in Z.S45.ALLOC45     # no earlier runner's table is modified


def test_existing_allocations_capped_at_their_release():
    led = _led(); res = {e["name"]: e for e in led if e["event"] == "result"}
    for a, u in Z.USED_AT_PREREG.items():
        used = round(sum((res[e["name"]]["cost"] if e["name"] in res else e["limit"]) for e in led if e["event"] == "attempt" and e["allocation"] == a), 1)
        assert used == u, (a, used, u)
        assert Z.ALLOC46[a]["total"] == round(u + Z.CAPS[a], 1)
    ma7 = round(Z.T.ALLOC["MA-7"]["total"] - Z.USED_AT_PREREG["MA-7"], 1)
    assert ma7 == 594.5 and round(ma7 - 200, 1) == 394.5                       # the MA-7 balance reconciled in docs/298 section 6; after RF-1 at most 394.5 remain (VR-1 held)
    assert round(Z.S45.ALLOC45["R45-I"]["total"] - Z.USED_AT_PREREG["R45-I"], 1) == 238.4


def test_names_new_and_prerequisites():
    P = Z.plan46(); names = [p["name"] for p in P]; led = _led()
    assert not (set(names) & {e["name"] for e in led if e["event"] == "attempt"})
    assert not (set(names) & {e["name"] for e in led if e["event"] == "not_run"})          # the Stage 4.5 NOT_RUN names (s45_i2_ind_*) are not reused either
    good = {e["name"] for e in led if e["event"] == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    N = {p["name"]: p for p in P}
    for p in P:
        for d in p["needs"]: assert d in names or d in good, (p["name"], d)
    for n in ("s46_m8t_base_4x4k4", "s46_m8t_ind_4x4k4"): assert {"s45_ilk0_base_4x4k4", "s45_ilk0_ind_4x4k4"} <= set(N[n]["needs"])
    for n in ("s46_m8l_base_4x4k4", "s46_m8l_ind_4x4k4", "s46_m8a_base_4x4k4", "s46_m8a_ind_4x4k4"): assert {"s46_m8t_base_4x4k4", "s46_m8t_ind_4x4k4"} <= set(N[n]["needs"])
    rf2 = {"s45_lcw_base_4x4k4", "s45_lcw_ind_4x4k4", "s46_drc_base_4x4k4", "s46_drc_ind_4x4k4", "s46_xk0_base_4x4k4", "s46_xk0_ind_4x4k4", "s46_xk0_canary_4x4k4"}
    for p in P:
        if p["allocation"] == "R46-O": assert rf2 <= set(p["needs"]), p["name"]
    x4 = {f"s46_xk0_{x}_4x4k4" for x in ("base", "ind", "cover", "canary")}; x16 = {x.replace("4x4k4", "16x16k128") for x in x4}
    for p in P:
        if p["name"].startswith("s46_xk0_") and p["name"].endswith("16x16k128"): assert x4 <= set(p["needs"])
        if p["name"].startswith("s46_xk0_") and p["name"].endswith("64x64k128"): assert x16 <= set(p["needs"])
        if p["name"].startswith("s46_xk0_"): assert not any(d.startswith(("e2_lc2", "s42_", "s45_")) for d in p["needs"])      # XK-0: no lemma
    assert "s46_lcw_ind_16x16k128" in N["s46_lcw_base_64x64k128"]["needs"] and "s46_i2_canary_4x4k4" in N["s46_i2_ind_16x16k128"]["needs"]


def test_models_and_controls():
    G = Z.GROUPS46
    assert G["xk0"]["cut"]("4x4k4") == ["g"] and G["xk0"]["cut"]("64x64k128") == ["g", "conflict"] and G["drc"]["cut"]("4x4k4") == ["g"]
    assert G["lw"]["cut"]("64x64k128") == ["conflict"] and G["lw"]["cut"]("16x16k128") == []
    for g, v in G.items():
        if "ctrl" in v:
            p = G[v["plain"]]; extra = [d for d in v["defines"] if d not in p["defines"]]
            assert len(extra) == 1 and [d for d in p["defines"] if d not in v["defines"]] == [] and v["top"] == p["top"], g
    for g in ("m8t", "m8l", "m8a"): assert "S45_ILK0_A" in G[g]["defines"] and "S4_ANY" in G[g]["defines"]
    assert not any(d.endswith("_A") or d == "S4_ANY" for d in G["xk0"]["defines"])
    assert Z.negative_ok46("m11o0_out_canary:4x4k4", ["u_obs.u_out"]) and not Z.negative_ok46("m11o0_out_canary:4x4k4", [])


def test_new_harness_files_differ_only_as_declared():
    strip = lambda t: [l for l in (re.sub(r"//.*", "", x).strip() for x in t.splitlines()) if l]
    a = strip(open(os.path.join(ROOT, Z.TOPLW)).read()); b = strip(open(os.path.join(ROOT, Z.TOPLW6)).read())
    extra = [l for l in b if l not in a]
    assert extra == ["`ifdef S46_NOK", "a_shape0: assume (!start[0] || (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && n0 >= 1 && n0 <= C));",
                     "a_shape1: assume (!start[1] || (m1 >= 1 && m1 <= R / 2 && n1 >= 1 && n1 <= C));"], extra
    assert len(b) == len(a) + 5                                                   # the three lines above and one `else, one `endif
    assert [l for l in a if l not in b] == []
    a = strip(open(os.path.join(ROOT, "formal/pe2_s44/m11_top.sv")).read()); b = strip(open(os.path.join(ROOT, Z.M11TOP)).read())
    extra = [l for l in b if l not in a]; missing = [l for l in a if l not in b]
    assert missing == ["integer wp; reg wb_eq;"] and all(re.search(r"bk_ok|wb_valid_[ab]\[wp\] && !\(wb_k_[ab]|a_lw_seg|a_lw_cnt", l) for l in extra), extra
    a = strip(open(os.path.join(ROOT, "formal/pe2_s44/m11_obs.sv")).read()); b = strip(open(os.path.join(ROOT, Z.M11OBS)).read())
    assert [l for l in b if l not in a] == [l for l in b if l.startswith("module m11o_obs")]
    out = [l for l in a if "u_out: assert" in l]; assert len(out) == 1 and out[0] in b                      # the Stage 4.4 out line unchanged: the full bundle, no masking
    assert not any(re.search(r"\bv_in\b|\bxv\b", l) for l in b)


def test_property_file_has_nothing_unconditional():
    depth = 0
    for l in open(os.path.join(ROOT, Z.PROPS46)):
        s = re.sub(r"//.*", "", l).strip()
        if s.startswith("`ifdef") or s.startswith("`ifndef"): depth += 1; continue
        if s.startswith("`endif"): depth -= 1; continue
        if s and not s.startswith("`define") and not s.startswith("`else"): assert depth > 0, l


def test_runner_patches_nothing():
    src = open(os.path.join(ROOT, "tools", "pe2_s46_formal.py")).read()
    assert not re.search(r"^\s*(T|S44|S45|M8|M11|S4|X|V|CP|F|FR)\.\w+\s*=[^=]", src, re.M)


def test_committed_plan():
    assert json.load(open(Z.PLAN46))["checks"] == json.loads(json.dumps(Z.plan46()))
