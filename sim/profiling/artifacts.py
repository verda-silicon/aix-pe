"""Profiling artifacts of one experiment from the raw outputs of pe_sim (docs/07_performance_counters.md).

    build(outdir, raw_prefix, workload, counters, ...) writes summary.json, counters.json, tile_metrics.csv, events.jsonl.gz, perfetto.json

Everything here is computed from files the simulation wrote (PREFIX.ev .cx .txn .wtx .dtx .gtx) and from its counters. Nothing is
estimated; a quantity the simulation did not observe is absent, not zero.
Perfetto: Chrome trace-event JSON (open in ui.perfetto.dev). One cycle is one microsecond on the time axis.
"""
import csv, gzip, json, os, statistics

CLS2 = ["COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_MEMORY_PORT", "WAIT_ACC_CONTEXT", "WAIT_ACC_ROW", "WAIT_RESULT_FIFO", "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT", "MODE_TRANSITION",
        "DEPENDENCY", "INJECTED_STALL", "OTHER", "WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE", "WAIT_L0_RESPONSE", "WAIT_DMA"]
SEQ = ["NONE", "NO_TILE", "WAIT_SEGMENT", "ARRIVAL", "WAIT_CONTEXT", "LOAD", "WAIT_PORT", "GAP", "ISSUE", "WAIT_READER", "WAIT_FEEDER", "WAIT_LANDING", "WAIT_L0", "WAIT_DEPENDENCY", "WAIT_DMA", "WAIT_CONVERTER_SLOT"]


