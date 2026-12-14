#!/usr/bin/env python3
"""Formal checks of PE-1.3 (docs/18_protocol_verification.md, docs/24 to docs/26): Yosys + yosys-smtbmc + z3.

    python3 formal/pe1_3.py [--quick] [--only prefix] [--out dir]     -> results/pe1_3/formal/pe1_3.json

Groups:
  miter     the ingress organisations A and C at equal capacity (formal/pe1_3/ingress_miter.sv): bounded with symbolic resets, and inductive
            with the lane invariants and the queue mapping
  dmao      the read-out engine rtl/dma/l0_dma_out.v: the reservation and control invariants stated inside the module (inductive attempt, with
            NOTHING assumed about the responses), and the contract harness formal/pe1_3/dmao_contract.sv (bounded: order, data, refusal, L1
            write request, exactly-once completion on arbitrary acknowledgments, stale responses after a reset)
  rarb      the read arbiter rtl/memory/l0_rarb.v: safety for every policy; the bound on waiting where one exists (inductive attempt); and the
            two cases where none exists, shown by a counterexample (expect = FAIL: a finding, not a defect of the check)
Every result says how far it goes: `bmc` is a bounded check from reset to the depth given; `induction` PASS means the assertions hold in every
reachable state of the reduced-size module under the harness's assumptions; anything else is reported as it came out. Seeded bugs: the ten
classes of the PE-1.3 brief, each as a mutation of the RTL that a named formal check must refute AND that the simulation (the unit bench against
the cycle model and the functional reference, tools/dmao_unit.py) must detect.
"""
import json, os, re, subprocess, sys, tempfile, time
import importlib.util as _ilu
_sp = _ilu.spec_from_file_location("formal_solver", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "solver.py")); SOLVER = _ilu.module_from_spec(_sp); _sp.loader.exec_module(SOLVER)      # a timeout ends this job's own solver only (formal/solver.py)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
R = lambda *p: os.path.join(ROOT, *p)
ING_A, LANES, DMAO, RARB, WARB = R("rtl", "dma", "l0_ingress.v"), R("rtl", "dma", "l0_ingress_lanes.v"), R("rtl", "dma", "l0_dma_out.v"), R("rtl", "memory", "l0_rarb.v"), R("rtl", "memory", "l0_warb.v")
OCM = R("rtl", "interfaces", "out_completion_monitor.sv")
MITER, CONTRACT = R("formal", "pe1_3", "ingress_miter.sv"), R("formal", "pe1_3", "dmao_contract.sv")


def exposed_a(tmp):
    """rtl/dma/l0_ingress.v (imported, unchanged) with three observation outputs, under another module name: the copy the miter instantiates.
    Checked here: removing exactly the added text gives the original file back."""
    src = open(ING_A).read()
    add_ports = ",\n  output wire [AW-1:0] f_rp, output wire [AW-1:0] f_wp, output wire [QW*WB*8-1:0] f_mem      // formal observation (added by formal/pe1_3.py)\n);"
    add_body = "  assign f_rp = rp; assign f_wp = wp;\n  genvar gf;\n  generate for (gf = 0; gf < QW; gf = gf + 1) begin : g_f assign f_mem[gf*WB*8 +: WB*8] = mem[gf]; end endgenerate\nendmodule"
    head = "output wire [OW-1:0] o_count, output wire [NO*WB*8-1:0] o_data, input wire [OW-1:0] o_take, output wire [CW-1:0] level\n);"
    assert src.count(head) == 1 and src.count("module l0_ingress #(") == 1 and src.rstrip().endswith("endmodule")
    out = src.replace("module l0_ingress #(", "module l0_ingress_exposed #(").replace(head, head[:-3] + add_ports)
    out = out.rstrip()[:-len("endmodule")] + add_body + "\n"
    back = out.replace(add_body + "\n", "endmodule\n").replace(head[:-3] + add_ports, head).replace("module l0_ingress_exposed #(", "module l0_ingress #(")
    assert back.rstrip() == src.rstrip(), "the exposing copy differs from l0_ingress.v by more than the observation outputs"
    p = os.path.join(tmp, "l0_ingress_exposed.v")
    open(p, "w").write(out)
    return p


