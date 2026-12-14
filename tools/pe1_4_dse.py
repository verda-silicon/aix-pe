#!/usr/bin/env python3
"""PE-1.4 experiments (docs/29 section 6, docs/33): the L1 design space in the unit bench (S1) and full workloads in the C++ harness with
the L1 memory subsystem as RTL (S2 reduced scale, S3 target scale, held out).

    experiments(stage) -> the fixed list of a stage       one(x) -> row            screen_points() / screen_one(a) -> S1

Every list is a function of this file alone; tools/pe1_4.py writes it to results/pe1_4/manifest.json before the stage runs. A PROXY is a
traffic pattern (docs/29 section 7); its rows carry the word in their set and experiment names.
"""
import json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, pe_run as P, workload as WL, ingress_dse as ID, pe1_3_dse as D, pe1_4_wl as W4, l1_unit as U  # noqa: E402
from model.reference import pe_ref as REF, bidir_ref as BREF  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_4")
WORK = os.path.join(P.BUILD, "pe1_4")
SPECS = W4.specs()
# ---------------------------------------------------------------- the L1 hardware points of the integrated stages (around a centre; none is a decision)
L1C = dict(L1=1, L1NB=8, L1DEPTH=4096, L1MASKG=1, L1TP=1, L1RLAT=1, L1NP=2, L1NLR=4, L1NLW=4, L1RQ=4, L1WQ=4, L1RB=16, L1WF=16, L1POL=1, L1BND=16)
HPOINTS = {
    "8 banks 1R1W (centre)": {},
    "8 banks 1RW": dict(L1TP=0),
    "4 banks 1RW": dict(L1TP=0, L1NB=4, L1DEPTH=8192),
    "2 banks 1R1W": dict(L1NB=2, L1DEPTH=16384),
    "8 banks 1R1W, read latency 2": dict(L1RLAT=2),
    "8 banks 1R1W, 2 lanes": dict(L1NLR=2, L1NLW=2),
    "8 banks 1R1W, 4-word buffers, 1 outstanding": dict(L1RB=4, L1WF=4, L1RQ=1, L1WQ=1),
    "8 banks 1RW, R3 bound 8": dict(L1TP=0, L1POL=3, L1BND=8),
}
CENTRE, SP = "8 banks 1R1W (centre)", "8 banks 1RW"
BIG = "8 banks 1R1W, 8,192 words per bank"      # added after the first results (see experiments("target_added")); not one of the eight planned L1 points
ADDED_HP = {BIG: dict(L1DEPTH=8192)}
TARGET_HP = [CENTRE, SP, "4 banks 1RW", "8 banks 1R1W, 2 lanes"]
MODEL = "behavioural L1 model (PE-1.3)"      # not an L1 hardware point: the reference the PE-1.3 results were obtained with
PE13_REDUCED = ["r8_fresh_post_b4", "r8_split_post2_b4", "r8_irregular_red_b4", "r8_chain_b4", "r16_b8_w3", "r16_b4_w3"]
PE13_TARGET = ["t64_fresh_post2_b8", "t64_split_post_b8"]


def register():
    for n, s in SPECS.items():
        ID.BASES.setdefault(n, ("pe1_4", n, {}, s["what"]))


register()


def X(stage, name, base, hp, what, **kw):
    return dict(stage=stage, experiment=name, base=base, hardware=hp, what=what, kw=kw)


def sys_traffic(rlen=96, wlen=8, gap=2):
    """the BEHAVIOURAL traffic source on L1 port 1 (a proxy): long reads, short appended writes, in the upper half of the L1"""
    return dict(l1s=1, l1srlen=rlen, l1swlen=wlen, l1sgap=gap)


