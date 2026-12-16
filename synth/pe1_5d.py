#!/usr/bin/env python3
"""PE-1.5 stage d, experiment XD4: the cost of validated configuration and region ownership. Generic synthesis (Yosys: synth; abc -g NAND; the flow of the
closure, synth/aix_arch_synth.py) -> results/pe1_5d/synthesis.json.

    python3 synth/pe1_5d.py [--only NAME_PREFIX]

Evidence class SYNTHESIZED (generic NAND2 mapping, no cell library, no wires, no placement): flip-flops, NAND2-equivalent logic, depth in NAND2 levels.
STRUCTURAL figures: they order alternatives and show growth; they are not timing closure and no clock frequency follows from them.

  table      rtl/l1/l1_own.v at 2, 4, 8, 16 entries x 1, 2, 4 ports (the 12 jobs of docs/61 section 4), 2 MiB of 64-byte words (15 address bits), generation width 4
  port       the acceptance logic of a two-port L1 (synth/tops/l1_port_own.v: the front and the port guards, no channels, no banks): the mechanisms off (the guards
             of the tag), validated configuration alone, and with the table at 2, 4, 8, 16 entries. Depth per path group: request -> channel valid and
             refusal (THE acceptance path), control channel -> its answer, anything -> registers
  pe         the PE's controllers: the read-out engine and its guard (original against variant B), the DMA-IN controller (OWN = 0 against 1)
"""
import json, os, subprocess, sys, tempfile, time
from collections import defaultdict, deque

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), os.path.join(ROOT, "tools")]
import aix_arch_synth as S, run as SR  # noqa: E402
import gen_params as GP  # noqa: E402

# --depth: a second structural proxy. The default flow (abc -g NAND) maps for AREA and its depth moves by 10 to 20 levels when logic that is not on a path changes
# (docs/71 section 4). `abc -lut 2` maps into 2-input lookup tables with a DEPTH-OPTIMAL mapper: the depth is then in levels of two-input functions and is the
# shortest the mapper finds for that logic. Neither is timing.
DEPTH_FLOW = "--depth" in sys.argv
L1F = ["rtl/l1/l1_front.v", "rtl/l1/l1_cfg.v", "rtl/l1/l1_own.v", "rtl/l1/l1_guard.v"]
RQ_IN = ("rq_valid", "rq_addr", "rq_words", "rq_last", "rq_tok", "wq_valid", "wq_addr", "wq_words", "wq_last", "wq_tok", "wq_id", "wq_epoch", "rd_ent", "rd_gen", "rd_lo", "rd_hi", "wr_ent", "wr_gen", "wr_lo", "wr_hi")
RQ_OUT = ("c_rq_valid", "c_wq_valid", "rq_err", "wq_err", "rq_code", "wq_code", "rd_ok", "wr_ok", "rd_code", "wr_code")
RDY_OUT = ("rq_ready", "wq_ready", "rd_vld", "wr_vld", "wr_hold")      # PE-1.5d.1: the clients' ready as the front gives it
RC_IN = ("rc_valid", "rc_op", "rc_ent", "rc_lo", "rc_hi", "rc_wr", "rc_rdm", "rc_gen")
RC_OUT = ("rc_ready", "rc_err", "rc_code", "rc_state", "rc_gout", "rc_rvalid")
PORT = dict(NP=2, WB=64, AW=15, CAPW=32768, RQ=4, WQ=4, NI=4)