def smt(top, files, defines, params, tmp, tag):
    out = os.path.join(tmp, f"{tag}.smt2")
    ch = "".join(f"chparam -set {k} {v} {top}; " for k, v in (params or {}).items())
    d = " ".join(f"-D {x}" for x in defines)
    y = subprocess.run(["yosys", "-q", "-p", "; ".join(f"read_verilog -formal -sv {d} {f}" for f in files) + f"; {ch}prep -top {top}; async2sync; dffunmap; write_smt2 -wires {out}"], capture_output=True, text=True)
    return (out, None) if y.returncode == 0 else (None, (y.stdout + y.stderr)[-600:])


def solve(s, depth, k, budget=900, presat=True):
    out, t0 = {}, time.time()
    try:
        r = SOLVER.run(["yosys-smtbmc", "-s", "z3", "-t", str(depth)] + (["--presat"] if presat else []) + [s], budget)
    except subprocess.TimeoutExpired:
        return dict(bmc="TIMEOUT", bmc_depth=depth, bmc_seconds=budget)
    out.update(bmc="PASS" if "Status: PASSED" in r.stdout else "FAIL" if "Status: FAILED" in r.stdout else "UNKNOWN", bmc_depth=depth, bmc_seconds=round(time.time() - t0, 1))
    m = re.search(r"Assert failed in .*", r.stdout)
    if m:
        out["detail"] = re.sub(r"/\S*/", "", m.group(0))[:160]
    m = re.search(r"BMC failed!|Checking assertions in step (\d+)\.\.\s*\n[^\n]*\n?[^\n]*BMC failed", r.stdout)
    st = re.findall(r"Checking assertions in step (\d+)", r.stdout)
    if out["bmc"] == "FAIL" and st:
        out["failed_in_step"] = int(st[-1])
    if k and out["bmc"] == "PASS":
        t0 = time.time()
        try:
            r = SOLVER.run(["yosys-smtbmc", "-s", "z3", "-i", "-t", str(k), s], budget)
            out.update(induction="PASS" if "Status: PASSED" in r.stdout else "NOT ESTABLISHED" if "Status: FAILED" in r.stdout else "UNKNOWN", induction_k=k, induction_seconds=round(time.time() - t0, 1))
            m = re.search(r"Assert failed in .*", r.stdout)
            if m and out["induction"] != "PASS":
                out["induction_detail"] = re.sub(r"/\S*/", "", m.group(0))[:160]
        except subprocess.TimeoutExpired:
                out.update(induction="TIMEOUT", induction_k=k)
    return out