def experiments(stage):
    L = []
    wm = lambda tag: [n for n, s in SPECS.items() if s["scale"] == tag and s["set"] == "W-M" and not s["held_out"]]
    wp = lambda tag: [n for n, s in SPECS.items() if s["scale"] == tag and s["set"] == "W-P" and not s["held_out"]]
    if stage == "reduced":
        for b in PE13_REDUCED:                                   # (i) the PE-1.3 bases: the behavioural model against the RTL L1
            for hp in (MODEL, CENTRE, SP):
                L.append(X(stage, "pe1_3_base_export_tiles", b, hp, "a PE-1.3 base, one read-out per tile"))
        for b, part in (("r8_fresh_post_b4", 3), ("r8_irregular_red_b4", 5)):
            for hp in (MODEL, CENTRE, SP):
                L.append(X(stage, "pe1_3_base_export_rows_partial", b, hp, f"a PE-1.3 base, one read-out per result row, {part} valid bytes in the last word", export="rows", partial=part))
        for b in wm("r16"):                                      # (ii) small-M GEMM on every L1 point
            for hp in HPOINTS:
                L.append(X(stage, "small_m", b, hp, "small-M GEMM, one read-out per tile"))
        for b in wp("r16"):                                      # (iii) the proxies on every L1 point; with the traffic source on port 1 on four of them
            for hp in HPOINTS:
                L.append(X(stage, "proxy", b, hp, "PROXY, one read-out per tile"))
            for hp in (CENTRE, SP, "4 banks 1RW", "8 banks 1RW, R3 bound 8"):
                L.append(X(stage, "proxy_with_system_port_traffic", b, hp, "PROXY, and the behavioural traffic source on L1 port 1 (long reads, short appended writes)", opts=sys_traffic()))
        for b in ("r16_m1_fresh", "r16_m4_fresh", "r16_m16_fresh", "r16_m4_resident", "r16_proxy_grouped_expert"):      # one factor at a time on the centre
            for w in (1, 2):
                L.append(X(stage, f"link_width_{w}", b, CENTRE, f"both links {w} word(s) per cycle", opts=dict(lkpw=w, l1iw=w, l1ew=w)))
            L.append(X(stage, "export_rows", b, CENTRE, "one read-out per result row (short descriptors)", export="rows"))
            for hp in (CENTRE, SP):
                L.append(X(stage, "small_m_with_system_port_traffic" if "proxy" not in b else "proxy_with_heavy_system_port_traffic", b, hp, "the behavioural traffic source on L1 port 1 with no gap between its requests", opts=sys_traffic(gap=0)))
    elif stage == "target":
        for b in wm("t64"):
            for hp in (CENTRE, SP):
                L.append(X(stage, "small_m", b, hp, "small-M GEMM at the validation target, one read-out per tile"))
        for b in wp("t64"):
            for hp in (CENTRE, SP):
                L.append(X(stage, "proxy", b, hp, "PROXY at the validation target, one read-out per tile"))
                L.append(X(stage, "proxy_with_system_port_traffic", b, hp, "PROXY, and the behavioural traffic source on L1 port 1", opts=sys_traffic()))
        for b in PE13_TARGET:
            for hp in (MODEL, CENTRE):
                L.append(X(stage, "pe1_3_base_export_tiles", b, hp, "a PE-1.3 target base, one read-out per tile"))
        for b in ("t64_m4_fresh", "t64_m64_fresh"):
            for hp in ("4 banks 1RW", "8 banks 1R1W, 2 lanes"):
                L.append(X(stage, "small_m", b, hp, "small-M GEMM at the validation target, one read-out per tile"))
            L.append(X(stage, "link_width_1", b, CENTRE, "both links 1 word (64 bytes) per cycle", opts=dict(lkpw=1, l1iw=1, l1ew=1)))
            L.append(X(stage, "link_width_2", b, CENTRE, "both links 2 words (128 bytes) per cycle", opts=dict(lkpw=2, l1iw=2, l1ew=2)))
    elif stage == "target_added":
        # ADDED AFTER THE FIRST RESULTS (not in the manifest written before the stages): the PE-1.3 base t64_split_post_b8 uses 1,179,648 bytes of L1; the centre's lower
        # half is 1,048,576, so the planned run on the centre could not be derived (it stays in target.csv as it came out). The same comparison on an L1 of twice the depth:
        for b in PE13_TARGET:
            for hp in (MODEL, BIG):
                L.append(X(stage, "pe1_3_base_export_tiles", b, hp, "a PE-1.3 target base, one read-out per tile; L1 of 8,192 words per bank (4 MiB)"))
    elif stage == "heldout":
        for b in [n for n, s in SPECS.items() if s["held_out"]]:
            for hp in (CENTRE, SP):
                L.append(X(stage, "held_out", b, hp, "held out: another seed or shape, run once"))
    for x in L:
        hw = {} if x["hardware"] == MODEL else {**HPOINTS, **ADDED_HP}[x["hardware"]]
        tag = "model" if x["hardware"] == MODEL else ("c" if not hw else "_".join(f"{a[2:]}{v}" for a, v in sorted(hw.items())))
        x["id"] = f"{x['stage'][0]}4_{x['base']}_{x['experiment']}_{tag}"
    assert len({x["id"] for x in L}) == len(L)
    return L