def _rows(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [{k: v.strip() for k, v in r.items()} for r in csv.DictReader(f)]


def tile_metrics(ev, w):
    T = {t["id"]: dict(tile_id=t["id"], partition_id=t["partition"], mode="FULL" if t["full"] else "SPLIT", M=t["m"], K=t["k"], N=t["n"], shared_b=t["shared_b"], useful_macs=t["m"] * t["k"] * t["n"]) for t in w["tiles"]}
    first = {"accept": "accepted_cycle", "mac_first": "first_product_cycle", "inject_first": "first_inject_cycle", "done": "done_cycle", "complete": "completion_cycle"}
    last = {"mac_last": "last_product_cycle", "inject_last": "last_inject_cycle"}
    for e in ev:
        t = int(e["tile"])
        if t < 0 or t not in T or e["event"] in ("gvu_start", "gvu_end"):
            continue
        r, c, k = T[t], int(e["cycle"]), e["event"]
        if k in first:
            r.setdefault(first[k], c)
        elif k in last:
            r[last[k]] = c
        elif k == "load_start":
            r.setdefault("load_start_cycle", c); r.setdefault(f"load_start_{e['buf'][0]}_cycle", c)
        elif k == "load_end":
            r["load_end_cycle"] = c; r[f"load_end_{e['buf'][0]}_cycle"] = c
        elif k == "drain_row":
            r.setdefault("first_drain_cycle", c); r["last_drain_cycle"] = c
        elif k == "wb_row":
            r.setdefault("first_writeback_cycle", c); r["last_writeback_cycle"] = c
    # a tile "waited for DMA" if the sequencer was in WAIT_DMA for its partition at some cycle before its first beat was requested and after the tile before it was accepted
    prev = {}
    for t in sorted(T):
        r = T[t]
        a, c = r.get("accepted_cycle"), r.get("completion_cycle")
        r["tile_latency_cycles"] = (c - a) if a is not None and c is not None else None
        r["load_to_completion_cycles"] = (c - r["load_start_cycle"]) if c is not None and "load_start_cycle" in r else None
        r["result_visibility_cycles"] = (c - r["last_drain_cycle"]) if c is not None and "last_drain_cycle" in r else None      # last accumulator row drained -> result committed in L0
        r["operands_reused"] = int("load_start_cycle" not in r)
        p = r["partition_id"] if r["mode"] == "SPLIT" else 0
        r["initiation_interval_cycles"] = (a - prev[p]) if a is not None and p in prev else None
        if a is not None:
            prev[p] = a
            if r["mode"] == "FULL":
                prev[1] = a
    return [T[t] for t in sorted(T)]


TILE_COLS = ["tile_id", "partition_id", "mode", "M", "K", "N", "shared_b", "useful_macs", "operands_reused", "load_start_cycle", "load_start_A_cycle", "load_end_A_cycle", "load_start_B_cycle", "load_end_B_cycle", "load_end_cycle",
             "accepted_cycle", "first_inject_cycle", "first_product_cycle", "last_inject_cycle", "last_product_cycle", "first_drain_cycle", "last_drain_cycle", "first_writeback_cycle", "last_writeback_cycle", "done_cycle",
             "completion_cycle", "tile_latency_cycles", "load_to_completion_cycles", "result_visibility_cycles", "initiation_interval_cycles"]


def _stat(v):
    v = [x for x in v if x is not None]
    return dict(n=len(v), min=min(v), mean=round(statistics.mean(v), 3), max=max(v)) if v else dict(n=0)


def summary(cnt, tm, w, cx, wtx, host):
    hw = w["hardware"]
    cyc, R, C, WB, NB = cnt["cycles"], hw["R"], hw["C"], hw["L0WB"], hw["L0NB"]
    macs = cnt["macs_p0"] + cnt["macs_p1"]
    g = lambda k, d=None: cnt.get(k, d)
    per = lambda x: round(x / cyc, 5) if cyc else None
    full = [t for t in tm if t["mode"] == "FULL"]
    s = dict(evidence="RTL-SIMULATED", cycles=cyc, simulated_cycles=cnt["sim_cycles"], tiles=cnt["tiles"])
    s["matrix"] = dict(total_execution_cycles=cyc, compute_active_cycles=g("compute_cycles"), useful_mac_operations=macs, matrix_utilization=round(macs / (R * C * cyc), 5),
                       mac_cells_peak=g("mac_cells_max"), tile_latency_cycles=_stat([t["tile_latency_cycles"] for t in tm]), initiation_interval_cycles=_stat([t["initiation_interval_cycles"] for t in tm]),
                       full_tiles=len(full), split_tiles=len(tm) - len(full),
                       partition_compute_cycles=[g("compute_cycles_p0"), g("compute_cycles_p1")], partition_useful_macs=[g("macs_p0"), g("macs_p1")],
                       partition_utilization=[round(g("macs_p0") / ((R if full and len(full) == len(tm) else R // 2) * C * cyc), 5) if len(full) in (0, len(tm)) else None,
                                              round(g("macs_p1") / ((R // 2) * C * cyc), 5) if not full else None])
    s["operand_supply"] = dict(operand_load_cycles=[g("load_cycles_p0"), g("load_cycles_p1")], bytes_loaded=g("bytes_loaded"), bytes_reused=g("bytes_reused"),
                               operand_starved_cycles=[g("operand_starved_cycles_p0"), g("operand_starved_cycles_p1")], wait_reader_cycles=[g("wait_source_cycles_p0"), g("wait_source_cycles_p1")],
                               wait_l0_response_cycles=[g("wait_l0_cycles_p0"), g("wait_l0_cycles_p1")], reader_stall_cycles=g("l0_reader0_stall_cycles"),
                               operand_context_occupancy_mean=per(g("operand_ctx_sum", 0)), operand_context_occupancy_max=g("operand_ctx_max"), operand_context_wait_cycles=g("operand_ctx_wait_cycles"),
                               load_compute_overlap_cycles=[g("load_compute_cycles_p0"), g("load_compute_cycles_p1")], load_compute_drain_overlap_cycles=[g("load_compute_drain_cycles_p0"), g("load_compute_drain_cycles_p1")])
    rd, wr = [g(f"l0_bank{b}_reads", 0) for b in range(NB)], [g(f"l0_bank{b}_writes", 0) for b in range(NB)]
    nwc = 2 + hw["DMA"] + hw["GVU"]
    names = ["result_writer"] + (["dma"] if hw["DMA"] else []) + (["vector_client"] if hw["GVU"] else []) + ["external_writer"]
    s["memory"] = dict(l0_read_bytes=sum(rd) * WB, l0_write_bytes=sum(wr) * WB, bank_reads=rd, bank_writes=wr, bank_read_utilization=[per(x) for x in rd], bank_write_utilization=[per(x) for x in wr],
                       bank_read_conflict_cycles=[g(f"l0_bank{b}_conflict_cycles", 0) for b in range(NB)], bank_write_conflict_cycles=[g(f"l0_bank{b}_ww_conflict_cycles", 0) for b in range(NB)],
                       write_wait={names[c]: dict(max=g(f"wwait_c{c}_max"), sum=g(f"wwait_c{c}_sum"), histogram_le_0_1_2_4_8_16_32_64_more=[g(f"wwait_c{c}_h{k}") for k in range(9)]) for c in range(nwc)},
                       same_cycle_read_write_hazards=g("same_cycle_read_write_hazards"), final_memory_mismatches=g("l0_image_mismatches"))
    if hw["DMA"]:
        s["memory"]["dma"] = dict(transfers=g("dma_transfers"), words=g("dma_words"), bytes=g("dma_physical_bytes"), accepted_bytes_per_cycle=per(g("dma_physical_bytes", 0)), lane_wait_cycles=g("dma_lane_wait_cycles"),
                                  link_limited_cycles=g("dma_link_limited_cycles"), no_region_cycles=g("dma_no_region_cycles"), busy_cycles=g("dma_busy_cycles"), wait_dma_cycles=[g("wait_dma_cycles_p0"), g("wait_dma_cycles_p1")])
        if hw["INGQ"]:
            s["memory"]["dma"]["ingress"] = dict(capacity_words=hw["INGQ"], level_max_words=g("ingress_level_max"), level_mean_words=per(g("ingress_level_sum", 0)), full_cycles=g("ingress_full_cycles"), empty_cycles=g("ingress_empty_cycles"),
                                                 link_backpressure_cycles=g("link_backpressure_cycles"), link_words_offered=g("link_words_offered"), link_words_accepted=g("link_words_accepted"), credit_starved_cycles=g("link_credit_starved_cycles"))
        else:
            s["memory"]["dma"]["ingress"] = dict(model="abstract credit link (no ingress buffer RTL)", credit_max_bytes=g("dma_ingress_millibytes_max", 0) / 1000)
    lat = [int(r["commit_cycle"]) - int(r["first_request_cycle"]) for r in wtx if r["client"] == "result"]
    s["result_pipeline"] = dict(converter_active_cycles=g("drain_cycles"), converter_utilization=per(g("drain_cycles", 0)), converter_contention_cycles=g("flag_converter_contention"),
                                result_fifo_rows=hw["F"], result_fifo_level_mean=per(g("fifo_level_sum", 0)), result_fifo_level_max=g("fifo_level_max"), result_fifo_full_cycles=g("fifo_full_cycles"),
                                drain_stall_cycles=(g("drain_valid_cycles", 0) - g("drain_fire_cycles", 0)), writeback_rows=g("wbk_rows"), writeback_row_latency_cycles=_stat(lat),
                                writeback_lane_wait_cycles=g("wbk_lane_wait_cycles"), result_path_hold_cycles=g("wbk_result_path_hold_cycles"),
                                result_visibility_cycles=_stat([t["result_visibility_cycles"] for t in tm]), compute_drain_overlap_cycles=g("compute_drain_cycles"))
    if hw["GVU"]:
        s["vector_traffic"] = dict(synthetic=True, operations=g("gvu_operations"), critical_operations=g("gvu_critical_operations"), words_read=g("gvu_words_read"), words_written=g("gvu_words_written"),
                                   read_lane_wait_cycles=g("gvu_read_lane_wait_cycles"), write_lane_wait_cycles=g("gvu_write_lane_wait_cycles"), latency_max_cycles=g("gvu_latency_max"), busy_cycles=g("gvu_busy_cycles"))
    s["control"] = dict(dependency_stall_cycles=[g("wait_dependency_cycles_p0"), g("wait_dependency_cycles_p1")], wait_vector_operation_cycles=[g("wait_gvu_cycles_p0"), g("wait_gvu_cycles_p1")],
                        injected_stall_cycles=[g("cls_p0_INJECTED_STALL"), g("cls_p1_INJECTED_STALL")], mode_switch_cycles=[g("cls_p0_MODE_SWITCH"), g("cls_p1_MODE_SWITCH")],
                        queue_occupancy="not implemented: no instruction queues in this subsystem", semaphore_waits="not implemented: no semaphore engine in this subsystem",
                        timeout=bool(cyc and cnt["sim_cycles"] > w["sim"]["max_cycles"]), forward_progress="every tile completed" if cnt["tiles"] == len(w["tiles"]) else f"{cnt['tiles']} of {len(w['tiles'])} tiles completed")
    s["host"] = host
    return s


def events(ev, txn, wtx, dtx, gtx):
    out = [dict(type="event", cycle=int(e["cycle"]), event=e["event"], tile=int(e["tile"]), partition=int(e["part"]), mode=e["mode"], buffer=e["buf"], index=int(e["res"]), state=e["reason"], arg=int(e["arg"])) for e in ev]
    num = lambda r: {k: (int(v) if v.lstrip("-").isdigit() else v) for k, v in r.items()}
    out += [dict(type="operand_beat", **num(r)) for r in txn] + [dict(type="l0_write", **num(r)) for r in wtx] + [dict(type="dma_transfer", **num(r)) for r in dtx] + [dict(type="vector_operation", **num(r)) for r in gtx]
    key = lambda e: (e.get("cycle", e.get("commit_cycle", e.get("done_cycle", 0))), ["event", "operand_beat", "l0_write", "dma_transfer", "vector_operation"].index(e["type"]))
    return sorted(out, key=key)


def _rle(vals):
    """[(start index, length, value)] of equal runs"""
    out, s = [], 0
    for i in range(1, len(vals) + 1):
        if i == len(vals) or vals[i] != vals[s]:
            out.append((s, i - s, vals[s])); s = i
    return out


def perfetto(cx, tm, wtx, dtx, gtx, w, title, proto=None):
    """Chrome trace-event JSON. A slice is something the simulation observed in those cycles; a gap is the absence of it."""
    hw = w["hardware"]; NB = hw["L0NB"]
    E, tracks = [], {}

    def track(group, name):
        pid = ["Matrix engine", "Operand supply", "L0 memory", "DMA", "Result pipeline", "Synthetic vector traffic", "Control", "Backpressure", "Protocol"].index(group) + 1
        if (pid, name) not in tracks:
            if not any(p == pid for p, _ in tracks):
                E.append(dict(ph="M", pid=pid, name="process_name", args=dict(name=group)))
                E.append(dict(ph="M", pid=pid, name="process_sort_index", args=dict(sort_index=pid)))
            tracks[(pid, name)] = len([1 for p, _ in tracks if p == pid]) + 1
            E.append(dict(ph="M", pid=pid, tid=tracks[(pid, name)], name="thread_name", args=dict(name=name)))
            E.append(dict(ph="M", pid=pid, tid=tracks[(pid, name)], name="thread_sort_index", args=dict(sort_index=tracks[(pid, name)])))
        return pid, tracks[(pid, name)]

    def sl(group, name, label, c0, dur, **args):
        pid, tid = track(group, name)
        E.append(dict(ph="X", pid=pid, tid=tid, name=str(label), ts=c0, dur=max(dur, 1), args=args))      # a state observed at the edge that ends cycle c occupies [c, c + 1)

    def runs(group, name, col, label, skip=("0", "", "-1")):
        for s, n, v in _rle([r[col] for r in cx]):
            if v not in skip:
                sl(group, name, label(v) if callable(label) else label, int(cx[s]["cycle"]), n)

    def counter(group, name, col, scale=1):
        pid, _ = track(group, name)
        for s, n, v in _rle([r[col] for r in cx]):
            E.append(dict(ph="C", pid=pid, name=name, ts=int(cx[s]["cycle"]), args={name: int(v) * scale}))

    if cx:
        for p in (0, 1):
            runs("Matrix engine", f"Matrix partition {p}: state", f"pstate{p}", lambda v: CLS2[int(v)], skip=("1", "3"))
            counter("Matrix engine", f"Matrix partition {p}: useful products per cycle", f"mac{p}")
            runs("Control", f"Sequencer partition {p}", f"seq{p}", lambda v: SEQ[int(v)], skip=("0", "1"))
            for s, n, v in _rle([(int(r["dependency_wait"]) >> p) & 1 for r in cx] if "dependency_wait" in cx[0] else []):
                if v:
                    sl("Control", f"Dependency stall, partition {p}", "waits for a producer", int(cx[s]["cycle"]), n)
            for s, n, v in _rle([(int(r["dma_wait"]) >> p) & 1 for r in cx] if "dma_wait" in cx[0] else []):
                if v:
                    sl("Control", f"Operand not resident (waits for DMA), partition {p}", "waits for DMA", int(cx[s]["cycle"]), n)
        runs("Result pipeline", "Converter (accumulator row drained)", "drain_part", lambda v: f"partition {v}", skip=("-1",))
        runs("Result pipeline", "Converter contention", "converter_contention", "both partitions have a final row")
        counter("Result pipeline", "Result FIFO rows", "fifo")
        runs("Result pipeline", "Result FIFO full", "fifo_full", "full")
        if "l0_bank_read" in cx[0]:
            for b in range(NB):
                for col, what in (("l0_bank_read", "read"), ("l0_bank_write", "write"), ("l0_bank_conflict", "read request not granted"), ("l0_bank_write_write_conflict", "write request not granted")):
                    if col in cx[0]:
                        for s, n, v in _rle([(int(r[col]) >> b) & 1 for r in cx]):
                            if v:
                                sl("L0 memory", f"L0 bank {b}: {what}", what, int(cx[s]["cycle"]), n)
        if "dma_busy" in cx[0] and hw["DMA"]:
            runs("DMA", "DMA engine busy", "dma_busy", "busy")
            counter("DMA", "DMA words taken per cycle", "dma_words_taken")
            runs("DMA", "DMA link limited", "dma_link_limited", "no word offered by the link")
            if hw["INGQ"] and "ingress_level_words" in cx[0]:
                counter("DMA", "Ingress buffer words", "ingress_level_words")
        if "gvu_busy" in cx[0] and hw["GVU"]:
            runs("Synthetic vector traffic", "Vector client busy", "gvu_busy", "busy")
            runs("Synthetic vector traffic", "Vector client: critical operation", "gvu_critical", "critical")
            counter("Synthetic vector traffic", "Longest write wait (cycles)", "write_wait_age_max")
    def inst(group, name, label, c, **args):
        pid, tid = track(group, name)
        E.append(dict(ph="i", s="t", pid=pid, tid=tid, name=str(label), ts=c, args=args))

    # ---- PE-1.1: the events of the memory interface contract (docs/16): acceptance, beats, commit, completion, release, backpressure
    for r in dtx:
        if int(r["descriptor_cycle"]) >= 0:
            inst("DMA", "DMA descriptor acceptance", f"{r['operand']}{r['block_id']} accepted", int(r["descriptor_cycle"]), words=int(r["words"]), after_tile=int(r["after_tile"]))
            inst("DMA", "DMA descriptor completion (last word committed)", f"{r['operand']}{r['block_id']} complete", int(r["done_cycle"]), words=int(r["words"]))
            if int(r["eligible_cycle"]) >= 0 and int(r["descriptor_cycle"]) > int(r["eligible_cycle"]):
                sl("DMA", "DMA descriptor waiting for the engine (request to acceptance)", f"{r['operand']}{r['block_id']}", int(r["eligible_cycle"]), int(r["descriptor_cycle"]) - int(r["eligible_cycle"]))
    if cx and "dma_lane_grant" in cx[0] and hw["DMA"]:
        for s_, n_, v in _rle([bin(int(r["dma_lane_grant"])).count("1") for r in cx]):
            if v:
                sl("DMA", "Destination write commit (DMA words granted by their banks)", f"{v} word(s) per cycle", int(cx[s_]["cycle"]), n_)
        for s_, n_, v in _rle([int(int(r["dma_lane_valid"]) & ~int(r["dma_lane_grant"]) != 0) for r in cx]):
            if v:
                sl("Backpressure", "DMA write lanes waiting for a bank grant", "waiting", int(cx[s_]["cycle"]), n_)
    if cx and "link_words_accepted" in cx[0] and hw["DMA"] and hw["INGQ"]:
        counter("DMA", "Beat acceptance: link words accepted per cycle", "link_words_accepted")
        for s_, n_, v in _rle([int(int(r["link_words_offered"]) > int(r["link_words_accepted"])) for r in cx]):
            if v:
                sl("Backpressure", "Link backpressure (words offered and not accepted)", "ingress full or width limit", int(cx[s_]["cycle"]), n_)
    if cx and "wb_result_path_hold" in cx[0]:
        runs("Backpressure", "Result path held by the writer (row waiting for bank grants)", "wb_result_path_hold", "held")
    if cx:
        runs("Backpressure", "Result FIFO full (engine drain blocked)", "fifo_full", "full")
    for t in tm:      # dependency release: a tile whose operands had to arrive by DMA starts loading when the block is resident
        if t.get("load_start_cycle") is not None and t.get("waited_for_dma"):
            inst("Control", "Dependency release (operand block resident after DMA completion)", f"tile {t['tile_id']} released", t["load_start_cycle"], tile=t["tile_id"])
    if proto is not None:
        pid, _ = track("Protocol", "Contract monitors: violations at the end of the run")
        tot = sum(v["violations"] for v in proto.values())
        E.append(dict(ph="C", pid=pid, name="Contract monitors: violations at the end of the run", ts=int(cx[-1]["cycle"]) if cx else 0, args={"violations": tot}))
        for k, v in proto.items():
            if v["violations"]:
                inst("Protocol", "Contract monitors: violations at the end of the run", f"{k}: {v['violations']}", int(cx[-1]["cycle"]) if cx else 0)
    for t in tm:
        p = t["partition_id"]; lab = f"tile {t['tile_id']} {t['mode']} {t['M']}x{t['K']}x{t['N']}"
        for k in "AB":
            if t.get(f"load_start_{k}_cycle") is not None and t.get(f"load_end_{k}_cycle") is not None:
                sl("Operand supply", f"Operand loading, partition {p}: {k} block", lab, t[f"load_start_{k}_cycle"], t[f"load_end_{k}_cycle"] - t[f"load_start_{k}_cycle"] + 1, tile=t["tile_id"])
        if t.get("first_product_cycle") is not None and t.get("last_product_cycle") is not None:
            sl("Matrix engine", f"Matrix partition {p}: tile compute (first to last useful product)", lab, t["first_product_cycle"], t["last_product_cycle"] - t["first_product_cycle"] + 1, tile=t["tile_id"], useful_macs=t["useful_macs"])
        if t.get("first_drain_cycle") is not None:
            sl("Result pipeline", f"Accumulator drain, partition {p}", lab, t["first_drain_cycle"], t["last_drain_cycle"] - t["first_drain_cycle"] + 1, tile=t["tile_id"], rows=t["M"])
    for r in wtx:
        if r["client"] == "result":
            sl("Result pipeline", "Writeback (row held by the writer until committed)", f"tile {r['tile_id']} row {r['row']}", int(r["first_request_cycle"]), int(r["commit_cycle"]) - int(r["first_request_cycle"]) + 1, wait_lane_cycles=int(r["wait_lane_cycles"]), words=int(r["words"]))
    for r in dtx:
        if int(r["first_word_cycle"]) >= 0:
            sl("DMA", "DMA transfers (first word to done)", f"{r['operand']}{r['block_id']} {r['words']} words", int(r["first_word_cycle"]), int(r["done_cycle"]) - int(r["first_word_cycle"]) + 1, slot=int(r["slot"]),
               wait_lane_cycles=int(r["wait_lane_cycles"]), link_limited_cycles=int(r["link_limited_cycles"]))
    for r in gtx:
        if int(r["first_grant_cycle"]) >= 0:
            sl("Synthetic vector traffic", "Vector operations (first grant to done)", f"op {r['id']} kind {r['op']} {r['words']} words", int(r["first_grant_cycle"]), int(r["done_cycle"]) - int(r["first_grant_cycle"]) + 1,
               words_read=int(r["words_read"]), words_written=int(r["words_written"]), read_wait=int(r["read_wait_lane_cycles"]), write_wait=int(r["write_wait_lane_cycles"]), after_tile=int(r["after_tile"]))
    return dict(displayTimeUnit="ns", otherData=dict(title=title, time_axis="1 microsecond = 1 clock cycle", evidence="RTL-SIMULATED", source="pe_sim raw outputs (.cx per cycle, .ev events, .wtx .dtx .gtx transactions)",
                                                     note="the vector traffic is a synthetic memory client, not a vector unit"), traceEvents=E)


def transactions(txn, wtx, dtx, gtx):
    """one record per transaction with the cycles of its contract events (docs/16): DMA descriptors (eligible, accepted, first word, completed), L0 writes (request, commit), operand beats (descriptor, delivery), vector operations"""
    num = lambda r: {k: (int(v) if v.lstrip("-").isdigit() else v) for k, v in r.items()}
    out = [dict(kind="dma_descriptor", descriptor_id=int(r["id"]), block=f"{r['operand']}{r['block_id']}", words=int(r["words"]), dependency_tile=int(r["after_tile"]), eligible_cycle=int(r["eligible_cycle"]), acceptance_cycle=int(r["descriptor_cycle"]),
                first_word_cycle=int(r["first_word_cycle"]), completion_cycle=int(r["done_cycle"]), visible_from_cycle=int(r["done_cycle"]) + 1, wait_lane_cycles=int(r["wait_lane_cycles"]), link_limited_cycles=int(r["link_limited_cycles"])) for r in dtx]
    out += [dict(kind="l0_write", **num(r)) for r in wtx] + [dict(kind="operand_beat", **num(r)) for r in txn] + [dict(kind="vector_operation", **num(r)) for r in gtx]
    return out


def build(outdir, raw, w, cnt, host, title, proto=None, with_transactions=False):
    ev, cx, txn, wtx, dtx, gtx = (_rows(f"{raw}.{x}") for x in ("ev", "cx", "txn", "wtx", "dtx", "gtx"))
    tm = tile_metrics(ev, w)
    if cx and "dma_wait" in cx[0]:      # which tiles had to wait for their operands to arrive: the sequencer's WAIT_DMA cycles between the previous acceptance in the partition and the tile's first beat
        waits = {0: [int(r["cycle"]) for r in cx if int(r["dma_wait"]) & 1], 1: [int(r["cycle"]) for r in cx if int(r["dma_wait"]) & 2]}
        last = {0: 0, 1: 0}
        for t in tm:
            p = t["partition_id"]; ls = t.get("load_start_cycle")
            t["waited_for_dma"] = int(ls is not None and any(last[p] < c <= ls for c in waits[p]))
            if t.get("accepted_cycle") is not None:
                last[p] = t["accepted_cycle"]
    if with_transactions:
        with open(os.path.join(outdir, "transactions.jsonl.gz"), "wb") as f:
            with gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:
                for e in transactions(txn, wtx, dtx, gtx):
                    g.write((json.dumps(e, separators=(",", ":")) + "\n").encode())
    with open(os.path.join(outdir, "tile_metrics.csv"), "w", newline="") as f:
        cw = csv.writer(f, lineterminator="\n"); cw.writerow(TILE_COLS); cw.writerows([["" if t.get(c) is None else t.get(c) for c in TILE_COLS] for t in tm])
    with open(os.path.join(outdir, "events.jsonl.gz"), "wb") as f:
        with gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:
            for e in events(ev, txn, wtx, dtx, gtx):
                g.write((json.dumps(e, separators=(",", ":")) + "\n").encode())
    s = summary(cnt, tm, w, cx, wtx, host)
    json.dump(s, open(os.path.join(outdir, "summary.json"), "w"), indent=1)
    json.dump(perfetto(cx, tm, wtx, dtx, gtx, w, title, proto), open(os.path.join(outdir, "perfetto.json"), "w"), separators=(",", ":"))
    return s, tm
