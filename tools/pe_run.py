#!/usr/bin/env python3
"""Build and run the two RTL simulation flows on a workload and compare them (docs/05_simulation_framework.md).

    python3 tools/pe_run.py build <config.yaml> [--trace] [--sv]      -> build/<name>/pe_sim  (and build/<name>/sv/sim, the SV bench, with --sv)
    python3 tools/pe_run.py run <workload.json> [--out DIR]           C++ harness on the hardware the workload names
    python3 tools/pe_run.py diff <workload.json>...                   C++ harness against the SV bench: every output file, every counter
    python3 tools/pe_run.py suite <baseline|validate|regress> [--jobs N] [--only-cpp] [id ...]    a whole suite, against the SV bench and the cycles aix-arch recorded

The hardware of a workload selects the build: a configuration of config/ with the same rtl section, or a generated one in build/auto/.
"""
import filecmp, hashlib, json, os, re, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import gen_params as GP, workload as WL  # noqa: E402
import yaml  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")      # PE_BUILD: another build root (a container that shares the checkout with the host)
SV_FLAGS = "--binary --timing -j 0 -Wno-fatal -Wno-WIDTH -Wno-UNOPTFLAT -Wno-UNUSED -Wno-CASEINCOMPLETE -Wno-MULTIDRIVEN -Wno-BLKSEQ -CFLAGS -std=gnu++20".split()      # as aix-arch tb/p51.py VFLAGS
RAW = ("ev", "cx", "cyc", "txn", "wtx", "dtx", "gtx")      # raw output files both flows write
# counters compared with the PE-0 baseline in the PE-1.1 regression (cycles, matrix use, DMA, L0 traffic, arbitration waits)
METRICS = ("cycles", "sim_cycles", "macs_p0", "macs_p1", "compute_cycles", "dma_words", "dma_lane_wait_cycles", "wbk_words", "wbk_lane_wait_cycles", "wwait_c0_max", "wwait_c1_max", "wwait_c2_max", "fifo_level_max", "gvu_words_written")
_locks, _guard = {}, threading.Lock()


def _lock(key):
    with _guard:
        return _locks.setdefault(key, threading.Lock())


def rtl_files(top=True):
    f = [l.strip() for l in open(os.path.join(ROOT, "rtl", "files.f")) if l.startswith("rtl/")]
    return f if top else [x for x in f if not x.endswith("matrix_subsystem_top.sv")]


def config_for(hw):
    """the configuration file whose rtl section is this hardware: one of config/, else build/auto/<hash>/config.yaml"""
    rtl = {k: hw[k] for k in GP.SCHEMA["rtl"]}
    for f in sorted(os.listdir(os.path.join(ROOT, "config"))):
        if f.endswith(".yaml") and f != "schema.yaml":
            p = os.path.join(ROOT, "config", f)
            if yaml.safe_load(open(p)).get("rtl") == rtl:
                return p
    h = hashlib.sha256(json.dumps(rtl, sort_keys=True).encode()).hexdigest()[:10]
    d = os.path.join(BUILD, "auto", h)
    p = os.path.join(d, "config.yaml")
    with _lock("auto" + h):
        if not os.path.exists(p):
            os.makedirs(d, exist_ok=True)
            yaml.safe_dump(dict(schema=GP.SCHEMA["schema"], name=f"auto_{h}", purpose="hardware point of a workload (generated)", rtl=rtl, architecture={}), open(p, "w"), sort_keys=False)
    return p


def bdir(cfg, trace=False, overlay=None):
    return os.path.join(BUILD, GP.load(cfg)["name"] + ("_trace" if trace else "") + ("_" + os.path.basename(overlay) if overlay else ""))


