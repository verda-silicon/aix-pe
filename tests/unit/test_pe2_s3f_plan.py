"""Static checks of the final-completion runner tools/pe2_s3f.py and its harness (docs/237, docs/239): pure Python, text and the committed plan; nothing is built or run."""
import ast, builtins, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import pe2_s3f as Fn, pe2_exec as X
rd = lambda p: open(os.path.join(ROOT, p)).read()


def test_allocations_and_plan():
    P = Fn.plan(); assert {a: (v["total"], v["per_job"]) for a, v in Fn.ALLOC.items()} == dict(A=(600, 300), B=(1200, 300), C=(1200, 300), D=(600, 300), RP1=(1, 1), RP2=(1, 1), RP3=(1, 1))
    assert sum(Fn.ALLOC[a]["total"] for a in "ABCD") == 3600
    for a in Fn.ALLOC:
        L = [p["limit"] for p in P if p["allocation"] == a]; assert max(L) <= Fn.ALLOC[a]["per_job"] and sum(L) <= Fn.ALLOC[a]["total"]
    rp = [p for p in P if p["allocation"].startswith("RP")]; assert len(rp) == 3 and sorted(p["model"] for p in rp) == ["rp:sim_ref", "rp:sim_tied", "rp:synth"]                      # exactly three executions
    assert all(p["mode"] == "structural" and p["limit"] == 0 for p in P if p["allocation"] == "C")                                                              # allocation C plans no solver
    assert [p["name"] for p in P if p["allocation"] == "A"] == ["f5_base_64x64k128", "f5_base_16x16k128", "f4_base_16x16k128", "f3_base_16x16k128"] and all(p["mode"] == "bmc" for p in P if p["allocation"] == "A")
    names = {p["name"] for p in P}; assert all(set(p.get("needs", [])) <= names for p in P) and not any("mono" in n or n in ("f4_ind_64x64k128", "f3_ind_64x64k128") for n in names)
    assert json.load(open(os.path.join(ROOT, "results/pe2_s3f/plan.json")))["checks"] == P


