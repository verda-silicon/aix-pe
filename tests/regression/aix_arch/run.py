#!/usr/bin/env python3
"""Build and run a Verilator testbench; used by tb/Makefile, the regression tests and the mutation checks.
    python3 tb/run.py mx [R C KMAX rounds seed]         matrix engine against the bit-accurate model
    python3 tb/run.py mx-mutants                        the testbench must FAIL on each seeded RTL bug
Returns 0 when the run's own expectation holds (PASS for normal runs, FAIL detected for every mutant)."""
import math, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VFLAGS = "--binary --timing -j 0 -Wno-fatal -Wno-WIDTH -Wno-UNOPTFLAT -Wno-UNUSED -Wno-CASEINCOMPLETE -Wno-MULTIDRIVEN -CFLAGS -std=gnu++20".split()
MX_SRC = ["rtl/mx/mx_engine.v", "rtl/mx/mx_cell.v", "rtl/mx/win2f32.v"]
MUTANTS = [  # (file, old, new, what)
    ("mx_cell.v", "(rs >= 7'd16) ? 16'b0 : (p >> rs[3:0])", "16'b0", "drop the truncated tail of far-below products"),
    ("mx_engine.v", "((gi + 1 == H) && mode && (PART != 0)) ? cut_w[gj] : b_o[gi][gj]", "b_o[gi][gj]", "no partition-boundary mux (partition 1 sees partition 0's B)"),
    ("win2f32.v", "if (guard && (sticky || q[0])) q = q + 25'd1;", "if (guard) q = q + 25'd1;", "round half up instead of to even"),
    ("mx_engine.v", ".en(en[(gi >= H) ? 1 : 0])", ".en(en[0])", "partition 1 cells clocked by partition 0's enable (isolation)"),
    ("mx_cell.v", "f_nan  <= (first_in ? 1'b0 : f_nan)  | t_nan;", "f_nan  <= 1'b0;", "NaN flag never set"),
    ("mx_engine.v", "wire g = (want == 2'b11) ? rr : want[1];", "wire g = want[1];", "drain arbiter starves partition 0 (still correct data: must NOT fail)"),
]


LAST = {}          # build directory of the most recent build_run (tb/regress.py runs that binary again)


def build_run(top, tb, srcs, params=None, mdir=None, cwd=ROOT):
    # a private build directory whenever the sources are not the repository's own (mutants): never reuse a stale binary
    # ... and one directory per parameter set: with a shared one, a build that differs only in -G values can be skipped by make
    # when it follows the previous one within the file system's time stamp resolution, and the old binary is run again
    tag = "_".join(f"{k}{v}" for k, v in (params or {}).items())
    mdir = mdir or (tempfile.mkdtemp() if any(os.path.isabs(x) for x in srcs) else os.path.join(ROOT, "tb", f"obj_{top}" + (f"_{tag}" if tag else "")))
    cmd = ["verilator"] + VFLAGS + [f"-G{k}={v}" for k, v in (params or {}).items()] + ["--Mdir", mdir, "--top-module", top, tb] + srcs + ["-o", "sim"]
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        return None, r.stdout[-2000:] + r.stderr[-2000:]
    LAST["mdir"] = mdir
    r = subprocess.run([os.path.join(mdir, "sim")], cwd=cwd, capture_output=True, text=True)
    return r.stdout, ""


def mx(R=8, C=8, KMAX=16, rounds=150, seed=1, srcs=None, quiet=False):
    subprocess.run([sys.executable, "tb/mx/gen.py", str(R), str(C), str(KMAX), str(rounds), str(seed)], cwd=ROOT, check=True, capture_output=True)
    rw = math.ceil(math.log2(R)) + 1
    out, err = build_run("tb_mx", "tb/mx/tb_mx.sv", srcs or MX_SRC, dict(R=R, C=C, KMAX=KMAX, RW=rw, CW=math.ceil(math.log2(C)) + 1, KW=math.ceil(math.log2(KMAX)) + 1))
    if out is None:
        print(err); return False, "build failed"
    line = next((l for l in out.splitlines() if l.startswith("tb_mx:")), "")
    ok = "RESULT: PASS" in out
    if not quiet:
        print(f"mx R={R} C={C} KMAX={KMAX} rounds={rounds} seed={seed}: {line} -> {'PASS' if ok else 'FAIL'}")
    return ok, line


def mx_mutants():
    good = True
    for fname, old, new, what in MUTANTS:
        tmp = tempfile.mkdtemp()
        srcs = []
        for s in MX_SRC:
            text = open(os.path.join(ROOT, s)).read()
            if os.path.basename(s) == fname:
                assert old in text, (fname, old)
                text = text.replace(old, new)
            dst = os.path.join(tmp, os.path.basename(s)); open(dst, "w").write(text); srcs.append(dst)
        ok, line = mx(8, 8, 16, 150, 1, srcs=srcs, quiet=True)
        expect_fail = "must NOT fail" not in what
        verdict = "detected" if (not ok and expect_fail) else ("passes (as it should)" if ok and not expect_fail else "MISSED")
        good &= verdict != "MISSED"
        print(f"mutant [{what}]: {verdict}  ({line})")
        shutil.rmtree(tmp)
    return good


