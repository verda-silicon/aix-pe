#!/usr/bin/env python3
"""PE-1.4 closure, Group E (docs/37 packages E1, E4): experiments on the CLOSED path (`DMAC = 1`, `L1CV = 2`, `DIOQ = 2`) with the L1 as RTL.

    python3 tools/pe1_4c_dse.py list                       the stages and their sizes
    python3 tools/pe1_4c_dse.py manifest                   -> results/pe1_4_closure/e_manifest.json (every list, written BEFORE any stage runs)
    python3 tools/pe1_4c_dse.py run STAGE [...] [--jobs N] -> results/pe1_4_closure/e_<stage>.csv, e_<stage>_counters.json.gz

Stages (each list is a function of this file alone):
  e1r, e1t   physical DMA bandwidth (section 9 of the plan): 256/256, 256/128, 256/64, 128/128 bytes per cycle (DMA-IN / DMA-OUT) as BUILT hardware
             (`INGNI`, `DONO`; with the L1 lanes kept at four and with the lanes following the link), and the same rates as a runtime THROTTLE of the
             256/256 hardware, at 16 x 16 and at 64 x 64. Workloads: GEMM-heavy, small M, result-heavy, synthetic vector-heavy, external traffic
  e4c        the workload classes of section 11 that PE-1.4 did not run as workloads (tools/pe1_4c_wl.py set C), at both scales, on a 1R1W and a
             1RW L1; destination back-pressure, exhaustion of the outstanding window and a starvation attempt as workload-level experiments
  e4h        the held-out target set (tools/pe1_4c_wl.py set H, 22 workloads at 64 x 64) on the reference and on two competitive candidates
             (one 1RW, one 1R1W), run once; and the six held-out workloads of PE-1.4 again on the closed path
  e2r, e2t   L1 capacity as a STAGING store (package E2; docs/44): long runs whose data is several times the L1 (tools/pe1_4c_wl.py set K). Nothing is preloaded:
             an agent on L1 port 1 (sim/cpp/pe_sim.cpp, option l1cap) refills the operand words through the port's write channel and drains the result
             words through its read channel, at the width and pattern of an external interface; the operand and result regions are rings inside the L1,
             and an operation waits for what frees its region (a refill for the DMA-IN transfer that read the words before; a read-out for the drain of
             the words before). Capacities 512 KiB, 1 MiB, 2 MiB at 64 x 64 with the WHOLE L1 in the simulation; the same in proportion at 16 x 16
  e4p        arbitration: the L1 policies with continuous traffic on the second port; the two PE-1.3 held-out regressions with the RTL L1 under the
             L0 read arbitration policies R0, R1, R3
A candidate here is a hardware point to compare, not a selection. A PROXY is a traffic pattern. Evidence: RTL-SIMULATED (C++ harness; L0 and L1
images, monitors and outcome checks in every run).
"""
import csv, gzip, json, os, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import pe1_4_dse as S, pe1_3_dse as D, pe1_4_wl as W4, pe1_4c_wl as WC, ingress_dse as ID, workload as WL, pe_run as P  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_4_closure")
WORK = os.path.join(P.BUILD, "pe1_4c")
V3 = dict(L1CV=2, DMAC=1, DIDQ=4, DIOQ=2)
CSPECS = WC.specs()
for _n, _s in CSPECS.items():
    ID.BASES.setdefault(_n, (WC.SUITE, _n, {}, _s["what"]))
# ---------------------------------------------------------------- hardware points (none is a decision)
REF, C1RW, C1R1W = "reference: 8 banks 1R1W", "candidate: 8 banks 1RW", "candidate: 4 banks 1R1W"
HP = {REF: {}, C1RW: dict(L1TP=0), C1R1W: dict(L1NB=4, L1DEPTH=8192),
      "8 banks 1RW, R2 static": dict(L1TP=0, L1POL=2), "8 banks 1RW, R3 bound 4": dict(L1TP=0, L1POL=3, L1BND=4), "8 banks 1RW, R3 bound 16": dict(L1TP=0, L1POL=3, L1BND=16), "8 banks 1RW, R0": dict(L1TP=0, L1POL=0), "8 banks 1RW, R4 urgent bit": dict(L1TP=0, L1POL=4),
      "8 banks 1R1W, 4-word buffers, 1 outstanding": dict(L1RB=4, L1WF=4, L1RQ=1, L1WQ=1), "8 banks 1RW, 4-word buffers, 1 outstanding": dict(L1TP=0, L1RB=4, L1WF=4, L1RQ=1, L1WQ=1),
      "1 bank 1RW": dict(L1TP=0, L1NB=1, L1DEPTH=32768)}
