"""Self-tests ST-1 to ST-9 of the configuration-provenance infrastructure (docs/201 section 3; tools/cprov.py), each on a deliberately broken example.
They elaborate a TOY module with Yosys (no solver, no project design). The E-TW case on the real engine's parameter list (ST-2) is replayed from the recorded
read-back of the counted elaboration passes (results/pe2_cprov/), without elaborating anything."""
import json, os, re, shutil, sys, pytest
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
    p = os.path.join(ROOT, "results", "pe2_cprov", "pass_r2_tw8_4x4k4.json")           # the negative control of the second authorization (docs/210 item 2); the first one (pass 1 of docs/208) failed and left no read-back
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


# ---------------------------------------------------------------- rehearsal before the four passes of docs/210 item 2: a toy with the FEATURES of the engine models
ENG_TOY = '''module cellm #(parameter W = 48, parameter S = 24) (input wire clk, input wire rst_n, input wire [3:0] a, output wire [W-1:0] acc);
  reg [W-1:0] r; always @(posedge clk or negedge rst_n) if (!rst_n) r <= 0; else r <= r + a;
  assign acc = r;
endmodule
module eng #(parameter R = 2, parameter C = 2, parameter KMAX = 4, parameter W = 48, parameter S = 24, parameter RW = 2, parameter PART = 1, parameter TW = 8,
             parameter AW = KMAX, parameter NBW = 1, parameter SW = 1, parameter CARB = 0) (
  input wire clk, input wire rst_n, input wire start, input wire [TW-1:0] tag0, input wire [2*NBW-1:0] wb_valid, output reg [TW-1:0] out_tag, output wire [R*C*W-1:0] o);
  reg [TW-1:0] stag [0:3]; reg [1:0] wp; reg [15:0] mem [0:KMAX-1];
  integer i;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin wp <= 0; out_tag <= 0; end else begin if (start) begin stag[wp] <= tag0; wp <= wp + 2'd1; end out_tag <= stag[wp - 2'd1]; end
  always @(posedge clk) if (wb_valid[0]) mem[wp] <= {tag0, tag0};
  genvar gi, gj;
  generate
    for (gi = 0; gi < R; gi = gi + 1) begin : g_row
      for (gj = 0; gj < C; gj = gj + 1) begin : g_col
        cellm #(.W(W), .S(S)) u_cell (.clk(clk), .rst_n(rst_n), .a(mem[gj][3:0] ^ {3'b000, CARB[0]}), .acc(o[(gi*C+gj)*W +: W]));
      end
    end
  endgenerate
`include "eng_inst.vh"
endmodule
module htop #(parameter R = 2, parameter C = 2, parameter KMAX = 4, parameter RW = 2, parameter TW = 8, parameter W = 48, parameter NBW = 2, parameter CARB = 1) (
  input wire clk, input wire rst_n, input wire start, input wire [TW-1:0] tag0);
  wire [TW-1:0] ot; wire [R*C*W-1:0] o;
  eng #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .PART(1), .TW(TW), .W(W), .NBW(NBW), .CARB(CARB)) dut (.clk(clk), .rst_n(rst_n), .start(start), .tag0(tag0), .wb_valid({(2*NBW){1'b0}}), .out_tag(ot), .o(o));
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin a_reset: assume (rst_n == !init); end
endmodule
module h2 #(parameter R = 2, parameter C = 2, parameter KMAX = 4, parameter RW = 2, parameter TW = 4) (input wire clk, input wire rst_n, input wire start, input wire [TW-1:0] tag0);
  wire [TW-1:0] ot; wire [R*C*48-1:0] o;                 // as the original harness: it names sizes and TW only; the other engine parameters are set on the engine module itself
  eng #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .PART(1), .TW(TW)) dut (.clk(clk), .rst_n(rst_n), .start(start), .tag0(tag0), .wb_valid(2'b00), .out_tag(ot), .o(o));
endmodule
module two (input wire clk, input wire rst_n, input wire start, input wire [9:0] tag0);
  wire [9:0] a, b; wire [4*48-1:0] oa; wire [4*56-1:0] ob;
  eng #(.TW(10), .W(48)) u48 (.clk(clk), .rst_n(rst_n), .start(start), .tag0(tag0), .wb_valid(2'b00), .out_tag(a), .o(oa));
  eng #(.TW(10), .W(56)) u56 (.clk(clk), .rst_n(rst_n), .start(start), .tag0(tag0), .wb_valid(2'b00), .out_tag(b), .o(ob));
endmodule
'''
ENG_INST = '''`ifdef PD_JL
  always @(posedge clk) if (rst_n) begin
    jl_w: assert (wp <= 2'd3);
    c_w: cover (wp == 2'd2);
  end
`endif
`ifdef PD_S1
  reg [TW-1:0] pd_qt [0:7]; reg [2:0] pd_w; reg pd_live = 1'b0;
  always @(posedge clk or negedge rst_n) if (!rst_n) pd_w <= 0; else if (start) begin pd_qt[pd_w] <= tag0; pd_w <= pd_w + 3'd1; end
  always @(posedge clk) pd_live <= rst_n;
  always @(posedge clk) if (rst_n) begin
    g_tag0: assert (!pd_live || out_tag == $past(stag[wp - 2'd1]));
    c_one: cover (pd_w == 3'd2);
  end
`endif
'''
ENGP = ("R", "C", "KMAX", "W", "S", "RW", "PART", "TW", "AW", "NBW", "SW", "CARB")


