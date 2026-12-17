"""PE-2 proof decomposition, amendment PD-A1 (docs/163): unit tests of the structural-identity comparison on constructed netlists. Positive: the same logic written with
different generated names and in a different order is identical. Negative: a genuine difference in the logic of a control output, in the next-state logic of a state element,
in a parameter, in the set of state elements, and a free value in the cone, are each detected; logic outside the cone is ignored. No design artifact is read here."""
import os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import pe2_pd_struct as S


def design(seed=0, flip=None, width=4, extra_ghost=False, free_in_cone=False, free_outside=False, rst_val=0, drop_state=False, prop=False):
    """a small controller: counter `cnt` (enable `go`), a flag `busy` = cnt != 0 registered, output `ready` = !busy & go; generated names depend on `seed`"""
    rnd = random.Random(seed); n = [1]; cells = {}; nets = {}; ports = {}
    def bits(k):
        b = list(range(n[0] + 1, n[0] + 1 + k)); n[0] += k; return b
    def net(name, b, hide=0):
        nets[name] = dict(bits=b, hide_name=hide)
    def cell(t, ins, outs, params=None):
        name = f"$auto${rnd.randrange(10**6)}${len(cells)}"; conn = dict(ins); conn.update(outs)
        cells[name] = dict(type=t, parameters=params or {}, connections=conn, port_directions={**{k: "input" for k in ins}, **{k: "output" for k in outs}})
    clk = bits(1); go = bits(1); rst = bits(1); ports.update(clk=dict(direction="input", bits=clk), go=dict(direction="input", bits=go), rst_n=dict(direction="input", bits=rst))
    net("clk", clk); net("go", go); net("rst_n", rst)
    cnt = bits(width); net("cnt", cnt); nxt = bits(width); net(f"$tmp{rnd.randrange(999)}", nxt, 1)
    cell("$add", dict(A=cnt, B=["1"] + ["0"] * (width - 1)), dict(Y=nxt), dict(A_WIDTH=width, B_WIDTH=width, Y_WIDTH=width))
    d = nxt
    if flip == "next_state":
        d2 = bits(width); cell("$not", dict(A=nxt), dict(Y=d2), dict(A_WIDTH=width)); d = d2
    if not drop_state:
        cell("$adffe", dict(D=d, CLK=clk, EN=go, ARST=rst), dict(Q=cnt), dict(WIDTH=width, ARST_VALUE=rst_val, ARST_POLARITY=0))
    else:
        ports["cnt"] = dict(direction="input", bits=cnt)
    nz = bits(1); cell("$reduce_or", dict(A=cnt), dict(Y=nz), dict(A_WIDTH=width)); busy = bits(1); net("busy", busy)
    src = nz
    if free_in_cone:
        fr = bits(1); cell("$anyseq", {}, dict(Y=fr), dict(WIDTH=1)); m = bits(1); cell("$and", dict(A=nz, B=fr), dict(Y=m)); src = m
    cell("$adff", dict(D=src, CLK=clk, ARST=rst), dict(Q=busy), dict(WIDTH=1, ARST_VALUE=0, ARST_POLARITY=0))
    nb = bits(1); cell("$not", dict(A=busy), dict(Y=nb)); rdy = bits(1)
    cell("$or" if flip == "output" else "$and", dict(A=nb, B=go), dict(Y=rdy)); ports["ready"] = dict(direction="output", bits=rdy); net("ready", rdy)
    if extra_ghost or free_outside:                                # logic that reads the controller but feeds nothing of it
        g = bits(3); net("ghost", g); gn = bits(3); src2 = cnt[:3]
        if free_outside:
            fr = bits(3); cell("$anyseq", {}, dict(Y=fr), dict(WIDTH=3)); src2 = fr
        cell("$xor", dict(A=g, B=src2), dict(Y=gn)); cell("$dff", dict(D=gn, CLK=clk), dict(Q=g), dict(WIDTH=3))
        dat = bits(3); cell("$not", dict(A=g), dict(Y=dat)); ports["data"] = dict(direction="output", bits=dat)
        if prop:
            ok = bits(1); cell("$reduce_or", dict(A=g), dict(Y=ok)); cell("$check", dict(A=ok, EN=["1"]), {}, dict(FLAVOR="assert"))
    items = list(cells.items()); rnd.shuffle(items)
    return dict(ports=ports, cells=dict(items), netnames=nets)


CL = lambda m, **kw: S.closure(m, root_outputs=["ready"], **kw)


def test_positive_same_logic_with_other_generated_names_and_order_is_identical():
    a, b = CL(design(1)), CL(design(2))
    ok, d = S.same(a, b); assert ok, d
    assert a["state_bits"] == 5 and a["free_cells"] == 0 and a["comb_cells"] == 4 and not a["problems"]


def test_negative_a_difference_in_the_logic_of_a_control_output_is_detected():
    ok, d = S.same(CL(design(1)), CL(design(1, flip="output"))); assert not ok and any("roots: differs: out:ready" in x for x in d)


def test_negative_a_difference_in_next_state_logic_is_detected_although_the_output_logic_is_the_same():
    a, b = CL(design(1)), CL(design(1, flip="next_state")); ok, d = S.same(a, b)
    assert not ok and a["roots"] == b["roots"] and any(x.startswith("state: differs: cnt") for x in d)          # only following the state finds it


def test_negative_a_parameter_a_width_and_a_missing_state_element_are_detected():
    assert not S.same(CL(design(1)), CL(design(1, rst_val=3)))[0]
    assert not S.same(CL(design(1)), CL(design(1, width=5)))[0]
    ok, d = S.same(CL(design(1)), CL(design(1, drop_state=True))); assert not ok and any("only in the first" in x for x in d)


def test_logic_outside_the_cone_is_ignored_and_a_free_value_is_counted_only_inside_it():
    ok, d = S.same(CL(design(1)), CL(design(3, extra_ghost=True))); assert ok, d                                 # ghost state that feeds no control output: same closure
    assert CL(design(1, free_outside=True))["free_cells"] == 0 and S.same(CL(design(1)), CL(design(1, free_outside=True)))[0]
    f = CL(design(1, free_in_cone=True)); assert f["free_cells"] == 1 and not S.same(CL(design(1)), f)[0]        # a free value that reaches `busy`: counted, and a difference


def test_property_roots_find_a_free_value_that_reaches_a_property():
    clean = S.closure(design(1, extra_ghost=True, prop=True), root_outputs=["ready"], property_roots=True); assert clean["properties"] == 1 and clean["free_cells"] == 0
    bad = S.closure(design(1, free_outside=True, prop=True), root_outputs=["ready"], property_roots=True); assert bad["properties"] == 1 and bad["free_cells"] == 1


def test_a_missing_port_and_an_unnamed_state_element_are_reported_as_problems():
    m = design(1); del m["netnames"]["busy"]; c = CL(m); assert c["problems"] and not S.same(c, c)[0]
    assert S.closure(design(1), root_outputs=["nope"])["problems"]
