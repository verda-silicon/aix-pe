"""Record checks of the Stage 4 final joint contract freeze preparation (docs/262 to docs/265): committed text, integer arithmetic and read-only git at fixed revisions; nothing is built, run or installed."""
import os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
BASE, DEC = "58009c8", "98d061a"
F = {n: [f for f in os.listdir(os.path.join(ROOT, "docs")) if f.startswith(f"{n}_")][0] for n in range(262, 266)}; D = {n: rd("docs/" + f) for n, f in F.items()}

def test_documentation_only_round_and_earlier_text_untouched():
    assert git("diff", "--name-only", BASE, DEC).split() == ["docs/" + F[262]]
    for f in ("rtl", "pe2", "formal", "tb", "tools", "results", "model", "spec", "legacy", "provenance", "sim", "synth", "config") + tuple(n for n in git("ls-tree", "--name-only", BASE, "docs/").split() if "/101_" not in n):
        assert git("diff", "--name-only", BASE, DEC, "--", f) == "", f                                    # docs/255 to docs/261 are amended by NEW documents, not edited
    assert git("ls-tree", "-r", "--name-only", DEC, "--", "pe2").split() == ["pe2/stage3/rtl/mx_stream_r.v"] and git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63")
    assert "Stage 4 implementation is not yet authorized" in D[262] and "tool installation" in D[262]

def test_amendments_implement_the_decisions():
    a = D[263]; assert re.findall(r"^\| \*\*(AM-\d+)\*\* \|", a, re.M).count("AM-7") == 1 and sorted(set(int(x) for x in re.findall(r"^\| \*\*AM-(\d+)\*\* \|", a, re.M))) == list(range(1, 20))
    for x in ("**W = 56, S = 24 and KPRODUCT_MAX = 32,768 are APPROVED for isolated Stage 4.**", "there is no separate programmable maximum-K register", "32,768 itself must be representable", "**no arithmetic wraparound precedes a legality check**",
              "every reference-enabled standalone SINGLE; every FIRST; every CONT; every LAST", "**A SINGLE without references (the legacy path) is NOT checked", "**IO-K stays OPEN:**", "**One physical counter (KA) is the PREFERRED mechanism, conditional on the six ordering invariants",
              "KI-6 terms reach every cell in launch order", "**the semantics K-6 to K-8 are never weakened to save state.**", "**A standalone SINGLE has no persistent product and never has a product state.", "**Nothing bypasses a held ERROR.**", "WRITE, COMMIT and CLEAR are REFUSED and change nothing",
              "**An acknowledgment alone never makes persistent state reusable.**", "**Protected-reference direct scale derivation is APPROVED for reference-enabled execution**", "**The per-slot scale snapshot is RETAINED for execution without references.**", "direct wiring is not, by itself, temporal scale association",
              "**No claim is made that a product with K = 130 leaves the domain:**", "**VALIDATED CONVERSION**", "**OBSERVED-ONLY CONVERSION**", "No run-time range checker is mandated", "The nine premises B-1 to B-9 are **mandatory implementation AND verification obligations**",
              "is NOT READY, with or without references", "**release blocker RB-3**", "`f59d8d75`", "to be confirmed by the freeze"): assert x in a, x
    e = rd("pe2/stage3/rtl/mx_stream_r.v")
    for s in ("wire mode_ok = (mode_req == mode) || all_idle;", "assign ready[0] = !pv[0] && mode_ok && ((PART != 0) || !mode_req);", "assign st_refused = start & ready & ~cfg_ok;"): assert s in e, s      # AM-17: readiness does not depend on `uref`