@pytest.fixture()
def etoy(tmp_path):
    (tmp_path / "eng.sv").write_text(ENG_TOY); (tmp_path / "eng_inst.vh").write_text(ENG_INST)
    def rb(top, params, pre=(), defines=("PD_S1",)):
        r, s = CP.resolved_yosys(["eng.sv"], top, params, defines, pre, work=str(tmp_path / ("w_" + CP.H([top, params, list(pre)])[:8])), cwd=str(tmp_path)); return r, s
    return tmp_path, rb


def test_rehearsal_the_proc_read_back_keeps_the_elaborated_parameters_of_a_model_with_the_engines_features(etoy):
    """clocked processes with asynchronous reset, memories, nested generate blocks, an included instrumentation file with labelled assertions, a cover and $past, a parameterized submodule,
    a harness that passes some parameters and leaves others at the module default (among them a default that is an EXPRESSION of another parameter)"""
    _, rb = etoy; r, script = rb("htop", dict(R=4, C=4, KMAX=4, RW=3, TW=10, NBW=2, CARB=1))
    assert "\nproc\nwrite_json" in script and "flatten" not in script
    assert set(r) == {"htop", "eng", "cellm"} and len(r["eng"]) == 1 and set(r["eng"][0]) == set(ENGP)             # every declared parameter is read back, none more
    assert r["eng"][0] == dict(R=4, C=4, KMAX=4, W=48, S=24, RW=3, PART=1, TW=10, AW=4, NBW=2, SW=1, CARB=1)      # AW: the default expression `KMAX`, resolved by the elaborator to 4
    assert r["cellm"] == [dict(W=48, S=24)]
    assert rb("htop", dict(R=4, C=4, KMAX=4, RW=3, NBW=2, CARB=1))[0]["eng"][0]["TW"] == 8                        # the harness default, not the candidate's: seen in the read-back
    assert rb("htop", dict(R=4, C=4, KMAX=8, RW=3, TW=10, W=56))[0]["eng"][0] == dict(R=4, C=4, KMAX=8, W=56, S=24, RW=3, PART=1, TW=10, AW=8, NBW=2, SW=1, CARB=1)
    assert rb("htop", dict(TW=10, W=56))[0]["cellm"] == [dict(W=56, S=24)]                                       # the submodule's parameter follows the instance


