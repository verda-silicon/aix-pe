#!/usr/bin/env python3
"""Workload files, format aix-pe-workload version 1 (docs/06_workload_format.md), and the converter from / to the run files of the SV bench.

    from_legacy(run, workdir)     the files <id>.vec .sched .l0img .resmap .dma .gvu of an aix-arch run + its run dictionary -> workload (dict)
    to_legacy(workload, dir, id)  the same files again, and the plusargs of the SV bench
    python3 tools/workload.py info <workload.json[.gz]>

The format describes a simulation, not an instruction set: tiles are the macro-operations the sequencer issues (dimensions,
operand blocks, mode), everything under "sim" is a command to the simulation harness, and addresses are L0 word addresses.
"""
import gzip, hashlib, json, os, sys

FORMAT, VERSION = "aix-pe-workload", 1
# hardware parameters a workload fixes, with the defaults of the SV bench for those a run does not name
HW_DEFAULT = dict(NP=1, BW=0, PF=1, BWR=1, TOPO=0, DENSE=0, L0NB=0, L0WB=8, L0DEPTH=64, L0RLAT=1, L0TP=1, L0MAP=0, L0RB=6, L0ARB=0, L0ACC=1, L0FIX=0, L0MASKG=1, L0RDW=0, NCB=1, CARB=0, DMA=0, GVU=0,
                  L0RARB=0, L0RBND=8, INGQ=0, INGNI=16, L0WBND=0, L0WARB=0, L0WFIX=0)


def _tok(path):
    with open(path) as f:
        return f.read().split()