def test_reconciliation_rows_are_complete_and_nothing_unaddressed_is_approved():
    r = D[264]; s2 = r[r.index("## 2. Disposition of the seventeen"):r.index("## 3. Disposition of the twenty-one")]; s3 = r[r.index("## 3. Disposition of the twenty-one"):r.index("## 4. The architecture side's own open decisions")]
    cx = [l for l in s2.split("\n") if re.match(r"\| \*?\*?CX-\d+", l)]; js = [l for l in s3.split("\n") if re.match(r"\| \*?\*?J-\d+", l)]
    assert [int(re.search(r"CX-(\d+)", l).group(1)) for l in cx] == list(range(1, 21)) and [int(re.search(r"J-(\d+)", l).group(1)) for l in js] == list(range(1, 22))
    for l in cx + js:
        cells = [c.strip() for c in l.strip().strip("|").split("|")]; assert len(cells) == 8 and all(c and c != "-" for c in cells), l[:60]       # id + the seven required fields, none empty
        assert re.match(r"\*?\*?(NO|YES \(RB-\d\)|FREEZE CONDITION \(PA-\d|the freeze itself)", cells[-1]), cells[-1]
    blk = lambda rows: sorted(re.search(r"(CX|J)-\d+", l).group(0) for l in rows if "YES (RB-" in l.rsplit("|", 2)[-2])
    assert blk(cx) == ["CX-11", "CX-19", "CX-20"] and blk(js) == ["J-13", "J-9"]
    dec = {re.search(r"J-\d+", l).group(0) for l in js if "**DECIDED" in l}; assert dec == {"J-1", "J-2", "J-3", "J-4", "J-5", "J-10", "J-11", "J-17", "J-19"}
    na = {re.search(r"J-\d+", l).group(0) for l in js if "NOT ADDRESSED" in l}; assert {"J-6", "J-7", "J-9", "J-12", "J-13", "J-14", "J-15", "J-18", "J-20", "J-21"} <= na and not (dec & na)
    assert "No item is resolved by precedence" in r and all(f"| PA-{i} |" in r for i in range(1, 5)) and "`aix-arch` is not modified" in r
    assert subprocess.run(["git", "-C", os.path.join(ROOT, "..", "aix-arch"), "status", "--short", "-uno"], capture_output=True, text=True).stdout.strip() == ""

def test_release_package():
    p = D[265]
    assert re.findall(r"\*\*(MX-\d+):\*\*", p) == [f"MX-{i}" for i in range(1, 11)] and all(f"M-{i} " in p or f"**M-{i}**" in p for i in range(1, 13)) and "**All twelve mandatory criteria are preserved.**" in p
    for x in ("| simulation | **236 runs** |", "| formal | **11,290 solver-seconds** |", "**8,890 mandatory**", "**1,800 supporting**", "**600 diagnostic**", "| synthesis | **4 runs** |", "**NOT RELEASED; no execution is authorized**", "default maximum 300 s",
              "**No limit is justified by a historical non-completion**", "**the diagnostic reserve is not retry budget**", "**Yices 2, version 2.6.5**", "**NOT INSTALLED on this machine.**", "**SOLVER-LEVEL only.**", "**no Stage 3 check is run with it**",
              "no second run of the whole Stage 4 campaign", "| **disagreement handling** |", "**The proposed total of 11,290 solver-seconds does not change.**", "(DX-1)", "| **RB-1** |", "| **RB-2** |", "| **RB-3** |", "### 5.2 Freeze conditions",
              "**no outcome is predicted for it**", "Direct wiring (STR, CMB) without the three IND results does not meet the criterion", "**330 passed at `e1864f0` and `58009c8`", "The excluded tests are not re-established", "Not human sign-off",
              "**Three blocking defects were again found by a reader"): assert x in p, x
    assert 194 + 6 + 36 == 236 and 8890 + 1800 + 600 == 11290 and 2520 + 760 + 750 + 1040 + 760 + 1050 + 1440 + 570 == 8890 and 129 * 65025 < 2 ** 23 < 130 * 65025
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 26.")[1]
    for x in ("**NOT YET AUTHORIZED; NOT STARTED.**", "**RB-1**", "**RB-2**", "**RB-3**", "PA-1 to PA-4", "**IO-K** | OPEN", "IO-F1 to IO-F5", "OB-2, OB-3, OB-8; C1 to C3", "NOT released"): assert x in reg, x


def test_addendum_against_the_architecture_revision_2_is_recorded_as_partial():
    a = rd("docs/" + [f for f in os.listdir(os.path.join(ROOT, "docs")) if f.startswith("266_")][0])
    for x in ("`6938005e`", "It is NOT a full clause-by-clause re-mapping", "**AM-11 is WITHDRAWN.**", "**AM-18's proposal is WITHDRAWN**", "**STILL OPEN: RB-2 remains.**", "**NOT DONE in this round.**", "**NOT GIVEN.**", "freeze condition PA-3 remains, for E4-95 only",
              "RD-1 (was RB-3)", "not read by a non-author", "`aix-arch` was read with `git show` only and not modified"): assert x in a, x
    assert "docs/266" in rd("docs/101_pe2_inherited_obligations.md").split("\n## 26.")[1]
