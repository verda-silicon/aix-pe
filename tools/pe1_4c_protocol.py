#!/usr/bin/env python3
"""Protocol-level tests of the closed path (PE-1.4 closure, docs/39): DMA contract version 3 on the L1 port contract version 2.

    python3 tools/pe1_4c_protocol.py [scenario ...] [--out results/pe1_4_closure/protocol] [--only-cpp] [--quick] [--waves scenario]

For every hardware point and scenario: a stimulus file is generated here (explicit SplitMix64 state); the C++ driver sim/cpp/v3_sim.cpp and the
SystemVerilog bench sim/sv/protocol/tb_v3.sv replay it on the same top; the two transaction logs must be identical;
model/reference/v3_contract.py checks the log against the contract with its own model of both memories.
The matrix engine is idle; these are protocol scenarios, not workloads. Nothing in results/pe1_4/ is written.
"""
import filecmp, hashlib, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, pe_run as P  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402
from model.reference import v3_contract as VC  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_4_closure", "protocol")
DEV = GP.load(os.path.join(ROOT, "config", "pe14c_dev.yaml"))["rtl"]
POINTS = {
    "closed_dev_pipelined": {},                                                              # eight 1R1W banks, two descriptors issued (config/pe14c_dev.yaml)
    "one_descriptor_at_a_time": dict(DIOQ=1),
    "four_issued_1rw_latency_2": dict(DIOQ=4, L1TP=0, L1RLAT=2, L1NB=4, L1DEPTH=4096),
    "tagged_read_out_narrow_buffers": dict(DOISS=1, L1RB=4, L1WF=4, L1RQ=2, L1WQ=2, L1NB=16, L1DEPTH=1024),
    "two_lanes_one_port": dict(L1NLR=2, L1NLW=2, L1RB=8, L1WF=8, L1NP=1),
}
QUICK = ["closed_dev_pipelined", "four_issued_1rw_latency_2"]


def hexw(b):
    return bytes(b)[::-1].hex()


