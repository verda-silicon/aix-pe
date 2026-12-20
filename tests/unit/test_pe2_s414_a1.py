"""Stage 4.14 A1 (docs/340 section 3, docs/341): host-only controls of the final-model comparator through its entry points (compare_final, s_ok, cs_ok,
obs_correspondence, json_smt_tie) on fixtures shaped like the final two-copy design after async2sync (a public register behind its reset multiplexer, the
internal flip-flop output read only there), a directly registered memory word, the observer's sa / sb, kl_top's kept output pairs. Builds and runs nothing."""
import copy, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s414_a1 as A  # noqa: E402

AB = dict(A="input", B="input", Y="output"); MUXD = dict(A="input", B="input", S="input", Y="output"); FFD = dict(CLK="input", D="input", Q="output")
W1 = "00000000000000000000000000000001"


class Toy:
    """two copies u0 / u1 of a toy engine in one module: acc[1:0] = start & ok; register r (async-reset, behind a reset multiplexer) with D = f(acc, r, x);
    register m (a memory word, plain flip-flop) with D = x; outputs done = r, ready = m, st_refused = start & ~ok"""
    def __init__(self):
        self.n = 100; self.cells = {}; self.nets = {}
        self.ports = {"clk": self.port("input", 1), "rst_n": self.port("input", 1), "start": self.port("input", 2), "x": self.port("input", 1)}
        for c in ("u0", "u1"): self.copy(c)
        self.top_regs = []
    def bit(self):
        self.n += 1; return self.n
    def port(self, d, w):
        return dict(direction=d, bits=[self.bit() for _ in range(w)])
    def cell(self, name, t, conns, dirs, params=None):
        self.cells[name] = dict(type=t, parameters=params or {}, port_directions=dirs, connections=conns); return conns
    def copy(self, c, **o):
        P = self.ports; s = P["start"]["bits"]; x = P["x"]["bits"][0]; rst = P["rst_n"]["bits"][0]; clk = P["clk"]["bits"][0]
        ok = self.bit(); self.cell(f"{c}.okg", "$not", dict(A=[x], Y=[ok]), dict(A="input", Y="output"))
        acc = [self.bit(), self.bit()]
        for i in range(2): self.cell(f"{c}.acc{i}", "$and", dict(A=[s[i]], B=[ok], Y=[acc[i]]), AB)
        self.nets[f"{c}.acc"] = dict(bits=acc[::-1] if o.get("acc_rev") else acc)
        r = self.bit(); q = self.bit(); d = self.bit(); m = self.bit(); dx = self.bit()
        self.cell(f"{c}.dg", o.get("dtype", "$xor"), dict(A=[acc[0]], B=[s[0] if o.get("leak") else r], Y=[d]), AB)
        dsrc = d
        if o.get("xmux"):                                          # a proc default: mux(sel = x, A = x-literal, B = d)
            dsrc = self.bit(); self.cell(f"{c}.dm", "$mux", dict(A=[o.get("xconst", "x")], B=[d], S=[x], Y=[dsrc]), MUXD)
        self.cell(f"{c}.ff_r", "$dff", dict(CLK=[clk], D=[dsrc], Q=[q]), FFD, dict(WIDTH=W1, CLK_POLARITY="1"))
        self.cell(f"{c}.arst_r", "$mux", dict(A=["0"], B=[q], S=[rst], Y=[r]), MUXD, dict(WIDTH=W1))
        self.nets[f"$auto$async2sync.cc:253:execute${c}"] = dict(bits=[q], hide_name=1)
        self.cell(f"{c}.dmx", "$not", dict(A=[x], Y=[dx]), dict(A="input", Y="output"))
        self.cell(f"{c}.ff_m", "$dff", dict(CLK=[clk], D=[dx], Q=[m]), FFD, dict(WIDTH=W1, CLK_POLARITY="1"))
        self.nets[f"{c}.r"] = dict(bits=[r]); self.nets[f"{c}.m[0]"] = dict(bits=[m])
        t = "a" if c == "u0" else "b"; ref = self.bit()
        nk = self.bit(); self.cell(f"{c}.nk", "$not", dict(A=[ok], Y=[nk]), dict(A="input", Y="output"))
        self.cell(f"{c}.ref", "$and", dict(A=[s[0]], B=[nk], Y=[ref]), AB)
        self.nets[f"done_{t}"] = dict(bits=[r]); self.nets[f"ready_{t}"] = dict(bits=[m]); self.nets[f"st_refused_{t}"] = dict(bits=[ref, ref])
    def finish(self, outputs=("done", "ready", "st_refused")):
        sa = [("u0.m[0]", 0), ("u0.r", 0)]; sb = [("u1.m[0]", 0), ("u1.r", 0)]
        self.nets["u_obs.sa"] = dict(bits=[self.nets[n]["bits"][i] for n, i in sa]); self.nets["u_obs.sb"] = dict(bits=[self.nets[n]["bits"][i] for n, i in sb])
        for k, v in self.ports.items(): self.nets[k] = dict(bits=v["bits"])
        return dict(ports=self.ports, cells=self.cells, netnames=self.nets), sa, sb, list(outputs)