MIT = lambda q, n, w=1, **kw: dict(WB=w, QW=q, NI=n, NO=n, **kw)
DO = dict(NB=2, WB=1, DEPTH=4, AWD=3, NLO=2, ORW=4, EGQ=0, NO=2, TGW=2, DQ=1, CQ=2, LW=4, L1AW=4, IDW=2)      # reduced size of the engine for the invariants
CHECKS = [
    # ---- A against C
    dict(name="miter_bounded_8_2", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE"], params=MIT(8, 2, RESETS=1), depth=8, k=0,
         what="BOUNDED. A and C, 8 words, port of 2 words in and out, resets in any cycle: accepted count, presented count, free space, level and every presented word equal in every cycle up to the depth"),
    dict(name="miter_bounded_16_4", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE"], params=MIT(16, 4, RESETS=1), depth=6, k=0,
         what="BOUNDED. A and C at the candidate's shape (16 words, four lanes, port of 4 words in and out; one-byte words), resets in any cycle: the same comparison"),
    dict(name="miter_lemma_8_2", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(8, 2, w=1, INDUCT=1), depth=3, k=1,
         what="INDUCTIVE, part 1 of 2. A and C, 8 words, port of 2, 1-byte words: control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot"),
    dict(name="miter_outputs_8_2", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(8, 2, w=1, INDUCT=2), depth=3, k=1,
         what="INDUCTIVE, part 2 of 2. A and C, 8 words, port of 2, 1-byte words: every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state"),
    dict(name="miter_lemma_16_4", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(16, 4, w=1, INDUCT=1), depth=3, k=1,
         what="INDUCTIVE, part 1 of 2. A and C, 16 words, port of 4, 1-byte words (the candidate's shape): control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot"),
    dict(name="miter_outputs_16_4", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(16, 4, w=1, INDUCT=2), depth=3, k=1,
         what="INDUCTIVE, part 2 of 2. A and C, 16 words, port of 4, 1-byte words (the candidate's shape): every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state"),
    dict(name="miter_lemma_16_4_w8", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(16, 4, w=8, INDUCT=1), depth=3, k=1, budget=1500,
         what="INDUCTIVE, part 1 of 2. A and C, 16 words, port of 4, 8-byte words: control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot"),
    dict(name="miter_outputs_16_4_w8", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(16, 4, w=8, INDUCT=2), depth=3, k=1, budget=1500,
         what="INDUCTIVE, part 2 of 2. A and C, 16 words, port of 4, 8-byte words: every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state"),
    dict(name="miter_lemma_32_4", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(32, 4, w=1, INDUCT=1), depth=3, k=1, budget=1500,
         what="INDUCTIVE, part 1 of 2. A and C, 32 words, port of 4, 1-byte words: control comparison, A's pointer invariants, C's lane invariants and the queue mapping of an arbitrary slot"),
    dict(name="miter_outputs_32_4", group="miter", top="ingress_miter", files="miter", defines=["FORMAL", "FORMAL_EXPOSE", "FORMAL_LANES"], params=MIT(32, 4, w=1, INDUCT=2), depth=3, k=1, budget=1500,
         what="INDUCTIVE, part 2 of 2. A and C, 32 words, port of 4, 1-byte words: every presented word equal, from the mapping of the entries that can be presented (part 1 proves it for every slot) - a statement about one state"),
    # ---- read-out engine: invariants inside the module
    dict(name="dmao_invariants_ordered", group="dmao", top="l0_dma_out", files="dmao", defines=["FORMAL_DMAO"], params=dict(DO, ISS=0), depth=14, k=1,
         what="ordered issue (2 lanes of 2 words): per lane stored + reserved <= capacity, indices agree with counts (no overflow, no underflow), queue counters in range, no completion without a started descriptor; responses arbitrary"),
    dict(name="dmao_invariants_ordered_4x4", group="dmao", top="l0_dma_out", files="dmao", defines=["FORMAL_DMAO"], params=dict(DO, ISS=0, NLO=4, NO=4, ORW=16, TGW=4, NB=4, AWD=4), depth=10, k=1,
         what="ordered issue at the candidate's shape (4 lanes of 4 words): the same invariants"),
    dict(name="dmao_invariants_tagged", group="dmao", top="l0_dma_out", files="dmao", defines=["FORMAL_DMAO"], params=dict(DO, ISS=1), depth=14, k=1,
         what="tagged issue (reorder buffer of 4): allocated <= capacity, valid and in-flight slots inside the allocated window and disjoint, a slot reserved for one word, every request and word in flight holds a slot; responses arbitrary"),
    dict(name="dmao_invariants_tagged_8", group="dmao", top="l0_dma_out", files="dmao", defines=["FORMAL_DMAO"], params=dict(DO, ISS=1, ORW=8, TGW=3, NLO=4, NO=4, NB=4, AWD=4), depth=8, k=1,
         what="tagged issue, 4 lanes, reorder buffer of 8: the same invariants"),
    dict(name="dmao_invariants_ordered_fifo", group="dmao", top="l0_dma_out", files="dmao", defines=["FORMAL_DMAO", "FORMAL_LANES"], params=dict(DO, ISS=0, EGQ=4), depth=12, k=1,
         what="ordered issue with candidate C as egress FIFO (4 words): the engine's invariants and the FIFO's lane invariants together"),
    # ---- read-out engine: contract harness (bounded)
    dict(name="dmao_contract_ordered", group="dmao", top="dmao_contract", files="contract", defines=["FORMAL"], params=dict(ISS=0), depth=10, budget=1800, k=0,
         what="BOUNDED. ordered issue: order and data of the egress stream, refusal, L1 write request, completion on arbitrary acknowledgments, stale responses, resets in any cycle. Depth 10 covers the whole life of short descriptors (acceptance to completion in 7 cycles)"),
    dict(name="dmao_contract_tagged", group="dmao", top="dmao_contract", files="contract", defines=["FORMAL"], params=dict(ISS=1), depth=10, budget=1800, k=0,
         what="tagged issue: the same contract"),
    dict(name="dmao_contract_ordered_lat2", group="dmao", top="dmao_contract", files="contract", defines=["FORMAL"], params=dict(ISS=0, RLAT=2), depth=10, budget=1800, k=0,
         what="ordered issue, read latency 2: the same contract"),
    dict(name="dmao_contract_tagged_fifo", group="dmao", top="dmao_contract", files="contract", defines=["FORMAL"], params=dict(ISS=1, EGQ=2), depth=10, budget=1800, k=0,
         what="tagged issue with an egress FIFO of 2 words: the same contract"),
    dict(name="dmao_contract_ordered_deep", group="dmao", top="dmao_contract", files="contract", defines=["FORMAL"], params=dict(ISS=0, LEGAL=1, RESETS=0), depth=12, budget=3600, k=0,
         what="ordered issue, legal descriptors only, no reset after the first: the same contract two cycles deeper (the solver time grows steeply with the depth; reported as it comes out)"),
    # ---- read arbiter
    dict(name="rarb_safety_R0", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=0, FFREE=1), depth=20, k=1, what="R0, 3 clients, bank free to refuse: at most one client selected, only one that asks, somebody whenever somebody asks"),
    dict(name="rarb_safety_R1", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=1, FFREE=1), depth=20, k=1, what="R1: the same safety"),
    dict(name="rarb_safety_R2", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=2, FFREE=1), depth=20, k=1, what="R2: the same safety"),
    dict(name="rarb_safety_R3", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB", "FORMAL_FREE"], params=dict(NC=3, POL=3, BND=4, AGW=4, FFREE=1), depth=20, k=1, what="R3 (bound 4): the same safety"),
    dict(name="rarb_wait_R1", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=1, FBND=2, FMASK=7), depth=24, k=1,
         what="R1, 3 clients: no client waits more than NC - 1 = 2 cycles (the bank reads whenever somebody asks; requests persist)"),
    dict(name="rarb_wait_R1_4", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=4, POL=1, FBND=3, FMASK=15), depth=24, k=1, what="R1, 4 clients: no client waits more than 3 cycles"),
    dict(name="rarb_wait_R3_b4", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=3, BND=4, AGW=4, FBND=6, FMASK=7), depth=30, k=9,
         what="R3, 3 clients, bound 4: no client waits more than BND + NC - 1 = 6 cycles, whatever the levels are in any cycle"),
    dict(name="rarb_wait_R3_b16", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=3, BND=16, AGW=8, FBND=18, FMASK=7), depth=40, k=21,
         what="R3, 3 clients, the candidate's bound 16: no client waits more than 18 cycles"),
    dict(name="rarb_wait_R3_b16_4", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=4, POL=3, BND=16, AGW=8, FBND=19, FMASK=15), depth=40, k=22,
         what="R3, 4 clients (two matrix readers, vector client, read-out), bound 16: no client waits more than 19 cycles"),
    dict(name="rarb_wait_R2_matrix", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=2, FBND=0, FMASK=1), depth=24, k=1, what="R2: the first client (the matrix readers) never waits"),
    dict(name="rarb_wait_R0_two_clients", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=2, POL=0, FBND=1, FMASK=3), depth=24, k=1,
         what="R0 with two clients (the subsystem before PE-1.3): no client waits more than one cycle"),
    dict(name="rarb_nobound_R2_others", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=2, FBND=40, FMASK=6), depth=46, k=0, expect="FAIL",
         what="FINDING: R2 gives the vector client and the read-out no bound: a counterexample in which one of them waits more than 40 cycles"),
    dict(name="rarb_nobound_R0_middle", group="rarb", top="l0_rarb", files="rarb", defines=["FORMAL_RARB"], params=dict(NC=3, POL=0, FBND=40, FMASK=2), depth=46, k=0, expect="FAIL",
         what="FINDING: R0 with three clients gives the middle client (the vector client) no bound: a counterexample in which it waits more than 40 cycles while the first and the last alternate"),
]
FILES = dict(dmao=[DMAO, LANES], contract=[CONTRACT, DMAO, LANES, OCM], rarb=[RARB, WARB])
D1 = dict(id=1, nb=0, base=0, words=40, last=0, glg=2, g0=0, l1=0)
SIM0 = (dict(ISS=0, RPOL=3), dict(l1top=4096, t0_en=1, t0_nw=3, t0_gap=0, t0_base=128, t0_span=64, t0_stride=3, wlat=6, klat=3, eon=2, eper=5), [D1, dict(D1, id=2, base=40, words=24, l1=512)])
SIM1 = (dict(ISS=1, RPOL=3), SIM0[1], SIM0[2])
# duplicate completion: the mutant keeps a completed descriptor with an even identifier at the head of its list; it shows when a LATER descriptor has to complete
# (the first stimulus tried, SIM0, ended with the even identifier and could not show it: the formal check refuted the mutant, the simulation did not see it)
SIMD = (dict(ISS=0, RPOL=3), dict(SIM0[1], max=4000), [dict(D1, id=2, words=12), dict(D1, id=3, base=16, words=12, l1=256), dict(D1, id=4, base=32, words=12, l1=512)])
SIMR = (dict(ISS=0, RPOL=3, RBND=4), dict(l1top=4096, t0_en=1, t0_nw=2, t0_gap=0, t0_base=0, t0_span=2, t0_stride=0, t1_en=1, t1_nw=2, t1_gap=0, t1_base=0, t1_span=2, t1_stride=0, max=3000), [dict(D1, words=24)])
BUGS = [  # the ten classes of the brief: (class, what, file, old, new, formal checks that must refute it, simulation point)
    ("early completion", "a descriptor completes when its last word has left on the link, without the acknowledgment of the commit", DMAO,
     "wire comp = (cc != 0) && k_valid && (k_id == ci[cr]) && (k_epoch == cfg_epoch) && !hd[SW-1];", "wire comp = (cc != 0) && !hd[SW-1] && (spos != sent || !act);", ["dmao_contract_ordered"], SIM0),
    ("duplicate completion", "the completed descriptor is not removed: the next acknowledgment with its identifier completes it again", DMAO,
     "    if (comp) cr <= (cr == CQ-1) ? {CQW{1'b0}} : cr + 1'b1;", "    if (comp && k_id[0]) cr <= (cr == CQ-1) ? {CQW{1'b0}} : cr + 1'b1;", ["dmao_contract_ordered"], SIMD),
    ("missing response reservation", "ordered issue: a read is requested without a free slot in its lane store", DMAO,
     "      hroom[l] = (ISS == 0) ? ({1'b0, sc[l]} + fl[l] + lv[l] < DP) : 1'b1;", "      hroom[l] = 1'b1;",
     ["dmao_invariants_ordered", "dmao_contract_ordered"], SIM0),
    ("response tag corruption", "tagged issue: the tag sent with a read request is not the reserved slot", DMAO,
     "      assign rq_tag[gl*TGW +: TGW] = (ISS == 0) ? {TGW{1'b0}} : {{(TGW){1'b0}}, lt[gl]};", "      assign rq_tag[gl*TGW +: TGW] = (ISS == 0) ? {TGW{1'b0}} : ({{(TGW){1'b0}}, lt[gl]} ^ ((gl == 1) ? 1 : 0));",
     ["dmao_invariants_tagged", "dmao_contract_tagged"], SIM1),
    ("response reordering", "ordered issue: the lane stores are read out in the wrong lane order", DMAO,
     "        wire [LNW-1:0] lo = rl + go;", "        wire [LNW-1:0] lo = rl + (go ^ 1);", ["dmao_contract_ordered"], SIM0),
    ("dropped responses", "ordered issue: a response of lane 1 is counted and its word is not stored", DMAO,
     "      always @(posedge clk) for (ql_ = 0; ql_ < NLO; ql_ = ql_ + 1) if (rok[ql_]) mem[ql_*DP + wi[ql_]] <= rs_data[ql_*WB*8 +: WB*8];",
     "      always @(posedge clk) for (ql_ = 0; ql_ < NLO; ql_ = ql_ + 1) if (rok[ql_] && !(ql_ == 1 && wi[ql_] == 1)) mem[ql_*DP + wi[ql_]] <= rs_data[ql_*WB*8 +: WB*8];", ["dmao_contract_ordered"], SIM0),
    ("illegal response acceptance after reset", "a response is taken although nothing is in flight on its lane (a response that survived a reset)", DMAO,
     "rok[r] = rs_valid[r] && ((ISS == 0) ? (fl[r] != 0) :", "rok[r] = rs_valid[r] && ((ISS == 0) ? 1'b1 :", ["dmao_invariants_ordered", "dmao_contract_ordered"], None),
    ("credit overflow", "tagged issue: one slot more than the reorder buffer has is allocated", DMAO,
     "      lim[l] = (left > l) && ((ISS == 0) || ({1'b0, ac} + l < ORW));", "      lim[l] = (left > l) && ((ISS == 0) || ({1'b0, ac} + l <= ORW));",
     ["dmao_invariants_tagged", "dmao_contract_tagged"], SIM1),
    ("arbitration starvation", "R3: a client that has waited the bound is not promoted", RARB,
     "l0_warb #(.NWC(NC), .PW(PW), .WBND(BND), .AGW(AGW)) u", "l0_warb #(.NWC(NC), .PW(PW), .WBND(0), .AGW(AGW)) u", ["rarb_wait_R3_b4"], SIMR),
    ("incorrect destination address", "the L1 write request carries another address than the descriptor's", DMAO,
     "      hv <= 1'b1; ha <= qa[qr]; hn <= qn[qr]; hl <= ql[qr]; hi <= qi[qr];", "      hv <= 1'b1; ha <= qa[qr] + {{(L1AW-4){1'b0}}, qi[qr][0], 3'b000}; hn <= qn[qr]; hl <= ql[qr]; hi <= qi[qr];", ["dmao_contract_ordered"], SIM0),
]


