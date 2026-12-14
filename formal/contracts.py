#!/usr/bin/env python3
"""Formal checks of the memory interface contract (docs/18_protocol_verification.md): Yosys + yosys-smtbmc + z3.

    python3 formal/contracts.py [--quick] [--set pe1_1 | pe1_2]     -> results/<set>/formal/contracts.json (pe1_2: every ingress organisation)

Each check is a harness of formal/contracts/ around an UNCHANGED RTL module and the contract monitors of rtl/interfaces/. Two ways per check:
bounded model checking from reset to a depth, and k-induction (which, when it passes, holds in every reachable state). Reduced sizes.
Seeded bugs: the same harness on a mutated copy of the RTL (or with a rule of the environment removed) must FAIL, which shows that the
assertions can fail. Nothing is weakened to make a proof pass: a check that does not pass is reported as it is.
"""
import json, os, re, subprocess, sys, tempfile, time
import importlib.util as _ilu
_sp = _ilu.spec_from_file_location("formal_solver", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "solver.py")); SOLVER = _ilu.module_from_spec(_sp); _sp.loader.exec_module(SOLVER)      # a timeout ends this job's own solver only (formal/solver.py)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MON = [os.path.join(ROOT, "rtl", "interfaces", f) for f in ("rv_monitor.sv", "ct_monitor.sv", "completion_monitor.sv")]
DMA, ING = os.path.join(ROOT, "rtl", "dma", "l0_dma.v"), os.path.join(ROOT, "rtl", "dma", "l0_ingress.v")
# Depths: 14 for A, C, D. The framed organisations B and E are checked to depth 12 with a longer time budget (their frame arithmetic is hard for the
# solver: about 17 and 28 minutes at depth 12 on the development machine; depth 14 did not finish within 600 s). The bound is reported with the result.
BUDGET = {"ingress_org_B": 3600, "ingress_org_E": 3600}
LANES, FRAMED, SEL = (os.path.join(ROOT, "rtl", "dma", f) for f in ("l0_ingress_lanes.v", "l0_ingress_framed.v", "l0_ingress_sel.v"))
ING_ALL = [ING, LANES, FRAMED, SEL]
INV_WHAT = "level never above the slots; lane pointers differ by the level; every lane holds exactly its share (lanes differ by at most one word, none overflows or underflows); never accepts beyond its room; never presents more than it holds"
ORG_WHAT = "never accepts more than offered, than the physical width or than its room (CT1 to CT3); no overflow or underflow; conservation; the oldest word always presented; order, no loss, no duplication of a watched word"
CHECKS = [  # (name, top, harness, RTL file, BMC depth, induction k, what)
    ("dma_write_side", "dma_contract", "dma_contract.sv", DMA, 14, 8, "l0_dma: write lanes hold word, address and data until granted (RV2, RV3); the source stream is never over-taken (CT1, CT2); completion exactly with the last commit, in order (CP1 to CP4)"),
    ("ingress_buffer", "ingress_contract", "ingress_contract.sv", ING, 14, 8, "A l0_ingress (generalized FIFO, the reference): " + ORG_WHAT),
    ("ingress_org_B", "ingress_contract", "ingress_contract.sv", FRAMED, 12, 8, "B l0_ingress_framed, frames of NI slots (QW 8, NI 2, NO 2): " + ORG_WHAT),
    ("ingress_org_C", "ingress_contract", "ingress_contract.sv", LANES, 14, 8, "C l0_ingress_lanes, circular lanes (QW 4, NI 2, NO 2): " + ORG_WHAT),
    ("ingress_org_D", "ingress_contract", "ingress_contract.sv", LANES, 14, 8, "D l0_ingress_lanes, shift-register lanes (QW 4, NI 2, NO 2): " + ORG_WHAT),
    ("ingress_org_E", "ingress_contract", "ingress_contract.sv", FRAMED, 12, 8, "E l0_ingress_framed, frames of NI / 2 slots (QW 4, NI 2, NO 2): " + ORG_WHAT),
    # structural invariants of the lane organisations' control state, stated inside the module (`ifdef FORMAL_LANES): no harness; meant for INDUCTION (k = 1)
    ("ingress_lanes_inv_C", "l0_ingress_lanes", None, LANES, 10, 1, "C control state, 16 slots in 4 lanes, 4 words in and out: " + INV_WHAT),
    ("ingress_lanes_inv_D", "l0_ingress_lanes", None, LANES, 10, 1, "D control state, 16 slots in 4 lanes, 4 words in and out: " + INV_WHAT),
    ("ingress_lanes_inv_D_native", "l0_ingress_lanes", None, LANES, 10, 1, "D control state, native minimal buffer (8 slots: a register and a skid entry per lane): " + INV_WHAT),
]
ORGP_INV = {"ingress_lanes_inv_C": dict(WB=1, QW=16, NI=4, NO=4, NL=4, STYLE=0), "ingress_lanes_inv_D": dict(WB=1, QW=16, NI=4, NO=4, NL=4, STYLE=1), "ingress_lanes_inv_D_native": dict(WB=1, QW=8, NI=4, NO=4, NL=4, STYLE=1)}
ORGP = {"ingress_buffer": dict(ORG=0), "ingress_org_B": dict(ORG=1, QW=8), "ingress_org_C": dict(ORG=2), "ingress_org_D": dict(ORG=3), "ingress_org_E": dict(ORG=4)}      # parameters of the harness per check
BUGS = [  # (check, old, new, what, in the harness instead of the RTL)
    ("dma_write_side", "wire done_now = act && (left == 0) && ((lv & ~w_grant) == {NWL{1'b0}});", "wire done_now = act && (left == 0);", "completion when the last word has entered a lane register, before it is committed", False),
    ("dma_write_side", "      else if (w_grant[i]) lv[i] <= 1'b0;", "      else if (w_grant[i] || s_count == 0) lv[i] <= 1'b0;", "a write lane withdraws its request without a grant", False),
    ("dma_write_side", "ld[i] <= s_data[kof[i]*WB*8 +: WB*8]; end", "ld[i] <= s_data[kof[i]*WB*8 +: WB*8]; end\n      else if (lv[i] && !w_grant[i]) ld[i] <= ~ld[i];", "the data of a waiting write lane changes", False),
    ("dma_write_side", "      if ({{(LW-CW){1'b0}}, s_take} > left) s_take = left[CW-1:0];", "", "the DMA takes words beyond the end of its descriptor", False),
    ("ingress_buffer", "  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;", "  wire [IW-1:0] lim = i_count;", "acceptance exceeding the physical interface width", False),
    ("ingress_buffer", "  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];", "  assign i_take = lim;", "a full buffer accepts (data loss under backpressure)", False),
    ("ingress_buffer", "    wp <= wrap({1'b0, wp} + i_take); rp <= wrap({1'b0, rp} + o_take);", "    wp <= wrap({1'b0, wp} + i_take); rp <= wrap({1'b0, rp} + o_take + (o_take != 0 && cnt == QW));", "a word is skipped when the buffer is read while full (reordering / loss)", False),
    ("ingress_buffer", "    assume (o_take[OW-1:0] <= o_count);", "", "environment rule removed: the reader takes more words than are presented (underflow)", True),
    # PE-1.2: seeded bugs of the candidate organisations
    ("ingress_org_C", "      wire [LW-1:0] lo = rl + go;", "      wire [LW-1:0] lo = rl + (go ^ 1);", "C: the output lanes are presented in the wrong order (reordering)", False),
    ("ingress_org_C", "          if (pop) ri[gl] <= (ri[gl] == DP - 1) ? {DW{1'b0}} : ri[gl] + 1'b1;", "          if (pop && gl != 1) ri[gl] <= (ri[gl] == DP - 1) ? {DW{1'b0}} : ri[gl] + 1'b1;", "C: one lane does not advance when read (duplication)", False),
    ("ingress_org_D", "          else if (pop && d + 1 < DP) mem[gl*DP + d] <= mem[gl*DP + d + 1];", "          else if (pop && d + 1 < DP && gl != 0) mem[gl*DP + d] <= mem[gl*DP + d + 1];", "D: a lane does not shift when its head is taken (duplication / loss)", False),
    ("ingress_org_D", "  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];", "  assign i_take = lim;", "D: a full buffer accepts (overflow)", False),
    ("ingress_org_B", "  wire pop0 = (r0 != 0) && (ot >= r0x);              // the head frame is emptied", "  wire pop0 = (r0 != 0) && (ot != 0);", "B: a frame is dropped when only part of it was taken (loss)", False),
    ("ingress_org_B", "  wire [CW:0] room = ff * G;", "  wire [CW:0] room = QW - cnt;", "B: room counted in words although a beat needs a whole frame (overflow of the frame store)", False),
    ("ingress_org_E", "      assign o_data[go*WB*8 +: WB*8] = in0 ? mem[rf*G + s0[GW-1:0]] : mem[rf1*G + s1[GW-1:0]];", "      assign o_data[go*WB*8 +: WB*8] = in0 ? mem[rf*G + s0[GW-1:0]] : mem[rf*G + s1[GW-1:0]];", "E: the words of the second presented frame are read from the head frame (duplicated data)", False),
    # (first seeded as `= mem[rf*G + s0]` for every output word: with the one-slot frames of the checked size that address wraps to the next frame, the same
    #  entry as the original - an equivalent mutant, which the bounded check rightly did not flag. Replaced by the mutation above; docs/22.)
    ("ingress_org_E", "    if (nfw == 2'd2) fc[wf1] <= i_take[GW-1:0] - G[GW-1:0];", "", "E: the count of the second frame of a beat is not recorded (loss / stuck words)", False),
    ("ingress_lanes_inv_C", "          if (pop) ri[gl] <= (ri[gl] == DP - 1) ? {DW{1'b0}} : ri[gl] + 1'b1;", "          if (pop && gl != 1) ri[gl] <= (ri[gl] == DP - 1) ? {DW{1'b0}} : ri[gl] + 1'b1;", "C invariants: one lane's read index does not advance", False),
    ("ingress_lanes_inv_C", "    if (NL > 1) begin wl <= wl + i_take[LW-1:0]; rl <= rl + o_take[LW-1:0]; end", "    if (NL > 1) begin wl <= wl + i_take[LW-1:0]; rl <= rl + o_count[LW-1:0]; end",      # (the line gained the one-lane guard in PE-1.3; the mutation is the same)
      "C invariants: the read lane advances by the presented count instead of the take", False),
    ("ingress_lanes_inv_D", "        else lc[gl] <= lc[gl] + (push ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);", "        else lc[gl] <= lc[gl] + (push ? 1'b1 : 1'b0) - ((pop && gl != 2) ? 1'b1 : 1'b0);", "D invariants: one lane's count is not decremented when its head is taken", False),
    ("ingress_lanes_inv_D_native", "  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];", "  assign i_take = lim;", "D invariants, native buffer: accepts without room", False),
]


