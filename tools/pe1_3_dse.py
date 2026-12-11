#!/usr/bin/env python3
"""PE-1.3 experiments with full workloads in the C++ harness (docs/27_pe1_3_dse.md): workload derivation and the run steps.

    derive(base, name, hw, opts, export, ...) -> path      a workload of a PE-1.2 base with the PE-1.3 hardware, the L1 model and read-out descriptors
    run(path) -> row                                       pe_sim on it, the BD statistics, the functional reference of L0 and L1

Every workload is a committed or regenerated base (tools/ingress_dse.py BASES: the same tiles, operands, transfers, vector traffic and seeds)
with only what the experiment changes; identical for every candidate of a comparison.
"""
import copy, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import gen_params as GP, pe_run as P, workload as WL, ingress_dse as ID  # noqa: E402
from model.reference import pe_ref as REF, bidir_ref as BREF  # noqa: E402

RES = os.path.join(ROOT, "results", "pe1_3")
WORK = os.path.join(P.BUILD, "pe1_3")
# the read side of the working candidate (docs/24, docs/27) and the ingress closure of PE-1.3a
CAND = dict(INGORG=2, INGQ=16, INGNI=4, L0RX=1, L0RPOL=3, DMAO=1, DOISS=0, DONL=4, DORW=16, DOEGQ=0, DONO=4)