def footprint(w):
    """bytes of L1 the PE's transfers of a derived workload use (sources from 0; destinations behind them)"""
    WB = w["hardware"]["L0WB"]
    top = len(w.get("dma", {}).get("data", [])) * WB
    for e in w.get("egress", []):
        top = max(top, e["l1_address"] + e["words"] * WB)
    return top


def derive(x):
    k = dict(x["kw"])
    hw = {} if x["hardware"] == MODEL else dict(L1C, **{**HPOINTS, **ADDED_HP}[x["hardware"]])
    hw.update(k.pop("hw", {}))
    opts = dict(k.pop("opts", {}))
    base = WL.load(ID.base_path(x["base"]))
    WB = base["hardware"]["L0WB"]
    if hw.get("L1"):
        cap = hw["L1NB"] * hw["L1DEPTH"] * WB
        if opts.get("l1s"):
            opts.update(l1sbase=cap // 2, l1sspan=min(cap // 2 // WB, 4096))
    p = D.derive(x["base"], x["id"], hw=hw, opts=opts, out=os.path.join(WORK, "workloads"), novector=False, **k)
    w = WL.load(p)
    if hw.get("L1"):
        assert footprint(w) <= cap // 2, f"{x['id']}: the workload uses {footprint(w)} bytes of L1; the lower half of this L1 is {cap // 2}"
    return p


def run(path, outdir=None, keep=False):
    """-> row: pass / fail of the harness (L0 and L1 image checks, monitors incl. the L1 link monitor, the traffic source's check), the functional references,
    cycles, counters, BD statistics and the L1 statistics"""
    w = WL.load(path)
    outdir = outdir or os.path.join(WORK, "runs", w["id"])
    r = P.run_cpp(path, outdir)
    out = r["stdout"].splitlines()
    kv = lambda pre: {l.split()[1]: int(l.split()[2]) for l in out if l.startswith(pre + " ") and len(l.split()) == 3}
    bd, l1s = kv("BD"), kv("L1S")
    pv = sum(v["violations"] for v in r["proto"].values()) + sum(int(l.split()[-1]) for l in out if l.startswith(("PROTO2 ", "PROTO3 ")))
    row = dict(passed=r["ok"], cycles=r["cnt"].get("cycles"), total_cycles=bd.get("total_cycles"), errors=" | ".join(r["errors"][:3]), proto_violations=pv, l0_mismatches=r["cnt"].get("l0_image_mismatches"), wall=r["wall"], _bd=bd, _cnt=r["cnt"], _l1s=l1s)
    if r["ok"] and w.get("egress"):
        n, wrong, missing = BREF.check_l1(w, os.path.join(outdir, "cpp.l1final"))
        row.update(l1_reference_bytes=n, l1_reference_wrong=wrong, l1_reference_missing=missing)
        row["passed"] = row["passed"] and wrong == 0 and missing == 0
    if r["ok"]:
        ref = REF.final_memory(w)
        if ref is not None:
            got = REF.read_l0final(os.path.join(outdir, "cpp.l0final"), w["hardware"]["L0WB"])
            row["l0_reference_wrong"] = sum(1 for a, b in zip(got, ref) if a != b)
            row["passed"] = row["passed"] and row["l0_reference_wrong"] == 0
    row["passed"] = bool(row["passed"] and pv == 0)
    if not keep:
        import shutil
        shutil.rmtree(outdir, ignore_errors=True)
    return row


def one(x, path=None):
    """path: the derived workload (tools/pe1_4.py derives every workload of a stage one after the other before the runs start)"""
    try:
        p = path or derive(x)
        r = run(p)
    except Exception as e:      # a workload that cannot be derived or built is a result, not a crash of the batch
        return dict({k: v for k, v in x.items() if k != "kw"}, passed=False, errors=str(e)[-400:], kw=json.dumps(x["kw"], sort_keys=True))
    w = WL.load(p); h, o = w["hardware"], w["sim"]["options"]
    sp = SPECS.get(x["base"], {})
    T, cyc = w["tiles"], r["total_cycles"] or r["cycles"] or 0
    c, bd, l1s = r.pop("_cnt"), r.pop("_bd"), r.pop("_l1s")
    macs = sum(t["m"] * t["k"] * t["n"] for t in T)
    bw = {}                                                                   # words of every operand block (its beats in the operand schedule)
    for s_ in w["operand_schedule"]:
        bw[(s_["kind"], s_["block"])] = bw.get((s_["kind"], s_["block"]), 0) + len(s_["words"])
    used = sum(bw.get(("A", t["a"]), 0) + bw.get(("B", t["b"]), 0) for t in T)      # operand words the tiles use: every tile reads its two blocks from L0
    tr = w.get("dma", {}).get("transfers", [])
    dwords, ewords = c.get("dma_words", 0), bd.get("egress_words", 0)
    lkpw = o.get("lkpw", h["INGNI"])
    div = lambda a, b, d=4: round(a / b, d) if b else None
    row = dict(id=x["id"], stage=x["stage"], experiment=x["experiment"], base=x["base"], set=sp.get("set", "PE-1.3 base"), proxy=sp.get("proxy") or "", scale=x["base"].split("_")[0], array=f"{h['R']}x{h['C']}",
               m=sp.get("m"), residency=sp.get("residency") or "", hardware=x["hardware"], l1_rtl=h.get("L1", 0), l1_banks=h.get("L1NB") if h.get("L1") else None, l1_port_organisation=("1R1W" if h.get("L1TP") else "1RW") if h.get("L1") else None,
               l1_read_latency=h.get("L1RLAT") if h.get("L1") else o.get("l1rlat", 1), l1_lanes=h.get("L1NLR") if h.get("L1") else None, l1_reorder_store=h.get("L1RB") if h.get("L1") else None, l1_receive_fifo=h.get("L1WF") if h.get("L1") else None,
               l1_outstanding=h.get("L1RQ") if h.get("L1") else o.get("l1rmax", 4), l1_policy=h.get("L1POL") if h.get("L1") else None, link_words_per_cycle=lkpw, system_port_traffic=o.get("l1s", 0), export=json.loads(json.dumps(x["kw"])).get("export", "tiles"),
               **{k: v for k, v in r.items() if not k.startswith("_")},
               tiles=len(T), useful_macs=macs, matrix_utilisation=div(macs, h["R"] * h["C"] * cyc, 5),
               operand_words_used_by_the_tiles=used, operand_words_from_l1=dwords, operand_reuse=div(used, dwords, 3),
               l1_words_read_per_tile=div(dwords, len(T), 2), l1_words_written_per_tile=div(ewords, len(T), 2), l1_bytes_per_kilo_mac=div((dwords + ewords) * h["L0WB"] * 1000, macs, 2),
               dma_in_descriptors=len(tr), dma_in_words_per_descriptor=div(dwords, len(tr), 2), dma_out_descriptors=len(w.get("egress", [])), dma_out_words_per_descriptor=div(ewords, len(w.get("egress", [])), 2),
               dma_in_words_per_cycle=div(dwords, cyc), dma_out_words_per_cycle=div(ewords, cyc), link_in_utilisation=div(dwords, cyc * lkpw), dma_in_busy_fraction=div(c.get("dma_busy_cycles", 0), cyc),
               dma_in_words_per_busy_cycle=div(dwords, c.get("dma_busy_cycles", 0), 3), link_in_backpressure_cycles=c.get("link_backpressure_cycles"), tile_wait_for_dma_cycles=(c.get("wait_dma_cycles_p0", 0) or 0) + (c.get("wait_dma_cycles_p1", 0) or 0),
               tile_wait_for_read_out_cycles=bd.get("tile_wait_read_out_p0", 0) + bd.get("tile_wait_read_out_p1", 0), egress_backpressure_cycles=bd.get("egress_backpressure_cycles"), completion_after_commit_max=bd.get("completion_after_commit_max"),
               l1_read_store_full_cycles=l1s.get("p0_read_window_wait_cycles"), l1_read_bank_wait_cycles=l1s.get("p0_read_bank_wait_cycles"), l1_read_link_wait_cycles=l1s.get("p0_read_link_wait_cycles"),
               l1_write_bank_wait_cycles=l1s.get("p0_write_bank_wait_cycles"), l1_write_fifo_full_cycles=l1s.get("p0_write_fifo_full_cycles"), l1_write_no_request_cycles=l1s.get("p0_write_no_request_cycles"),
               l1_read_store_max=l1s.get("p0_read_store_max"), l1_receive_fifo_max=l1s.get("p0_write_fifo_max") if h.get("L1") else bd.get("l1_receive_fifo_max"), l1_read_outstanding_max=l1s.get("p0_read_outstanding_max"),
               l1_write_outstanding_max=l1s.get("p0_write_outstanding_max") if h.get("L1") else bd.get("l1_outstanding_write_requests_max"), l1_bank_reads=l1s.get("bank_reads"), l1_bank_writes=l1s.get("bank_writes"),
               l1_bank_utilisation=div((l1s.get("bank_reads", 0) + l1s.get("bank_writes", 0)), cyc * (h.get("L1NB") or 1) * (2 if h.get("L1TP") else 1)) if h.get("L1") else None,
               system_port_words_read=l1s.get("sys_words_read"), system_port_words_written=l1s.get("sys_words_written"), system_port_errors=l1s.get("sys_errors"), system_port_read_bank_wait_cycles=l1s.get("p1_read_bank_wait_cycles"),
               system_port_write_bank_wait_cycles=l1s.get("p1_write_bank_wait_cycles"), workload_sha256=WL.digest(w)[:16], what=x["what"], _raw=dict(cnt=c, bd=bd, l1s=l1s))
    return row


# ---------------------------------------------------------------- stage S1: the L1 design space in the unit bench (tools/l1_unit.py: RTL, scoreboard)
S1_HW = dict(NB=8, DEPTH=1024, WB=8, MASKG=1, TP=1, RLAT=1, NP=2, NI=4, NO=4, NLR=4, NLW=4, RQ=4, WQ=4, RB=16, WF=16, POL=1, BND=16)      # the centre in words (the word size does not enter the timing)
S1_PE, S1_SYS = 0, 4096      # word regions of the two ports (disjoint)


def family(name):
    """-> (requests of port 0, what). Sizes in words of the validation target (64-byte words): an M x 128 BF16 operand is 4 M words, a 128 x 64 one 256 words, M result rows of 64 f32 4 M words.
    A tile's requests: its operand reads, then (after them) its result write. `gap`: cycles between the acceptance of one tile's first read and the next (0: the L1 is the limit)."""
    ops, i, a = [], 0, S1_PE

    def tile(reads, write, gap, new_region=True):
        nonlocal i, a
        deps = []
        for k, n in enumerate(reads):
            ops.append(dict(idx=i, port=0, kind="R", addr=a % 3072, words=n, gap=gap if k == 0 else 0)); deps.append(i); i += 1; a += n
        if write:
            ops.append(dict(idx=i, port=0, kind="W", addr=3072 + (a % 768), words=write, deps=list(deps))); i += 1

    f = name.split("@")[0]; gap = int(name.split("@")[1]) if "@" in name else 0
    if f == "gemm_stream":
        for _ in range(10): tile([256, 256], 256, gap)
        what = "high-throughput GEMM: per tile two 256-word operand reads and one 256-word result write"
    elif f.startswith("small_m") and f.endswith("_fresh"):
        m = int(f[7:].split("_")[0])
        for _ in range(12): tile([4 * m, 256], 4 * m, gap)
        what = f"small-M GEMM, M = {m}, every operand new: reads of {4 * m} and 256 words, a write of {4 * m} words per tile"
    elif f.startswith("small_m") and f.endswith("_resident"):
        m = int(f[7:].split("_")[0])
        tile([256], 0, 0)
        for _ in range(24): tile([4 * m], 4 * m, gap)
        what = f"small-M GEMM, M = {m}, the 256-word operand read once: a read and a write of {4 * m} words per tile"
    elif f == "proxy_grouped_expert":
        for _ in range(6):
            tile([256], 0, gap)
            for _ in range(3): tile([16], 16, gap)
        what = "PROXY grouped expert GEMM: per group one 256-word read, then three tiles with a 16-word read and a 16-word write"
    elif f == "proxy_weight_resident_ffn":
        for _ in range(2):
            tile([256], 0, gap)
            for _ in range(10): tile([16], 16, gap)
        what = "PROXY weight-resident FFN: two 256-word reads in all; per tile a 16-word read and a 16-word write"
    elif f == "proxy_attention_like":
        for _ in range(12): tile([256], 16, gap)
        what = "PROXY attention-like: per tile a 256-word read and a 16-word write"
    elif f == "short_descriptors":
        for _ in range(48): tile([4], 4, gap)
        what = "short descriptors: 48 tiles with a 4-word read and a 4-word write"
    elif f == "one_bank":
        for k in range(64):
            ops.append(dict(idx=i, port=0, kind="R", addr=(8 * k) % 3072, words=1)); i += 1
            ops.append(dict(idx=i, port=0, kind="W", addr=3072 + (8 * k) % 768, words=1)); i += 1
        what = "adversarial: one-word requests that all name bank 0"
    else:
        raise KeyError(name)
    return U.order(ops), what


def system_ops(first, n=40, rlen=96, wlen=8, one_bank=False):
    """requests of port 1 (a PROXY for a system-side client): appended short writes and long reads of the words already written, in its own region"""
    ops, i, wp = [], first, 0
    for k in range(n):
        if one_bank:
            ops.append(dict(idx=i, port=1, kind="W", addr=S1_SYS + 8 * (k % 256), words=1)); i += 1
            ops.append(dict(idx=i, port=1, kind="R", addr=S1_SYS + 8 * ((k * 7) % 256), words=1)); i += 1
        else:
            ops.append(dict(idx=i, port=1, kind="W", addr=S1_SYS + wp, words=wlen)); i += 1; wp = (wp + wlen) % 2048
            ops.append(dict(idx=i, port=1, kind="R", addr=S1_SYS + 2048 + (k * 64) % 1024, words=rlen)); i += 1
    return ops


FAMILIES = ["gemm_stream", "small_m1_fresh", "small_m4_fresh", "small_m16_fresh", "small_m1_resident", "small_m4_resident", "small_m16_resident", "small_m4_fresh@140", "small_m4_resident@140",
            "proxy_grouped_expert", "proxy_weight_resident_ffn", "proxy_attention_like", "short_descriptors", "one_bank"]
CONSUMER = {"always": {}, "gated 8 of 32": dict(ron=8, rper=32, won=8, wper=32), "random 50%": dict(rthr=128, wthr=128, rseed=71, wseed=72)}


def screen_points():
    """[(factor, label, hardware overrides, port-0 configuration, link behaviour of port 0, system traffic)]: one factor or one pair at a time around the centre"""
    Pt = [("centre", "centre", {}, {}, "always", None)]
    Pt += [("banks", f"{b} banks", dict(NB=b, DEPTH=8192 // b), {}, "always", None) for b in (1, 2, 4, 16)]
    Pt += [("port organisation", "1RW", dict(TP=0), {}, "always", None)]
    Pt += [("read latency", "latency 2", dict(RLAT=2), {}, "always", None)]
    Pt += [("lanes", f"{n} lanes", dict(NLR=n, NLW=n), {}, "always", None) for n in (1, 2, 8)]
    Pt += [("link width", f"{w} word(s) per cycle", {}, dict(iw=w, ew=w), "always", None) for w in (1, 2)] + [("link width", "8 words per cycle, 8 lanes", dict(NI=8, NO=8, NLR=8, NLW=8), {}, "always", None)]
    Pt += [("reorder store", f"{q} words", dict(RB=q), {}, "always", None) for q in (4, 8, 32, 64)]
    Pt += [("receive FIFO", f"{q} words", dict(WF=q), {}, "always", None) for q in (4, 8, 32, 64)]
    Pt += [("outstanding requests", f"{q} per direction", dict(RQ=q, WQ=q), {}, "always", None) for q in (1, 2, 8)]
    Pt += [("ports", "one port", dict(NP=1), {}, "always", None)]
    Pt += [("link behaviour", n, {}, {}, n, None) for n in CONSUMER if n != "always"]
    Pt += [("system port traffic", "long reads, short writes", {}, {}, "always", "long"), ("system port traffic", "one bank", {}, {}, "always", "one_bank")]
    Pt += [("arbitration x system traffic", n, dict(h, TP=tp), dict(pr=0, pw=0), "always", "long") for tp in (1, 0) for n, h in (("R1 round robin", dict(POL=1)), ("R2 static, PE first", dict(POL=2)), ("R3 PE first, bound 4", dict(POL=3, BND=4)),
                                                                                                                                 ("R3 PE first, bound 16", dict(POL=3, BND=16)))]
    Pt += [("port organisation x banks", f"{'1R1W' if tp else '1RW'}, {b} banks", dict(TP=tp, NB=b, DEPTH=8192 // b), {}, "always", None) for tp in (0, 1) for b in (1, 2, 4, 16) if not (tp == 1 and b != 1 and b != 2)]
    Pt += [("port organisation x system traffic", f"{'1R1W' if tp else '1RW'}, {b} banks", dict(TP=tp, NB=b, DEPTH=8192 // b), {}, "always", "long") for tp in (0, 1) for b in (2, 4, 8)]
    Pt += [("reorder store x link behaviour", f"{q} words, {n}", dict(RB=q), {}, n, None) for q in (4, 8, 32) for n in CONSUMER if n != "always"]
    Pt += [("receive FIFO x link behaviour", f"{q} words, {n}", dict(WF=q), {}, n, None) for q in (4, 8, 32) for n in CONSUMER if n != "always"]
    Pt += [("lanes x banks", f"{n} lanes, {b} banks", dict(NLR=n, NLW=n, NB=b, DEPTH=8192 // b), {}, "always", None) for n in (4, 8) for b in (2, 4)]
    return Pt


def screen_list():
    return [(f, l, h, c, lk, sy, fam) for f, l, h, c, lk, sy in screen_points() for fam in FAMILIES]


def screen_one(a):
    factor, label, hwx, cfgx, lk, sy, fam = a
    hw = dict(S1_HW, **hwx)
    ops, what = family(fam)
    ops = [dict(o) for o in ops]
    if sy and hw["NP"] > 1:
        ops += system_ops(len(ops), one_bank=(sy == "one_bank"))
        U.order(ops)
    ports = {0: dict(cfgx)}
    if hw["NP"] > 1:
        ports[1] = dict(pr=2, pw=2)
    links = {0: dict(CONSUMER[lk])}
    name = "s1_" + "_".join(f"{k}{v}" for k, v in sorted(hwx.items())) + "_" + "_".join(f"{k}{v}" for k, v in sorted(cfgx.items())) + f"_{lk.replace(' ', '')}_{sy}_{fam}"
    d = os.path.join(U.BUILD, "l1_unit", "stim"); os.makedirs(d, exist_ok=True)
    sp = os.path.join(d, name.replace("%", "pct").replace("@", "g") + ".txt")
    sha = U.write_stimulus(sp, hw, ops, ports, links)
    try:
        r = U.run(U.build(hw), hw, sp)
    except Exception as e:
        return dict(factor=factor, point=label, traffic=fam, passed=False, errors=str(e)[-300:])
    os.remove(sp)
    st = r["stats"]
    n = st.get("p0_last_complete_cycle", -1) + 1      # the cycles port 0 needs for its requests (with traffic on port 1 the bench runs until that is finished too: `cycles_all_ports`)
    rw, ww = st.get("p0_read_words", 0), st.get("p0_write_words", 0)
    div = lambda x, y, d=4: round(x / y, d) if y else None
    width = min(cfgx.get("iw", hw["NI"]), hw["NI"])
    row = dict(factor=factor, point=label, traffic=fam, proxy="PROXY" if fam.startswith("proxy") else "", what=what, **{k: hw[k] for k in ("NB", "TP", "RLAT", "NP", "NI", "NLR", "NLW", "RQ", "WQ", "RB", "WF", "POL", "BND")}, link_words_per_cycle=width,
               link_behaviour=lk, system_traffic=sy or "none", passed=r["rc"] == 0 and r["finished"] and r["errors"] == 0 and r["image"] == U.final_image(ops, hw), finished=r["finished"], errors=r["errors"], messages=" | ".join(r["messages"][:2]),
               cycles=n, cycles_all_ports=r["cycles"], requests=len(ops), read_words=rw, write_words=ww, read_words_per_cycle=div(rw, n), write_words_per_cycle=div(ww, n), words_per_cycle=div(rw + ww, n), link_utilisation=div(rw + ww, n * 2 * width),
               read_first_word_latency_min=st.get("p0_read_first_word_latency_min"), read_first_word_latency_mean=div(st.get("p0_read_first_word_latency_sum", 0), st.get("p0_read_first_word_latency_n", 0), 2), read_first_word_latency_max=st.get("p0_read_first_word_latency_max"),
               read_complete_latency_mean=div(st.get("p0_read_complete_latency_sum", 0), st.get("p0_read_complete_latency_n", 0), 2), read_complete_latency_max=st.get("p0_read_complete_latency_max"),
               write_ack_latency_mean=div(st.get("p0_write_ack_latency_sum", 0), st.get("p0_write_ack_latency_n", 0), 2), write_ack_latency_max=st.get("p0_write_ack_latency_max"),
               write_last_word_to_ack_mean=div(st.get("p0_write_last_word_to_ack_sum", 0), st.get("p0_write_last_word_to_ack_n", 0), 2), write_last_word_to_ack_max=st.get("p0_write_last_word_to_ack_max"),
               read_store_full_cycles=st.get("p0_read_window_wait_cycles"), read_bank_wait_cycles=st.get("p0_read_bank_wait_cycles"), read_link_wait_cycles=st.get("p0_read_link_wait_cycles"), write_bank_wait_cycles=st.get("p0_write_bank_wait_cycles"),
               write_fifo_full_cycles=st.get("p0_write_fifo_full_cycles"), write_no_request_cycles=st.get("p0_write_no_request_cycles"), read_arbitration_wait_bank_cycles=st.get("p0_read_arbitration_wait_bank_cycles"),
               write_arbitration_wait_bank_cycles=st.get("p0_write_arbitration_wait_bank_cycles"), read_store_max=st.get("p0_read_store_max"), receive_fifo_max=st.get("p0_write_fifo_max"), read_outstanding_max=st.get("p0_read_outstanding_max"),
               write_outstanding_max=st.get("p0_write_outstanding_max"), bank_reads=st.get("bank_reads"), bank_writes=st.get("bank_writes"), system_read_words=st.get("p1_read_words", 0), system_write_words=st.get("p1_write_words", 0),
               system_read_complete_latency_max=st.get("p1_read_complete_latency_max"), system_write_ack_latency_max=st.get("p1_write_ack_latency_max"), monitor_violations=st.get("monitor_violations"), stimulus_sha256=sha)
    return row


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["list"]:
        for s in ("reduced", "target", "heldout"):
            print(s, len(experiments(s)))
        print("screen", len(screen_list()), "points", len(screen_points()))
    elif a[:1] == ["one"]:
        x = next(e for s in ("reduced", "target", "heldout") for e in experiments(s) if e["id"] == a[1])
        print(json.dumps({k: v for k, v in one(x).items() if not k.startswith("_")}, indent=1))
