#!/usr/bin/env python3
"""PE-1.4 closure: the workloads Group E adds (docs/37 packages E1, E2, E4; sections 11 and 16 of the plan).

    specs() -> name -> dict(scale, set, what, proxy, R, C, spec, gkind, classes, held_out)
    prepare(name) -> path of the base workload                 python3 tools/pe1_4c_wl.py list

The generator is the imported one (aix-arch tb/p524e.py prepare() + tb/p51.py build_workload(), unchanged), as in tools/pe1_4_wl.py, which is not
changed: the workloads of PE-1.4 and their held-out list stay what they were. A workload here is a tile specification, a seed and, where named, the
SYNTHETIC vector client of the imported bench (`gkind`: rtl/l0/l0_vsyn.v, a traffic source on the L0, not a vector unit). The sets:

  H   held out, 64 x 64: twenty workloads of different traffic and dependency patterns, defined here before any candidate of the closure was compared
      and run once per candidate; never used to choose a parameter, a policy, a width or a capacity (section 16 of the plan)
  K   capacity-sensitive (package E2): long runs whose data is several times the L1, for the refill and drain experiments of stage e2
  C   the workload classes of section 11 that PE-1.4 did not run as workloads: result-heavy, vector-heavy (synthetic), matrix-vector dependency
      chains, double-buffered execution, mode transitions. Reduced scale (16 x 16) and target scale
A PROXY is a traffic pattern; its name and its rows say so. Nothing here implements persistent K-blocking, a vector unit or a NoC.
"""
import json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import workload as WL  # noqa: E402

BUILD = os.environ.get("PE_BUILD") or os.path.join(ROOT, "build")
SUITE = "pe1_4c"
OUTD = os.path.join(BUILD, "workloads", SUITE)


def _g(count, m, k, n, res="fresh", **kw):
    return dict(count=count, m=m, k=k, n=n, res=res, **{"arr": 0, **kw})


