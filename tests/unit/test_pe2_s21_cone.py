"""PE-2 Stage 2.1 (docs/153): unit tests of the corrected control-cone checker on small constructed inputs. POSITIVE cases must pass; NEGATIVE cases, including a genuine
dependence of a control output on the accumulator and a genuine control difference between the two widths, must be detected. No design artifact is read here."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import pe2_s21_cone as C


class Net:
    """a tiny netlist in the Yosys JSON form: single-bit nets, NAND / NOT cells and flip-flops"""
    def __init__(self):
        self.n = 1; self.mod = dict(ports={}, cells={}, netnames={})

    def bits(self, name, width=1, port=None):
        b = list(range(self.n + 1, self.n + 1 + width)); self.n += width; self.mod["netnames"][name] = dict(bits=b)
        if port:
            self.mod["ports"][name] = dict(direction=port, bits=b)
        return b

    def cell(self, typ, ins, out):
        k = f"$c{len(self.mod['cells'])}"; conn = {f"I{i}": [x] for i, x in enumerate(ins)}; conn["Y"] = [out]
        self.mod["cells"][k] = dict(type=typ, connections=conn, port_directions=dict({f"I{i}": "input" for i in range(len(ins))}, Y="output"))

    def ff(self, d, q, clk, en=None):
        k = f"$f{len(self.mod['cells'])}"; conn = dict(D=[d], Q=[q], C=[clk]); pd = dict(D="input", Q="output", C="input")
        if en is not None:
            conn["E"] = [en]; pd["E"] = "input"
        self.mod["cells"][k] = dict(type="$_DFFE_PP_" if en is not None else "$_DFF_P_", connections=conn, port_directions=pd)


def engine(W, acc_feeds_control=False, extra_control_state=False, acc_through_enable=False, rename_acc=None):
    """a toy with the engine's port names: a control counter drives every control output; an accumulator of W bits drives the data outputs only (unless a fault is injected)"""
    n = Net(); clk = n.bits("clk", 1, "input")[0]; start = n.bits("start", 1, "input")[0]; din = n.bits("wa_data", 2, "input")
    st = n.bits("st", 24); nxt = n.bits("$auto$nxt", 24)
    for i in range(24):
        n.cell("$_NAND_", [st[i - 1] if i else start, st[i]], nxt[i]); n.ff(nxt[i], st[i], clk)
    acc = n.bits(rename_acc or "g_row[0].g_col[0].u_cell.acc", W); an = n.bits("$auto$an", W)
    for i in range(W):
        n.cell("$_NAND_", [acc[i], din[i % 2]], an[i]); n.ff(an[i], acc[i], clk, en=st[0])           # control enables data: allowed (data depends on control)
    src = st[22]
    if extra_control_state:
        x = n.bits("ctl_extra", 1)[0]; xn = n.bits("$auto$xn", 1)[0]; n.cell("$_NOT_", [x], xn); n.ff(xn, x, clk)
        t = n.bits("$auto$mix", 1)[0]; n.cell("$_NAND_", [st[22], x], t); src = t
    if acc_feeds_control:
        t = n.bits("$auto$leak", 1)[0]; n.cell("$_NAND_", [st[22], acc[W - 1]], t); src = t
    if acc_through_enable:
        y = n.bits("ctl_gate", 1)[0]; yn = n.bits("$auto$yn", 1)[0]; n.cell("$_NOT_", [y], yn); n.ff(yn, y, clk, en=acc[0]); src = y        # dependence only through a flip-flop's ENABLE pin
    for c in C.CTRL:
        o = n.bits(c, 1, "output")[0]; n.cell("$_NOT_", [src if c == "done" else st[23]], o)
    for c in C.DATA_OUT:
        o = n.bits(c, 1, "output")[0]; n.cell("$_NOT_", [acc[0]], o)
    return n.mod


def test_positive_the_clean_pair_passes_every_criterion():
    r = C.check_pair(engine(48), engine(56))
    assert r["pass"], r["criteria"]
    assert r["w48"]["accumulator_flipflops_total"] == 48 and r["w56"]["accumulator_flipflops_total"] == 56 and r["w48"]["cone_flipflops"] == 24 == r["w56"]["cone_flipflops"]
    assert r["w48"]["cone_inputs"] == ["clk", "start"]                      # the data input is not in the control cone


def test_negative_a_control_output_that_depends_on_the_accumulator_is_detected():
    for kw in (dict(acc_feeds_control=True), dict(acc_through_enable=True)):
        r = C.check_pair(engine(48, **kw), engine(56, **kw))               # the same fault at both widths: only the accumulator criteria can catch it
        assert not r["pass"] and not r["criteria"]["N3_no_accumulator_flipflop_in_cone"] and not r["criteria"]["N4_no_data_named_signal_in_cone"], (kw, r["criteria"])
    r = C.check_pair(engine(48), engine(56, acc_feeds_control=True))       # only the widened design is faulty
    assert not r["pass"] and not r["criteria"]["N3_no_accumulator_flipflop_in_cone"]