def scenarios(hw):
    WB, NB, N = hw["L0WB"], hw["L0NB"], hw["L0NB"] * hw["L0DEPTH"]
    lg = NB.bit_length() - 1
    cap = hw["L1NB"] * hw["L1DEPTH"]
    g = SplitMix64(1404)
    rw = lambda: bytes((g.u32() & 0xFF) | 1 for _ in range(WB))                      # no zero byte: a byte that was wrongly zeroed or kept shows
    S = {}
    pre = {a: rw() for a in range(0, 256)}                                           # all of L0 nonzero before the run: destinations and read-out sources
    src = {i: rw() for i in range(0, 260)}                                           # L1 words 0 .. 259: sources of the transfers into L0
    dst0 = {i: rw() for i in range(300, 640)}                                        # L1 words 300 .. 639: destinations of read-outs, nonzero before the run
    L1TOP = 640 * WB

    def add(name, what, I=(), O=(), R=(), W=None, Y=(0, 0, 0, 0), maxcyc=20000, settle=12, legal=True):
        T = ["C 4 0 2 1 3 2 0 1 3 2", f"Z {maxcyc}", f"T {settle} {L1TOP}", "Y " + " ".join(map(str, Y))]
        for p, (lo, hi) in sorted((W or {}).items()): T.append(f"W {p} {lo} {hi}")
        T += [f"M {a} {hexw(w)}" for a, w in sorted(pre.items())] + [f"S {i * WB} {hexw(w)}" for i, w in sorted({**src, **dst0}.items())]
        T += ["I " + " ".join(map(str, i)) for i in I] + ["O " + " ".join(map(str, o)) for o in O] + [f"R {c} {n} {w}" for c, n, w in R]
        S[name] = dict(what=what, text="\n".join(T) + "\n", legal=legal)

    # I: nb base words last glg g0 l1 id      O: nb base words last glg g0 l1 id dep
    I_ = lambda nb, base, words, l1w, ident, last=0, glg=lg, g0=0: (nb, base, words, last, glg, g0, l1w * WB, ident)
    O_ = lambda nb, base, words, l1w, ident, dep=-1, last=0, glg=lg, g0=0: (nb, base, words, last, glg, g0, l1w * WB, ident, dep)
    add("transfers_in_and_out", "legal transfers into L0, some back to back, and read-outs of what they brought (each after the outcome of its transfer)",
        I=[I_(0, 0, 24, 0, 1), I_(0, 32, 40, 24, 2), I_(0, 80, 3, 64, 3), I_(40, 96, 17, 70, 4), I_(40, 128, 1, 90, 5)],
        O=[O_(0, 0, 24, 512, 11, dep=0), O_(0, 32, 40, 540, 12, dep=1), O_(0, 96, 17, 590, 13, dep=3), O_(0, 200, 9, 610, 14)])
    add("regions_of_one_bank", "regions of a single L0 bank (bank group of one): the four lanes of a transfer all ask one bank, so lanes WAIT for their grants in both directions; "
        "completion and source release must still come with the last grant, not before",
        I=[I_(0, 4 * k, 9 + k, 10 * k, 60 + k, glg=0, g0=k % NB, last=(k % 3) * 2) for k in range(4)],
        O=[O_(0, 20 + 4 * k, 9 + k, 512 + 12 * k, 70 + k, glg=0, g0=(k + 1) % NB) for k in range(4)] + [O_(0, 4 * k, 9 + k, 580 + 12 * k, 80 + k, dep=k, glg=0, g0=k % NB) for k in range(4)])
    add("the_whole_l0_in_one_descriptor", "boundary (plan section 3.3): one direction-0 descriptor and one read-out descriptor of the maximum length this L0 allows (all its words); the tables and counters at their limits",
        I=[I_(0, 0, N, 0, 1)], O=[O_(0, 0, N, 300, 2, dep=0)], maxcyc=40000)
    add("partial_last_words_into_nonzero_memory", "every length of a partial last word in both directions; the bytes outside the transfer are nonzero before and must be unchanged after (clause PW-3)",
        I=[I_(0, 8 * k, 3, 4 * k, 20 + k, last=1 + k % (WB - 1)) for k in range(0, 14)] + [I_(0, 150, 1, 100, 60, last=WB - 1)],
        O=[O_(0, 8 * k, 3, 512 + 4 * k, 40 + k, dep=k, last=1 + (k * 3) % (WB - 1)) for k in range(0, 14)])
    ill = [I_(0, 0, 8, 0, 1), I_(0, 16, 0, 8, 2),                                    # ZERO
           (0, 24, 4, 0, lg, 0, 8 * WB + 1, 3),                                      # ALIGN
           (0, 24, 4, WB + 1, lg, 0, 8 * WB, 4),                                     # LAST
           I_(0, 24, 4, cap - 2, 5), I_(0, 24, 4, cap, 6),                           # RANGE: the end, the start beyond the capacity
           (0, 24, 65535, 0, lg, 0, 0xFFFFFFFF - WB + 1, 7),                         # RANGE: the end does not fit in 32 bits (no wrap)
           (0, 24, 4, 0, lg + 1, 0, 12 * WB, 8), (0, 24, 4, 0, lg, 1, 12 * WB, 9), I_(0, N - 2, 4, 12, 10),      # REGION: banks, first bank, the run leaves L0
           I_(0, 32, 8, 16, 11), I_(0, 48, 8, 24, 12)]
    add("illegal_descriptors_into_l0", "one illegal direction-0 descriptor of every kind between legal ones: each refused with its code, nothing of it executed, the legal ones complete", I=ill)
    illo = [O_(0, 0, 8, 512, 1), O_(0, 16, 0, 520, 2), (0, 24, 4, 0, lg, 0, 520 * WB + 3, 3, -1), (0, 24, 4, WB + 2, lg, 0, 520 * WB, 4, -1), O_(0, 24, 4, cap - 1, 5), O_(0, 24, 4, cap + 7, 6),
            (0, 24, 65535, 0, lg, 0, 0xFFFFFFFF - WB + 1, 7, -1), (0, 24, 4, 0, lg + 1, 0, 524 * WB, 8, -1), O_(0, N - 1, 2, 524, 9), O_(0, 32, 8, 528, 10), O_(0, 48, 8, 540, 11)]
    add("illegal_read_out_descriptors", "one illegal read-out descriptor of every kind between legal ones", O=illo)
    add("duplicate_identifiers", "a descriptor with the identifier of one whose outcome is not yet delivered is refused (the outcomes are taken slowly); the same identifier after the outcome is accepted",
        I=[I_(0, 0, 30, 0, 7), I_(0, 40, 4, 30, 7), I_(0, 48, 4, 34, 8), I_(0, 56, 4, 38, 8), I_(400, 64, 4, 42, 7)],
        O=[O_(0, 100, 30, 512, 7), O_(0, 140, 4, 550, 7), O_(0, 148, 4, 556, 9), O_(400, 156, 4, 560, 7)], Y=(1, 60, 1, 70))
    add("outcomes_under_back_pressure", "the outcome channels are taken one cycle in 40: the tables fill, descriptors wait for a place, nothing is lost",
        I=[I_(0, 8 * k, 6, 6 * k, k) for k in range(12)], O=[O_(0, 100 + 8 * k, 6, 512 + 6 * k, 50 + k) for k in range(10)], Y=(1, 40, 1, 40))
    add("window_of_the_pe_port", "port 0 has a window of its own: descriptors outside it are refused by the controllers; the L1 never sees them",
        I=[I_(0, 0, 8, 100, 1), I_(0, 16, 8, 96, 2), I_(0, 32, 8, 104, 3), I_(0, 48, 8, 590, 4)], O=[O_(0, 200, 8, 520, 5), O_(0, 216, 8, 596, 6), O_(0, 232, 8, 112, 7)], W={0: (100, 600)})
    busy_i = [I_(0, 16 * k, 14, 12 * k, 1 + k) for k in range(8)]
    busy_o = [O_(0, 130 + 14 * k, 12, 512 + 14 * k, 31 + k) for k in range(6)]
    again_i = lambda nb: [I_(nb, 16 * k, 14, 12 * k, 1 + k) for k in range(8)]      # the same transfers, the same identifiers
    again_o = lambda nb: [O_(nb, 130 + 14 * k, 12, 512 + 14 * k, 31 + k) for k in range(6)]
    for at in (14, 23, 37):
        add(f"pe_reset_l1_survives_at_{at}", "the PE is reset alone with transfers of both directions in flight: the L1 keeps running, its port is flushed by the handshake, no stale word or acknowledgment reaches the PE; "
            "the same descriptors with the same identifiers are then issued again and complete", I=busy_i + again_i(at + 10), O=busy_o + again_o(at + 10), R=[(at, 3, 1)])
        add(f"l1_reset_pe_survives_at_{at}", "the L1 is reset alone with transfers of both directions in flight: the link aborts, every outstanding descriptor ends ABORTED, committed words stay; "
            "descriptors issued afterwards complete", I=busy_i + again_i(at + 30), O=busy_o + again_o(at + 30), R=[(at, 2, 2)])
    add("both_reset_together", "the common reset with everything in flight", I=busy_i + again_i(40), O=busy_o + again_o(40), R=[(21, 4, 3)])
    many = []
    for r in range(6):
        many += [I_(r * 26, 16 * k, 14, 12 * k, 1 + k) for k in range(8)]
    add("six_pe_resets_same_identifiers", "six resets of the PE in a row, each with the same identifiers in flight: the port's 2-bit epoch wraps; identifier reuse and wraparound are safe because every flush leaves nothing behind",
        I=many + again_i(180), O=sum([[O_(r * 26, 130 + 14 * k, 12, 512 + 14 * k, 31 + k) for k in range(6)] for r in range(6)], []) + again_o(180), R=[(18 + 26 * r, 2, 1) for r in range(6)])
    add("five_l1_resets", "five resets of the L1 alone, the PE aborting and reopening each time", I=many[:40] + again_i(190), O=again_o(190), R=[(18 + 30 * r, 2, 2) for r in range(5)])
    add("l1_reset_during_the_handshake_after_a_pe_reset", "the L1 is reset while the PE, just out of its own reset, is still opening the port",
        I=busy_i + again_i(40), O=busy_o + again_o(40), R=[(20, 2, 1), (23, 2, 2)])
    add("pe_reset_while_outcomes_are_not_taken", "the PE is reset while finished descriptors wait for their outcomes to be taken", I=busy_i + again_i(120), O=busy_o + again_o(120), R=[(70, 2, 1)], Y=(1, 50, 1, 50))
    return S


