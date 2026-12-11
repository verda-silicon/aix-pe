"""Names of the contract monitor channels, by index (the list of sim/include/protocol_monitor.hpp and of the monitor block of rtl/matrix_subsystem_top.sv)."""
import os, re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CHANNELS = re.findall(r'^\s*\{"(\w+)", "', open(os.path.join(ROOT, "sim", "include", "protocol_monitor.hpp")).read(), re.M)
assert len(CHANNELS) == 18
