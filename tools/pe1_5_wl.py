#!/usr/bin/env python3
"""The workload sets of PE-1.5 (docs/51 section 3; docs/56 sections 4.4 and 5): DV (development-validation), H2 (final blind test), RV (revisit
workloads of stage c, split into RV-cal and RV-held).

    python3 tools/pe1_5_wl.py list [SET]
    python3 tools/pe1_5_wl.py prepare [SET | name ...]        -> build/workloads/pe1_5/<name>.json (the imported generator, unchanged)
    python3 tools/pe1_5_wl.py manifest                        -> results/pe1_5b/sets_manifest.json: every workload with its specification and SHA-256

RULES. The specifications are a function of this file alone (fixed seeds). The manifest is written and committed BEFORE any policy is compared and
before any RTL or model run of a set. DV may guide development; no parameter is fitted to it. H2 is evaluated once, after the model parameters and
the candidate policies are frozen in a commit; nothing is refitted against it. RV-held is fixed here, before the planner is compared.

POPULATION of DV and H2 (stated before any result): 64 x 64, FULL and SPLIT matrix workloads of six families, tile shapes and counts drawn from the
ranges in `draw()`; no synthetic vector client (the scheduling model does not model it: docs/57 lists that as a limit, and its error on the
calibration workloads that have one is reported there). The same ranges for both sets; different seeds for the draws and for the data.

RV. A PROXY of grouped and of layered weights: G weight blocks (K x N operands of 16 KiB at 64 x 64) visited again and again, a new M x K operand
per tile. The imported generator makes every visit a block of its own; here the block of a later visit gets the CONTENT of the group's first visit
(operand data and transfer words copied, the expected results recomputed by the functional reference model/reference/pe_ref.py), and the identity is
recorded in `objects`. The L0 plan is the imported planner's and is not changed: it fetches the block of every visit from the L1 again (eviction and
re-fetch at the L0). Whether the L1 still holds the content, or must fetch it from outside again, is what the new planner decides.
"""
import json, os, random, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import workload as WL  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
SUITE = "pe1_5"
OUTD = os.path.join(BUILD, "workloads", SUITE)
RES = os.path.join(ROOT, "results", "pe1_5b")
N_PER_FAMILY = 4
FAMILIES = ("fresh", "weight", "act", "irregular", "split", "mixed")
M_VALUES = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64)
K_VALUES = (48, 64, 80, 96, 112, 128)
N_VALUES = (16, 24, 32, 40, 48, 56, 64)
SEEDS = dict(DV=(15000, 615), H2=(25000, 925))      # (seed of the data, seed of the draws)


def _g(count, m, k, n, res="fresh", **kw):
    return dict(count=count, m=m, k=k, n=n, res=res, **{"arr": 0, **kw})