def run(mod, sa, sb, outs, top=()):
    return A.compare_final(mod, sa, sb, list(top), outs)


def toy(**o1):
    t = Toy(); t2 = Toy.__new__(Toy)
    if o1:
        t = Toy.__new__(Toy); t.n = 100; t.cells = {}; t.nets = {}
        t.ports = {"clk": t.port("input", 1), "rst_n": t.port("input", 1), "start": t.port("input", 2), "x": t.port("input", 1)}
        t.copy("u0"); t.copy("u1", **o1)
    return t.finish()


def test_positive_match_and_delta_rule():
    mod, sa, sb, outs = toy()
    r = run(mod, sa, sb, outs)
    assert not r["findings"] and not r["register_bits_unmatched"] and r["outputs"] == {"done": "MATCHED", "ready": "MATCHED", "st_refused": "BOUNDARY"}
    assert not A.s_ok(r) and r["delta_seen"] == {"st_refused_differs": False, "acc_driver_differs": False}     # identical copies: no delta seen, not a PASS
    assert r["owned_flipflops"] == 4 and r["unowned_flipflop_bits"] == 0


def test_injected_next_state_delta_and_start_leak():
    mod, sa, sb, outs = toy(dtype="$or"); r = run(mod, sa, sb, outs)
    assert r["register_bits_unmatched"] == ["r[0]"] and not r["start_leak"]["b"]
    mod, sa, sb, outs = toy(leak=True); r = run(mod, sa, sb, outs)
    assert r["start_leak"]["b"] == ["r[0]"] and not r["start_leak"]["a"] and r["register_bits_unmatched"] == ["r[0]"]


def test_undefined_constants():
    mod, sa, sb, outs = toy(xmux=True); r = run(mod, sa, sb, outs)                  # x in u1 only (the other copy has no mux): unmatched
    assert r["register_bits_unmatched"] == ["r[0]"]
    t = Toy.__new__(Toy); t.n = 100; t.cells = {}; t.nets = {}; t.ports = {"clk": t.port("input", 1), "rst_n": t.port("input", 1), "start": t.port("input", 2), "x": t.port("input", 1)}
    t.copy("u0", xmux=True); t.copy("u1", xmux=True); mod, sa, sb, outs = t.finish(); r = run(mod, sa, sb, outs)
    assert not r["register_bits_unmatched"] and not r["free_in_compared"] and r["x_constants"] == 2        # x in identical positions: matched, not free
    for c0, c1 in (("x", "0"), ("x", "z"), ("z", "1")):
        t = Toy.__new__(Toy); t.n = 100; t.cells = {}; t.nets = {}; t.ports = {"clk": t.port("input", 1), "rst_n": t.port("input", 1), "start": t.port("input", 2), "x": t.port("input", 1)}
        t.copy("u0", xmux=True, xconst=c0); t.copy("u1", xmux=True, xconst=c1); mod, sa, sb, outs = t.finish()
        assert run(mod, sa, sb, outs)["register_bits_unmatched"] == ["r[0]"], (c0, c1)          # x against a defined constant, z distinct from x
    mod, sa, sb, outs = toy(); mod["cells"]["u1.dg"]["connections"]["B"] = ["x"]; mod["cells"]["u0.dg"]["connections"]["B"] = ["x"]
    mod["cells"]["u0.dg"]["connections"]["A"] = ["x"]                              # x in different positions
    assert "r[0]" in run(mod, sa, sb, outs)["register_bits_unmatched"]


