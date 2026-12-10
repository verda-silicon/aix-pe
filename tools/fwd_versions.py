#!/usr/bin/env python3
"""tb_fwd under two Verilator versions: the discrepancy of PE-0, its cause by experiment, and the deterministic bench (docs/20).

    python3 tools/fwd_versions.py          this machine's Verilator and, if Docker is available, the CI version (image aix-pe-verilator-5.020,
                                           tools/docker/verilator-5.020.Dockerfile)  -> results/pe1_1/stimulus/tb_fwd_versions.json
    python3 tools/fwd_versions.py inner    the cases with the Verilator on PATH, JSON on stdout (what runs inside the container)

Cases:  original      sim/sv/fwd/tb_fwd.sv, unchanged (300 tests, FIFO of 4 and of 16, as the phase-4 regression runs it)
        diagnostic    copies of tb_fwd.sv (made here, in a temporary directory; never committed) that count the calls of rnd() and replace
                      the expressions that call it inside && or ?: by code with ONE defined meaning: `lrm` evaluates the call only where
                      IEEE 1800 short-circuit semantics require it, `eager` evaluates every operand; `and_eager` / `cond_eager` do so for
                      one construct only; `case_once` evaluates the expression of `case (rnd() % 12)` once, into a variable, before the case. A version whose original bench equals one of these is thereby shown to evaluate that way.
        corrected     sim/sv/fwd/tb_fwd_det.sv with the stream of tools/fwd_stimulus.py
        seeded bugs   the four drain_fwd mutants of the phase-4 regression, on the original and on the corrected bench
"""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import fwd_stimulus as FS  # noqa: E402

VFLAGS = "--binary --timing -j 0 -Wno-fatal -Wno-WIDTH -Wno-UNOPTFLAT -Wno-UNUSED -Wno-CASEINCOMPLETE -Wno-MULTIDRIVEN -CFLAGS -std=gnu++20".split()      # as aix-arch tb/run.py
RTL = os.path.join(ROOT, "rtl", "epilogue", "drain_fwd.v")
MUTANTS = [  # as aix-arch tb/run.py FWD_MUTANTS
    ("wire push = |in_valid && !full;", "wire push = |in_valid;", "FIFO accepts a row when full (lost row)"),
    ("wire pop = (cnt != 0) && (!o_v || o_take);", "wire pop = (cnt != 0);", "epilogue register overwritten while its sink is stalled"),
    ("r = {1'b0, x[31:16]} + ((x[15] && (x[14:0] != 15'd0 || x[16])) ? 17'd1 : 17'd0);", "r = {1'b0, x[31:16]} + (x[15] ? 17'd1 : 17'd0);", "BF16 conversion rounds half up"),
    ("o_fwd <= h_part ? cfg_fwd[1] : cfg_fwd[0];", "o_fwd <= cfg_fwd[0];", "forward select ignores the partition"),
]
S_FWD = "cfg_fwd = (t % 3 == 0) ? 2'b10 : rnd() % 4;"
S_N1 = "nrows[1] = (t % 4 == 1) ? 0 : 1 + rnd() % 12;"
S_V = "in_valid[{p}] = (sent[{p}] < nrows[{p}]) && (mode == 4 ? 1 : (rnd() % 3 != 0));"
S_L0 = "l0_ready  = (mode == 0) ? 1 : (mode == 2) ? (rnd() % 16 == 0) : (rnd() % 2);"
S_GV = "gvu_ready = (mode == 0) ? 1 : (mode == 3) ? (rnd() % 16 == 0) : (rnd() % 2);"


