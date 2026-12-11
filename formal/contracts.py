#!/usr/bin/env python3
"""Formal checks of the memory interface contract (docs/18_protocol_verification.md): Yosys + yosys-smtbmc + z3.

    python3 formal/contracts.py [--quick]     -> results/pe1_1/formal/contracts.json

Each check is a harness of formal/contracts/ around an UNCHANGED RTL module and the contract monitors of rtl/interfaces/. Two ways per check:
bounded model checking from reset to a depth, and k-induction (which, when it passes, holds in every reachable state). Reduced sizes.
Seeded bugs: the same harness on a mutated copy of the RTL (or with a rule of the environment removed) must FAIL, which shows that the
assertions can fail. Nothing is weakened to make a proof pass: a check that does not pass is reported as it is.
"""
import json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MON = [os.path.join(ROOT, "rtl", "interfaces", f) for f in ("rv_monitor.sv", "ct_monitor.sv", "completion_monitor.sv")]
DMA, ING = os.path.join(ROOT, "rtl", "dma", "l0_dma.v"), os.path.join(ROOT, "rtl", "dma", "l0_ingress.v")
CHECKS = [  # (name, top, harness, RTL file, BMC depth, induction k, what)
    ("dma_write_side", "dma_contract", "dma_contract.sv", DMA, 14, 8, "l0_dma: write lanes hold word, address and data until granted (RV2, RV3); the source stream is never over-taken (CT1, CT2); completion exactly with the last commit, in order (CP1 to CP4)"),
    ("ingress_buffer", "ingress_contract", "ingress_contract.sv", ING, 14, 8, "l0_ingress: never accepts more than offered, than the physical width or than its room (CT1 to CT3); no overflow or underflow; conservation; order, no loss, no duplication of a watched word"),
]
BUGS = [  # (check, old, new, what, in the harness instead of the RTL)
    ("dma_write_side", "wire done_now = act && (left == 0) && ((lv & ~w_grant) == {NWL{1'b0}});", "wire done_now = act && (left == 0);", "completion when the last word has entered a lane register, before it is committed", False),
    ("dma_write_side", "      else if (w_grant[i]) lv[i] <= 1'b0;", "      else if (w_grant[i] || s_count == 0) lv[i] <= 1'b0;", "a write lane withdraws its request without a grant", False),
    ("dma_write_side", "ld[i] <= s_data[kof[i]*WB*8 +: WB*8]; end", "ld[i] <= s_data[kof[i]*WB*8 +: WB*8]; end\n      else if (lv[i] && !w_grant[i]) ld[i] <= ~ld[i];", "the data of a waiting write lane changes", False),
    ("dma_write_side", "      if ({{(LW-CW){1'b0}}, s_take} > left) s_take = left[CW-1:0];", "", "the DMA takes words beyond the end of its descriptor", False),
    ("ingress_buffer", "  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;", "  wire [IW-1:0] lim = i_count;", "acceptance exceeding the physical interface width", False),
    ("ingress_buffer", "  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];", "  assign i_take = lim;", "a full buffer accepts (data loss under backpressure)", False),
    ("ingress_buffer", "    wp <= wrap({1'b0, wp} + i_take); rp <= wrap({1'b0, rp} + o_take);", "    wp <= wrap({1'b0, wp} + i_take); rp <= wrap({1'b0, rp} + o_take + (o_take != 0 && cnt == QW));", "a word is skipped when the buffer is read while full (reordering / loss)", False),
    ("ingress_buffer", "    assume (o_take[OW-1:0] <= o_count);", "", "environment rule removed: the reader takes more words than are presented (underflow)", True),
]


def smt(top, files, tmp, tag):
    out = os.path.join(tmp, f"{tag}.smt2")
    y = subprocess.run(["yosys", "-q", "-p", "; ".join(f"read_verilog -formal -sv -D FORMAL {f}" for f in files) + f"; prep -top {top}; async2sync; dffunmap; write_smt2 -wires {out}"], capture_output=True, text=True)
    return (out, None) if y.returncode == 0 else (None, (y.stdout + y.stderr)[-300:])


def check(name, top, harness, rtl, depth, k, budget=600):
    tmp = tempfile.mkdtemp()
    s, err = smt(top, [harness, rtl] + MON, tmp, name)
    if err:
        return dict(bmc="YOSYS_ERROR", detail=err)
    out, t0 = {}, time.time()
    try:
        r = subprocess.run(["yosys-smtbmc", "-s", "z3", "-t", str(depth), "--presat", s], capture_output=True, text=True, timeout=budget)
    except subprocess.TimeoutExpired:
        subprocess.run("pkill z3", shell=True)
        return dict(bmc="TIMEOUT", bmc_depth=depth, bmc_seconds=budget)
    out.update(bmc="PASS" if "Status: PASSED" in r.stdout else "FAIL" if "Status: FAILED" in r.stdout else "UNKNOWN", bmc_depth=depth, bmc_seconds=round(time.time() - t0, 1))
    m = re.search(r"Assert failed in .*", r.stdout)
    if m:
        out["detail"] = re.sub(r"/\S*/", "", m.group(0))[:150]
    if k and out["bmc"] == "PASS":
        t0 = time.time()
        try:
            r = subprocess.run(["yosys-smtbmc", "-s", "z3", "-i", "-t", str(k), s], capture_output=True, text=True, timeout=budget)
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
    for name, top, h, rtl, depth, k, what in CHECKS:
        r = check(name, top, H(h), rtl, 12 if quick else depth, k)
        r.update(what=what, module=os.path.relpath(rtl, ROOT), harness=f"formal/contracts/{h}")
        res["checks"][name] = r
        good = r["bmc"] == "PASS"
        ok &= good
        print(f"{name:16s} bmc {r['bmc']} (depth {r.get('bmc_depth')}) induction {r.get('induction', '-')} (k {r.get('induction_k', '-')}) {r.get('detail', '')}" + ("" if good else "   <-- UNEXPECTED"), flush=True)
    C = {c[0]: c for c in CHECKS}
    for cname, old, new, what, in_harness in BUGS:
        name, top, h, rtl, depth, k, _ = C[cname]
        src = H(h) if in_harness else rtl
        text = open(src).read()
        assert text.count(old) == 1, old[:60]
        tmp = tempfile.mkdtemp(); m = os.path.join(tmp, os.path.basename(src)); open(m, "w").write(text.replace(old, new))
        r = check(name, top, m if in_harness else H(h), rtl if in_harness else m, depth, 0)
        r.update(check=cname, what=what, mutated=("harness (environment)" if in_harness else os.path.relpath(rtl, ROOT)), detected=r["bmc"] == "FAIL")
        res["seeded_bugs"].append(r)
        ok &= r["detected"]
        print(f"  seeded: {what[:84]:84s} bmc {r['bmc']} {r.get('detail', '')[:60]}" + ("" if r["detected"] else "   <-- NOT DETECTED"), flush=True)
    res.update(tool=subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(), solver=subprocess.run(["z3", "--version"], capture_output=True, text=True).stdout.strip(),
               meaning="bmc PASS: no violation within the depth from reset. induction PASS: the assertions hold in every reachable state of the reduced-size module under the harness's assumptions. Neither is a statement about the memory subsystem or the PE.",
               all_as_expected=ok, quick=quick)
    d = os.path.join(ROOT, "results", "pe1_1", "formal")
    if "--out" in sys.argv:
        d = sys.argv[sys.argv.index("--out") + 1]
    os.makedirs(d, exist_ok=True)
    json.dump(res, open(os.path.join(d, "contracts.json"), "w"), indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
