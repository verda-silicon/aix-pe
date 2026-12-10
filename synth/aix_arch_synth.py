#!/usr/bin/env python3
"""Synthesize the estimate modules with Yosys to a NAND2 / inverter / flop netlist and convert to gate equivalents.

    python3 rtl_est/synth.py        # needs yosys on PATH; writes results/synth.json

GE range: `ge_high` counts every NAND2 as 1 GE, inverters 0.67, flops 5.5 (scan flop); `ge_low` divides the combinational
count by 1.6 (a production library's XOR / AOI / full-adder cells and a timing-driven mapper typically shrink a NAND2-only
netlist by 1.4-1.8x) and counts flops at 4.5. Neither bound includes wire load, hold fixing, clock gating cells or timing
closure upsizing; these belong to the PDK flow.
"""
import fcntl
import json, os, re, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
FP = os.path.join(HERE, "..", "..", "aix-rtl", "rtl", "fp")
FPSRC = [os.path.join(FP, f) for f in ("f32_add.sv", "f32_mul.sv")]
MX = [os.path.join(HERE, "..", "rtl", "mx", f) for f in ("mx_engine.v", "mx_cell.v", "win2f32.v")]
SEM = [os.path.join(HERE, "..", "rtl", "sem", "sem_engine.v")]
FWD = [os.path.join(HERE, "..", "rtl", "fwd", "drain_fwd.v")]
SEM_SWEEP = [(f"sem_engine_n{n}_u{u}{'_banked' if b else ''}", "sem_engine", SEM,
              {"N": n, "IDW": max(1, (n - 1).bit_length()), "U": u, "P": 8, "PW": 4, "Q": 5, "BANKED": b, "COMBINE": 1},
              f"phase-4 semaphore engine (issue logic + counters + post FIFO 8 + combining): {n} ids, {u} update ports{', banked' if b else ''}; RTL-simulated")
             for n in (16, 32, 64) for u in (2, 4, 8, 16) for b in ((0, 1) if (n, u) in ((64, 8), (64, 4), (32, 4), (32, 8), (64, 16)) else (0,))]