def test_nondeterministic_leaves_never_correlate():
    for kind in ("$anyseq", "undriven", "unowned"):
        t = Toy(); mod, sa, sb, outs = t.finish()
        for c in ("u0", "u1"):
            b = 900 + (c == "u1")
            if kind == "$anyseq": mod["cells"][f"{c}.fr"] = dict(type="$anyseq", parameters={}, port_directions=dict(Y="output"), connections=dict(Y=[b]))
            if kind == "unowned": mod["cells"][f"{c}.fq"] = dict(type="$dff", parameters=dict(WIDTH=W1), port_directions=FFD, connections=dict(CLK=[101], D=[102], Q=[b]))
            mod["cells"][f"{c}.dg"]["connections"]["B"] = [b]
        r = run(mod, sa, sb, outs)
        if kind == "unowned": assert any("owned by no paired register" in x for x in r["findings"]) and not A.s_ok(r); continue    # an engine flip-flop outside the inventory: a finding (R-23 N-2)
        assert r["register_bits_unmatched"] == ["r[0]"] and any("r[0]" in x for x in r["free_in_compared"]), kind


def test_nested_mux_and_pmux():
    t = Toy.__new__(Toy); t.n = 100; t.cells = {}; t.nets = {}; t.ports = {"clk": t.port("input", 1), "rst_n": t.port("input", 1), "start": t.port("input", 2), "x": t.port("input", 1)}
    t.copy("u0"); t.copy("u1"); mod, sa, sb, outs = t.finish()
    for c, sel in (("u0", ["x", "0"]), ("u1", ["x", "0"])):
        d = mod["cells"][f"{c}.dg"]["connections"]["Y"][0]; y = 950 + (c == "u1"); y2 = 960 + (c == "u1")
        mod["cells"][f"{c}.pm"] = dict(type="$pmux", parameters=dict(WIDTH=W1, S_WIDTH="00000000000000000000000000000010"), port_directions=MUXD,
                                     connections=dict(A=["x"], B=[d, "1"], S=[103, 104], Y=[y]))
        mod["cells"][f"{c}.m2"] = dict(type="$mux", parameters=dict(WIDTH=W1), port_directions=MUXD, connections=dict(A=[y], B=["x"], S=[104], Y=[y2]))
        mod["cells"][f"{c}.ff_r"]["connections"]["D"] = [y2]
    r = run(mod, sa, sb, outs); assert not r["register_bits_unmatched"] and not r["free_in_compared"]
    mod["cells"]["u1.pm"]["connections"]["B"] = ["1", mod["cells"]["u1.dg"]["connections"]["Y"][0]]          # the pmux cases swapped in one copy
    assert run(mod, sa, sb, outs)["register_bits_unmatched"] == ["r[0]"]


def test_aliases_and_merged_registers():
    mod, sa, sb, outs = toy()
    mod["netnames"]["u1.m[0]"] = dict(bits=mod["netnames"]["u0.m[0]"]["bits"]); mod["netnames"]["ready_b"] = mod["netnames"]["ready_a"]          # merged across copies
    mod["netnames"]["u_obs.sb"]["bits"][0] = mod["netnames"]["u0.m[0]"]["bits"][0]
    del mod["cells"]["u1.ff_m"]
    r = run(mod, sa, sb, outs); assert not r["findings"] and not r["register_bits_unmatched"] and r["merged_registers"] == ["m[0]"]
    assert A.obs_correspondence(mod, sa, sb) == []
    mod, sa, sb, outs = toy(); mod["netnames"]["u0.m[0]"] = dict(bits=mod["netnames"]["u1.m[0]"]["bits"])      # u0.m aliasing u1's flip-flop, u0's own flip-flop owned by nobody
    assert any("owned by no paired register" in x for x in run(mod, sa, sb, outs)["findings"])


def _base_bits(mod, sa, sb):
    return {(n, i): mod["netnames"][n]["bits"][i] for n, i in sa + sb}