def test_runner_goes_through_the_policy_and_every_name_is_defined():
    src = rd("tools/pe2_s3f.py"); assert "X.Batch(STAGE" in src and "retry" not in src.replace("There is no retry entry", "")
    tree = ast.parse(src); W = list(ast.walk(tree)); used = {n.id for n in W if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    bound = {n.id for n in W if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)} | {n.name for n in W if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | {n.name for n in W if isinstance(n, ast.ExceptHandler) and n.name}
    bound |= {a.arg for n in W if isinstance(n, (ast.FunctionDef, ast.Lambda)) for a in n.args.args + n.args.kwonlyargs + [x for x in (n.args.vararg, n.args.kwarg) if x]}
    bound |= {(a.asname or a.name).split(".")[0] for n in W if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert sorted(x for x in used if x not in bound and not hasattr(builtins, x) and not hasattr(Fn, x)) == []
    for mod, attrs in (("pe2_s3c", ("CUT1", "CUT2", "FC", "pre_tools")), ("pe2_cc", ("js10", "brief", "CTRL")), ("pe2_fc_struct", ("closure", "same", "Net", "bit_uniform")), ("pe2_s3_formal", ("b_props", "records", "params", "PROV", "SIZES", "ENGR", "STUBS", "SNAPR", "F3", "BUILD")),
                       ("pe2_s3", ("legacy_run", "s1_suite", "CMP", "ENGR", "MON", "BUILD", "RES", "STAGE")), ("pe2_s3_directed", ("run",)), ("vinfra", ("smtbmc", "manifest", "elaborate", "audit", "snapshot", "Ledger"))):
        m = __import__(mod); assert all(hasattr(m, a) for a in attrs), mod
    assert {"pe2_s3", "pe2_s3c", "pe2_s3f"} <= set(X.CLOSED)                                                    # closed since docs/243: its unused budgets have expired


def test_expected_property_counts_follow_from_the_property_text():
    t = rd("formal/pe2_s3f/engr_props_f.vh"); sec = lambda a: t[t.index("`ifdef " + a + "\n", t.index("genvar s3p")):t.index("`ifdef " + {"S3F_SS": "S3F_FL", "S3F_FL": "S3F_AB"}[a] + "\n", t.index("genvar s3p")) if a != "S3F_AB" else len(t)]
    cnt = lambda s, w: len(re.findall(r"(?<![`\w])" + w + r" \(", s)); nlife = len(re.findall(r"`S3C_K \(", rd("formal/pe2_s3c/life_list.vh"))); assert nlife == 14
    ss, fl, ab = sec("S3F_SS"), sec("S3F_FL"), sec("S3F_AB")
    assert cnt(ss, "assert") == 8 and "localparam [1:0] sA = 2*s3p, sB = 2*s3p + 1;" in t and cnt(ss, "cover") == 2 and Fn.MODELS["ss"][2] == dict(asserts=2 * 7, assumes=3 + 2 + 2 * nlife, covers=2) and Fn.MODELS["ss_canary"][2]["asserts"] == 15 and Fn.MODELS["ss"][3] == 28
    assert cnt(fl, "assert") == 11 and Fn.MODELS["fl"][2] == dict(asserts=2 * 9 + 1, assumes=5, covers=2) and Fn.MODELS["fl_canary"][2]["asserts"] == 20       # nine per partition, fl_hsh for partition 1 only
    assert cnt(ab, "assert") == 8 and Fn.MODELS["ab"][2] == dict(asserts=2 * 7, assumes=5, covers=2) and Fn.MODELS["ab_canary"][2]["asserts"] == 15
    assert Fn.MODELS["fl"][1] == ["conflict"] and Fn.MODELS["ss"][1] == ["conflict", "chk_ok"] == Fn.MODELS["ab"][1]
    for w in ("assign cst", "assign sea", "<= ", "sea[", ): pass
    assert not re.search(r"^\s*(cst|wra|wrb|rra|rrb|sea|seb|pv|sv|sq|su|hv|dr)\b[^\n=(]*<=", t, re.M) and not re.search(r"\$past\([a-z_]+\[", t.replace("$past(sv[", "").replace("$past(su[", "").replace("$past(launch_bad[", "").replace("$past(abort[", "").replace("$past(wsl[", "").replace("$past(hv[", "").replace("$past(hac[", "").replace("$past(hbc[", "").replace("$past(hu[", ""))                                 # no engine register is assigned in the harness
    assert [l for l in t.split("\n") if re.match(r"\s*assign ", l)] == ["      assign s3f_eb[s3g*11 +: 11] = g_conv[s3g].ebase;"]


def test_no_functional_rtl_and_engine_text_used_by_the_properties():
    e = rd("pe2/stage3/rtl/mx_stream_r.v")
    for s in ("wire signed [10:0] ebase = $signed({3'b0, ea_sel}) + $signed({3'b0, eb_sel}) - 11'sd268 - S;", "sea[{p2[0], wsl[p2]}*R + r2] <= !pu[p2] ? ea_max[pac[p2]*R + r2] : (p2 == 0) ? rra[r2] : (r2 >= H) ? rra[R + r2 - H] : 8'd1;",
              "seb[{p2[0], wsl[p2]}*C + c2] <= pu[p2] ? rrb[p2*C + c2] :", "if (launch_bad[p]) pv[p] <= 1'b0;", "if (abort[fp] || mode_flush || launch_bad[fp] || end_ref[fp]) begin", "for (r = 0; r < R; r = r + 1) if (prow == r) begin a_sel = acc_w[r][gj]; f_sel = flg_w[r][gj]; ea_sel = sea[slot_g*R + r]; end",
              "if (sq[qs]) abt_done[p] <= 1'b1; else done[p] <= 1'b1;"): assert s in e, s