FWD_MUTANTS = [
    ("wire push = |in_valid && !full;", "wire push = |in_valid;", "FIFO accepts a row when full (lost row)"),
    ("wire pop = (cnt != 0) && (!o_v || o_take);", "wire pop = (cnt != 0);", "epilogue register overwritten while its sink is stalled"),
    ("r = {1'b0, x[31:16]} + ((x[15] && (x[14:0] != 15'd0 || x[16])) ? 17'd1 : 17'd0);", "r = {1'b0, x[31:16]} + (x[15] ? 17'd1 : 17'd0);", "BF16 conversion rounds half up"),
    ("o_fwd <= h_part ? cfg_fwd[1] : cfg_fwd[0];", "o_fwd <= cfg_fwd[0];", "forward select ignores the partition"),
]


def fwd(C=8, F=4, tests=200, src=None, quiet=False):
    out, err = build_run("tb_fwd", "tb/fwd/tb_fwd.sv", [src or "rtl/fwd/drain_fwd.v"], dict(C=C, F=F, FW=max(1, math.ceil(math.log2(F + 1))), TESTS=tests))
    if out is None:
        print(err); return False, "build failed"
    line = next((l for l in out.splitlines() if l.startswith("tb_fwd:")), "")
    ok = "RESULT: PASS" in out
    if not quiet:
        print(f"fwd C={C} F={F}: {line} -> {'PASS' if ok else 'FAIL'}")
    return ok, line


def fwd_mutants():
    good = True
    text = open(os.path.join(ROOT, "rtl/fwd/drain_fwd.v")).read()
    for old, new, what in FWD_MUTANTS:
        assert old in text, old
        tmp = tempfile.mkdtemp(); dst = os.path.join(tmp, "drain_fwd.v"); open(dst, "w").write(text.replace(old, new))
        ok, line = fwd(src=dst, quiet=True)
        det = (not ok) and line != "build failed"
        print(f"mutant [{what}]: {'detected' if det else 'MISSED'}  ({line[:90]})")
        good &= det
        shutil.rmtree(tmp)
    return good


SEM_MUTANTS = [
    ("if (claimed[pre_id[(q*3+k)*IDW +: IDW]]) ok = 1'b0;", "", "two queues may consume the same signal in one cycle (duplicate consumption)"),
    ("if (ports_used + nd > U) ok = 1'b0;", "", "issue ignores the update-port budget"),
    ("|| claimed[f_id[e]] || tk[f_id[e]]) stop = 1'b1;", ") stop = 1'b1;", "a post and a decrement of one counter collide (lost update)"),
    ("if (s[pre_id[(q*3+k)*IDW +: IDW]] < {{(W-8){1'b0}}, pre_cnt[(q*3+k)*8 +: 8]}) ok = 1'b0;", "if (s[pre_id[(q*3+k)*IDW +: IDW]] == 0 && pre_cnt[(q*3+k)*8 +: 8] != 0) ok = 1'b0;", "issue checks S != 0 instead of S >= count (premature issue)"),
]


def sem(N=16, U=4, P=8, PI=2, combine=1, banked=0, cycles=20000, seed=1, src=None, quiet=False):
    subprocess.run([sys.executable, "tb/sem/gen.py"] + [str(v) for v in (N, U, P, PI, combine, banked, cycles, seed)], cwd=ROOT, check=True, capture_output=True)
    out, err = build_run("tb_sem", "tb/sem/tb_sem.sv", [src or "rtl/sem/sem_engine.v"],
                         dict(N=N, IDW=max(1, math.ceil(math.log2(N))), U=U, P=P, PW=math.ceil(math.log2(P + 1)), PI=PI, COMBINE=combine, BANKED=banked))
    if out is None:
        print(err); return False, "build failed"
    line = next((l for l in out.splitlines() if l.startswith("tb_sem:")), "")
    ok = "RESULT: PASS" in out
    if not quiet:
        print(f"sem N={N} U={U} P={P} PI={PI} combine={combine} banked={banked} seed={seed}: {line} -> {'PASS' if ok else 'FAIL'}")
    return ok, line


def sem_mutants():
    good = True
    text = open(os.path.join(ROOT, "rtl/sem/sem_engine.v")).read()
    for old, new, what in SEM_MUTANTS:
        assert old in text, old
        tmp = tempfile.mkdtemp(); dst = os.path.join(tmp, "sem_engine.v"); open(dst, "w").write(text.replace(old, new))
        ok, line = sem(src=dst, quiet=True)
        det = (not ok) and line != "build failed"
        print(f"mutant [{what}]: {'detected' if det else 'MISSED'}  ({line})")
        good &= det
        shutil.rmtree(tmp)
    return good


