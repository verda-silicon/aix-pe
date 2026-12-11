import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (ROOT, os.path.join(ROOT, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
HW4 = dict(L0NB=4, L0DEPTH=64, L0WB=8, L0MAP=0, L0MASKG=1, C=8, DMA=1, GVU=1, L0RLAT=1)
HW8 = dict(HW4, L0NB=8, L0DEPTH=32)
TARGET4 = dict(L0NB=4, L0DEPTH=1024, L0WB=64, L0MAP=0, L0MASKG=1, C=64, DMA=1, GVU=1, L0RLAT=1)
TARGET8 = dict(TARGET4, L0NB=8, L0DEPTH=512)