def test_negative_a_genuine_control_difference_between_the_widths_is_detected():
    r = C.check_pair(engine(48), engine(56, extra_control_state=True))     # the widened design has a different control state element; no accumulator involved
    assert not r["pass"] and not r["criteria"]["N6_same_cone_flipflops_at_both_widths"] and r["criteria"]["N3_no_accumulator_flipflop_in_cone"]


def test_negative_a_vacuous_or_blind_check_is_detected():
    m = engine(48); del m["ports"]["done"]
    assert not C.check_pair(m, engine(56))["criteria"]["N1_all_ports_present"]
    r = C.check_pair(engine(48, rename_acc="g_row[0].g_col[0].u_cell.sum"), engine(56, rename_acc="g_row[0].g_col[0].u_cell.sum"))
    assert not r["pass"] and not r["criteria"]["N5_traversal_can_find_accumulators"]            # if the accumulator cannot be recognized, "none in the cone" proves nothing
    a = engine(48); a["cells"]["$dup"] = dict(a["cells"]["$c0"])
    try:
        C.check_pair(a, engine(56)); assert False
    except ValueError:
        pass


def test_defect_1_the_module_prefix_is_removed_before_a_name_is_classified():
    t = "$paramod$dc42\\mx_stream/ready\n$paramod$dc42\\mx_stream/g_row[0].av\n$paramod$dc42\\mx_stream/$procmux$12_Y\n$paramod$dc42\\mx_stream/$flatten\\u.$and$x.v:3$7_Y\n"
    names = C.wire_names(t); assert names == ["ready", "g_row[0].av", "$procmux$12_Y", "$flatten\\u.$and$x.v:3$7_Y"]
    assert [n for n in names if C.is_public(n)] == ["ready", "g_row[0].av"]                      # the defective reading counted 0 public names here
    assert [l for l in t.splitlines() if "$" not in l] == []                                     # ... which is what the original test computed


def test_defect_2_every_pattern_is_matched_not_only_the_last_two():
    names = ["g_row[1].g_col[2].u_cell.acc", "a_sel", "out_data", "out1_data", "ready", "accept", "g_row[0].av", "x.acc[5]", "out_data_valid", "b_sel"]
    assert C.data_named(names) == sorted(["g_row[1].g_col[2].u_cell.acc", "a_sel", "out_data", "out1_data", "x.acc[5]"])
    for p in C.DATA:                                                                             # each pattern alone is effective, wherever it stands in the list
        assert C.data_named([p, "other"]) == [p]
    assert C.data_named(["accept", "out_data_valid", "b_sel", "hacc"]) == []


def _sel(names, cells=""):
    return "".join(f"$paramod$ab\\mx_stream/{n}\n" for n in names), f"   {len(names)} wires\n   {sum(1 for n in names if not n.startswith('$'))} public wires\n   3 cells\n   2   $mux\n   1   $adff\n" + cells


def test_selection_part_positive_and_negative():
    base = C.CTRL + [f"st{i}" for i in range(30)] + ["$auto$1", "$procmux$2"]
    w, s = _sel(base); assert C.check_selection(w, w, s, s)["pass"]
    w2, s2 = _sel(base + ["g_row[0].g_col[0].u_cell.acc"]); r = C.check_selection(w2, w2, s2, s2)                    # an accumulator in the cone at both widths
    assert not r["pass"] and not r["criteria"]["S3_no_data_named_signal"]
    w3, s3 = _sel(base + ["a_sel"]); assert not C.check_selection(w3, w3, s3, s3)["criteria"]["S3_no_data_named_signal"]   # the FIRST-listed patterns too (defect 2)
    w4, s4 = _sel(base + ["extra_ctl"]); r = C.check_selection(w, w4, s, s4)                                           # a control signal only at W = 56
    assert not r["pass"] and not r["criteria"]["S4_same_public_signals_at_both_widths"]
    r = C.check_selection(w, w, s, s.replace("2   $mux", "3   $mux")); assert not r["criteria"]["S5_same_cell_types_at_both_widths"]
    w5, s5 = _sel(C.CTRL[:5]); assert not C.check_selection(w5, w5, s5, s5)["criteria"]["S2_cone_not_trivial"]
    assert not C.check_selection(w, w, s.replace(f"{len(base) - 2} public wires", "0 public wires"), s)["criteria"]["S1_public_count_matches_yosys_stat"]