def draw(set_name):
    """the specifications of DV or H2: name -> dict(family, what, spec, export)"""
    dseed, rseed = SEEDS[set_name]
    rng = random.Random(rseed)
    full = lambda groups, seed: dict(seed=seed, kind="gauss", segs=[dict(full=1, parts={"0": groups})])
    split = lambda g0, g1, seed: dict(seed=seed, kind="gauss", segs=[dict(full=0, parts={"0": g0, "1": g1})])
    S, n = {}, 0
    for fam in FAMILIES:
        for i in range(N_PER_FAMILY):
            n += 1
            seed = dseed + n
            m, k, nn = rng.choice(M_VALUES), rng.choice(K_VALUES), rng.choice(N_VALUES)
            export = "rows" if rng.randrange(6) == 0 else "tiles"
            if fam == "fresh":
                c = rng.randint(6, 12)
                spec, what = full([_g(c, m, k, nn)], seed), f"{c} FULL tiles of {m} x {k} x {nn}, every operand new"
            elif fam == "weight":
                G, tg = rng.randint(1, 4), rng.randint(2, 5)
                spec, what = full([_g(tg, m, k, nn, "weight") for _ in range(G)], seed), f"{G} K x N blocks in turn, {tg} FULL tiles of {m} x {k} x {nn} on each"
            elif fam == "act":
                c = rng.randint(6, 12)
                spec, what = full([_g(c, m, k, nn, "act")], seed), f"{c} FULL tiles of {m} x {k} x {nn}, the M x K operand resident, a new K x N operand per tile"
            elif fam == "irregular":
                c, res = rng.randint(8, 12), rng.choice(("fresh", "weight"))
                mh, kl, nl = rng.choice((8, 16, 32, 64)), rng.choice((32, 48, 64)), rng.choice((16, 24, 32))
                spec, what = full([_g(c, [1, mh], [kl, 128], [nl, 64], res)], seed), f"{c} FULL tiles of shapes drawn per tile (M 1 to {mh}, K {kl} to 128, N {nl} to 64), {res}"
            elif fam == "split":
                c, res = rng.randint(4, 8), rng.choice(("fresh", "weight"))
                m2, n2 = rng.choice((2, 4, 8, 16)), rng.choice((16, 24, 32))
                spec, what = split([_g(c, m2, k, n2, res)], [_g(c, m2, k, n2, res)], seed), f"SPLIT, {c} tiles of {m2} x {k} x {n2} per partition, {res}"
                m, nn = m2, n2
            else:
                arr = rng.choice((0, 100, 200))
                m1, m3 = rng.choice(M_VALUES[:8]), rng.choice(M_VALUES[:8])
                if rng.randrange(4) == 0:
                    spec = dict(seed=seed, kind="gauss", segs=[dict(full=1, parts={"0": [_g(3, m, k, nn)]}), dict(full=0, parts={"0": [_g(3, min(m, 8), k, 32)], "1": [_g(3, min(m, 8), k, 32)]}), dict(full=1, parts={"0": [_g(3, m3, k, nn, "weight")]})])
                    what = f"FULL ({m} x {k} x {nn}, fresh), SPLIT ({min(m, 8)} x {k} x 32), FULL ({m3} x {k} x {nn}, resident K x N): three tiles each"
                else:
                    spec = full([_g(3, m1, k, nn, arr=[0, arr] if arr else 0), _g(3, m, k, nn, "weight"), _g(3, m3, k, nn, "act")], seed)
                    rel = f" (released 0 to {arr} cycles apart)" if arr else ""
                    what = f"three groups in turn: {m1} x {k} x {nn} fresh{rel}, {m} x {k} x {nn} resident K x N, {m3} x {k} x {nn} resident M x K"
            name = f"{set_name.lower()}64_{n:02d}_{fam}"
            S[name] = dict(set=set_name, family=fam, what="64x64: " + what, spec=spec, export=export, m=m, proxy=None)
    return S


# RV: (name, class, pattern, groups, passes or visits, tiles per visit, m, seed, held)
RV = [("rv_i_layered_g8_m8", "i", "layered", 8, 4, 2, 8, 35001, False), ("rv_i_grouped_g12_m4", "i", "grouped", 12, 48, 1, 4, 35002, False), ("rv_i_layered_g20_m16", "i", "layered", 20, 3, 1, 16, 35003, False),
      ("rv_ii_layered_g36_m4", "ii", "layered", 36, 3, 1, 4, 35004, False), ("rv_ii_grouped_g44_m8", "ii", "grouped", 44, 130, 1, 8, 35005, False), ("rv_ii_grouped_g36_m4", "ii", "grouped", 36, 110, 2, 4, 35006, False),
      ("rv_iii_layered_g72_m4", "iii", "layered", 72, 3, 1, 4, 35007, False), ("rv_iii_grouped_g84_m4", "iii", "grouped", 84, 250, 1, 4, 35008, False),
      ("rvh_i_layered_g10_m4", "i", "layered", 10, 4, 1, 4, 45001, True), ("rvh_i_grouped_g16_m8", "i", "grouped", 16, 60, 2, 8, 45002, True), ("rvh_i_layered_g6_m16", "i", "layered", 6, 6, 2, 16, 45003, True),
      ("rvh_ii_layered_g40_m8", "ii", "layered", 40, 3, 1, 8, 45004, True), ("rvh_ii_grouped_g40_m4", "ii", "grouped", 40, 120, 1, 4, 45005, True), ("rvh_ii_layered_g48_m4", "ii", "layered", 48, 2, 2, 4, 45006, True),
      ("rvh_iii_layered_g76_m4", "iii", "layered", 76, 3, 1, 4, 45007, True), ("rvh_iii_grouped_g80_m8", "iii", "grouped", 80, 240, 1, 8, 45008, True), ("rvh_iii_grouped_g72_m16", "iii", "grouped", 72, 200, 1, 16, 45009, True),
      ("rvh_iii_layered_g88_m8", "iii", "layered", 88, 2, 1, 8, 45010, True)]