def build_cpp(cfg, trace=False, overlay=None):
    """overlay: a directory whose files replace the RTL files of the same name (a seeded bug); built in a directory of its own"""
    d = bdir(cfg, trace, overlay)
    exe = os.path.join(d, "pe_sim")
    with _lock(d):
        r = subprocess.run(["cmake", "-S", ROOT, "-B", d, f"-DPE_CONFIG={os.path.abspath(cfg)}", f"-DPE_TRACE={'ON' if trace else 'OFF'}", f"-DPE_OVERLAY={overlay or ''}"], capture_output=True, text=True)
        if r.returncode == 0:
            r = subprocess.run(["cmake", "--build", d, "-j", "8"], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"build of {cfg} failed:\n{r.stdout[-3000:]}{r.stderr[-3000:]}")
    return exe


def cpp_command(cfg, trace=False):
    """the equivalent single Verilator command (documentation; the build itself goes through CMake)"""
    g = GP.generics(GP.load(cfg))
    return "verilator --cc --exe --build" + (" --trace-fst" if trace else "") + " --top-module matrix_subsystem_top -DPE_SIM_PROBES --unroll-count 4096 --unroll-stmts 1000000 " + " ".join(f"-G{k}={v}" for k, v in g.items()) + \
           " -f rtl/files.f sim/cpp/pe_sim.cpp -CFLAGS '-std=c++17 -Isim/include -I<gen>' -o pe_sim"


def build_sv(cfg, overlay=None):
    """the SV bench sim/sv/mx/tb_mxs.sv on the same hardware point (the reference flow: Verilator --binary --timing)"""
    c = GP.load(cfg)
    d = os.path.join(bdir(cfg, overlay=overlay), "sv")
    exe = os.path.join(d, "sim")
    srcs = ["sim/sv/mx/tb_mxs.sv"] + [os.path.join(overlay, os.path.basename(f)) if overlay and os.path.exists(os.path.join(overlay, os.path.basename(f))) else f for f in rtl_files(top=False)]
    with _lock(d):
        stamp = os.path.join(d, "stamp")
        newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in srcs + [os.path.abspath(cfg)])
        if not (os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest):
            cmd = ["verilator"] + SV_FLAGS + ["--unroll-count", "4096", "--unroll-stmts", "1000000", "-DMXS"] + [f"-G{k}={v}" for k, v in GP.bench_generics(c).items()] + ["--Mdir", d, "--top-module", "tb_mxs"] + srcs + ["-o", "sim"]
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            if r.returncode:
                shutil.rmtree(d, ignore_errors=True)
                r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError("verilator (SV bench) failed:\n" + r.stdout[-3000:] + r.stderr[-3000:])
            open(stamp, "w").write(" ".join(cmd))
    return exe


def _parse(stdout):
    cnt = {l.split()[1]: int(l.split()[2]) for l in stdout.splitlines() if l.startswith("CNT ")}
    host = {l.split()[1]: float(l.split()[2]) for l in stdout.splitlines() if l.startswith("HOST ")}
    proto = {l.split()[1]: dict(count=int(l.split()[-3]), violations=int(l.split()[-1])) for l in stdout.splitlines() if l.startswith("PROTO ") and " rule " in l}      # contract monitors (docs/18)
    return dict(ok="RESULT: PASS" in stdout, cnt=cnt, host=host, proto=proto, errors=[l for l in stdout.splitlines() if l.startswith("ERROR")][:8])


def run_cpp(wpath, outdir, profile=None, trace=None, extra=(), cfg=None, overlay=None):
    w = WL.load(wpath)
    cfg = cfg or config_for(w["hardware"])
    exe = build_cpp(cfg, trace=bool(trace), overlay=overlay)
    os.makedirs(outdir, exist_ok=True)
    plain = wpath
    if wpath.endswith(".gz"):
        plain = os.path.join(outdir, "workload.json"); json.dump(w, open(plain, "w"), separators=(",", ":"))
    cmd = [exe, "--workload", plain, "--config", cfg, "--out", os.path.join(outdir, "cpp")] + (["--profile", str(profile)] if profile is not None else []) + (["--trace", trace] if trace else []) + list(extra)
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    res = _parse(r.stdout)
    res.update(wall=round(time.time() - t0, 3), cmd=" ".join(os.path.relpath(x, ROOT) if os.path.isabs(x) else x for x in cmd), stdout=r.stdout, cfg=cfg, exe=exe)
    return res