def variant(text, and_eager, cond_eager, case_once=False):
    """tb_fwd.sv with a call counter and with every rnd() call in a && or ?: operand given one defined evaluation"""
    t = text.replace("function automatic logic [31:0] rnd(); seed =", "function automatic logic [31:0] rnd(); ncall++; seed =")
    t = t.replace("logic [31:0] seed = 32'h1234567;", "logic [31:0] seed = 32'h1234567; int ncall = 0; logic [31:0] xa, xb;")
    t = t.replace('$display("tb_fwd: %0d tests', '$display("DIAG calls %0d", ncall); $display("tb_fwd: %0d tests')
    assert "ncall++" in t and "DIAG calls" in t
    if case_once:      # the case expression of rnd_row() evaluated once, into a variable, before the case statement
        old = "case (rnd() % 12) 0:"
        assert t.count(old) == 1
        t = t.replace(old, "xc = rnd(); case (xc % 12) 0:").replace("logic [C*32-1:0] d; logic [31:0] r;\n    for (int j = 0; j < C; j++) begin\n      r = rnd();", "logic [C*32-1:0] d; logic [31:0] r, xc;\n    for (int j = 0; j < C; j++) begin\n      r = rnd();")
        assert "r, xc;" in t
    if and_eager is None:
        return t
    def sub(old, new):
        nonlocal t
        assert t.count(old) == 1, old
        t = t.replace(old, new)
    if cond_eager:
        sub(S_FWD, "xa = rnd(); cfg_fwd = (t % 3 == 0) ? 2'b10 : xa % 4;")
        sub(S_N1, "xa = rnd(); nrows[1] = (t % 4 == 1) ? 0 : 1 + xa % 12;")
        sub(S_L0, "xa = rnd(); xb = rnd(); l0_ready  = (mode == 0) ? 1 : (mode == 2) ? (xa % 16 == 0) : (xb % 2);")
        sub(S_GV, "xa = rnd(); xb = rnd(); gvu_ready = (mode == 0) ? 1 : (mode == 3) ? (xa % 16 == 0) : (xb % 2);")
    else:
        sub(S_FWD, "if (t % 3 == 0) cfg_fwd = 2'b10; else cfg_fwd = rnd() % 4;")
        sub(S_N1, "if (t % 4 == 1) nrows[1] = 0; else nrows[1] = 1 + rnd() % 12;")
        sub(S_L0, "if (mode == 0) l0_ready = 1; else if (mode == 2) l0_ready = (rnd() % 16 == 0); else l0_ready = (rnd() % 2);")
        sub(S_GV, "if (mode == 0) gvu_ready = 1; else if (mode == 3) gvu_ready = (rnd() % 16 == 0); else gvu_ready = (rnd() % 2);")
    for p in "01":
        inner_eager = "xa = rnd(); xb = (mode == 4 ? 1 : (xa % 3 != 0));" if cond_eager else "if (mode == 4) xb = 1; else xb = (rnd() % 3 != 0);"
        if and_eager:
            sub(S_V.format(p=p), f"begin {inner_eager} in_valid[{p}] = (sent[{p}] < nrows[{p}]) && xb[0]; end")
        else:
            sub(S_V.format(p=p), f"begin in_valid[{p}] = 0; if (sent[{p}] < nrows[{p}]) begin {inner_eager} in_valid[{p}] = xb[0]; end end")
    return t


