#!/usr/bin/env python3
"""Protocol-level tests of the bidirectional DMA (PE-1.3, docs/25, docs/18): `make pe1_3` step `protocol`, tests/protocol/test_bidir.py.

    python3 tools/bidir.py [scenario ...] [--out results/pe1_3/protocol] [--only-cpp] [--quick] [--waves scenario]

For every hardware point and scenario: a stimulus file is generated here (explicit SplitMix64 state); the C++ driver sim/cpp/bidir_sim.cpp and
the SystemVerilog bench sim/sv/protocol/tb_bidir.sv replay it on the same top (with the behavioural L1 model on both links); the two
transaction logs must be identical; model/reference/bidir_contract.py checks the log against contract version 2 and the functional
reference of the L0 and L1 images.
"""
import filecmp, hashlib, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, pe_run as P  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402
from model.reference import bidir_contract as BC  # noqa: E402
from model.reference import dma_descriptor_v2 as DV  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_3", "protocol")
DEV = GP.load(os.path.join(ROOT, "config", "pe13_dev.yaml"))["rtl"]
# hardware points: the development point (ordered issue, R3), then one change each
POINTS = {
    "ordered_r3": {},
    "tagged_r3_fifo8": dict(DOISS=1, DOEGQ=8),
    "ordered_r1_lat2": dict(L0RPOL=1, L0RLAT=2),
    "tagged_r0_b8": dict(DOISS=1, L0RPOL=0, L0NB=8, L0DEPTH=32),
    "ordered_r2_lat4_2lanes": dict(L0RPOL=2, L0RLAT=4, L0RB=8, DONL=2, DONO=2, DORW=8),
}
QUICK = ["ordered_r3", "tagged_r3_fifo8"]
LDEF = dict(rlat=2, wlat=2, klat=1, clat=1, iw=4, ew=4, cw=4, shared=0, sw=4, rmax=4, wmax=4, wfifo=64, credit=0, cred=16, ion=0, iper=0, ithr=0, iseed=1, eon=0, eper=0, ethr=0, eseed=1, estall_at=0, estall_len=0, flush=1, top=8192, settle=8)


def hexw(b):
    return bytes(b)[::-1].hex()