def specs():
    S = {}

    def add(name, R, spec, st, what, classes, gkind="none", proxy=None, held=False):
        S[name] = dict(scale="t64" if R == 64 else f"r{R}", set=st, what=what, proxy=proxy, R=R, C=R, spec=spec, gkind=gkind, classes=classes, held_out=held)

    full = lambda groups, seed, kind="gauss": dict(seed=seed, kind=kind, segs=[dict(full=1, parts={"0": groups})])
    split = lambda g0, g1, seed: dict(seed=seed, kind="gauss", segs=[dict(full=0, parts={"0": g0, "1": g1})])
    # ---------------------------------------------------------------- H: held out, target scale (seeds 97xx are used nowhere else)
    H = lambda name, spec, what, classes, **kw: add("hx64_" + name, 64, spec, "H", "64x64 held out: " + what, classes, held=True, **kw)
    H("m1_fresh_k96", full([_g(10, 1, 96, 48)], 9701), "ten FULL tiles of 1 x 96 x 48, every operand new", ["fresh operand refill", "small M"])
    H("m2_resident", full([_g(12, 2, 128, 64, "weight")], 9702), "twelve FULL tiles of 2 x 128 x 64, the K x N operand resident", ["reused weights", "small M"])
    H("m3_act", full([_g(10, 3, 128, 64, "act")], 9703), "ten FULL tiles of 3 x 128 x 64, the M x K operand resident, a new K x N operand per tile", ["fresh operand refill", "small M"])
    H("m5_fresh", full([_g(10, 5, 112, 56)], 9704), "ten FULL tiles of 5 x 112 x 56, fresh", ["fresh operand refill", "small M"])
    H("m6_weight_k64", full([_g(12, 6, 64, 64, "weight")], 9705), "twelve FULL tiles of 6 x 64 x 64, resident K x N operand", ["reused weights"])
    H("m12_fresh", full([_g(8, 12, 128, 64)], 9706), "eight FULL tiles of 12 x 128 x 64, fresh", ["fresh operand refill"])
    H("m20_resident", full([_g(8, 20, 96, 64, "weight")], 9707), "eight FULL tiles of 20 x 96 x 64, resident K x N operand", ["reused weights"])
    H("m48_fresh", full([_g(6, 48, 128, 64)], 9708), "six FULL tiles of 48 x 128 x 64, fresh", ["fresh operand refill", "result-heavy writeback"])
    H("m64_weight", full([_g(6, 64, 128, 64, "weight")], 9709), "six FULL tiles of 64 x 128 x 64, resident K x N operand", ["reused weights", "result-heavy writeback"])
    H("fully_resident", full([_g(10, 16, 128, 64, "resident")], 9710), "ten FULL tiles of 16 x 128 x 64, both operands resident", ["fully resident operands"])
    H("irregular_fresh", full([_g(10, [1, 32], [32, 128], [16, 64])], 9711), "ten FULL tiles of shapes drawn per tile (M 1 to 32, K 32 to 128, N 16 to 64), fresh", ["fresh operand refill", "small and large descriptors"])
    H("irregular_weight", full([_g(10, [1, 16], [64, 128], [32, 64], "weight")], 9712), "ten FULL tiles of drawn shapes, resident K x N operand", ["reused weights", "small and large descriptors"])
    H("split_fresh", split([_g(8, 4, 128, 32)], [_g(8, 4, 128, 32)], 9713), "SPLIT, eight tiles of 4 x 128 x 32 per partition, fresh, both partitions together", ["split matrix mode", "double-buffered matrix execution"])
    H("split_shared", split([_g(8, 8, 96, 32)], [_g(8, 8, 96, 32, shared=1)], 9714), "SPLIT, eight tiles of 8 x 96 x 32 per partition, partition 1 uses partition 0's K x N operands", ["split matrix mode", "reused weights"])
    H("split_weight_staggered", split([_g(8, 4, 128, 32, "weight")], [_g(1, 4, 128, 32, "weight", arr=40), _g(7, 4, 128, 32, "weight")], 9715), "SPLIT, resident K x N operands, partition 1 starts 40 cycles later", ["split matrix mode", "reused weights"])
    H("mode_transitions", dict(seed=9716, kind="gauss", segs=[dict(full=1, parts={"0": [_g(3, 8, 128, 64)]}), dict(full=0, parts={"0": [_g(3, 4, 96, 32)], "1": [_g(3, 4, 96, 32)]}), dict(full=1, parts={"0": [_g(3, 2, 128, 64, "weight")]})]),
      "FULL, then SPLIT, then FULL again (three tiles each)", ["full and split matrix modes"])
    H("proxy_grouped_expert_7", full([_g(2, 2, 128, 64, "weight") for _ in range(7)], 9717), "PROXY grouped expert GEMM: seven K x N operand blocks in turn, two tiles of 2 x 128 x 64 on each", ["reused weights", "small M"], proxy="grouped expert GEMM")
    H("proxy_ffn_three_blocks", full([_g(5, 8, 128, 64, "weight") for _ in range(3)], 9718), "PROXY weight-resident FFN: three K x N operand blocks, five tiles of 8 x 128 x 64 on each", ["reused weights"], proxy="weight-resident FFN")
    H("proxy_attention_m8", full([_g(10, 8, 128, 64, "act")], 9719), "PROXY attention-like: the 8 x 128 operand resident, a new 128 x 64 operand per tile", ["fresh operand refill"], proxy="attention-like")
    H("sparse_arrivals", full([_g(10, 4, 128, 64, arr=[0, 200])], 9720), "ten FULL tiles of 4 x 128 x 64, fresh, each released 0 to 200 cycles after the one before", ["fresh operand refill", "small M"])
    H("mixed_groups", full([_g(3, 1, 128, 64), _g(3, 16, 128, 64, "weight"), _g(3, 4, 96, 48, "act")], 9721), "three groups in turn: 1 x 128 x 64 fresh, 16 x 128 x 64 resident K x N, 4 x 96 x 48 resident M x K", ["fresh operand refill", "reused weights"])
    H("vector_post_m8", full([_g(8, 8, 128, 64)], 9722), "eight FULL tiles of 8 x 128 x 64, fresh, with SYNTHETIC unary vector traffic on the results", ["matrix-vector dependency chains", "synthetic vector-heavy traffic"], gkind="post")
    # ---------------------------------------------------------------- C: classes of section 11 not run as workloads in PE-1.4 (not held out)
    for R, K, N, cnt, tag in ((64, 128, 64, 8, "t64"), (16, 32, 16, 12, "r16")):
        M = R // 4
        Cw = lambda name, spec, what, classes, **kw: add(f"cx{tag[1:]}_" + name, R, spec, "C", f"{R}x{R}: " + what, classes, **kw)
        Cw("result_heavy", full([_g(cnt, R, K // 4, N, "resident")], 9800 + R), f"{cnt} FULL tiles of {R} x {K // 4} x {N}, both operands resident: short products, every result row written back (result-heavy)", ["result-heavy writeback", "fully resident operands"])
        Cw("vector_heavy_map", full([_g(cnt, M, K, N, "weight")], 9801 + R), f"{cnt} FULL tiles of {M} x {K} x {N}, resident K x N operand, SYNTHETIC unary vector operations running continuously beside them (vector-heavy)", ["synthetic vector-heavy traffic"], gkind="map")
        Cw("vector_heavy_mix", full([_g(cnt, M, K, N)], 9802 + R), f"{cnt} FULL tiles of {M} x {K} x {N}, fresh, SYNTHETIC vector operations of four kinds running continuously", ["synthetic vector-heavy traffic", "fresh operand refill"], gkind="mix")
        Cw("chain", full([_g(cnt, M, R, R, chain=1)], 9803 + R), f"{cnt} FULL tiles of {M} x {R} x {R} in a chain: each result is moved by a SYNTHETIC vector operation and is the next tile's M x K operand; a new K x N operand per tile from the DMA (dependency chain)",
           ["matrix-vector dependency chains", "fresh operand refill"], gkind="chain")
        Cw("post2", full([_g(cnt, M, K, N, "weight")], 9804 + R), f"{cnt} FULL tiles of {M} x {K} x {N}, resident K x N operand, SYNTHETIC binary vector traffic on the results", ["matrix-vector dependency chains", "reused weights"], gkind="post2")
        Cw("double_buffered", split([_g(cnt, M, K, N // 2)], [_g(cnt, M, K, N // 2)], 9805 + R), f"SPLIT, {cnt} tiles of {M} x {K} x {N // 2} per partition, fresh: the two partitions load and compute in alternation (double-buffered execution)",
           ["double-buffered matrix execution", "split matrix mode"])
        Cw("mode_transitions", dict(seed=9806 + R, kind="gauss", segs=[dict(full=1, parts={"0": [_g(3, M, K, N)]}), dict(full=0, parts={"0": [_g(3, M // 2, K, N // 2)], "1": [_g(3, M // 2, K, N // 2)]}), dict(full=1, parts={"0": [_g(3, M, K, N, "weight")]})]),
           "FULL, SPLIT, FULL (three tiles each)", ["full and split matrix modes"])
    # ---------------------------------------------------------------- K: capacity-sensitive (package E2): the data of a run is several times any L1 tested, so the L1 is a staging
    # store that the system side refills and drains while the matrix works (tools/pe1_4c_dse.py stage e2 adds the rings and the agent of port 1). Not held out.
    for R, K, N, cnt, tag in ((64, 128, 64, 96, "64"), (16, 32, 16, 64, "16")):
        Kw = lambda name, spec, what, classes, **kw: add(f"kx{tag}_" + name, R, spec, "K", f"{R}x{R}: " + what, classes, **kw)
        Kw("stream", full([_g(cnt, R, K, N)], 9900 + R), f"{cnt} FULL tiles of {R} x {K} x {N}, every operand new: the largest operand and result volume per tile", ["working sets larger than L1", "L1 capacity pressure", "fresh operand refill"])
        Kw("small_m4", full([_g(cnt, 4, K, N)], 9901 + R), f"{cnt} FULL tiles of 4 x {K} x {N}, every operand new: a large K x N block and a small result per tile", ["working sets larger than L1", "small M"])
        Kw("weights", full([_g(4, R // 8, K, N, "weight") for _ in range(cnt // 4)], 9902 + R), f"{cnt // 4} K x N operand blocks in turn, four tiles of {R // 8} x {K} x {N} on each (tile residency in the L0, a new block every four tiles)", ["working sets larger than L1", "reused weights"])
        Kw("result_heavy", full([_g(cnt, R, K // 4, N, "resident")], 9903 + R), f"{cnt} FULL tiles of {R} x {K // 4} x {N}, both operands resident: the result volume alone", ["L1 capacity pressure", "result-heavy writeback"])
    return S


def _generate(name):
    """in a process of its own: the imported generator keeps module state"""
    sp = specs()[name]
    for p in (os.path.join(ROOT, "legacy"), os.path.join(ROOT, "legacy", "tb")):
        sys.path.insert(0, p)
    import p51, p524e as E, p524e1 as E1  # noqa: F401
    W = {name: dict(R=sp["R"], C=sp["C"], KMAX=128, opts={}, seed=1, spec=sp["spec"], why=sp["what"], scenario=sp["set"])}
    a = dict(E1.W("W3", wbnd=16, org="b8x64", rate=256, vl=4, buf=1024, cv="sticky"), link=E.link(1, 256))      # the architecture of the PE-1.3 candidate point, as tools/pe1_4_wl.py
    s = dict(name=name, workload=name, gkind=sp["gkind"], garr="cont", burst=0)
    work = os.path.join(BUILD, "legacy_work", SUITE)
    os.makedirs(work, exist_ok=True)
    run = E.prepare(a, s, W, files=True, work=work, rid=name)
    run = dict(run, feed=dict(run["feed"], INGNI=4))
    man = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    w = WL.from_legacy(run, work, description=sp["what"], source=dict(repository=man["source_repository"], commit=man["source_commit"], suite=SUITE, config_id=name, categories=[sp["set"]] + sp["classes"] + ([sp["proxy"] + " (PROXY)"] if sp["proxy"] else []),
                                                                         held_out=sp["held_out"], generator="aix-arch tb/p524e.py prepare() + tb/p51.py build_workload(), unchanged; tile specification of tools/pe1_4c_wl.py", expected_cycles=None))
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


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["_generate"]:
        _generate(a[1])
    elif a[:1] == ["prepare"]:
        for n in (a[1:] or list(specs())):
            try:
                print(n, WL.digest(WL.load(prepare(n)))[:16])
            except Exception as e:
                print(n, "FAILED", str(e)[-600:])
    else:
        for n, s in specs().items():
            print(f"{n:34s} {s['set']} {'HELD OUT ' if s['held_out'] else ''}{s['gkind']:6s} {s['what']}")
