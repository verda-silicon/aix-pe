"""Stage 4.8 (docs/311, docs/312): four separate allocations (200 + 240 + 240 + 65 = 745 s), every name new (first 1,352 ledger lines), the existing allocations capped at
their release over the recorded use, the RF-1b groups differ from Stage 4.6's only by the shape lines, the XK-0 covers restate s46_props.vh lines 49-51, the RF-2
components partition the u_out comparison, independent obligations are not chained, and the runner patches nothing. Pure Python: builds and runs nothing."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s48_formal as Z  # noqa: E402

LEDGER_LINES_AT_PREREG = 1352


def _led():
    return [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]


def test_allocations():
    P = Z.plan48()
    assert Z.CAPS == {"MA-7": 200, "R48-O": 240, "R48-X": 240, "R45-I": 65} and sum(Z.CAPS.values()) == 745
    assert {a: sum(p["limit"] for p in P if p["allocation"] == a) for a in Z.CAPS} == Z.CAPS
    m8 = {}
    for p in P:
        if p["allocation"] == "MA-7": m8[p["name"].split("_")[1]] = m8.get(p["name"].split("_")[1], 0) + p["limit"]
    assert m8 == {"m8t": 72, "m8l": 94, "m8a": 34}
    assert Z.RESERVE == dict(before=1765.2, released=480, after=1285.2) and len(P) == 51


def test_existing_allocations_capped():
    led = _led(); res = {e["name"]: e for e in led if e.get("event") == "result"}
    for a, u in Z.USED_AT_PREREG.items():
        used = round(sum((res[e["name"]]["cost"] if e["name"] in res else e["limit"]) for e in led if e.get("event") == "attempt" and e["allocation"] == a), 1)
        assert used == round(u, 1), (a, used, u)
    assert round(Z.T.ALLOC["MA-7"]["total"] - Z.USED_AT_PREREG["MA-7"], 1) == 583.3
    assert round(Z.S45.ALLOC45["R45-I"]["total"] - Z.USED_AT_PREREG["R45-I"], 1) == 218.4


def test_names_new_and_prerequisites():
    P = Z.plan48(); names = [p["name"] for p in P]; led = _led()
    assert not (set(names) & {e["name"] for e in led if e.get("event") in ("attempt", "not_run")})
    good = {e["name"] for e in led if e.get("event") == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    for p in P:
        for d in p["needs"]:
            assert d in names or d in good, (p["name"], d)
            assert not d.endswith("__trace")
    N = {p["name"]: p for p in P}
    for c in Z.comps("4x4k4"):                                        # independent components: each needs only the prerequisites and its partition's controls
        for q in (0, 1):
            n = N[f"s48_m11d_{c}{q}_4x4k4"]; ctl = [d for d in n["needs"] if d.startswith("s48_m11d_")]
            assert ctl == [f"s48_m11d_ctla0{q}_4x4k4" if c[0] in "ab" else f"s48_m11d_ctloif{q}_4x4k4"], n["name"]      # review R-15 finding 1
            assert n["recorded_model_sha256"] == Z.M11D_SHA[n["model"]]
    for p in P:
        if p["name"].endswith("_64x64k128") and p["allocation"] == "R48-X":
            assert {"s48_xkc0_cover_16x16k128", "s48_xkc1_cover_16x16k128", "s48_xkc2_cover_16x16k128"} <= set(p["needs"])     # the cover prerequisite kept
    for n in ("s48_m8l_base_4x4k4", "s48_m8a_base_4x4k4"): assert {"s48_m8t_base_4x4k4", "s48_m8t_ind_4x4k4", "s48_m8t_canary_4x4k4"} <= set(N[n]["needs"])
    assert not any(d.startswith("s48_m8l") for d in N["s48_m8a_base_4x4k4"]["needs"]) and not any(d.startswith("s48_m8a") for d in N["s48_m8l_base_4x4k4"]["needs"])
    i2 = N["s48_i2_canary_4x4k4"]; assert i2["mode"] == "induction" and i2["depth"] == 3 and i2["model"] == "g46:i2_c:4x4k4"


def test_groups_differ_only_as_declared():
    G, H = Z.GROUPS48, Z.S46.GROUPS46
    for g in ("m8t", "m8t_c"): assert G[g]["defines"] == H[g]["defines"] + ["S48_SHP"] or G[g]["defines"] == H[g]["defines"][:-1] + ["S48_SHP", H[g]["defines"][-1]]
    for g in ("m8l", "m8l_c", "m8a", "m8a_c"): assert sorted(G[g]["defines"]) == sorted(H[g]["defines"] + ["S48_SHP_A"])
    for g in ("xk0", "xk0_c"): assert G[g]["defines"] == H[g]["defines"] and G[g]["top"] == H[g]["top"]


def test_xk0_covers_restate_stage46():
    s46 = open(os.path.join(ROOT, Z.S46.PROPS46)).read().splitlines()
    s48 = open(os.path.join(ROOT, Z.PROPS48)).read()
    for n, tag in ((49, "c_xk_pk"), (50, "c_xk_row"), (51, "c_xk_col")):
        stmt = re.search(r"cover \((.*)\);", s46[n - 1]).group(1)
        assert f"[{tag}]" in s46[n - 1] and re.search(r"cover \(" + re.escape(stmt) + r"\);\s+// \[" + tag + r"\]", s48), tag


def test_component_partition_on_a_synthetic_bundle():
    po = [("pout_a", i) for i in range(5)]; pq = [("pout_b", i) for i in range(5)]
    rows = [["a_h[0]", "v_h[0]", "f_h[0]"], ["a_h[5]", "v_h[5]", "f_h[5]"]]; cols = [f"b_v[{j}]" for j in range(4)]
    cin = [r[0] for r in rows] + [r[1] for r in rows] + [r[2] for r in rows] + cols
    w = lambda x: 19 if x.startswith(("a_h", "b_v")) else 1
    ia = [("u0." + x, i) for x in cin for i in range(w(x))] + [("u0.en", 0)]; ib = [("u1." + x, i) for x in cin for i in range(w(x))] + [("u1.en", 0)]
    ea = [("u0.g_conv[%d].ebase" % j, i) for j in range(4) for i in range(11)]; eb = [("u1.g_conv[%d].ebase" % j, i) for j in range(4) for i in range(11)]
    parts, f = Z.partition_bits(0, "4x4k4", po, pq, ia, ib, ea, eb, rows, cols)
    assert f == [] and sorted(parts) == sorted(Z.comps("4x4k4"))
    assert parts["a1"][2] == [b for b in ia if b[0][3:] in rows[1]] and parts["e2"][4] == ea[22:33] and parts["en"][2] == [("u0.en", 0)]
    _, f2 = Z.partition_bits(0, "4x4k4", po, pq, ia, ib, ea[:-1], eb[:-1], rows, cols)
    assert f2                                                         # a missing scale bit is detected
    _, f3 = Z.partition_bits(0, "4x4k4", po, pq, ia, ib, ea, eb, [rows[0], ["a_h[9]", "v_h[9]", "f_h[9]"]], cols)
    assert f3                                                         # a row net left out of every component: ia not partitioned (review R-15 finding 3)


def test_runner_patches_nothing():
    src = open(os.path.join(ROOT, "tools", "pe2_s48_formal.py")).read()
    assert not re.search(r"^\s*(T|S4|S44|S45|S46|S47|M8|M11|X|V|CP|F|FR)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
