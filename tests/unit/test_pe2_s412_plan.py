"""Stage 4.12 S411-R (docs/332, docs/333): the corrected loader on the RETAINED yosys header format (tests/fixtures/pe2_s412, from the Stage 4.11 netlists) and on
malformed / ambiguous / unexpected netlists; the generalised comparator agrees with the docs/328 comparator on every Stage 4.11 toy; the grant cut, supports and
observations; the plan within the remaining ceilings; the retained hashes equal docs/329; the Route A text conditions (T-3, T-4); the runner patches nothing.
Pure Python: builds and runs nothing."""
import copy, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(__file__))
import pe2_s412_formal as D  # noqa: E402
import pe2_s411_formal as S411  # noqa: E402
import test_pe2_s411_plan as T11  # noqa: E402

rd = lambda p: open(os.path.join(ROOT, p)).read()
FIX = json.load(open(os.path.join(ROOT, "tests/fixtures/pe2_s412/retained_header_format.json")))["files"]


def _write(tmp, name, modules, creator=None):
    p = os.path.join(tmp, name); json.dump(dict(creator=creator or FIX["a.json"]["creator"], modules=modules), open(p, "w")); return p


def _real(fname, body):
    """the retained module header (key, attributes) of `fname` around a toy body"""
    (k, v), = FIX[fname]["modules"].items()
    m = copy.deepcopy(body); m["attributes"] = dict(v["attributes"]); m["parameter_default_values"] = dict(v["parameter_default_values"]); return k, m


def test_loader_on_the_retained_format(tmp_path):
    t = str(tmp_path)
    ka, ma = _real("a.json", T11._toy()); kb, mb = _real("b.json", T11._toy(gate=True))
    assert ka.startswith("$paramod$") and ka.endswith("\\mx_stream_p")            # the Stage 4.11 defect: the key is not the plain name
    pa = _write(t, "a.json", {ka: ma}); pb = _write(t, "b.json", {kb: mb})
    rba = _write(t, "a_rb.json", {k: dict(v) for k, v in FIX["a_rb.json"]["modules"].items()})
    rbb = _write(t, "b_rb.json", {k: dict(v) for k, v in FIX["b_rb.json"]["modules"].items()})
    mod, key, f = D.load_top(pa, "mx_stream_p", D.T.ENGP, "paramod", rba); assert mod is not None and key == ka and not f, f
    mod, key, f = D.load_top(pb, "mx_stream_pk", D.MUT_NS_SRC, "paramod", rbb); assert mod is not None and not f, f
    # the Stage 4.11 lookup fails on this format; the corrected one does not
    try:
        json.load(open(pa))["modules"]["mx_stream_p"]; raise AssertionError("plain key found")
    except KeyError:
        pass
    # renamed form (every new elaboration): plain key, same attributes, the read-back still in the paramod form
    pr = _write(t, "r.json", {"mx_stream_p": ma}); mod, key, f = D.load_top(pr, "mx_stream_p", D.T.ENGP, "renamed", rba); assert mod is not None and not f, f