def run(tb, top, rtl, params, plus=()):
    d = tempfile.mkdtemp()
    cmd = ["verilator"] + VFLAGS + [f"-G{k}={v}" for k, v in params.items()] + ["--Mdir", d, "--top-module", top, tb, rtl, "-o", "sim"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:      # a build can fail transiently in a container with a shared volume: once more from an empty directory
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        shutil.rmtree(d, ignore_errors=True)
        return dict(error="build failed: " + (r.stdout + r.stderr)[-300:])
    o = subprocess.run([os.path.join(d, "sim")] + list(plus), capture_output=True, text=True).stdout
    shutil.rmtree(d, ignore_errors=True)
    m = re.search(r"tb_fwd: (\d+) tests, (\d+) rows, max FIFO level (\d+) of (\d+), (\d+) sink-stall cycles, (\d+) cycles, (\d+) errors", o)
    out = dict(passed="RESULT: PASS" in o)
    if m:
        out.update(tests=int(m.group(1)), rows=int(m.group(2)), max_fifo_level=int(m.group(3)), stall_cycles=int(m.group(5)), cycles=int(m.group(6)), errors=int(m.group(7)))
    c, h = re.search(r"DIAG calls (\d+)", o), re.search(r"STIM hash (\w+) draws (\d+)", o)
    if c:
        out["rnd_calls"] = int(c.group(1))
    if h:
        out.update(applied_stimulus_hash=h.group(1), draws_consumed=int(h.group(2)))
    return out


def inner():
    ver = subprocess.run(["verilator", "--version"], capture_output=True, text=True).stdout.strip()
    tmp = tempfile.mkdtemp()
    orig = os.path.join(ROOT, "sim", "sv", "fwd", "tb_fwd.sv")
    det = os.path.join(ROOT, "sim", "sv", "fwd", "tb_fwd_det.sv")
    text = open(orig).read()
    out = dict(verilator=ver, original={}, diagnostic={}, corrected={}, seeded_bugs={})
    P = lambda F, T: dict(C=8, F=F, FW=max(1, (F).bit_length()), TESTS=T)
    for F in (4, 16):
        out["original"][f"F{F}"] = run(orig, "tb_fwd", RTL, P(F, 300))
    for name, ae, ce, co in (("counted", None, None, False), ("lrm", False, False, False), ("and_eager", True, False, False), ("cond_eager", False, True, False), ("eager", True, True, False),
                             ("case_once", None, None, True), ("lrm_case_once", False, False, True)):
        p = os.path.join(tmp, f"tb_fwd_{name}.sv"); open(p, "w").write(variant(text, ae, ce, co))
        out["diagnostic"][name] = run(p, "tb_fwd", RTL, P(4, 300))
    sd = os.path.join(tmp, "stim")
    man = FS.generate(sd, tests=300, seed=1, C=8)
    plus = [f"+tests={sd}/tests.hex", f"+rows={sd}/rows.hex", f"+draws={sd}/draws.hex"]
    out["stimulus"] = dict(seed=man["seed"], stream_sha256=man["stream_sha256"], files={k: v["sha256"] for k, v in man["files"].items()})
    for F in (4, 16):
        out["corrected"][f"F{F}"] = run(det, "tb_fwd_det", RTL, P(F, 300), plus)
    rtl = open(RTL).read()
    for old, new, what in MUTANTS:
        assert rtl.count(old) == 1, old
        m = os.path.join(tmp, "drain_fwd.v"); open(m, "w").write(rtl.replace(old, new))
        a, b = run(orig, "tb_fwd", m, P(4, 200)), run(det, "tb_fwd_det", m, P(4, 300), plus)
        out["seeded_bugs"][what] = dict(original_detected=(not a.get("passed")) and "error" not in a, corrected_detected=(not b.get("passed")) and "error" not in b, original_errors=a.get("errors"), corrected_errors=b.get("errors"))
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def main():
    if sys.argv[1:] == ["inner"]:
        print(json.dumps(inner())); return 0
    res = {"host": inner()}
    img = "aix-pe-verilator-5.020"
    have = subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode == 0 if shutil.which("docker") else False
    if have:
        r = subprocess.run(["docker", "run", "--rm", "-v", f"{ROOT}:/w", "-w", "/w", img, "python3", "tools/fwd_versions.py", "inner"], capture_output=True, text=True)
        res["ci_version"] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else dict(error=(r.stdout + r.stderr)[-400:])
    else:
        res["ci_version"] = dict(unavailable="no Docker image aix-pe-verilator-5.020: this part is NOT verified in this run")
    V = [v for v in res.values() if "verilator" in v]
    o = [v["original"]["F4"] for v in V]
    c = [v["corrected"]["F4"] for v in V]
    find = dict(versions=[v["verilator"] for v in V], original_differs_between_versions=len(V) > 1 and any({k: x.get(k) for k in ("rows", "stall_cycles", "cycles")} != {k: o[0].get(k) for k in ("rows", "stall_cycles", "cycles")} for x in o),
                corrected_identical_between_versions=len(V) > 1 and all(x == c[0] for x in c) and all(v["corrected"]["F16"] == V[0]["corrected"]["F16"] for v in V),
                original_matches={v["verilator"]: [n for n, d in v["diagnostic"].items() if n != "counted" and all(d.get(k) == v["diagnostic"]["counted"].get(k) for k in ("rows", "stall_cycles", "cycles", "rnd_calls"))] for v in V},
                diagnostics_identical_between_versions={n: all(v["diagnostic"][n] == V[0]["diagnostic"][n] for v in V) for n in ("lrm", "and_eager", "cond_eager", "eager", "case_once", "lrm_case_once")} if len(V) > 1 else {},
                all_pass=all(x.get("passed") for v in V for x in list(v["original"].values()) + list(v["corrected"].values())),
                all_seeded_bugs_detected=all(b["original_detected"] and b["corrected_detected"] for v in V for b in v["seeded_bugs"].values()))
    res["findings"] = find
    d = os.path.join(ROOT, "results", "pe1_1", "stimulus")
    os.makedirs(d, exist_ok=True)
    json.dump(res, open(os.path.join(d, "tb_fwd_versions.json"), "w"), indent=1)
    print(json.dumps(find, indent=1))
    for v in V:
        print(v["verilator"][:16], "original", v["original"]["F4"], "\n   corrected", v["corrected"]["F4"], "\n   diag", {k: (x.get("rows"), x.get("stall_cycles"), x.get("rnd_calls")) for k, x in v["diagnostic"].items()})
    return 0 if find["all_pass"] and find["all_seeded_bugs_detected"] and (len(V) < 2 or find["corrected_identical_between_versions"]) else 1


if __name__ == "__main__":
    sys.exit(main())
