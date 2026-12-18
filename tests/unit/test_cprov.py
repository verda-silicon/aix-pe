"""Self-tests ST-1 to ST-9 of the configuration-provenance infrastructure (docs/201 section 3; tools/cprov.py), each on a deliberately broken example.
They elaborate a TOY module with Yosys (no solver, no project design). The E-TW case on the real engine's parameter list (ST-2) is replayed from the recorded
read-back of the counted elaboration passes (results/pe2_cprov/), without elaborating anything."""
import json, os, shutil, sys, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import cprov as CP

TOY = '''`include "toy_inc.vh"
module leaf #(parameter W = 4, parameter D = 2, parameter LW = $clog2(D + 1), parameter TW = 8) (input wire clk, input wire [W-1:0] a, input wire [TW-1:0] tag, output wire [W-1:0] y, output wire [LW-1:0] z);
  reg [TW-1:0] t [0:1]; always @(posedge clk) t[0] <= tag;      // a clocked process and a memory: the JSON backend needs `proc` for these (the defect of counted attempts 1 to 4)
  assign y = a + `K; assign z = 0;
endmodule
module top #(parameter W = 4, parameter D = 2, parameter TW = 8) (input wire clk, input wire [W-1:0] a, input wire [TW-1:0] tag, output wire [W-1:0] y);
  wire [$clog2(D + 1)-1:0] z;
  leaf #(.W(W), .D(D), .TW(TW)) u (.clk(clk), .a(a), .tag(tag), .y(y), .z(z));
endmodule
'''
CAND = "set_by_the_recorded_run:\n  W: 16\n  D: 6\nnot_named_by_the_run_so_at_the_rtl_default:\n  TW: '10'\n"
MAP = "modules:\n  leaf:\n    W: {candidate: W}\n    D: {candidate: D}\n    LW: {derive: 'clog2(D + 1)', cite: toy}\n    TW: {candidate: TW}\n"


@pytest.fixture()
def toy(tmp_path):
    (tmp_path / "spec").mkdir(); (tmp_path / "toy.sv").write_text(TOY); (tmp_path / "toy_inc.vh").write_text("`define K 1\n")
    (tmp_path / "spec" / "cand.yaml").write_text(CAND); (tmp_path / "spec" / "map.yaml").write_text(MAP)
    cand = CP.candidate(str(tmp_path), "spec/cand.yaml", "spec/map.yaml"); decl = CP.declared_parameters(str(tmp_path / "toy.sv"), "leaf")
    def rb(params):
        r, _ = CP.resolved_yosys(["toy.sv"], "top", params, work=str(tmp_path / ("w_" + CP.H(params)[:8])), cwd=str(tmp_path)); assert len(r["leaf"]) == 1; return r["leaf"][0]
    return tmp_path, cand, decl, rb


def test_readback_is_what_was_elaborated_including_derived_values(toy):
    _, cand, decl, rb = toy
    assert cand["values"]["leaf"] == dict(W=16, D=6, LW=3, TW=10) and set(decl) == {"W", "D", "LW", "TW"}
    assert rb(dict(W=16, D=6, TW=10)) == dict(W=16, D=6, LW=3, TW=10)
    assert rb(dict(W=16, D=6)) == dict(W=16, D=6, LW=3, TW=8)                       # TW left at the module default: the read-back shows 8, whatever the plan believed


def test_st1_a_default_claimed_as_candidate_is_refused(toy):
    _, cand, decl, rb = toy; res = rb(dict(W=16, D=6))
    cl = CP.classify("leaf", res, dict(W=("candidate", ""), D=("candidate", ""), TW=("candidate", "")), decl, cand)
    assert cl["TW"]["source"] == "override" and "claimed candidate" in cl["TW"]["note"]     # a claim does not make it candidate
    assert CP.classify("leaf", res, dict(W=("candidate", ""), D=("candidate", "")), decl, cand)["TW"]["source"] == "default"
    with pytest.raises(CP.Refused) as e:
        CP.consistency("leaf", res, dict(W=("candidate", ""), D=("candidate", "")), decl, cand)
    assert "leaf.TW: elaborated 8" in str(e.value) and "candidate 10" in str(e.value) and "UNDECLARED" in str(e.value)
    assert e.value.record["parameters"]["TW"]["status"] == "DIFFERENT UNDECLARED" and e.value.record["label"].startswith("DEFAULT(") or e.value.record["label"].startswith("CUSTOM(")
    assert e.value.record["label"] != "CANDIDATE"