def test_loader_fails_closed(tmp_path):
    t = str(tmp_path); ka, ma = _real("a.json", T11._toy()); rba = _write(t, "rb.json", {k: dict(v) for k, v in FIX["a_rb.json"]["modules"].items()})
    bad = []
    bad.append(D.load_top(_write(t, "1.json", {ka: ma, "$paramod$" + "0" * 40 + "\\mx_stream_p": ma}), "mx_stream_p", D.T.ENGP, "paramod", rba))      # two modules
    bad.append(D.load_top(_write(t, "2.json", {"$paramod$" + "1" * 40 + "\\mx_stream_pk": ma}), "mx_stream_p", D.T.ENGP, "paramod", rba))         # another engine
    bad.append(D.load_top(_write(t, "3.json", {ka: ma}), "mx_stream_p", D.T.ENGP, "renamed", rba))                                                   # wrong form
    m2 = copy.deepcopy(ma); m2["attributes"]["hdlname"] = "mx_stream_pk"; bad.append(D.load_top(_write(t, "4.json", {ka: m2}), "mx_stream_p", D.T.ENGP, "paramod", rba))
    m3 = copy.deepcopy(ma); del m3["attributes"]["top"]; bad.append(D.load_top(_write(t, "5.json", {ka: m3}), "mx_stream_p", D.T.ENGP, "paramod", rba))
    m4 = copy.deepcopy(ma); m4["attributes"]["src"] = "pe2/stage4.7/dk/mx_stream_pk.v:1.1-2.2"; bad.append(D.load_top(_write(t, "6.json", {ka: m4}), "mx_stream_p", D.T.ENGP, "paramod", rba))
    m5 = copy.deepcopy(ma); del m5["cells"]; bad.append(D.load_top(_write(t, "7.json", {ka: m5}), "mx_stream_p", D.T.ENGP, "paramod", rba))
    open(os.path.join(t, "8.json"), "w").write("{not json"); bad.append(D.load_top(os.path.join(t, "8.json"), "mx_stream_p", D.T.ENGP, "paramod", rba))
    bad.append(D.load_top(_write(t, "9.json", {}), "mx_stream_p", D.T.ENGP, "paramod", rba))
    other = _write(t, "rb2.json", {k: dict(v) for k, v in FIX["b_rb.json"]["modules"].items()})                                               # read-back of the other engine
    bad.append(D.load_top(_write(t, "10.json", {ka: ma}), "mx_stream_p", D.T.ENGP, "paramod", other))
    two = {k: dict(v) for k, v in FIX["a_rb.json"]["modules"].items()}; k2 = [k for k in two if "mx_cell" in k][0]; two[k2]["attributes"] = dict(two[k2]["attributes"], top="1")
    bad.append(D.load_top(_write(t, "11.json", {ka: ma}), "mx_stream_p", D.T.ENGP, "paramod", _write(t, "rb3.json", two)))                    # two tops in the read-back
    for i, (mod, key, f) in enumerate(bad):
        assert mod is None and f, (i, f)


def test_comparator_agrees_with_docs328_on_every_toy():
    toys = [(T11._toy(), T11._toy(gate=True)), (T11._toy(), T11._toy()), (T11._toy(), T11._toy("or", gate=True)), (T11._toy(), T11._toy(leak=True, gate=True)),
            (T11._toy(free=True), T11._toy(free=True, gate=True)), (T11._toy(), T11._toy(gate=True, acc_rev=True))]
    keys = ("findings", "registers", "register_bits_unmatched", "outputs", "output_bits_unmatched", "start_leak", "free_in_compared", "delta_seen", "boundary_reads_write_ports", "register_list")
    for a, b in toys:
        r1, r2 = S411.compare(a, b), D.compare2(a, b)
        assert {k: r1[k] for k in keys} == {k: r2[k] for k in keys}
        assert S411.struct_ok(r1) == S411.struct_ok(r2) and S411.struct_control_ok(r1) == S411.struct_control_ok(r2)


def _gtoy(acc_reads_g=False, write=False, gate=True):
    """the Stage 4.11 toy with a grant wire g = x & a feeding a second register q (and, optionally, acc's driver; optionally a write port w into acc's cone)"""
    m = T11._toy(gate=gate)
    m["ports"]["wa_valid"] = dict(direction="input", bits=[50])
    m["cells"]["g_g"] = T11._c("$and", dict(A=[4], B=[2], Y=[51]), T11.AB)
    m["cells"]["ffq"] = T11._c("$dff", dict(CLK=[5], D=[51], Q=[52]), dict(CLK="input", D="input", Q="output"), {"WIDTH": "00000000000000000000000000000001", "CLK_POLARITY": "1"})
    m["netnames"]["g"] = dict(bits=[51]); m["netnames"]["q"] = dict(bits=[52])
    if acc_reads_g or write:
        src = 51 if acc_reads_g else 50
        m["cells"]["g_acc2"] = T11._c("$and", dict(A=[3], B=[src], Y=[12]), T11.AB)
    return m


