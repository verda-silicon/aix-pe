"""Stage 4.10 P1a-R (docs/322 S49-2, docs/323): the ten checks are the Stage 4.9 P1A checks unchanged under new names (the control with the corrected acceptance and its
attribution), within P1A's remaining 574.1 s and 9 model elaborations; the control model is the recorded one; the Stage 4.9 runner and harness are unchanged since
the Stage 4.9 preregistration (the memo keys of its builders depend on them); the runner patches nothing. Pure Python: builds and runs nothing."""
import json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s410_formal as Z  # noqa: E402

LEDGER_LINES_AT_PREREG = 1486
rd = lambda p: open(os.path.join(ROOT, p)).read()


def _led():
    return [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]


def test_checks_unchanged_but_names():
    old = {p["name"]: p for p in Z.S49.plan49() if p["allocation"] == "P1A"}; new = Z.plan410()
    assert len(new) == len(old) == 10
    for p in new:
        o = old[p["same_as"]]; assert p["name"] == o["name"].replace("s49_", "s410_", 1)
        for k in ("allocation", "model", "mode", "depth", "limit"): assert p[k] == o[k], (p["name"], k)
        assert p["needs"] == [d.replace("s49_", "s410_", 1) for d in o["needs"]]
        extra = set(p) - set(o); assert extra <= {"same_as", "trace", "recorded_model_sha256"}, extra
    c = [p for p in new if p["name"] == Z.CTRL][0]
    assert c["expect"] == "NEGATIVE" and c["trace"] and c["model"] == Z.CTRL_MODEL and c["recorded_model_sha256"] == Z.CTRL_SHA
    assert sum(p["limit"] for p in new) == 535 <= 575 - 0.9


def test_names_new_and_budget():
    led = _led(); names = {p["name"] for p in Z.plan410()}
    assert not (names & {e.get("name") for e in led})
    res = {e["name"]: e for e in led if e.get("event") == "result"}
    used = round(sum((res[e["name"]]["cost"] if e["name"] in res else e["limit"]) for e in led if e.get("event") == "attempt" and e["allocation"] == "P1A"), 1)
    assert used == Z.USED_AT_PREREG["P1A"] == 0.9
    assert res["s49_kl2c_4x4k4"]["class"] == "INFRA_FAILURE" and res["s49_kl2c_4x4k4"]["data"]["model_sha256"] == Z.CTRL_SHA      # the historical entry, preserved


def test_elaboration_ledger_at_prereg():
    E = Z.S49.elaborations()[:8]
    assert [(e["event"], e["kind"]) for e in E] == [("begin", "lint"), ("end", "lint")] * 3 + [("begin", "model"), ("end", "model")]
    assert E[-1]["ident"] == Z.CTRL_MODEL and E[-1]["sha"] == Z.CTRL_SHA and E[-1]["outcome"] == "OK"
    assert Z.S49.ELAB_CAPS["model"] - 1 == Z.MODEL_ELAB_LEFT == 9
    assert len({p["model"] for p in Z.plan410()} - {Z.CTRL_MODEL}) == 9


def test_stage49_builders_unchanged():
    files = ["tools/pe2_s49_formal.py", Z.S49.PK, Z.S49.TOPK, Z.S49.KLTOP, Z.S49.KLOBS, Z.S49.KLPROPS, Z.T.ENGP, Z.T.STUBS, "formal/pe2_pd/cell_ctl.vh"]
    r = subprocess.run(["git", "diff", "--name-only", "85f49cd", "--", *files], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == ""


def test_only_start_differs_between_copies():
    t = rd(Z.S49.KLTOP)
    assert "wire [1:0] start_b = start & lg;" in t and t.count(".start(start_b)") == 1 and t.count(".start(start)") == 1


def test_attribution_reads_the_injected_cause(tmp_path):
    def vcd(acc0, acc1, lg="00", start="01", rdy="11"):
        hdr = ("$timescale 1ns $end\n$scope module kl_top $end\n$var integer 32 t smt_step $end\n$var wire 2 a start $end\n$var wire 2 b lg $end\n$var wire 2 c ready_a $end\n"
               "$scope module u0 $end\n$var wire 2 d acc $end\n$upscope $end\n$scope module u1 $end\n$var wire 2 e acc $end\n$upscope $end\n$upscope $end\n$enddefinitions $end\n")
        body = f"#0\nb0 t\nb{start} a\nb{lg} b\nb{rdy} c\nb{acc0} d\nb{acc1} e\n#5\n#10\nb1 t\nb00 a\nb00 d\n"
        p = tmp_path / f"t{acc0}{acc1}{lg}.vcd"; p.write_text(hdr + body); return str(p)
    def vcd_last():                                                    # review R-18 finding 1: the only hit at the LAST step must be rejected
        hdr = ("$var integer 32 t smt_step $end\n$scope module kl_top $end\n$var wire 2 a start $end\n$var wire 2 b lg $end\n$var wire 2 c ready_a $end\n"
               "$scope module u0 $end\n$var wire 2 d acc $end\n$upscope $end\n$scope module u1 $end\n$var wire 2 e acc $end\n$upscope $end\n$upscope $end\n$enddefinitions $end\n")
        body = "#0\nb0 t\nb00 a\nb00 b\nb11 c\nb00 d\nb00 e\n#5\n#10\nb1 t\nb01 a\nb01 d\n#15\n"
        p = tmp_path / "last.vcd"; p.write_text(hdr + body); return str(p)
    assert not Z.attribution(vcd_last())[0]
    assert Z.attribution(vcd("01", "00"))[0]
    assert not Z.attribution(vcd("01", "01"))[0]                     # u1 accepted too: not the injected cause
    assert not Z.attribution(vcd("01", "00", lg="01"))[0]            # legal start: not the injected cause
    assert not Z.attribution(None)[0]
    assert Z.control_ok(["u_obs.u_out"]) and Z.control_ok(["u_obs.u_state", "u_obs.u_out"]) and not Z.control_ok([]) and not Z.control_ok(["u_obs.u_ref"])


def test_runner_patches_nothing():
    src = rd("tools/pe2_s410_formal.py")
    assert not re.search(r"^\s*(T|S4|S44|S45|S46|S47|S48|S49|X|V|CP|F|FR)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
    body = src[src.index("def control_model("):src.index("def vcd_steps(")]
    assert "build" not in body.replace("BUILD49", "")                 # the control model is loaded, never built


def test_vcd_reader_on_a_real_trace():                                  # review R-18 finding 3: the real yosys-smtbmc format (smt_step at top level, falling-edge stamps)
    st = Z.vcd_steps(os.path.join(ROOT, "results/pe2_s4/traces/s48_m8t_ind_4x4k4__trace.vcd"))
    assert len(st) == 4
    assert st[0]["fc_top.dut.acc"] == "11" and st[0]["fc_top.start"] == "11" and st[0]["fc_top.dut.ready"] == "11" and st[1]["fc_top.dut.acc"] == "00"
    assert st[0]["fc_top.dut.pslv"] == "01" and st[2]["fc_top.dut.pslv"] == "00"          # docs/320 section 1, table D-a
