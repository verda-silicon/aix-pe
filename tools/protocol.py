#!/usr/bin/env python3
"""Protocol-level tests of the memory interface contract (docs/18_protocol_verification.md).

    python3 tools/protocol.py [scenario ...] [--config config/proto.yaml] [--only-cpp] [--waves scenario]
        -> results/pe1_1/protocol/protocol.json, <scenario>.stim (the stimulus, with its SHA-256 in the JSON)

For every scenario: a stimulus file is generated here (explicit SplitMix64 state, no library generator); the C++ driver sim/cpp/proto_sim.cpp
and the SystemVerilog bench sim/sv/protocol/tb_proto.sv replay it on the same hardware point; the two transaction logs must be identical;
model/reference/memory_contract.py checks the log against the contract (acceptance, commit, completion, ordering, final memory, link width,
same-address collisions, the RTL monitors).
"""
import filecmp, hashlib, json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, pe_run as P  # noqa: E402
from fwd_stimulus import SplitMix64  # noqa: E402
from model.reference import memory_contract as MC  # noqa: E402

OUT = os.path.join(ROOT, "results", "pe1_1", "protocol")


def word(g, WB):
    return "".join(f"{g.u32() & 0xFF:02x}" for _ in range(WB))


def scenarios(hw):
    """name -> (what, stimulus lines, expectations). Addresses: DMA regions from word 0, external writes from half the memory, vector results in the last quarter."""
    WB, NB, N = hw["L0WB"], hw["L0NB"], hw["L0NB"] * hw["L0DEPTH"]
    lg, W4 = NB.bit_length() - 1, hw["INGNI"]
    S = {}

    def add(name, what, epochs, lkpw=W4, levels=(0, 2, 1, 3), vl=2, maxcyc=20000, **exp):
        L = [f"C {lkpw} {levels[0]} {levels[1]} {levels[2]} {levels[3]} {vl}", f"Z {maxcyc}"]
        for ep in epochs:
            L.append("E"); L.append(f"P {len(ep['pat'])} " + " ".join(map(str, ep["pat"])))
            L += [f"D {d[0]} {d[1]} {d[2]} {d[3]} {d[4]}" for d in ep.get("D", [])] + [f"W {w}" for w in ep.get("W", [])] + [f"X {x[0]} {x[1]} {x[2]}" for x in ep.get("X", [])]
            L += [f"G {' '.join(map(str, g if len(g) == 8 else tuple(g) + (-1,)))}" for g in ep.get("G", [])]
            if ep.get("reset"):
                L.append(f"R {ep['reset'][0]} {ep['reset'][1]}")
        S[name] = dict(what=what, text="\n".join(L) + "\n", expect=exp)

    g = SplitMix64(2026)
    words = lambda n: [word(g, WB) for _ in range(n)]
    full = lambda d: [(0, 0, d, lg, 0)]
    add("continuous_transfer", "one descriptor, the link offers its full width every cycle", [dict(pat=[W4], D=full(48), W=words(48))])
    add("single_beat_transfers", "eight descriptors of one word each, a word offered every third cycle", [dict(pat=[1, 0, 0], D=[(0, 8 * i, 1, lg, 0) for i in range(8)], W=words(8))])
    add("multi_beat_partial_final_beat", "37 words on a link of 4 words per cycle: nine full beats and a final beat of one word", [dict(pat=[W4], D=full(37), W=words(37))])
    add("width_limited_link", "the same transfer on a link limited to one and to two words per cycle (cfg_pw below the port width)", [dict(pat=[W4], D=full(40), W=words(40))], lkpw=2)
    add("randomized_backpressure", "random offers of 0 to 4 words; the external writer writes into the same banks, the vector client reads and writes: the DMA's lanes wait for grants",
        [dict(pat=MC.PhysicalLink(W4, "random", draws=[g.u32() for _ in range(64)]).pattern(64), D=[(0, 0, 40, lg, 0), (0, 40, 24, lg, 0)], W=words(64), X=[(2 + i, N // 2 + (i * 5) % 32, word(g, WB)) for i in range(40)],
              G=[(60, 7, 0, 16, 3 * N // 4, 16, 0), (60, 5, 8, 0, 3 * N // 4 + 16, 16, 1)])])
    add("long_stall", "the link offers nothing for 200 cycles in the middle of a transfer", [dict(pat=[W4] * 4 + [0] * 200 + [W4] * 52, D=full(40), W=words(40))])
    add("back_to_back_descriptors", "six descriptors offered at once: the descriptor channel is backpressured by the DMA's queue and each offer is held",
        [dict(pat=[W4], D=[(0, 12 * i, 12, lg, 0) for i in range(6)], W=words(72))])
    add("address_boundaries", "a transfer that ends on the last word of L0, and regions of one bank and of half the banks",
        [dict(pat=[W4], D=[(0, N - 16, 16, lg, 0), (0, 0, 8, 0, 1), (0, 0, 12, lg - 1, NB // 2)], W=words(36))])
    add("same_bank_conflicts", "the DMA, the external writer and the vector client all write into bank 1; one write per bank and cycle",
        [dict(pat=[W4], D=[(0, 0, 24, 0, 1)], W=words(24), X=[(1 + i, NB * (hw["L0DEPTH"] // 2 + i % (hw["L0DEPTH"] // 2)) + 1, word(g, WB)) for i in range(20)], G=[(40, 12, 0, 0, NB * 8 + 0, 8, 0)])], levels=(0, 1, 1, 1))
    add("concurrent_refill_and_vector_traffic", "refill of one region while the vector client reads another and writes a third", [dict(pat=[2], D=[(0, 0, 32, lg, 0), (40, 64, 32, lg, 0)], W=words(64),
        G=[(45, 7, 0, 16, 3 * N // 4, 16, 1), (45, 5, 4, 0, 3 * N // 4 + 16, 16, 0), (150, 7, 64, 80, 3 * N // 4 + 32, 16, 0)])])
    add("dependent_consumer_release", "a vector operation that depends on a refill: it is offered only after the descriptor completed, reads the region from the next cycle on and gets the new data (read after write, MO2, MO5)",
        [dict(pat=[1, 0, 2], D=[(0, 0, 32, lg, 0), (0, 64, 8, lg, 0)], W=words(40), G=[(0, 5, 0, 0, 3 * N // 4, 32, 1, 0), (0, 5, 64, 0, 3 * N // 4 + 32, 8, 0, 1)])])
    add("same_address_hazard", "NOT A LEGAL SCHEDULE: the external writer rewrites words the vector client is reading at the same time. The contract leaves the data read undefined; the checker must report the collisions",
        [dict(pat=[W4], D=full(32), W=words(32), X=[(8 + i, (i * 2) % 32, word(g, WB)) for i in range(96)], G=[(0, 1, 0, 0, 0, 32, 0, 0), (0, 1, 0, 0, 0, 32, 0, 0), (0, 1, 0, 0, 0, 32, 0, 0)])], vl=1, expect_hazards=True)
    add("completion_ordering", "descriptors of 1, 20, 2 and 9 words: completions in acceptance order, each with its last commit", [dict(pat=[3, 1, 0, 4], D=[(0, 0, 1, lg, 0), (0, 16, 20, lg, 0), (0, 48, 2, lg, 0), (0, 64, 9, lg, 0)], W=words(32))])
    add("reset_during_idle", "a reset with nothing in flight, then a transfer", [dict(pat=[W4], reset=(20, 3)), dict(pat=[W4], D=[(30, 0, 24, lg, 0)], W=words(24))])
    add("reset_during_active_transfer", "a reset in the middle of a transfer: the descriptor is lost without completion, committed words stay; the transfer is issued again and completes",
        [dict(pat=[2], D=[(0, 0, 40, lg, 0), (0, 64, 16, lg, 0)], W=words(56), reset=(14, 2)), dict(pat=[W4], D=[(20, 0, 40, lg, 0), (20, 64, 16, lg, 0)], W=words(56))], expect_reset_loss=True)
    add("sender_exceeds_width", "NOT A LEGAL SENDER: it offers four words per cycle on a link configured for two. The ingress must accept two and lose nothing; the checker must report the sender",
        [dict(pat=[W4], D=full(40), W=words(40))], lkpw=2, expect_sender_over_width=True)
    S["width_limited_link"]["text"] = S["width_limited_link"]["text"].replace(f"P 1 {W4}", "P 1 2")
    return S


def build_cpp(cfg, trace=False):
    d = os.path.join(P.BUILD, GP.load(cfg)["name"] + "_proto" + ("_trace" if trace else ""))
    r = subprocess.run(["cmake", "-S", ROOT, "-B", d, f"-DPE_CONFIG={os.path.abspath(cfg)}", "-DPE_TOOL=proto_sim", f"-DPE_TRACE={'ON' if trace else 'OFF'}"], capture_output=True, text=True)
    if r.returncode == 0:
        r = subprocess.run(["cmake", "--build", d, "-j", "8"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stdout[-2000:] + r.stderr[-2000:])
    return os.path.join(d, "proto_sim")


def build_sv(cfg):
    c = GP.load(cfg)
    d = os.path.join(P.BUILD, c["name"] + "_proto", "sv")
    exe = os.path.join(d, "sim")
    srcs = ["sim/sv/protocol/tb_proto.sv"] + P.rtl_files() + [l.strip() for l in open(os.path.join(ROOT, "rtl", "interfaces", "files_sim.f")) if l.startswith("rtl/")]
    stamp = os.path.join(d, "stamp")
    newest = max(os.path.getmtime(os.path.join(ROOT, s)) for s in srcs + [os.path.relpath(cfg, ROOT)])
    if not (os.path.exists(exe) and os.path.exists(stamp) and os.path.getmtime(stamp) >= newest):
        cmd = ["verilator"] + P.SV_FLAGS + ["--unroll-count", "4096", "--unroll-stmts", "1000000", "-DPE_SIM_PROBES", "-DPE_PROTOCOL_MONITORS"] + [f"-G{k}={v}" for k, v in GP.generics(c).items() if not k.startswith("L1") and k not in GP.CLOSURE] + ["--Mdir", d, "--top-module", "tb_proto"] + srcs + ["-o", "sim"]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("verilator (tb_proto) failed:\n" + r.stdout[-2500:] + r.stderr[-2500:])
        open(stamp, "w").write(" ".join(cmd))
    return exe


def run(cfg, names=None, only_cpp=False, waves=None, out=OUT):
    hw = GP.load(cfg)["rtl"]
    S = scenarios(hw)
    os.makedirs(out, exist_ok=True)
    work = os.path.join(P.BUILD, "protocol", GP.load(cfg)["name"])
    shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    cpp = build_cpp(cfg)
    sv = None if only_cpp else build_sv(cfg)
    res = {}
    for name, sc in S.items():
        if names and name not in names:
            continue
        stim = os.path.join(out, f"{name}.stim") if GP.load(cfg)["name"] == "proto" else os.path.join(work, f"{name}.stim")
        open(stim, "w").write(sc["text"])
        lc, ls = os.path.join(work, f"{name}.cpp.log"), os.path.join(work, f"{name}.sv.log")
        subprocess.run([cpp, "--stim", stim, "--out", lc], capture_output=True, text=True, check=True)
        if waves == name:
            subprocess.run([build_cpp(cfg, trace=True), "--stim", stim, "--out", lc + ".w", "--trace", os.path.join(out, f"{name}.fst")], capture_output=True, text=True, check=True)
            assert filecmp.cmp(lc, lc + ".w", shallow=False), "the tracing build gave another log"
        same = None
        if sv:
            subprocess.run([sv, f"+stim={stim}", f"+out={ls}"], capture_output=True, text=True, cwd=ROOT, check=True)
            same = filecmp.cmp(lc, ls, shallow=False)
        ex = sc["expect"]
        chk = MC.check_log(stim, lc, hw, expect_hazards=ex.get("expect_hazards", False), expect_sender_over_width=ex.get("expect_sender_over_width", False))
        ok = chk["passed"] and same is not False
        if ex.get("expect_hazards"):
            ok = ok and chk["hazards"] > 0                          # the collisions must be seen
        if ex.get("expect_reset_loss"):
            ok = ok and chk["resets"] == 1 and chk["descriptors_accepted"] > chk["descriptors_completed"]      # a descriptor was lost by the reset, without completion
        if ex.get("expect_sender_over_width"):
            ok = ok and chk["sender_over_width"] and chk["max_link_words_per_cycle"] <= 2
        res[name] = dict(what=sc["what"], stimulus_sha256=hashlib.sha256(sc["text"].encode()).hexdigest(), log_sha256=hashlib.sha256(open(lc, "rb").read()).hexdigest(), cpp_and_sv_logs_identical=same,
                         negative_test=bool(ex.get("expect_hazards") or ex.get("expect_sender_over_width")), **dict(chk, passed=bool(ok)))
        print(f"{name:38s} {'PASS' if ok else 'FAIL'}  C++ = SV: {same}  desc {chk['descriptors_completed']}/{chk['descriptors_accepted']} words {chk['dma_words_committed']} link max {chk['max_link_words_per_cycle']}/cycle hazards {chk['hazards']} resets {chk['resets']}"
              f"  {'; '.join(chk['violations'])[:160]}", flush=True)
    return res


def artifacts(name, cfg, outdir, waves=False):
    """the artifact set of one protocol scenario (C++ bench), from its transaction log: results/pe1_1/<experiment>/ (docs/18)"""
    import csv, gzip
    hw = GP.load(cfg)["rtl"]
    sc = scenarios(hw)[name]
    os.makedirs(outdir, exist_ok=True)
    stim, log = os.path.join(outdir, "stimulus.stim"), os.path.join(outdir, "simulation.log")
    open(stim, "w").write(sc["text"])
    cmd = [build_cpp(cfg), "--stim", stim, "--out", log]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    if waves:
        subprocess.run([build_cpp(cfg, trace=True), "--stim", stim, "--out", log + ".w", "--trace", os.path.join(outdir, "waveform.fst")], capture_output=True, text=True, check=True)
        assert filecmp.cmp(log, log + ".w", shallow=False); os.remove(log + ".w")
    ex = sc["expect"]
    chk = MC.check_log(stim, log, hw, expect_hazards=ex.get("expect_hazards", False), expect_sender_over_width=ex.get("expect_sender_over_width", False))
    shutil.copy(cfg, os.path.join(outdir, "config.yaml"))
    ev = [l.split() for l in open(log) if l.split()[0] not in ("M", "PROTO", "end")]
    from protocol_names import CHANNELS
    proto = {CHANNELS[int(f[1])]: dict(count=int(f[2]), violations=int(f[3])) for f in (l.split() for l in open(log)) if f[0] == "PROTO"}
    # transactions: one record per DMA descriptor with the cycles of its contract events, one per committed word
    cfg_, E = MC.parse_stimulus(stim)
    T, cur, e, acc, woff = [], [], 0, {}, 0
    commits, done = {}, {}
    order = []
    for f in ev:
        c = int(f[1])
        if f[0] == "reset":
            for d in order:
                d["lost_by_reset"] = d["completion_cycle"] is None
            order = []; e += 1
        elif f[0] == "dacc":
            d = E[e]["D"][int(f[2])]
            rec = dict(kind="dma_descriptor", epoch=e, descriptor_id=int(f[2]), words=d["words"], destination=d["base"], region_glg=d["glg"], region_g0=d["g0"], offered_from_cycle=d["nb"], acceptance_cycle=c, first_commit_cycle=None, last_commit_cycle=None,
                       completion_cycle=None, visible_from_cycle=None, words_committed=0, lost_by_reset=False)
            T.append(rec); order.append(rec)
        elif f[0] == "wr" and int(f[2]) == 1:
            rec = next((d for d in order if d["completion_cycle"] is None), None)
            if rec:
                rec["first_commit_cycle"] = rec["first_commit_cycle"] or c; rec["last_commit_cycle"] = c; rec["words_committed"] += 1
        elif f[0] == "ddone":
            rec = next((d for d in order if d["completion_cycle"] is None), None)
            if rec:
                rec["completion_cycle"] = c; rec["visible_from_cycle"] = c + 1
    W = [dict(kind="l0_write_commit", cycle=int(f[1]), client=["result_writer", "dma", "vector_client", "external_writer"][int(f[2])], word_address=int(f[3]), data=f[4], mask=f[5]) for f in ev if f[0] == "wr"]
    with gzip.GzipFile(os.path.join(outdir, "transactions.jsonl.gz"), "wb", mtime=0) as g:
        for r in T + W:
            g.write((json.dumps(r, separators=(",", ":")) + "\n").encode())
    names = dict(dacc="dma_descriptor_accepted", ltake="link_beat_accepted", dtake="dma_words_taken_from_ingress", ddone="dma_descriptor_completed", gacc="vector_descriptor_accepted", gdone="vector_operation_done", rd="l0_read_granted",
                 rdata="l0_read_response", reset="reset", timeout="timeout", wr="l0_write_committed")
    with gzip.GzipFile(os.path.join(outdir, "events.jsonl.gz"), "wb", mtime=0) as g:
        for f in ev:
            g.write((json.dumps(dict(cycle=int(f[1]), event=names[f[0]], args=f[2:]), separators=(",", ":")) + "\n").encode())
    with open(os.path.join(outdir, "tile_metrics.csv"), "w") as f:
        f.write("tile_id,partition_id,mode,M,K,N\n")      # no rows: the matrix engine is idle in a protocol scenario
    # Perfetto: one cycle = one microsecond
    P_, tracks = [], {}
    def tid(n):
        if n not in tracks:
            tracks[n] = len(tracks) + 1
            P_.append(dict(ph="M", pid=1, tid=tracks[n], name="thread_name", args=dict(name=n))); P_.append(dict(ph="M", pid=1, tid=tracks[n], name="thread_sort_index", args=dict(sort_index=tracks[n])))
        return tracks[n]
    P_.append(dict(ph="M", pid=1, name="process_name", args=dict(name=f"protocol scenario {name}")))
    for r in T:
        P_.append(dict(ph="i", s="t", pid=1, tid=tid("DMA descriptor acceptance"), name=f"descriptor {r['descriptor_id']} ({r['words']} words)", ts=r["acceptance_cycle"]))
        if r["acceptance_cycle"] > r["offered_from_cycle"] + 1:
            P_.append(dict(ph="X", pid=1, tid=tid("Backpressure: descriptor offered and held (DMA queue full)"), name=f"descriptor {r['descriptor_id']}", ts=max(r["offered_from_cycle"], 1), dur=r["acceptance_cycle"] - max(r["offered_from_cycle"], 1)))
        if r["first_commit_cycle"]:
            P_.append(dict(ph="X", pid=1, tid=tid("DMA request to response: acceptance to last commit"), name=f"descriptor {r['descriptor_id']}" + (" (lost by reset)" if r["lost_by_reset"] else ""), ts=r["acceptance_cycle"],
                           dur=r["last_commit_cycle"] - r["acceptance_cycle"] + 1, args=dict(words_committed=r["words_committed"], words=r["words"])))
        if r["completion_cycle"]:
            P_.append(dict(ph="i", s="t", pid=1, tid=tid("Descriptor completion"), name=f"descriptor {r['descriptor_id']} complete", ts=r["completion_cycle"]))
    level = 0
    for f in ev:
        c = int(f[1])
        if f[0] == "ltake":
            P_.append(dict(ph="C", pid=1, name="Beat acceptance: link words per cycle", ts=c, args=dict(words=int(f[2])))); P_.append(dict(ph="C", pid=1, name="Beat acceptance: link words per cycle", ts=c + 1, args=dict(words=0)))
            level += int(f[2])
        if f[0] == "dtake":
            level -= int(f[2])
        if f[0] in ("ltake", "dtake"):
            P_.append(dict(ph="C", pid=1, name="Ingress occupancy (words, from accepted and taken beats)", ts=c + 1, args=dict(words=level)))
        if f[0] == "reset":
            level = 0
            P_.append(dict(ph="X", pid=1, tid=tid("Reset"), name="rst_n low", ts=c, dur=int(f[2])))
            P_.append(dict(ph="C", pid=1, name="Ingress occupancy (words, from accepted and taken beats)", ts=c, args=dict(words=0)))
        if f[0] == "wr":
            cl = ["result writer", "DMA", "vector client", "external writer"][int(f[2])]
            b = MC.l0_bank(int(f[3]), hw)[0]
            P_.append(dict(ph="X", pid=1, tid=tid(f"L0 bank {b} grants (write commit)"), name=cl, ts=c, dur=1, args=dict(word=int(f[3]))))
            if int(f[2]) == 1:
                P_.append(dict(ph="X", pid=1, tid=tid("Destination write commit (DMA)"), name=f"word {f[3]}", ts=c, dur=1))
        if f[0] == "rd":
            P_.append(dict(ph="X", pid=1, tid=tid(f"L0 bank {MC.l0_bank(int(f[2]), hw)[0]} grants (read)"), name="vector client", ts=c, dur=1, args=dict(word=int(f[2]))))
        if f[0] == "gacc":
            dep = E[min(e, len(E) - 1)]["G"][int(f[2])].get("dep", -1) if E[min(e, len(E) - 1)]["G"] else -1
            P_.append(dict(ph="i", s="t", pid=1, tid=tid("Dependency release (vector operation offered after the DMA completion it depends on)" if dep >= 0 else "Vector descriptor acceptance"), name=f"operation {f[2]}", ts=c))
    for a, c in chk["hazard_list"]:
        P_.append(dict(ph="i", s="t", pid=1, tid=tid("Protocol violations: same-address read / write collisions (MO1)"), name=f"word {c}", ts=a))
    P_.append(dict(ph="C", pid=1, name="Contract monitors: violations at the end of the run", ts=chk["cycles"] or 0, args=dict(violations=sum(v["violations"] for v in proto.values()))))
    json.dump(dict(displayTimeUnit="ns", otherData=dict(title=f"{name}: {sc['what']}", time_axis="1 microsecond = 1 clock cycle", evidence="RTL-SIMULATED (sim/cpp/proto_sim.cpp)", source="the transaction log of the run"), traceEvents=P_),
              open(os.path.join(outdir, "perfetto.json"), "w"), separators=(",", ":"))
    json.dump(dict(evidence="RTL-SIMULATED", counters={k: dict(value=v["count"], violations=v["violations"], source="rtl contract monitor (rtl/interfaces)") for k, v in proto.items()}), open(os.path.join(outdir, "counters.json"), "w"), indent=0)
    ok = chk["passed"] and (not ex.get("expect_hazards") or chk["hazards"] > 0)
    summ = dict(evidence="RTL-SIMULATED; checked by the functional reference", scenario=name, what=sc["what"], passed=bool(ok), **{k: v for k, v in chk.items() if k != "passed"})
    json.dump(summ, open(os.path.join(outdir, "summary.json"), "w"), indent=1)
    sha = lambda p_: hashlib.sha256(open(p_, "rb").read()).hexdigest()
    json.dump(dict(experiment=name, kind="protocol scenario (matrix engine idle)", evidence="RTL-SIMULATED", passed=bool(ok), configuration=dict(file=os.path.relpath(cfg, ROOT), sha256=sha(cfg)), stimulus_sha256=sha(stim),
                   command=" ".join(os.path.relpath(x, ROOT) if os.path.isabs(x) else x for x in cmd), repository_commit=subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
                   verilator=subprocess.run(["verilator", "--version"], capture_output=True, text=True).stdout.strip(), files={f: sha(os.path.join(outdir, f)) for f in sorted(os.listdir(outdir)) if f not in ("manifest.json", "waveform.fst")}),
              open(os.path.join(outdir, "manifest.json"), "w"), indent=1)
    return summ


def main():
    a = sys.argv[1:]
    cfgs = [a[a.index("--config") + 1]] if "--config" in a else [os.path.join(ROOT, "config", "proto.yaml"), os.path.join(ROOT, "config", "proto_b8.yaml")]
    names = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--config", "--waves", "--out"))] or None
    out = a[a.index("--out") + 1] if "--out" in a else OUT
    doc, ok = dict(evidence="RTL-SIMULATED (both benches); checked by the FUNCTIONAL reference model/reference/memory_contract.py", configurations={}), True
    for c in cfgs:
        print(os.path.relpath(c, ROOT))
        r = run(c, names, only_cpp="--only-cpp" in a, waves=a[a.index("--waves") + 1] if "--waves" in a else None, out=out)
        doc["configurations"][GP.load(c)["name"]] = dict(hardware={k: GP.load(c)["rtl"][k] for k in ("L0NB", "L0WB", "L0DEPTH", "L0WARB", "L0WBND", "INGQ", "INGNI", "L0RLAT")}, scenarios=r)
        ok &= all(x["passed"] for x in r.values())
    doc["all_passed"] = ok
    if not names:
        json.dump(doc, open(os.path.join(out, "protocol.json"), "w"), indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