def test_grant_cut_supports_and_observations():
    r = D.compare2(_gtoy(gate=False), _gtoy(), D.CUTS2, observe=["g", "r", "q", "a", "nope"])
    assert not r["findings"] and not r["register_bits_unmatched"] and r["boundary_reads_grant"] == dict(acc=False, st_refused=False)
    assert r["boundary_reads_write_ports"]["acc"] is False and "in:start" in r["support"]["acc"]["a"] and not any(x.startswith("in:wa_") for x in r["support"]["acc"]["b"])
    assert r["observed"]["g"]["found"] == dict(a=True, b=True) and r["observed"]["nope"]["found"] == dict(a=False, b=False)
    r1 = D.compare2(_gtoy(gate=False), _gtoy(), D.CUTS1, observe=["g"]); assert r1["observed"]["g"]["matched"] and not r1["observed"]["g"]["start"]
    r = D.compare2(_gtoy(gate=False, acc_reads_g=True), _gtoy(acc_reads_g=True), D.CUTS2); assert r["boundary_reads_grant"]["acc"] is True and "cut:g" in r["support"]["acc"]["a"]
    r = D.compare2(_gtoy(gate=False, write=True), _gtoy(write=True), D.CUTS1); assert r["boundary_reads_write_ports"]["acc"] is True and "in:wa_valid" in r["support"]["acc"]["b"]
    m = _gtoy(); m["netnames"]["g"] = dict(bits=[2]); r = D.compare2(_gtoy(gate=False), m, D.CUTS2); assert any("cut `g`" in x for x in r["findings"])   # g must be internally driven


def test_init_and_ff_census():
    m = _gtoy(); m["netnames"]["q"]["attributes"] = {"init": "0"}
    assert D.init_attrs(m) == ["q"] and D.init_attrs(_gtoy()) == []
    c = D.ff_census(_gtoy()); assert c["$dff"] == dict(bits=2, controls=["CLK:clk"])                      # an input-port bit by its port name (R-21 finding 4)


def test_plan_ceilings_and_order():
    P = D.pland(); N = {p["name"]: p for p in P}
    four = [p for p in P if p["allocation"] == "S411-4"]
    assert [p["name"] for p in four] == ["s412_csr_4x4k4", "s412_st_4x4k4", "s412_cb1_4x4k4", "s412_cb2_4x4k4", "s412_b1_4x4k4", "s412_b2_4x4k4"]
    assert len({p["model"] for p in four if p["mode"] != "reanalysis"}) == 5 and N["s412_csr_4x4k4"]["model"] == "st:e2mut:4x4k4" and N["s412_csr_4x4k4"]["limit"] == 0
    assert sum(p["limit"] for p in four) == 100 and D.CAPS == {"S411-4": 180, "S411-16": 240, "S411-64": 480}
    lim = {(p["mode"], p["allocation"], p.get("expect", "PASS")): p["limit"] for p in P}
    old = {p["name"]: p for p in S411.pland()}
    for p in P:                                                               # the docs/328 limits, depths, models and modes unchanged
        if p["name"] == "s412_csr_4x4k4": continue
        o = old["s411" + p["name"][4:]]
        assert (p["model"], p["mode"], p["depth"], p["limit"], p.get("expect"), p.get("trace")) == (o["model"], o["mode"], o["depth"], o["limit"], o.get("expect"), o.get("trace"))
    for n, p in N.items():
        if not n.endswith("4x4k4"): assert {m for m in N if m.endswith("4x4k4")} <= set(p["needs"])
        if n.endswith("64x64k128"): assert {m for m in N if m.endswith("16x16k128")} <= set(p["needs"])
    assert N["s412_st_4x4k4"]["needs"] == ["s412_csr_4x4k4"] and set(N["s412_b1_4x4k4"]["needs"]) == {"s412_cb1_4x4k4", "s412_st_4x4k4"}
    led = [json.loads(l) for l in open(D.T.LEDGER)]
    assert not ({p["name"] for p in P} & {e.get("name") for e in led[:LEDGER_AT_PREREG]})
    el = S411.elaborations()[:2]
    assert [(e["event"], e["alloc"], e["ident"]) for e in el] == [("begin", "S411-4", "st:e2mut:4x4k4"), ("end", "S411-4", "st:e2mut:4x4k4")] and D.USED_BEFORE["S411-4"] == 1


