#!/usr/bin/env python3
"""Hierarchical Yosys synthesis framework (docs/09_synthesis_methodology.md).

    python3 synth/run.py <job> ...            jobs of synth/modules.yaml
    python3 synth/run.py --group smoke        smoke | reproduce | modules | subsystem
    python3 synth/run.py --liberty LIB <job>  map to a Liberty library instead of generic gates (technology flow; none is in this repository)
        -> results/pe0/synthesis/synth.json, synthesis_summary.csv

Generic flow (the method of aix-arch rtl_est/synth.py, here synth/aix_arch_synth.py, which this script calls so that the counts are comparable):
    read_verilog -sv <sources>; hierarchy -top <top>; proc; flatten; synth -top <top>; abc -g NAND; opt_clean; ltp -noff; stat
Gate equivalents: ge_high = NAND2 x 1 + inverter x 0.67 + other cells by weight + flip-flop x 5.5; ge_low = combinational / 1.6 + flip-flop x 4.5.

Evidence class of every number: SYNTHESIZED to generic gates. It is NOT an area, a power or a timing of any technology: no cell library,
no SRAM macro, no wires, no clock tree, no timing closure. `depth_nand2` is a count of NAND2 levels on the longest topological path.
Storage is kept apart: flip-flops that stand for SRAM (behind the l0_bank boundary) or for register files are reported in bits.
"""
import csv, json, os, re, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import aix_arch_synth as S  # noqa: E402
import yaml  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe0", "synthesis")
JOBS = yaml.safe_load(open(os.path.join(ROOT, "synth", "modules.yaml")))["jobs"]


def sources(job):
    if "files" in job:
        return [l.strip() for l in open(os.path.join(ROOT, job["files"])) if l.startswith("rtl/")]
    return job["sources"]


def apply_params(text, params):
    """Replace the default of each named parameter by its value: the WHOLE default expression, up to the comma or parenthesis that ends the
    declaration. (The rewriting of aix-arch, synth/aix_arch_synth.py run(), replaces only the first token of the default: with a default such as
    `(BW < KMAX) ? BW : KMAX` it leaves `16 < KMAX) ? BW : KMAX`, a syntax error - the mx_feed failure of PE-0 - and with `A + 1` it would
    silently leave `16 + 1`.) Raises if a parameter is not declared in any module header of the text it is asked to apply to."""
    done = set()
    for k, v in params.items():
        out, pos = [], 0
        for m in re.finditer(rf"\bparameter\s+(?:int\s+|integer\s+)?(?:\[[^\]]*\]\s*)?{k}\s*=\s*", text):
            i, depth = m.end(), 0
            while i < len(text):
                c = text[i]
                if c in "([{":
                    depth += 1
                elif c in ")]}":
                    if depth == 0:
                        break
                    depth -= 1
                elif c in ",;" and depth == 0:
                    break
                elif text.startswith("//", i) and depth == 0:
                    break
                i += 1
            out.append(text[pos:m.end()] + str(v)); pos = i
            done.add(k)
        text = "".join(out) + text[pos:]
    return text, done


def _prepared(job, tmp):
    """the sources with the job's parameter values as defaults (hierarchy -chparam asserts on generate hierarchies in Yosys 0.71)"""
    paths, applied = [], set()
    for s in sources(job):
        text = open(os.path.join(ROOT, s)).read()
        if not (job.get("params_in_top_only") and paths):
            text, done = apply_params(text, job.get("params", {}))
            applied |= done
        p = os.path.join(tmp, os.path.basename(s)); open(p, "w").write(text); paths.append(p)
    missing = set(job.get("params", {})) - applied
    assert not missing, f"parameters {sorted(missing)} are declared in no source of the job"
    return paths


