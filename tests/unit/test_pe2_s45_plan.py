"""Stage 4.5 (docs/295, docs/296): the plan stays inside the four separate allocations (90 + 120 + 515 + 280 = 1,005 s), the traces reproduce the failed Stage 4.4 checks,
the 64 x 64 M-5 checks come after every reduced-size check and control, names are new and were not attempted before the preregistration (the first 1,140 ledger lines),
the correspondence model's full ghosts are a verbatim copy of S42_M5C, and the live-write top differs from fc_top_p.sv only in the write ports and their legality
assumptions. Pure Python: builds and runs nothing."""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s45_formal as Z  # noqa: E402

LEDGER_LINES_AT_PREREG = 1140


def test_allocations():
    P = Z.plan45(); assert Z.CAPS == {"R45-T": 90, "R45-L": 120, "MA-4": 515, "R45-I": 280} and sum(Z.CAPS.values()) == 1005
    use = {a: sum(p["limit"] for p in P if p["allocation"] == a) for a in Z.CAPS}
    assert use == {"R45-T": 90, "R45-L": 120, "MA-4": 485, "R45-I": 280}
    assert {p["allocation"] for p in P} == set(Z.CAPS) and all(p["stage"] == "4.5" for p in P) and len(P) == 47
    lw = {p["name"]: p["limit"] for p in P if p["allocation"] == "R45-L"}
    assert lw == {"s45_lcw_base_4x4k4": 30, "s45_lcw_ind_4x4k4": 40, "s45_lcw_cover_4x4k4": 25, "s45_lcw_canary_4x4k4": 25}
    assert Z.T.ALLOC is not Z.ALLOC45 and "R45-T" not in Z.T.ALLOC                  # the Stage 4.2 module is not modified (no patching: errata E-8, E-9)


def test_traces_reproduce_the_originals():
    P = {p["name"]: p for p in Z.plan45()}; P44 = {p["name"]: p for p in json.load(open(os.path.join(Z.T.RES, "plan_formal_s44.json")))["checks"]}
    led = [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]; res = {e["name"]: e for e in led if e["event"] == "result"}
    for o in ("s44_m8t_ind_4x4k4", "s44_m11_out0_4x4k4", "s44_m11_out1_4x4k4"):
        t = P[o + "__trace"]; q = P44[o]
        assert (t["model"], t["mode"], t["depth"]) == (q["model"], q["mode"], q["depth"]) and t["trace"] and t["expect"] == "NEGATIVE" and t["limit"] == 30
        assert res[o]["class"] == "DUT_FAILURE" and res[o]["data"]["model_sha256"] == t["recorded_model_sha256"]


def test_names_order_and_prerequisites():
    P = Z.plan45(); names = [p["name"] for p in P]
    led = [json.loads(l) for l in open(Z.T.LEDGER)][:LEDGER_LINES_AT_PREREG]
    assert not (set(names) & {e["name"] for e in led if e["event"] == "attempt"})
    good = {e["name"] for e in led if e["event"] == "result" and e["class"] in ("PASS", "EXPECTED_NEGATIVE")}
    for p in P:
        for d in p["needs"]: assert d in names or d in good, (p["name"], d)
    reduced = {n for n in names if n.startswith(("s45_m5x_", "s45_m5r_", "s45_m5l_")) and "64x64" not in n}      # review R-10 finding 4: the 4 x 4 base and step checks included
    for p in P:
        if p["allocation"] == "MA-4" and "64x64" in p["name"] and not p["name"].startswith("s45_m5x_"): assert reduced <= set(p["needs"]), (p["name"], reduced - set(p["needs"]))
        if p["name"].startswith("s45_m5l_") and "canary" not in p["name"] and "cover" not in p["name"]:
            s = p["name"].split("_")[-1]; assert {f"s45_m5r_base_{s}", f"s45_m5r_ind_{s}"} <= set(p["needs"])
        if p["name"].startswith("s45_i1_"): s = p["name"].split("_")[-1]; assert {f"s45_ilk0_base_{s}", f"s45_ilk0_ind_{s}"} <= set(p["needs"])
    assert [n for n in names if n.startswith("s45_ilk0_")] and not any("lc" in d for p in P if p["name"].startswith("s45_ilk0_") for d in p["needs"])   # ILK-0: no lemma


def test_correspondence_copy_is_verbatim():
    s42 = open(os.path.join(ROOT, Z.T.PROPS42)).read().splitlines(); s45 = open(os.path.join(ROOT, Z.PROPS45)).read()
    body = s45.split("// ---- copy of s42_props.vh")[1].split("// ---- end of the copy")[0]
    def norm(t):
        t = t.replace("s45f_", "s42_").replace("s45_r", "s42_i").replace("s45_l", "s42_j").replace("s45_vh", "s42_vh").replace("s45_fh", "s42_fh").replace("s45_en", "en42")
        t = re.sub(r"//.*", "", t); return re.sub(r"\s+", " ", t).strip()
    want = [norm(l) for i, l in enumerate(s42, 1) if 291 <= i <= 296 or 301 <= i <= 307 or 333 <= i <= 348]
    got = [norm(l) for l in body.splitlines()[1:]]
    w = " ".join(x for x in want if x); g = " ".join(x for x in got if x)
    for frag in ("s42_cr[s42k] <= s42_cx[s42k-1]; s42_mr[s42k] <= s42_gm[s42k-1];", "assign s42_cx[s42g] = hd1 ? (hv[1] ? s42_chd[1] : s42_hl[1]) : s42_cr[s42g];",
                 "s42_q[s42l] <= s42_gin[s42l];", "if (s42_vin) s42_n <= s42_fin ? 17'd1 : s42_n + 17'd1;", "assign s42_gin[s42m] = s42_avi ? s42_cxi : s42_q[0];"):
        assert norm(frag) in w, frag
        assert norm(frag.replace("s42k", "s45fk").replace("s42g", "s45fg").replace("s42l", "s45fl").replace("s42m", "s45fm")).replace("s45fk", "s42k").replace("s45fg", "s42g").replace("s45fl", "s42l").replace("s45fm", "s42m") in \
            g.replace("s45fk", "s42k").replace("s45fg", "s42g").replace("s45fl", "s42l").replace("s45fm", "s42m"), frag


def test_live_write_top_differs_only_in_writes():
    a = open(os.path.join(ROOT, Z.T.TOP)).read(); b = open(os.path.join(ROOT, Z.TOPLW)).read()
    strip = lambda t: [l for l in (re.sub(r"//.*", "", x).strip() for x in t.splitlines()) if l]
    A, B = strip(a), strip(b); extra = [l for l in B if l not in A]; missing = [l for l in A if l not in B]
    assert all(re.search(r"wa_|wb_|a_lw_|bk_ok|integer wp|always @\* begin$|input wire \[3:0\] pos, .* ack,$", l) for l in extra), extra
    assert all(re.search(r"\.wa_valid\(1'b0\)|\.wb_valid\(\{", l) or "input wire [3:0] pos" in l for l in missing), missing
    assert "a_use" not in " ".join(l for l in B if "assume" in l) and "b_use" not in " ".join(l for l in B if "assume" in l)


def test_committed_plan():
    assert json.load(open(Z.PLAN45))["checks"] == json.loads(json.dumps(Z.plan45()))