def run_sv(wpath, outdir, cfg=None, overrides=None, overlay=None):
    w = WL.load(wpath)
    cfg = cfg or config_for(w["hardware"])
    exe = build_sv(cfg, overlay=overlay)
    os.makedirs(outdir, exist_ok=True)
    opts = dict(w["sim"]["options"], maxcyc=w["sim"]["max_cycles"], **(overrides or {}))
    args = WL.to_legacy(w, os.path.join(outdir, "in"), "w") + [f"+out={os.path.join(outdir, 'sv')}", f"+seed={opts.pop('seed', w['sim']['seed'])}"] + [f"+{k}={v}" for k, v in sorted(opts.items())]
    t0 = time.time()
    r = subprocess.run([exe] + args, cwd=ROOT, capture_output=True, text=True)
    res = _parse(r.stdout)
    res.update(wall=round(time.time() - t0, 3), stdout=r.stdout, cfg=cfg, exe=exe)
    return res


def diff(wpath, outdir=None, overrides=None, keep=False, overlay=None):
    """both flows on one workload -> dict(equal, differences, ...). Compared: every raw output file byte for byte, every counter, pass / fail."""
    w = WL.load(wpath)
    outdir = outdir or os.path.join(BUILD, "diff", w["id"])
    shutil.rmtree(outdir, ignore_errors=True)
    extra = [x for k, v in (overrides or {}).items() for x in ("--opt", f"{k}={v}")]
    c, s = run_cpp(wpath, outdir, extra=extra, overlay=overlay), run_sv(wpath, outdir, overrides=overrides, overlay=overlay)
    d = []
    if c["ok"] != s["ok"]:
        d.append(f"result: C++ {'PASS' if c['ok'] else 'FAIL'}, SV {'PASS' if s['ok'] else 'FAIL'}")
    keys = sorted(set(c["cnt"]) | set(s["cnt"]))
    bad = [k for k in keys if c["cnt"].get(k) != s["cnt"].get(k)]
    if bad:
        d.append("counters: " + ", ".join(f"{k} C++ {c['cnt'].get(k)} SV {s['cnt'].get(k)}" for k in bad[:6]) + (f" (+{len(bad) - 6})" if len(bad) > 6 else ""))
    files = []
    for ext in RAW:
        a, b = os.path.join(outdir, "cpp." + ext), os.path.join(outdir, "sv." + ext)
        if os.path.exists(a) or os.path.exists(b):
            files.append(ext)
            if not (os.path.exists(a) and os.path.exists(b) and filecmp.cmp(a, b, shallow=False)):
                d.append(f"file .{ext} differs")
    res = dict(id=w["id"], equal=not d, differences=d, cpp_passed=c["ok"], sv_passed=s["ok"], cycles_cpp=c["cnt"].get("cycles"), cycles_sv=s["cnt"].get("cycles"), counters_compared=len(keys), files_compared=files,
               final_memory_mismatches_cpp=c["cnt"].get("l0_image_mismatches"), final_memory_mismatches_sv=s["cnt"].get("l0_image_mismatches"), sim_cycles=c["cnt"].get("sim_cycles"),
               wall_cpp=c["host"].get("wall_seconds"), wall_cpp_process=c["wall"], wall_sv_process=s["wall"], proto_violations=sum(v["violations"] for v in c["proto"].values()), proto_channels_with_violations=sorted(k for k, v in c["proto"].items() if v["violations"]),
               proto_transfers=sum(v["count"] for v in c["proto"].values()), metrics={k: c["cnt"].get(k) for k in METRICS}, errors_cpp=len([l for l in c["stdout"].splitlines() if l.startswith("ERROR")]), errors_sv=len([l for l in s["stdout"].splitlines() if l.startswith("ERROR")]), errors=(c["errors"] + s["errors"])[:4], config=os.path.relpath(c["cfg"], ROOT), outdir=outdir)
    if not keep and not d:
        shutil.rmtree(outdir, ignore_errors=True)
    return res


