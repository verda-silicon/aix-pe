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


def derive(base, name, hw=None, opts=None, export="tiles", double_buffer=False, release="completion", l1=None, extra_egress=(), out=None):
    """export: "tiles" one read-out descriptor per tile (its result rows, after the tile's commit), "none", or "last" (the last tile only).
    double_buffer: the tiles write alternately into two result regions; tile i + 2 waits until tile i's rows were read out (hold_tile).
    release: what lets a held tile start: "completion" or "source" (the last read of the descriptor was granted)."""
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
    o.update(l1on=1, l1src=0, lkpw=o.get("lkpw", 4), egrel=1 if release == "source" else 0)
    o.update(l1 or {}); o.update(opts or {})
    o.setdefault("l1iw", o["lkpw"])
    resglg = o.get("resglg", max(0, (NB - 1).bit_length()))
    eg, addr = [], -(-len(w.get("dma", {}).get("data", [])) * WB // 4096) * 4096
    tiles = w["tiles"]
    if double_buffer:
        assert all(t["full"] for t in tiles) and not w["dependencies"]["A"] and not w["dependencies"]["B"], "double buffering needs FULL tiles without chains"
        bases = sorted({t["result_base"] for t in tiles})[:2]
        span = max(t["m"] * t["result_stride"] for t in tiles)
        assert len(bases) == 2 and bases[1] - bases[0] >= span
        for t in tiles:
            t["result_base"] = bases[t["id"] % 2]
    if export != "none":
        for t in tiles:
            if export == "last" and t["id"] != tiles[-1]["id"]:
                continue
            words = t["m"] * t["result_stride"]
            e = dict(id=len(eg), base=t["result_base"], words=words, last_bytes=0, glg=resglg, g0=o.get("resg0", 0), l1_address=addr, after_tile=t["id"], after_dma=-1, not_before_cycle=0, hold_tile=-1)
            if double_buffer and t["id"] + 2 < len(tiles):
                e["hold_tile"] = t["id"] + 2
            eg.append(e); addr += -(-words * WB // 64) * 64
    for x in extra_egress:
        e = dict(id=len(eg), last_bytes=0, glg=resglg, g0=0, after_tile=-1, after_dma=-1, not_before_cycle=0, hold_tile=-1, l1_address=addr); e.update(x)
        eg.append(e); addr += -(-e["words"] * WB // 64) * 64
    w["egress"] = eg
    w["description"] = f"PE-1.3: {ID.BASES[base][3]}; read-out of {export}" + (", two result buffers" if double_buffer else "")
    w["source"] = dict(w["source"], pe1_3=dict(base=base, base_id=ID.BASES[base][1], export=export, double_buffer=bool(double_buffer), release=release))
    assert addr <= 1 << 20, "the L1 model has 1 MiB"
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
    p = derive(sys.argv[1], sys.argv[2], export=sys.argv[3] if len(sys.argv) > 3 else "tiles", double_buffer="--db" in sys.argv)
    r = run(p)
    print(json.dumps({k: v for k, v in r.items() if k not in ("cnt",)}, indent=1))
