"""One configuration and workload interface for every model of the PE (PE-1.5b; docs/54 section 6.3, docs/56 section 4.3; AC-52c).

    cfg = PEConfig.from_workload(w)          w: a workload of the format aix-pe-workload (tools/workload.py), as the RTL harness reads it

The analytical models (model/analytical/), the independent scheduling model (model/cycle/sched.py) and the planner (model/planner/) take their
hardware parameters, capacities, widths, limits and units from this class and from nowhere else; the RTL harness reads the same workload file. A
parameter that a workload does not name has the default of config/schema.yaml (the schema the RTL parameters are generated from), read here and
not copied. Options of the simulation (`sim.options`) have the defaults of the harness, listed once in OPTION_DEFAULTS with the place they come from.

Units. A WORD is an L0 word and an L1 word (`L0WB` bytes; docs/30). Widths are words per cycle; `bytes()` converts. A MAC is one useful
multiply-accumulate of the array (one element of one product term); the array's peak is R * C MACs per cycle.
"""
import hashlib, json, os

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_SCHEMA = None

# defaults of the harness options (sim/cpp/pe_sim.cpp, where each option is read); a workload that names an option overrides it
OPTION_DEFAULTS = dict(l1rmax=4, l1wmax=4, l1pr=0, l1pw=0, l1sw=4, l1srmax=4, l1swmax=4, l1spr=0, l1spw=0, l1s=0, l1cap=0, xsw=4, xson=0, xsper=0, xswmax=2, xsrmax=2, egrel=0)
ELEMENT_BYTES = 2      # an operand element is 16 bits (the data fields of the workload format: four hexadecimal digits per element)


def schema():
    global _SCHEMA
    if _SCHEMA is None:
        _SCHEMA = yaml.safe_load(open(os.path.join(ROOT, "config", "schema.yaml")))
    return _SCHEMA


def _hw(w):
    """the hardware parameters of a workload with the schema's defaults for those it does not name"""
    h = dict(w["hardware"])
    for k, s in schema()["rtl"].items():
        if k not in h and "default" in s:
            h[k] = s["default"]
    return h


class PEConfig:
    """the hardware point and the run-time limits of one experiment, in the units every model uses"""

    def __init__(self, hw, options):
        h, o = hw, dict(OPTION_DEFAULTS, **options)
        self.hw, self.options = h, o
        # ---- the array
        self.R, self.C, self.KMAX = h["R"], h["C"], h["KMAX"]
        self.peak_macs_per_cycle = self.R * self.C
        # ---- words
        self.word_bytes = h["L0WB"]
        # ---- L0
        self.l0_banks, self.l0_depth = h["L0NB"], h["L0DEPTH"]
        self.l0_words = self.l0_banks * self.l0_depth
        self.l0_ports_per_bank = 2 if h.get("L0TP", 1) else 1
        # ---- L1
        self.has_l1 = bool(h.get("L1"))
        self.l1_banks, self.l1_depth = h.get("L1NB", 1), h.get("L1DEPTH", 0)
        self.l1_words = self.l1_banks * self.l1_depth if self.has_l1 else 0
        self.l1_two_port = bool(h.get("L1TP", 1))                     # 1R1W banks; False: 1RW (one access per bank and cycle, shared by both directions and all ports)
        self.l1_read_latency = h.get("L1RLAT", 1)
        self.l1_ports = h.get("L1NP", 1)
        self.l1_read_lanes, self.l1_write_lanes = h.get("L1NLR", 4), h.get("L1NLW", 4)
        self.l1_read_outstanding, self.l1_write_outstanding = h.get("L1RQ", 4), h.get("L1WQ", 4)
        self.l1_reorder_store, self.l1_receive_fifo = h.get("L1RB", 16), h.get("L1WF", 16)
        self.l1_policy, self.l1_bound = h.get("L1POL", 1), h.get("L1BND", 16)
        self.l1_contract = h.get("L1CV", 1)
        # ---- the DMA links of the PE (L1 port 0): built width and run-time throttle, words per cycle
        self.dma_in_built, self.dma_out_built = h["INGNI"], h.get("DONO", 4)
        self.dma_in_width = min(o.get("l1iw", o.get("lkpw", h["INGNI"])), o.get("lkpw", h["INGNI"]), h["INGNI"])
        self.dma_out_width = min(o.get("l1ew", self.dma_out_built), self.dma_out_built)
        self.dma_in_descriptors = h.get("DIDQ", 4)                    # descriptors accepted and not reported
        self.dma_in_outstanding = min(o["l1rmax"], h.get("DIOQ", 1))  # L1 read requests of the PE outstanding
        self.dma_out_outstanding = o["l1wmax"]
        self.pe_read_level, self.pe_write_level = o["l1pr"], o["l1pw"]
        # ---- L1 port 1: the behavioural traffic source (option l1s) or the system-side agent of the capacity experiments (option l1cap)
        self.sys_traffic = bool(o["l1s"]) and self.l1_ports > 1
        self.sys_read_width = min(o.get("l1siw", h["INGNI"]), o["l1sw"])
        self.sys_write_width = min(o.get("l1sew", self.dma_out_built), o["l1sw"])
        self.sys_read_outstanding, self.sys_write_outstanding = o["l1srmax"], o["l1swmax"]
        self.sys_read_level, self.sys_write_level = o["l1spr"], o["l1spw"]
        self.capacity_mode = bool(o["l1cap"]) and self.l1_ports > 1
        self.ext_width, self.ext_on, self.ext_period = o["xsw"], o["xson"], o["xsper"]
        self.ext_write_outstanding, self.ext_read_outstanding = o["xswmax"], o["xsrmax"]
        self.release_by_source = bool(o["egrel"])

    @classmethod
    def from_workload(cls, w):
        return cls(_hw(w), w["sim"]["options"])

    # ---- units
    def bytes(self, words):
        return words * self.word_bytes

    @property
    def l1_bytes(self):
        return self.bytes(self.l1_words)

    @property
    def l0_bytes(self):
        return self.bytes(self.l0_words)

    def ext_duty(self):
        return 1.0 if not self.ext_period else self.ext_on / self.ext_period

    # ---- the L1 cycle model's parameter names (model/cycle/l1cyc.py), derived here once
    def l1cyc_hw(self):
        return dict(NB=self.l1_banks, DEPTH=self.l1_depth, TP=int(self.l1_two_port), RLAT=self.l1_read_latency, NP=self.l1_ports, NI=self.dma_in_built, NO=self.dma_out_built, NLR=self.l1_read_lanes, NLW=self.l1_write_lanes,
                    RQ=self.l1_read_outstanding, WQ=self.l1_write_outstanding, RB=self.l1_reorder_store, WF=self.l1_receive_fifo, POL=self.l1_policy, BND=self.l1_bound)

    def l1cyc_ports(self):
        p = {0: dict(iw=self.dma_in_width, ew=self.dma_out_width, rmax=self.dma_in_outstanding, wmax=self.dma_out_outstanding, pr=self.pe_read_level, pw=self.pe_write_level)}
        if self.l1_ports > 1:
            if self.capacity_mode:      # the agent reads (drains) and writes (refills) at the external width
                p[1] = dict(iw=min(self.ext_width, self.dma_in_built), ew=min(self.ext_width, self.dma_out_built), rmax=self.ext_read_outstanding, wmax=self.ext_write_outstanding, pr=self.sys_read_level, pw=self.sys_write_level)
            else:
                p[1] = dict(iw=self.sys_read_width, ew=self.sys_write_width, rmax=self.sys_read_outstanding, wmax=self.sys_write_outstanding, pr=self.sys_read_level, pw=self.sys_write_level)
        return p

    def summary(self):
        """the fields a comparison names (docs/56 section 4.3): one dictionary for reports"""
        return dict(array=f"{self.R}x{self.C}", word_bytes=self.word_bytes, l0_bytes=self.l0_bytes, l1_bytes=self.l1_bytes, l1_banks=self.l1_banks, l1_bank_ports="1R1W" if self.l1_two_port else "1RW", l1_read_latency=self.l1_read_latency,
                    l1_lanes=f"{self.l1_read_lanes}/{self.l1_write_lanes}", l1_outstanding=f"{self.l1_read_outstanding}/{self.l1_write_outstanding}", l1_stores=f"{self.l1_reorder_store}/{self.l1_receive_fifo}",
                    dma_in_bytes_per_cycle=self.bytes(self.dma_in_width), dma_out_bytes_per_cycle=self.bytes(self.dma_out_width), dma_in_outstanding=self.dma_in_outstanding,
                    external_bytes_per_cycle=self.bytes(self.ext_width) if self.capacity_mode else None, external_duty=self.ext_duty() if self.capacity_mode else None, external_period=self.ext_period if self.capacity_mode else None,
                    second_port=("capacity agent" if self.capacity_mode else "traffic source" if self.sys_traffic else "idle"))

    def digest(self):
        return hashlib.sha256(json.dumps(dict(hw=self.hw, options={k: v for k, v in self.options.items() if isinstance(v, int)}), sort_keys=True).encode()).hexdigest()[:16]


