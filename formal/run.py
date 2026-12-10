#!/usr/bin/env python3
"""Formal checks of PE-0 (docs/08_verification_strategy.md): the two proofs of aix-arch, run unchanged, and compared with its records.

    python3 formal/run.py [--quick] [--sem-depth N] [--sem-budget S]     -> results/pe0/formal/formal.json

    formal/warb.py      write arbiter rtl/memory/l0_warb.v: BMC to depth 40 and k-induction, six configurations, two without the bank-always-writes assumption, five seeded bugs
    formal/sem_bmc.py   semaphore engine rtl/control/sem_engine.v: BMC under an input restriction, three configurations, two seeded bugs
--quick (CI): the arbiter in full, the semaphore engine to depth 6 (the seeded bugs are found at depth 6 or less).

The scripts are run through legacy/ (they address the RTL by its aix-arch paths) and write their own result files into
results/aix_arch/; those records are restored afterwards, so that the comparison is always with what aix-arch recorded.
"""
import json, os, shutil, subprocess, sys, tempfile, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REC = {"warb": "results/aix_arch/phase5_2_4e_1/forward_progress_formal.json", "sem": "results/aix_arch/p4_formal.json"}
PROPERTIES = [  # what is established how. Nothing here is a statement about the whole PE.
    dict(property="write arbiter: at most one client selected, and one that asks; somebody is selected whenever somebody asks", module="l0_warb", method="BMC depth 40 + k-induction", status="FORMALLY-VERIFIED", topic="arbitration safety, legal grants"),
    dict(property="write arbiter: an age grows by one per waited cycle, does not wrap, is cleared by a grant", module="l0_warb", method="BMC depth 40 + k-induction", status="FORMALLY-VERIFIED", topic="arbitration safety"),
    dict(property="write arbiter: with a wait bound WBND no client waits more than WBND + NWC - 1 cycles", module="l0_warb", method="BMC depth 40 + k-induction", status="FORMALLY-VERIFIED",
         assumptions="the bank writes in every cycle in which a client asks; a client that asks keeps asking; priority levels unconstrained", topic="bounded waiting",
         limit="a local bound of one bank's arbiter. Not a bound for a bank that is busy, not a liveness statement for the memory system or the PE"),
    dict(property="semaphore engine: dependency conservation, no premature issue, no underflow, one update per counter per cycle, post FIFO bound", module="sem_engine", method="BMC only (bounded; no induction)", status="FORMALLY-VERIFIED to the depth reached",
         assumptions="2 semaphores, 2 queues, Pre and Post counts <= 2, Post count nonzero", topic="FIFO overflow and underflow, legal grants", limit="bounded: holds for every input sequence up to the depth from reset, under the restriction"),
    dict(property="operand context ownership: no write into a context a tile still reads; accumulator row ownership", module="mx_stream / mx_feed", method="simulation assertions of both harnesses, every cycle of every run", status="RTL-SIMULATED", topic="operand context ownership, illegal writes to live contexts"),
    dict(property="result FIFO and writeback: row order, no row lost or duplicated, every committed row in L0 (final memory comparison)", module="drain_fwd / l0_wback", method="simulation assertions and end-of-run checks", status="RTL-SIMULATED", topic="FIFO overflow and underflow, result visibility"),
    dict(property="no L0 word read and written in the same cycle; no grant without a request; every DMA / vector word written once with the right data", module="l0_banked and clients", method="simulation assertions", status="RTL-SIMULATED", topic="arbitration safety, legal grants"),
    dict(property="ready / valid stability of the subsystem's interfaces", module="all", method="none", status="NOT VERIFIED", topic="ready/valid stability", limit="no property written yet; the harness holds its own valid signals by construction"),
    dict(property="read arbitration of l0_banked (alternating / bounded priority): fairness and bound", module="l0_banked", method="none (simulation only: the bound is observed in the regression)", status="NOT VERIFIED formally", topic="bounded waiting"),
    dict(property="deadlock freedom or liveness of the subsystem or of a PE", module="-", method="none", status="NOT VERIFIED", topic="system liveness",
         limit="not claimed. Evidence of forward progress is per run: every workload of the suites completes (RTL-SIMULATED)"),
]