def test_rehearsal_the_three_parameter_recipes_of_the_recorded_checks(etoy):
    _, rb = etoy
    r, _ = rb("eng", dict(R=4, C=4, KMAX=4, RW=3, TW=10, NBW=2, CARB=1, W=56, PART=1))                            # recipe of xc2_*: the engine itself is the top and is given its parameters by chparam
    assert len(r["eng"]) == 1 and r["eng"][0] == dict(R=4, C=4, KMAX=4, W=56, S=24, RW=3, PART=1, TW=10, AW=4, NBW=2, SW=1, CARB=1)
    r, s = rb("h2", dict(R=4, C=4, KMAX=4, RW=3, TW=10), pre=["chparam -set NBW 2 -set CARB 1 eng"])              # recipe of the correspondence models: defaults of the engine module changed, then the harness's own parameters
    assert s.index("chparam -set NBW 2 -set CARB 1 eng") < s.index("chparam -set R 4") and len(r["eng"]) == 1
    assert r["eng"][0] == dict(R=4, C=4, KMAX=4, W=48, S=24, RW=3, PART=1, TW=10, AW=4, NBW=2, SW=1, CARB=1)
    assert rb("h2", dict(R=4, C=4, KMAX=4, RW=3, TW=10))[0]["eng"][0]["CARB"] == 0                                # without that line the engine default shows
    r, _ = rb("two", None)                                                                                        # two variants in one model: BOTH are reported, neither is hidden
    assert len(r["eng"]) == 2 and sorted(v["W"] for v in r["eng"]) == [48, 56] and sorted(v["W"] for v in r["cellm"]) == [48, 56]


def test_rehearsal_labels_come_from_the_read_back_not_from_what_the_plan_passed(etoy, tmp_path):
    tmp, rb = etoy; (tmp / "spec").mkdir()
    (tmp / "spec" / "cand.yaml").write_text("set_by_the_recorded_run:\n  R: 8\n  C: 8\n  KMAX: 8\n  NBW: 2\n  CARB: 1\nnot_named_by_the_run_so_at_the_rtl_default:\n  TW: '10'\n")
    (tmp / "spec" / "map.yaml").write_text("version: t\nscope: toy\nmodules:\n  eng:\n" + "".join(f"    {p}: {r}\n" for p, r in dict(R="{candidate: R}", C="{candidate: C}", KMAX="{candidate: KMAX}", W="{fixed: 48}", S="{fixed: 24}",
        RW="{derive: 'clog2(R) + 1'}", PART="{fixed: 1}", TW="{candidate: TW}", AW="{derive: 'KMAX'}", NBW="{candidate: NBW}", SW="{fixed: 1}", CARB="{candidate: CARB}").items()))
    cand = CP.candidate(str(tmp), "spec/cand.yaml", "spec/map.yaml"); decl = CP.declared_parameters(str(tmp / "eng.sv"), "eng"); assert set(decl) == set(ENGP) and cand["map_version"] == "t"
    claim = {p: ("candidate", "the plan says so") for p in ("R", "C", "KMAX", "RW", "TW", "NBW", "CARB")}
    good = CP.consistency("eng", rb("htop", dict(R=8, C=8, KMAX=8, RW=4, TW=10, NBW=2, CARB=1))[0]["eng"][0], claim, decl, cand); assert good["label"] == "CANDIDATE" and good["tool_version"] == CP.VERSION
    for wrong, name in ((dict(R=8, C=8, KMAX=8, RW=4, TW=8, NBW=2, CARB=1), "TW"), (dict(R=8, C=8, KMAX=8, RW=4, TW=10, NBW=1, CARB=1), "NBW"), (dict(R=8, C=8, KMAX=8, RW=4, TW=10, NBW=2, CARB=0), "CARB")):
        with pytest.raises(CP.Refused) as e:                                                                     # the SAME claim, a different elaboration: refused, and the label names the parameter
            CP.consistency("eng", rb("htop", wrong)[0]["eng"][0], claim, decl, cand)
        assert e.value.record["label"] == f"CUSTOM({name})" and e.value.record["config_hash"] != good["config_hash"] and len(e.value.record["refused"]) == 1
    red = CP.consistency("eng", rb("htop", dict(R=4, C=4, KMAX=4, RW=3, TW=10, NBW=2, CARB=1))[0]["eng"][0], claim, decl, cand, {p: "declared reduced size" for p in ("R", "C", "KMAX", "RW", "AW")})
    assert red["label"] == "CANDIDATE-REDUCED(AW, C, KMAX, R, RW)" and red["parameters"]["R"]["source"] == "override"      # claimed candidate, elaborated 4: the claim is not believed