def suite(name, ids=None, jobs=6, only_cpp=False):
    import suites as SU
    # the workloads are generated in a process of their own: the aix-arch generator keeps state between experiment families, and preparing two
    # suites from scratch in one process fails in it (found in PE-1.1). The call below then finds the files and generates nothing.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "suites.py"), "prepare", name] + sorted(ids or []), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"preparing suite {name} failed:\n{r.stderr[-1500:]}")
    items = SU.prepare(name, ids, quiet=True)
    exp = SU.expected(name)
    for cfg in sorted({config_for(WL.load(p)["hardware"]) for p, _ in items}):      # builds first, one after the other
        build_cpp(cfg)
        if not only_cpp:
            build_sv(cfg)

    def one(it):
        p, ent = it
        if only_cpp:
            w = WL.load(p); od = os.path.join(BUILD, "run", w["id"])
            c = run_cpp(p, od)
            r = dict(id=w["id"], equal=None, differences=[], cpp_passed=c["ok"], cycles_cpp=c["cnt"].get("cycles"), sim_cycles=c["cnt"].get("sim_cycles"), wall_cpp=c["host"].get("wall_seconds"), wall_cpp_process=c["wall"],
                     final_memory_mismatches_cpp=c["cnt"].get("l0_image_mismatches"), errors=c["errors"][:4], config=os.path.relpath(c["cfg"], ROOT))
            shutil.rmtree(od, ignore_errors=True)
        else:
            r = diff(p)
        r.update(config_id=ent[1], expected_cycles=exp.get(ent[1]), categories=ent[4]["categories"], held_out=ent[4]["held_out"], scale=f"{ent[2].get('R', '')}")
        want = r["expected_cycles"] if r["expected_cycles"] is not None else r["cycles_cpp"]      # no record (suite pe_point): the two harnesses against each other only
        r["reproduced"] = bool(r["cpp_passed"] and r["cycles_cpp"] == want and (only_cpp or (r["equal"] and r["sv_passed"] and r["cycles_sv"] == want)))
        return r

    with ThreadPoolExecutor(jobs) as ex:
        return list(ex.map(one, items))


def main():
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "build":
        print(build_cpp(a[1], trace="--trace" in a))
        if "--sv" in a:
            print(build_sv(a[1]))
    elif len(a) >= 2 and a[0] == "run":
        out = a[a.index("--out") + 1] if "--out" in a else os.path.join(BUILD, "run", "last")
        r = run_cpp(a[1], out, profile=6)
        print(r["cmd"]); print("\n".join(l for l in r["stdout"].splitlines() if not l.startswith("CNT ")))
        return 0 if r["ok"] else 1
    elif len(a) >= 2 and a[0] == "diff":
        bad = 0
        for p in a[1:]:
            r = diff(p, keep=True)
            print(f"{r['id']:16s} {'EQUAL' if r['equal'] else 'DIFFERENT'}  C++ {r['cycles_cpp']} SV {r['cycles_sv']} cycles; {r['counters_compared']} counters, files {' '.join(r['files_compared'])}" + ("  " + "; ".join(r["differences"]) if r["differences"] else ""))
            bad += not (r["equal"] and r["cpp_passed"])
        return 1 if bad else 0
    elif len(a) >= 2 and a[0] == "suite":
        jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
        ids = {x for i, x in enumerate(a[2:]) if not x.startswith("--") and a[2:][i - 1] != "--jobs"} or None
        res = suite(a[1], ids, jobs, only_cpp="--only-cpp" in a)
        for r in res:
            print(f"{r['config_id'][:70]:70s} expected {r['expected_cycles']} C++ {r['cycles_cpp']} SV {r.get('cycles_sv')} {'equal' if r['equal'] else 'DIFFERENT' if r['equal'] is not None else ''} {'ok' if r['reproduced'] else 'NOT REPRODUCED'} {'; '.join(r['differences'] + r['errors'])[:200]}")
        print(f"{sum(r['reproduced'] for r in res)} of {len(res)} reproduced")
        return 0 if all(r["reproduced"] for r in res) else 1
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