def test_inventory_collapse_findings():
    """review R-23 B-3: against the base inventory, an in-copy collapse of two different flip-flops is a finding; a same-name cross-copy merge is recorded"""
    mod, sa, sb, outs = toy(); bb = _base_bits(mod, sa, sb)
    assert not A.compare_final(mod, sa, sb, [], outs, bb)["findings"]
    m2 = copy.deepcopy(mod); m2["netnames"]["u0.r"] = dict(bits=m2["netnames"]["u0.m[0]"]["bits"])          # u0.r and u0.m collapse in the final design
    assert any("in-copy collapse" in x for x in A.compare_final(m2, sa, sb, [], outs, bb)["findings"])
    m3 = copy.deepcopy(mod); m3["netnames"]["u1.r"] = dict(bits=m3["netnames"]["u0.m[0]"]["bits"])          # u1.r onto u0.m: different registers across the copies
    assert any("cross-copy collapse" in x for x in A.compare_final(m3, sa, sb, [], outs, bb)["findings"])
    m5 = copy.deepcopy(mod); sa5 = sa + [("u0.ra", 0)]; sb5 = sb + [("u1.ra", 0)]                        # an aliased register merged across the copies (R-23 N-a)
    m5["netnames"]["u0.ra"] = dict(bits=m5["netnames"]["u0.r"]["bits"]); m5["netnames"]["u1.r"] = dict(bits=m5["netnames"]["u0.r"]["bits"]); m5["netnames"]["u1.ra"] = dict(bits=m5["netnames"]["u0.r"]["bits"])
    bb5 = dict(bb); bb5.update({("u0.ra", 0): bb[("u0.r", 0)], ("u1.ra", 0): bb[("u1.r", 0)]})
    assert not [x for x in A.compare_final(m5, sa5, sb5, [], outs, bb5)["findings"] if "collapse" in x]
    m4 = copy.deepcopy(mod); m4["netnames"]["u0.r"]["attributes"] = {"init": "0"}
    assert any("init value" in x for x in A.compare_final(m4, sa, sb, [], outs, bb)["findings"])


def test_top_registers_exclude_paired_aliases():
    """review R-23 B-1: kl_top's output wires aliasing engine registers (done_a = u0.r) are not top registers; a real kl_top register is"""
    mod, sa, sb, outs = toy()
    mod["cells"]["top.ordy"] = dict(type="$dff", parameters=dict(WIDTH=W1), port_directions=FFD, connections=dict(CLK=[101], D=[104], Q=[777]))
    mod["netnames"]["out_ready"] = dict(bits=[777])
    ffq = {b for c in mod["cells"].values() if c["type"] in ("$dff",) for b in c["connections"]["Q"]}
    tr = A.top_registers(mod, sa, sb, ffq)
    assert tr == [("out_ready", 0)] and ("done_a", 0) not in tr
    r = A.compare_final(mod, sa, sb, tr, outs, _base_bits(mod, sa, sb)); assert not r["findings"] and not r["register_bits_unmatched"]
    r = A.compare_final(mod, sa, sb, [("done_a", 0)], outs); assert any("is the paired register" in x for x in r["findings"])


def test_reset_select_inputs_only_and_side_a():
    mod, sa, sb, outs = toy()
    for c in ("u0", "u1"): mod["cells"][f"{c}.arst_r"]["connections"].update(A=mod["cells"][f"{c}.arst_r"]["connections"]["B"], B=["0"])     # pol = 1: the flip-flop on side A
    assert not run(mod, sa, sb, outs)["findings"]
    mod, sa, sb, outs = toy(); mod["cells"]["u1.arst_r"]["connections"]["S"] = mod["netnames"]["u1.m[0]"]["bits"]          # a select reading a register
    assert any("reset select" in x for x in run(mod, sa, sb, outs)["findings"])