def from_legacy(run, workdir, description="", source=None):
    rid, feed = run["id"], run.get("feed") or {}
    assert feed.get("WBK") == 1 and feed.get("L0NB"), "the C++ harness covers the banked L0 with result writeback"
    assert not feed.get("L0WL") and not feed.get("UNCON")
    hw = dict(R=run["R"], C=run["C"], KMAX=run["KMAX"], F=run.get("F", 4), NC=2)
    hw.update({k: feed.get(k, d) for k, d in HW_DEFAULT.items()})
    p = lambda ext: os.path.join(workdir, f"{rid}.{ext}")
    w = dict(format=FORMAT, version=VERSION, id=rid, description=description, source=source or {}, hardware=hw,
             sim=dict(seed=run.get("seed", 1), max_cycles=run.get("opts", {}).get("maxcyc", 20000000), options=dict({k: v for k, v in run.get("opts", {}).items() if k != "maxcyc" and isinstance(v, int)}, cyc=1 if run.get("cyc") else 0)),
             operands=dict(A=[], B=[]), tiles=[], dependencies=dict(A=[], B=[]), memory_image=[], operand_schedule=[])
    t, i, tiles = _tok(p("vec")), 0, {}
    while i < len(t):
        c = t[i]
        if c in "AB":
            d0, d1, d2 = int(t[i + 1]), int(t[i + 2]), int(t[i + 3]); n = d1 * d2
            w["operands"][c].append(dict(id=d0, **({"m": d1, "k": d2} if c == "A" else {"k": d1, "n": d2}), data="".join(x.zfill(4) for x in t[i + 4:i + 4 + n])))
            i += 4 + n
        elif c == "J":
            tg, seg, part, full, sh, m, k, n, a, b, arr = (int(x) for x in t[i + 1:i + 12])
            tiles[tg] = dict(id=tg, segment=seg, partition=part, full=full, shared_b=sh, m=m, k=k, n=n, a=a, b=b, arrival=arr, result_base=0, result_stride=0, result_nbytes=0, _e={})
            i += 12
        elif c == "E":
            tg, rw = int(t[i + 1]), int(t[i + 2]); n = tiles[tg]["n"]
            tiles[tg]["_e"][rw] = "".join(x.zfill(8) for x in t[i + 3:i + 3 + n])
            i += 3 + n
        else:
            raise ValueError(f"{p('vec')}: token {c!r}")
    t, i = _tok(p("sched")), 0
    while i < len(t):
        kind, blk, beat, nw, sh, nb = t[i + 1], int(t[i + 2]), int(t[i + 3]), int(t[i + 4]), int(t[i + 5]), int(t[i + 6])
        w["operand_schedule"].append(dict(kind=kind, block=blk, beat=beat, shift=sh, nbytes=nb, words=[int(x) for x in t[i + 7:i + 7 + nw]]))
        i += 7 + nw
    t = _tok(p("l0img"))
    w["memory_image"] = [[int(t[i + 1]), t[i + 2]] for i in range(0, len(t), 3)]
    t, i = _tok(p("resmap")), 0
    while i < len(t):
        if t[i] == "R":
            tg = int(t[i + 1]); tiles[tg].update(result_base=int(t[i + 2]), result_stride=int(t[i + 3]), result_nbytes=int(t[i + 4])); i += 5
        else:
            w["dependencies"][t[i + 1]].append([int(t[i + 2]), int(t[i + 3])]); i += 4
    for tg in sorted(tiles):
        e = tiles[tg].pop("_e")
        tiles[tg]["expected"] = "".join(e[r] for r in range(tiles[tg]["m"]))
        assert tg == len(w["tiles"]); w["tiles"].append(tiles[tg])
    if hw["DMA"]:
        t, i, tr, data = _tok(p("dma")), 0, [], []
        while i < len(t):
            if t[i] == "O":
                v = [int(x) for x in t[i + 1:i + 12]]
                tr.append(dict(id=v[0], kind="AB"[v[1]], block=v[2], slot=v[3], base=v[4], words=v[5], after_tile=v[6], glg=v[7], g0=v[8], initial=v[9], payload_bytes=v[10], data_offset=len(data))); i += 12
            else:
                data.append(t[i + 1]); i += 2
        w["dma"] = dict(transfers=tr, data=data)
    if hw["GVU"]:
        ops, needs, loop = [], [], 0
        for line in open(p("gvu")):
            f = line.split()
            if not f:
                continue
            if f[0] == "G":
                v = [int(x) for x in f[1:]]
                ops.append(dict(id=v[0], op=v[1], s0=v[2], s1=v[3], d=v[4], words=v[5], glg=v[6:9], g0=v[9:12], after_tile=v[12], not_before_cycle=v[13], critical=v[14] if len(v) > 14 else 0))
            elif f[0] == "D":
                needs.append([int(f[1]), int(f[2])])
            elif f[0] == "L":
                loop = int(f[1])
        w["vector"] = dict(loop=loop, operations=ops, tile_needs=needs)
    return w


