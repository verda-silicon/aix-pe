"""Integrity of everything the tag pe1_5-conditional-closure protects (owner, docs/137 item 2).

The closure tests were narrowed with --diff-filter=MD when PE-2 began to ADD files (models, records, the Stage 1 observer harness). This test states
the protection directly and file by file, without relying on a diff filter: every file of the tag under a protected path has, in the working tree,
exactly the blob of the tag (so a modification, a deletion or a rename is detected), with two exceptions that the owner directed after the tag
(docs/96, commit 795486f), each pinned to that commit's blob. Additions are allowed only where PE-2 records and harnesses live."""
import os, re, subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TAG = "pe1_5-conditional-closure"
PROTECTED = ["rtl", "sim", "synth", "config", "spec", "legacy", "provenance", "formal", "model", "results", "docs/30_l1_memory_subsystem.md", "docs/39_l1_dma_contract_v3.md",
             "docs/60_pe1_5d_ownership_contract_proposed.md", "docs/93_pe1_5_ac70_amendment.md", "docs/95_pe1_5_conditional_closure.md", "tools/docker/verilator-5.020.Dockerfile", "Makefile"]
OWNER_DIRECTED = {"spec/pe1_5/proof_obligations.yaml": "795486f", "docs/95_pe1_5_conditional_closure.md": "795486f"}        # docs/96: OB-2 qualified; one erratum block
NO_ADDITIONS = ("rtl/", "sim/", "synth/", "config/", "spec/", "legacy/", "provenance/", "model/cycle/", "model/analytical/", "model/reference/", "model/planner/")
ADDITIONS_ALLOWED = ("formal/pe2_", "model/pe2/", "results/pe2", "results/pe1_5_docker/", "results/storage_cleanup/")                # storage_cleanup: the manifest of the cleanup the owner authorized (docs/149 item 7, docs/155)
git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def blobs(rev, paths):
    out = {}
    for l in git("ls-tree", "-r", rev, "--", *paths).splitlines():
        meta, name = l.split("\t"); out[name] = meta.split()[2]
    return out


def differing(tag_blobs, worktree_blob):
    """The protected files whose working-tree content is not the tag's (None = missing)."""
    return sorted(n for n, b in tag_blobs.items() if worktree_blob(n) != b)


def _wt(n):
    p = os.path.join(ROOT, n)
    if os.path.islink(p):
        return subprocess.run(["git", "hash-object", "--stdin"], input=os.readlink(p), cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return git("hash-object", "--", n).strip() if os.path.isfile(p) else None


def test_the_tag_is_where_it_was_accepted():
    assert git("rev-parse", "--short", TAG + "^{commit}").strip() == "be36f63"


def test_every_protected_file_of_the_tag_is_unmodified_and_present():
    at_tag = blobs(TAG, PROTECTED); assert len(at_tag) > 1300
    expected = dict(at_tag)
    for n, rev in OWNER_DIRECTED.items():
        expected[n] = blobs(rev, [n])[n]
    assert differing(expected, _wt) == []
    head = blobs("HEAD", PROTECTED)                                           # and the same in the commit, not only in the working tree
    assert sorted(n for n, b in expected.items() if head.get(n) != b) == []


def test_the_check_itself_detects_modification_deletion_and_rename():
    at_tag = blobs(TAG, ["rtl/matrix"]); victim = "rtl/matrix/mx_cell.v"; assert victim in at_tag
    assert differing(at_tag, _wt) == []
    assert differing(at_tag, lambda n: "0" * 40 if n == victim else _wt(n)) == [victim]          # modified
    assert differing(at_tag, lambda n: None if n == victim else _wt(n)) == [victim]              # deleted or renamed away


def test_additions_only_where_pe2_records_and_harnesses_live():
    at_tag = set(blobs(TAG, PROTECTED)); now = set(blobs("HEAD", PROTECTED)) | set(git("ls-files", "--others", "--exclude-standard", "--", *PROTECTED).split())
    added = sorted(now - at_tag)
    assert [n for n in added if n.startswith(NO_ADDITIONS)] == []
    assert [n for n in added if not n.startswith(ADDITIONS_ALLOWED)] == []


def test_production_defaults_are_those_of_the_tag():
    top = open(os.path.join(ROOT, "rtl", "matrix_subsystem_top.sv")).read()
    for p in ("L1CFGV", "L1OWN", "L1OWNRC", "L1OWNPR", "L1OWNRB", "SARSRR", "L1ORG", "SYSA"):
        assert re.search(r"parameter\s+" + p + r"\s*=\s*0\b", top), p
    for f, pat in (("rtl/matrix/mx_stream.v", r"parameter\s+W\s*=\s*48\b"), ("rtl/matrix/mx_cell.v", r"parameter\s+W\s*=\s*48\b"), ("rtl/matrix/win2f32.v", r"parameter\s+W\s*=\s*48\b")):
        assert re.search(pat, open(os.path.join(ROOT, f)).read()), f               # the accumulator width default is 48
