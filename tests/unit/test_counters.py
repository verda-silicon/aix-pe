"""Counter catalog: well-formed, and no entry claims to be a hardware counter. That every counter of a real run has exactly one
definition is checked on the runs themselves (tests/integration/test_profiling.py, and tools/experiment.py refuses to write otherwise)."""
import os, re

import yaml

from conftest import ROOT

CAT = yaml.safe_load(open(os.path.join(ROOT, "sim", "profiling", "counters.yaml")))


def test_catalog_entries_are_complete_and_none_claims_a_hardware_counter():
    for c in CAT:
        assert set(c) == {"pattern", "group", "source", "unit", "definition"} and c["source"] in ("rtl-signal", "rtl-handshake", "probe", "harness")
        assert c["group"] in ("matrix", "operand", "memory", "result", "control", "vector")
        re.compile(c["pattern"])


def test_counter_names_in_the_harness_source_are_catalogued():
    src = open(os.path.join(ROOT, "sim", "cpp", "pe_sim.cpp")).read()
    for n in set(re.findall(r'CNT\("([a-z0-9_]+)"', src)):
        assert len([c for c in CAT if re.fullmatch(c["pattern"], n)]) == 1, n