# physical widths: DMA-IN / DMA-OUT in bytes per cycle at the target (a word is 64 bytes at the target at every scale)
WIDTHS = {"256/256": {}, "256/128": dict(DONO=2), "256/128, 2 write lanes": dict(DONO=2, L1NLW=2), "256/64": dict(DONO=1), "256/64, 1 write lane": dict(DONO=1, L1NLW=1),
          "128/128": dict(INGNI=2, DONO=2), "128/128, 2 lanes": dict(INGNI=2, DONO=2, L1NLR=2, L1NLW=2)}
THROTTLES = {"256/128": dict(l1ew=2), "256/64": dict(l1ew=1), "128/128": dict(lkpw=2, l1iw=2, l1ew=2)}
E1_R = [("GEMM-heavy", "r16_m16_fresh", {}), ("GEMM-heavy (PE-1.3 base)", "r16_b8_w3", {}), ("small M", "r16_m1_fresh", {}), ("small M", "r16_m4_fresh", {}), ("small M", "r16_m4_resident", {}),
        ("result-heavy", "cx16_result_heavy", {}), ("vector-heavy (synthetic)", "cx16_vector_heavy_map", {}), ("vector-heavy (synthetic)", "cx16_vector_heavy_mix", {}),
        ("external traffic contention", "r16_proxy_grouped_expert", dict(opts=S.sys_traffic())), ("external traffic contention", "r16_m16_fresh", dict(opts=S.sys_traffic(gap=0)))]
E1_T = [("GEMM-heavy", "t64_m64_fresh", {}), ("GEMM-heavy", "t64_m16_fresh", {}), ("GEMM-heavy (PE-1.3 base)", "t64_fresh_post2_b8", {}), ("small M", "t64_m1_fresh", {}), ("small M", "t64_m4_fresh", {}), ("small M", "t64_m4_resident", {}),
        ("result-heavy", "cx64_result_heavy", {}), ("vector-heavy (synthetic)", "cx64_vector_heavy_map", {}), ("vector-heavy (synthetic)", "cx64_vector_heavy_mix", {}),
        ("external traffic contention", "t64_proxy_grouped_expert", dict(opts=S.sys_traffic())), ("external traffic contention", "t64_m16_fresh", dict(opts=S.sys_traffic(gap=0)))]


def X(stage, name, base, hp, what, cls="", **kw):
    return dict(stage=stage, experiment=name, base=base, hardware=hp, what=what, workload_class=cls, kw=kw)


def merge(kw, hw=None, opts=None):
    k = dict(kw); k["hw"] = dict(k.get("hw", {}), **(hw or {})); k["opts"] = dict(k.get("opts", {}), **(opts or {}))
    return k