def build_cpp(cfg, trace=False, overlay=None):
    """overlay: a directory whose files replace the RTL files of the same name (a seeded bug); built in a directory of its own"""
    d = os.path.join(P.BUILD, GP.load(cfg)["name"] + "_v3" + ("_trace" if trace else "") + ("_" + os.path.basename(overlay) if overlay else ""))
    r = subprocess.run(["cmake", "-S", ROOT, "-B", d, f"-DPE_CONFIG={os.path.abspath(cfg)}", "-DPE_TOOL=v3_sim", f"-DPE_TRACE={'ON' if trace else 'OFF'}", f"-DPE_OVERLAY={overlay or ''}"], capture_output=True, text=True)
    if r.returncode == 0:
        r = subprocess.run(["cmake", "--build", d, "-j", "8"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-3500:] + r.stderr[-2500:])
    return os.path.join(d, "v3_sim")


def build_sv(cfg):
    c = GP.load(cfg)
    d = os.path.join(P.BUILD, c["name"] + "_v3", "sv")
    exe, stamp = os.path.join(d, "sim"), os.path.join(d, "stamp")
    srcs = ["sim/sv/protocol/tb_v3.sv", "sim/models/l1_model.sv", "sim/models/l1_sys_traffic.sv", "sim/models/l1_rtl_obs.sv", "sim/models/l1_client_open.sv"] + P.rtl_files() + \
           [l.strip() for l in open(os.path.join(ROOT, "rtl", "interfaces", "files_sim.f")) if l.startswith("rtl/")]
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in srcs + [os.path.relpath(cfg, ROOT)])
    if not (os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest):
        cmd = ["verilator"] + P.SV_FLAGS + ["--unroll-count", "4096", "--unroll-stmts", "1000000", "-DPE_SIM_PROBES", "-DPE_PROTOCOL_MONITORS", "-DPE_L1_MODEL"] + [f"-G{k}={v}" for k, v in GP.generics(c).items()] + \
              ["--Mdir", d, "--top-module", "tb_v3"] + [os.path.join(ROOT, s) for s in srcs] + ["-o", "sim"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("verilator (tb_v3) failed:\n" + "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "%Error" in l or "error:" in l)[-3000:])
        open(stamp, "w").write(" ".join(cmd))
    return exe


def run(points=None, names=None, only_cpp=False, waves=None, out=OUT):
    os.makedirs(out, exist_ok=True)
    rows = []
    for pt, over in POINTS.items():
        if points and pt not in points:
            continue
        hw = dict(DEV, **over)
        cfg = P.config_for(hw)
        S = scenarios(hw)
        work = os.path.join(P.BUILD, "v3", pt)
        shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
        cpp = build_cpp(cfg)
        sv = None if only_cpp else build_sv(cfg)
        first = pt == next(iter(POINTS))
        for name, sc in S.items():
            if names and name not in names:
                continue
            stim = os.path.join(out, f"{name}.stim") if first else os.path.join(work, f"{name}.stim")
            open(stim, "w").write(sc["text"])
            lc, ls = os.path.join(work, f"{name}.cpp.log"), os.path.join(work, f"{name}.sv.log")
            subprocess.run([cpp, "--stim", stim, "--out", lc], capture_output=True, text=True, check=True)
            if waves == name and first:
                subprocess.run([build_cpp(cfg, trace=True), "--stim", stim, "--out", lc + ".w", "--trace", os.path.join(out, f"{name}.fst")], capture_output=True, text=True, check=True)
                assert filecmp.cmp(lc, lc + ".w", shallow=False), "the tracing build gave another log"
            same = None
            if sv:
                r = subprocess.run([sv, f"+stim={stim}", f"+out={ls}"], cwd=ROOT, capture_output=True, text=True)
                same = r.returncode == 0 and os.path.exists(ls) and filecmp.cmp(lc, ls, shallow=False)
            log = open(lc).read().splitlines()
            if first:
                shutil.copy(lc, os.path.join(out, f"{name}.log"))            # the transaction log of the first hardware point is kept with the results
            F = VC.check(sc["text"], log, hw)
            cnt = lambda k, f=None: sum(1 for l in log if l.startswith(k + " ") and (f is None or f(l.split())))
            row = dict(point=pt, scenario=name, what=sc["what"], cycles=int(log[-1].split()[1]), cpp_equals_sv=same, findings=F, passed=not F and same is not False, stimulus_sha256=hashlib.sha256(sc["text"].encode()).hexdigest()[:16],
                       log_sha256=hashlib.sha256(open(lc, "rb").read()).hexdigest()[:16], accepted_in=cnt("iacc"), refused_in=cnt("ierr"), accepted_out=cnt("oacc"), refused_out=cnt("oerr"),
                       outcomes_ok=cnt("iout", lambda p: p[3] == "0") + cnt("oout", lambda p: p[3] == "0"), outcomes_aborted=cnt("iout", lambda p: p[3] == "1") + cnt("oout", lambda p: p[3] == "1"),
                       l0_words_written=cnt("wr"), l1_commits=cnt("cm"), link_aborts=cnt("ab"), resets_pe=cnt("reset", lambda p: p[3] == "1"), resets_l1=cnt("reset", lambda p: p[3] == "2"), resets_both=cnt("reset", lambda p: p[3] == "3"),
                       monitor_violations=sum(int(l.split()[3]) for l in log if l.startswith("PROTO")))
            rows.append(row)
            if not row["passed"]:
                print("FAIL", pt, name, "cpp = sv:", same, F[:3])
    ok = sum(r["passed"] for r in rows)
    tot = lambda k: sum(r[k] for r in rows)
    print(f"{len(rows)} protocol runs of the closed path ({len({r['point'] for r in rows})} hardware points, {len({r['scenario'] for r in rows})} scenarios): {ok} pass" + ("" if only_cpp else f", C++ and SV logs identical in {sum(r['cpp_equals_sv'] is True for r in rows)}") +
          f"; refused {tot('refused_in') + tot('refused_out')}, outcomes OK {tot('outcomes_ok')}, ABORTED {tot('outcomes_aborted')}, resets PE / L1 / both {tot('resets_pe')} / {tot('resets_l1')} / {tot('resets_both')}, link aborts {tot('link_aborts')}")
    json.dump(dict(evidence="RTL-SIMULATED" + ("" if only_cpp else " in two benches") + "; logs checked by model/reference/v3_contract.py (DMA contract version 3, L1 port contract version 2, docs/39)",
                   points={k: dict(DEV, **v) for k, v in POINTS.items()}, runs=len(rows), passed=ok, rows=rows), open(os.path.join(out, "protocol.json"), "w"), indent=1)
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else OUT
    waves = a[a.index("--waves") + 1] if "--waves" in a else None
    names = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--out", "--waves"))]
    rows = run(points=QUICK if "--quick" in a else None, names=names or None, only_cpp="--only-cpp" in a, waves=waves, out=out)
    sys.exit(0 if rows and all(r["passed"] for r in rows) else 1)
