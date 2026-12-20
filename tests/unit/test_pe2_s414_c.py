"""Stage 4.14 Route C (docs/340 section 5, docs/342): the plan within 140 s / 4 elaborations; the groups mirror E2's established Stage 4.6 groups exactly (defines,
property counts) on the intermediate; the environment is E2's with only NA-K removed; the proved lines are exactly the lines KL-4's draft assumes (the same text,
the macro switching assert to assume); the controls' own lines exist; the runner patches nothing. Builds and runs nothing."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s414_c as C  # noqa: E402
import pe2_s46_formal as S46  # noqa: E402
import pe2_s45_formal as S45  # noqa: E402
import pe2_s412_formal as S412  # noqa: E402

rd = lambda p: open(os.path.join(ROOT, p)).read()


def test_plan_and_ceiling():
    P = C.pland()
    assert sum(p["limit"] for p in P) <= 140 and len({p["model"] for p in P}) == 4 and all(p["allocation"] == "S414-C" for p in P)
    N = {p["name"]: p for p in P}
    assert [p["name"] for p in P] == ["s414c_drc_base_4x4k4", "s414c_drc_ind_4x4k4", "s414c_drc_cover_4x4k4", "s414c_drc_canary_4x4k4", "s414c_lw_canary_4x4k4"]
    assert (N["s414c_drc_base_4x4k4"]["mode"], N["s414c_drc_base_4x4k4"]["depth"]) == ("bmc", 10) and (N["s414c_drc_ind_4x4k4"]["mode"], N["s414c_drc_ind_4x4k4"]["depth"]) == ("induction", 2)
    assert (N["s414c_drc_cover_4x4k4"]["mode"], N["s414c_drc_cover_4x4k4"]["depth"]) == ("cover", 16) and N["s414c_drc_canary_4x4k4"]["expect"] == N["s414c_lw_canary_4x4k4"]["expect"] == "NEGATIVE"
    e2 = {p["name"]: p for p in S46.plan46()}
    for a, b in (("s414c_drc_base_4x4k4", "s46_drc_base_4x4k4"), ("s414c_drc_ind_4x4k4", "s46_drc_ind_4x4k4"), ("s414c_drc_cover_4x4k4", "s46_drc_cover_4x4k4"), ("s414c_drc_canary_4x4k4", "s46_drc_canary_4x4k4")):
        assert (N[a]["mode"], N[a]["depth"]) == (e2[b]["mode"], e2[b]["depth"]) and N[a]["limit"] >= e2[b]["limit"]


def test_groups_mirror_e2():
    for g in ("drc", "drcv_c"):
        E = S46.GROUPS46[g]; G = C.GROUPS[g]
        assert G["defines"] == E["defines"] and G["counts"] == E["counts"]("4x4k4") and E["cut"]("4x4k4") == ["g"] == C.CUTS
    dv, wv = S46.GROUPS46["drcv"], S46.GROUPS46["lwcw"]                       # drcv here = E2's drcv with E2's live-write covers (lwcw) added
    assert C.GROUPS["drcv"]["defines"] == dv["defines"] + ["S45_LW"] and set(wv["defines"]) <= set(C.GROUPS["drcv"]["defines"])
    assert C.GROUPS["drcv"]["counts"] == (dv["counts"]("4x4k4")[0], dv["counts"]("4x4k4")[1], dv["counts"]("4x4k4")[2] + wv["counts"]("4x4k4")[2])
    import json as _j
    lw = [x for x in S45.GROUPS45.values()]; assert C.GROUPS["lwc"]["defines"] == ["S4_LC", "S4_ANY", "S45_LW", "S45_CANARY"]
    rb = os.path.join(ROOT, "build/pe2_s4/formal45/models/g45_lw_canary_4x4k4/built.json")      # E2's elaborated lw_canary: the counts and the control's elaborated name
    if os.path.exists(rb):
        el = _j.load(open(rb))["el"]; assert (len(el["asserts"]), len(el["assumes"]) - 2, len(el["covers"])) == (C.GROUPS["lwc"]["counts"][0], len(C.NAMED), C.GROUPS["lwc"]["counts"][2])
        assert any(x.startswith(os.path.basename(C.GROUPS["lwc"]["ctrl"]) + "$") for x in el["asserts"])
    rb = os.path.join(ROOT, "build/pe2_s4/formal46/models/g46_drcv_c_4x4k4/built.json")
    if os.path.exists(rb):
        assert any(x.startswith(os.path.basename(C.GROUPS["drcv_c"]["ctrl"]) + "$") for x in _j.load(open(rb))["el"]["asserts"])
    assert C.INCLUDES == [S46.T.PROPS, S46.T.PROPS42, S46.M8PROPS, S46.PROPS45, S46.PROPS46]           # inst46("single")
    assert C.NAMED == sorted(["a_reset"] + S46.T.SYM + S45.LWN) and "a_shape0" not in C.NAMED
    src = rd("tools/pe2_s46_formal.py"); assert 'defs = ["PD_RST_FREE"] + G["defines"]' in src and 'defs = ["PD_RST_FREE"] + G["defines"]' in rd("tools/pe2_s414_c.py")


def test_controls_exist_and_only_their_lines():
    assert "deliberately false" in rd("formal/pe2_s42/s42_props.vh").splitlines()[66] and "deliberately false" in rd("formal/pe2_s45/s45_props.vh").splitlines()[31]
    assert C.negative_ok("c:drcv_c:4x4k4", ["$flatten/dut.$formal/pe2_s42/s42_props.vh:67$assert$1"]) and not C.negative_ok("c:drcv_c:4x4k4", ["x/s42_props.vh:50$assert"])
    assert not C.negative_ok("c:drcv_c:4x4k4", []) and not C.negative_ok("c:drc:4x4k4", ["formal/pe2_s42/s42_props.vh:67"])
    assert C.negative_ok("c:lwc:4x4k4", ["fc_top.dut.formal/pe2_s45/s45_props.vh:32.20-32.50"]) and not C.negative_ok("c:lwc:4x4k4", ["formal/pe2_s45/s45_props.vh:32", "formal/pe2_s4/engp_props.vh:58"])


def test_environment_and_harness():
    assert rd(C.TOPLWK) == rd(C.DRAFT) and S412.env_text_ok() == []
    assert "`define P1_ENG mx_stream_pk" in rd(C.TOPLWK)


def test_proved_lines_are_the_consumed_lines():
    """KL-4's draft (docs/fragments/325_p1b_draft) ASSUMES the list (S4_ANY without S4_LC: `S4_L assume) and S42_DR (S42_DR_A: `S42_DRL assume), with the grant cut in
    both copies; Route C ASSERTS the same lines (S4_LC: `S4_L assert; S42_DR: `S42_DRL assert), with the grant cut"""
    d = rd("docs/fragments/325_p1b_draft/pe2_s410b_formal.py.txt")
    assert 'defs = ["S4_ANY", "S42_DR_A", "S46_XK0_A"]' in d and "cutpoint w:u0.g w:u1.g" in d
    e = rd("formal/pe2_s4/engp_props.vh"); s = rd("formal/pe2_s42/s42_props.vh")
    assert "`ifdef S4_LC\n`define S4_L assert\n`else\n`define S4_L assume\n`endif" in e
    assert "`ifdef S42_DR\n`define S42_DRL assert\n`define S42_DR_ON\n`endif\n`ifdef S42_DR_A\n`define S42_DRL assume\n`define S42_DR_ON\n`endif" in s
    assert e.count("`S4_L (") == 31 and s.count("`S42_DRL (") == 14


def test_runner_patches_nothing_and_counts_elaborations():
    src = rd("tools/pe2_s414_c.py")
    assert not re.search(r"^\s*(T|S4|S45|S46|S49|S411|X|V|CP|F)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
    body = src[src.index("def build("):]; body = body[:body.index("\ndef ", 1)]
    assert body.index("_elab_begin(") < body.index("V.elaborate(")