def interface(job):
    """port bits of the top, by direction, and what Yosys infers as memories before mapping"""
    import tempfile
    tmp = tempfile.mkdtemp()
    reads = "\n".join(f"read_verilog -sv {q}" for q in _prepared(job, tmp))
    js = os.path.join(tmp, "top.json")
    r = subprocess.run(["yosys", "-q", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nopt\nmemory -nomap\nopt_clean\ntee -o {tmp}/stat.txt stat\nwrite_json {js}"], capture_output=True, text=True)
    if r.returncode:
        return dict(interface_error=(r.stderr or r.stdout).strip().splitlines()[-1][:200])
    m = json.load(open(js))["modules"][job["top"]]
    bits = {"input": 0, "output": 0}
    for p in m["ports"].values():
        bits[p["direction"]] = bits.get(p["direction"], 0) + len(p["bits"])
    mems = [c for c in m["cells"].values() if c["type"].startswith("$mem")]
    mbits = sum(int(c["parameters"]["SIZE"], 2) * int(c["parameters"]["WIDTH"], 2) for c in mems)
    return dict(input_bits=bits["input"], output_bits=bits["output"], ports=len(m["ports"]), inferred_memories=len(mems), inferred_memory_bits=mbits)


def liberty_run(job, lib):
    """technology flow: the same front end, cells of a Liberty library. Meant for a later phase; exercised here only with the three-cell test library."""
    import tempfile
    tmp = tempfile.mkdtemp()
    reads = "\n".join(f"read_verilog -sv {q}" for q in _prepared(job, tmp))
    t0 = time.time()
    r = subprocess.run(["yosys", "-p", f"{reads}\nhierarchy -top {job['top']}\nproc\nflatten\nsynth -top {job['top']}\ndfflibmap -liberty {lib}\nabc -liberty {lib}\nopt_clean\nstat -liberty {lib}\n"], capture_output=True, text=True)
    if r.returncode:
        return dict(error=[l for l in (r.stdout + r.stderr).splitlines() if "ERROR" in l][-1:])
    tail = r.stdout[r.stdout.rfind("Printing statistics"):]
    cells = {m.group(2): int(m.group(1)) for m in re.finditer(r"^\s+(\d+)\s+(?:[\d.e+]+\s+)?([A-Za-z_]\w*)\s*$", tail, re.M) if not m.group(2).startswith(("cells", "wires", "wire", "public", "memories", "memory", "processes"))}
    area = re.search(r"Chip area for (?:top )?module.*?:\s*([\d.]+)", tail)
    return dict(library=os.path.relpath(lib, ROOT), cells=cells, library_area=float(area.group(1)) if area else None, runtime_s=round(time.time() - t0, 1))


def run(name, liberty=None, timeout=7200, legacy_rewrite=False):
    job = JOBS[name]
    if liberty:
        return dict(job=name, top=job["top"], what=job["what"], flow="liberty", **liberty_run(job, liberty))
    t0 = time.time()
    import tempfile
    if legacy_rewrite:      # the parameter rewriting of aix-arch, kept to reproduce what PE-0 ran
        r = S.run(name, job["top"], [os.path.join(ROOT, s) for s in sources(job)], job.get("params", {}), timeout=timeout)
    else:                   # parameters applied here (whole default expressions); the flow itself is still run() of aix-arch, with nothing left for it to rewrite
        r = S.run(name, job["top"], _prepared(job, tempfile.mkdtemp()), {}, timeout=timeout)
    r = dict(job=name, top=job["top"], what=job["what"], params=job.get("params", {}), evidence="SYNTHESIZED (generic gates: no cell library, no SRAM macro, no wires, no timing)", **r)
    r["runtime_s"] = round(time.time() - t0, 1)
    if "ff" in r:
        st = job.get("storage", {})
        stor = sum(st.values())
        r.update(storage_bits=dict(sram=st.get("sram", 0), register_file=st.get("regfile", 0)), ff_logic=r["ff"] - stor, ge_high_logic=round(r["ge_high"] - 5.5 * stor), ge_low_logic=round(r["ge_low"] - 4.5 * stor))
        r.update(interface(job))
    ref = job.get("reference")
    if ref:
        try:
            o = json.load(open(os.path.join(ROOT, "results", "aix_arch", ref[0])))[ref[1]][ref[2]]
            keys = [k for k in ("nand2", "inv", "ff", "other", "depth_nand2", "ge_high", "ge_low") if k in o]
            rec_tool = json.load(open(os.path.join(ROOT, "results", "aix_arch", ref[0]))).get("tool")
            r["aix_arch"] = dict(record=f"results/aix_arch/{ref[0]} {ref[1]}.{ref[2]}", **{k: o[k] for k in keys}, identical=all(o[k] == r.get(k) for k in keys), record_tool=rec_tool,
                                 differences={k: dict(aix_arch=o[k], here=r.get(k)) for k in keys if o[k] != r.get(k)})
        except (KeyError, OSError) as e:
            r["aix_arch"] = dict(record=f"results/aix_arch/{ref[0]} {ref[1]}.{ref[2]}", error=f"record not found: {e}")
    return r


def main():
    a = sys.argv[1:]
    lib = a[a.index("--liberty") + 1] if "--liberty" in a else None
    names = [n for n, j in JOBS.items() if a[a.index("--group") + 1] in j["group"]] if "--group" in a else list(JOBS) if "--all" in a else [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--liberty", "--out"))]
    if not names:
        sys.exit(__doc__)
    out = a[a.index("--out") + 1] if "--out" in a else OUT
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "synth_liberty.json" if lib else "synth.json")
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    doc = json.load(open(path)) if os.path.exists(path) else {}
    if doc.get("tool") != ver:
        doc = dict(tool=ver, method="read_verilog -sv; hierarchy -top; proc; flatten; synth -top; abc -g NAND; opt_clean; ltp -noff; stat  (synth/aix_arch_synth.py run())" if not lib else "synth; dfflibmap -liberty; abc -liberty; stat -liberty",
                   gate_equivalents="ge_high: NAND2 1, inverter 0.67, flip-flop 5.5; ge_low: combinational / 1.6, flip-flop 4.5", jobs={})
    bad = 0
    for n in names:
        r = run(n, lib, legacy_rewrite="--legacy-rewrite" in a)
        doc["jobs"][n] = r
        json.dump(doc, open(path, "w"), indent=1)
        same_tool = r.get("aix_arch", {}).get("record_tool") == ver      # counts of another Yosys version are not expected to be identical: reported, not failed
        ok = "error" not in r and (r.get("aix_arch", {}).get("identical", True) or not same_tool)
        bad += not ok
        print(n, {k: r.get(k) for k in ("nand2", "inv", "ff", "depth_nand2", "ge_low", "ge_high", "runtime_s", "error", "cells") if r.get(k) is not None}, ("= aix-arch record" if r["aix_arch"].get("identical") else "(another Yosys version than the record: not compared) " if not same_tool else f"DIFFERS from aix-arch: {r['aix_arch'].get('differences') or r['aix_arch'].get('error')}") if "aix_arch" in r else "", flush=True)
    if not lib:
        with open(os.path.join(out, "synthesis_summary.csv"), "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["job", "top", "nand2", "inverters", "flip_flops", "other_cells", "depth_nand2", "ge_low", "ge_high", "sram_storage_bits", "register_file_bits", "flip_flops_logic", "ge_low_logic", "ge_high_logic", "inferred_memories",
                        "inferred_memory_bits", "input_bits", "output_bits", "runtime_s", "aix_arch_record", "identical_to_aix_arch", "evidence"])
            for n, r in doc["jobs"].items():
                sb = r.get("storage_bits", {})
                w.writerow([n, r["top"], r.get("nand2"), r.get("inv"), r.get("ff"), r.get("other"), r.get("depth_nand2"), r.get("ge_low"), r.get("ge_high"), sb.get("sram", ""), sb.get("register_file", ""), r.get("ff_logic"), r.get("ge_low_logic"),
                            r.get("ge_high_logic"), r.get("inferred_memories"), r.get("inferred_memory_bits"), r.get("input_bits"), r.get("output_bits"), r.get("runtime_s"), r.get("aix_arch", {}).get("record", ""),
                            r.get("aix_arch", {}).get("identical", ""), "SYNTHESIZED (generic gates)" if "ge_high" in r else f"FAILED: {r.get('error')}"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