# ---------------------------------------------------------------- the workload as the models read it
class WorkloadView:
    """the parts of a workload every model needs, computed once: tiles with their operand beats and bytes, transfers, read-outs, logical objects"""

    def __init__(self, w):
        self.w = w
        self.cfg = PEConfig.from_workload(w)
        self.tiles = w["tiles"]
        self.beats = {}
        for s in w["operand_schedule"]:
            self.beats[(s["kind"], s["block"])] = self.beats.get((s["kind"], s["block"]), 0) + 1
        self.transfers = [d for d in w.get("dma", {}).get("transfers", [])]
        self.egress = w.get("egress", [])
        self.partitions = {}
        for t in self.tiles:
            self.partitions.setdefault(t["partition"], []).append(t["id"])
        self.vector_operations = len(w.get("vector", {}).get("operations", []))
        self.tiles_wait_for_vector = bool(w.get("vector", {}).get("tile_needs")) or any("after_vector_operation" in e for e in self.egress)
        self.hold = {}                      # tile -> the read-outs that must release its result region first
        for i, e in enumerate(self.egress):
            for u in e.get("hold_tiles", []):
                self.hold.setdefault(u, []).append(i)
        self.useful_macs = sum(t["m"] * t["k"] * t["n"] for t in self.tiles)

    def digest(self):
        return hashlib.sha256(json.dumps(self.w, separators=(",", ":")).encode()).hexdigest()[:16]

    # ---- bytes by kind (docs/56 section 4.1): weights are K x N operands (kind B), activations M x K operands (kind A)
    def operand_bytes_used(self):
        """bytes the tiles read from the L0, per kind: every tile reads its two blocks"""
        a = sum(t["m"] * t["k"] for t in self.tiles) * ELEMENT_BYTES
        b = sum(t["k"] * t["n"] for t in self.tiles) * ELEMENT_BYTES
        return dict(activation=a, weight=b)

    def transfer_words(self):
        """words the DMA-IN transfers move from the L1 to the L0, per kind (transfers of blocks that are in the L0 from the start excluded)"""
        r = dict(A=0, B=0)
        for d in self.transfers:
            if not d["initial"]:
                r[d["kind"]] += d["words"]
        return r

    def result_words(self):
        return sum(e["words"] for e in self.egress)