RV_CLASS = {"i": "the distinct weights exceed the L0's operand region (64 KiB as the imported planner uses it) and fit an L1 of 512 KiB", "ii": "the distinct weights exceed 512 KiB and fit 1 MiB", "iii": "the distinct weights exceed 1 MiB and fit 2 MiB"}
RK, RN = 128, 64


def rv_visits(pattern, G, count, seed):
    """the order in which the groups are visited: layered = `count` passes over all groups in order; grouped = `count` visits drawn with a skew (weight 1 / rank), never the same group twice in a row"""
    if pattern == "layered":
        return [g for _ in range(count) for g in range(G)]
    rng = random.Random(seed)
    wts = [1.0 / (r + 1) for r in range(G)]
    out = []
    while len(out) < count:
        g = rng.choices(range(G), wts)[0]
        if not out or out[-1] != g:
            out.append(g)
    return out


def rv_specs():
    S = {}
    for name, cls, pat, G, cnt, tv, m, seed, held in RV:
        vis = rv_visits(pat, G, cnt, seed)
        spec = dict(seed=seed, kind="gauss", segs=[dict(full=1, parts={"0": [_g(tv, m, RK, RN, "weight") for _ in vis]})])
        S[name] = dict(set="RV-held" if held else "RV-cal", family=f"revisit, {pat}", working_set_class=cls, what=f"64x64 PROXY of {pat} weights: {G} K x N blocks of {RK} x {RN}, {len(vis)} visits ({'passes over all blocks in order' if pat == 'layered' else 'drawn with a skew'}), "
                       f"{tv} tile(s) of {m} x {RK} x {RN} per visit with a new M x K operand; {RV_CLASS[cls]}", spec=spec, export="tiles", m=m, proxy=f"{pat} weights", visits=vis, groups=G)
    return S


def specs(which=None):
    S = {}
    for s in ("DV", "H2"):
        if which in (None, s):
            S.update(draw(s))
    if which in (None, "RV", "RV-cal", "RV-held"):
        S.update({n: v for n, v in rv_specs().items() if which in (None, "RV") or v["set"] == which})
    return S


def _revisit(w, vis, tv):
    """the block of every later visit of a group gets the content of the group's first visit; expected results recomputed; identities recorded"""
    from model.reference import pe_ref as REF
    tiles = w["tiles"]
    assert len(tiles) == len(vis) * tv, (len(tiles), len(vis), tv)
    B = {o["id"]: o for o in w["operands"]["B"]}
    xb = {d["block"]: d for d in w["dma"]["transfers"] if d["kind"] == "B"}
    data = w["dma"]["data"]
    first, obj = {}, {}
    for v, g in enumerate(vis):
        blk = tiles[v * tv]["b"]
        assert all(tiles[v * tv + i]["b"] == blk for i in range(tv)), "a visit uses one K x N block"
        if g not in first:
            first[g] = blk
        else:
            src = first[g]
            assert (B[src]["k"], B[src]["n"]) == (B[blk]["k"], B[blk]["n"]) and xb[src]["words"] == xb[blk]["words"]
            B[blk]["data"] = B[src]["data"]
            a, b, n = xb[src]["data_offset"], xb[blk]["data_offset"], xb[blk]["words"]
            data[b:b + n] = data[a:a + n]
        obj[str(blk)] = g
    exp = REF.expected_rows(w)
    for t in tiles:
        t["expected"] = exp[t["id"]]
    w["objects"] = dict(B=obj)
    assert not REF.check_expected(w)
    return w


