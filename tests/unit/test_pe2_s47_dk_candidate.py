"""Stage 4.7 (docs/304 section 3, docs/307 section 3.6): the D-K' intermediate source candidate differs from E2 in exactly the declared lines. Reads text only:
nothing is elaborated, built or simulated."""
import difflib, os, re
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
E2 = os.path.join(ROOT, "pe2/stage4/rtl/mx_stream_p.v"); PK = os.path.join(ROOT, "pe2/stage4.7/dk/mx_stream_pk.v")


def _norm(lines):
    return [l.replace("module mx_stream_pk #(", "module mx_stream_p #(") for l in lines]


def test_candidate_differs_only_as_declared():
    a = open(E2).read().splitlines(); b = open(PK).read().splitlines()
    i = b.index(a[0]); hdr = b[:i]
    assert hdr and all(l.startswith("//") for l in hdr) and "NOT BUILT" in " ".join(hdr)
    body = _norm(b[i:])
    added, removed = [], []
    for d in difflib.ndiff(a, body):
        if d.startswith("+ "): added.append(d[2:])
        elif d.startswith("- "): removed.append(d[2:])
    assert sum(1 for l in b if l.startswith("module mx_stream_pk #(")) == 1 and not any(l.startswith("module mx_stream_p #(") for l in b)
    strip = lambda s: re.sub(r"\s+", "", s)
    # the removed lines are exactly the two pos_ok assignments (first and last line of each), re-added with shp_ok conjoined and one closing parenthesis
    assert len(removed) == 4 and all("pos_ok[" in l or "ps0 == PS_LIVE" in l or "ps1 == PS_LIVE" in l for l in removed)
    for r in removed:
        if "assign pos_ok[" in r:
            p = r.split("pos_ok[")[1][0]
            assert strip(r.replace(f"assign pos_ok[{p}] = ", f"assign pos_ok[{p}] = shp_ok[{p}] && (")) in [strip(x) for x in added]
        else:
            assert strip(r[:-1] + ");") in [strip(x) for x in added]
    code = [l for l in added if not l.strip().startswith("//")]
    other = [l for l in code if "pos_ok[" not in l and "PS_LIVE" not in l]
    assert [strip(l) for l in other] == [strip(x) for x in (
        "wire [1:0] shp_ok = {(m1 != 0) && (m1 <= (R - H)) && (k1 != 0) && (k1 <= KMAX) && (n1 != 0) && (n1 <= C),",
        "(m0 != 0) && (m0 <= (((PART != 0) && mode_req) ? H : R)) && (k0 != 0) && (k0 <= KMAX) && (n0 != 0) && (n0 <= C)};",
        "generate if ((R > (1 << (RW + 1)) - 1) || (C > (1 << (CW + 1)) - 1) || (KMAX > (1 << (KW + 1)) - 1) || ((PART != 0) && (R % 2 != 0))) begin : g_dk_param_check",
        "D_K_PRIME_FIELD_WIDTH_TOO_NARROW u_fail ();",
        "end endgenerate")]


def test_nothing_instantiates_the_candidate():
    hits = []
    for d in ("formal", "tools", "pe2", "tb", "rtl"):
        for r, _, fs in os.walk(os.path.join(ROOT, d)):
            for f in fs:
                q = os.path.relpath(os.path.join(r, f), ROOT)
                if q.startswith("formal/pe2_p1/") or q in ("tools/pe2_s49_formal.py", "tools/pe2_s411_formal.py", "tools/pe2_s412_formal.py", "tools/pe2_s414_a1.py", "tools/pe2_s414_c.py"): continue      # Stage 4.9 P1a (docs/317, AM-P1), Stage 4.11 (docs/327) and Stage 4.12 S411-R (docs/332): the only harnesses that instantiate the candidate
                if f.endswith((".v", ".sv", ".vh", ".py", ".ys")) and os.path.join(r, f) != PK:
                    if "mx_stream_pk" in open(os.path.join(r, f), errors="ignore").read(): hits.append(os.path.join(r, f))
    assert hits == []