def experiments(stage):
    L = []
    if stage in ("e1r", "e1t"):
        for cls, b, kw in (E1_R if stage == "e1r" else E1_T):
            sysx = "_sys" + str(kw["opts"].get("l1sgap")) if kw.get("opts") else ""
            for wn, whw in WIDTHS.items():
                L.append(X(stage, "physical_width" + sysx, b, REF, f"built with DMA-IN / DMA-OUT of {wn} bytes per cycle", cls, width=wn, kind="physical", **merge(kw, hw=whw)))
            for wn, o in THROTTLES.items():
                L.append(X(stage, "throttle" + sysx, b, REF, f"the 256/256 hardware throttled at run time to {wn}", cls, width=wn, kind="throttle", **merge(kw, opts=o)))
        for cls, b, kw in (E1_R if stage == "e1r" else E1_T)[:6]:      # the widths on single-port banks too (no external traffic rows: those are in e4p)
            for wn in ("256/256", "256/128", "256/64", "128/128"):
                L.append(X(stage, "physical_width_1rw", b, C1RW, f"single-port banks, built with {wn} bytes per cycle", cls, width=wn, kind="physical", **merge(kw, hw=WIDTHS[wn])))
    elif stage == "e4c":
        for n, s in CSPECS.items():
            if s["set"] == "C":
                for hp in (REF, C1RW):
                    L.append(X(stage, "class", n, hp, s["what"], "; ".join(s["classes"])))
        for tag in ("16", "64"):
            pre = "r16" if tag == "16" else "t64"
            for hp in (REF, C1RW):
                # long destination back-pressure: the L1 accepts read-out words at one word per cycle and port 1 keeps the banks busy (gap 0)
                L.append(X(stage, "destination_backpressure", f"cx{tag}_result_heavy", hp, "result-heavy with the egress limited to one word per cycle and continuous traffic on port 1", "long destination backpressure", opts=dict(S.sys_traffic(gap=0), l1ew=1)))
                L.append(X(stage, "simultaneous_in_out_rows", f"{pre}_m16_fresh", hp, "fresh operands and one read-out per result row: DMA-IN and DMA-OUT active together, short descriptors", "simultaneous DMA-IN and DMA-OUT; small descriptors", export="rows"))
                L.append(X(stage, "partial_final_words", f"{pre}_m4_fresh", hp, "one read-out per result row with 5 valid bytes in the last word", "partial final words", export="rows", partial=5))
                L.append(X(stage, "external_refill_traffic", f"{pre}_m4_resident", hp, "continuous reads and appended writes on port 1 while the matrix runs", "simultaneous external reads and writes; external traffic while matrix execution is active", opts=S.sys_traffic(gap=0)))
            for hp in ("8 banks 1R1W, 4-word buffers, 1 outstanding", "8 banks 1RW, 4-word buffers, 1 outstanding"):
                L.append(X(stage, "window_exhaustion", f"{pre}_m16_fresh", hp, "one outstanding request per direction and four-word stores, one read-out per result row", "outstanding-window exhaustion", export="rows"))
                L.append(X(stage, "window_exhaustion", f"cx{tag}_result_heavy", hp, "one outstanding request per direction and four-word stores", "outstanding-window exhaustion"))
            for hp in ("8 banks 1RW, R2 static", "8 banks 1RW, R3 bound 4", "8 banks 1RW, R4 urgent bit", C1RW):      # level 0 is served first: the PE gets level 3, port 1 level 0
                L.append(X(stage, "starvation_attempt", f"{pre}_m4_fresh", hp, "the PE at the LAST level (3), port 1 at the first (0) with no gap between its requests", "adversarial starvation", opts=dict(S.sys_traffic(gap=0), l1pr=3, l1pw=3, l1spr=0, l1spw=0)))
            L.append(X(stage, "bank_conflicting", f"{pre}_m16_fresh", "1 bank 1RW", "every access of both directions and of port 1 in ONE single-port bank", "bank-conflicting accesses", opts=S.sys_traffic(gap=0)))
            L.append(X(stage, "bank_aligned", f"{pre}_m16_fresh", REF, "eight 1R1W banks, interleaved map: the lanes of a transfer fall into different banks", "bank-aligned accesses", opts=S.sys_traffic(gap=0)))
    elif stage == "e4h":
        for n, s in CSPECS.items():
            if s["set"] == "H":
                for hp in (REF, C1RW, C1R1W):
                    L.append(X(stage, "held_out", n, hp, s["what"], "; ".join(s["classes"])))
        for n in ("hx64_m12_fresh", "hx64_irregular_weight", "hx64_proxy_ffn_three_blocks", "hx64_split_fresh", "hx64_m48_fresh", "hx64_vector_post_m8"):      # six of them with concurrent external traffic
            for hp in (REF, C1RW, C1R1W):
                L.append(X(stage, "held_out_with_system_port_traffic", n, hp, CSPECS[n]["what"] + "; the behavioural traffic source on L1 port 1", "; ".join(CSPECS[n]["classes"]) + "; external traffic", opts=S.sys_traffic()))
        for n, s in S.SPECS.items():
            if s["held_out"]:
                for hp in (REF, C1RW):
                    L.append(X(stage, "held_out_pe1_4", n, hp, s["what"] + " (the held-out set of PE-1.4, on the closed path)", "held out in PE-1.4"))
    elif stage == "e4p":
        pol = [("R1 round robin", C1RW), ("R2 static order", "8 banks 1RW, R2 static"), ("R3 levels, bound 4", "8 banks 1RW, R3 bound 4"), ("R3 levels, bound 16", "8 banks 1RW, R3 bound 16"), ("R4 urgent bit and round robin", "8 banks 1RW, R4 urgent bit"), ("R0", "8 banks 1RW, R0")]
        for b in ("r16_m4_fresh", "r16_m16_fresh", "r16_proxy_weight_resident_ffn", "cx16_result_heavy", "t64_m4_fresh", "t64_m64_fresh", "cx64_result_heavy"):
            for pn, hp in pol:
                for lvl, o in (("PE first (level 0; urgent under R4), port 1 last (level 3)", dict(l1pr=0, l1pw=0, l1spr=3, l1spw=3)), ("port 1 first (level 0), the PE last (level 3)", dict(l1pr=3, l1pw=3, l1spr=0, l1spw=0)), ("equal levels", dict(l1pr=1, l1pw=1, l1spr=1, l1spw=1))):
                    L.append(X(stage, "l1_policy", b, hp, f"L1 policy {pn}, single-port banks, continuous traffic on port 1, {lvl}", "external traffic contention", policy=pn, levels=lvl, opts=dict(S.sys_traffic(gap=0), **o)))
        for b in ("h64_split_post_b4", "h16_resident_post_b4"):      # the two held-out regressions of PE-1.3 (R3 slower than R1 there, on the behavioural L1)
            for rn, rp in (("R0", 0), ("R1", 1), ("R3", 3)):
                for hp in (REF, C1RW):
                    L.append(X(stage, "pe1_3_regression", b, hp, f"a held-out base of PE-1.3 with the RTL L1; L0 read arbitration {rn}", "PE-1.3 held-out regression", l0_read_policy=rn, hw=dict(L0RPOL=rp)))
    elif stage in ("e2r", "e2t"):
        tag = "16" if stage == "e2r" else "64"
        for n in ("stream", "small_m4", "weights", "result_heavy"):
            b = f"kx{tag}_{n}"
            for cn, depth in CAPS[stage]:
                for ext in EXT[stage]:
                    for hp in ((REF, C1RW) if (ext[2] == 0 and ext[1] == 4) or "half of every 4,096" in ext[0] or "half of every 512" in ext[0] else (REF,)):
                        L.append(X(stage, "capacity", b, hp, CSPECS[b]["what"] + f"; L1 of {cn}; external interface {ext[0]}", "; ".join(CSPECS[b]["classes"]), capacity=cn, external=ext[0], cap=dict(depth=depth, ext=list(ext)), hw=dict(L1DEPTH=depth)))
    else:
        raise SystemExit(f"unknown stage {stage}")
    for x in L:
        k = x["kw"]
        hw = dict(HP[x["hardware"]], **k.get("hw", {}))
        tag = "_".join(f"{a}{v}" for a, v in sorted(hw.items())) or "c"
        ot = "_".join(f"{a}{v}" for a, v in sorted(k.get("opts", {}).items()))
        ex = "_".join(str(k[a]) for a in ("export", "partial") if a in k)
        x["id"] = f"{stage}_{x['base']}_{x['experiment']}_{tag}" + (f"_{ot}" if ot else "") + (f"_{ex}" if ex else "")
        if "cap" in k:
            x["id"] += "_" + "x".join(str(v) for v in k["cap"]["ext"][1:])
        for a in ("width", "kind", "policy", "levels", "l0_read_policy", "capacity", "external"):
            if a in k:
                x[a] = k.pop(a)
    assert len({x["id"] for x in L}) == len(L), [i for i in {x["id"] for x in L} if sum(1 for y in L if y["id"] == i) > 1][:3]
    return L


