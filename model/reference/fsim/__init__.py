"""AIX v2 functional ISA simulator (docs/45): the architectural reference for RTL verification and compiler work.

    rvv      a RISC-V vector subset decoded from the ratified RVV 1.0 encodings (plus the BF16 extensions) over architectural
             state: x / f registers, v0-v31 (VLEN parameter), vl, vtype, memory
    machine  the AIX machine: tiles (TA / TB / TC / TV), semaphores, asynchronous queues with a randomizable scheduler,
             native macro-instructions (LOAD / STORE / MMA with epilogue / VRUN), ownership tracking that turns an
             unsynchronized read into a fault, and the bit-exact fixed-window matrix numerics shared with the RTL
FUNCTIONALLY_SIMULATED. It is not a compliance-tested RISC-V implementation: the RVV subset is checked against an independent
NumPy oracle (tests/test_fsim.py), not against Spike or the architectural test suite.
"""
from .rvv import RVV, asm
from .machine import Machine, Macro, Fault

__all__ = ["RVV", "asm", "Machine", "Macro", "Fault"]