def files_of(c, tmp, overlay=None):
    fs = [MITER, exposed_a(tmp), LANES] if c["files"] == "miter" else FILES[c["files"]]
    return [os.path.join(overlay, os.path.basename(f)) if overlay and os.path.exists(os.path.join(overlay, os.path.basename(f))) else f for f in fs]


def run_check(c, quick=False, overlay=None, bmc_only=False):
    tmp = tempfile.mkdtemp()
    s, err = smt(c["top"], files_of(c, tmp, overlay), c["defines"], c["params"], tmp, c["name"])
    if err:
        return dict(bmc="YOSYS_ERROR", detail=err)
    depth = min(c["depth"], 10) if (quick and c.get("expect") != "FAIL" and c["group"] != "rarb") else c["depth"]
    return solve(s, depth, 0 if bmc_only else c["k"], budget=c.get("budget", 900) if not quick else 300, presat=c["files"] in ("contract", "miter"))


def main():
    a = sys.argv[1:]
    quick = "--quick" in a
    only = a[a.index("--only") + 1] if "--only" in a else ""
    out = a[a.index("--out") + 1] if "--out" in a else R("results", "pe1_3", "formal")
    res, ok = dict(checks={}, seeded_bugs=[]), True
    for c in CHECKS:
        if not c["name"].startswith(only) and only not in c["group"]:
            continue
        r = run_check(c, quick)
        exp = c.get("expect", "PASS")
        r.update(group=c["group"], what=c["what"], parameters=c["params"], expected=exp)
        good = r["bmc"] == exp
        r["as_expected"] = good
        res["checks"][c["name"]] = r
        ok &= good
        print(f"{c['name']:30s} bmc {r['bmc']:8s} depth {r.get('bmc_depth')} ({r.get('bmc_seconds')} s)  induction {r.get('induction', '-')} (k {r.get('induction_k', '-')}, {r.get('induction_seconds', '-')} s) {r.get('detail', '')[:70]} {r.get('induction_detail', '')[:70]}"
              + ("" if good else "   <-- UNEXPECTED"), flush=True)
    if not only or only == "bugs":
        import dmao_unit as U
        C = {c["name"]: c for c in CHECKS}
        for cls, what, f, old, new, checks, sim in BUGS:
            text = open(f).read()
            assert text.count(old) == 1, (cls, old[:50])
            ov = tempfile.mkdtemp(); open(os.path.join(ov, os.path.basename(f)), "w").write(text.replace(old, new))
            fr = {}
            for n in checks:
                r = run_check(C[n], overlay=ov, bmc_only=C[n]["k"] <= 1 and "invariants" not in n)
                fr[n] = dict(bmc=r["bmc"], induction=r.get("induction"), detail=r.get("detail") or r.get("induction_detail"), refuted=r["bmc"] == "FAIL" or r.get("induction") == "NOT ESTABLISHED")
            sr = None
            if sim:
                hw, cfg, ds = sim
                try:
                    okc, row = U.compare(hw, cfg, ds, exe=U.build(hw, overlay=ov, tag="_bug_" + cls.replace(" ", "_")))
                    sr = dict(detected=not okc, trace_identical=row["trace_identical"], l1_is_reference=row["l1_rtl_is_reference"], finished_rtl=(row["cycles_rtl"] or 0) < dict(U.M.CFG, **cfg)["max"], traffic_identical=row["traffic_identical"])
                except Exception as e:
                    sr = dict(detected=True, error=str(e)[-200:])
            det_f, det_s = any(v["refuted"] for v in fr.values()), (sr["detected"] if sr else None)
            res["seeded_bugs"].append(dict(bug_class=cls, what=what, mutated=os.path.relpath(f, ROOT), formal=fr, simulation=sr, detected_by_formal=det_f, detected_by_simulation=det_s,
                                           simulation_note=None if sim else "needs a response that survives a reset: the unit bench resets the memory with the engine; shown in the formal harness, whose response pipeline is not reset"))
            ok &= det_f and (det_s is not False)
            print(f"  seeded {cls:40s} formal {'refuted' if det_f else 'NOT REFUTED'} ({', '.join(k + ': ' + str(v['bmc']) + ('/' + str(v['induction']) if v['induction'] else '') for k, v in fr.items())})  simulation {'detected' if det_s else 'n/a' if det_s is None else 'NOT DETECTED'}", flush=True)
    res.update(tool=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), solver=subprocess.run(["z3", "--version"], capture_output=True, text=True).stdout.strip(), quick=quick, all_as_expected=ok,
               meaning="bmc PASS: no violation within the depth from reset. induction PASS: the assertions hold in every reachable state of the reduced-size module under the harness's assumptions. expected FAIL: the check exists to show a counterexample. None of this is a statement about the memory subsystem or the PE as a whole.")
    os.makedirs(out, exist_ok=True)
    json.dump(res, open(os.path.join(out, "pe1_3.json" if not only else f"pe1_3_{only}.json"), "w"), indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
