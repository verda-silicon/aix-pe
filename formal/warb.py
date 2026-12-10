#!/usr/bin/env python3
"""Phase 5.2.4e.1 (docs/59): the write arbiter rtl/l0/l0_warb.v with Yosys + yosys-smtbmc + z3.

    python3 formal/warb.py      -> results/phase5_2_4e_1/forward_progress_formal.json, formal/warb_bmc.log

Properties (in the module under FORMAL), with the assumptions that the bank writes in every cycle in which somebody asks
and that a client that asks keeps asking until it is granted:
  - at most one client is selected, and only one that asks; somebody is selected whenever somebody asks;
  - an age grows by one per waited cycle and does not wrap; a grant (or not asking) clears it;
  - with a wait bound WBND, no age exceeds WBND + NWC - 1: no client waits longer than that, whatever the priority
    levels are in any cycle and however the other clients ask.
Each configuration is checked two ways: bounded model checking from reset to a depth, and k-induction (which, when it
passes, proves the properties for every reachable state, not only up to the depth). Seeded bugs show the properties can fail.
"""
import json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "rtl", "l0", "l0_warb.v")
CONFIGS = [dict(NWC=3, PW=2, WBND=4, AGW=4), dict(NWC=4, PW=2, WBND=8, AGW=5), dict(NWC=4, PW=2, WBND=16, AGW=8), dict(NWC=3, PW=2, WBND=0, AGW=4), dict(NWC=2, PW=2, WBND=1, AGW=3), dict(NWC=4, PW=2, WBND=1, AGW=4)]
BUGS = [  # (old, new, what, configuration)
    ("      if (!req[i] || (fire && sel[i])) age[i] <= {AGW{1'b0}};", "      if (!req[i]) age[i] <= {AGW{1'b0}};", "the age of a client is not cleared by its grant (age counter never reset)", 0),
    ("      else if (age[i] != {AGW{1'b1}}) age[i] <= age[i] + 1'b1;", "      else age[i] <= age[i] + 1'b1;", "the age counter wraps instead of saturating (overflow); checked without the assumption that the bank always writes", (4, True)),
    ("        if (!bp || age[c] > ba) begin bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; bp = 1'b1; end", "        if (!bp) begin bx = c; bl = {1'b0, pri[c*PW +: PW]}; ba = age[c]; bp = 1'b1; end",
     "among the clients that have waited the bound the first one found wins, not the oldest", 5),
    ("      else if ((WBND != 0) && (age[c] >= WBND)) begin", "      else if (1'b0) begin", "a client that has waited the bound is not promoted (starvation by a higher level)", 0),
    ("    if (found) sel[bx] = 1'b1;", "    if (found) sel[bx] = 1'b1;\n    if (req[0]) sel[0] = 1'b1;", "client 0 is selected whenever it asks, beside the winner", 0),
]


def check(text, par, tag, depth=40, induction=True, budget=600, free=False):
    for k, v in par.items():
        text = re.sub(rf"(parameter\s+{k}\s*=\s*)[^,)\s]+", rf"\g<1>{v}", text)
    tmp = tempfile.mkdtemp()
    src, smt = os.path.join(tmp, "l0_warb.v"), os.path.join(tmp, "warb.smt2")
    open(src, "w").write(text)
    y = subprocess.run(["yosys", "-q", "-p", f"read_verilog -formal -sv -D FORMAL {'-D FORMAL_FREE ' if free else ''}{src}; prep -top l0_warb; async2sync; dffunmap; write_smt2 -wires {smt}"], capture_output=True, text=True)
    if y.returncode:
        return dict(tag=tag, parameters=par, bmc="YOSYS_ERROR", detail=(y.stdout + y.stderr)[-300:])
    out = dict(tag=tag, parameters=par, bank_always_writes=not free)
    t0 = time.time()
    r = subprocess.run(["yosys-smtbmc", "-s", "z3", "-t", str(depth), "--presat", smt], capture_output=True, text=True, timeout=budget)
    out.update(bmc="PASS" if "Status: PASSED" in r.stdout else "FAIL" if "Status: FAILED" in r.stdout else "UNKNOWN", bmc_depth=depth, bmc_seconds=round(time.time() - t0, 1))
    m = re.search(r"Assert failed in .*", r.stdout)
    if m:
        out["detail"] = re.sub(r"/\S*/", "", m.group(0))[:160]
    log = r.stdout[-500:]
    if induction and out["bmc"] == "PASS":
        k = par["WBND"] + par["NWC"] + 2
        t0 = time.time()
        r = subprocess.run(["yosys-smtbmc", "-s", "z3", "-i", "-t", str(k), smt], capture_output=True, text=True, timeout=budget)
        out.update(induction="PASS" if "Status: PASSED" in r.stdout else "FAIL" if "Status: FAILED" in r.stdout else "UNKNOWN", induction_k=k, induction_seconds=round(time.time() - t0, 1))
        log += "\n-- induction\n" + r.stdout[-500:]
    out["log"] = log
    return out


def main():
    text = open(SRC).read()
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    z3 = subprocess.run(["z3", "--version"], capture_output=True, text=True).stdout.strip()
    res = [check(text, c, f"l0_warb NWC={c['NWC']} WBND={c['WBND']} AGW={c['AGW']}") for c in CONFIGS]
    res += [check(text, c, f"l0_warb NWC={c['NWC']} WBND={c['WBND']} AGW={c['AGW']}, the bank may not write (no bound claimed)", free=True) for c in (CONFIGS[0], CONFIGS[4])]
    for old, new, what, ci in BUGS:
        assert text.count(old) == 1, old[:60]
        ci, fr = ci if isinstance(ci, tuple) else (ci, False)
        res.append(check(text.replace(old, new), CONFIGS[ci], f"seeded bug: {what} (must FAIL)", induction=False, free=fr))
    ok = True
    for r in res:
        good = (r["bmc"] == "FAIL") if "must FAIL" in r["tag"] else (r["bmc"] == "PASS" and r.get("induction") == "PASS")
        ok &= good
        print(f"{r['tag'][:92]:92s} bmc {r['bmc']} (depth {r.get('bmc_depth')}) induction {r.get('induction', '-')} (k {r.get('induction_k', '-')}) {r.get('detail', '')[:70]}" + ("" if good else "   <-- UNEXPECTED"))
    out = os.path.join(ROOT, "results", "phase5_2_4e_1")
    os.makedirs(out, exist_ok=True)
    json.dump(dict(tool=ver, solver=z3, module="rtl/l0/l0_warb.v", assumptions=["the bank writes in every cycle in which a client asks (a 1R1W bank that accepts every cycle)", "a client that asks keeps asking until it is granted",
                                                                                "priority levels are unconstrained and may change every cycle"],
                   properties=["at most one client selected, and one that asks", "somebody is selected whenever somebody asks", "an age grows by one per waited cycle, does not wrap, and is cleared by a grant",
                               "with a wait bound WBND no age exceeds WBND + NWC - 1"],
                   meaning="bmc PASS: no violation within the depth from reset. induction PASS: the properties hold in every reachable state (a proof for this module under the assumptions, not for the memory system)",
                   all_as_expected=ok, results=[{k: v for k, v in r.items() if k != "log"} for r in res]), open(os.path.join(out, "forward_progress_formal.json"), "w"), indent=1)
    open(os.path.join(ROOT, "formal", "warb_bmc.log"), "w").write("\n\n".join(f"== {r['tag']}\n{r.get('log', r.get('detail', ''))}" for r in res))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