def scenarios(hw):
    WB, NB, N = hw["L0WB"], hw["L0NB"], hw["L0NB"] * hw["L0DEPTH"]
    lg, NO = NB.bit_length() - 1, hw["DONO"]
    g = SplitMix64(1303)
    rw = lambda: bytes(g.u32() & 0xFF for _ in range(WB))
    S = {}
    pre = [(a, rw()) for a in range(96, 176)] + [(a, rw()) for a in range(224, 256)]      # read-out sources and vector sources: in L0 before the run
    src = [rw() for _ in range(96)]                                                        # the L1 words the transfers into L0 bring

    def add(name, what, epochs, levels=(4, 0, 2, 1, 3, 2, 0, 1, 3, 2), maxcyc=30000, expect=None, **l1):
        Lc = dict(LDEF, **l1)
        Lc["ew"], Lc["iw"] = min(Lc["ew"], NO), min(Lc["iw"], hw["INGNI"])      # a link is never wider than its port
        T = ["C " + " ".join(map(str, levels)), f"Z {maxcyc}", "L " + " ".join(str(Lc[k]) for k in LDEF)]
        T += [f"M {a} {hexw(w)}" for a, w in pre] + [f"S {i * WB} {hexw(w)}" for i, w in enumerate(src)]
        for ep in epochs:
            T.append("E")
            # every descriptor goes through the version-2 record (spec/dma_descriptor_v2.yaml): packed to 128 bits, unpacked, and the engine's port values taken from it
            for d in ep.get("D", []):
                q = DV.ports(DV.unpack(DV.pack(dict(transfer_direction=0, source_memory_space=1, destination_memory_space=0, l0_address=d[1], transfer_length=d[2], region_glg=d[3], region_g0=d[4], l1_address=d[5]))))
                T.append(f"D {d[0]} {q['dt_base']} {q['dt_words']} {q['dt_glg']} {q['dt_g0']} {q['l1_read_address']}")
            for o in ep.get("O", []):
                q = DV.ports(DV.unpack(DV.pack(dict(transfer_direction=1, source_memory_space=0, destination_memory_space=1, l0_address=o[1], transfer_length=o[2], last_word_bytes=o[3], region_glg=o[4], region_g0=o[5], l1_address=o[6], descriptor_id=o[7]))))
                T.append(f"O {o[0]} {q['ot_base']} {q['ot_words']} {q['ot_last']} {q['ot_glg']} {q['ot_g0']} {q['ot_l1']} {q['ot_id']} {o[8]}")
            T += [f"X {x[0]} {x[1]} {hexw(x[2])}" for x in ep.get("X", [])]
            T += ["G " + " ".join(map(str, q)) for q in ep.get("G", [])]
            if ep.get("B"):
                T.append("B " + " ".join(map(str, ep["B"])))
            if ep.get("reset"):
                T.append(f"R {ep['reset'][0]} {ep['reset'][1]}")
        S[name] = dict(what=what, text="\n".join(T) + "\n", expect=expect or {})

    D = lambda nb, base, words, l1w, glg=lg, g0=0: (nb, base, words, glg, g0, l1w * WB)                              # l1w: first source word in L1
    O = lambda i, nb, base, words, last=0, glg=lg, g0=0, dep=-1, l1=None: (nb, base, words, last, glg, g0, 4096 + (i * 256 if l1 is None else l1), i, dep)
    X = lambda n, at=2: [(at + i, 192 + (i * 5) % 32, rw()) for i in range(n)]
    rdops = [(10, 1, 224, 0, 0, 16, 0, -1), (10, 3, 224, 240, 0, 16, 1, -1)]                                          # vector operations that only read (reductions)
    beats = (5, 40, min(3, hw["BW"] * 2 // WB), 1, 176, 16, 3)
    add("dma_in_only", "three transfers from L1 into L0", [dict(D=[D(0, 0, 32, 0), D(0, 32, 24, 32), D(20, 64, 9, 56)])])
    add("dma_out_only", "three read-out descriptors of static L0 regions", [dict(O=[O(0, 0, 96, 32), O(1, 0, 128, 24), O(2, 30, 152, 9)])])
    add("concurrent_in_and_out", "transfers into L0 and read-out of other regions at the same time", [dict(D=[D(0, 0, 40, 0), D(0, 48, 40, 40)], O=[O(0, 0, 96, 40), O(1, 0, 136, 40)])])
    add("short_and_long", "descriptors of 1, 2, 37, 3, 1 and 20 words back to back in both directions", [dict(D=[D(0, 0, 1, 0), D(0, 4, 2, 1), D(0, 8, 37, 3), D(0, 48, 3, 40), D(0, 52, 1, 43), D(0, 56, 20, 44)],
        O=[O(0, 0, 96, 1), O(1, 0, 97, 2), O(2, 0, 99, 37), O(3, 0, 136, 3), O(4, 0, 139, 1), O(5, 0, 140, 20)])])
    add("partial_final_word", "read-out lengths that end inside a word (1, 3 and all but one valid bytes) and final beats that are not full", [dict(O=[O(0, 0, 96, 5, last=1), O(1, 0, 104, 7, last=3), O(2, 0, 112, 1, last=WB - 1), O(3, 0, 120, 6, last=WB)])])
    add("producer_consumer_chain", "L1 to L0 to L1: each read-out waits for the completion of the transfer that fills its region (MO5)", [dict(D=[D(0, 0, 24, 0), D(0, 32, 24, 24), D(0, 64, 16, 48)],
        O=[O(0, 0, 0, 24, dep=0), O(1, 0, 32, 24, dep=1), O(2, 0, 64, 16, dep=2)])])
    add("bank_conflicts", "ADVERSARIAL: the read-out reads one bank only, the operand reader, the vector client, the DMA and the external writer use the same banks",
        [dict(D=[D(0, 0, hw["L0DEPTH"] // 4, 0, glg=0, g0=NB - 1)], O=[O(0, 0, 96 // NB, 80 // NB, glg=0, g0=NB - 1, l1=0), O(1, 0, 48, 12, glg=max(lg - 1, 0), g0=0, l1=512)], X=X(30), G=rdops,
              B=(2, 60, min(3, hw["BW"] * 2 // WB), 0, 176, 4, 0))])
    add("matrix_and_vector_readers", "read-out while the operand reader and the vector client read: three read clients at every bank", [dict(O=[O(0, 0, 96, 64), O(1, 0, 160, 16)], G=rdops * 2, B=beats)])
    add("everything_at_once", "both DMA directions, operand reader beats, vector reads, external writes", [dict(D=[D(0, 0, 40, 0), D(10, 48, 32, 40)], O=[O(0, 0, 96, 48), O(1, 5, 144, 30, last=WB // 2)], X=X(24), G=rdops, B=beats)])
    add("destination_backpressure", "the destination takes words in 3 of every 11 cycles and stalls for 300 cycles", [dict(O=[O(0, 0, 96, 60), O(1, 0, 156, 20)], B=beats)], eon=3, eper=11, estall_at=60, estall_len=300)
    add("destination_random", "seeded random destination availability and a receive FIFO of 5 words that commits one word per cycle after 9 cycles", [dict(O=[O(0, 0, 96, 50), O(1, 0, 146, 30)], D=[D(0, 0, 40, 0)])],
        ethr=150, eseed=0x51ED, wfifo=5, cw=1, wlat=9, klat=4)
    add("slow_l1", "L1 latencies of 32 cycles in both directions and one outstanding request each way", [dict(D=[D(0, 0, 12, 0), D(0, 16, 12, 12), D(0, 32, 12, 24)], O=[O(i, 0, 96 + 8 * i, 7) for i in range(6)])],
        rlat=32, wlat=32, klat=32, rmax=1, wmax=1, maxcyc=60000)
    add("narrow_links", "one word per cycle in each direction", [dict(D=[D(0, 0, 40, 0)], O=[O(0, 0, 96, 40)])], levels=(1, 0, 2, 1, 3, 2, 0, 1, 3, 2), iw=1, ew=1)
    add("shared_link", "one link of two words per cycle shared by the two directions", [dict(D=[D(0, 0, 48, 0), D(0, 48, 40, 48)], O=[O(0, 0, 96, 48), O(1, 0, 144, 30)])], shared=1, sw=2)
    add("ingress_credits_and_bursts", "L1 sends against credits that return after 6 cycles, in windows of 5 of every 17 cycles", [dict(D=[D(0, 0, 48, 0), D(0, 48, 40, 48)], O=[O(0, 0, 96, 48)], X=X(16))], credit=1, cred=hw["INGQ"], clat=6, ion=5, iper=17)
    add("refused_descriptors", "read-out descriptors with no words, an illegal region, a run that leaves L0, too many valid bytes: refused, nothing moved, no completion; the legal ones between them complete",
        [dict(O=[O(0, 0, 96, 4), O(1, 0, 96, 0), O(2, 0, 96, 4, glg=lg + 1), O(3, 0, N - 2, 8), O(4, 0, 104, 6), O(5, 0, 96, 3, glg=0, g0=NB), O(6, 0, 112, 2, last=WB + 1), O(7, 0, 120, 5)])])
    add("queue_backpressure", "ten descriptors per direction offered at once: the descriptor queues and the limit of started descriptors hold them", [dict(D=[D(0, 8 * i, 6, 6 * i) for i in range(10)], O=[O(i, 0, 96 + 8 * i, 7) for i in range(10)])], wlat=12, klat=6)
    ep0 = dict(D=[D(0, 0, 40, 0)], O=[O(0, 0, 96, 60), O(1, 0, 156, 16)], reset=(36, 3))
    add("reset_during_transfers", "a reset in the middle of both transfers: nothing completes, nothing in flight survives; both are issued again and complete (L1 flushes with the PE: the contract)",
        [ep0, dict(D=[D(8, 0, 40, 0)], O=[O(0, 8, 96, 60), O(1, 8, 156, 16)])], wlat=6, klat=3)
    add("reset_stale_acknowledgment", "NOT A LEGAL L1: it keeps committing and acknowledging across the reset of the PE. The acknowledgment of the old epoch must be ignored; the descriptors issued again complete on their own acknowledgments",
        [dict(O=[O(0, 0, 96, 12), O(1, 0, 112, 30)], reset=(30, 2)), dict(O=[O(0, 0, 96, 12), O(1, 0, 112, 30)])], wlat=20, klat=8, flush=0, expect=dict(ignored_acks=True), settle=60)
    add("write_into_read_out_region", "NOT A LEGAL SCHEDULE: the external writer rewrites words a read-out descriptor is reading. The checker must report it; the data moved are not checked",
        [dict(O=[O(0, 0, 192, 32)], X=[(2 + i, 192 + i, rw()) for i in range(32)])], expect=dict(hazards=True, skip_data=True))
    return S


def build_cpp(cfg, trace=False):
    d = os.path.join(P.BUILD, GP.load(cfg)["name"] + "_bidir" + ("_trace" if trace else ""))
    r = subprocess.run(["cmake", "-S", ROOT, "-B", d, f"-DPE_CONFIG={os.path.abspath(cfg)}", "-DPE_TOOL=bidir_sim", f"-DPE_TRACE={'ON' if trace else 'OFF'}"], capture_output=True, text=True)
    if r.returncode == 0:
        r = subprocess.run(["cmake", "--build", d, "-j", "8"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-2500:] + r.stderr[-2500:])
    return os.path.join(d, "bidir_sim")


def build_sv(cfg):
    c = GP.load(cfg)
    d = os.path.join(P.BUILD, c["name"] + "_bidir", "sv")
    exe, stamp = os.path.join(d, "sim"), os.path.join(d, "stamp")
    srcs = ["sim/sv/protocol/tb_bidir.sv", "sim/models/l1_model.sv", "sim/models/l1_sys_traffic.sv", "sim/models/l1_rtl_obs.sv", "sim/models/l1_client_open.sv"] + P.rtl_files() + [l.strip() for l in open(os.path.join(ROOT, "rtl", "interfaces", "files_sim.f")) if l.startswith("rtl/")]
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in srcs + [os.path.relpath(cfg, ROOT)])
    if not (os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest):
        cmd = ["verilator"] + P.SV_FLAGS + ["--unroll-count", "4096", "--unroll-stmts", "1000000", "-DPE_SIM_PROBES", "-DPE_PROTOCOL_MONITORS", "-DPE_L1_MODEL"] + [f"-G{k}={v}" for k, v in GP.generics(c).items() if k not in GP.CLOSURE] + \
              ["--Mdir", d, "--top-module", "tb_bidir"] + [os.path.join(ROOT, s) for s in srcs] + ["-o", "sim"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("verilator (tb_bidir) failed:\n" + "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "%Error" in l or "error:" in l)[-3000:])
        open(stamp, "w").write(" ".join(cmd))
    return exe


def run(points=None, names=None, only_cpp=False, waves=None, out=OUT):
    os.makedirs(out, exist_ok=True)
    res, rows = {}, []
    for pt, over in POINTS.items():
        if points and pt not in points:
            continue
        hw = dict(DEV, **over)
        cfg = P.config_for(hw)
        S = scenarios(hw)
        work = os.path.join(P.BUILD, "bidir", pt)
        shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
        cpp = build_cpp(cfg)
        sv = None if only_cpp else build_sv(cfg)
        for name, sc in S.items():
            if names and name not in names:
                continue
            stim = os.path.join(out, f"{name}.stim") if pt == "ordered_r3" else os.path.join(work, f"{name}.stim")
            open(stim, "w").write(sc["text"])
            lc, ls = os.path.join(work, f"{name}.cpp.log"), os.path.join(work, f"{name}.sv.log")
            subprocess.run([cpp, "--stim", stim, "--out", lc], capture_output=True, text=True, check=True)
            if waves == name and pt == "ordered_r3":
                subprocess.run([build_cpp(cfg, trace=True), "--stim", stim, "--out", lc + ".w", "--trace", os.path.join(out, f"{name}.fst")], capture_output=True, text=True, check=True)
                assert filecmp.cmp(lc, lc + ".w", shallow=False), "the tracing build gave another log"
            same = None
            if sv:
                r = subprocess.run([sv, f"+stim={stim}", f"+out={ls}"], cwd=ROOT, capture_output=True, text=True)
                same = r.returncode == 0 and os.path.exists(ls) and filecmp.cmp(lc, ls, shallow=False)
            log = open(lc).read().splitlines()
            F = BC.check(sc["text"], log, hw, sc["expect"])
            cnt = lambda k: sum(1 for l in log if l.startswith(k + " "))
            row = dict(point=pt, scenario=name, what=sc["what"], cycles=int(log[-1].split()[1]), cpp_equals_sv=same, findings=F, passed=not F and same is not False, stimulus_sha256=hashlib.sha256(sc["text"].encode()).hexdigest()[:16],
                       log_sha256=hashlib.sha256(open(lc, "rb").read()).hexdigest()[:16], words_in=sum(int(l.split()[2]) for l in log if l.startswith("ltake ")), words_out=cnt("ew"), l1_commits=cnt("cm"), completions_in=cnt("ddone"),
                       completions_out=cnt("odone"), refused=cnt("oerr"), ignored_acknowledgments=cnt("kign"), resets=cnt("reset"), stored_plus_reserved_max=next(int(l.split()[1]) for l in log if l.startswith("RSV ")),
                       monitor_violations=sum(int(l.split()[3]) for l in log if l.startswith("PROTO")), legal=not (sc["expect"].get("hazards") or sc["expect"].get("ignored_acks")))
            rows.append(row)
            if not row["passed"]:
                print("FAIL", pt, name, same, F[:3])
    ok = sum(r["passed"] for r in rows)
    print(f"{len(rows)} protocol runs ({len({r['point'] for r in rows})} hardware points, {len({r['scenario'] for r in rows})} scenarios): {ok} pass" + ("" if only_cpp else f", C++ and SV logs identical in {sum(r['cpp_equals_sv'] is True for r in rows)}"))
    json.dump(dict(evidence="RTL-SIMULATED in two benches; logs checked by the reference of contract version 2", points={k: dict(DEV, **v) for k, v in POINTS.items()}, runs=len(rows), passed=ok, rows=rows), open(os.path.join(out, "protocol.json"), "w"), indent=1)
    return rows


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else OUT
    waves = a[a.index("--waves") + 1] if "--waves" in a else None
    names = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--out", "--waves"))]
    rows = run(points=QUICK if "--quick" in a else None, names=names or None, only_cpp="--only-cpp" in a, waves=waves, out=out)
    sys.exit(0 if all(r["passed"] for r in rows) else 1)