def test_rehearsal_fail_fast_and_cumulative_limit(tmp_path, monkeypatch):
    a1 = tmp_path / "a1.jsonl"; a2 = tmp_path / "a2.jsonl"; monkeypatch.setattr(CP, "ATTEMPTS_1", str(a1)); monkeypatch.setattr(CP, "ATTEMPTS", str(a2))
    a1.write_text("".join(json.dumps(dict(kind="project-elaboration-yosys", what=f"p{i}", ok=i > 3, number=i + 1)) + "\n" for i in range(6)))
    assert CP.passes_used() == 6 and CP.stopped() is None                                                        # failures of the FIRST authorization do not block the second; they count
    assert CP.record_pass("yosys", "r1", lambda: 7) == 7 and CP.passes_used() == 7
    def boom(): raise RuntimeError("tool failed")
    with pytest.raises(RuntimeError):
        CP.record_pass("yosys", "r2", boom)
    assert CP.passes_used() == 8 and "r2" in CP.stopped()
    ran = []
    with pytest.raises(CP.Refused) as e:                                                                         # after one failure NOTHING further is elaborated
        CP.record_pass("yosys", "r3", lambda: ran.append(1))
    assert not ran and "stopped" in str(e.value) and CP.passes_used() == 8
    a2.write_text(""); assert CP.record_pass("yosys", "s1", lambda: 1) == 1
    CP.mark_unexpected("s1", "outcome not the declared expectation")
    with pytest.raises(CP.Refused):
        CP.record_pass("yosys", "s2", lambda: ran.append(1))
    assert not ran
    a2.write_text("".join(json.dumps(dict(kind="project-elaboration-yosys", what=f"q{i}", ok=True, number=i + 7)) + "\n" for i in range(4)))
    with pytest.raises(CP.Refused) as e:
        CP.record_pass("yosys", "eleventh", lambda: ran.append(1))
    assert not ran and "limit 10" in str(e.value)


def test_versioned_scope_of_tool_and_map_and_the_first_six_attempts_are_frozen():
    cand = CP.candidate(); assert CP.VERSION == "cprov-1.3" and cand["map_version"] == "pmap-1.1" and "after commit eec92aa" in cand["map_scope"] and "PRE-CP" in CP.SCOPE
    import subprocess
    old = subprocess.run(["git", "show", "eec92aa:tools/cprov_parameter_map.yaml"], cwd=ROOT, capture_output=True, text=True).stdout; now = open(os.path.join(ROOT, "tools/cprov_parameter_map.yaml")).read()
    import yaml
    assert yaml.safe_load(old)["modules"] == yaml.safe_load(now)["modules"]                                      # no parameter entry changed with the version
    assert subprocess.run(["git", "diff", "--stat", "eec92aa", "--", "results/pe2_cprov/attempts.jsonl", "results/pe2_cprov/dryrun.json", "results/pe2_cprov/pass_sim_8x8k16.json", "results/pe2_cprov/pass_sim_64x64k128.json"], cwd=ROOT, capture_output=True, text=True).stdout.strip() == ""


