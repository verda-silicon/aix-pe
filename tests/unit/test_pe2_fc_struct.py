"""PE-2 final targeted formal activity (docs/171): unit tests of tools/pe2_fc_struct.py on constructed netlists. Positive and negative cases for named free leaves, memories,
relabelling, net roots and bit-uniformity (the property behind the read-out premise). No design artifact is read here."""
import os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import pe2_fc_struct as S


def readout(W, R=3, seed=0, swap=False, top_logic=False, wrong_row=False, mem_extra=False, ctrl_flip=False, free_named=True):
    """a toy read-out: R cells with free outputs acc_l (W bits), a row select register `row`, a memory `sea` read at `row`, a sink `acc_s` = the selected cell's accumulator"""
    rnd = random.Random(seed); n = [1]; cells = {}; nets = {}; ports = {}
    def bits(k):
        b = list(range(n[0] + 1, n[0] + 1 + k)); n[0] += k; return b
    def net(name, b, hide=0):
        nets[name] = dict(bits=b, hide_name=hide)
    def cell(t, ins, outs, params=None):
        name = f"$a${rnd.randrange(10**6)}${len(cells)}"; conn = dict(ins); conn.update(outs)
        cells[name] = dict(type=t, parameters=params or {}, connections=conn, port_directions={**{k: "input" for k in ins}, **{k: "output" for k in outs}}); return name
    clk = bits(1); nxt = bits(2); ports.update(clk=dict(direction="input", bits=clk), nxt=dict(direction="input", bits=nxt)); net("clk", clk); net("nxt", nxt)
    row = bits(2); net("row", row); d = nxt
    if ctrl_flip:
        d = bits(2); cell("$not", dict(A=nxt), dict(Y=d), dict(A_WIDTH=2))
    cell("$dff", dict(D=d, CLK=clk), dict(Q=row), dict(WIDTH=2))
    acc = []
    for r in range(R):
        a = bits(W); net(f"g_row[{r}].u_cell.acc_l" if free_named else f"$hidden{r}", a, 0 if free_named else 1); cell("$anyseq", {}, dict(Y=a), dict(WIDTH=W)); acc.append(a)
    sel = [0] * W
    cur = ["0"] * W
    for r in range(R):
        eq = bits(1); cell("$eq", dict(A=row, B=[str((r >> 0) & 1), str((r >> 1) & 1)]), dict(Y=eq), dict(A_WIDTH=2, B_WIDTH=2))
        src = acc[(r + 1) % R] if (wrong_row and r == 0) else acc[r]
        if swap and r == 1:
            src = [src[1], src[0]] + src[2:]
        y = bits(W); cell("$mux", dict(A=cur, B=src, S=eq), dict(Y=y), dict(WIDTH=W)); cur = y
    if top_logic:                                                # the top bit gets an extra inverter pair's worth of different logic
        t = bits(1); cell("$and", dict(A=[cur[W - 1]], B=[row[0]]), dict(Y=t)); cur = cur[:W - 1] + t
    net("u_conv.acc_s", cur)
    ea = bits(8); cell("$memrd_v2", dict(ADDR=row, EN=["1"], CLK=["x"], ARST=["0"], SRST=["0"]), dict(DATA=ea), dict(MEMID="\\sea", ABITS=2, WIDTH=8, CLK_ENABLE=0)); net("u_conv.ea_s", ea)
    wd = bits(8); ports["wd"] = dict(direction="input", bits=wd); net("wd", wd)
    cell("$memwr_v2", dict(ADDR=row, DATA=wd, EN=["1"] * 8, CLK=clk), {}, dict(MEMID="\\sea", ABITS=2, WIDTH=8, PORTID=0))
    if mem_extra:
        cell("$memwr_v2", dict(ADDR=nxt, DATA=wd, EN=["1"] * 8, CLK=clk), {}, dict(MEMID="\\sea", ABITS=2, WIDTH=8, PORTID=1))
    o = bits(W); cell("$not", dict(A=cur), dict(Y=o), dict(A_WIDTH=W)); ports["out"] = dict(direction="output", bits=o)
    items = list(cells.items()); rnd.shuffle(items)
    return dict(ports=ports, cells=dict(items), netnames=nets)