def smt(top, files, tmp, tag, params=None, define="FORMAL"):
    out = os.path.join(tmp, f"{tag}.smt2")
    ch = "".join(f"chparam -set {k} {v} {top}; " for k, v in (params or {}).items())
    y = subprocess.run(["yosys", "-q", "-p", "; ".join(f"read_verilog -formal -sv -D {define} {f}" for f in files) + f"; {ch}prep -top {top}; async2sync; dffunmap; write_smt2 -wires {out}"], capture_output=True, text=True)
    return (out, None) if y.returncode == 0 else (None, (y.stdout + y.stderr)[-300:])


def check(name, top, harness, rtl, depth, k, budget=600):
    tmp = tempfile.mkdtemp()
    budget = BUDGET.get(name, budget)
    extra = [f for f in ING_ALL if os.path.basename(f) != os.path.basename(rtl)] if name.startswith("ingress") else []      # the selector needs every organisation; a mutated file replaces its original
    if name in ORGP_INV:
        s, err = smt(top, [rtl], tmp, name, ORGP_INV[name], define="FORMAL_LANES")
    else:
        s, err = smt(top, [harness, rtl] + extra + MON, tmp, name, ORGP.get(name))
    if err:
        return dict(bmc="YOSYS_ERROR", detail=err)
    out, t0 = {}, time.time()
    try:
        r = SOLVER.run(["yosys-smtbmc", "-s", "z3", "-t", str(depth)] + ([] if name in ORGP_INV else ["--presat"]) + [s], budget)
    except subprocess.TimeoutExpired:
        return dict(bmc="TIMEOUT", bmc_depth=depth, bmc_seconds=budget)
    out.update(bmc="PASS" if "Status: PASSED" in r.stdout else "FAIL" if "Status: FAILED" in r.stdout else "UNKNOWN", bmc_depth=depth, bmc_seconds=round(time.time() - t0, 1))
    m = re.search(r"Assert failed in .*", r.stdout)
    if m:
        out["detail"] = re.sub(r"/\S*/", "", m.group(0))[:150]
    if k and out["bmc"] == "PASS":
        t0 = time.time()
        try:
            r = SOLVER.run(["yosys-smtbmc", "-s", "z3", "-i", "-t", str(k), s], budget)
            # a failing induction step is not a counterexample from reset: it starts from an arbitrary state, and these harnesses carry no invariants that tie
            # the monitors' ghost state to the module's internal state (the RTL is unchanged and Yosys has no hierarchical references to state them)
            out.update(induction="PASS" if "Status: PASSED" in r.stdout else "NOT ESTABLISHED" if "Status: FAILED" in r.stdout else "UNKNOWN", induction_k=k, induction_seconds=round(time.time() - t0, 1))
        except subprocess.TimeoutExpired:
            out.update(induction="TIMEOUT", induction_k=k)
    return out