# ---------------------------------------------------------------- rehearsal of the campaign runner tools/pe2_cc.py on the toy (no project design, no solver)
import pe2_cc as CC


def _toy_cand(tmp):
    (tmp / "spec").mkdir(exist_ok=True)
    (tmp / "spec" / "cand.yaml").write_text("set_by_the_recorded_run:\n  R: 8\n  C: 8\n  KMAX: 8\n  NBW: 2\n  CARB: 1\nnot_named_by_the_run_so_at_the_rtl_default:\n  TW: '10'\n")
    (tmp / "spec" / "map.yaml").write_text("version: t\nscope: toy\nmodules:\n  eng:\n" + "".join(f"    {p}: {r}\n" for p, r in dict(R="{candidate: R}", C="{candidate: C}", KMAX="{candidate: KMAX}", W="{fixed: 48}", S="{fixed: 24}",
        RW="{derive: 'clog2(R) + 1'}", PART="{fixed: 1}", TW="{candidate: TW}", AW="{derive: 'KMAX'}", NBW="{candidate: NBW}", SW="{fixed: 1}", CARB="{candidate: CARB}").items()) + "  cellm:\n    W: {fixed: 48}\n    S: {fixed: 24}\n")
    return CP.candidate(str(tmp), "spec/cand.yaml", "spec/map.yaml")


def test_rehearsal_campaign_models_are_read_back_from_their_own_elaboration_and_checked_before_use(etoy, monkeypatch):
    tmp, _ = etoy; cand = _toy_cand(tmp); monkeypatch.setattr(CC, "HARNESS", {"htop", "h2"}); design = {"eng": str(tmp / "eng.sv"), "cellm": str(tmp / "eng.sv")}; monkeypatch.chdir(tmp)
    monkeypatch.setattr(CC.FR, "ROOT", str(tmp))                                                                 # the Yosys of the recipe runs in the toy directory (relative `include)
    it = {p: ("candidate", "map") for p in ("R", "C", "KMAX", "RW", "TW", "NBW", "CARB", "W")}; it["PART"] = ("harness", "fixed")
    for front in (None, "prep -top htop"):                                                                       # both elaboration fronts the recorded recipes use
        mod, rb = CC.js10(str(tmp / "w1"), "a" + str(bool(front)), ["eng.sv"], "htop", dict(R=8, C=8, KMAX=8, RW=4, TW=10, NBW=2, CARB=1, W=48), defs="-DPD_S1", front=front)
        assert set(rb) == {"htop", "eng", "cellm"} and rb["eng"] == [dict(R=8, C=8, KMAX=8, W=48, S=24, RW=4, PART=1, TW=10, AW=8, NBW=2, SW=1, CARB=1)] and "cells" in mod and not os.path.exists(str(tmp / "w1" / "aTrue.rb.json"))
        recs = CC.records(rb, it, {}, design, cand, cand["candidate_sha256"]); assert [r["label"] for r in recs] == ["CANDIDATE", "CANDIDATE"] and CP.combine(recs)[1] == "CANDIDATE"
    _, rb56 = CC.js10(str(tmp / "w1"), "b56", ["eng.sv"], "htop", dict(R=8, C=8, KMAX=8, RW=4, TW=10, NBW=2, CARB=1, W=56))
    with pytest.raises(CP.Refused):                                                                              # W = 56 undeclared: refused, on the engine and it would be on the cell
        CC.records(rb56, it, {}, design, cand, cand["candidate_sha256"])
    r56 = CC.records(rb56, dict(it, W=("override", CC.W56)), dict(W=CC.W56), design, cand, cand["candidate_sha256"]); assert [r["label"] for r in r56] == ["CANDIDATE-REDUCED(W)", "CANDIDATE-REDUCED(W)"]
    assert CC.brief_cfg(r56)[1]["values"] == dict(W=56, S=24) and CC.brief_cfg(r56)[0]["not_equal"] == {"W": "DIFFERENT BY DECLARATION"}
    _, rb8 = CC.js10(str(tmp / "w1"), "c8", ["eng.sv"], "htop", dict(R=8, C=8, KMAX=8, RW=4, TW=8, NBW=2, CARB=1, W=48))
    with pytest.raises(CP.Refused) as e:
        CC.records(rb8, it, {}, design, cand, cand["candidate_sha256"])
    assert "eng.TW: elaborated 8" in str(e.value)
    with pytest.raises(CP.Refused):                                                                              # a changed candidate file after preregistration
        CC.records(rb, it, {}, design, cand, "0" * 64)
    _, rbe = CC.js10(str(tmp / "w1"), "top_is_engine", ["eng.sv"], "eng", dict(R=8, C=8, KMAX=8, RW=4, TW=10, NBW=2, CARB=1, W=48, PART=1), pre="opt_clean")
    assert CC.records(rbe, it, {}, design, cand, cand["candidate_sha256"])[0]["label"] == "CANDIDATE"             # recipe of xc2: the engine is the top
    _, rbh = CC.js10(str(tmp / "w1"), "h2", ["eng.sv"], "h2", dict(R=8, C=8, KMAX=8, RW=4, TW=10), front="prep -top h2", pre_lines=["chparam -set NBW 2 -set CARB 1 eng"])
    assert CC.records(rbh, it, {}, design, cand, cand["candidate_sha256"])[0]["label"] == "CANDIDATE"             # recipe of the correspondence models


