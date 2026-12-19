"""Record checks of the Stage 4 contract revision round (docs/254 to docs/261): committed text, pure integer arithmetic and read-only git at fixed revisions; nothing is built or run."""
import os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
BASE, DEC = "00495bf", "ac63747"
F = {n: [f for f in os.listdir(os.path.join(ROOT, "docs")) if f.startswith(f"{n}_")][0] for n in range(254, 262)}; D = {n: rd("docs/" + f) for n, f in F.items()}

def test_documentation_only_round():
    assert git("diff", "--name-only", BASE, DEC).split() == ["docs/" + F[254]]
    for f in ("rtl", "pe2", "formal", "tb", "tools", "results", "model", "spec", "legacy", "provenance", "sim", "synth", "config") + tuple(n for n in git("ls-tree", "--name-only", BASE, "docs/").split() if "/101_" not in n):
        assert git("diff", "--name-only", BASE, DEC, "--", f) == "", f
    assert git("ls-tree", "-r", "--name-only", DEC, "--", "pe2").split() == ["pe2/stage3/rtl/mx_stream_r.v"] and git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63")
    assert "Stage 4 implementation is NOT AUTHORIZED" in D[254] and "**Stage 4 implementation is NOT AUTHORIZED." in D[255] and "No execution is authorized" in D[260]

def test_the_bound_and_the_converter_boundary_are_exact():
    T = 65025 << 24; d = D[257]; cell = git("show", "pe1_5-conditional-closure:rtl/matrix/mx_cell.v")
    for s in ("wire [15:0] p = ma * mb;", "wire [39:0] up = {24'b0, p} << (7'd24 - d);", "wire [15:0] dn = (rs >= 7'd16) ? 16'b0 : (p >> rs[3:0]);", "acc    <= (first_in ? {W{1'b0}} : acc) + term;"): assert s in cell, s
    assert 255 * 255 == 65025 and T == 1090938470400 < 2 ** 40 and 65025 == 2 ** 16 - 511
    assert 32768 * T == 2 ** 55 - 511 * 2 ** 39 == 35747871798067200 and 2 ** 55 - 1 - 32768 * T == 511 * 2 ** 39 - 1 == 280925220896767 and -32768 * T + 2 ** 55 == 280925220896768
    assert (2 ** 55 - 1) // T == 33025 and 33025 * T == 36028242984960000 <= 2 ** 55 - 1 == 36028797018963967 < 33026 * T and 65535 * 2 ** 39 == 2 ** 55 - 2 ** 39 and 65536 * 2 ** 39 == 2 ** 55
    assert 129 * 65025 == 8388225 <= 8388607 == 2 ** 23 - 1 < 130 * 65025 == 8453250 and 2 ** 47 - 1 - 129 * T == 383 * 2 ** 24 - 1 == 6425673727 and 130 * T - (2 ** 47 - 1) == 64642 * 2 ** 24 + 1 and 32768 + 128 == 32896 < 2 ** 16
    for x in ("35,747,871,798,067,200", "280,925,220,896,767", "280,925,220,896,768", "**33,025**", "36,028,242,984,960,000", "36,028,797,018,963,967", "8,388,225", "8,388,607", "8,453,250", "6,425,673,727", "1,090,938,470,400",
              "**Nothing was elaborated, simulated or solved.", "The Stage 3 single-job invariant A-8 is not used anywhere in it", "**OPEN (AE-1). Mandatory downstream dependency. Not Stage 4**", "OBSERVED, OUTSIDE THE VALIDATED CONVERTER DOMAIN"): assert x in d, x
    assert all(f"| B-{i} |" in d for i in range(1, 10))

def test_contract_clauses_required_by_the_review_are_present():
    c = D[255]
    for x in ("| G-7 not ready is not an outcome |", "**2 <= KT**", "**A product of ONE block is always a SINGLE**", "| K-2 block length |", "| K-4 no K overrun |", "| K-5 no premature and no late finalization |", "| K-6 acceptance advances KA only |",
              "| K-7 accumulation establishes KC |", "| K-9 mechanism not selected |", "| X-4 held product error |", "| X-5 explicit cleanup |", "| X-9 two states, related, not conflated |", "Configuration EMPTY does NOT imply product IDLE", "| X-14 same-cycle ordering |",
              "| R-5 scale association |", "| R-7 mechanism (conditional direction, not frozen) |", "| V-4 |", "## Annex S.", "## Annex B.", "## Annex LT.", "**No RTL mechanism is frozen by this revision.**", "does not close IO-K",
              "**global product identity**", "**tensor identity and content version**", "**operand-view association**", "**physical authorization and protected lifetime**", "**distributed stale-command exclusion**", "**reference producer guarantees**",
              "**Local enforcement of L-1, K-1 to K-5, L-4, L-5, L-9, R-1, R-4 does not establish the integrated admission chain.**", "IO-F1 to IO-F5 remain open"): assert x in c, x
    a = D[258]
    for x in ("KI-6", "NON-ABORTED", "**LT-1**", "**LT-6**", "Connectivity is not association", "**snapshot RETAINED for jobs without references**", "**nothing approved is lost.**", "configuration EMPTY does NOT mean the partition is free", "**No RTL mechanism is selected or frozen here.**"): assert x in a, x
    m = D[256]; assert [int(i) for i in re.findall(r"^\| \*?\*?CX-(\d+)\*?\*? \|", m, re.M)] == list(range(1, 18)) and "it does not import meaning" in m and "is NOT resolved here by precedence" in m