def derive(base, name, hw=None, opts=None, export="tiles", release="completion", l1=None, extra_egress=(), out=None, partial=0, novector=False):
    """export: "tiles" one read-out descriptor per tile (its result rows, after the tile's commit), "rows" one per result row (short descriptors;
    `partial`: valid bytes of each row's last word, a legal partial final word), "none", or "last" (the last tile only).
    novector: the base without its vector operations (only for bases whose tiles do not wait for one).
    release: what lets a tile start whose result rows overlap a region that is read out: the descriptor's "completion", or "source" (its last
    read was granted; the region may be overwritten from the next cycle on)."""
    p = os.path.join(out or os.path.join(WORK, "workloads"), name + ".json")
    if os.path.exists(p):
        return p
    w = copy.deepcopy(WL.load(ID.base_path(base)))
    w["id"] = name
    h = w["hardware"]
    h.update(ID.BASES[base][2]); h.update(CAND); h.update(hw or {})
    if h["L0RLAT"] == 4:
        h["L0RB"] = max(h["L0RB"], 8)
    o = w["sim"]["options"]
    for k in ("lkmode", "lkper", "lkon", "lkburst", "lkuq", "lkcl", "lkover", "lkcred"):
        o.pop(k, None)
    WB, NB = h["L0WB"], h["L0NB"]
    o.update(l1on=1, l1src=0, lkpw=min(o.get("lkpw", 4), h["INGNI"]), egrel=1 if release == "source" else 0)      # a base whose link was wider than the candidate's port runs at the port width
    o.update(l1 or {}); o.update(opts or {})
    o.setdefault("l1iw", o["lkpw"])
    resglg = o.get("resglg", max(0, (NB - 1).bit_length()))
    eg, addr = [], -(-len(w.get("dma", {}).get("data", [])) * WB // 4096) * 4096
    tiles = w["tiles"]
    if novector and w.get("vector"):
        assert not w["vector"].get("tile_needs"), "the tiles of this base wait for vector operations"
        w["vector"]["operations"] = []; w["vector"]["loop"] = 0
    if export == "rows":
        for t in tiles:
            rw = -(-t["result_nbytes"] // WB)
            for r in range(t["m"]):
                eg.append(dict(id=len(eg) & 255, base=t["result_base"] + r * t["result_stride"], words=rw, last_bytes=partial, glg=resglg, g0=o.get("resg0", 0), l1_address=addr, after_tile=t["id"], after_dma=-1, not_before_cycle=0))
                addr += rw * WB
    elif export != "none":
        for t in tiles:
            if export == "last" and t["id"] != tiles[-1]["id"]:
                continue
            words = t["m"] * t["result_stride"]
            eg.append(dict(id=len(eg) & 255, base=t["result_base"], words=words, last_bytes=0, glg=resglg, g0=o.get("resg0", 0), l1_address=addr, after_tile=t["id"], after_dma=-1, not_before_cycle=0))
            addr += -(-words * WB // 64) * 64
    for x in extra_egress:
        e = dict(id=len(eg) & 255, last_bytes=0, glg=resglg, g0=0, after_tile=-1, after_dma=-1, not_before_cycle=0, l1_address=addr); e.update(x)
        eg.append(e); addr += -(-e["words"] * WB // 64) * 64
    # a later tile whose result rows overlap a region that is read out may start only when that read-out has released the region (the bases
    # reuse their result regions: two result buffers that alternate; this is the store side of double buffering)
    span = {t["id"]: (t["result_base"], t["result_base"] + t["m"] * t["result_stride"]) for t in tiles}
    for e in eg:
        if e["after_tile"] >= 0:
            lo, hi = e["base"], e["base"] + e["words"]
            e["hold_tiles"] = [u["id"] for u in tiles if u["id"] > e["after_tile"] and span[u["id"]][0] < hi and lo < span[u["id"]][1]]
    # a vector operation that follows the tile and rewrites its rows in place (the chain bases): the read-out takes the rows after it
    ops = w.get("vector", {}).get("operations", [])
    wr = lambda q: (q["d"], q["d"] + q["words"]) if q["op"] & 4 else None
    for e in eg:
        if e["after_tile"] >= 0:
            lo, hi = e["base"], e["base"] + e["words"]
            mine = [i for i, q in enumerate(ops) if wr(q) and wr(q)[0] < hi and lo < wr(q)[1] and q["after_tile"] == e["after_tile"]]
            if mine:
                e["after_vector_operation"] = max(mine)
            assert all(q["after_tile"] in [e["after_tile"]] + e["hold_tiles"] or q["after_tile"] < e["after_tile"] for q in ops if wr(q) and wr(q)[0] < hi and lo < wr(q)[1]), "a vector operation rewrites a region that is read out, without a tile that holds it"
    w["egress"] = eg
    w["description"] = f"PE-1.3: {ID.BASES[base][3]}; read-out of {export}; a region is released by {release}"
    w["source"] = dict(w["source"], pe1_3=dict(base=base, base_id=ID.BASES[base][1], export=export, release=release))
    assert addr <= 1 << 24, "the L1 model has 16 MiB"
    GP.validate(dict(schema=GP.SCHEMA["schema"], name=name, rtl={k: h[k] for k in GP.SCHEMA["rtl"] if k in h}), name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    WL.save(w, p)
    return p


def run(path, outdir=None, profile=None, trace=None, keep=False):
    """-> row: pass / fail of the harness (its own L0 and L1 image checks, protocol monitors), the functional references of L0 and L1, cycles and the BD statistics"""
    w = WL.load(path)
    outdir = outdir or os.path.join(WORK, "runs", w["id"])
    r = P.run_cpp(path, outdir, profile=profile, trace=trace)
    bd = {l.split()[1]: int(l.split()[2]) for l in r["stdout"].splitlines() if l.startswith("BD ")}
    pm2 = [l for l in r["stdout"].splitlines() if l.startswith("PROTO2 ")]
    row = dict(id=w["id"], passed=r["ok"], cycles=r["cnt"].get("cycles"), total_cycles=bd.get("total_cycles"), errors=r["errors"][:3], proto_violations=sum(v["violations"] for v in r["proto"].values()) + sum(int(l.split()[-1]) for l in pm2),
               l0_mismatches=r["cnt"].get("l0_image_mismatches"), hazards=r["cnt"].get("same_cycle_read_write_hazards"), wall=r["wall"], bd=bd, cnt=r["cnt"], outdir=outdir)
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
    return row


if __name__ == "__main__":
    p = derive(sys.argv[1], sys.argv[2], export=sys.argv[3] if len(sys.argv) > 3 else "tiles", release="source" if "--src" in sys.argv else "completion")
    r = run(p)
    print(json.dumps({k: v for k, v in r.items() if k not in ("cnt",)}, indent=1))


# ---------------------------------------------------------------- stage S1: screening with the cycle model (model/cycle/dmao_model.py)
SCREEN_HW = dict(NB=8, WB=8, DEPTH=64, RLAT=1, MAP=0, NL=3, RPOL=3, RBND=16, ISS=0, NLO=4, ORW=16, EGQ=0, NO=4, DQ=2, CQ=4)      # the candidate's read side in words (the word size does not enter the timing)
SCREEN_L1 = dict(wlat=4, klat=4, ew=4, cw=4, wmax=4, wfifo=64, l1top=8192, max=60000)
FAMILIES = {      # synthetic read traffic of the other clients (sim/models/rd_traffic.sv); client 0 stands for the matrix readers, client 1 for the vector client
    "no_other_reader": {},
    "matrix_light": dict(t0_en=1, t0_nw=2, t0_gap=3, t0_base=256, t0_span=128, t0_stride=2),
    "matrix_heavy": dict(t0_en=1, t0_nw=3, t0_gap=0, t0_base=256, t0_span=128, t0_stride=3),
    "matrix_and_vector": dict(t0_en=1, t0_nw=3, t0_gap=0, t0_base=256, t0_span=128, t0_stride=3, t1_en=1, t1_nw=2, t1_gap=1, t1_base=384, t1_span=64, t1_stride=2),
    "matrix_two_banks": dict(t0_en=1, t0_nw=2, t0_gap=0, t0_base=256, t0_span=2, t0_stride=0, t1_en=1, t1_nw=2, t1_gap=0, t1_base=256, t1_span=2, t1_stride=0),      # adversarial: both other clients ask two banks in every cycle
}
DSETS = {"long": [dict(id=i + 1, base=64 * i, words=64, last=0, glg=3, g0=0, l1=512 * i, nb=0) for i in range(4)],
         "short": [dict(id=(i % 250) + 1, base=8 * i, words=5 + (i % 3), last=(i % 4), glg=3, g0=0, l1=64 * i, nb=0) for i in range(32)]}
POLICIES = [("R0", dict(RPOL=0)), ("R1", dict(RPOL=1)), ("R2", dict(RPOL=2))] + [(f"R3 bound {b}", dict(RPOL=3, RBND=b)) for b in (4, 8, 16, 32)]


def screen_points():
    """[(factor, label, hardware overrides, L1 / link overrides)]: one factor or one pair at a time around the centre"""
    P_ = [("centre", "centre", {}, {})]
    P_ += [("read policy", n, h, {}) for n, h in POLICIES]
    P_ += [("read latency", f"{iss} latency {l}", dict(ISS=i, RLAT=l), {}) for i, iss in ((0, "ordered"), (1, "tagged")) for l in (1, 2, 4)]
    P_ += [("read-out width", f"{iss} {n} word(s)/cycle", dict(ISS=i, NLO=n, NO=n, ORW=max(16, n)), dict(ew=n)) for i, iss in ((0, "ordered"), (1, "tagged")) for n in (1, 2, 4)]
    P_ += [("response capacity", f"{iss} {q} words", dict(ISS=i, ORW=q), {}) for i, iss in ((0, "ordered"), (1, "tagged")) for q in (4, 8, 16, 32, 64)]
    P_ += [("egress FIFO", f"{iss} store {q} + FIFO {e}", dict(ISS=i, ORW=q, EGQ=e), {}) for i, iss in ((0, "ordered"), (1, "tagged")) for q in (8, 16) for e in (0, 8, 16, 32, 64)]
    P_ += [("L1 latency", f"latency {l}, {m} outstanding", {}, dict(wlat=l, klat=l, wmax=m)) for l in (1, 4, 8, 16, 32) for m in (1, 4)]
    P_ += [("banks", f"{b} banks", dict(NB=b, DEPTH=512 // b), {}) for b in (4, 8)]
    P_ += [("policy x latency", f"{n}, latency {l}", dict(h, RLAT=l), {}) for n, h in POLICIES for l in (2, 4)]
    P_ += [("policy x issue", f"{n}, tagged", dict(h, ISS=1), {}) for n, h in POLICIES]
    bp = [("always", {}), ("3 of 11", dict(eon=3, eper=11)), ("8 of 32", dict(eon=8, eper=32)), ("random 50%", dict(ethr=128, eseed=77)), ("stall 400", dict(estall_at=40, estall_len=400)), ("commit 1/cycle", dict(cw=1, wfifo=8))]
    P_ += [("capacity x backpressure", f"{iss} store {q} + FIFO {e}, destination {n}", dict(ISS=i, ORW=q, EGQ=e), c) for i, iss in ((0, "ordered"), (1, "tagged")) for q, e in ((8, 0), (16, 0), (32, 0), (64, 0), (8, 8), (8, 24), (16, 16))
           for n, c in bp]
    return P_


def _screen_one(a):
    from model.cycle import dmao_model as M
    factor, label, hwx, cx, fam, dset = a
    hw = dict(SCREEN_HW, **hwx)
    if hw["NB"] != 8:      # the descriptors' regions cover all banks of the point
        lgb = hw["NB"].bit_length() - 1
        ds = [dict(d, glg=lgb) for d in DSETS[dset]]
    else:
        ds = DSETS[dset]
    cfg = dict(SCREEN_L1, **FAMILIES[fam]); cfg.update(cx)
    cfg["rp0"], cfg["rp1"], cfg["rpd"] = 0, 1, 2
    r = M.run(hw, cfg, ds, trace=False)
    # the other clients without the read-out: the same traffic for as many cycles (finite: 4,000 cycles are enough for a rate)
    base = M.run(hw, dict(cfg, t0_beats=400 if cfg.get("t0_en") else 0), [], trace=False) if cfg.get("t0_en") else None
    ref = M.expected_l1(ds, hw, cfg["l1top"])
    n = r["cycles"]
    row = dict(factor=factor, point=label, traffic=fam, descriptors=dset, **{k: hw[k] for k in ("NB", "RLAT", "RPOL", "RBND", "ISS", "NLO", "NO", "ORW", "EGQ")}, **{k: cfg.get(k, 0) for k in ("wlat", "klat", "ew", "cw", "wmax", "wfifo", "eon", "eper", "ethr", "estall_len")},
               finished=r["finished"], l1_image_is_reference=r["l1"] == ref, cycles=n, words=r["words"], words_per_cycle=round(r["words"] / n, 4), arbitration_wait_lane_cycles=r["arb_wait"], own_bank_conflict_lane_cycles=r["self_conflict"],
               credit_wait_cycles=r["credit_wait"], backpressure_cycles=r["backpressure"], destination_unavailable_cycles=r["stall_unavail"], receive_fifo_full_cycles=r["stall_fifo"], head_of_line_cycles=r["hol"],
               stored_max=r["occ_max"], reserved_max=r["resv_max"], stored_plus_reserved_max=r["total_max"], egress_fifo_max=r["eg_max"], dma_wait_max=r["dma_wait_max"], commit_latency_max=r["commit_latency_max"],
               matrix_beats=r["traffic"][0][0], matrix_wait_lane_cycles=r["traffic"][0][1], matrix_wait_max=r["traffic"][0][2], vector_beats=r["traffic"][1][0], vector_wait_max=r["traffic"][1][2],
               matrix_rate_alone=round(400 / base["cycles"], 4) if base else None, matrix_rate=round(r["traffic"][0][0] / n, 4) if base else None)
    row["matrix_rate_relative"] = round(row["matrix_rate"] / row["matrix_rate_alone"], 4) if base else None
    return row


def screen(jobs=6):
    from multiprocessing import Pool
    A = [(f, l, h, c, fam, ds) for f, l, h, c in screen_points() for fam in FAMILIES for ds in DSETS]
    with Pool(jobs) as p:
        rows = p.map(_screen_one, A, chunksize=4)
    return rows


# ---------------------------------------------------------------- stages S2 (reduced-scale RTL), S3 (target-scale RTL), held out
# hardware points of the read side; "candidate" is the working recommendation, "reference" the existing read policy with the new client
HPOINTS = {
    "R0 (existing policy), ordered 16": dict(L0RPOL=0),
    "R1 round robin, ordered 16": dict(L0RPOL=1),
    "R2 matrix first, ordered 16": dict(L0RPOL=2),
    "R3 bound 4, ordered 16": dict(L0RPOL=3, L0RBND=4),
    "R3 bound 8, ordered 16": dict(L0RPOL=3, L0RBND=8),
    "R3 bound 16, ordered 16": dict(L0RPOL=3, L0RBND=16),
    "R3 bound 32, ordered 16": dict(L0RPOL=3, L0RBND=32),
    "R3 bound 16, tagged 16": dict(L0RPOL=3, L0RBND=16, DOISS=1),
    "R3 bound 16, tagged 8 + FIFO 8": dict(L0RPOL=3, L0RBND=16, DOISS=1, DORW=8, DOEGQ=8),
    "R3 bound 16, ordered 8": dict(L0RPOL=3, L0RBND=16, DORW=8),
    "R3 bound 16, ordered 32": dict(L0RPOL=3, L0RBND=16, DORW=32),
    "R3 bound 16, ordered 16 + FIFO 16": dict(L0RPOL=3, L0RBND=16, DOEGQ=16),
}
CANDIDATE, REFERENCE = "R3 bound 16, ordered 16", "R0 (existing policy), ordered 16"
TARGET_HP = [REFERENCE, "R2 matrix first, ordered 16", CANDIDATE, "R3 bound 16, tagged 16"]
BACKPRESSURE = dict(l1eon=3, l1eper=11, l1estall_at=150, l1estall_len=400)
CLASSES = {      # what a base brings (the brief's workload classes, section 9)
    "r8_fresh_post_b4": "matrix + vector + both directions; double-buffered GEMM (fresh operands per tile, two result buffers)",
    "r8_split_post2_b4": "matrix (SPLIT) + vector + both directions",
    "r8_irregular_red_b4": "irregular tiles: short and long descriptors, vector reductions",
    "r8_chain_b4": "dependency chain: producer / consumer through L0 (read latency 2)",
    "r16_b8_w3": "matrix (SPLIT) + vector + both directions, eight banks",
    "r16_b4_w3": "matrix + both directions, no vector client traffic",
}
HELD = {      # held out: never used to choose a policy or a capacity (aix-arch marks the first group held out; the second are regression families PE-1.3 used nowhere else)
    "h16_full_resident_b4": ("validate", "r_51dd36610a", ID.W3, "held out: 16x16 resident operands, 4 banks"),
    "h16_chain_mvm_b8": ("validate", "r_98f979bbbd", ID.W3, "held out: 16x16 chained matrix-vector products, 8 banks"),
    "h16_fresh_reads_b8": ("validate", "r_3ebe668d15", {}, "held out: 16x16 fresh operands with vector reads, 8 banks"),
    "h16_resident_post_b4": ("validate", "r_9d10dc0d23", {}, "held out: 16x16 resident operands with vector post-processing, 4 banks"),
    "h8_weight_post_b4": ("regress", "reg1_weight__w3b4_post", {}, "held out: 8x8 weight-stationary tiles, 4 banks"),
    "h8_act_post_b4": ("regress", "reg1_act__w3b4_post", {}, "held out: 8x8 activation-stationary tiles, 4 banks"),
    "h8_n5_red_b4": ("regress", "reg1_n5__l2_w3_red", {}, "held out: 8x8 tiles of five columns with vector reductions, 4 banks"),
    "h8_split_weight_stall_b4": ("regress", "reg1_split_weight__w3_stall_post", {}, "held out: 8x8 SPLIT with injected stalls, 4 banks"),
    "h64_full_fresh_b4": ("validate", "r_a8cecb6e5a", ID.W3, "held out, target scale: 64x64 FULL fresh operands, 4 banks"),
    "h64_split_post_b4": ("validate", "r_531b602ced", ID.W3, "held out, target scale: 64x64 SPLIT with vector post-processing, 4 banks"),
}
ID.BASES.update(HELD)


def X(stage, name, base, hp, what, **kw):
    return dict(stage=stage, experiment=name, base=base, hardware=hp, what=what, kw=kw)


def experiments(stage):
    L = []
    if stage == "reduced":
        for hp in HPOINTS:
            for b in ID.REDUCED:
                L.append(X(stage, "export_tiles", b, hp, "one read-out per tile after its commit"))
            L.append(X(stage, "matrix_and_dma_in", "r8_fresh_post_b4", hp, "no read-out: the read-out engine is present and idle", export="none"))
            L.append(X(stage, "export_rows_partial", "r8_fresh_post_b4", hp, "one read-out per result row, three valid bytes in the last word", export="rows", partial=3))
            L.append(X(stage, "export_rows_partial", "r8_irregular_red_b4", hp, "one read-out per result row, five valid bytes in the last word", export="rows", partial=5))
            L.append(X(stage, "release_by_source", "r8_fresh_post_b4", hp, "a result buffer is reused when its last read was granted", release="source"))
            L.append(X(stage, "release_by_source", "r16_b4_w3", hp, "a result buffer is reused when its last read was granted", release="source"))
            L.append(X(stage, "destination_backpressure", "r8_fresh_post_b4", hp, "destination available 3 of 11 cycles, one stall of 400 cycles", l1=BACKPRESSURE))
            L.append(X(stage, "destination_backpressure", "r16_b8_w3", hp, "destination available 3 of 11 cycles, one stall of 400 cycles", l1=BACKPRESSURE))
            L.append(X(stage, "l1_latency_32_one_outstanding", "r16_b8_w3", hp, "L1 latencies of 32 cycles, one outstanding request per direction", l1=dict(l1rlat=32, l1wlat=32, l1klat=32, l1wmax=1, l1rmax=1)))
        c = CANDIDATE
        for b in ("r8_fresh_post_b4", "r16_b8_w3"):      # one factor at a time on the candidate
            for wi in (1, 2, 4):
                for wo in (1, 2, 4):
                    L.append(X(stage, f"width_in{wi}_out{wo}", b, c, f"link widths: {wi} word(s)/cycle into L0, {wo} out", opts=dict(lkpw=wi), l1=dict(l1iw=wi, l1ew=wo)))
            for lat in (1, 4, 8, 16, 32):
                L.append(X(stage, f"l1_latency_{lat}", b, c, f"L1 latencies of {lat} cycles (request, commit, acknowledgment)", l1=dict(l1rlat=lat, l1wlat=lat, l1klat=lat)))
            for sw in (2, 4):
                L.append(X(stage, f"shared_link_{sw}", b, c, f"one link of {sw} words/cycle shared by the two directions", l1=dict(l1shared=1, l1sw=sw)))
            for q in (8, 32, 64):
                L.append(X(stage, f"ingress_{q}", b, c, f"ingress buffer of {q} words", hw=dict(INGQ=q)))
            for lat in (2, 4):
                L.append(X(stage, f"l0_read_latency_{lat}", b, c, f"L0 read latency {lat}", hw=dict(L0RLAT=lat)))
            L.append(X(stage, "ingress_credits", b, c, "L1 sends against credits that return after 4 cycles", l1=dict(l1credit=1, l1clat=4)))
        # added after the first results (the trace experiment with the levels turned round finished sooner than the candidate levels on a base that reuses its
        # result buffers): the levels are run-time inputs, so the question "matrix first or read-out first" is measured on three bases, with both release rules
        for b in ("r8_fresh_post_b4", "r16_b4_w3", "r16_b8_w3"):
            L.append(X(stage, "levels_read_out_first", b, c, "R3 levels turned round: read-out first, vector second, matrix third (bound 16)", opts=dict(rpd=0, rpgc=1, rpm=2, rpgi=3)))
            L.append(X(stage, "levels_read_out_first_release_by_source", b, c, "the same, and a result buffer is reused when its last read was granted", opts=dict(rpd=0, rpgc=1, rpm=2, rpgi=3), release="source"))
            if b == "r16_b8_w3":
                L.append(X(stage, "release_by_source", b, c, "a result buffer is reused when its last read was granted", release="source"))
    elif stage == "target":
        for hp in TARGET_HP:
            for b in ID.TARGET:
                L.append(X(stage, "export_tiles", b, hp, "one read-out per tile after its commit"))
        c = CANDIDATE
        for b in ("t64_fresh_post2_b8", "t64_split_post_b8"):
            for w in (1, 2):
                L.append(X(stage, f"width_in{w}_out{w}", b, c, f"link widths: {w} word(s)/cycle = {64 * w} B/cycle each way", opts=dict(lkpw=w), l1=dict(l1iw=w, l1ew=w)))
            L.append(X(stage, "destination_backpressure", b, c, "destination available 3 of 11 cycles, one stall of 400 cycles", l1=BACKPRESSURE))
            L.append(X(stage, "release_by_source", b, c, "a result buffer is reused when its last read was granted", release="source"))
            L.append(X(stage, "matrix_and_dma_in", b, c, "no read-out", export="none"))
    elif stage == "heldout":
        for b in HELD:
            for hp in (REFERENCE, CANDIDATE):
                L.append(X(stage, "export_tiles", b, hp, "one read-out per tile after its commit"))
    for x in L:
        k = x["kw"]
        tag = "_".join(f"{a}{v}" for a, v in sorted(dict(HPOINTS[x["hardware"]], **k.get("hw", {})).items()))
        x["id"] = f"{x['stage'][0]}_{x['base']}_{x['experiment']}_{tag}"
    return L


def one(x, profile=None, trace=None, outdir=None):
    k = dict(x["kw"])
    hw = dict(HPOINTS[x["hardware"]], **k.pop("hw", {}))
    try:
        p = derive(x["base"], x["id"], hw=hw, **k)
        r = run(p, profile=profile, trace=trace, outdir=outdir)
    except Exception as e:      # a workload that cannot be derived or built is a result, not a crash of the batch
        return dict(x, passed=False, error=str(e)[-400:], kw=json.dumps(x["kw"], sort_keys=True))
    w = WL.load(p); h, o = w["hardware"], w["sim"]["options"]
    c, b = r["cnt"], r["bd"]
    WB, cyc, tot = h["L0WB"], max(1, r["cycles"] or 1), max(1, r["total_cycles"] or 1)
    row = dict(x, kw=json.dumps(x["kw"], sort_keys=True), workload_sha256=WL.digest(w)[:16], array=f"{h['R']}x{h['C']}", banks=h["L0NB"], word_bytes=WB, l0_read_latency=h["L0RLAT"], policy=h["L0RPOL"], bound=h["L0RBND"], issue=h["DOISS"],
               response_words=h["DORW"], egress_fifo_words=h["DOEGQ"], ingress_words=h["INGQ"], in_width_words=o.get("l1iw"), out_width_words=o.get("l1ew", h["DONO"]), passed=r["passed"], errors="; ".join(r["errors"])[:200],
               cycles=r["cycles"], total_cycles=r["total_cycles"], tiles=c.get("tiles"), monitor_violations=r["proto_violations"], l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_bytes=r.get("l1_reference_bytes"),
               l1_reference_wrong=r.get("l1_reference_wrong"), hazards=r["hazards"],
               matrix_compute_cycles=c.get("compute_cycles"), matrix_utilization=round(c.get("compute_cycles", 0) / cyc, 4), macs=(c.get("macs_p0", 0) + c.get("macs_p1", 0)),
               operand_starved_cycles=c.get("operand_starved_cycles_p0", 0) + c.get("operand_starved_cycles_p1", 0), matrix_wait_l0_cycles=c.get("wait_l0_cycles_p0", 0) + c.get("wait_l0_cycles_p1", 0),
               reader_stall_cycles=c.get("l0_reader0_stall_cycles", 0) + c.get("l0_reader1_stall_cycles", 0),
               dma_in_words=c.get("dma_words"), dma_in_bytes_per_cycle=round(c.get("dma_words", 0) * WB / cyc, 2), dma_out_words=b.get("egress_words"), dma_out_bytes_per_cycle=round(b.get("egress_words", 0) * WB / tot, 2),
               aggregate_bytes_per_cycle=round((c.get("dma_words", 0) + b.get("egress_words", 0)) * WB / tot, 2), dma_out_busy_cycles=b.get("dma_out_busy_cycles"),
               dma_out_bytes_per_busy_cycle=round(b.get("egress_words", 0) * WB / max(1, b.get("dma_out_busy_cycles", 1)), 2),
               read_conflict_bank_cycles=sum(v for kk, v in c.items() if kk.startswith("l0_bank") and kk.endswith("_conflict_cycles") and "ww" not in kk), write_conflict_bank_cycles=sum(v for kk, v in c.items() if kk.endswith("_ww_conflict_cycles")),
               wall_seconds=r["wall"])
    for kk in ("read_matrix_wait_bank_cycles", "read_matrix_wait_max", "read_vector_wait_bank_cycles", "read_vector_wait_max", "read_dma_out_wait_bank_cycles", "read_dma_out_wait_max", "dma_out_arbitration_wait_lane_cycles",
               "dma_out_own_bank_conflict_lane_cycles", "dma_out_credit_wait_cycles", "egress_backpressure_cycles", "egress_stall_destination_unavailable", "egress_stall_receive_fifo_full", "egress_head_of_line_cycles",
               "response_store_max", "reserved_max", "stored_plus_reserved_max", "egress_fifo_max", "commit_latency_max", "completion_after_commit_max", "descriptor_latency_max", "descriptor_latency_sum", "egress_descriptors",
               "l1_receive_fifo_max", "ingress_credit_starved_cycles", "load_cycles", "store_cycles", "load_compute_store_cycles", "compute_store_cycles", "tile_wait_read_out_p0", "tile_wait_read_out_p1",
               "source_written_while_read", "dropped_responses", "ignored_acknowledgments"):
        row[kk] = b.get(kk)
    row["ingress_level_max"] = c.get("ingress_level_max")
    row["_raw"] = dict(cnt=c, bd=b)
    return row


def run_stage(stage, jobs=4):
    from concurrent.futures import ThreadPoolExecutor
    L = experiments(stage)
    with ThreadPoolExecutor(jobs) as ex:
        rows = list(ex.map(one, L))
    return rows


# ---------------------------------------------------------------- the extended interconnect against the imported one (step `rx`)
def rx_compare(jobs=4, bases=None):
    """R0 and R2 of rtl/memory/l0_banked_rx.v against L0RARB 0 and 1 of the imported l0_banked on the unchanged PE-1.2 points (two read clients): every counter and every raw output file must be identical"""
    import filecmp, shutil
    from concurrent.futures import ThreadPoolExecutor

    def cmp(a):
        base, rarb = a
        out = {}
        for rx in (0, 1):
            name = f"rx_{base}_rarb{rarb}_x{rx}"
            p = os.path.join(WORK, "workloads", name + ".json")
            if not os.path.exists(p):
                w = copy.deepcopy(WL.load(ID.point(base, "C", 16, WL.load(ID.base_path(base))["sim"]["options"].get("lkpw", 4) and 4, "steady")))
                w["id"] = name; w["hardware"].update(L0RARB=rarb, L0RX=rx, L0RPOL={0: 0, 1: 2}[rarb] if rx else 0)
                os.makedirs(os.path.dirname(p), exist_ok=True); WL.save(w, p)
            d = os.path.join(WORK, "runs", name)
            shutil.rmtree(d, ignore_errors=True)
            out[rx] = (P.run_cpp(p, d, profile=6), d)
        (a0, d0), (a1, d1) = out[0], out[1]
        keys = sorted(set(a0["cnt"]) | set(a1["cnt"]))
        bad = [k for k in keys if a0["cnt"].get(k) != a1["cnt"].get(k)]
        files = [e for e in P.RAW + ("l0final",) if os.path.exists(os.path.join(d0, "cpp." + e))]
        fbad = [e for e in files if not filecmp.cmp(os.path.join(d0, "cpp." + e), os.path.join(d1, "cpp." + e), shallow=False)]
        return dict(base=base, l0_banked_rarb=rarb, rx_policy={0: "R0", 1: "R2"}[rarb], passed_imported=a0["ok"], passed_rx=a1["ok"], cycles_imported=a0["cnt"].get("cycles"), cycles_rx=a1["cnt"].get("cycles"), counters_compared=len(keys),
                    counters_different=len(bad), files_compared=len(files), files_different=len(fbad), identical=a0["ok"] and a1["ok"] and not bad and not fbad)
    for b in (bases or ID.REDUCED):      # the PE-1.2 point files are written once, one after the other (two threads writing and reading one file is a race)
        ID.point(b, "C", 16, 4, "steady")
    with ThreadPoolExecutor(jobs) as ex:
        return list(ex.map(cmp, [(b, r) for b in (bases or ID.REDUCED) for r in (0, 1)]))
