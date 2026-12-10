#!/usr/bin/env python3
"""Phase 5.2.1 harness: operand delivery audit and baseline calibration (docs/51).

    python3 tb/p521.py bench [filter]      the four workloads and their supporting runs, three engine configurations
                                           -> results/phase5_2_1/workloads/<experiment>/<workload_id>/<configuration>/
    python3 tb/p521.py verify51            re-run the whole phase-5.1 benchmark matrix on the extended bench and require
                                           every summary to equal the committed results/phase5_1 (nothing is rewritten)
    python3 tb/p521.py smoke               the profiling observers on four small runs (8x8), nothing written: the CI step
    python3 tb/p521.py wave                representative VCD waveforms under tb/p521_work/ (not committed); their size
                                           and SHA-256 go to results/phase5_2_1/waveforms.json

The RTL is not changed in this phase. The bench (tb/mx/tb_mxs.sv) only gained observers behind +prof=1; the workloads
that already existed in phase 5.1 are taken from tb/p51.py by identifier, so their definition cannot drift.
Evidence class of everything written here: RTL_SIMULATED (Verilator), at the array size named in the run.
"""
from __future__ import annotations

import csv, gzip, hashlib, io, json, os, shutil, statistics, subprocess, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
import p51  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase5_2_1")
WORK = os.path.join(ROOT, "tb", "p521_work")
CFGS = ["baseline", "compute_drain_overlap", "full_streaming"]
MODE = {"baseline": "M0", "compute_drain_overlap": "M1", "full_streaming": "M2"}
CLS2 = ["COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_MEMORY_PORT", "WAIT_ACC_CONTEXT", "WAIT_ACC_ROW", "WAIT_RESULT_FIFO",
        "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT", "MODE_TRANSITION", "DEPENDENCY", "INJECTED_STALL", "OTHER"]
SEQ = ["NONE", "NO_JOB", "WAIT_SEGMENT", "ARRIVAL", "WAIT_CONTEXT", "LOAD", "WAIT_PORT", "PORT_GAP", "ISSUE"]      # tb_mxs.sv A_* codes
EXPERIMENTS = {"fresh_k64": "A. Fresh operand streaming", "independent_split": "B. Independent SPLIT operand contention",
               "llm_prefill": "C. LLM prefill and weight reuse", "backpressure": "D. Downstream backpressure"}
PRIMARY = {"fresh_k64": "tiles_16x16_k64_n8_fresh", "independent_split": "mode_split_indep_k32_fresh", "llm_prefill": "llm_prefill_16x16",
           "backpressure": "bw_backpressure_p8"}


