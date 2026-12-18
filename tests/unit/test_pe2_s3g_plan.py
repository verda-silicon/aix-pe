"""Static checks of the residual-completion runner tools/pe2_s3g.py (docs/243, docs/245): pure Python and the committed plan; nothing is built or run."""
import ast, builtins, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import pe2_s3g as G, pe2_s3f as Fn, pe2_exec as X


def test_exactly_seven_checks_in_three_separate_allocations_with_explicit_dependencies():
    P = G.plan(); assert len(P) == 7 and G.ALLOC == dict(SS=dict(total=1200, per_job=300), FL=dict(total=600, per_job=300), W48=dict(total=120, per_job=120)) and sum(v["total"] for v in G.ALLOC.values()) == 1920
    by = {a: [p["name"] for p in P if p["allocation"] == a] for a in G.ALLOC}; assert [p["allocation"] for p in P] == ["W48", "FL", "FL", "SS", "SS", "SS", "SS"]
    assert by == dict(SS=["ss_base_64x64k128", "ss_ind_64x64k128", "ss_cover_64x64k128", "ss_canary_64x64k128"], FL=["fl2_base_64x64k128", "fl2_ind_64x64k128"], W48=["f6_cell_base_w48"])
    assert {p["name"]: p["needs"] for p in P} == {"f6_cell_base_w48": [], "ss_base_64x64k128": [], "ss_ind_64x64k128": ["ss_base_64x64k128"], "ss_cover_64x64k128": [], "ss_canary_64x64k128": [], "fl2_base_64x64k128": [], "fl2_ind_64x64k128": ["fl2_base_64x64k128"]}
    alloc = {p["name"]: p["allocation"] for p in P}; assert all(alloc[d] == p["allocation"] for p in P for d in p["needs"])                      # no dependency crosses an allocation
    assert all(p["limit"] <= G.ALLOC[p["allocation"]]["per_job"] for p in P) and "fl_ind_64x64k128" not in alloc and not any(p["mode"] in ("execution", "structural") for p in P)
    assert json.load(open(os.path.join(ROOT, "results/pe2_s3g/plan.json")))["checks"] == P and "dependency-aware" in X.POLICY and "pe2_s3g" not in X.CLOSED


def test_the_reformulated_model_is_the_same_properties_with_one_more_cut():
    fl, fl2 = Fn.MODELS["fl"], Fn.MODELS["fl2"]; assert fl2[0] == fl[0] and fl2[2] == fl[2] and fl2[3] == fl[3] == 0 and fl[1] == ["conflict"] and fl2[1] == ["conflict", "chk_ok"]
    e = open(os.path.join(ROOT, "pe2/stage3/rtl/mx_stream_r.v")).read(); uses = [l for l in e.split("\n") if "chk_ok" in l and not l.strip().startswith("//")]
    assert sum("assign launch_ok" in l or "assign launch_bad" in l for l in uses) == 2 and all(("assign launch_" in l) or ("chk_ok[ci] = 1'b" in l) or ("reg  [1:0] chk_ok" in l) for l in uses)      # the comparison result is read only by launch_ok and launch_bad
    assert Fn.MODELS["ss"][1] == ["conflict", "chk_ok"] and set(G.PREPARED) == {"ss", "ss_canary"} and G.W48_STEP["name"] == "f6_cell_ind_w48" and G.W48_STEP["config_label"] == "CANDIDATE"


def test_runner_has_no_retry_goes_through_the_policy_and_every_name_is_defined():
    src = open(G.__file__).read(); assert "X.Batch(STAGE" in src and "retry" not in src.replace("There is no retry entry", "") and "subprocess.run([\"verilator" not in src and "synth -top" not in src
    tree = ast.parse(src); W = list(ast.walk(tree)); used = {n.id for n in W if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    bound = {n.id for n in W if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)} | {n.name for n in W if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | {n.name for n in W if isinstance(n, ast.ExceptHandler) and n.name}
    bound |= {a.arg for n in W if isinstance(n, (ast.FunctionDef, ast.Lambda)) for a in n.args.args + n.args.kwonlyargs + [x for x in (n.args.vararg, n.args.kwarg) if x]}
    bound |= {(a.asname or a.name).split(".")[0] for n in W if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert sorted(x for x in used if x not in bound and not hasattr(builtins, x) and not hasattr(G, x)) == []
    import pe2_s3_formal as F
    for m, attrs in ((Fn, ("build_props", "pre_prior", "s3_ledger", "MODELS", "ENGR", "TOP", "STUBS", "PROPS")), (F, ("b_f6", "PROV", "BUILD", "F3", "SNAPR"))): assert all(hasattr(m, a) for a in attrs)
    assert all(os.path.exists(os.path.join(ROOT, s)) for s in G.SOURCES if not s.startswith("build/")) and "for x in (\"W48\", \"FL\", \"SS\"): run(x)" in src and "if r.returncode: f.append" in src
