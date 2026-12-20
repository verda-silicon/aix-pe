"""Stage 4.11 (docs/327, docs/328): the structural-first KL-1 / KL-2 plan within its size ceilings, the source premises of the cut (start, pos_ok and cfg_ok reach only acc
and st_refused, in E2 and in the intermediate), the mutants' replacements, the structural comparator on synthetic netlists (match, injected delta, start leak,
free cell, cut), and that the runner patches nothing and counts every elaboration. Pure Python: builds and runs nothing."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s411_formal as D  # noqa: E402

rd = lambda p: open(os.path.join(ROOT, p)).read()


def code(p):
    return [re.sub(r"//.*", "", l) for l in rd(p).splitlines()]


def test_plan_and_ceilings():
    P = D.pland()
    assert D.CAPS == {"S411-4": 180, "S411-16": 240, "S411-64": 480} and sum(D.CAPS.values()) == 900 and D.ELAB_CAPS == {a: 6 for a in D.CAPS}
    for a in D.CAPS:
        mine = [p for p in P if p["allocation"] == a]
        assert sum(p["limit"] for p in mine) <= D.CAPS[a] and len({p["model"] for p in mine}) <= 6
        assert all(p["limit"] <= (180 if a == "S411-64" else 120) for p in mine)
    assert all(p["limit"] == 0 for p in P if p["mode"] == "structural") and all(p["mode"] == "bmc" and p["depth"] == 2 for p in P if p["mode"] != "structural")
    N = {p["name"]: p for p in P}
    four = [n for n in N if n.endswith("4x4k4")]
    for n, p in N.items():
        if not n.endswith("4x4k4"): assert set(four) <= set(p["needs"]), n          # the larger sizes after every 4x4 check
        if n.endswith("64x64k128"): assert {m for m in N if m.endswith("16x16k128")} <= set(p["needs"]), n
    led = {json.loads(l).get("name") for l in list(open(D.T.LEDGER))[:1505]}          # the ledger at the preregistration (df46da7)
    assert not (set(N) & led)


def test_source_premises_of_the_cut():
    for p in (D.T.ENGP, D.PK):
        c = code(p)
        start = [l for l in c if re.search(r"\bstart\b", l) and "input" not in l]
        assert [l.strip() for l in start] == ["assign acc = start & ready & cfg_ok;", "assign st_refused = start & ready & ~cfg_ok;"], (p, start)
        uses = lambda w: [l.strip() for l in c if re.search(rf"\b{w}\b", l) and not re.match(rf"\s*(assign\s+{w}\b|wire\b)", l)]
        assert [l for l in uses("cfg_ok")] == ["assign acc = start & ready & cfg_ok;", "assign st_refused = start & ready & ~cfg_ok;"], p
        pos = [l for l in c if re.search(r"\bpos_ok\b", l) and not re.match(r"\s*(assign\s+pos_ok|wire)", l)]
        assert [l.strip() for l in pos] == ["assign cfg_ok = ~abort & pos_ok;"], (p, pos)
    shp = [l for l in code(D.PK) if "shp_ok" in l]
    assert all("shp_ok" in l and ("wire [1:0] shp_ok" in l or "pos_ok[" in l) for l in shp) and len([l for l in shp if "pos_ok[" in l]) == 2


def test_mutants():
    src = rd(D.PK)
    for a, b in D.MUT_NS + D.MUT_ADM: assert src.count(a) == 1 and a != b
    shp_line = [l for l in src.splitlines() if "wire [1:0] shp_ok" in l or "(m0 != 0) && (m0 <=" in l]
    assert any(D.MUT_ADM[0][0] in l for l in shp_line)                     # the admission delta is inside shp_ok, not in klen_ok


def _mod(cells, ports, nets):
    return dict(ports=ports, cells=cells, netnames=nets)


def _c(t, conns, dirs, params=None):
    return dict(type=t, parameters=params or {}, port_directions=dirs, connections=conns)


AB = dict(A="input", B="input", Y="output")


def _toy(d_expr="and", leak=False, free=False, gate=False, acc_rev=False, extra=None):
    """a toy engine: inputs a, start, x, clk; acc = start & a (cut; `gate`: start & a & x, the D-K' analogue); r (FF) <= acc op x; output o = r;
    output st_refused = start & !a (`gate`: start & !(a & x))"""
    ports = {"a": dict(direction="input", bits=[2]), "start": dict(direction="input", bits=[3]), "x": dict(direction="input", bits=[4]), "clk": dict(direction="input", bits=[5]),
             "o": dict(direction="output", bits=[7]), "st_refused": dict(direction="output", bits=[9])}
    cells = {"g_acc": _c("$and", dict(A=[3], B=[20 if gate else 2], Y=[6]), AB), "g_acc2": _c("$and", dict(A=[3], B=[4], Y=[12]), AB),
             "g_d": _c("$" + d_expr, dict(A=[6], B=[3 if leak else (11 if free else 4)], Y=[8]), AB),
             "ff": _c("$dff", dict(CLK=[5], D=[8], Q=[7]), dict(CLK="input", D="input", Q="output"), {"WIDTH": "00000000000000000000000000000001", "CLK_POLARITY": "1"}),
             "g_ref": _c("$and", dict(A=[3], B=[10], Y=[9]), AB), "g_n": _c("$not", dict(A=[20 if gate else 2], Y=[10]), dict(A="input", Y="output"))}
    if gate: cells["g_sh"] = _c("$and", dict(A=[2], B=[4], Y=[20]), AB)
    if free: cells["fr"] = _c("$anyseq", dict(Y=[11]), dict(Y="output"))
    cells.update(extra or {})
    nets = {"acc": dict(bits=[12, 6] if acc_rev else [6, 12]), "r": dict(bits=[7]), "o": dict(bits=[7])}
    return _mod(cells, ports, nets)


def test_comparator_on_synthetic_netlists():
    r = D.compare(_toy(), _toy(gate=True)); assert D.struct_ok(r), r                       # identical behind the cut, the delta seen in acc's driver and st_refused
    r = D.compare(_toy(), _toy()); assert not D.struct_ok(r) and not r["delta_seen"]["acc_driver_differs"]     # no delta seen: not a PASS (R-20 finding 5)
    r = D.compare(_toy(), _toy("or", gate=True)); assert not D.struct_ok(r) and r["register_bits_unmatched"] == ["o[0]"]     # an injected next-state delta is UNMATCHED
    r = D.compare(_toy(), _toy(leak=True, gate=True)); assert r["start_leak"]["b"] == ["o[0]"] and not D.struct_ok(r)         # start outside the cut is a leak
    r = D.compare(_toy(free=True), _toy(free=True, gate=True)); assert r["free_in_compared"] and not D.struct_ok(r)           # a free cell never matches and is reported
    assert r["outputs"]["st_refused"] == "BOUNDARY"


def test_cut_by_position_and_findings():
    r = D.compare(_toy(), _toy(gate=True, acc_rev=True))                  # R-20 finding 1: acc's bits in the other order: o reads acc[0] in a, acc[1] in b
    assert r["register_bits_unmatched"] == ["o[0]"]
    r = D.compare(_toy(), _toy(gate=True, extra={"u": _c("$foo", dict(A=[2], Y=[30]), dict(A="input", Y="output"))}))
    assert any("allow-list" in x for x in r["findings"])                  # an unknown cell type is a finding
    r = D.compare(_toy(), _toy(gate=True, extra={"m": _c("$mem_v2", dict(), dict())}))
    assert any("memories" in x or "allow-list" in x for x in r["findings"])
    r = D.compare(_toy(), _toy(gate=True, extra={"dup": _c("$not", dict(A=[2], Y=[8]), dict(A="input", Y="output"))}))
    assert any("more than one driver" in x for x in r["findings"])
    ex = {"g_o2": _c("$or", dict(A=[7], B=[4], Y=[31]), AB)}
    a = _toy(extra=ex); b = _toy(gate=True, extra={"g_o2": _c("$xor", dict(A=[7], B=[4], Y=[31]), AB)})
    a["ports"]["o2"] = b["ports"]["o2"] = dict(direction="output", bits=[31])
    assert D.compare(a, b)["output_bits_unmatched"] == ["o2[0]"]           # an unmatched output


def test_ff_per_bit_reset_value():
    def two(arst):
        m = _toy(gate=arst == "10")
        m["cells"]["ff2"] = _c("$adff", dict(CLK=[5], ARST=[2], D=[4, 4], Q=[40, 41]), dict(CLK="input", ARST="input", D="input", Q="output"),
                               {"WIDTH": "00000000000000000000000000000010", "ARST_VALUE": arst, "CLK_POLARITY": "1", "ARST_POLARITY": "1"})
        m["netnames"]["q2"] = dict(bits=[40, 41]); return m
    r = D.compare(two("01"), two("10")); assert sorted(r["register_bits_unmatched"]) == ["q2[0]", "q2[1]"]
    r = D.compare(two("01"), _toy(gate=True) | {}); assert any("register" in x for x in r["findings"])


def test_boundary_observer_cycle0_only():
    t = rd(D.KLBND)
    assert t.count("if (init) b_") == 4 and "if (init) a_seq: assume (sa == sb);" in t
    assert "assert ((~(st & rdy & ~lg) | ra) == 2'b11);" in t and "b_ref: assert (ra == rb);" in t and "b_ref: assert ((ra & lg) == (rb & lg));" in t


def test_runner_patches_nothing_and_counts_every_elaboration():
    src = rd("tools/pe2_s411_formal.py")
    assert not re.search(r"^\s*(T|S4|S44|S45|S46|S47|S48|S49|S410|X|V|CP|F|FR)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
    for fn in ("def build_struct(", "def build_bound("):
        body = src[src.index(fn):]; body = body[:body.index("\ndef ", 1)]
        assert "_elab_begin(" in body and body.index("_elab_begin(") < body.index("FR.ys(")