def test_cs_ok_through_the_entry_point_with_an_alias():
    """review R-23 B-2: the mutant's dr has an alias (prow0 = dr[0]); the injected deltas are recognised by alias group"""
    t = Toy.__new__(Toy); t.n = 100; t.cells = {}; t.nets = {}; t.ports = {"clk": t.port("input", 1), "rst_n": t.port("input", 1), "start": t.port("input", 2), "x": t.port("input", 1)}
    t.copy("u0"); t.copy("u1", dtype="$or")
    mod, sa, sb, outs = t.finish()
    for c in ("u0", "u1"):                                                       # rename r -> dr[0] with an alias prow0; m -> done[0] (leaking start in u1)
        mod["netnames"][f"{c}.dr[0]"] = mod["netnames"].pop(f"{c}.r"); mod["netnames"][f"{c}.prow0"] = dict(bits=mod["netnames"][f"{c}.dr[0]"]["bits"])
        mod["netnames"][f"{c}.done"] = mod["netnames"].pop(f"{c}.m[0]")
    s0 = mod["netnames"]["start"]["bits"][0]; mod["cells"]["u1.dmx"]["connections"]["A"] = [s0]
    sa = [("u0.done", 0), ("u0.dr[0]", 0), ("u0.prow0", 0)]; sb = [("u1.done", 0), ("u1.dr[0]", 0), ("u1.prow0", 0)]
    mod["netnames"]["u_obs.sa"] = dict(bits=[mod["netnames"][n]["bits"][i] for n, i in sa]); mod["netnames"]["u_obs.sb"] = dict(bits=[mod["netnames"][n]["bits"][i] for n, i in sb])
    r = A.compare_final(mod, sa, sb, [], outs, _base_bits(mod, sa, sb))
    assert sorted(r["register_bits_unmatched"]) == ["done[0]", "dr[0][0]"] and ["dr[0][0]", "prow0[0]"] in r["register_groups_unmatched"]
    r["delta_seen"] = dict(acc_driver_differs=True, st_refused_differs=True); r["outputs"].pop("ready", None); r["output_bits_unmatched"] = []
    assert A.cs_ok(r)
    r2 = dict(r, register_groups_unmatched=r["register_groups_unmatched"] + [["cm[0]"]]); assert not A.cs_ok(r2)
    r3 = dict(r, start_leak=dict(a=[], b=r["start_leak"]["b"] + ["done"]), outputs=dict(r["outputs"], done="MATCHED")); assert not A.cs_ok(r3)      # an output leak (R-23 N-b)


def test_cut_by_position():
    mod, sa, sb, outs = toy(acc_rev=True); r = run(mod, sa, sb, outs)
    assert r["register_bits_unmatched"] == ["r[0]"]                                  # u1's acc bits in the other order: r reads acc[0] in u0, acc[1] in u1


def test_unsupported_and_ownership_findings():
    for mut in ("bmux", "foo", "q_reader", "notreset", "nodriver", "missing_obs"):
        mod, sa, sb, outs = toy()
        if mut == "bmux": mod["cells"]["u1.bm"] = dict(type="$bmux", parameters={}, port_directions=dict(A="input", S="input", Y="output"), connections=dict(A=[101, 102], S=[103], Y=[999]))
        if mut == "foo": mod["cells"]["u1.f"] = dict(type="$foo", parameters={}, port_directions=dict(A="input", Y="output"), connections=dict(A=[101], Y=[998]))
        if mut == "q_reader":
            q = mod["cells"]["u1.ff_r"]["connections"]["Q"][0]; mod["cells"]["u1.dmx"]["connections"]["A"] = [q]
        if mut == "notreset": mod["cells"]["u1.arst_r"]["connections"]["A"] = [101]
        if mut == "nodriver": del mod["cells"]["u1.arst_r"]
        if mut == "missing_obs": sb = [("u1.m[0]", 0), ("u1.zz", 0)]
        r = run(mod, sa, sb, outs); assert r["findings"] and not A.s_ok(r) and not A.cs_ok(r), (mut, r["findings"])


def test_observer_correspondence():
    mod, sa, sb, outs = toy(); assert A.obs_correspondence(mod, sa, sb) == []
    mod["netnames"]["u_obs.sb"]["bits"] = mod["netnames"]["u_obs.sb"]["bits"][::-1]; assert A.obs_correspondence(mod, sa, sb)
    mod, sa, sb, outs = toy(); del mod["netnames"]["u_obs.sa"]; assert A.obs_correspondence(mod, sa, sb)


def test_cs_ok_is_exact():
    base = dict(findings=[], output_bits_unmatched=[], free_in_compared=[], start_leak=dict(a=[], b=["done[0]"]), delta_seen=dict(acc_driver_differs=True, st_refused_differs=True))
    assert A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]", "done[0]"]))
    assert not A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]"]))                       # done missing
    assert not A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]", "done[0]", "cm[0][0]"]))  # an unexplained mismatch
    assert not A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]", "done[0]"], start_leak=dict(a=[], b=["done[0]", "sv[1]"])))
    assert not A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]", "done[0]"], start_leak=dict(a=[], b=[])))
    assert not A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]", "done[0]"], output_bits_unmatched=["ready[0]"]))
    assert not A.cs_ok(dict(base, register_bits_unmatched=["dr[0][1]", "done[0]"], delta_seen=dict(acc_driver_differs=False, st_refused_differs=True)))
    ok = dict(base, register_bits_unmatched=[], start_leak=dict(a=[], b=[]), outputs={"x": "MATCHED"}); assert A.s_ok(ok) and not A.cs_ok(ok)