def jobs():
    c = GP.generics(GP.load(os.path.join(ROOT, "config", "pe14c_candidate.yaml")))
    J = []
    for r in (2, 4, 8, 16):
        for p in (1, 2, 4):
            J.append(dict(name=f"table_r{r}_p{p}", group="table", top="l1_own", sources=["rtl/l1/l1_own.v"], params=dict(NP=p, R=r, GW=4, AW=15, CAPW=32768, RQ=6, WQ=4, XW=33), what=f"the region table, {r} entries, {p} port(s)"))
    P1 = ["synth/tops/l1_port_own.v"] + L1F
    J.append(dict(name="port_off", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=0, OWN=0), what="acceptance logic of two ports, mechanisms off (the guards of the tag)"))
    J.append(dict(name="port_cfgv", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=0), what="... with validated configuration"))
    for r in (2, 4, 8, 16):
        J.append(dict(name=f"port_own_r{r}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=1, R=r, GW=4), what=f"... with validated configuration and the region table of {r} entries"))
    eng = dict(NB=c["L0NB"], WB=c["L0WB"], DEPTH=c["L0DEPTH"], AWD=(c["L0NB"] * c["L0DEPTH"] - 1).bit_length(), NLO=c["DONL"], ISS=c["DOISS"], ORW=c["DORW"], EGQ=c["DOEGQ"], NO=c["DONO"], TGW=4, DQ=c["DODQ"], CQ=c["DOCQ"])
    J.append(dict(name="engine_original", group="pe", top="l0_dma_out", sources=["rtl/dma/l0_dma_out.v", "rtl/dma/l0_ingress_lanes.v"], params=eng, what="read-out engine of the tag"))
    J.append(dict(name="engine_b", group="pe", top="l0_dma_out_b", sources=["rtl/dma/l0_dma_out_b.v", "rtl/dma/l0_ingress_lanes.v"], params=dict(eng, TKW=7, BYP=0), what="read-out engine, variant B"))
    J.append(dict(name="engine_b_bypass", group="pe", top="l0_dma_out_b", sources=["rtl/dma/l0_dma_out_b.v", "rtl/dma/l0_ingress_lanes.v"], params=dict(eng, TKW=7, BYP=1), what="read-out engine, variant B with the bypass"))
    gd = dict(NB=c["L0NB"], WB=c["L0WB"], DEPTH=c["L0DEPTH"], AWD=eng["AWD"], WAW=15)
    J.append(dict(name="guard_original", group="pe", top="l0_dma_out_guard", sources=["rtl/dma/l0_dma_out_guard.v"], params=dict(gd, NT=c["DODQ"] + c["DOCQ"]), what="read-out guard of the tag"))
    J.append(dict(name="guard_b", group="pe", top="l0_dma_out_guard_b", sources=["rtl/dma/l0_dma_out_guard_b.v"], params=dict(gd, NT=c["DODQ"] + c["DOCQ"] + 1, RW=3, GW=4), what="read-out guard, variant B"))
    di = dict(NB=c["L0NB"], WB=c["L0WB"], DEPTH=c["L0DEPTH"], AWD=eng["AWD"], NWL=(c["C"] * 4 + c["L0WB"] - 1) // c["L0WB"], DQ=c["DIDQ"], OQ=c["DIOQ"], WAW=15)
    J.append(dict(name="dma_in_off", group="pe", top="l0_dma_in", sources=["rtl/dma/l0_dma_in.v"], params=dict(di, OWN=0, TKW=1), what="DMA-IN controller, OWN = 0 (the tag's behaviour)"))
    J.append(dict(name="dma_in_own", group="pe", top="l0_dma_in", sources=["rtl/dma/l0_dma_in.v"], params=dict(di, OWN=1, TKW=7), what="DMA-IN controller, OWN = 1"))
    return J


def jobs_d1():
    """PE-1.5d.1, experiment XR3 (docs/70): the registered interfaces against the combinational reference"""
    J = []; P1 = ["synth/tops/l1_port_own.v"] + L1F
    M = (("comb", 0, 0), ("pr", 1, 0), ("rc", 0, 1), ("pr_rc", 1, 1))
    for m, pr, rc in M:
        J.append(dict(name=f"port_r8_{m}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=1, R=8, GW=4, PR=pr, RC=rc), what=f"acceptance logic of two ports, 8 entries, {m}"))
        J.append(dict(name=f"table_r8_p2_{m}", group="table", top="l1_own", sources=["rtl/l1/l1_own.v"], params=dict(NP=2, R=8, GW=4, AW=15, CAPW=32768, RQ=6, WQ=4, XW=33, PR=pr, RC=rc), what=f"the region table, 8 entries, 2 ports, {m}"))
    for m, pr, rc in (M[0], M[3]):
        for r in (2, 4, 16):
            J.append(dict(name=f"port_r{r}_{m}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=1, R=r, GW=4, PR=pr, RC=rc), what=f"acceptance logic of two ports, {r} entries, {m}"))
        for np_ in (1, 4):
            J.append(dict(name=f"port_r8_p{np_}_{m}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, NP=np_, CFGV=1, OWN=1, R=8, GW=4, PR=pr, RC=rc), what=f"acceptance logic of {np_} port(s), 8 entries, {m}"))
    J.append(dict(name="port_off", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=0, OWN=0), what="acceptance logic of two ports, mechanisms off (the guards of the tag)"))
    c = GP.generics(GP.load(os.path.join(ROOT, "config", "pe14c_candidate.yaml")))
    J.append(dict(name="guard_b", group="pe", top="l0_dma_out_guard_b", sources=["rtl/dma/l0_dma_out_guard_b.v"], params=dict(NB=c["L0NB"], WB=c["L0WB"], DEPTH=c["L0DEPTH"], AWD=(c["L0NB"] * c["L0DEPTH"] - 1).bit_length(), WAW=15, NT=c["DODQ"] + c["DOCQ"] + 1, RW=3, GW=4), what="read-out guard, variant B (it waits for the answer of its seal in both control modes)"))
    assert len(J) <= 24
    return J


def jobs_f():
    """PE-1.5 stage f (docs/77 section 1): the registered request boundary against the combinational reference and the baseline with registered control"""
    J = []; P1 = ["synth/tops/l1_port_own.v"] + L1F
    M = (("comb", 0, 0), ("rc", 1, 0), ("rb", 0, 1), ("rc_rb", 1, 1))
    for m, rc, rb in M:
        J.append(dict(name=f"port_r8_{m}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=1, R=8, GW=4, PR=0, RC=rc, RB=rb), what=f"acceptance logic of two ports, 8 entries, {m}"))
    for m, rc, rb in (M[1], M[3]):
        for r in (2, 16):
            J.append(dict(name=f"port_r{r}_{m}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=1, R=r, GW=4, PR=0, RC=rc, RB=rb), what=f"acceptance logic of two ports, {r} entries, {m}"))
        for np_ in (1, 4):
            J.append(dict(name=f"port_r8_p{np_}_{m}", group="port", top="l1_port_own", sources=P1, params=dict(PORT, NP=np_, CFGV=1, OWN=1, R=8, GW=4, PR=0, RC=rc, RB=rb), what=f"acceptance logic of {np_} port(s), 8 entries, {m}"))
    J.append(dict(name="port_off", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=0, OWN=0), what="acceptance logic of two ports, mechanisms off (the guards of the tag)"))
    J.append(dict(name="port_cfgv_rb", group="port", top="l1_port_own", sources=P1, params=dict(PORT, CFGV=1, OWN=0, RB=1), what="acceptance logic of two ports, validated configuration and the boundary, no table (the guards alone behind a slot)"))
    return J


AG_IN = dict(software=("o_valid", "o_kind", "o_addr", "o_words", "o_tok", "o_tag", "o_lo", "o_hi", "o_wr", "o_rdm", "r_ready"),
             l1=("rq_ready", "rq_err", "rq_code", "ig_count", "ig_data", "wq_ready", "wq_err", "wq_code", "eg_take", "k_valid", "rc_ready", "rc_rvalid", "rc_err", "rc_code", "rc_state", "rc_gout", "cfg_ok", "cfg_err", "fl_done", "p_open", "p_epoch"),
             external=("x_ready", "xi_count", "xi_data", "xo_take"))
AG_OUT = dict(software=("o_ready", "r_valid", "r_tag", "r_status", "r_code", "r_state", "r_gen"),
              l1=("rq_valid", "rq_addr", "rq_words", "rq_tok", "ig_take", "wq_valid", "wq_addr", "wq_words", "wq_tok", "wq_id", "wq_epoch", "eg_count", "eg_data", "rc_valid", "rc_op", "rc_ent", "rc_lo", "rc_hi", "rc_wr", "rc_rdm", "rc_gen", "cfg_valid", "cfg_wlo", "cfg_whi", "cfg_manage", "fl_req"),
              external=("x_valid", "x_dir", "x_words", "x_tag", "x_flush", "xi_take", "xo_count", "xo_data"))


def jobs_e():
    """PE-1.5 stage e (docs/72 section 6; at most 12 jobs): the system-side agent in its credit modes and sizes; the urgency hint logic of the table"""
    J = []; c = GP.generics(GP.load(os.path.join(ROOT, "config", "pe14c_candidate.yaml")))
    ag = dict(WB=c["L0WB"], NI=c.get("INGNI", 4), NO=c.get("DONO", 4), OPQ=4, RSQ=4, FW=2, FR=2, CR=4, CRM=1, TKW=7, RW=3, GW=4, AW1=16, PW=1, NP=2, TGW=8)
    for name, par, what in (("agent_shared", dict(), "4 credits shared, 2 in flight per direction, queues of 4"), ("agent_fixed", dict(CRM=0), "the same, FIXED credits"), ("agent_reserve", dict(CRM=2), "the same, SHARED WITH A RESERVE"),
                            ("agent_fw4", dict(FW=4, FR=4, CR=8), "8 credits shared, 4 in flight per direction"), ("agent_q8", dict(OPQ=8, RSQ=8), "queues of 8"), ("agent_q2", dict(OPQ=2, RSQ=2), "queues of 2")):
        J.append(dict(name=name, group="agent", top="sys_agent", sources=["rtl/sys/sys_agent.v"], params=dict(ag, **par), what="system-side agent: " + what, starts=AG_IN, ends=AG_OUT))
    for r in (8, 16):
        J.append(dict(name=f"table_r{r}_p2_rc", group="table", top="l1_own", sources=["rtl/l1/l1_own.v"], params=dict(NP=2, R=r, GW=4, AW=15, CAPW=32768, RQ=6, WQ=4, XW=33, PR=0, RC=1), what=f"the region table, {r} entries, 2 ports, registered control (at commit d9e4d31 with the urgency hint output: registers -> o_urg)"))
    J.append(dict(name="port_r8_rc", group="port", top="l1_port_own", sources=["synth/tops/l1_port_own.v"] + L1F, params=dict(PORT, CFGV=1, OWN=1, R=8, GW=4, PR=0, RC=1), what="acceptance logic of two ports, 8 entries, the provisional configuration, on the files of stage e (hint output left open)"))
    assert len(J) <= 12
    return J


def one(job, timeout=3000):
    tmp = tempfile.mkdtemp(); t0 = time.time()
    paths = SR._prepared(job, tmp)
    reads = "\n".join(f"read_verilog -sv {q}" for q in paths); js = os.path.join(tmp, "g.json")
    r = subprocess.run(["yosys", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nsynth -top {job['top']}\nabc {'-lut 2' if DEPTH_FLOW else '-g NAND'}\nopt_clean\nltp -noff\nstat\nwrite_json {js}"], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        return dict(error=[l for l in (r.stdout + r.stderr).splitlines() if "ERROR" in l][-1:])
    import re
    tail = r.stdout[r.stdout.rfind("Printing statistics"):]
    cells = {m.group(2): int(m.group(1)) for m in re.finditer(r"^\s+(\d+)\s+(\$_\w+_)\s*$", tail, re.M)}
    ff = sum(v for k, v in cells.items() if "DFF" in k)
    GEW = {"$_NAND_": 1.0, "$_NOT_": 0.67, "$_AND_": 1.33, "$_OR_": 1.33, "$_NOR_": 1.0, "$_ANDNOT_": 1.33, "$_ORNOT_": 1.33, "$_XOR_": 2.33, "$_XNOR_": 2.33, "$_MUX_": 2.33}
    comb = sum(GEW.get(k, 1.5) * v for k, v in cells.items() if "DFF" not in k)
    m = re.search(r"Longest topological path in .* \(length=(\d+)\)", r.stdout)
    luts = sum(int(x) for x in re.findall(r"^\s+(\d+)\s+\$lut\s*$", tail, re.M))
    out = dict(flip_flops=ff, logic_nand2_equivalents=round(comb), depth_nand2_levels=int(m.group(1)) if m else None) if not DEPTH_FLOW else dict(flip_flops=ff, two_input_functions=luts, depth_two_input_levels=int(m.group(1)) if m else None)
    # depth per path group, on the mapped netlist (the method of synth/ingress.py)
    mod = json.load(open(js))["modules"][job["top"]]
    drv, sinks, cmb, regq, regd = {}, defaultdict(list), {}, set(), set()
    for n, c in mod["cells"].items():
        pd = c["port_directions"]
        if c["type"].startswith(("$_DFF", "$_SDFF", "$_ADFF", "$_ALDFF", "$_DLATCH")):
            for pn, bits in c["connections"].items():
                if pn in ("C", "R", "S", "CLK", "ARST"):
                    continue
                for b in bits:
                    if isinstance(b, int):
                        (regq if pd[pn] == "output" else regd).add(b)
        else:
            ins = [b for pn, bits in c["connections"].items() if pd[pn] == "input" for b in bits if isinstance(b, int)]
            outs = [b for pn, bits in c["connections"].items() if pd[pn] == "output" for b in bits if isinstance(b, int)]
            cmb[n] = (ins, outs)
            for b in outs:
                drv[b] = n
            for b in ins:
                sinks[b].append(n)
    indeg = {n: sum(1 for b in ins if b in drv) for n, (ins, _) in cmb.items()}
    order, q = [], deque(n for n, d in indeg.items() if d == 0)
    while q:
        n = q.popleft(); order.append(n)
        for b in cmb[n][1]:
            for s_ in sinks[b]:
                indeg[s_] -= 1
                if indeg[s_] == 0:
                    q.append(s_)
    ports = mod["ports"]
    pb = lambda names: {b for n in names if n in ports for b in ports[n]["bits"] if isinstance(b, int)}
    starts = dict(request=pb(RQ_IN), control=pb(RC_IN), registers=regq)
    ends = dict(request_answer=pb(RQ_OUT), control_answer=pb(RC_OUT), client_ready=pb(RDY_OUT), hint=pb(("o_urg",)), registers=regd)
    if "starts" in job:      # a block with its own path groups (the agent)
        starts = dict({k: pb(v) for k, v in job["starts"].items()}, registers=regq); ends = dict({k: pb(v) for k, v in job["ends"].items()}, registers=regd)
    paths_ = {}
    for sn, sb in starts.items():
        if not sb:
            continue
        lvl = {b: 0 for b in sb}
        for n in order:
            ins, outs = cmb[n]
            d = max((lvl[b] for b in ins if b in lvl), default=None)
            if d is not None:
                for b in outs:
                    lvl[b] = d + 1
        for en, eb in ends.items():
            v = max((lvl[b] for b in eb if b in lvl), default=None)
            if v is not None:
                paths_[f"{sn} -> {en}"] = v
    out.update(depth_by_path=paths_, seconds=round(time.time() - t0, 1))
    return out


def main():
    a = sys.argv[1:]
    only = a[a.index("--only") + 1] if "--only" in a else None
    d1 = "--d1" in a      # the refinement's list -> results/pe1_5d1/synthesis.json
    se = "--e" in a       # stage e -> results/pe1_5e/synthesis.json
    sf = "--f" in a       # stage f -> results/pe1_5f/synthesis.json, synthesis_depth.json
    J = [j for j in (jobs_f() if sf else jobs_e() if se else jobs_d1() if d1 else jobs()) if not only or j["name"].startswith(only)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, J))
    rows = [dict(name=j["name"], group=j["group"], top=j["top"], parameters=j["params"], what=j["what"], **r) for j, r in zip(J, res)]
    for r in rows:
        print(f"{r['name']:18s} ff {r.get('flip_flops')}  logic {r.get('logic_nand2_equivalents', r.get('two_input_functions'))}  depth {r.get('depth_nand2_levels', r.get('depth_two_input_levels'))}  {r.get('depth_by_path') or r.get('error')}")
    if not only:
        ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
        assert d1 or sf or (se and DEPTH_FLOW), "results/pe1_5d/synthesis.json is the closed record of stage d (review stop 3): run with --d1, or --e --depth"
        od = "pe1_5f" if sf else "pe1_5e" if se else "pe1_5d1"; os.makedirs(os.path.join(ROOT, "results", od), exist_ok=True)
        json.dump(dict(evidence=("SYNTHESIZED: depth-optimal mapping into 2-input lookup tables (yosys synth; abc -lut 2): levels of two-input functions; structural, not timing" if DEPTH_FLOW else "SYNTHESIZED: generic NAND2 mapping (yosys synth; abc -g NAND), structural figures, no cell library and no wires"), tool=ver, jobs=len(rows), rows=rows), open(os.path.join(ROOT, "results", od, "synthesis.json" if se else "synthesis_depth.json" if DEPTH_FLOW else "synthesis.json"), "w"), indent=1)
    return 0 if all("error" not in r for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
