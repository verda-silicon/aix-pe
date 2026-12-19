"""Record checks of the Stage 4 release record (docs/267 to docs/270): committed text, integer arithmetic and read-only git; nothing is built or run."""
import hashlib, os, re, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
def rd(p):
    with open(os.path.join(ROOT, p)) as f: return f.read()
def git(*a, cwd=ROOT): return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True).stdout
D = {n: rd("docs/" + [f for f in os.listdir(os.path.join(ROOT, "docs")) if f.startswith(f"{n}_")][0]) for n in range(267, 271)}
ARCH, PIN, PATH = os.path.join(ROOT, "..", "aix-arch"), "4f6c7f9b39211b629b126df9b581c7b30c86da44", "docs/139-stage4-isolated-persistent-product-numerical-contract-r3-final.md"

def test_decision_recorded_before_the_reconciliation():
    assert git("diff", "--name-only", "7aed78a", "912a387").split() == ["docs/" + [f for f in os.listdir(os.path.join(ROOT, "docs")) if f.startswith("267_")][0]]
    for x in ("conditional on satisfaction of the release prerequisites in section 10", "Do not install or execute Yices 2.6.5", "236 simulation attempts", "11,290 solver-seconds", "Stop for Stage 4 acceptance review"): assert x in D[267], x

def test_pins_are_exact_and_the_architecture_repository_is_untouched():
    for x in (PIN, "b4fb8df870e08185f4ce5c568464a37252526d38", "2cd7c9f35f988603b56e39b691d8c198fa64bcf8e6f542c9c30700fdef51456c", "335 passed at `7aed78a`"): assert x in D[270], x
    assert git("rev-parse", PIN + ":" + PATH, cwd=ARCH).strip() == "b4fb8df870e08185f4ce5c568464a37252526d38" and git("status", "--short", "-uno", cwd=ARCH).strip() == ""
    blob = subprocess.run(["git", "show", PIN + ":" + PATH], cwd=ARCH, capture_output=True).stdout
    assert hashlib.sha256(blob).hexdigest() == "ca6a9a3bc8fa1ceaffcd98df7bea483c4a547751b9545d79951730f61b944311" and len(set(re.findall(rb"^\| (E4-\d+)\b", blob, re.M))) == 101
    assert hashlib.sha256(open(os.path.join(ROOT, "pe2/stage3/rtl/mx_stream_r.v"), "rb").read()).hexdigest().startswith("2cd7c9f3") and git("rev-parse", "pe1_5-conditional-closure^{commit}").startswith("be36f63")

def test_mapping_covers_every_clause_and_reports_no_difference():
    s = D[268]; tab = s[s.index("## 2. Complete clause-by-clause mapping"):s.index("## 3. Final dispositions")]
    ids = [int(m) for m in re.findall(r"^\| (\d+)(?: \(r3\))? \|", tab, re.M)]; assert sorted(ids) == list(range(1, 102)) and "≠ |" not in tab
    assert sorted(int(m) for m in re.findall(r"^\| (\d+) \(r3\) \|", tab, re.M)) == [6, 64, 65, 66, 67, 70, 95, 98] and "No clause differs" in tab
    assert [int(x) for x in re.findall(r"^\| CX-(\d+) ", s, re.M)] == list(range(1, 21)) and [int(x) for x in re.findall(r"^\| J-(\d+) ", s, re.M)] == list(range(1, 22))
    assert sorted(set(int(x) for x in re.findall(r"^\| \*\*AM-(\d+)\*\* \|", s, re.M))) == list(range(22, 31)) and "It is WITHDRAWN." in s and "Product state values in r3: IDLE, LIVE, FINAL, ERROR (unchanged)" in s
    for x in ("the engine has NO successor-block-index comparator", "**The numerical clauses are authoritative", "the starter's OWN configuration is EMPTY", "NOT ADDRESSED by the owner as such; NOT release-critical", "**Reading recorded:**"): assert x in s, x

def test_matrix_comparator_and_allocations():
    m = D[269]
    assert [f"S-{c}" for c in "abcdefghij"] == re.findall(r"^\| (S-[a-j]) \|", m, re.M) and re.findall(r"^\| (CK-\d+) \|", m, re.M).__len__() == 10 and sorted(set(re.findall(r"\*\*(MX-1[1-6])\*\*", m))) == [f"MX-{i}" for i in range(11, 17)]
    assert 52 + 30 + 28 + 18 + 36 + 30 + 12 == 206 and 206 + 6 + 24 == 236 and 2520 + 760 + 750 + 1040 + 760 + 1050 + 1440 + 570 == 8890 and 8890 + 1800 + 600 == 11290 and 32768 * 65025 * 2 ** 24 == 2 ** 55 - 511 * 2 ** 39
    for x in ("**All twelve mandatory criteria M-1 to M-12 of docs/259 are preserved", "Not a normative numerical model", "It does not import, translate or copy `mx_cell`, `win2f32`", "investigated before any affected claim is accepted", "not installed, not executed", "the exact deficit in solver-seconds is stated there BEFORE that campaign starts", "NOT approved"): assert x in m, x

def test_release_record_and_register():
    r = D[270]; rows = re.findall(r"^\| (\d+) \| .*?\| \*\*(MET[^*]*)\*\*", r, re.M); assert [int(a) for a, _ in rows] == list(range(1, 11))
    for x in ("Not human sign-off", "**FIXED: the state is WITHDRAWN.**", "This is the implementer's finding against the owner's stated conditions, not a new approval", "a second solver; toy-tool runs; Stage 5"): assert x in r, x
    reg = rd("docs/101_pe2_inherited_obligations.md").split("\n## 27.")[1]
    for x in ("**CONDITIONALLY AUTHORIZED by the owner", "**IO-K**", "NAMED ISSUER GUARANTEES", "OPEN, mandatory Stage 4 criteria"): assert x in reg, x