def to_legacy(w, d, rid=None):
    """-> (plusargs of the SV bench, seed); the files go to d/<id>.*"""
    rid, hw = rid or w["id"], w["hardware"]
    os.makedirs(d, exist_ok=True)
    p = lambda ext: os.path.join(d, f"{rid}.{ext}")
    chunks = lambda s, n: [s[i:i + n] for i in range(0, len(s), n)]
    with open(p("vec"), "w") as f:
        for c in "AB":
            for o in w["operands"][c]:
                d0, d1 = (o["m"], o["k"]) if c == "A" else (o["k"], o["n"])
                f.write(f"{c} {o['id']} {d0} {d1}\n" + " ".join(chunks(o["data"], 4)) + "\n")
        for t in w["tiles"]:
            f.write(f"J {t['id']} {t['segment']} {t['partition']} {t['full']} {t['shared_b']} {t['m']} {t['k']} {t['n']} {t['a']} {t['b']} {t['arrival']}\n")
        for t in w["tiles"]:
            for r, row in enumerate(chunks(t["expected"], 8 * t["n"])):
                f.write(f"E {t['id']} {r} " + " ".join(chunks(row, 8)) + "\n")
    with open(p("sched"), "w") as f:
        for s in w["operand_schedule"]:
            f.write(f"S {s['kind']} {s['block']} {s['beat']} {len(s['words'])} {s['shift']} {s['nbytes']} " + " ".join(map(str, s["words"])) + "\n")
    with open(p("l0img"), "w") as f:
        f.writelines(f"W {a} {h}\n" for a, h in w["memory_image"])
    with open(p("resmap"), "w") as f:
        f.writelines(f"R {t['id']} {t['result_base']} {t['result_stride']} {t['result_nbytes']}\n" for t in w["tiles"])
        f.writelines(f"D {c} {b} {t}\n" for c in "AB" for b, t in w["dependencies"][c])
    args = [f"+vec={p('vec')}", f"+sched={p('sched')}", f"+l0img={p('l0img')}", f"+resmap={p('resmap')}"]
    if hw["DMA"]:
        with open(p("dma"), "w") as f:
            for o in w["dma"]["transfers"]:
                f.write(f"O {o['id']} {'AB'.index(o['kind'])} {o['block']} {o['slot']} {o['base']} {o['words']} {o['after_tile']} {o['glg']} {o['g0']} {o['initial']} {o['payload_bytes']}\n")
                f.writelines(f"W {x}\n" for x in w["dma"]["data"][o["data_offset"]:o["data_offset"] + o["words"]])
        args.append(f"+dmafile={p('dma')}")
    if hw["GVU"]:
        with open(p("gvu"), "w") as f:
            f.write(f"L {w['vector']['loop']}\n")
            f.writelines(f"G {o['id']} {o['op']} {o['s0']} {o['s1']} {o['d']} {o['words']} {' '.join(map(str, o['glg']))} {' '.join(map(str, o['g0']))} {o['after_tile']} {o['not_before_cycle']} {o['critical']}\n" for o in w["vector"]["operations"])
            f.writelines(f"D {a} {b}\n" for a, b in w["vector"]["tile_needs"])
        args.append(f"+gvufile={p('gvu')}")
    return args


def load(path):
    with (gzip.open(path, "rt") if path.endswith(".gz") else open(path)) as f:
        w = json.load(f)
    assert w.get("format") == FORMAT and w.get("version") == VERSION, f"{path}: not an {FORMAT} v{VERSION} file"
    return w


def save(w, path):
    s = json.dumps(w, separators=(",", ":"))
    if path.endswith(".gz"):
        with open(path, "wb") as f:      # mtime 0: the same workload gives the same file
            with gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:
                g.write(s.encode())
    else:
        open(path, "w").write(s)
    return hashlib.sha256(s.encode()).hexdigest()


def digest(w):
    return hashlib.sha256(json.dumps(w, separators=(",", ":")).encode()).hexdigest()


def summary(w):
    hw, T = w["hardware"], w["tiles"]
    return dict(id=w["id"], array=f"{hw['R']}x{hw['C']}", kmax=hw["KMAX"], tiles=len(T), full_tiles=sum(t["full"] for t in T), split_tiles=sum(1 - t["full"] for t in T), shared_b_tiles=sum(t["shared_b"] for t in T),
                useful_macs=sum(t["m"] * t["k"] * t["n"] for t in T), operand_blocks=len(w["operands"]["A"]) + len(w["operands"]["B"]), dependencies=len(w["dependencies"]["A"]) + len(w["dependencies"]["B"]),
                dma_transfers=len(w.get("dma", {}).get("transfers", [])), dma_words=len(w.get("dma", {}).get("data", [])), vector_operations=len(w.get("vector", {}).get("operations", [])),
                l0=f"{hw['L0NB']} x {hw['L0WB']} B x {hw['L0DEPTH']}", seed=w["sim"]["seed"], options=w["sim"]["options"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "info":
        print(json.dumps(summary(load(sys.argv[2])), indent=1))
    else:
        sys.exit(__doc__)
