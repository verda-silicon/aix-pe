#!/usr/bin/env python3
"""PE-2 Stage 3 synthesis runs (docs/227 section 6; acceptance A-10): STRUCTURAL ATTRIBUTION ONLY. Yosys generic synthesis of the existing engine and of ENG-R at 16 x 16, KMAX 128,
candidate engine parameters, W 48 and W 56: cell counts by type and the longest topological path. No library, no mapped timing, no threshold; nothing here supports a frequency,
area or closure statement. Budget 6 runs (4 planned); every started run is counted.

    python3 tools/pe2_s3_synth.py run name [...]"""
import json, os, re, subprocess, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__)]
import vinfra as V, cprov as CP, pe2_s3_plan as PL, pe2_s3_formal as F  # noqa: E402
SNAPR = F.SNAPR


def run(names):
    import pe2_exec; pe2_exec.closed(F.STAGE)                         # docs/230 section 2, docs/231: the Stage 3 budgets have expired; this runner starts nothing any more
    led = V.Ledger(F.STAGE, F.BUDGET, os.path.join(F.RES, "ledger.jsonl")); P = {p["name"]: p for p in PL.SYNTH}
    for n in names:
        p = P[n.split("__")[0]]                                     # <name>__r2: a counted rerun after a corrected script (the first y_mx_stream_w48 named the derived top wrongly)
        if n in [e["name"] for e in led.lines() if e["event"] == "planned" and e["kind"] == "synth"]:
            print(n, "already run once"); continue
        top = p["design"]; q = F.params("16x16k128", p["W"]); work = os.path.join(F.BUILD, "synth", n); os.makedirs(work, exist_ok=True)
        srcs = [(F.ENGR if top == "mx_stream_r" else SNAPR + "mx_stream.v"), SNAPR + "mx_cell.v", SNAPR + "win2f32.v"]; rb = os.path.join(work, "rb.json")
        m = V.manifest(F.STAGE, "synth__" + n, [os.path.join(ROOT, s) for s in srcs + ["tools/pe2_s3_synth.py"]], dict(p, params=q), f"python3 tools/pe2_s3_synth.py run {n}", out=os.path.join(F.RES, "manifests"))
        # the recorded generic flow of Stage 2 (tools/pe2_s2.py synth_one): parameters applied as DEFAULTS of a generated copy of the top module, then hierarchy, proc, flatten, synth, abc -g NAND, ltp, stat
        text = open(os.path.join(ROOT, srcs[0])).read()
        for a_, b_ in q.items():
            text, k_ = re.subn(r"(parameter\s+" + a_ + r"\s*=\s*)[^,)\n]+", lambda mm: mm.group(1) + str(b_), text); assert k_ == 1, (a_, k_)
        gen = os.path.join(work, os.path.basename(srcs[0])); open(gen, "w").write(text)
        ys = f"read_verilog -sv {gen} {srcs[1]} {srcs[2]}\nhierarchy -top {top}\nproc\nwrite_json {rb}\nflatten\nsynth -top {top}\nabc -g NAND\nopt_clean\ntee -o {work}/ltp.txt ltp -noff\ntee -o {work}/stat.txt stat\n"
        open(os.path.join(work, "run.ys"), "w").write(ys); t0 = time.time()
        r = subprocess.run(["yosys", "-q", "-s", os.path.join(work, "run.ys")], capture_output=True, text=True, cwd=ROOT)
        try:
            if r.returncode: raise V.InfraError((r.stdout + r.stderr)[-1200:])
            par = CP.parse_yosys_json(rb); os.remove(rb); recs = F.records(par, "16x16k128", mods=(top,)); h, lab = CP.combine(recs)
        except Exception as e:
            rid = led.plan("synth", m["key"], 1, dict(name=n, manifest=m["name"], config_label="NONE", config_hash="-")); led.result(rid, m["key"], "ERROR", 1, dict(name=n, error=f"{type(e).__name__}: {e}"[-1500:])); print(n, "ERROR", str(e)[-600:]); break
        st = open(f"{work}/stat.txt").read(); lt = open(f"{work}/ltp.txt").read()
        cells = {a: int(b) for b, a in re.findall(r"^\s+(\d+)\s+(\$_\w+_|\$\w+)\s*$", st, re.M)}; tot = re.search(r"^\s+(\d+) cells$", st, re.M); ltp = re.search(r"Longest topological path in \S+ \(length=(\d+)\)", lt)
        rid = led.plan("synth", m["key"], 1, dict(name=n, manifest=m["name"], config_label=lab, config_hash=h))
        out = dict(name=n, design=top, W=p["W"], cells_total=int(tot.group(1)) if tot else None, flip_flops=sum(v for k, v in cells.items() if "DFF" in k), cells_by_type=dict(sorted(cells.items(), key=lambda kv: -kv[1])[:14]),
                   longest_topological_path=int(ltp.group(1)) if ltp else None, seconds=round(time.time() - t0, 1), flow="yosys generic synth -flatten; stat; ltp -noff; no library, no timing")
        led.result(rid, m["key"], "REPORTED", 1, out); print(n, json.dumps(out)[:600], flush=True)


if __name__ == "__main__":
    run(sys.argv[2:])