PE_SRC = ["rtl/pe/pe_top.v", "rtl/sem/sem_engine.v", "rtl/fwd/drain_fwd.v"] + MX_SRC
PE_CONFIGS = [(8, 8, 16, 40, 1), (8, 8, 16, 60, 2), (8, 8, 16, 40, 0), (4, 4, 8, 60, 3), (8, 8, 16, 120, 4)]      # R, C, KMAX, matrix jobs, seed (0: no backpressure)
PE_MUTANTS = [
    ("pe_top.v", ".pre_v(pre_v)", ".pre_v(12'b0)", "instructions issue without waiting for their Pres"),
    ("pe_top.v", "if (st[p] == S_RUN && sunk && o_last && o_part == p) st[p] <= S_POST;", "if (st[p] == S_RUN && mx_done[p]) st[p] <= S_POST;", "Post when the array finishes, before the last row reaches its sink"),
    ("pe_top.v", "wire [1:0] go = {!act0_full, !cur0_full || (sidle[1] && !issue[1])};", "wire [1:0] go = 2'b11;", "no FULL / SPLIT exclusion"),
    ("pe_top.v", "wire [AW-1:0] w_addr = (o_part ? f_c[1] : f_c[0]) + o_row;", "wire [AW-1:0] w_addr = f_c[0] + o_row;", "partition 1 rows written to partition 0's destination"),
    ("pe_top.v", "wire       lg = !ld_req[0];", "wire       lg = ld_req[1];", "load-port arbiter prefers partition 1 (still correct: must NOT fail)"),
]


def pe(R=8, C=8, KMAX=16, jobs=40, seed=1, srcs=None, quiet=False):
    g = subprocess.run([sys.executable, "tb/pe/gen.py"] + [str(v) for v in (R, C, KMAX, jobs, max(seed, 1))], cwd=ROOT, capture_output=True, text=True)
    if g.returncode:
        print(g.stderr); return False, "generator failed"
    out, err = build_run("tb_pe", "tb/pe/tb_pe.sv", srcs or PE_SRC, dict(R=R, C=C, KMAX=KMAX, RW=math.ceil(math.log2(R)) + 1, CW=math.ceil(math.log2(C)) + 1,
                                                                         KW=math.ceil(math.log2(KMAX)) + 1, SEED=seed))
    if out is None:
        print(err); return False, "build failed"
    line = next((l for l in out.splitlines() if l.startswith("tb_pe:")), "")
    ok = "RESULT: PASS" in out
    if not quiet:
        print(f"pe R={R} C={C} KMAX={KMAX} jobs={jobs} seed={seed}: {line} -> {'PASS' if ok else 'FAIL'}")
        if not ok:
            print("\n".join(l for l in out.splitlines() if l.startswith("ERROR"))[:1500])
    return ok, line


def pe_mutants():
    good = True
    for fname, old, new, what in PE_MUTANTS:
        tmp = tempfile.mkdtemp(); srcs = []
        for s in PE_SRC:
            text = open(os.path.join(ROOT, s)).read()
            if os.path.basename(s) == fname:
                assert old in text, old
                text = text.replace(old, new)
            dst = os.path.join(tmp, os.path.basename(s)); open(dst, "w").write(text); srcs.append(dst)
        hits = []
        for cfg in ((8, 8, 16, 60, 2), (8, 8, 16, 120, 4)):
            ok, line = pe(*cfg, srcs=srcs, quiet=True)
            hits.append((ok, line))
        built = all(l not in ("build failed", "generator failed") for _, l in hits)
        failed = any(not ok for ok, _ in hits)
        expect_fail = "must NOT fail" not in what
        verdict = "detected" if (built and failed and expect_fail) else ("passes (as it should)" if built and not failed and not expect_fail else "MISSED")
        good &= verdict != "MISSED"
        print(f"mutant [{what}]: {verdict}  ({hits[0][1][:100]})")
        shutil.rmtree(tmp)
    return good


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "pe-mutants":
        sys.exit(0 if pe_mutants() else 1)
    if a and a[0] == "pe":
        sys.exit(0 if pe(*[int(v) for v in a[1:6]])[0] else 1)
    if a and a[0] == "mx-mutants":
        sys.exit(0 if mx_mutants() else 1)
    if a and a[0] == "fwd-mutants":
        sys.exit(0 if fwd_mutants() else 1)
    if a and a[0] == "fwd":
        sys.exit(0 if fwd(*[int(v) for v in a[1:4]])[0] else 1)
    if a and a[0] == "sem-mutants":
        sys.exit(0 if sem_mutants() else 1)
    if a and a[0] == "sem":
        sys.exit(0 if sem(*[int(v) for v in a[1:9]])[0] else 1)
    if a and a[0] == "mx":
        sys.exit(0 if mx(*[int(v) for v in a[1:6]])[0] else 1)
    print(__doc__); sys.exit(2)