STAGES = ["e1r", "e1t", "e4c", "e4h", "e4p", "e2r", "e2t"]
# capacities: eight banks; depth in words. At 64 x 64 a word is 64 bytes: 512 KiB, 1 MiB, 2 MiB. At 16 x 16 a word is 16 bytes and a K x N block 64 words where the target's is 256: a quarter of the words
CAPS = {"e2t": [("512 KiB", 1024), ("1 MiB", 2048), ("2 MiB", 4096)], "e2r": [("32 KiB (as 512 KiB at the target)", 256), ("64 KiB (as 1 MiB)", 512), ("128 KiB (as 2 MiB)", 1024)]}
# the external interface of port 1: (name, words per cycle, on, period): steady at three widths, and 256 bytes per cycle available half or a quarter of the time in long periods
EXT = {"e2t": [("256 steady", 4, 0, 0), ("128 steady", 2, 0, 0), ("64 steady", 1, 0, 0), ("256, half of every 4,096 cycles", 4, 2048, 4096), ("256, half of every 16,384 cycles", 4, 8192, 16384), ("256, a quarter of every 8,192 cycles", 4, 2048, 8192)],
       "e2r": [("256 steady", 4, 0, 0), ("128 steady", 2, 0, 0), ("64 steady", 1, 0, 0), ("256, half of every 512 cycles", 4, 256, 512), ("256, half of every 2,048 cycles", 4, 1024, 2048), ("256, a quarter of every 1,024 cycles", 4, 256, 1024)]}