def test_acceptance_matrix_budget_and_dispositions():
    q, b, s = D[259], D[260], D[261]
    assert re.findall(r"^\| \*\*(M-\d+)\*\*", q, re.M) == [f"M-{i}" for i in range(1, 13)] and re.findall(r"^\| (VO-\d) ", q, re.M) == [f"VO-{i}" for i in range(1, 8)] and re.findall(r"^\| (PP-\d) ", q, re.M) == [f"PP-{i}" for i in range(1, 10)]
    crit = q[q.index("## 4. Mandatory criteria"):q.index("## 5. Verification obligations")]; assert not re.search(r"\bPP-\d", crit) and "**Stage 4 acceptance needs M-1 to M-12.**" in crit
    for t_ in ("**IND**", "**REL**", "**CMB**", "**STR**", "**CMP**", "**ARI**", "**DIF**", "| T-a |", "| T-b |", "| T-c |", "| T-d |", "**A reduced-size result is never cited at 64 x 64 without one of these routes.", "OF THE FAULTED PRODUCT", "is NOT reused and not retried"): assert t_ in q, t_
    assert 52 + 30 + 28 + 18 + 36 + 30 == 194 and 194 + 6 + 36 == 236 and "**mandatory planned** | **194** |" in b and "**proposed limit** | **236** |" in b
    alloc = dict(re.findall(r"^\| \*\*(MA-\d)\*\* \|.*\| ([\d,]+) \|$", b, re.M)); assert {k: int(v.replace(",", "")) for k, v in alloc.items()} == {"MA-1": 2520, "MA-2": 760, "MA-3": 750, "MA-4": 1040, "MA-5": 760, "MA-6": 1050, "MA-7": 1440, "MA-8": 570, "MA-9": 0}
    assert 2520 + 760 + 750 + 1040 + 760 + 1050 + 1440 + 570 == 8890 and 8890 + 1800 + 600 == 11290 and "**mandatory total** | **8,890** |" in b and "**proposed total** | **11,290** |" in b
    assert (8 * 30 + 8 * 60 + 2 * 900, 4 * 30 + 4 * 60 + 400, 5 * 30 + 5 * 60 + 300, 120 + 120 + 400 + 400, 5 * 30 + 5 * 60 + 600, 6 * 30 + 6 * 60 + 900, 3 * 30 + 3 * 60 + 300) == (2520, 760, 750, 1040, 1050, 1440, 570)
    for x in ("are NOT RELEASED", "Default maximum per check: **300 s.**", "at most 600 s; proposed", "| stop rule |", "the timed-out check again under any name", "**nothing is installed or run**", "| **RV-1 contract and arithmetic bound** |", "| **RV-2 properties and assumptions** |",
              "| **RV-3 evidence and concrete-engine correspondence** |", "SAME MODEL FAMILY", "model construction and elaboration"): assert x in b, x
    rows = re.findall(r"^\| (U-\d+) \|.*?\| \*\*(DECIDED[^*]*|DIRECTION[^*]*|NOT ADDRESSED[^*]*)", s, re.M); assert [u for u, _ in rows] == [f"U-{i}" for i in range(1, 19)]
    na = [u for u, v in rows if v.startswith("NOT ADDRESSED")]; assert na == ["U-2", "U-4", "U-8", "U-9", "U-12", "U-13", "U-17", "U-18"] and "it is NOT marked approved and stays open" in s
    assert sorted(set(int(i) for i in re.findall(r"^\| \*?\*?J-(\d+)\*?\*? \|", s, re.M))) == list(range(1, 22))
    for x in ("My proposal (automatic retirement) is REJECTED", "**same model family as the author;", "Not human sign-off", "**BLOCKING:**", "326 passed", "The excluded tests are not re-established", "Stage 4 implementation is NOT AUTHORIZED"): assert x in s, x
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 25.")[1]
    for x in ("**NOT AUTHORIZED; NOT STARTED.**", "**S4-SA** scale association", "**S4-FL** failed launch", "arithmetic limit 33,025 terms", "**IO-K** | OPEN", "IO-F1 to IO-F5", "OB-2, OB-3, OB-8; C1 to C3"): assert x in reg, x