def suite():
    """Every run: a phase-5.1 run by identifier (unchanged) or a new one (`p521_` prefix). Fields added: exp, role, why."""
    old = {r["id"]: r for r in p51.bench_suite()}
    S = []

    def take(exp, rid, why, role="supporting"):
        S.append(dict(old[rid], exp=exp, role=role, why=why, origin="phase 5.1 benchmark matrix (tb/p51.py), unchanged"))

    def new(exp, rid, workload, why, opts=None, seed=1, F=4):
        S.append(dict(p51._run(rid, 16, 16, 1024, workload, opts=opts, seed=seed, F=F), exp=exp, role="supporting", why=why, origin="new in phase 5.2.1"))

    T = p51.tiles
    # A ---------------------------------------------------------------------------------------------------------------
    take("fresh_k64", PRIMARY["fresh_k64"], "the 16x16, K = 64, eight-tile fresh-operand benchmark", "primary")
    take("fresh_k64", "tiles_16x16_k64_n8_resident", "same tiles with both operands resident: the compute-limited reference")
    take("fresh_k64", "tiles_16x16_k64_n32_fresh", "32 tiles: a longer steady-state window")
    take("fresh_k64", "ksweep_16x16_k16_fresh", "K = 16: is the operand / matrix balance specific to K = 64?")
    take("fresh_k64", "ksweep_16x16_k256_fresh", "K = 256: same question at long K")
    new("fresh_k64", "p521_fresh_m8_k64_n16", T(8, 8, 64, 16, seed=61), "M < N (8 rows): operand delivery shorter than the matrix interval")
    new("fresh_k64", "p521_fresh_m16_k64_n8", T(8, 16, 64, 8, seed=62), "M > N (8 columns): operand delivery longer than the matrix interval")
    take("fresh_k64", "bw_load_gap1_fresh", "half the load-port bandwidth (one slice every 2 cycles): sustained deficit, one against two operand contexts")
    take("fresh_k64", "bw_load_gap3_fresh", "a quarter of the load-port bandwidth")
    # B ---------------------------------------------------------------------------------------------------------------
    take("independent_split", PRIMARY["independent_split"], "SPLIT, independent weights, K = 32, fresh operands in both partitions", "primary")
    take("independent_split", "mode_split_one_k32_fresh", "the same tiles in partition 0 only: no competitor on the load port")
    take("independent_split", "mode_split_indep_k32_weight", "weights resident: only A slices on the port")
    take("independent_split", "mode_split_shared_k32_fresh", "shared weights: one B block per pair of tiles")
    take("independent_split", "mode_split_staggered_k32_resident", "both operands resident, partition 1 starts 24 cycles later: the compute-limited reference for two partitions")
    take("independent_split", "mode_split_inphase_k32_resident", "both operands resident, both partitions in phase: their drains meet at the one converter bank")
    take("independent_split", "sched_rr_slice_split_k32_fresh", "arbitration: round robin per slice")
    take("independent_split", "sched_p0_first_split_k32_fresh", "arbitration: partition 0 first (what rtl/pe/pe_top.v does)")
    take("independent_split", "mode_split_indep_k128_fresh", "K = 128: how the deficit scales with K")
    new("independent_split", "p521_split_indep_k32_gap1", T(32, 8, 32, 16, full=0, split_both=True, seed=3), "the primary workload at half the port bandwidth", opts=dict(ldgap=1))
    # C ---------------------------------------------------------------------------------------------------------------
    take("llm_prefill", PRIMARY["llm_prefill"], "prefill: four weight blocks, each reused by eight token tiles (fresh activations)", "primary")
    pre = lambda reuse, **kw: dict(seed=41, segs=[dict(full=1, parts={"0": [dict(count=reuse, m=16, k=32, n=16, res="weight", **kw) for _ in range(32 // reuse)]})])
    for reuse in (1, 2, 4, 16):
        new("llm_prefill", f"p521_prefill_reuse{reuse}", pre(reuse), f"the same 32 tiles with a weight block reused by {reuse} tile(s)")
    new("llm_prefill", "p521_prefill_gap1", pre(8), "the primary workload at half the port bandwidth", opts=dict(ldgap=1))
    new("llm_prefill", "p521_prefill_split", dict(seed=41, segs=[dict(full=0, parts={str(p): [dict(count=8, m=8, k=32, n=16, res="weight") for _ in range(4)] for p in (0, 1)})]),
        "prefill in both partitions of SPLIT (independent weight blocks, reuse 8): weight reloads through the shared port")
    # D ---------------------------------------------------------------------------------------------------------------
    take("backpressure", PRIMARY["backpressure"], "sink ready with probability 8/16, operands resident, result FIFO of 4 rows", "primary")
    bp = T(32, 16, 64, 16, res="resident", seed=33)
    new("backpressure", "p521_bp_ref", bp, "the same tiles with an always-ready sink")
    take("backpressure", "bw_backpressure_p12", "sink ready with probability 12/16")
    take("backpressure", "bw_backpressure_p4", "sink ready with probability 4/16")
    take("backpressure", "bw_drain_1of2", "a periodic sink: ready one cycle in two (no randomness)")
    take("backpressure", "bw_drain_1of4", "a periodic sink: ready one cycle in four")
    for prob in (8, 4):
        for F in (1, 2, 4, 8, 16):
            new("backpressure", f"p521_bp_p{prob}_fifo{F}", bp, f"result FIFO depth sweep: {F} row(s), sink ready {prob}/16", opts=dict(sinkmode=1, sinkp=prob), seed=prob, F=F)
    assert len({r["id"] for r in S}) == len(S)
    for r in S:
        r["opts"] = dict(r["opts"], prof=1); r["cyc"] = True
    return S


# ---------------------------------------------------------------- raw files of one run

def _rows(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def merge_cycles(cx_text: str, cyc_text: str) -> str:
    """One per-cycle table: the phase-5.2.1 columns (.cx) followed by the phase-5.1 classes and blocking-condition flags (.cyc)."""
    a, b = cx_text.splitlines(), cyc_text.splitlines()
    assert len(a) == len(b), (len(a), len(b))
    hb = b[0].split(","); keep = [hb.index(c) for c in ("cls0", "cls1", "flags")]
    out = [a[0] + ",cls51_0,cls51_1,flags51"]
    for x, y in zip(a[1:], b[1:]):
        f = y.split(",")
        assert x.split(",", 1)[0] == f[0]
        out.append(x + "," + ",".join(f[i] for i in keep))
    return "\n".join(out) + "\n"


def operand_metrics(txn: list[dict], cnt: dict, cycles: int) -> dict:
    """Bandwidth of the load port, per operand and partition, from the transaction log (definitions: docs/51 section 3)."""
    out = {}
    for key in [("all", "all")] + [(p, o) for p in ("0", "1", "all") for o in ("A", "B")]:
        rows = [t for t in txn if (key[0] == "all" or t["partition_id"] == key[0]) and (key[1] == "all" or t["operand"] == key[1])]
        if not rows:
            continue
        pay = sum(int(t["payload_bytes"]) for t in rows); itf = sum(int(t["interface_bytes"]) for t in rows); cap = sum(int(t["slice_capacity_bytes"]) for t in rows)
        first = min(int(t["first_request_cycle"]) for t in rows); last = max(int(t["cycle"]) for t in rows)
        waits = [int(t["wait_cycles"]) for t in rows]
        req_c = sum(cnt.get(f"req_cycles_p{p}_{o}", 0) for p in ("0", "1") for o in ("A", "B") if key[0] in (p, "all") and key[1] in (o, "all"))
        req_b = sum(cnt.get(f"req_bytes_p{p}_{o}", 0) for p in ("0", "1") for o in ("A", "B") if key[0] in (p, "all") and key[1] in (o, "all"))
        out["p%s_%s" % key] = dict(
            transactions=len(rows), elements_per_transaction=sorted({int(t["elements"]) for t in rows}), payload_bytes=pay, interface_bytes=itf, slice_capacity_bytes=cap,
            payload_efficiency_vs_interface=pay / itf, payload_efficiency_vs_slice_capacity=pay / cap, padding_bytes=itf - pay,
            transfer_cycles=len(rows), request_cycles=req_c, requested_bytes=req_b, stall_cycles=req_c - len(rows), wait_cycles_sum=sum(waits), wait_cycles_max=max(waits),
            first_request_cycle=first, last_transfer_cycle=last,
            effective_bandwidth_bytes_per_cycle=pay / cycles, window_bandwidth_bytes_per_cycle=pay / (last - first + 1), active_cycle_bandwidth_bytes_per_cycle=pay / len(rows),
            requested_bandwidth_bytes_per_cycle=req_b / cycles, port_share_of_elapsed=len(rows) / cycles)
    return out


def loads_of(txn: list[dict]) -> dict:
    """{(tile, operand): {start, end, cycles, bytes, wait_first, wait_sum, buffer, ctx, block}} - a load is the run of slices of one block for one tile."""
    L = {}
    for t in txn:
        k = (int(t["tile_id"]), t["operand"]); c = int(t["cycle"])
        d = L.setdefault(k, dict(start=c, end=c, cycles=0, bytes=0, request=int(t["first_request_cycle"]), wait_first=int(t["wait_cycles"]), wait_sum=0,
                                 buffer=t["buffer_id"], ctx=int(t["ctx"]), block=int(t["block_id"]), first_txn=int(t["txn_id"])))
        d["end"] = c; d["cycles"] += 1; d["bytes"] += int(t["payload_bytes"]); d["wait_sum"] += int(t["wait_cycles"]); d["last_txn"] = int(t["txn_id"])
    return L


XT = ["a_load_request_cycle", "a_load_start_cycle", "a_load_end_cycle", "a_load_cycles", "a_load_bytes", "a_port_wait_cycles",
      "b_load_request_cycle", "b_load_start_cycle", "b_load_end_cycle", "b_load_cycles", "b_load_bytes", "b_port_wait_cycles",
      "initiation_interval", "completion_interval", "matrix_interval_of_previous", "interval_excess", "operands_ready_cycle", "weight_group_first"]


def extend_tiles(tm: list[dict], txn: list[dict]) -> list[dict]:
    """Per-tile operand delivery and the interval to the previous tile of the partition (all from raw events / transactions)."""
    L = loads_of(txn)
    prev = {}
    for t in tm:
        for o in ("A", "B"):
            d = L.get((t["tile_id"], o))
            if d:
                x = o.lower()
                t[f"{x}_load_request_cycle"], t[f"{x}_load_start_cycle"], t[f"{x}_load_end_cycle"] = d["request"], d["start"], d["end"]
                t[f"{x}_load_cycles"], t[f"{x}_load_bytes"], t[f"{x}_port_wait_cycles"] = d["cycles"], d["bytes"], d["wait_sum"]
        ends = [t.get("a_load_end_cycle"), t.get("b_load_end_cycle")]
        if any(e is not None for e in ends):
            t["operands_ready_cycle"] = max(e for e in ends if e is not None)
        p = prev.get(t["partition_id"])
        t["weight_group_first"] = int(p is None or p["b_block"] != t["b_block"])
        if p and "compute_start_cycle" in t and "compute_start_cycle" in p:
            t["initiation_interval"] = t["compute_start_cycle"] - p["compute_start_cycle"]
            t["completion_interval"] = t["completion_cycle"] - p["completion_cycle"]
            t["matrix_interval_of_previous"] = p["K"] + p["N"] - 1
            t["interval_excess"] = t["initiation_interval"] - t["matrix_interval_of_previous"]
        prev[t["partition_id"]] = t
    return tm


def extend_summary(s: dict, res: dict, tm: list[dict], txn: list[dict], cx: list[dict]) -> dict:
    cnt, run = res["cnt"], res["run"]
    R, C = run["R"], run["C"]
    cyc = s["elapsed_cycles"]
    s["mode"] = MODE[res["cfg"]]; s["experiment"] = run["exp"]; s["role"] = run["role"]
    s["stall_5_2_1"] = {str(p): {c: cnt.get(f"cls2_p{p}_{c}", 0) for c in CLS2} for p in (0, 1)}
    s["operand_delivery"] = operand_metrics(txn, cnt, cyc)
    s["load_port"] = dict(valid_cycles=cnt["load_cycles"], utilization_of_elapsed=cnt["load_cycles"] / cyc, ready="no ready signal in the RTL: ld_valid is a write enable",
                          wait_port_cycles=[cnt["wait_port_cycles_p0"], cnt["wait_port_cycles_p1"]], wait_gap_cycles=[cnt["wait_gap_cycles_p0"], cnt["wait_gap_cycles_p1"]],
                          operand_context_wait_cycles=cnt["operand_ctx_wait_cycles"], operand_context_empty_cycles=cnt["operand_ctx_empty_cycles"],
                          operand_starved_cycles=[cnt["operand_starved_cycles_p0"], cnt["operand_starved_cycles_p1"]])
    s["matrix"] = dict(frozen_cycles=[cnt["frozen_cycles_p0"], cnt["frozen_cycles_p1"]], frozen_by_row_conflict_cycles=[cnt["frozen_row_conflict_cycles_p0"], cnt["frozen_row_conflict_cycles_p1"]],
                       compute_cycles=[cnt["compute_cycles_p0"], cnt["compute_cycles_p1"]], useful_macs=[cnt["macs_p0"], cnt["macs_p1"]])
    s["result_path"] = dict(fifo_rows=run.get("F", 4), fifo_full_cycles=cnt["fifo_full_cycles"], fifo_empty_cycles=cnt["fifo_empty_cycles"], drain_valid_cycles=cnt["drain_valid_cycles"],
                            drain_fire_cycles=cnt["drain_fire_cycles"], drain_blocked_cycles=cnt["drain_valid_cycles"] - cnt["drain_fire_cycles"],
                            writeback_valid_cycles=cnt["writeback_valid_cycles"], writeback_fire_cycles=cnt["writeback_cycles"], sink_ready_cycles=cnt["sink_ready_cycles"],
                            sink_ready_share=cnt["sink_ready_cycles"] / cnt["sim_cycles"])
    # intervals: all, inside a weight group, across weight groups; steady-state window = tiles 3 .. last-1 of a partition (as phase 5.1)
    ii = [t["initiation_interval"] for t in tm if "initiation_interval" in t]
    inside = [t["initiation_interval"] for t in tm if "initiation_interval" in t and not t["weight_group_first"]]
    across = [t["initiation_interval"] for t in tm if "initiation_interval" in t and t["weight_group_first"]]
    ci = [t["completion_interval"] for t in tm if "completion_interval" in t]
    s["intervals"] = dict(initiation=p51._stats(ii), completion=p51._stats(ci), within_weight_group=p51._stats(inside), across_weight_groups=p51._stats(across),
                          excess_over_matrix_interval=p51._stats([t["interval_excess"] for t in tm if "interval_excess" in t]))
    # steady-state utilization: useful products of the tiles whose compute start lies in the window, over the window length (first start of tile 2 .. start of the last tile)
    win = {}
    for p in (0, 1):
        ts = [t for t in tm if t["partition_id"] == p and "compute_start_cycle" in t]
        if len(ts) >= 5:
            a, b = ts[2], ts[-1]
            win[str(p)] = dict(first_tile=a["tile_id"], last_tile_exclusive=b["tile_id"], start_cycle=a["compute_start_cycle"], end_cycle_exclusive=b["compute_start_cycle"],
                               useful_macs=sum(t["M"] * t["K"] * t["N"] for t in ts[2:-1]))
    if win:
        length = max(w["end_cycle_exclusive"] - w["start_cycle"] for w in win.values())
        s["steady_state"] = dict(window=win, definition="per partition: from the compute start of its third tile to the compute start of its last tile; the products of the tiles started inside the window "
                                 "are divided by (physical cells x longest window)", utilization=sum(w["useful_macs"] for w in win.values()) / (R * C * length), window_cycles=length)
    else:
        s["steady_state"] = None
    wr = [t for t in tm if t.get("b_load_cycles")]
    s["weight_reload"] = dict(reloads=len(wr), cycles_per_reload=p51._stats([t["b_load_cycles"] for t in wr]),
                              activation_loads=sum(1 for t in tm if t.get("a_load_cycles")), cycles_per_activation_load=p51._stats([t["a_load_cycles"] for t in tm if t.get("a_load_cycles")]),
                              reuse_factor=(len(tm) / len({(t["partition_id"], t["b_block"]) for t in tm})) if tm else None)
    chk = s["consistency"]
    chk["cls2_sum_to_cycles"] = all(sum(s["stall_5_2_1"][str(p)].values()) == cnt["sim_cycles"] for p in (0, 1))
    chk["transactions_equal_load_cycles"] = len(txn) == cnt["load_cycles"] == cnt["transactions"]
    chk["payload_equals_bytes_loaded"] = sum(int(t["payload_bytes"]) for t in txn) == cnt["bytes_loaded"]
    chk["cycle_rows"] = len(cx) == cnt["sim_cycles"]
    chk["cycle_macs"] = sum(int(r["mac0"]) + int(r["mac1"]) for r in cx) == s["valid_mac_operations"]
    s["consistent"] = all(chk.values())
    return s


def config_of(res: dict, versions: dict) -> dict:
    run, wl, cfg = res["run"], res["wl"], res["cfg"]
    ovl = p51.CONFIGS[cfg]
    R, C, KMAX, F = run["R"], run["C"], run["KMAX"], run.get("F", 4)
    LD = max(KMAX, C)
    o = {k: v for k, v in run["opts"].items() if k != "prof"}
    srcs = p51.SRC[ovl] + p51.COMMON + ["tb/mx/tb_mxs.sv", "tb/p51.py", "tb/p521.py"]
    shapes = sorted({(j["m"], j["k"], j["n"]) for j in wl["jobs"]})
    nb = len({(j["part"], j["b"]) for j in wl["jobs"]})
    return dict(
        workload_id=run["id"], experiment=run["exp"], role=run["role"], purpose=run["why"], origin=run["origin"], configuration=cfg, execution_mode=MODE[cfg], evidence="RTL_SIMULATED",
        git_base_commit=p51._git("rev-parse", "HEAD"), source_sha256_16={s: hashlib.sha256(open(os.path.join(ROOT, s), "rb").read()).hexdigest()[:16] for s in srcs},
        tools=versions, simulation_command=res["sim_cmd"], reproduce=f"python3 tb/p521.py bench  (all runs; `bench {run['id']}` simulates this one without rewriting the results)",
        random_seeds=dict(workload_data_and_shapes=run["workload"].get("seed", 1), bench_sink_and_stall_lfsr=run.get("seed", 1)),
        array=dict(R=R, C=C, cells=R * C, partitions="FULL: one R x C array; SPLIT: two (R/2) x C partitions (row cut)", partition_rows=R // 2, KMAX=KMAX),
        rtl=dict(module="mx_engine" if ovl == 0 else "mx_stream", NC=(None if ovl == 0 else (2 if ovl == 2 else 1)), W=48, S=24, PART=1, job_slots_per_partition=(1 if ovl == 0 else 2),
                 accumulator_banks=1, converter_banks=1),
        workload=dict(spec=run["workload"], sha256=wl["sha256"], tiles=len(wl["jobs"]), tile_shapes_m_k_n=shapes[:12], distinct_shapes=len(shapes),
                      execution_modes=sorted({("FULL" if j["full"] else ("SPLIT shared weights" if j["shared"] else "SPLIT")) for j in wl["jobs"]}),
                      useful_macs=wl["macs"], operand_blocks=dict(A=wl["blocks_a"], B=wl["blocks_b"]),
                      weight_reuse=dict(tiles_per_weight_block=len(wl["jobs"]) / nb, policy="a block already held by an operand context is not loaded again (see workload.spec res)")),
        operand_data_types=dict(A="BF16 (2 bytes per element)", B="BF16 (2 bytes per element)", accumulator="fixed window W = 48, S = 24", result="binary32 (4 bytes per element)"),
        operand_interface=dict(kind="write-enable slice port of the engine, driven by the bench's sequencer from an ideal source (no SRAM is modelled)", data_bits=LD * 16, data_bytes=LD * 2,
                               a_slice="one A row: up to KMAX elements, ld_cnt = K valid", b_slice="one B row (one k index): C elements, ld_cnt = N valid", a_slice_capacity_bytes=2 * KMAX,
                               b_slice_capacity_bytes=2 * C, ready_signal=None, ports=1, shared_by="A and B of both partitions",
                               arbitration={0: "round robin per slice", 1: "partition 0 first (as rtl/pe/pe_top.v)", 2: "round robin per tile"}[o.get("ldpol", 2)], slice_gap_cycles=o.get("ldgap", 0)),
        operand_buffer_capacity=dict(contexts_per_buffer=(2 if ovl == 2 else 1), a_rows=R, a_row_elements=KMAX, b_rows=KMAX, b_row_elements=C, b_buffers=2),
        result_path=dict(fifo_rows=F, epilogue_register_rows=1, converter="one bank shared by both partitions, one row per cycle"),
        backpressure=dict(sink={0: "always ready", 1: f"random, ready with probability {o.get('sinkp', 12)}/16 (LFSR, seed above)", 2: f"ready one cycle in {o.get('sinkn', 2)}"}[o.get("sinkmode", 0)],
                          injected_partition_stalls=bool(o.get("stall", 0))),
        time_base="cycle counts only. A cycle is the number of rising clock edges since the end of reset; an event at cycle c happened in the clock cycle that ended at edge c. "
                  "In the trace files 1 microsecond on the time axis = 1 clock cycle. No clock period is assumed.",
        files=["config.json", "summary.json", "events.jsonl.gz", "tile_metrics.csv", "operand_transactions.csv.gz", "cycle_counters.csv.gz", "stall_breakdown.csv"])


FLAGS = p51_flags = ["load_port_busy", "out_fifo_full", "sink_not_ready", "ext_stall_p0", "ext_stall_p1", "converter_contention", "frozen_p0", "frozen_p1", "staged_p0", "staged_p1",
                     "no_operand_ctx_p0", "no_operand_ctx_p1", "load_throttled"]


def write_run(res: dict, versions: dict):
    run, cfg = res["run"], res["cfg"]
    d = os.path.join(OUT, "workloads", run["exp"], run["id"], cfg)
    os.makedirs(d, exist_ok=True)
    json.dump(config_of(res, versions), open(os.path.join(d, "config.json"), "w"), indent=1)
    json.dump(res["summary"], open(os.path.join(d, "summary.json"), "w"), indent=1)
    ev = io.StringIO()
    for e in res["events"]:
        ev.write(json.dumps(dict(run_id=run["id"], configuration=cfg, cycle=int(e["cycle"]), event_type=e["event"], tile_id=int(e["tile"]), partition_id=int(e["part"]),
                                 execution_mode=e["mode"], buffer_id=e["buf"], resource_id=int(e["res"]), stall_reason=e["reason"], arg=int(e["arg"])), separators=(",", ":")) + "\n")
    p51._gz(os.path.join(d, "events.jsonl.gz"), ev.getvalue())
    cols = p51.TILE_COLS + XT
    with open(os.path.join(d, "tile_metrics.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow(cols); w.writerows([[run["id"]] + [t.get(c, "") for c in cols[1:]] for t in res["tiles"]])
    p51._gz(os.path.join(d, "operand_transactions.csv.gz"), res["txn_text"])
    p51._gz(os.path.join(d, "cycle_counters.csv.gz"), res["cx_text"])
    s, cnt = res["summary"], res["cnt"]
    with open(os.path.join(d, "stall_breakdown.csv"), "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["kind", "partition_id", "name", "cycles", "share_of_simulated_cycles"])
        for p in (0, 1):
            for c in CLS2:
                w.writerow(["primary_5_2_1", p, c, s["stall_5_2_1"][str(p)][c], round(s["stall_5_2_1"][str(p)][c] / cnt["sim_cycles"], 6)])
        for p in (0, 1):
            for c in p51.CLASSES:
                w.writerow(["primary_5_1", p, c, s["stall"][str(p)][c], round(s["stall"][str(p)][c] / cnt["sim_cycles"], 6)])
        for f in FLAGS:                                    # independent conditions: they overlap each other and the primary classes, so they do not sum to the cycles
            w.writerow(["overlapping_condition", "", f, cnt[f"flag_{f}"], round(cnt[f"flag_{f}"] / cnt["sim_cycles"], 6)])
        for p in (0, 1):
            for k in ("wait_port_cycles", "wait_gap_cycles", "frozen_cycles", "frozen_row_conflict_cycles", "operand_starved_cycles"):
                w.writerow(["overlapping_condition", p, k, cnt[f"{k}_p{p}"], round(cnt[f"{k}_p{p}"] / cnt["sim_cycles"], 6)])
        for k in ("fifo_full_cycles", "fifo_empty_cycles", "drain_valid_cycles", "drain_fire_cycles", "writeback_valid_cycles", "sink_ready_cycles", "operand_ctx_wait_cycles"):
            w.writerow(["overlapping_condition", "", k, cnt[k], round(cnt[k] / cnt["sim_cycles"], 6)])


def execute(runs, cfgs=CFGS, quiet=False):
    os.makedirs(WORK, exist_ok=True)
    res, _ = p51.execute(runs, cfgs=cfgs, workdir=WORK, quiet=True)
    for r in res:
        pfx = os.path.join(WORK, f"{r['run']['id']}.{r['cfg']}")
        r["txn_text"] = open(pfx + ".txn").read().replace(",A ,", ",A,").replace(",A\0,", ",A,")      # the bench pads the one-letter buffer name
        r["cx_text"] = merge_cycles(open(pfx + ".cx").read(), r["cyc"])
        txn = list(csv.DictReader(io.StringIO(r["txn_text"]))); cx = list(csv.DictReader(io.StringIO(r["cx_text"])))
        r["tiles"] = extend_tiles(r["tiles"], txn)
        r["summary"] = extend_summary(r["summary"], r, r["tiles"], txn, cx)
        if not quiet:
            s = r["summary"]
            print(f"{r['run']['id']:34s} {MODE[r['cfg']]}  {'PASS' if r['ok'] else 'FAIL'}  cycles {s.get('elapsed_cycles', 0):6d}  util {s.get('matrix_utilization', 0):.3f}  consistent {s.get('consistent')}"
                  + ("  " + "; ".join(r["errors"][:2]) if r["errors"] else "") + ("" if s.get("consistent") else "  " + str([k for k, v in s["consistency"].items() if not v])), flush=True)
    return res


def bench(filt=None):
    runs = [r for r in suite() if not filt or filt in r["id"]]
    t0 = time.time()
    res = execute(runs)
    bad = [r for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"{len(res)} runs in {time.time() - t0:.0f} s, {len(bad)} failing or inconsistent")
    if filt:
        print("(filtered run: results/phase5_2_1 not rewritten)")
        return 1 if bad else 0
    versions = p51.tool_versions()
    if os.path.isdir(os.path.join(OUT, "workloads")):
        shutil.rmtree(os.path.join(OUT, "workloads"))
    for r in res:
        write_run(r, versions)
    if True:
        json.dump(dict(phase="5.2.1 operand delivery audit and baseline calibration", git_base_commit=p51._git("rev-parse", "HEAD"), tools=versions,
                       runs=[dict(workload_id=r["id"], experiment=r["exp"], role=r["role"], purpose=r["why"], origin=r["origin"], array=f"{r['R']}x{r['C']}", KMAX=r["KMAX"], fifo_rows=r.get("F", 4),
                                  options={k: v for k, v in r["opts"].items() if k != "prof"}) for r in runs],
                       results={c: dict(runs=sum(1 for r in res if r["cfg"] == c), passed=sum(r["ok"] for r in res if r["cfg"] == c),
                                        consistent=sum(bool(r["summary"].get("consistent")) for r in res if r["cfg"] == c)) for c in CFGS}),
                  open(os.path.join(OUT, "runs.json"), "w"), indent=1)
    return 1 if bad else 0


def verify51():
    """The extended bench must reproduce phase 5.1 exactly: every summary of the 137 x 3 committed runs."""
    runs = p51.bench_suite()
    work = os.path.join(WORK, "v51"); os.makedirs(work, exist_ok=True)
    res, _ = p51.execute(runs, cfgs=CFGS, workdir=work, quiet=True)
    ref = {c: json.load(open(os.path.join(ROOT, "results", "phase5_1", c, "summary.json"))) for c in CFGS}
    diff = [(r["run"]["id"], r["cfg"]) for r in res if json.loads(json.dumps(r["summary"])) != ref[r["cfg"]][r["run"]["id"]] or not r["ok"]]
    print(f"{len(res)} phase-5.1 runs re-simulated on the extended bench, {len(diff)} differ from results/phase5_1" + (": " + str(diff[:6]) if diff else ""))
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(what="every phase-5.1 benchmark run re-simulated with the phase-5.2.1 bench (profiling observers compiled in, +prof off); the complete summary of each run "
                        "(cycles, intervals, utilization, stall classes, overlap, occupancy, data movement) compared with results/phase5_1/<configuration>/summary.json",
                   runs=len(res), identical=len(res) - len(diff), different=[f"{a}/{b}" for a, b in diff], tool=p51.tool_versions()["simulator"], command="python3 tb/p521.py verify51"),
              open(os.path.join(OUT, "phase5_1_reproduction.json"), "w"), indent=1)
    return 1 if diff else 0


def wave():
    """Representative waveforms: the SPLIT contention workload and the backpressure workload, full streaming, at 8x8 scale so the files stay small."""
    os.makedirs(WORK, exist_ok=True)
    T = p51.tiles
    reps = [dict(p51._run("p521_wave_split_indep_8x8", 8, 8, 16, T(6, 4, 16, 8, full=0, split_both=True, seed=3)), cfg="full_streaming"),
            dict(p51._run("p521_wave_backpressure_8x8", 8, 8, 16, T(6, 8, 16, 8, res="resident", seed=33), opts=dict(sinkmode=1, sinkp=8), seed=8), cfg="full_streaming"),
            dict(p51._run("p521_wave_fresh_8x8", 8, 8, 16, T(6, 8, 16, 8, seed=8)), cfg="compute_drain_overlap")]
    out = []
    for r in reps:
        vcd = os.path.join(WORK, f"{r['id']}.{r['cfg']}.vcd")
        res = p51.run_one(r, r["cfg"], WORK, waves=vcd)
        sha = hashlib.sha256(open(vcd, "rb").read()).hexdigest()
        out.append(dict(file=os.path.relpath(vcd, ROOT), committed=False, bytes=os.path.getsize(vcd), sha256=sha, passed=res["ok"], configuration=r["cfg"], array="8x8, KMAX 16",
                        workload=r["workload"], options=r["opts"], cycles=res["cnt"].get("cycles"), command="python3 tb/p521.py wave", scope="tb_mxs (bench, engine, drain_fwd), all signals"))
        print(("PASS" if res["ok"] else "FAIL"), out[-1]["file"], f"{out[-1]['bytes'] / 1e6:.1f} MB", sha[:16])
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(tool=p51.tool_versions()["simulator"], note="VCD files are not committed; the command regenerates them, the SHA-256 is of the file produced by the tool version named here",
                   waveforms=out), open(os.path.join(OUT, "waveforms.json"), "w"), indent=1)
    return 0


def smoke():
    """The profiling observers on small arrays (8x8, KMAX 16): what CI runs. Older Verilator releases cannot build the
    KMAX = 1024 elaboration of the benchmark runs (BLKLOOPINIT on the operand buffer write loop), so CI does not run those."""
    T = p51.tiles
    runs = [p51._run("p521_smoke_fresh", 8, 8, 16, T(8, 8, 16, 8, seed=8)),
            p51._run("p521_smoke_split", 8, 8, 16, T(8, 4, 16, 8, full=0, split_both=True, seed=3)),
            p51._run("p521_smoke_prefill", 8, 8, 16, dict(seed=41, segs=[dict(full=1, parts={"0": [dict(count=4, m=8, k=16, n=8, res="weight") for _ in range(3)]})])),
            p51._run("p521_smoke_backpressure", 8, 8, 16, T(8, 8, 16, 8, res="resident", seed=33), opts=dict(sinkmode=1, sinkp=8), seed=8)]
    for r in runs:
        r.update(exp="smoke", role="smoke", why="", origin="", cyc=True, opts=dict(r["opts"], prof=1))
    res = execute(runs)
    bad = [r for r in res if not r["ok"] or not r["summary"].get("consistent")]
    print(f"{len(res)} runs, {len(bad)} failing or inconsistent")
    return 1 if bad else 0


def main():
    a = sys.argv[1:]
    if a and a[0] == "smoke":
        return smoke()
    if a and a[0] == "bench":
        return bench(a[1] if len(a) > 1 else None)
    if a and a[0] == "verify51":
        return verify51()
    if a and a[0] == "wave":
        return wave()
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main())