LEDGER_AT_PREREG = 1514                                                  # the ledger lines when docs/333 was committed (checked by test_ledger_length_at_prereg)


def test_ledger_length_at_prereg():
    import subprocess
    r = subprocess.run(["git", "log", "--format=%H", "-1", "--", D.PREREG], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not r: return                                                          # before the preregistration commit: the current ledger is the one
    n = len(subprocess.run(["git", "show", f"{r}:{os.path.relpath(D.T.LEDGER, ROOT)}"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines())
    assert n == LEDGER_AT_PREREG, n


def test_retained_hashes_are_docs329():
    t = rd("docs/329_pe2_stage4_11_results.md")
    for n, h in D.RETAINED.items(): assert f"`{n}`" in t and f"`{h}`" in t
    assert D.mutant_text().count("dr[p] + 2'd2") == 1 and D.MUT_NS_SRC == "build/pe2_s4/formal411/src/mut_ns/mx_stream_pk.v"


def test_route_a_property_text():
    """T-3: the transferred lines (and the props-local definitions they read) read none of start, st_refused, out_data, out1_data; every engine-side name is resolved"""
    names, consts = D.observed_names()
    assert not set(names) & set(D.FORBIDDEN_READS) and "acc" in names and len(names) >= 30
    for p, mac in D.PROPS_T:
        lines, local, eng = D.prop_reads(p, mac)
        assert len(lines) == {"S4_L": 31, "S42_DRL": 14}[mac]
        for l in lines + [local[n] for n in local]:
            assert not re.search(r"(?<![\w.])(start|st_refused|out_data|out1_data)\b", l), l
    eng = rd(D.T.ENGP)
    for n in names: assert re.search(rf"\b(wire|reg|input|output)\b[^;]*\b{n}\b", eng), n                       # every name is an engine net
    pk = rd(D.S411.PK)
    for n in consts: assert re.search(rf"\b(localparam|parameter)\b[^;]*\b{n}\b", eng) and re.search(rf"\b(localparam|parameter)\b[^;]*\b{n}\b", pk), n
    dl = lambda p: [re.sub(r"//.*", "", l).strip() for l in rd(p).splitlines() if re.search(r"\blocalparam\b", re.sub(r"//.*", "", l))]
    assert dl(D.T.ENGP) == dl(D.S411.PK)                                     # the constants are the same text in both engines


def test_route_a_environment_text():
    """T-4 (runner function, used by the route decision; review R-21 findings 3, 11)"""
    assert D.env_text_ok() == []


def test_guards_and_ghosts_of_the_transferred_lines():
    """review R-21 finding 5: the enclosing guards of the transferred lines read only rst_n, s4_live and $past; no transferred line reads a props-local register
    other than s4_live"""
    for p, mac in D.PROPS_T:
        L = [re.sub(r"//.*", "", l) for l in rd(p).splitlines()]
        idx = [i for i, l in enumerate(L) if f"`{mac} (" in l]
        for i in range(idx[0] - 3, idx[-1] + 1):
            l = L[i]
            if f"`{mac} (" in l: l = l.split(f"`{mac}", 1)[0]
            for m in re.finditer(r"\bif\s*\((.*?)\)\s*(begin|`)", l):
                assert D._ids(m.group(1)) <= {"rst_n", "s4_live"}, (p, l)
        lines, local, eng = D.prop_reads(p, mac)
        regs = {n for n in local if re.search(rf"\breg\b[^;]*\b{n}\b", rd(p))}
        reach = set()
        todo = set().union(*[D._ids(l.split(f"`{mac}", 1)[1]) for l in lines])
        while todo:
            n = todo.pop()
            if n in reach: continue
            reach.add(n)
            if n in local: todo |= D._ids(local[n])
        assert reach & regs <= {"s4_live"}, sorted(reach & regs)


def _good():
    names, _ = D.observed_names()
    ob = {n: dict(found=dict(a=True, b=True), matched=True, start=False, free=False) for n in names + ["g"]}
    sup = dict(acc=dict(a=["in:start", "reg:cst"], b=["in:start", "reg:cst"]), st_refused=dict(a=["in:start"], b=["in:start"]))
    core = dict(findings=[], register_bits_unmatched=[], output_bits_unmatched=[], start_leak=dict(a=[], b=[]), free_in_compared=[], boundary_reads_write_ports=dict(acc=False, st_refused=False),
                boundary_reads_grant=dict(acc=False, st_refused=False), support=sup, observed=ob)
    rep = dict(core, delta_seen=dict(acc_driver_differs=True, st_refused_differs=True), grant_cut=copy.deepcopy(core), init_attributes=dict(a=[], b=[]),
               ff_census=dict(a={"$adff": dict(bits=3, controls=["ARST:rst_n"])}, b={"$adff": dict(bits=3, controls=["ARST:rst_n"])}))
    res = {n: "PASS" for n in D.E2_PREMISES + ("s412_st_4x4k4", "s412_b1_4x4k4", "s412_b2_4x4k4")}
    return rep, res


def test_route_decision_table():
    rep, res = _good(); assert D.route_decide(rep, res, [])[1] == "A"
    r, q = _good(); q["s412_st_4x4k4"] = "DUT_FAILURE"; assert D.route_decide(r, q, [])[1] == "STOP"
    r, q = _good(); q["s46_drc_ind_4x4k4"] = None; assert D.route_decide(r, q, [])[1] == "STOP"
    r, q = _good(); q["s412_b2_4x4k4"] = "TIMEOUT"; assert D.route_decide(r, q, [])[1] == "STOP"
    r, q = _good(); r["boundary_reads_write_ports"]["acc"] = True; r["support"]["acc"]["a"].append("in:wb_valid"); assert D.route_decide(r, q, [])[1] == "B"
    r, q = _good(); r["support"]["acc"]["a"].append("free:XZ"); assert D.route_decide(r, q, [])[1] == "STOP"           # R-21 finding 2: not B
    r, q = _good(); r["boundary_reads_write_ports"]["acc"] = True; r["support"]["acc"]["a"] += ["in:wa_valid", "free:XZ"]; assert D.route_decide(r, q, [])[1] == "STOP"
    r, q = _good(); r["grant_cut"]["support"]["acc"]["b"].append("cut:g"); assert D.route_decide(r, q, [])[1] == "STOP"
    r, q = _good(); r["grant_cut"]["boundary_reads_grant"]["acc"] = True; assert D.route_decide(r, q, [])[1] == "C"
    r, q = _good(); r["observed"]["cm"]["matched"] = False; assert D.route_decide(r, q, [])[1] == "C"
    r, q = _good(); r["grant_cut"]["observed"]["pv"]["found"]["b"] = False; assert D.route_decide(r, q, [])[1] == "C"
    r, q = _good(); assert D.route_decide(r, q, ["env"])[1] == "C"
    r, q = _good(); r["init_attributes"]["b"] = ["x"]; assert D.route_decide(r, q, [])[1] == "C"
    r, q = _good(); r["grant_cut"]["register_bits_unmatched"] = ["rr[0]"]; assert D.route_decide(r, q, [])[1] == "C"
    r, q = _good(); r["observed"]["g"]["start"] = True; assert D.route_decide(r, q, [])[1] == "C"
    r, q = _good(); r["grant_cut"] = dict(observation_error="x"); assert D.route_decide(r, q, [])[1] in ("C", "STOP")


def test_observed_unpacked_array_elements():
    """review R-21 finding 1: an unpacked array appears as `n[<int>]` netnames after memory_map"""
    a = T11._toy(); b = T11._toy(gate=True)
    for m in (a, b): m["netnames"]["arr[1]"] = dict(bits=[7]); m["netnames"]["arr[0]"] = dict(bits=[4]); m["netnames"]["arrx"] = dict(bits=[2])
    r = D.compare2(a, b, observe=["arr", "nope"])
    assert r["observed"]["arr"]["elements"] == ["arr[0]", "arr[1]"] and r["observed"]["arr"]["matched"] and r["observed"]["arr"]["width"] == 2
    assert r["observed"]["nope"]["found"] == dict(a=False, b=False)
    b["netnames"]["arr[1]"] = dict(bits=[8]); assert not D.compare2(a, b, observe=["arr"])["observed"]["arr"]["matched"]
    del b["netnames"]["arr[1]"]; assert D.compare2(a, b, observe=["arr"])["observed"]["arr"]["found"] == dict(a=True, b=True) and "matched" not in D.compare2(a, b, observe=["arr"])["observed"]["arr"]


def test_acc_parity_and_observation_never_raises():
    a = T11._toy(); a["netnames"]["acc"] = dict(bits=[6]); b = T11._toy(gate=True); b["netnames"]["acc"] = dict(bits=[6])
    r1, r2 = S411.compare(a, b), D.compare2(a, b); assert r1["findings"] == r2["findings"] and r2["findings"]         # a 1-bit acc: the same finding, once
    r = D.compare2(T11._toy(), T11._toy(gate=True)); r0 = S411.compare(T11._toy(), T11._toy(gate=True)); assert (r["nodes"], r["xz"]) == (r0["nodes"], r0["xz"])
    m = T11._toy(gate=True); m["netnames"]["bad"] = dict(bits=[999]); m2 = T11._toy(); m2["netnames"]["bad"] = dict(bits=[999])
    r = D.compare2(m2, m, observe=["bad"]); assert D.S411.struct_ok(r)                                                 # an undriven observed bit: recorded, verdict unchanged


def test_retained_check_detects_tampering(tmp_path):
    for n in D.RETAINED: (tmp_path / n).write_text("x")
    f = D.retained_ok(str(tmp_path)); assert len(f) == len(D.RETAINED) and all("docs/329 records" in x for x in f)
    os.remove(tmp_path / "a.json"); assert any("missing" in x for x in D.retained_ok(str(tmp_path)))


def test_loader_ties_parameters(tmp_path):
    t = str(tmp_path); ka, ma = _real("a.json", T11._toy()); rba = _write(t, "rb.json", {k: dict(v) for k, v in FIX["a_rb.json"]["modules"].items()})
    assert D.load_top(_write(t, "ok.json", {ka: ma}), "mx_stream_p", D.T.ENGP, "paramod", rba)[0] is not None
    ma["parameter_default_values"]["R"] = "00000000000000000000000000001000"
    mod, _, f = D.load_top(_write(t, "bad.json", {ka: ma}), "mx_stream_p", D.T.ENGP, "paramod", rba); assert mod is None and any("parameter" in x for x in f)


def test_runner_patches_nothing_and_counts_every_elaboration():
    src = rd("tools/pe2_s412_formal.py")
    assert not re.search(r"^\s*(T|S4|S49|S410|S411|X|V|CP|F|FR)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
    body = src[src.index("def build_struct("):]; body = body[:body.index("\ndef ", 1)]
    assert "S411._elab_begin(" in body and body.index("S411._elab_begin(") < body.index("FR.ys(") and "rename -top {top}" in body and '"renamed"' in body
    body = src[src.index("def reanalyse("):]; body = body[:body.index("\ndef ", 1)]
    assert "FR.ys(" not in body and "_elab_begin(" not in body and '"paramod"' in body and body.count("retained_ok()") == 2 and "open(os.path.join(ROOT, MUT_NS_SRC)).read()" in body
    assert "S411.struct_control_ok(rep)" in src and "S411.struct_ok(rep)" in src