def test_st2_toy_form_of_the_tag_width_error_and_the_candidate_passes(toy):
    _, cand, decl, rb = toy; it = dict(W=("candidate", ""), D=("candidate", ""), TW=("override", "typed into a tool"))
    with pytest.raises(CP.Refused) as e:
        CP.consistency("leaf", rb(dict(W=16, D=6, TW=8)), it, decl, cand)
    assert "TW" in str(e.value) and "8" in str(e.value) and "10" in str(e.value) and "override" in str(e.value)
    ok = CP.consistency("leaf", rb(dict(W=16, D=6, TW=10)), dict(W=("candidate", ""), D=("candidate", ""), TW=("candidate", "")), decl, cand)
    assert ok["label"] == "CANDIDATE" and not ok["refused"] and all(p["status"] == "EQUAL" for p in ok["parameters"].values())


def test_st2_on_the_recorded_read_back_of_the_real_engine():
    p = os.path.join(ROOT, "results", "pe2_cprov", "pass_tw8_4x4k4.json")
    if not os.path.exists(p):
        pytest.skip("the counted elaboration passes have not been made")
    d = json.load(open(p)); cand = CP.candidate(); decl = CP.declared_parameters(os.path.join(ROOT, "rtl/matrix/mx_stream.v"), "mx_stream")
    assert set(d["resolved"]) == set(decl) and d["resolved"]["TW"] == 8 and cand["values"]["mx_stream"]["TW"] == 10
    with pytest.raises(CP.Refused) as e:
        CP.consistency("mx_stream", d["resolved"], {k: tuple(v) for k, v in d["intent"].items()}, decl, cand, d["declared_differences"])
    assert "mx_stream.TW: elaborated 8" in str(e.value) and "candidate 10" in str(e.value) and e.value.record["label"] != "CANDIDATE" and "TW" in e.value.record["label"]
    assert [x for x in e.value.record["refused"] if "UNDECLARED" in x] == [x for x in e.value.record["refused"]] and len(e.value.record["refused"]) == 1     # TW is the ONLY undeclared difference


def test_st3_a_declared_reduction_passes_and_is_labelled_by_rule(toy):
    _, cand, decl, rb = toy
    r = CP.consistency("leaf", rb(dict(W=4, D=2, TW=10)), dict(W=("override", "reduced"), D=("override", "reduced"), TW=("candidate", "")), decl, cand, dict(W="reduced size", D="reduced size", LW="follows D"))
    assert r["label"] == "CANDIDATE-REDUCED(D, LW, W)" and r["parameters"]["TW"]["status"] == "EQUAL" and r["parameters"]["W"]["declared_reason"] == "reduced size"


def test_st4_an_unmapped_parameter_is_refused(toy):
    tmp, _, decl, rb = toy; (tmp / "spec" / "map.yaml").write_text(MAP.replace("    TW: {candidate: TW}\n", "")); cand = CP.candidate(str(tmp), "spec/cand.yaml", "spec/map.yaml")
    with pytest.raises(CP.Refused) as e:
        CP.consistency("leaf", rb(dict(W=16, D=6, TW=10)), {}, decl, cand)
    assert "leaf.TW: UNMAPPED" in str(e.value)
    with pytest.raises(CP.Refused):
        CP.consistency("other", dict(X=1), {}, dict(X="1"), cand)


def test_st5_one_resolved_parameter_changes_the_configuration_hash(toy):
    _, cand, decl, rb = toy; dd = dict(W="r", D="r", LW="r", TW="r"); it = dict(W=("override", ""), D=("override", ""), TW=("override", ""))
    a = CP.consistency("leaf", rb(dict(W=16, D=6, TW=10)), it, decl, cand, dd); b = CP.consistency("leaf", rb(dict(W=16, D=6, TW=9)), it, decl, cand, dd); c = CP.consistency("leaf", rb(dict(W=16, D=6, TW=10)), it, decl, cand, dd)
    assert a["config_hash"] != b["config_hash"] and a["config_hash"] == c["config_hash"] and CP.combine([a, b])[0] != CP.combine([a, c])[0]
    d = CP.consistency("leaf", rb(dict(W=16, D=6, TW=10)), dict(it, TW=("candidate", "")), decl, cand, dd)
    assert d["config_hash"] != a["config_hash"]                                      # the SOURCE of a value is part of the configuration