def run_script(script, args, record):
    rec = os.path.join(ROOT, record)
    keep = open(rec, "rb").read()
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join("legacy", "formal", script)] + args, cwd=ROOT, capture_output=True, text=True)
    new = json.load(open(rec))
    open(rec, "wb").write(keep)
    return r, new, json.loads(keep), round(time.time() - t0, 1)


def main():
    a = sys.argv[1:]
    quick = "--quick" in a
    depth = a[a.index("--sem-depth") + 1] if "--sem-depth" in a else ("6" if quick else "12")
    budget = a[a.index("--sem-budget") + 1] if "--sem-budget" in a else ("240" if quick else "900")
    out = dict(evidence="FORMALLY-VERIFIED where stated; see properties", tools={}, checks={}, properties=PROPERTIES)
    r, new, old, sec = run_script("warb.py", [], REC["warb"])
    vk = ("bmc", "bmc_depth", "induction", "induction_k")
    rows = [dict(tag=n["tag"], parameters=n["parameters"], bank_always_writes=n.get("bank_always_writes"), **{k: n.get(k) for k in vk}, seconds=n.get("bmc_seconds", 0) + n.get("induction_seconds", 0),
                 aix_arch={k: o.get(k) for k in vk}, same_verdict_as_aix_arch=all(n.get(k) == o.get(k) for k in vk)) for n, o in zip(new["results"], old["results"])]
    out["tools"] = dict(yosys=new["tool"], solver=new["solver"])
    out["checks"]["write_arbiter"] = dict(script="formal/warb.py (unchanged from aix-arch)", module="rtl/memory/l0_warb.v", exit_code=r.returncode, seconds=sec, assumptions=new["assumptions"], properties=new["properties"], meaning=new["meaning"],
                                         all_as_expected=new["all_as_expected"], record=REC["warb"], same_verdicts_as_aix_arch=all(x["same_verdict_as_aix_arch"] for x in rows) and len(new["results"]) == len(old["results"]), results=rows)
    print(r.stdout.strip())
    r2, new2, old2, sec2 = run_script("run.py", [depth, budget], REC["sem"])
    rows2 = [dict(tag=n["tag"], status=n["status"], depth=n["depth"], seconds=n["seconds"], detail=n.get("detail", ""), aix_arch=dict(status=o["status"], depth=o["depth"]),
                  same_verdict_as_aix_arch=n["status"] == o["status"], depth_at_least_aix_arch=n["depth"] >= o["depth"]) for n, o in zip(new2["results"], old2["results"])]
    out["checks"]["semaphore_engine"] = dict(script="formal/sem_bmc.py (unchanged from aix-arch formal/run.py)", module="rtl/control/sem_engine.v", exit_code=r2.returncode, seconds=sec2, parameters=new2["params"], input_restriction=new2["input_restriction"],
                                            depth_requested=int(depth), budget_s=int(budget), kind="bounded model checking only", record=REC["sem"], aix_arch_depth=old2["depth"],
                                            same_verdicts_as_aix_arch=all(x["same_verdict_as_aix_arch"] for x in rows2), results=rows2)
    print(r2.stdout.strip())
    ok = r.returncode == 0 and r2.returncode == 0 and out["checks"]["write_arbiter"]["same_verdicts_as_aix_arch"] and out["checks"]["semaphore_engine"]["same_verdicts_as_aix_arch"]
    out["all_as_expected"] = ok
    d = a[a.index("--out") + 1] if "--out" in a else os.path.join(ROOT, "results", "pe0", "formal")
    os.makedirs(d, exist_ok=True)
    json.dump(out, open(os.path.join(d, "formal_quick.json" if quick else "formal.json"), "w"), indent=1)
    print("formal:", "all as expected, verdicts equal to the aix-arch records" if ok else "UNEXPECTED RESULT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
