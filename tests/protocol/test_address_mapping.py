"""Memory addressing contract (spec/memory_contract.yaml address_spaces.L0; docs/15): the equations, their limits, and the same functions in
Python, C++ and SystemVerilog on the same vectors."""
import os, shutil, subprocess, tempfile

import pytest

from conftest import HW4, HW8, ROOT, TARGET4, TARGET8
from model.reference import memory_contract as MC


@pytest.mark.parametrize("hw", [HW4, HW8, TARGET4, TARGET8], ids=["4 banks", "8 banks", "target 4 banks", "target 8 banks"])
def test_bank_mapping_is_a_bijection_in_both_maps(hw):
    for m in (0, 1):
        h = dict(hw, L0MAP=m)
        seen = set()
        for w in range(MC.l0_words(h)):
            b, i = MC.l0_bank(w, h)
            assert 0 <= b < h["L0NB"] and 0 <= i < h["L0DEPTH"] and MC.l0_word(b, i, h) == w
            seen.add((b, i))
        assert len(seen) == MC.l0_words(h)
    assert MC.l0_bank(5, hw) == (5 % hw["L0NB"], 5 // hw["L0NB"])      # interleaved: consecutive words lie in consecutive banks


@pytest.mark.parametrize("hw", [HW4, HW8, TARGET4, TARGET8], ids=["4 banks", "8 banks", "target 4 banks", "target 8 banks"])
def test_region_mapping(hw):
    nb, lg = hw["L0NB"], hw["L0NB"].bit_length() - 1
    assert [MC.region_word(u, lg, 0, hw) for u in range(3 * nb)] == list(range(3 * nb))      # all banks from bank 0: the identity
    for glg in range(lg + 1):
        for g0 in range(0, nb - (1 << glg) + 1):
            ws = [MC.region_word(u, glg, g0, hw) for u in range((1 << glg) * hw["L0DEPTH"])]
            assert len(set(ws)) == len(ws) and {MC.l0_bank(w, hw)[0] for w in ws} == set(range(g0, g0 + (1 << glg)))      # exactly its banks, every word once
    with pytest.raises(MC.ContractError):
        MC.region_word(0, lg + 1, 0, hw)
    with pytest.raises(MC.ContractError):
        MC.region_word(0, lg, 1, hw)
    with pytest.raises(MC.ContractError):
        MC.region_word(hw["L0DEPTH"] * nb, lg, 0, hw)            # beyond the memory: illegal, not wrapped


def test_byte_addresses_alignment_and_masks():
    hw = dict(HW4, L0MASKG=2)
    assert MC.byte_address(8 * 5 + 3, hw) == (5, 3, 1)
    assert MC.check_transfer(16, 20, hw) == (2, 3, 4) and MC.mask_for(4, hw) == 0b11 and MC.mask_for(3, hw) == 0b11 and MC.mask_for(8, hw) == 0b1111
    with pytest.raises(MC.ContractError, match="not word aligned"):
        MC.check_transfer(17, 8, hw)                                # unaligned transfers are rejected, not split, not shifted
    with pytest.raises(MC.ContractError):
        MC.check_transfer(8 * 250, 8 * 10, hw)
    with pytest.raises(MC.ContractError):
        MC.l0_bank(MC.l0_words(hw), hw)


def vectors(path):
    L = []
    for hw in (HW4, HW8, TARGET4, TARGET8):
        for m in (0, 1):
            h = dict(hw, L0MAP=m)
            for w in sorted({0, 1, h["L0NB"] - 1, h["L0NB"], MC.l0_words(h) // 2 + 3, MC.l0_words(h) - 1}):
                b, i = MC.l0_bank(w, h); L.append(f"B {w} {h['L0NB']} {h['L0DEPTH']} {m} {b} {i}")
        lg = hw["L0NB"].bit_length() - 1
        for glg, g0 in ((lg, 0), (0, 1), (lg - 1, hw["L0NB"] // 2), (lg + 1, 0), (lg, 1)):
            for u in (0, 1, 7, hw["L0DEPTH"] * (1 << min(glg, lg)) - 1, hw["L0DEPTH"] * hw["L0NB"]):
                try:
                    w = MC.region_word(u, glg, g0, hw)
                except MC.ContractError:
                    w = -1
                L.append(f"R {u} {glg} {g0} {hw['L0NB']} {hw['L0DEPTH']} {w}")
        for a in (0, hw["L0WB"] - 1, hw["L0WB"], 1000):
            L.append(f"Y {a} {hw['L0WB']} {a // hw['L0WB']} {a % hw['L0WB']}")
    for d in (dict(transfer_length=64, destination_address=0, region_glg=2), dict(transfer_length=1, destination_address=0xABCDE, region_glg=3, region_g0=4, descriptor_id=7, dependency_id=3, completion_id=9, priority_or_criticality=2),
              dict(transfer_length=65535, destination_address=0xFFFFFF, descriptor_id=255, dependency_id=255, completion_id=255, priority_or_criticality=3, region_glg=15, region_g0=255)):
        v = MC.pack(d); u = MC.unpack(v)
        L.append(f"P {v:032x} {u['priority_or_criticality']} {u['region_glg']} {u['region_g0']} {u['transfer_length']} {u['destination_address']} {u['descriptor_id']} {u['dependency_id']} {u['completion_id']}")
    open(path, "w").write("\n".join(L) + "\n")
    return len(L)


def test_cpp_agrees_with_the_reference():
    d = tempfile.mkdtemp(); n = vectors(os.path.join(d, "v.txt"))
    subprocess.run(["c++", "-std=c++17", "-I", os.path.join(ROOT, "sim", "include").replace("/include", "/include"), os.path.join(ROOT, "tests", "protocol", "addr_test.cpp"), "-o", os.path.join(d, "t")], check=True,
                   env=dict(os.environ, CPATH=os.path.join(ROOT, "sim", "include")))
    r = subprocess.run([os.path.join(d, "t"), os.path.join(d, "v.txt")], capture_output=True, text=True)
    assert r.stdout.strip() == f"addr_test: {n} vectors, 0 mismatches", r.stdout


@pytest.mark.skipif(shutil.which("verilator") is None, reason="needs verilator")
def test_systemverilog_agrees_with_the_reference():
    d = tempfile.mkdtemp(); n = vectors(os.path.join(d, "v.txt"))
    r = subprocess.run(["verilator", "--binary", "--timing", "-Wno-fatal", "--Mdir", os.path.join(d, "o"), "--top-module", "tb_addr", os.path.join(ROOT, "rtl", "interfaces", "mem_contract_pkg.sv"),
                        os.path.join(ROOT, "sim", "sv", "protocol", "tb_addr.sv"), "-o", "sim", "-CFLAGS", "-std=gnu++20"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    o = subprocess.run([os.path.join(d, "o", "sim"), f"+vec={os.path.join(d, 'v.txt')}"], capture_output=True, text=True).stdout
    assert f"tb_addr: {n} vectors, 0 mismatches" in o, o