def test_rehearsal_tag_width_independence_check_and_its_detector(etoy, monkeypatch):
    tmp, _ = etoy; monkeypatch.setattr(CC.FR, "ROOT", str(tmp)); P = dict(R=2, C=2, KMAX=4, RW=2, NBW=2, CARB=1)
    m = {(d, tw): CC.js10(str(tmp / "w2"), f"{d}_{tw}", ["eng.sv"], "htop", dict(P, TW=tw), defs="-D" + d, front="prep -top htop")[0] for d in ("PD_JL", "PD_S1") for tw in (10, 8)}
    jl = CC.twi_compare(m[("PD_JL", 10)], m[("PD_JL", 8)])
    assert jl["identical"] and jl["properties"] == [3, 3] and jl["tag_path_in_the_cone_new"] == [] and jl["signature_new"] == jl["signature_old"]      # a property that reads no tag: the same cone at both widths
    s1 = CC.twi_compare(m[("PD_S1", 10)], m[("PD_S1", 8)])
    assert not s1["identical"] and s1["tag_path_in_the_cone_new"] and any("stag" in x or "tag0" in x for x in s1["tag_path_in_the_cone_new"])           # a property that reads the tag: found, and the cones differ
    assert CC.twi_compare(m[("PD_JL", 10)], m[("PD_S1", 10)])["identical"] is False


def test_rehearsal_solver_model_with_read_back_is_built_by_the_existing_elaboration_function(etoy):
    tmp, _ = etoy; rb = str(tmp / "w3" / "rb.json")
    import subprocess                                                                                             # V.elaborate runs Yosys in the repository root: the toy's `include is relative, so the same script is run from the toy directory
    ys = f"read_verilog -formal -sv -DPD_S1 eng.sv\nchparam -set TW 10 htop\nprep -top htop\nwrite_json {rb}\nflatten\nopt_clean -purge\nasync2sync\nchformal -lower\ndffunmap\nwrite_smt2 -wires {tmp / 'w3' / 'model.smt2'}\n"
    os.makedirs(tmp / "w3"); r = subprocess.run(["yosys", "-q", "-p", ys.replace("\n", "; ")], cwd=str(tmp), capture_output=True, text=True); assert r.returncode == 0, r.stderr[-400:]
    assert CP.parse_yosys_json(rb)["eng"][0]["TW"] == 10 and os.path.getsize(tmp / "w3" / "model.smt2") > 1000    # `prep`, the read-back, then the usual lowering: the model is still written