def main():
    quick = "--quick" in sys.argv
    H = lambda f: os.path.join(ROOT, "formal", "contracts", f)
    res, ok = dict(checks={}, seeded_bugs=[]), True
    # --set pe1_1 (default): the checks and seeded bugs of PE-1.1 -> results/pe1_1/formal;  --set pe1_2: the ingress organisations -> results/pe1_2/formal
    which = sys.argv[sys.argv.index("--set") + 1] if "--set" in sys.argv else "pe1_1"
    global CHECKS, BUGS
    if which == "pe1_2":
        CHECKS = [c for c in CHECKS if c[0].startswith("ingress")]
        BUGS = [b for b in BUGS if b[0].startswith("ingress")]
    else:
        CHECKS = [c for c in CHECKS if "_org_" not in c[0] and "_inv_" not in c[0]]
        BUGS = [b for b in BUGS if "_org_" not in b[0] and "_inv_" not in b[0]]
    if "--only" in sys.argv:      # development aid: a subset by name prefix (the result file is then partial)
        pre = sys.argv[sys.argv.index("--only") + 1]
        CHECKS = [c for c in CHECKS if c[0].startswith(pre)]; BUGS = [b for b in BUGS if b[0].startswith(pre)]
    for name, top, h, rtl, depth, k, what in CHECKS:
        r = check(name, top, H(h) if h else None, rtl, ((12 if which == "pe1_1" else min(depth, 8)) if quick else depth), k if not (quick and which == "pe1_2" and name not in ORGP_INV) else 0)
        r.update(what=what, module=os.path.relpath(rtl, ROOT), harness=f"formal/contracts/{h}" if h else "invariants inside the module (`ifdef FORMAL_LANES)")
        res["checks"][name] = r
        good = r["bmc"] == "PASS" and (name not in ORGP_INV or r.get("induction") == "PASS")      # the invariant checks exist for their inductive proof
        ok &= good
        print(f"{name:16s} bmc {r['bmc']} (depth {r.get('bmc_depth')}) induction {r.get('induction', '-')} (k {r.get('induction_k', '-')}) {r.get('detail', '')}" + ("" if good else "   <-- UNEXPECTED"), flush=True)
    C = {c[0]: c for c in CHECKS}
    for cname, old, new, what, in_harness in BUGS:
        name, top, h, rtl, depth, k, _ = C[cname]
        src = H(h) if in_harness else rtl
        text = open(src).read()
        assert text.count(old) == 1, old[:60]
        tmp = tempfile.mkdtemp(); m = os.path.join(tmp, os.path.basename(src)); open(m, "w").write(text.replace(old, new))
        r = check(name, top, (m if in_harness else H(h)) if h else None, rtl if in_harness else m, depth, 1 if name in ORGP_INV else 0)
        r.update(check=cname, what=what, mutated=("harness (environment)" if in_harness else os.path.relpath(rtl, ROOT)), detected=r["bmc"] == "FAIL" or (name in ORGP_INV and r.get("induction") == "NOT ESTABLISHED"))
        res["seeded_bugs"].append(r)
        ok &= r["detected"]
        print(f"  seeded: {what[:84]:84s} bmc {r['bmc']} {r.get('detail', '')[:60]}" + ("" if r["detected"] else "   <-- NOT DETECTED"), flush=True)
    res.update(tool=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), solver=subprocess.run(["z3", "--version"], capture_output=True, text=True).stdout.strip(),
               meaning="bmc PASS: no violation within the depth from reset. induction PASS: the assertions hold in every reachable state of the reduced-size module under the harness's assumptions. Neither is a statement about the memory subsystem or the PE.",
               all_as_expected=ok, quick=quick)
    res["set"] = which
    d = os.path.join(ROOT, "results", which, "formal")
    if "--out" in sys.argv:
        d = sys.argv[sys.argv.index("--out") + 1]
    os.makedirs(d, exist_ok=True)
    json.dump(res, open(os.path.join(d, "contracts.json"), "w"), indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
