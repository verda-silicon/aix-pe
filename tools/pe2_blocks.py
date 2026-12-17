"""PE-2 P3: the development (D) and independent holdout (H) run matrices of docs/103 section 4, as instances (docs/106 section 4). Called by tools/pe2_run.py.

Cell counts are those pre-registered in docs/103: D-a 8, D-b 18, D-c 8, D-d 2 (36); H-a 12, H-b 12, H-c 4, H-d 4 (32). Reduced-scale instances are NEW bases
generated with the snapshot's generator from the tile specifications below (no vector client; the array size and the shapes scale, the generator's architecture
point does not); 64 x 64 instances are existing bases: for D the stage-f.2 bases, for H bases that no candidate run has used (H2 families, the RV-held set,
the closure's cx64 set). An instance that cannot be planned is recorded in the manifest as a blocker; nothing replaces it silently.
"""
import csv, json, os, sys

import pe2_run as R

STEADY, GATED = "256 steady", "256, half of every 4,096"


def g(count, m, k, n, res="fresh"):
    return dict(count=count, m=m, k=k, n=n, res=res, arr=0)


def spec(s, klass, held):
    """the tile specification of a generated base at scale s (s x s array). held: the holdout variant (other seed, other shapes and counts)"""
    q = max(1, s // 8)
    if klass == "stream":
        parts, what = ([g(20, s, 3 * s // 2, s)], f"20 FULL tiles of {s} x {3 * s // 2} x {s}, every operand new") if held else ([g(24, s, 2 * s, s)], f"24 FULL tiles of {s} x {2 * s} x {s}, every operand new")
    elif klass == "irregular":
        parts = [g(5, s, s, s), g(5, max(1, s // 2 - 1), 2 * s, max(2, s - 1)), g(5, 1, 3 * s // 2, s), g(5, max(1, s // 4), s // 2, max(2, s // 2 + 1))] if held else \
                [g(6, s, 2 * s, s), g(6, s // 2, s, s), g(6, 1, 2 * s, max(2, s // 2)), g(6, max(1, s // 4 + 1), 3 * s // 2, max(2, s - 3))]
        what = "irregular and tail tiles: four groups of different shapes, among them M = 1 and N below the array"
    elif klass == "weight":
        parts = [g(5, max(2, s // 4), 2 * s, s, "weight") for _ in range(5)] if held else [g(4, q, 2 * s, s, "weight") for _ in range(6)]
        what = f"{5 if held else 6} K x N operand blocks in turn, {5 if held else 4} tiles on each (the K x N operand resident, a new M x K operand per tile)"
    elif klass == "result":
        parts, what = ([g(20, s, max(2, s // 4), s, "resident")], f"20 FULL tiles of {s} x {max(2, s // 4)} x {s}, both operands resident: result volume alone") if held else \
                      ([g(24, s, s // 2, s, "resident")], f"24 FULL tiles of {s} x {s // 2} x {s}, both operands resident: result volume alone")
    elif klass == "resid":
        parts = [g(3, max(2, s // 4), 2 * s, s, "weight") for _ in range(10)] if held else [g(4, q, 2 * s, s, "weight") for _ in range(12)]
        what = f"{10 if held else 12} K x N operand blocks in turn on an L1 reduced to the smallest capacity the planner accepts (capacity-bound)"
    seed = 5200 + s * 10 + ("stream", "irregular", "weight", "result", "resid").index(klass) + (500 if held else 0)
    return dict(R=s, C=s, klass=klass, held_out=bool(held), what=f"{s}x{s} PE-2 {'holdout' if held else 'development'}: " + what, spec=dict(seed=seed, kind="gauss", segs=[dict(full=1, parts={"0": parts})]))


def inst(block, scale, klass, tag, base=None, held=False, tight=False, ext=STEADY, hw=None, opt=None):
    x = dict(block=block, scale=scale, klass=klass, setting=tag, ext=ext, hw=dict(hw or {}), opt=dict(dict(xlat=0, xshared=0), **(opt or {})), depth=1024, tight=bool(tight))
    if base:
        x["base"] = base
    else:
        kl = {"W-STREAM": "stream", "W-IRREG": "irregular", "W-WEIGHT": "weight", "W-RESULT": "result", "W-RESID": "resid"}[klass]
        x["base"] = f"p2{'h' if held else 'd'}{scale}_{kl}"; x["spec"] = spec(scale, kl, held)
    x["id"] = f"{block}__{scale}__{x['base']}__{tag}"
    return x


B64D = {"W-STREAM": "kx64_stream", "W-RESULT": "kx64_result_heavy", "W-RESID": "rv_ii_layered_g36_m4"}
B64H = {"W-IRREG": "h264_14_irregular", "W-STREAM": "h264_01_fresh", "W-WEIGHT": "h264_05_weight", "W-RESULT": "cx64_result_heavy", "W-RESID": "rvh_i_grouped_g16_m8"}
B16D = {"W-STREAM": "kx16_stream", "W-WEIGHT": "kx16_weights", "W-RESULT": "kx16_result_heavy"}


def matrix(which):
    L = []
    if which == "D":
        for s in (8, 16):      # D-a: reduced-scale bring-up; the W-STREAM cell of this block carries the irregular / tail-tile instance (docs/106 section 4)
            L += [inst("Da", s, "W-IRREG", "steady"), inst("Da", s, "W-WEIGHT", "steady", base=B16D["W-WEIGHT"] if s == 16 else None), inst("Da", s, "W-RESULT", "steady", base=B16D["W-RESULT"] if s == 16 else None),
                  inst("Da", s, "W-RESID", "steady", tight=True)]
        for s in (8, 16, 64):  # D-b: external interaction
            for kl in ("W-STREAM", "W-RESID"):
                b = B64D[kl] if s == 64 else (B16D["W-STREAM"] if (s == 16 and kl == "W-STREAM") else None)
                kw = dict(base=b, tight=(kl == "W-RESID" and s != 64))
                L += [inst("Db", s, kl, "xlat128", opt=dict(xlat=128), **kw), inst("Db", s, kl, "xlat128_cr2", opt=dict(xlat=128), hw=dict(SACR=2), **kw), inst("Db", s, kl, "gated", ext=GATED, **kw)]
        for s in (16, 64):     # D-c: bank organisation and in-flight limit
            for kl in ("W-STREAM", "W-RESULT"):
                b = B64D[kl] if s == 64 else B16D[kl]
                L += [inst("Dc", s, kl, "1rw", base=b, hw=dict(L1TP=0)), inst("Dc", s, kl, "fw4_cr8", base=b, hw=dict(SAFW=4, SAFR=4, SACR=8))]
        L += [inst("Dd", 32, "W-STREAM", "steady"), inst("Dd", 32, "W-RESID", "steady", tight=True)]      # D-d: the optional scale
    else:
        for s in (8, 16, 64):  # H-a: steady, new instances; the W-STREAM cell carries the irregular / tail-tile instance
            L += [inst("Ha", s, "W-IRREG", "steady", base=B64H["W-IRREG"] if s == 64 else None, held=True)]
            for kl in ("W-WEIGHT", "W-RESULT", "W-RESID"):
                L += [inst("Ha", s, kl, "steady", base=B64H[kl] if s == 64 else None, held=True, tight=(kl == "W-RESID" and s != 64))]
        for s in (8, 16, 64):  # H-b: latency and credits not used in D
            for kl, b in (("W-STREAM", B64H["W-STREAM"]), ("W-RESID", "rvh_ii_layered_g40_m8")):
                kw = dict(base=b if s == 64 else None, held=True, tight=(kl == "W-RESID" and s != 64))
                L += [inst("Hb", s, kl, "xlat64_cr4", opt=dict(xlat=64), hw=dict(SACR=4), **kw), inst("Hb", s, kl, "xlat256_cr8", opt=dict(xlat=256), hw=dict(SACR=8), **kw)]
        for s in (16, 64):     # H-c: single-port banks, latency 64
            for kl, b in (("W-RESULT", B64H["W-RESULT"]), ("W-WEIGHT", "h264_06_weight")):
                L += [inst("Hc", s, kl, "1rw_xlat64", base=b if s == 64 else None, held=True, hw=dict(L1TP=0), opt=dict(xlat=64))]
        for b in ("rvh_i_layered_g10_m4", "rvh_ii_grouped_g40_m4", "rvh_iii_layered_g76_m4", "rvh_iii_grouped_g80_m8"):      # H-d: gated external interface
            L += [inst("Hd", 64, "W-RESID", "gated", base=b, held=True, ext=GATED)]
    assert len(L) == (36 if which == "D" else 32) and len({x["id"] for x in L}) == len(L)
    return L


DEPTHS = (1024, 512, 256, 128, 64, 32, 16)


def manifest(which, model_version=None):
    """plan every instance in the snapshot (no simulation); a tight instance takes the SMALLEST L1 depth of DEPTHS for which the pinned planner makes a plan"""
    snap = R.snapshot_state(); rows = []
    for x in matrix(which):
        cand = DEPTHS if x["tight"] else (x["depth"],)
        got = None
        for d in reversed(cand) if x["tight"] else cand:
            r = R.child("plan", dict(x, depth=d))
            if r.get("run") == "planned":
                got = (d, r); break
        if got is None:
            rows.append(dict(x, planned=False, blocker=(r.get("errors") or "")[-300:]))
        else:
            d, r = got
            rows.append(dict(x, depth=d, planned=True, sha=r["workload_sha256"], tiles=r["tiles"], refills=r["refills"], drains=r["drains"], l1_words=r["l1_words"], operand_words=r["operand_words"], result_words=r["result_words"],
                             vector_operations=r["vector_operations"], hardware=r["hardware"]))
        print(("planned " if got else "BLOCKED ") + x["id"], rows[-1].get("depth"), rows[-1].get("blocker", "")[:120], flush=True)
    json.dump(dict(what=f"manifest of block {which} (docs/103 section 4; docs/106): planned and hashed before any run of the block", snapshot=snap, snapshot_after=R.snapshot_state(), recorded=__import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
                   model_version_to_be_evaluated=model_version, instances=len(rows), planned=sum(1 for r in rows if r["planned"]), rows=rows), open(os.path.join(R.RES, f"manifest_{which}.json"), "w"), indent=1)
    return 0


def run(which, only=None):
    man = json.load(open(os.path.join(R.RES, f"manifest_{which}.json"))); line = "development" if which == "D" else "holdout"
    os.makedirs(os.path.join(R.RES, "raw"), exist_ok=True)
    R.snapshot_state()
    for x in man["rows"]:
        out = os.path.join(R.RES, "raw", x["id"] + ".json")
        if (only and x["id"] != only) or os.path.exists(out) or not x["planned"]:
            continue
        assert R.used(line) < R.BUDGET[line], f"the {line} budget is used up"
        r = R.child("pe2", {k: x[k] for k in ("id", "base", "depth", "ext", "hw", "opt", "sha") if k in x} | ({"spec": x["spec"]} if "spec" in x else {}))
        ok = r.get("run") == "run"
        R.ledger(line=line, id=x["id"], start=r["start"], wall_seconds=r["wall_seconds"], outcome=("passed" if r.get("passed") else "FAILED its checks") if ok else ("not run: " + (r.get("errors") or "")[:200]), cycles=r.get("cycles"))
        if ok:
            json.dump(dict(x, result=r), open(out, "w"), indent=1)
        print(("ok   " if ok and r.get("passed") else "FAIL ") + x["id"], r.get("cycles"), r["wall_seconds"], (str(r.get("errors")) or "")[:160], flush=True)
    R.snapshot_state()
    return 0


def main(a):
    if a[0] == "manifest":
        return manifest(a[1], a[a.index("--model") + 1] if "--model" in a else None)
    if a[0] == "run":
        return run(a[1], a[a.index("--only") + 1] if "--only" in a else None)
    raise SystemExit("unknown command")
