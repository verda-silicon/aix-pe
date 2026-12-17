"""PE-2 P3: runs inside the read-only snapshot of the pin (called by tools/pe2_run.py in a process of its own; every import below is the SNAPSHOT's).

An instance x: id, base, depth (words per L1 bank), ext (a name of tools/pe1_5c.py EXT), hw (overrides: SAFW, SAFR, SACR, L1TP, ...), opt (xlat, xshared),
novector. The workload is assembled exactly as stage f.2 assembled its candidate runs (tools/pe1_5d.py arena_workload, tools/pe1_5f2.py workload), with two
differences that are workload-file options and not RTL: the L1 capacity is given in words per bank, and a base may be derived without its vector operations.
"""
import json, os


def _setup():
    import pe1_5c as C, pe1_4c_dse as E4, ingress_dse as ID, pe1_5_wl as W5
    W5.register()
    for n, s in E4.CSPECS.items():
        ID.BASES.setdefault(n, (E4.WC.SUITE, n, {}, s["what"]))
    return C, E4, W5


CAND = dict(L1CFGV=1, L1OWN=1, L1OWNRC=1, L1OWNPR=0, L1OWNRB=0, L1POL=1, SYSA=1, SARSRR=1, SACRM=1, SACR=4, SAFW=2, SAFR=2, L1ORG=0, L1RLAT=1, L1TP=1)      # the candidate (docs/95)


SUITE2 = "pe2"


def generate(name, sp):
    """a NEW base from a tile specification, with the snapshot's generator exactly as tools/pe1_4c_wl.py _generate uses it (the imported aix-arch generator, the
    architecture point of the PE-1.3 candidate); only the array size and the tile specification are this stage's. -> path (build/workloads/pe2/<name>.json)"""
    import sys, pe_run as P, workload as WL, ingress_dse as ID
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(P.__file__)))
    out = os.path.join(P.BUILD, "workloads", SUITE2, name + ".json")
    ID.BASES.setdefault(name, (SUITE2, name, {}, sp["what"]))
    if os.path.exists(out):
        return out
    for q in (os.path.join(ROOT, "legacy"), os.path.join(ROOT, "legacy", "tb")):
        sys.path.insert(0, q)
    import p51, p524e as E, p524e1 as E1  # noqa: F401
    W = {name: dict(R=sp["R"], C=sp["C"], KMAX=128, opts={}, seed=1, spec=sp["spec"], why=sp["what"], scenario="pe2")}
    a = dict(E1.W("W3", wbnd=16, org="b8x64", rate=256, vl=4, buf=1024, cv="sticky"), link=E.link(1, 256))
    s = dict(name=name, workload=name, gkind="none", garr="cont", burst=0)
    work = os.path.join(P.BUILD, "legacy_work", SUITE2); os.makedirs(work, exist_ok=True)
    run = E.prepare(a, s, W, files=True, work=work, rid=name)
    run = dict(run, feed=dict(run["feed"], INGNI=4))
    man = json.load(open(os.path.join(ROOT, "provenance", "manifest.json")))
    w = WL.from_legacy(run, work, description=sp["what"], source=dict(repository=man["source_repository"], commit=man["source_commit"], suite=SUITE2, config_id=name, categories=["pe2", sp["klass"]], held_out=bool(sp.get("held_out")),
                                                                     generator="aix-arch tb/p524e.py prepare() + tb/p51.py build_workload(), unchanged; tile specification of tools/pe2_blocks.py", expected_cycles=None))
    os.makedirs(os.path.dirname(out), exist_ok=True); WL.save(w, out)
    return out


def plan(x):
    """-> (path, workload): planning only, no simulation"""
    import pe1_5d as D5, pe1_5e as PE, pe1_3_dse as D3, pe1_4_dse as S, workload as WL
    from model.planner import plan as PL, arena as AR, regions as RG
    C, E4, W5 = _setup()
    base = x["base"]
    hw = dict(S.L1C, **C.V3); hw.update(L1DEPTH=int(x["depth"]))
    if x.get("spec"):
        generate(base, x["spec"])
    else:
        (W5.prepare if base in W5.specs() else E4.prepare_base)(base)
    flat = D3.derive(base, f"{base}__flat_{hw['L1NB']}x{hw['L1DEPTH']}_pe2{'nv' if x.get('novector') else ''}", hw=hw, opts={}, out=os.path.join(C.WORK, "flat_pe2"), novector=bool(x.get("novector")))
    fw = WL.load(flat)
    e = C.EXT[x["ext"]]
    pl = AR.make_plan(fw, PE.ARENA)
    w = PL.apply(fw, pl, dict(words_per_cycle=e["width"], on=e.get("on", 0), period=e.get("period", 0), name=x["ext"]), name=x["id"])
    RG.annotate(w, pl)
    need = 1 + max(r["entry"] for r in w["l1_regions"])
    assert need <= 8, f"the plan needs {need} table entries"
    h = dict(D5.MODES["own"][0]); h.update(L1OWNR=8); h.update(CAND); h.update(x.get("hw", {}))
    w["hardware"].update(h); w["sim"]["options"].update(x.get("opt", {})); w["id"] = x["id"]
    path = os.path.join(C.WORK, "workloads_pe2", x["id"] + ".json"); os.makedirs(os.path.dirname(path), exist_ok=True); WL.save(w, path)
    return path, w, flat


def run(what, x):
    import workload as WL
    try:
        path, w, flat = plan(x)
    except Exception as ex:
        return dict(id=x["id"], run="not planned", errors=f"{type(ex).__name__}: {str(ex)[-300:]}")
    hw = w["hardware"]; cp = w.get("capacity_plan", {})
    info = dict(id=x["id"], workload=path, flat=flat, workload_sha256=WL.digest(w)[:16], hardware=hw, tiles=len(w["tiles"]), refills=cp.get("refills"), drains=cp.get("drains"),
                l1_words=cp.get("l1_words"), operand_words=cp.get("operand_words"), result_words=cp.get("result_words"), vector_operations=len(w.get("vector", {}).get("operations", [])))
    if what == "plan":
        return dict(info, run="planned")
    if x.get("sha") and x["sha"] != info["workload_sha256"]:
        return dict(info, run="not run", errors="the workload differs from the manifest's")
    import pe1_4_dse as S, pe_run as P
    try:
        P.build_cpp(P.config_for(hw))
        r = S.run(path, outdir=os.path.join(os.path.dirname(os.path.dirname(path)), "runs_pe2", x["id"]))
    except Exception as ex:
        return dict(info, run="not run", errors=f"{type(ex).__name__}: {str(ex)[-300:]}")
    return dict(info, run="run", passed=bool(r["passed"]), cycles=r["total_cycles"], errors=r["errors"], l0_reference_wrong=r.get("l0_reference_wrong"), l1_reference_wrong=r.get("l1_reference_wrong"),
                proto_violations=r["proto_violations"], cnt=r["_cnt"], bd=r["_bd"], l1s=r["_l1s"])