def test_rehearsal_campaign_flow_stop_rule_single_execution_and_ledger_provenance(tmp_path, monkeypatch):
    monkeypatch.setattr(CC, "RES", str(tmp_path / "res")); monkeypatch.setattr(CC, "BUILD", str(tmp_path / "build")); calls = []
    rec = lambda lab, h: dict(module="m", label=lab, config_hash=h, parameters={"TW": dict(value=10, status="EQUAL")})
    def ok(p, work): calls.append(p["name"]); return [rec("CANDIDATE", "aaaaaaaaaaaaaaaa")], {}, (lambda: ("ESTABLISHED", dict(x=1)))
    def refused(p, work): calls.append(p["name"]); raise CP.Refused("m.TW: elaborated 8, candidate 10", dict(label="CUSTOM(TW)", config_hash="bbbbbbbbbbbbbbbb"))
    def weak(p, work): calls.append(p["name"]); return [rec("CANDIDATE", "aaaaaaaaaaaaaaaa")], {}, (lambda: ("NOT ESTABLISHED", dict(x=0)))
    P = {n: dict(name=n, kind=k, size="4x4k4", mode="structural", depth=0, timeout=0) for n, k in (("a", "ok"), ("b", "weak"), ("c", "ok"), ("d", "refused"), ("e", "ok"))}
    src = lambda p: [os.path.join(ROOT, "tools", "pe2_cc.py")]
    CC.run(["a", "b", "c"], P, dict(ok=ok, weak=weak, refused=refused), src); assert calls == ["a", "b", "c"]     # a substantive unfavourable outcome does not stop independent checks
    CC.run(["a", "b"], P, dict(ok=ok, weak=weak, refused=refused), src); assert calls == ["a", "b", "c"]          # a name is never started twice
    CC.run(["d", "e"], P, dict(ok=ok, weak=weak, refused=refused), src); assert calls == ["a", "b", "c", "d"]     # a refused configuration stops the campaign: `e` is never started
    L = [json.loads(l) for l in open(tmp_path / "res" / "ledger.jsonl")]; pl = {e["name"]: e for e in L if e["event"] == "planned"}; rs = {e["name"]: e for e in L if e["event"] == "result"}
    assert pl["a"]["config_label"] == "CANDIDATE" and pl["a"]["config_hash"] == "aaaaaaaaaaaaaaaa" and pl["a"]["tool_version"] == CP.VERSION and pl["d"]["config_label"] == "REFUSED: CUSTOM(TW)"
    assert [rs[n]["outcome"] for n in "abcd"] == ["ESTABLISHED", "NOT ESTABLISHED", "ESTABLISHED", "REFUSED: CONFIGURATION"] and "e" not in pl and CC.stop_reason(CC.V.Ledger("x", {}, str(tmp_path / "res" / "ledger.jsonl"))) == "d: REFUSED: CONFIGURATION"
    assert CP.doc_check("| `a` | CANDIDATE | `aaaaaaaaaaaaaaaa` | ESTABLISHED |\n", L) == [] and CP.doc_check("| `a` | CANDIDATE | `aaaaaaaaaaaaaaab` | ESTABLISHED |\n", L)
    assert [json.loads(l)["name"] for l in open(tmp_path / "res" / "attempts.jsonl")] == ["a", "b", "c", "d"]


