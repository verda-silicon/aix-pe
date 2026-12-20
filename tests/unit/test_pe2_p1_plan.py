"""Stage 4.9 (docs/317, docs/318): the trace and P1a plan within their ceilings (30 s from MA-7; 575 s and 13 elaborations for P1A), names new (first 1,470 ledger
lines), the P1a harness files differ from formal/pe2_s4/fc_top_p.sv only as declared, the KL predicates are the NA-K text, and the runner patches nothing.
Pure Python: builds and runs nothing."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s49_formal as Z  # noqa: E402

LEDGER_LINES_AT_PREREG = 1470
rd = lambda p: open(os.path.join(ROOT, p)).read()
NAK0 = "(m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C)"
NAK1 = "(m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C)"


def _led():
    return [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]


def test_allocations_and_caps():
    P = Z.plan49()
    assert Z.CAPS == {"MA-7": 30, "P1A": 575} and Z.ELAB_CAPS == {"lint": 3, "model": 10}
    assert sum(p["limit"] for p in P if p["allocation"] == "MA-7") == 30 and sum(p["limit"] for p in P if p["allocation"] == "P1A") <= 575
    models = {p["model"] for p in P if p["allocation"] == "P1A"}
    assert len(models) == 10                                          # exactly the 10 formal models: KL-0, KL-1, KL-2 at three sizes and the control
    led = _led(); res = {e["name"]: e for e in led if e.get("event") == "result"}
    used = round(sum((res[e["name"]]["cost"] if e["name"] in res else e["limit"]) for e in led if e.get("event") == "attempt" and e["allocation"] == "MA-7"), 1)
    assert used == round(Z.USED_AT_PREREG["MA-7"], 1) and round(Z.T.ALLOC["MA-7"]["total"] - used, 1) == 571.6


def test_names_and_dependencies():
    P = Z.plan49(); names = [p["name"] for p in P]; led = _led()
    assert not (set(names) & {e["name"] for e in led if e.get("event") in ("attempt", "not_run")})
    good = {e["name"] for e in led if e.get("event") == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    for p in P:
        for d in p["needs"]: assert d in names or d in good, (p["name"], d); assert not d.endswith("__trace")
    N = {p["name"]: p for p in P}
    t = N["s48_m8t_ind_4x4k4__trace"]; r = [e for e in led if e.get("event") == "result" and e["name"] == "s48_m8t_ind_4x4k4"][0]
    assert t["trace"] and t["mode"] == "induction" and t["depth"] == 2 and t["model"] == "g48:m8t:4x4k4" and r["data"]["model_sha256"].startswith(Z.TRACE_SHA)
    for s in ("4x4k4", "16x16k128", "64x64k128"): assert "s49_kl2c_4x4k4" in N[f"s49_kl2_{s}"]["needs"]
    assert "s49_kl1_4x4k4" in N["s49_kl1_16x16k128"]["needs"] and "s49_kl1_16x16k128" in N["s49_kl1_64x64k128"]["needs"]
    assert not any(d.startswith("s49_kl1") for d in N["s49_kl2_4x4k4"]["needs"]) and not any(d.startswith("s49_kl2") for d in N["s49_kl1_4x4k4"]["needs"])     # independent obligations


def test_single_top_differs_only_as_declared():
    a = rd("formal/pe2_s4/fc_top_p.sv").splitlines(); b = rd(Z.TOPK).splitlines()
    assert all(l.startswith("//") for l in b[:3]) and b[3:] != a
    body = b[3:]; i = body.index("`ifndef P1_NOSHAPE"); j = [k for k, l in enumerate(body) if "a_shape1: assume" in l][0] + 1
    assert body[j] == "`endif" and i == j - 3
    body = body[:i] + body[i + 1:j] + body[j + 1:]
    assert [x.replace("mx_stream_pk #(", "mx_stream_p #(") for x in body] == a


def test_two_copy_top_built_from_fc_top_p():
    a = rd("formal/pe2_s4/fc_top_p.sv"); t = rd(Z.KLTOP)
    ports = a[a.index("module fc_top"):a.index(");") + 2]
    assert ports.replace("module fc_top", "module kl_top", 1) in t
    inst = a[a.index("  mx_stream_p #("):a.index("ka_state));") + len("ka_state));")]
    for cp, sfx, st in (("u0", "_a", "start"), ("u1", "_b", "start_b")):
        blk = t[t.index(f") {cp} (") - t[:t.index(f") {cp} (")][::-1].index("`") - 1:]; blk = blk[:blk.index("ka_state" + sfx + "));") + len("ka_state" + sfx + "));")]
        norm = re.sub(r"\(([a-z0-9_]+)" + sfx + r"\)", r"(\1)", blk).replace(f".start({st})", ".start(start)").replace(f") {cp} (", ") dut (")
        assert norm.replace("`KLU0 #(", "mx_stream_p #(").replace("`KLU1 #(", "mx_stream_p #(").strip() == inst.strip(), cp
    assert f"wire [1:0] lg = {{{NAK1}, {NAK0}}};" in t
    assert f"a_shape0: assume (!start[0] || {NAK0});" in t and f"a_shape1: assume (!start[1] || {NAK1});" in t
    assert f"a_shape0: assume (!start[0] || {NAK0});" in a and f"a_shape1: assume (!start[1] || {NAK1});" in a      # the NA-K text of fc_top_p.sv itself


def test_kl0_lines_are_the_nak_predicate():
    p = rd(Z.KLPROPS)
    assert f"assert (shp_ok[0] == {NAK0});" in p and f"assert (!mode_req || shp_ok[1] == {NAK1});" in p


def test_runner_patches_nothing_and_counts_every_elaboration():
    src = rd("tools/pe2_s49_formal.py")
    assert not re.search(r"^\s*(T|S4|S44|S45|S46|S47|S48|X|V|CP|F|FR)\.\w+(\.\w+)*\s*=[^=]", src, re.M) and "setattr(" not in src
    for fn in ("def lint(", "def build_kl0(", "def build_kl("):
        body = src[src.index(fn):]; body = body[:body.index("\ndef ", 1)]
        assert "_elab_begin(" in body and body.index("_elab_begin(") < body.index("FR.ys(" if "FR.ys(" in body else "V.elaborate(")