def test_json_smt_tie(tmp_path):
    mod, sa, sb, outs = toy(); cr = "Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, AppleClang clang++ 21.0.0.21000401)"
    lines = [f"; SMT-LIBv2 description generated by {cr}"] + [f"; yosys-smt2-input {p} {len(v['bits'])}" for p, v in mod["ports"].items()]
    lines += [f"; yosys-smt2-register {n} 1" for n in ("$auto$async2sync.cc:253:execute$u0", "$auto$async2sync.cc:253:execute$u1", "u0.m[0]", "u1.m[0]")]
    p = tmp_path / "m.smt2"; p.write_text("\n".join(lines) + "\n"); inv = A.smt_inventory(str(p))
    assert A.json_smt_tie(mod, cr, inv) == []
    assert A.json_smt_tie(mod, cr.replace("0.71", "0.72"), inv)
    inv2 = dict(inv, registers={k: v for k, v in inv["registers"].items() if k != "u1.m[0]"}); assert A.json_smt_tie(mod, cr, inv2)
    inv3 = dict(inv, asserts=1); assert A.json_smt_tie(mod, cr, inv3)


def test_entry_points_and_script_order():
    src = open(os.path.join(ROOT, "tools/pe2_s414_a1.py")).read(); body = src[src.index("def build_final("):]; body = body[:body.index("\ndef ", 1)]
    assert re.search(r'write_json \{fj\}\\nwrite_smt2 -wires \{model\}', body)                     # the final JSON immediately before write_smt2, same run
    assert body.index("S411._elab_begin(") < body.index("FR.ys(") and "compare_final(fin" in body and "json_smt_tie(fin" in body and "obs_correspondence(fin" in body
    assert "prep -top kl_top\\nflatten\\nopt_clean\\nasync2sync\\nchformal -lower\\ndffunmap\\n" in body                # the docs/328 B-model flow, unchanged
    assert not re.search(r"^\s*(T|S4|S49|S410|S411|S412|X|V|CP|F|FR)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
    s411 = open(os.path.join(ROOT, "tools/pe2_s411_formal.py")).read(); b11 = s411[s411.index("def build_bound("):]; b11 = b11[:b11.index("\ndef ", 1)]
    for frag in ("prep -top kl_top\\nflatten\\nopt_clean\\nasync2sync\\nchformal -lower\\ndffunmap\\n", "{S49.KEEP}\\nflatten\\nopt_clean\\nmemory_collect\\nmemory_map\\nopt_clean\\nrename -top kl_top"):
        assert frag in b11 and frag in body


def test_plan():
    P = A.pland(); four = [p for p in P if p["allocation"] == "S411-4"]
    assert [p["name"] for p in four] == ["s414_cs_4x4k4", "s414_cb1_4x4k4", "s414_cb2_4x4k4", "s414_s1_4x4k4", "s414_b1_4x4k4", "s414_s2_4x4k4", "s414_b2_4x4k4"]
    assert len({p["model"] for p in four}) == 5 and sum(p["limit"] for p in four) == 100
    N = {p["name"]: p for p in P}; assert "s414_s1_4x4k4" in N["s414_b1_4x4k4"]["needs"] and "s414_s2_64x64k128" in N["s414_b2_64x64k128"]["needs"]      # R-23 N-c
    for a, n in (("S411-16", 2), ("S411-64", 2)): assert len({p["model"] for p in P if p["allocation"] == a}) == n
    lim = {p["name"]: p["limit"] for p in P}
    assert lim["s414_b1_16x16k128"] == lim["s414_b2_16x16k128"] == 100 and lim["s414_b1_64x64k128"] == lim["s414_b2_64x64k128"] == 170 and lim["s414_cb1_4x4k4"] == 20
    for n, p in {p["name"]: p for p in P}.items():
        if "16x16" in n or "64x64" in n: assert {m["name"] for m in four} <= set(p["needs"])
        if "64x64" in n: assert {m["name"] for m in P if "16x16" in m["name"]} <= set(p["needs"])
    assert len(A.kl_outputs()) == 28 and {"out_data", "o1d", "st_refused"} <= set(A.kl_outputs())
