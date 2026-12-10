#!/usr/bin/env python3
"""Bounded model checking of the FORMAL properties in rtl/sem/sem_engine.v with Yosys + yosys-smtbmc + z3.
    python3 formal/run.py [max depth] [seconds per run]     -> formal/sem_bmc.log, results/p4_formal.json
Each run deepens the bound in steps of 2 until the budget is used; the reported depth is the deepest bound that finished.
Small configuration (parameters rewritten in a temporary copy): N = 2 semaphores of 8 bits (W >= 8 is required: Pre counts are 8-bit), 2 queues, 2 update ports,
post FIFO 2, 1 post input; Pre and Post counts restricted to <= 2 (z3 does not get deep enough otherwise). Properties: dependency conservation counted at the interface (accepted posts = counters + queued posts + tokens taken
by issued instructions), no premature issue, no underflow, one update per counter per cycle, FIFO bound. Also runs each property against a seeded bug to show it is not vacuous."""
import json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RESTRICTION = "Pre and Post counts <= 2, Post count nonzero"
PARAMS = dict(N=2, IDW=1, W=8, Q=2, U=2, P=2, PW=2, PI=1, COMBINE=1, BANKED=0)
BUGS = [("if (claimed[pre_id[(q*3+k)*IDW +: IDW]]) ok = 1'b0;", "", "duplicate consumption"),
        ("|| claimed[f_id[e]] || tk[f_id[e]]) stop = 1'b1;", ") stop = 1'b1;", "post / decrement collision")]


def bmc(text: str, depth: int, tag: str, params=PARAMS, budget: int = 900):
    # Input-space restriction for tractability (stated in the report): every Pre and Post count is at most 2, and the ghost
    # accounting registers are 12 bits (they cannot wrap within the bound). Without it z3 does not get past depth 6,
    # which is too shallow to reach either seeded bug.
    text = text.replace("reg [23:0] g_post, g_dec;", "reg [11:0] g_post, g_dec;").replace("reg [23:0] sum_s, sum_f, d_now, p_now;", "reg [11:0] sum_s, sum_f, d_now, p_now;")
    restrict = "assume (!cp_we);\n    for (fb = 0; fb < Q*3; fb = fb + 1) assume (pre_cnt[fb*8 +: 8] <= 8'd2);\n    for (fb = 0; fb < PI; fb = fb + 1) assume (post_cnt[fb*8 +: 8] <= 8'd2 && post_cnt[fb*8 +: 8] != 8'd0);"
    assert "assume (!cp_we);" in text and "reg [11:0] g_post" in text
    text = text.replace("assume (!cp_we);", restrict, 1)
    for k, v in params.items():
        text = re.sub(rf"(parameter\s+{k}\s*=\s*)[^,)\s]+", rf"\g<1>{v}", text)
    tmp = tempfile.mkdtemp()
    src, smt = os.path.join(tmp, "sem_engine.v"), os.path.join(tmp, "sem.smt2")
    open(src, "w").write(text)
    y = subprocess.run(["yosys", "-q", "-p", f"read_verilog -formal -sv -D FORMAL {src}; prep -top sem_engine; async2sync; dffunmap; write_smt2 -wires {smt}"],
                       capture_output=True, text=True)
    if y.returncode:
        return dict(tag=tag, status="YOSYS_ERROR", detail=(y.stdout + y.stderr)[-400:])
    # deepen step by step under a wall-clock budget: report the deepest bound actually proved, never an unfinished one
    proved, status, detail, log, t0 = 0, "UNKNOWN", "", "", time.time()
    for d in range(2, depth + 1, 2):
        left = budget - (time.time() - t0)
        if left <= 0:
            break
        try:
            r = subprocess.run(["yosys-smtbmc", "-s", "z3", "-t", str(d), "--presat", smt], capture_output=True, text=True, timeout=left)
        except subprocess.TimeoutExpired:
            detail = f"depth {d} not finished within the {budget} s budget"
            break
        log = r.stdout
        if "Status: FAILED" in log:
            m = re.search(r"Assert failed in .*", log)
            status, proved, detail = "FAIL", d, (re.sub(r"/\S*/", "", m.group(0))[:160] if m else "")       # no temporary paths in the result file
            break
        if "Status: PASSED" in log:
            status, proved = "PASS", d
        else:
            detail = "solver gave no verdict"; break
    return dict(tag=tag, status=status, depth=proved, seconds=round(time.time() - t0), detail=detail, log=log[-600:])


def main():
    depth = int(sys.argv[1]) if len(sys.argv) > 1 else 14
    text = open(os.path.join(ROOT, "rtl", "sem", "sem_engine.v")).read()
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    z3 = subprocess.run(["z3", "--version"], capture_output=True, text=True).stdout.strip()
    budget = int(sys.argv[2]) if len(sys.argv) > 2 else 900
    res = [] if "--bugs-only" in sys.argv else [bmc(text, depth, "sem_engine (design)", budget=budget)]
    if "--bugs-only" not in sys.argv:
        res.append(bmc(text, depth, "sem_engine banked", dict(PARAMS, BANKED=1), budget=budget))
        res.append(bmc(text, depth, "sem_engine no combining", dict(PARAMS, COMBINE=0), budget=budget))
    for old, new, what in BUGS:
        assert old in text
        res.append(bmc(text.replace(old, new), depth, f"seeded bug: {what} (must FAIL)", budget=budget))
    for r in res:
        print(f"{r['tag']:55s} {r['status']} (depth {r.get('depth')}) {r.get('detail', '')[:80]}")
    json.dump(dict(tool=ver, solver=z3, params=PARAMS, input_restriction=RESTRICTION, depth=depth, budget_s=budget, results=[{k: v for k, v in r.items() if k != "log"} for r in res]),
              open(os.path.join(ROOT, "results", "p4_formal.json"), "w"), indent=2)
    open(os.path.join(ROOT, "formal", "sem_bmc.log"), "w").write("\n\n".join(f"== {r['tag']}\n{r.get('log', r.get('detail', ''))}" for r in res))
    ok = all((r["status"] == "FAIL") if "must FAIL" in r["tag"] else (r["status"] == "PASS" and r["depth"] >= 4) for r in res)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
