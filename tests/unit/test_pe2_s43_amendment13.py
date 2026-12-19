"""Stage 4.3 amendment 13 (docs/285 section 3, docs/286): the only execution release is the M-5 head ladder s42_m5h3 and the chain / cell ladder s42_m5c
within MA-4, at most 870 s in all, at most 300 s per check, prerequisites before dependents; the added line m5_first is one asserted line of the head group
and nothing else of the property file changed. Pure Python: builds and runs nothing."""
import json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pe2_s42_formal as T  # noqa: E402

PROPS = os.path.join(ROOT, "formal", "pe2_s42", "s42_props.vh")
BASE = "44dc539"                                                    # the Stage 4.2 submission head (record test fixed revision)


def test_release_is_only_the_two_ladders_within_870():
    P = T.plan42(); new = [p for p in P if p.get("stage") == "4.3"]
    assert T.S43_MA4_CAP == 870
    assert {p["allocation"] for p in new} == {"MA-4"}
    assert sorted({p["name"].rsplit("_", 2)[0] for p in new}) == ["s42_m5c", "s42_m5h3"]
    assert sum(p["limit"] for p in new) == 865 == T.S43_MA4_CAP - T.S43_MARGIN and max(p["limit"] for p in new) <= 300
    assert all(p["release"] == "docs/285" and p["preregistration"] == "docs/286" for p in new)


def test_ma4_total_stays_within_the_approval():
    P = T.plan42(); cost = {e["name"]: e["cost"] for e in map(json.loads, open(T.LEDGER)) if e["event"] == "result"}
    assert round(sum(cost.get(p["name"], p["limit"]) for p in P if p["allocation"] == "MA-4"), 1) <= T.APPROVED["MA-4"] == 940
    assert T.ALLOC["MA-4"]["total"] == 1021.7


def test_dependents_need_their_prerequisites():
    P = {p["name"]: p for p in T.plan42()}
    for s in ("4x4k4", "16x16k128", "64x64k128"):
        for m in ("base", "ind"):
            assert {f"s42_m5h3_base_{s}", f"s42_m5h3_ind_{s}"} <= set(P[f"s42_m5c_{m}_{s}"]["needs"])
    assert "s42_m5h3_ind_4x4k4" in P["s42_m5h3_base_16x16k128"]["needs"] and "s42_m5h3_ind_16x16k128" in P["s42_m5h3_base_64x64k128"]["needs"]
    assert "s42_m5c_ind_4x4k4" in P["s42_m5c_base_16x16k128"]["needs"] and "s42_m5c_ind_16x16k128" in P["s42_m5c_base_64x64k128"]["needs"]
    for q in ("s42_m5h2_base_16x16k128", "s42_m5h2_ind_16x16k128", "s42_m5h2_base_64x64k128", "s42_m5h2_ind_64x64k128"):
        assert q not in P                                           # withdrawn (never started)


def test_m5_first_lines_are_two_asserted_head_lines_and_the_only_change():
    old = subprocess.check_output(["git", "-C", ROOT, "show", f"{BASE}:formal/pe2_s42/s42_props.vh"], text=True).splitlines()
    new = open(PROPS).read().splitlines()
    added = [l for l in new if l not in old]; removed = [l for l in old if l not in new]
    assert removed == [] and len(added) == 2 and len(new) == len(old) + 2
    want = {"m5_first": "!(pv[s42p] && ppos[2*s42p +: 2] == P_FIRST) || !pslv[s42p]",
            "m5_first_k": "!(pv[s42p] && ppos[2*s42p +: 2] == P_FIRST) || {1'b0, pka[s42p]} == pk17"}
    for line in added:
        tag = re.search(r"\[(m5_first(?:_k)?)\]", line).group(1)
        assert line.strip().startswith("`S42_M5HL (") and re.search(r"`S42_M5HL \((.*?)\);\s+//", line).group(1) == want.pop(tag)
        i = new.index(line); j = max(k for k in range(i) if new[k].startswith("`ifdef S42_M5H_ON"))
        assert all(not new[k].startswith("`endif") for k in range(j + 1, i))   # inside the head group
    assert not want
    assert T.gcount("m5h", "4x4k4", "assert")[0] == 2 * 17 and T.gcount("m5h", "4x4k4", "assume")[1] == 2 * 17


def test_gh_first_noslot_implies_m5_first():
    """the established line (formal/pe2_s4/engp_props.vh, s41_gh4) is (!(pv && pp == P_FIRST) || (!g_pq && !pslv)), pp == ppos[2*p +: 2];
    m5_first drops the conjunct !g_pq: an exhaustive check over the four Boolean inputs"""
    src = open(os.path.join(ROOT, "formal", "pe2_s4", "engp_props.vh")).read()
    assert "assert (!(pv[s4p] && pp == P_FIRST) || (!g_pq && !pslv[s4p]));" in src and "wire [1:0]  pp = ppos[2*s4p +: 2];" in src
    for a in (0, 1):
        for pq in (0, 1):
            for sl in (0, 1):
                gh = (not a) or ((not pq) and (not sl)); m5 = (not a) or (not sl)
                assert (not gh) or m5