PAT = r"u_cell\.acc_l\[(\d+)\]"
CL = lambda m: S.closure(m, root_nets=[r"u_conv\.ea_s$"], root_outputs=[])


def test_positive_the_selection_is_bit_uniform_at_both_widths_and_has_the_same_generic_signature():
    g = {}
    for W in (6, 8):
        c, N = S.closure(readout(W, seed=W), root_nets=[r"u_conv\.acc_s$"]); assert not c["problems"], c["problems"]
        ok, d = S.bit_uniform(N, N.nets(r"u_conv\.acc_s$")["u_conv.acc_s"], PAT); assert ok, d
        assert d["bits"] == W and d["distinct_generic_signatures"] == 1; g[W] = d["generic_signature"]
    assert g[6] == g[8]                                           # the same per-bit function at both widths: sign-extended inputs give a sign-extended output


def test_negative_bit_uniformity_detects_a_swap_a_special_top_bit_and_a_wrong_row():
    for kw in (dict(swap=True), dict(top_logic=True)):
        c, N = S.closure(readout(8, **kw), root_nets=[r"u_conv\.acc_s$"]); ok, d = S.bit_uniform(N, N.nets(r"u_conv\.acc_s$")["u_conv.acc_s"], PAT); assert not ok, kw
    c, N = S.closure(readout(8, swap=True), root_nets=[r"u_conv\.acc_s$"]); ok, d = S.bit_uniform(N, N.nets(r"u_conv\.acc_s$")["u_conv.acc_s"], PAT); assert d["bits_depending_on_another_index"]
    a, Na = S.closure(readout(8), root_nets=[r"u_conv\.acc_s$"]); b, Nb = S.closure(readout(8, wrong_row=True), root_nets=[r"u_conv\.acc_s$"])
    assert S.bit_uniform(Nb, Nb.nets(r"u_conv\.acc_s$")["u_conv.acc_s"], PAT)[0]            # still bit-uniform ...
    assert not S.same(a, b)[0]                                                           # ... but another function of the NAMED cells: found by the comparison of signatures


def test_named_free_values_are_leaves_and_unnamed_ones_are_counted():
    a, _ = S.closure(readout(8), root_nets=[r"u_conv\.acc_s$"]); b, _ = S.closure(readout(8, seed=5), root_nets=[r"u_conv\.acc_s$"]); assert S.same(a, b)[0] and a["free_unnamed"] == 0
    u, _ = S.closure(readout(8, free_named=False), root_nets=[r"u_conv\.acc_s$"]); assert u["free_unnamed"] == 3


def test_memories_are_followed_through_their_write_ports():
    a, _ = CL(readout(8)); b, _ = CL(readout(8, seed=9)); assert S.same(a, b)[0] and any(k.startswith("memory") for k in a["state"]) and "row[0] row[1]" in a["state"]
    c, _ = CL(readout(8, mem_extra=True)); ok, d = S.same(a, c); assert not ok and any("memory" in x for x in d)            # another write port: a difference
    e, _ = CL(readout(8, ctrl_flip=True)); ok, d = S.same(a, e); assert not ok and any("state: differs: row" in x for x in d)  # the address register's logic differs
    assert not a["problems"]


def test_relabelling_matches_a_register_with_its_copy_and_a_missing_net_is_a_problem():
    m = readout(8); m2 = readout(8, seed=3); m2["netnames"]["pd_row"] = m2["netnames"].pop("row")
    a, _ = S.closure(m, root_outputs=["out"]); b, _ = S.closure(m2, root_outputs=["out"]); assert not S.same(a, b)[0]
    b2, _ = S.closure(m2, root_outputs=["out"], relabel=lambda n: n.replace("pd_", "")); assert S.same(a, b2)[0]
    assert S.closure(m, root_nets=[r"nothing_here$"])[0]["problems"] and S.closure(m, root_outputs=["nope"])[0]["problems"]