def capacity_plan(w, capw, ext):
    """the derived workload with unique L1 addresses -> the same workload on rings inside an L1 of `capw` words, with the operations of the system-side agent.
    Operand ring [0, P_in), result ring [P_in, capw): P_out is a quarter of the L1 (at least two of the largest read-outs). A block does not wrap."""
    WB = w["hardware"]["L0WB"]
    xf = [d for d in w["dma"]["transfers"] if not d["initial"]]; eg = w["egress"]
    assert all(d["initial"] == 0 for d in w["dma"]["transfers"]), "a block that is in the L0 from the start is outside this experiment"
    mx_e, mx_d = max([e["words"] for e in eg] or [0]), max([d["words"] for d in xf] or [0])
    p_out = max(-(-capw // 4 // 64) * 64, -(-2 * mx_e // 64) * 64) if eg else 0
    p_in = capw - p_out
    assert mx_d <= p_in and mx_e <= max(p_out, 1) and p_in > 0, f"a block of {mx_d} or a read-out of {mx_e} words does not fit the rings ({p_in} + {p_out} words)"
    ops, live = [], []          # live: (start, end, transfer id) of the operand regions in ring order
    ptr = 0
    for d in sorted(xf, key=lambda d: d["id"]):
        n = d["words"]
        if ptr + n > p_in:
            ptr = 0
        over = [x for x in live if x[0] < ptr + n and ptr < x[1]]
        live = [x for x in live if x not in over] + [(ptr, ptr + n, d["id"])]
        ops.append(dict(kind="W", address=ptr * WB, words=n, data_offset=d["data_offset"], dma=d["id"], after_dma=sorted({x[2] for x in over})))
        d["l1_phys"] = ptr * WB; d["after_sys"] = len(ops) - 1
        ptr += n
    ptr, live = 0, []           # live: (start, end, index of the drain) of the result regions
    for e in sorted(eg, key=lambda e: e["id"]):
        n = e["words"]
        if ptr + n > p_out:
            ptr = 0
        over = [x for x in live if x[0] < ptr + n and ptr < x[1]]
        e["l1_phys"] = (p_in + ptr) * WB; e["after_sys"] = sorted({x[2] for x in over})
        ops.append(dict(kind="R", address=(p_in + ptr) * WB, words=n, egress=eg.index(e), after_egress=eg.index(e), virtual=e["l1_address"]))
        live = [x for x in live if x not in over] + [(ptr, ptr + n, len(ops) - 1)]
        ptr += n
    w["l1_system"] = ops
    w["sim"]["options"].update(l1cap=1, l1s=0, xsw=ext[1], xson=ext[2], xsper=ext[3])
    w["capacity_plan"] = dict(l1_words=capw, l1_bytes=capw * WB, operand_ring_words=p_in, result_ring_words=p_out, operand_words=sum(d["words"] for d in xf), result_words=sum(e["words"] for e in eg),
                              refills=len(xf), drains=len(eg), external_interface=dict(name=ext[0], words_per_cycle=ext[1], on=ext[2], period=ext[3]))
    return w



def prepare_base(b):
    if b in CSPECS:
        return WC.prepare(b)
    return W4.prepare(b) if b in S.SPECS else ID.base_path(b)


def derive(x):
    k = dict(x["kw"])
    hw = dict(S.L1C, **HP[x["hardware"]]); hw.update(V3); hw.update(k.pop("hw", {}))
    opts = dict(k.pop("opts", {}))
    base = WL.load(ID.base_path(x["base"])); WB = base["hardware"]["L0WB"]
    capw = hw["L1NB"] * hw["L1DEPTH"]
    if opts.get("l1s"):      # port 1 in use: two disjoint windows, the lower half for the PE and the upper half for port 1
        opts.update(l1sbase=capw // 2 * WB, l1sspan=min(capw // 2, 4096), l1whi=capw // 2, l1swlo=capw // 2)
    cap = k.pop("cap", None)
    if cap:
        opts.update(l1whi=capw, l1swlo=0, l1swhi=capw)      # both ports see the whole L1: the PE reads the operand ring and writes the result ring, the agent the reverse      # the capacity experiments: derived with unique addresses first, then put on rings (the plain file is kept beside it)
        out = os.path.join(WORK, "workloads", x["id"] + ".json")
        if os.path.exists(out):
            return out
        p0 = D.derive(x["base"], x["id"] + "_flat", hw=hw, opts=opts, out=os.path.join(WORK, "workloads_flat"), novector=False, **k)
        w = capacity_plan(WL.load(p0), capw, cap["ext"]); w["id"] = x["id"]
        WL.save(w, out)
        return out
    p = D.derive(x["base"], x["id"], hw=hw, opts=opts, out=os.path.join(WORK, "workloads"), novector=False, **k)
    w = WL.load(p)
    win = (capw // 2 if opts.get("l1s") else capw) * WB
    assert S.footprint(w) <= win, f"{x['id']}: the workload uses {S.footprint(w)} bytes of L1; the window of the PE's port is {win}"
    return p


XS = ("xs_operations", "xs_words_written", "xs_words_read", "xs_live_words_max", "xs_live_words_mean_x1000", "xs_dma_in_wait_refill_cycles", "xs_read_out_wait_drain_cycles", "xs_refill_wait_ring_full_cycles", "xs_last_done_cycle", "xs_drain_bytes_wrong")
KEEP = ("id", "stage", "experiment", "workload_class", "base", "hardware", "width", "kind", "policy", "levels", "l0_read_policy", "capacity", "external", "array", "passed", "total_cycles", "matrix_utilisation", "useful_macs", "tiles", "operand_reuse",
        "dma_in_descriptors", "dma_in_words_per_descriptor", "dma_out_descriptors", "dma_out_words_per_descriptor", "dma_in_words_per_cycle", "dma_out_words_per_cycle", "link_in_utilisation", "link_in_backpressure_cycles",
        "tile_wait_for_dma_cycles", "tile_wait_for_read_out_cycles", "egress_backpressure_cycles", "completion_after_commit_max", "l1_read_store_full_cycles", "l1_read_bank_wait_cycles", "l1_read_link_wait_cycles",
        "l1_write_bank_wait_cycles", "l1_write_fifo_full_cycles", "l1_read_store_max", "l1_receive_fifo_max", "l1_read_outstanding_max", "l1_write_outstanding_max", "l1_bank_reads", "l1_bank_writes", "l1_bank_utilisation",
        "system_port_words_read", "system_port_words_written", "system_port_errors", "system_port_read_bank_wait_cycles", "system_port_write_bank_wait_cycles", "l1_reference_wrong", "l0_reference_wrong", "proto_violations",
        "workload_sha256", "what", "errors")


def run_stage(stage, jobs):
    L = experiments(stage)
    t0 = time.time()
    for b in sorted({x["base"] for x in L}):
        try:
            prepare_base(b)
        except Exception as e:
            print("   base", b, "could not be prepared:", str(e)[-300:])
    paths = {}
    for x in L:
        try:
            paths[x["id"]] = derive(x)
        except Exception as e:
            paths[x["id"]] = None; x["_err"] = str(e)[-300:]
    seen = set()
    for x in L:
        if paths[x["id"]]:
            cfg = P.config_for(WL.load(paths[x["id"]])["hardware"])
            if cfg not in seen:
                seen.add(cfg)
                try:
                    P.build_cpp(cfg)
                except Exception as e:
                    for y in L:
                        if paths[y["id"]] and P.config_for(WL.load(paths[y["id"]])["hardware"]) == cfg:
                            y["_err"] = "build: " + str(e)[-300:]; paths[y["id"]] = None
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(jobs) as exe:
        rows = list(exe.map(lambda x: S.one(x, paths[x["id"]]) if paths[x["id"]] else dict(id=x["id"], passed=False, errors="not run: " + x.get("_err", "could not be derived")), L))
    out, raw = [], {}
    for x, r in zip(L, rows):
        raw[x["id"]] = r.pop("_raw", None)
        d = dict(r); d.update({k: x.get(k, "") for k in ("id", "stage", "experiment", "workload_class", "base", "hardware", "width", "kind", "policy", "levels", "l0_read_policy", "capacity", "external", "what")})
        d["passed"] = bool(r.get("passed"))
        row = {k: d.get(k, "") for k in KEEP}
        if stage.startswith("e2"):
            l1s = (raw[x["id"]] or {}).get("l1s", {})
            row.update({k: l1s.get(k, "") for k in XS})
            if paths[x["id"]]:
                cp = WL.load(paths[x["id"]]).get("capacity_plan", {})
                row.update(l1_bytes=cp.get("l1_bytes"), operand_ring_words=cp.get("operand_ring_words"), result_ring_words=cp.get("result_ring_words"), operand_words=cp.get("operand_words"), result_words=cp.get("result_words"))
        out.append(row)
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, f"e_{stage}.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(KEEP) + (list(XS) + ["l1_bytes", "operand_ring_words", "result_ring_words", "operand_words", "result_words"] if stage.startswith("e2") else []), lineterminator="\n", restval=""); w.writeheader(); w.writerows(out)
    with gzip.GzipFile(os.path.join(RES, f"e_{stage}_counters.json.gz"), "wb", mtime=0) as g:
        g.write(json.dumps(raw, sort_keys=True).encode())
    ok = sum(1 for r in out if r["passed"]); nr = [r for r in out if not r["passed"]]
    print(f"{stage}: {len(out)} runs on {len(seen)} hardware points, {ok} pass, {len(nr)} not passed, in {time.time() - t0:.0f} s")
    for r in nr:
        print("   NOT PASSED", r["id"], str(r.get("errors"))[:220])
    return len(nr)


def main():
    a = sys.argv[1:]
    if a[:1] == ["list"]:
        for st in STAGES:
            L = experiments(st)
            print(f"{st}: {len(L)} runs, {len({x['base'] for x in L})} workloads, {len({json.dumps(dict(HP[x['hardware']], **x['kw'].get('hw', {})), sort_keys=True) for x in L})} hardware points")
        return 0
    if a[:1] == ["manifest"]:
        os.makedirs(RES, exist_ok=True)
        doc = dict(note="Group E of the PE-1.4 closure (tools/pe1_4c_dse.py): every list, written before its stage ran. Closed path: " + json.dumps(V3, sort_keys=True) + ". History: written first with stage e1r, which then ran (124 runs). "
                        "Rewritten ONCE before any of e4c, e1t, e4h, e4p ran: (1) the priority levels of the starvation and policy experiments were the wrong way round (level 0 is served first; the first version gave the PE level 0 where it "
                        "said 'lowest'); (2) the fourth arbitration policy R4 (rtl/l1/l1_arb4.v) and a third level setting (equal levels) were added to e4p and e4c. The list of e1r and the workload definitions did not change. "
                        "The stages e2r and e2t (capacity) and the workload set K were added after e1r, e4c and e4p had run and before any capacity run; a first attempt at e1t and e4h produced no result (the harness source was being changed "
                        "while their executables were built: every row was 'not run') and both stages were run again from the unchanged lists.",
                   held_out_set=[n for n, s in CSPECS.items() if s["held_out"]], workloads={n: dict(set=s["set"], held_out=s["held_out"], classes=s["classes"], proxy=s["proxy"], synthetic_vector_client=s["gkind"], what=s["what"]) for n, s in CSPECS.items()},
                   hardware_points=HP, widths=WIDTHS, throttles=THROTTLES, stages={st: [dict(id=x["id"], base=x["base"], hardware=x["hardware"], experiment=x["experiment"], kw=x["kw"]) for x in experiments(st)] for st in STAGES})
        json.dump(doc, open(os.path.join(RES, "e_manifest.json"), "w"), indent=1, sort_keys=True)
        print("manifest:", {st: len(v) for st, v in doc["stages"].items()})
        return 0
    if a[:1] == ["run"]:
        jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
        bad = 0
        for st in [s for s in a[1:] if s in STAGES]:
            bad += run_stage(st, jobs)
        return 1 if bad else 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
