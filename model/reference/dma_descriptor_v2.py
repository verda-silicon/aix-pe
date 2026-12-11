"""DMA descriptor version 2 (spec/dma_descriptor_v2.yaml, docs/25_bidirectional_dma.md): pack, unpack, legality, and the ports a descriptor is
driven into. Version 1 (model/reference/memory_contract.py pack / unpack) is unchanged; a version-1 descriptor unpacks here to the same values."""
import os

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SPEC = yaml.safe_load(open(os.path.join(ROOT, "spec", "dma_descriptor_v2.yaml")))
FIELDS = {f["name"]: f for f in SPEC["fields"]}
V1 = dict(destination_address="l0_address", source_address="l1_address", reserved="last_word_bytes")      # version-1 field names -> version-2 names (same bits)


class DescriptorError(ValueError):
    pass


def pack(d):
    v = 0
    d = dict(d); d.setdefault("version", SPEC["version"])
    for n, f in FIELDS.items():
        x = d.get(n, 0)
        if not 0 <= x < (1 << f["width"]):
            raise DescriptorError(f"descriptor field {n} = {x} does not fit {f['width']} bits")
        if "legal" in f and x not in f["legal"]:
            raise DescriptorError(f"descriptor field {n} = {x}: only {f['legal']} is defined in version {SPEC['version']}")
        v |= x << f["lsb"]
    unknown = set(d) - set(FIELDS)
    if unknown:
        raise DescriptorError(f"unknown descriptor fields {sorted(unknown)}")
    return v


def unpack(v):
    d = {n: (v >> f["lsb"]) & ((1 << f["width"]) - 1) for n, f in FIELDS.items()}
    if d["version"] not in (1, 2):
        raise DescriptorError(f"descriptor version {d['version']}")
    if d["version"] == 1 and (d["transfer_direction"] or d["last_word_bytes"]):
        raise DescriptorError("a version-1 descriptor has direction 0 and no partial last word")
    return d


def check(d, hw):
    """legality against a hardware point (what the read-out engine refuses, and what the contract forbids the issuer): -> list of reasons"""
    NB, WB, DEPTH = hw["L0NB"], hw["L0WB"], hw["L0DEPTH"]
    R = []
    if d["transfer_length"] == 0:
        R.append("no words")
    if d["region_glg"] > NB.bit_length() - 1 or d["region_g0"] + (1 << d["region_glg"]) > NB:
        R.append("illegal region")
    elif ((d["l0_address"] + d["transfer_length"] - 1) >> d["region_glg"]) >= DEPTH:
        R.append("the run leaves L0")
    if d["last_word_bytes"] > WB:
        R.append("more valid bytes than a word has")
    if d["l1_address"] % WB and (d["transfer_direction"] == 1 or d["source_memory_space"] == 1):
        R.append("the L1 address is not a multiple of the L0 word size")
    return R


def ports(d):
    """the values of the engine's descriptor port for a descriptor, by direction"""
    if d["transfer_direction"] == 0:
        return dict(port="dt", dt_base=d["l0_address"], dt_words=d["transfer_length"], dt_glg=d["region_glg"], dt_g0=d["region_g0"], l1_read_address=d["l1_address"] if d["source_memory_space"] == 1 else None)
    return dict(port="ot", ot_base=d["l0_address"], ot_words=d["transfer_length"], ot_last=d["last_word_bytes"], ot_glg=d["region_glg"], ot_g0=d["region_g0"], ot_l1=d["l1_address"], ot_id=d["descriptor_id"])