def test_campaign_plan_is_within_the_limits_takes_no_typed_engine_value_and_reuses_no_name():
    P = CC.plan(); st = [p for p in P.values() if p["mode"] == "structural"]; so = [p for p in P.values() if p["mode"] != "structural"]
    assert len(st) == 13 and len(so) == 8 and sum(p["timeout"] for p in so) <= 7200 and max(p["timeout"] for p in so) <= 900 and sorted(CC.ORDER) == sorted(P)
    cv = CP.candidate()["values"]["mx_stream"]; q, it, dd = CC.engine_params("64x64k128")
    assert all(q[k] == cv[k] for k in q) and dd == {} and (q["TW"], q["CARB"], q["NBW"], q["NC"], q["NCB"]) == (10, 1, 2, 2, 1)
    src = open(os.path.join(ROOT, "tools", "pe2_cc.py")).read(); assert not re.search(r"\b(TW|CARB|NBW|NCB)\s*=\s*\d", src.replace("tw=8", "").replace("TW = 8", "").replace("TW = 10", "").replace("NC = 2", ""))      # no engine parameter value typed (the declared comparison side TW 8 is passed as tw=8)
    old = set()
    for s in ("pe2_s1", "pe2_s2", "pe2_s21", "pe2_pd", "pe2_fc", "pe2_fr"):
        f = os.path.join(ROOT, "results", s, "ledger.jsonl")
        if os.path.exists(f):
            old |= {json.loads(l).get("name") for l in open(f)}
    assert not (set(P) & old)


def test_stage3_map_records_cc1_explicitly_and_changes_no_value_of_the_frozen_map():
    import yaml, subprocess
    old = yaml.safe_load(open(os.path.join(ROOT, "tools/cprov_parameter_map.yaml"))); new = yaml.safe_load(open(os.path.join(ROOT, CP.MAP_FILE_S3)))
    assert subprocess.run(["git", "diff", "--stat", "85e63ed", "--", "tools/cprov_parameter_map.yaml"], cwd=ROOT, capture_output=True, text=True).stdout.strip() == ""      # pmap-1.1 is byte-identical to the campaign's
    assert old["version"] == "pmap-1.1" and new["version"] == "pmap-1.2" and set(new["modules"]) == set(old["modules"]) | {"mx_stream_r"}
    for mod, ps in old["modules"].items():
        for p, rule in ps.items():
            assert {k: v for k, v in new["modules"][mod][p].items() if k in ("candidate", "derive", "fixed")} == {k: v for k, v in rule.items() if k in ("candidate", "derive", "fixed")}, (mod, p)
            assert ("overrides_candidate_key" in new["modules"][mod][p]) == (p in ("RW", "CW", "KW")), (mod, p)
    assert {p: {k: v for k, v in r.items() if k in ("candidate", "derive", "fixed")} for p, r in new["modules"]["mx_stream_r"].items()} == {p: {k: v for k, v in r.items() if k in ("candidate", "derive", "fixed")} for p, r in new["modules"]["mx_stream"].items()}
    c0 = CP.candidate(); c3 = CP.candidate(map_file=CP.MAP_FILE_S3)
    assert c0["overrides"] == {} and c3["values"]["mx_stream"] == c0["values"]["mx_stream"] == c3["values"]["mx_stream_r"] and (c3["values"]["mx_stream_r"]["RW"], c3["values"]["mx_stream_r"]["CW"], c3["values"]["mx_stream_r"]["KW"]) == (7, 7, 8)
    assert c3["overrides"]["mx_stream"]["RW"] == dict(candidate_key="RW", literal=4, used=7) and c3["overrides"]["mx_stream"]["KW"] == dict(candidate_key="KW", literal=5, used=8) and "CC-1" in c3["how"]["mx_stream_r"]["CW"] and "OVERRIDES" in c3["how"]["mx_stream"]["RW"]
    decl = {p: "x" for p in c3["values"]["mx_stream_r"]}; rec = CP.consistency("mx_stream_r", dict(c3["values"]["mx_stream_r"]), {}, decl, c3)
    assert rec["label"] == "CANDIDATE" and rec["candidate_file_overrides"]["CW"]["literal"] == 4 and rec["map_version"] == "pmap-1.2"      # the override is visible in every consistency record
    assert "candidate_file_overrides" not in CP.consistency("mx_stream", dict(c0["values"]["mx_stream"]), {}, decl, c0)