MXS = [os.path.join(HERE, "..", "rtl", "mx", f) for f in ("mx_stream.v", "mx_cell.v", "win2f32.v")]
P16 = {"R": 16, "C": 16, "KMAX": 32, "RW": 5, "CW": 5, "KW": 6}
P51 = [  # phase 5.1 (docs/50): the streaming engine against the phase-4 engine at the same parameters, and two cost estimates
    ("mx_stream_8x8_nc1", "mx_stream", MXS, {"NC": 1}, "streaming engine 8x8, KMAX 16, one operand context: compute - drain overlap (job slots, row / column chains, ownership); RTL-simulated; compare mx_engine_8x8_part"),
    ("mx_stream_8x8_nc2", "mx_stream", MXS, {"NC": 2}, "same with two operand contexts per buffer: load - compute - drain overlap; RTL-simulated"),
    ("mx_stream_16x16_nc1", "mx_stream", MXS, dict(P16, NC=1), "streaming engine 16x16, KMAX 32, one operand context; compare mx_engine_16x16_part"),
    ("mx_stream_16x16_nc2", "mx_stream", MXS, dict(P16, NC=2), "streaming engine 16x16, KMAX 32, two operand contexts"),
    ("mx_cell_bank2", "mx_cell_bank2", ["mx_cell_bank2.v"], {}, "COST ESTIMATE, not simulated: matrix cell with a second accumulator bank (alternative to draining ahead of the wavefront)"),
    ("deskew_tri_c8", "deskew_tri", ["deskew_tri.v"], {"C": 8}, "COST ESTIMATE, not simulated: de-skew triangle of a wavefront-timed drain, 8 lanes"),
    ("deskew_tri_c16", "deskew_tri", ["deskew_tri.v"], {"C": 16}, "same, 16 lanes"),
    ("deskew_tri_c64", "deskew_tri", ["deskew_tri.v"], {"C": 64}, "same, 64 lanes (the target width)"),
]
JOBS = P51 + SEM_SWEEP + [  # (name, top, sources, chparams, what)
    ("mx_cell_w64", "mx_cell", [os.path.join(HERE, "..", "rtl", "mx", "mx_cell.v")], {"W": 64, "S": 40}, "matrix cell with a 64-bit window (candidate: wide fixed window)"),
    ("mx_cell_w32", "mx_cell", [os.path.join(HERE, "..", "rtl", "mx", "mx_cell.v")], {"W": 32, "S": 8}, "matrix cell with a 32-bit window (candidate: narrow window; NOT numerically acceptable, for the cost slope only)"),
    ("pe_top_8x8", "pe_top", [os.path.join(HERE, "..", "rtl", p) for p in ("pe/pe_top.v", "sem/sem_engine.v", "fwd/drain_fwd.v", "mx/mx_engine.v", "mx/mx_cell.v", "mx/win2f32.v")], {},
     "integrated minimum viable PE at 8x8x16: matrix engine, drain / epilogue, semaphore engine (16 ids, 4 ports), 4 queues, sequencers; L0 pads (4 x 64 rows) are flops here and dominate the register count"),
    ("mx_engine_16x16_part", "mx_engine", MX if "MX" in globals() else [os.path.join(HERE, "..", "rtl", "mx", f) for f in ("mx_engine.v", "mx_cell.v", "win2f32.v")], {"R": 16, "C": 16, "KMAX": 32, "RW": 5, "CW": 5, "KW": 6, "PART": 1},
     "partitionable engine at 16x16, KMAX 32 (scaling point between 8x8 and the 64x64 target)"),
    ("sem_engine_n64_u8_nocombine", "sem_engine", SEM, {"N": 64, "IDW": 6, "U": 8, "P": 8, "PW": 4, "COMBINE": 0}, "same as n64_u8 without same-ID combining"),
    ("drain_fwd_c64_f16", "drain_fwd", FWD, {"C": 64, "F": 16, "FW": 5, "RW": 7}, "phase-4 drain / FIFO / epilogue (bypass, ReLU, negate, BF16) / forward select: 64 lanes, 16-row FIFO as flops; RTL-simulated"),
    ("drain_fwd_c64_f2", "drain_fwd", FWD, {"C": 64, "F": 2, "FW": 2, "RW": 7}, "same with a 2-row FIFO: the difference is the elastic buffer"),
    ("mx_cell", "mx_cell", MX[1:2], {}, "phase-4 matrix cell (bit-exact fixed-window BF16 MAC, flags, systolic registers); RTL-simulated"),
    ("win2f32", "win2f32", MX[2:3], {}, "phase-4 window-to-binary32 converter (RNE, subnormals, overflow, flags); RTL-simulated"),
    ("mx_engine_8x8_fixed", "mx_engine", MX, {"PART": 0}, "matrix engine 8x8, KMAX 16, fixed (no partition): cells + buffers + control + 8 converters"),
    ("mx_engine_8x8_part", "mx_engine", MX, {"PART": 1}, "same, 2-way partitionable (cut mux, second B buffer, second controller, drain arbiter)"),
    ("mac_bf16_fix", "mac_bf16_fix", ["mac_bf16_fix.v"], {}, "BF16 MAC cell, 48-bit fixed-point window accumulate, systolic operand registers"),
    ("mac_fp8_fix", "mac_fp8_fix", ["mac_fp8_fix.v"], {}, "FP8 E4M3 MAC cell, 40-bit window"),
    ("mac48_v1", "mac48", ["mac48_v1.sv"], {}, "v1 RTL cell core (signed 24x18 multiply-accumulate, the DSP48 form), from aix-rtl mma_cell.sv"),
    ("mac_f32", "mac_f32", ["mac_f32.sv"] + FPSRC, {}, "BF16 MAC cell with binary32 accumulate (v1 f32_mul MA=MB=7 + f32_add)"),
    ("f32_add", "f32_add", FPSRC[:1], {}, "v1 binary32 adder (RNE, subnormals)"),
    ("f32_mul_23", "f32_mul", FPSRC[1:], {"MA": 23, "MB": 23}, "v1 binary32 multiplier, full significands"),
    ("vec_lane", "vec_lane", ["vec_lane.sv"] + FPSRC, {}, "one GVU lane: FP32 mul + add + max / neg / convert, registers"),
    ("sem_unit_64_u8", "sem_unit", ["sem_unit.v"], {"N": 64, "U": 8}, "semaphore unit datapath: 64 x 16-bit, 8 update ports, 15 compare ports"),
    ("sem_unit_64_u32", "sem_unit", ["sem_unit.v"], {"N": 64, "U": 32}, "same, 32 update ports (fully parallel: 5 queues x 6 fields + CP + network)"),
    ("sem_unit_32_u8", "sem_unit", ["sem_unit.v"], {"N": 32, "U": 8, "IDW": 5}, "32 semaphores, 8 update ports"),
    ("l0_arbiter_ctrl", "l0_arbiter", ["l0_arbiter.v"], {"DW": 1}, "L0 pad arbiter control + address muxes (7 clients, 2 ports)"),
    ("l0_arbiter_2048", "l0_arbiter", ["l0_arbiter.v"], {"DW": 2048}, "L0 pad arbiter with a 2048-bit write-data mux (3 writers)"),
    ("router_w32", "mesh_router", ["mesh_router.v"], {"W": 32}, "mesh router, 5 ports x 4 VCs x depth 4, 32-bit flits (flop buffers)"),
    ("router_w64", "mesh_router", ["mesh_router.v"], {"W": 64}, "same, 64-bit flits: the slope gives GE per flit bit"),
]