def _generate(name):
    """in a process of its own: the imported generator keeps module state"""
    sp = specs()[name]
    for p in (os.path.join(ROOT, "legacy"), os.path.join(ROOT, "legacy", "tb")):
        sys.path.insert(0, p)
    import p51, p524e as E, p524e1 as E1  # noqa: F401
    W = {name: dict(R=64, C=64, KMAX=128, opts={}, seed=1, spec=sp["spec"], why=sp["what"], scenario=sp["set"])}
    a = dict(E1.W("W3", wbnd=16, org="b8x64", rate=256, vl=4, buf=1024, cv="sticky"), link=E.link(1, 256))      # the architecture of the PE-1.3 candidate point, as tools/pe1_4c_wl.py
    s = dict(name=name, workload=name, gkind="none", garr="cont", burst=0)
    work = os.path.join(BUILD, "legacy_work", SUITE)
    os.makedirs(work, exist_ok=True)
    run = E.prepare(a, s, W, files=True, work=work, rid=name)
    run = dict(run, feed=dict(run["feed"], INGNI=4))
    man = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    w = WL.from_legacy(run, work, description=sp["what"], source=dict(repository=man["source_repository"], commit=man["source_commit"], suite=SUITE, config_id=name, categories=[sp["set"], sp["family"]] + ([sp["proxy"] + " (PROXY)"] if sp["proxy"] else []),
                                                                         generator="aix-arch tb/p524e.py prepare() + tb/p51.py build_workload(), unchanged; tile specification of tools/pe1_5_wl.py", expected_cycles=None))
    if sp["set"].startswith("RV"):
        from model.reference import pe_ref as REF
        assert not REF.check_expected(w), "the functional reference does not reproduce the generator's expected results"
        w = _revisit(w, sp["visits"], len(w["tiles"]) // len(sp["visits"]))
        w["source"]["revisit"] = "tools/pe1_5_wl.py _revisit: content of a group's first visit copied to its later visits; expected results recomputed (model/reference/pe_ref.py)"
    os.makedirs(OUTD, exist_ok=True)
    WL.save(w, os.path.join(OUTD, name + ".json"))


def prepare(name):
    p = os.path.join(OUTD, name + ".json")
    if os.path.exists(p):
        return p
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_generate", name], capture_output=True, text=True)
    if r.returncode or not os.path.exists(p):
        raise RuntimeError(f"generating {name} failed:\n{(r.stdout + r.stderr)[-1500:]}")
    return p


def register():
    """the workloads as bases of tools/ingress_dse.py, so that tools/pe1_3_dse.py derive() finds them"""
    import ingress_dse as ID
    for n, s in specs().items():
        ID.BASES.setdefault(n, (SUITE, n, {}, s["what"]))


def manifest(jobs=6):
    from concurrent.futures import ThreadPoolExecutor
    S = specs()
    with ThreadPoolExecutor(jobs) as ex:
        res = list(ex.map(lambda n: (n, _try(n)), S))
    doc = dict(note="The workload sets of PE-1.5 (tools/pe1_5_wl.py): written and committed before any policy comparison and before any run of a set. DV: development-validation (may guide development; no parameter fitted to it). "
                    "H2: final blind test (evaluated once after the freeze; nothing refitted against it). RV-cal / RV-held: the revisit workloads of stage c (RV-held fixed here before the planner is compared).",
               population="64 x 64; FULL and SPLIT matrix workloads; no synthetic vector client (outside the scheduling model, stated before any result)",
               ranges=dict(families=FAMILIES, per_family=N_PER_FAMILY, M=M_VALUES, K=K_VALUES, N=N_VALUES, seeds=SEEDS), revisit_classes=RV_CLASS, workloads={})
    for n, r in res:
        s = S[n]
        doc["workloads"][n] = dict(set=s["set"], family=s["family"], what=s["what"], export=s["export"], proxy=s["proxy"], specification=s["spec"] if not s["set"].startswith("RV") else dict(seed=s["spec"]["seed"], groups=s["groups"], visits=s["visits"]),
                                   working_set_class=s.get("working_set_class"), **r)
    os.makedirs(RES, exist_ok=True)
    json.dump(doc, open(os.path.join(RES, "sets_manifest.json"), "w"), indent=1, sort_keys=True)
    bad = [n for n, r in res if "error" in r]
    print(f"{len(res)} workloads, {len(bad)} could not be generated", bad)
    return 1 if bad else 0


def _try(n):
    try:
        w = WL.load(prepare(n))
        return dict(sha256=WL.digest(w), tiles=len(w["tiles"]), useful_macs=sum(t["m"] * t["k"] * t["n"] for t in w["tiles"]), dma_transfers=len(w.get("dma", {}).get("transfers", [])), dma_words=len(w.get("dma", {}).get("data", [])))
    except Exception as e:
        return dict(error=str(e)[-400:])


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["_generate"]:
        _generate(a[1])
    elif a[:1] == ["prepare"]:
        names = [n for x in a[1:] for n in (specs(x) if x in ("DV", "H2", "RV", "RV-cal", "RV-held") else [x])] or list(specs())
        for n in names:
            try:
                print(n, WL.digest(WL.load(prepare(n)))[:16])
            except Exception as e:
                print(n, "FAILED", str(e)[-700:])
    elif a[:1] == ["manifest"]:
        sys.exit(manifest())
    elif a[:1] == ["list"]:
        for n, s in specs(a[1] if len(a) > 1 else None).items():
            print(f"{n:28s} {s['set']:8s} {s['export']:5s} {s['what']}")
    else:
        sys.exit(__doc__)