def test_st6_st7_a_changed_source_or_included_file_changes_the_cache_key(toy):
    tmp, _, _, _ = toy; src = CP.sources_closure(["toy.sv"], root=str(tmp))
    assert [os.path.basename(s) for s in src] == ["toy.sv", "toy_inc.vh"]            # the included file is found from the source, not from a hand-kept list
    k0 = CP.cache_key(src, [CP.__file__], "abc")
    (tmp / "toy_inc.vh").write_text("`define K 2\n"); k1 = CP.cache_key(src, [CP.__file__], "abc")
    (tmp / "toy.sv").write_text(TOY + "\n"); k2 = CP.cache_key(src, [CP.__file__], "abc")
    assert len({k0, k1, k2, CP.cache_key(src, [CP.__file__], "abd")}) == 4
    (tmp / "toy.sv").write_text(TOY.replace("toy_inc.vh", "missing.vh"))
    with pytest.raises(CP.Refused):
        CP.sources_closure(["toy.sv"], root=str(tmp))


def test_st8_a_document_citing_a_label_the_infrastructure_did_not_compute_fails():
    led = [dict(event="planned", name="chk_a", config_hash="0123456789abcdef", config_label="CANDIDATE-REDUCED(R, C)"), dict(event="planned", name="old_b")]
    good = "| `chk_a` | CANDIDATE-REDUCED(R, C) | `0123456789abcdef` | x |\n| `old_b` | PRE-CP | `PRE-CP` | y |\n"
    assert CP.doc_check(good, led) == []
    assert CP.doc_check(good.replace("CANDIDATE-REDUCED(R, C)", "CANDIDATE"), led) and CP.doc_check(good.replace("0123456789abcdef", "0123456789abcdee"), led)
    assert CP.doc_check(good.replace("| PRE-CP | `PRE-CP`", "| CANDIDATE | `0123456789abcdef`"), led) and CP.doc_check("| `nope` | CANDIDATE | `0123456789abcdef` |\n", led) and CP.doc_check("no rows", led)


def test_st9_a_candidate_file_changed_after_preregistration_is_refused(toy):
    tmp, cand, decl, rb = toy; it = dict(W=("candidate", ""), D=("candidate", ""), TW=("candidate", "")); res = rb(dict(W=16, D=6, TW=10))
    assert CP.consistency("leaf", res, it, decl, cand, expect_candidate_sha=cand["candidate_sha256"])["label"] == "CANDIDATE"
    (tmp / "spec" / "cand.yaml").write_text(CAND + "  X: 1\n"); cand2 = CP.candidate(str(tmp), "spec/cand.yaml", "spec/map.yaml")
    with pytest.raises(CP.Refused) as e:
        CP.consistency("leaf", res, it, decl, cand2, expect_candidate_sha=cand["candidate_sha256"])
    assert "differs from the preregistered" in str(e.value)


def test_the_real_parameter_map_covers_every_declared_parameter_and_gives_the_candidate_tag_width():
    cand = CP.candidate()
    for mod, f in (("mx_stream", "rtl/matrix/mx_stream.v"), ("mx_cell", "rtl/matrix/mx_cell.v"), ("win2f32", "rtl/matrix/win2f32.v"), ("mx_feed", "rtl/matrix/mx_feed.v")):
        decl = CP.declared_parameters(os.path.join(ROOT, f), mod); assert decl and set(decl) == set(cand["values"][mod]), mod
    v = cand["values"]["mx_stream"]
    assert (v["TW"], v["R"], v["C"], v["KMAX"], v["RW"], v["CW"], v["KW"], v["NC"], v["NCB"], v["CARB"], v["NBW"], v["AW"], v["NAW"], v["SW"], v["W"], v["S"], v["PART"]) == (10, 64, 64, 128, 7, 7, 8, 2, 1, 1, 2, 128, 1, 1, 48, 24, 1)
    assert CP.declared_parameters(os.path.join(ROOT, "rtl/matrix/mx_stream.v"), "mx_stream")["TW"] == "8"      # the module default that was mistaken for the candidate value
