"""PE-2 final formal residue (docs/176): the RTLIL text editing of tools/pe2_fr.py on a constructed module, and the plan's limits. No solver, no Yosys."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools")]
import pe2_fr as F

CHK = lambda name, flavor, a: ['  attribute \\src "x.sv:1.1-1.2"', "  attribute \\keep 1", f"  cell $check {name}", f'    parameter \\FLAVOR "{flavor}"', "    connect \\TRG \\clk", "    connect \\EN 1'1", f"    connect \\A {a}", "  end"]
TEXT = "\n".join(["autoidx 5", "attribute \\top 1", "module \\m", "  wire input 1 \\clk", "  wire \\x", '  attribute \\src "y"', "  wire \\y"] + CHK("\\p0", "assert", "\\x") + CHK("$flatten\\dut.$a$1", "assert", "\\y") + CHK("\\a_env", "assume", "\\x") + CHK("\\c0", "cover", "\\y") +
                 ["  cell $not $n1", "    connect \\A \\x", "    connect \\Y \\y", "  end", "  connect \\x \\clk", "end", ""])


def test_cells_are_parsed_with_their_attributes_and_connections():
    it = [c for k, c in F.cells(TEXT) if k == "cell"]
    assert [c["name"] for c in it] == ["\\p0", "$flatten\\dut.$a$1", "\\a_env", "\\c0", "$n1"] and [c["flavor"] for c in it] == ["assert", "assert", "assume", "cover", None]
    assert it[0]["conn"] == {"TRG": "\\clk", "EN": "1'1", "A": "\\x"} and it[0]["lines"][0].startswith("  attribute") and len(it[4]["lines"]) == 4
    raw = [l for k, c in F.cells(TEXT) if k == "raw" for l in c]; assert '  attribute \\src "y"' in raw and "  wire \\y" in raw          # an attribute of a wire stays with the wire


def test_edit_drops_converts_and_inserts_and_touches_nothing_else():
    new, done = F.edit(TEXT, lambda c: {"\\p0": "keep", "$flatten\\dut.$a$1": "assume", "\\a_env": "keep", "\\c0": "drop"}[c["name"]], "  cell \\obs \\u\n    connect \\a \\x\n  end")
    assert done == {"keep": ["\\p0", "\\a_env"], "drop": ["\\c0"], "assume": ["$flatten\\dut.$a$1"]}
    it = {c["name"]: c for k, c in F.cells(new) if k == "cell"}
    assert "\\c0" not in it and it["$flatten\\dut.$a$1"]["flavor"] == "assume" and it["\\p0"]["flavor"] == "assert" and it["\\a_env"]["flavor"] == "assume" and "\\u" in it and "$n1" in it
    assert new.split("\n")[-2] == "end" and new.count("attribute \\keep 1") == 3                     # the dropped cell's attributes went with it; the inserted cell is inside the module
    old = [l for l in TEXT.split("\n")]; kept = [l for l in new.split("\n")]
    assert [l for l in kept if l not in old] == ['    parameter \\FLAVOR "assume"', "  cell \\obs \\u", "    connect \\a \\x"] or sorted(set(kept) - set(old)) == sorted({"  cell \\obs \\u", "    connect \\a \\x"})


def test_edit_refuses_to_convert_a_cover_and_more_than_one_module():
    import pytest
    with pytest.raises(AssertionError):
        F.edit(TEXT, lambda c: "assume" if c["name"] == "\\c0" else "keep")
    with pytest.raises(AssertionError):
        F.edit(TEXT + "module \\n\nend\n", lambda c: "keep")


def test_plan_limits_names_and_exclusions():
    P = F.plan(); names = [p["name"] for p in P]
    assert len(set(names)) == len(names) and max(p["timeout"] for p in P) <= 900 and F.BUDGET == dict(formal=3600)
    assert not [n for n in names if "d20" in n or n.startswith(("jlc_", "s1c_", "mxs_eq", "miter"))]                    # no depth-20 check, no monolithic job-length check, no repetition, no miter
    assert all(p["mode"] == "induction" and p["depth"] == 2 or p["mode"] != "induction" for p in P)                       # AM-1: induction at k = 2
    assert F.CFG["d4x4k4"][1] == dict(NC=2, NCB=1, CARB=0, NBW=1, TW=4) and F.CFG["c64x64k128"][1] == dict(NC=2, NCB=1, CARB=1, NBW=2, TW=8)
    rows = [p for p in P if p["kind"] == "jd" and p["size"] == "64x64k128" and p["mode"] == "induction" and p["group"].startswith("row")]
    assert len(rows) == 64 and all(p["expect"] == dict(asserts=192, assumes=135, covers=0) for p in rows)
    g0 = next(p for p in P if p["name"] == "jd_g0_ind_64x64k128"); assert g0["expect"]["asserts"] == 132 and 132 + 64 * 192 == 12420