def run(name, top, srcs, params, fast=False, timeout=900, memories=False):
    # Yosys' native SystemVerilog front end has no `break`: the two leading-zero loops of the v1 FP library are rewritten
    # as ascending loops whose last assignment wins (the same function); the copies live in a temporary directory
    tmp = tempfile.mkdtemp()
    paths = []
    for s in srcs:
        src = s if os.path.isabs(s) else os.path.join(HERE, s)
        text = open(src).read()
        text = re.sub(r"for \(int i = (\d+); i >= 0; i--\) if \((\w+)\[i\]\) begin lz = (\d)'\((\d+) - i\); break; end",
                      r"for (int i = 0; i <= \1; i++) if (\2[i]) lz = \3'(\4 - i);", text)
        for k, v in params.items():          # parameter overrides by rewriting the default (hierarchy -chparam asserts in Yosys 0.71 on generate hierarchies)
            text = re.sub(rf"(parameter\s+(?:int\s+)?(?:\[[^\]]*\]\s*)?{k}\s*=\s*)[^,)\s]+", rf"\g<1>{v}", text)
        dst = os.path.join(tmp, os.path.basename(src))
        open(dst, "w").write(text)
        paths.append(dst)
    reads = "\n".join(f"read_verilog -sv {q}" for q in paths)
    if memories:                              # what Yosys infers as memories before they are mapped to flops (no RAM library here)
        r = subprocess.run(["yosys", "-p", f"{reads}\nhierarchy -top {top}\nproc\nflatten\nopt\nmemory -nomap\nopt_clean\nstat\n"], capture_output=True, text=True, timeout=timeout)
        tail = r.stdout[r.stdout.rfind("Printing statistics"):]
        m1 = re.search(r"^\s+(\d+)\s+\$mem_v2", tail, re.M)
        return dict(memories=int(m1.group(1)) if m1 else 0)
    script = f"{reads}\nhierarchy -top {top}\nproc\nflatten\nsynth -top {top}\nabc -g NAND{' -script +strash;map' if fast else ''}\nopt_clean\nltp -noff\nstat\n"
    try:
        r = subprocess.run(["yosys", "-p", script], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return dict(error=f"timeout {timeout} s" + (" (light mapping flow)" if fast else ""))
    if r.returncode:
        err = [l for l in (r.stdout + r.stderr).splitlines() if "ERROR" in l]
        return dict(error=err[-1] if err else "yosys failed")
    if "conflicting drivers" in r.stdout or "onflicting with a constant" in r.stdout:
        return dict(error="Yosys reports conflicting drivers: the netlist is not the simulated design, counts discarded")
    tail = r.stdout[r.stdout.rfind("Printing statistics"):]
    cells = {m.group(2): int(m.group(1)) for m in re.finditer(r"^\s+(\d+)\s+(\$_\w+_)\s*$", tail, re.M)}
    nand = cells.get("$_NAND_", 0)
    inv = cells.get("$_NOT_", 0)
    ff = sum(v for k, v in cells.items() if "DFF" in k)
    GEW = {"$_AND_": 1.33, "$_OR_": 1.33, "$_NOR_": 1.0, "$_ANDNOT_": 1.33, "$_ORNOT_": 1.33, "$_XOR_": 2.33, "$_XNOR_": 2.33, "$_MUX_": 2.33}
    rest = {k: v for k, v in cells.items() if k not in ("$_NAND_", "$_NOT_") and "DFF" not in k}
    other = sum(rest.values())
    comb = nand + 0.67 * inv + sum(GEW.get(k, 1.5) * v for k, v in rest.items())
    m = re.search(r"Longest topological path in .* \(length=(\d+)\)", r.stdout)
    depth = int(m.group(1)) if m else None
    return dict(nand2=nand, inv=inv, ff=ff, other=other, depth_nand2=depth, ge_high=round(comb + 5.5 * ff), ge_low=round(comb / 1.6 + 4.5 * ff))


def main():
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    path = os.path.join(HERE, "..", "results", "synth.json")
    only = {a for a in sys.argv[1:] if not a.startswith("--")}                      # optional: re-run only the named jobs and keep the other results
    out = {"tool": ver, "method": "yosys synth; abc -g NAND; GE range per rtl_est/synth.py docstring", "modules": {}}
    if only and os.path.exists(path):
        out["modules"] = json.load(open(path))["modules"]
    for name, top, srcs, params, what in JOBS:
        if only and name not in only:
            continue
        fast = "--fast" in sys.argv
        if "--memories-only" in sys.argv:        # add the inferred-memory count to an existing result
            cur = json.load(open(path))["modules"].get(name, {})
            if "ge_low" not in cur:
                continue
            res = dict(cur, **run(name, top, srcs, params, timeout=900, memories=True))
            res.pop("memory_bits", None)
            print(f"{name:18s} memories {res['memories']}", flush=True)
            with open(path + ".lock", "w") as lk:
                fcntl.flock(lk, fcntl.LOCK_EX)
                cur = json.load(open(path)); cur["modules"][name] = res
                with open(path + ".tmp", "w") as fh:
                    json.dump(cur, fh, indent=2)
                os.replace(path + ".tmp", path)
            continue
        t0 = time.time()
        res = run(name, top, srcs, params, fast=fast, timeout=int(os.environ.get("SYNTH_TIMEOUT", "900")))
        res["seconds"] = round(time.time() - t0)
        if "--memories" in sys.argv and "error" not in res:
            res.update(run(name, top, srcs, params, timeout=600, memories=True))
        if fast and "error" not in res:
            res["flow"] = "abc -script strash;map (no optimization script; win2f32 comes out 2 % larger than with the default flow)"
        res["what"] = what
        print(f"{name:18s} {res}", flush=True)
        # read-modify-write per job under an exclusive lock, written atomically, so that several synth.py processes can run
        # different jobs in parallel (an unlocked version of this corrupted the file once)
        with open(path + ".lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            cur = json.load(open(path)) if os.path.exists(path) else {"modules": {}}
            cur["tool"], cur["method"] = out["tool"], out["method"]
            cur["modules"][name] = res
            with open(path + ".tmp", "w") as fh:
                json.dump(cur, fh, indent=2)
            os.replace(path + ".tmp", path)


if __name__ == "__main__":
    sys.exit(main())
