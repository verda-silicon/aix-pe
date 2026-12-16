"""Reference checker of the memory-region ownership contract, version 1 revision 3 (docs/60; spec/pe1_5/ownership_contract_v1_proposed.yaml).

Written from the contract, before any RTL of it exists (PE-1.5d step D1), and independent of the RTL: it is the scoreboard the unit bench and the
protocol scenarios compare the hardware with. It models the ownership and configuration logic of ONE L1 at the cycle level and nothing else: no
data, no banks, no channels. What a port's channels do reaches it as events.

    m = Own(entries, ports, cap, gw=4, cfgv=1)
    out = m.step(cfg={p: (lo, hi, manage)}, opening=[p], flush_start=[p], flush_done=[p], rd={p: (entry, gen, addr, words)}, wr={p: (...)},
                 ctl={p: (op, entry, lo, hi, writer, readers, gen)}, rd_end=[p], wr_end=[p], l1_reset=False)
    out: cfg {p: "ok" | "CONFIG"}, rd / wr {p: 0 accepted | code}, ctl {p: None not served this cycle | (code, state, gen)}

One call is one clock cycle. Every check reads the state at the START of the cycle (CT-1); the events are applied together at its end (CT-7).
Codes are those of docs/39 (4 RANGE) and of docs/60: 8 OWNER, 9 STATE, 10 TOKEN, 11 BOUNDS, 12 OVERLAP, 13 BUSY, 14 INUSE, 15 CONFIG; the lowest that
applies is reported. Word addresses and word counts (the byte-level checks of docs/39 are the port guard's and are not repeated here).
"""
FREE, WRITING, SEALED, RETIRING = "FREE", "WRITING", "SEALED", "RETIRING"
RANGE, OWNER, STATE, TOKEN, BOUNDS, OVERLAP, BUSY, INUSE, CONFIG = 4, 8, 9, 10, 11, 12, 13, 14, 15
ACQUIRE, SEAL, RELEASE, QUERY = "ACQUIRE", "SEAL", "RELEASE", "QUERY"


class Own:
    def __init__(self, entries, ports, cap, gw=4, cfgv=1):
        self.R, self.NP, self.CAP, self.GW, self.cfgv = entries, ports, cap, gw, cfgv
        self.reset()

    def reset(self):
        """L1 reset and power-on (RS-4, RS-7): every entry FREE, every generation zero, no pending or active configuration, no port open"""
        self.e = [dict(state=FREE, lo=0, hi=0, gen=0, mgr=0, wr=0, readers=set(), cr=[0] * self.NP, cw=[0] * self.NP) for _ in range(self.R)]
        self.pending = [None] * self.NP          # (lo, hi, manage) of the last valid update (CF-4)
        self.window = [None] * self.NP           # the active window of an open port (CF-5)
        self.open = [False] * self.NP
        self.flushing = [False] * self.NP
        self.rdq = [[] for _ in range(self.NP)]  # the entries of the outstanding read / write requests of a port, in acceptance order (they end in order)
        self.wrq = [[] for _ in range(self.NP)]
        self.rr = 0                              # round robin of the control arbiter (CT-2)

    # ---- configuration (CF-1 to CF-9)
    def cfg_valid(self, lo, hi):
        return 0 <= lo <= hi <= self.CAP

    def can_open(self, p):
        return (not self.cfgv) or self.pending[p] is not None

    # ---- the checks of one request (PM-1 to PM-3), against the start-of-cycle state
    def check(self, p, kind, entry, gen, addr, words):
        w = self.window[p]
        if not self.open[p] or w is None or addr < w[0] or addr + words > w[1]:
            return RANGE
        if not 0 <= entry < self.R:
            return STATE
        x = self.e[entry]
        if x["state"] == FREE:
            return STATE
        if kind == "W":
            if p != x["wr"]:
                return OWNER
            if x["state"] != WRITING:
                return STATE
        else:
            if not (p in x["readers"] or p == x["wr"]):
                return OWNER
            if not ((x["state"] == SEALED and p in x["readers"]) or (x["state"] == WRITING and p == x["wr"])):
                return STATE
        if gen != x["gen"]:
            return TOKEN
        if addr < x["lo"] or addr + words > x["hi"]:
            return BOUNDS
        return 0

    def check_ctl(self, p, op, entry, lo, hi, writer, readers, gen, wr_accepted):
        """-> code. wr_accepted: entries for which a write request is accepted in this cycle (CT-3)"""
        if not 0 <= entry < self.R:
            return STATE
        x = self.e[entry]
        if op == QUERY:
            return 0
        if op == ACQUIRE:
            if not (0 <= lo < hi <= self.CAP):
                return RANGE
            w = self.window[p]
            if not self.open[p] or w is None or not w[2] or not 0 <= writer < self.NP:      # revision 4 (docs/69): the writer must be a port
                return OWNER
            if any(y["state"] != FREE and y["lo"] < hi and lo < y["hi"] for y in self.e):
                return OVERLAP
            if x["state"] != FREE:
                return INUSE
            return 0
        if x["state"] == FREE:
            return STATE
        if op == SEAL:
            if p != x["wr"]:
                return OWNER
            if x["state"] != WRITING:
                return STATE
            if gen != x["gen"]:
                return TOKEN
            if sum(x["cw"]) or entry in wr_accepted:
                return BUSY
            return 0
        if op == RELEASE:
            if p != x["mgr"]:
                return OWNER
            if x["state"] not in (WRITING, SEALED):
                return STATE
            if gen != x["gen"]:
                return TOKEN
            return 0
        return STATE

    def step(self, cfg=None, opening=(), flush_start=(), flush_done=(), rd=None, wr=None, ctl=None, rd_end=(), wr_end=(), l1_reset=False):
        cfg, rd, wr, ctl = cfg or {}, rd or {}, wr or {}, ctl or {}
        out = dict(cfg={}, rd={}, wr={}, ctl={})
        if l1_reset:
            self.reset()
            return out
        # ---- checks, all against the state at the start of the cycle (CT-1)
        for p, (lo, hi, manage) in cfg.items():
            out["cfg"][p] = "ok" if (not self.cfgv or self.cfg_valid(lo, hi)) else "CONFIG"
        for p, (entry, gen, addr, words) in rd.items():
            out["rd"][p] = self.check(p, "R", entry, gen, addr, words)
        for p, (entry, gen, addr, words) in wr.items():
            out["wr"][p] = self.check(p, "W", entry, gen, addr, words)
        wr_acc = {wr[p][0] for p in wr if out["wr"][p] == 0}
        served = None
        for i in range(self.NP):                 # at most one control operation per cycle in the whole L1 (CT-2)
            p = (self.rr + i) % self.NP
            if p in ctl and self.open[p]:        # the control channel of a port that is not open is not served
                served = p; break
        for p in ctl:
            out["ctl"][p] = None
        code = None
        if served is not None:
            op, entry, lo, hi, writer, readers, gen = ctl[served]
            code = self.check_ctl(served, op, entry, lo, hi, writer, readers, gen, wr_acc)
            x = self.e[entry] if 0 <= entry < self.R else None
            out["ctl"][served] = (code, x["state"] if x else None, x["gen"] if x else None)
        # ---- the events of the cycle, applied together (CT-7)
        zero_at_start = [sum(x["cr"]) + sum(x["cw"]) == 0 for x in self.e]
        held_by_flush = [any(self.flushing[p] and (p in [q for q in range(self.NP) if x["cr"][q] or x["cw"][q]]) for p in range(self.NP)) for x in self.e]
        retire = set()
        for p in flush_start:                    # a flush or reset of a port: its regions retire (RS-3); its own requests are cancelled when the flush is done
            self.open[p] = False; self.flushing[p] = True
            for n, x in enumerate(self.e):
                if x["state"] in (WRITING, SEALED) and x["mgr"] == p:
                    retire.add(n)
        for p in rd:
            if out["rd"][p] == 0:
                self.e[rd[p][0]]["cr"][p] += 1; self.rdq[p].append(rd[p][0])
        for p in wr:
            if out["wr"][p] == 0:
                self.e[wr[p][0]]["cw"][p] += 1; self.wrq[p].append(wr[p][0])
        for p in rd_end:
            self.e[self.rdq[p].pop(0)]["cr"][p] -= 1
        for p in wr_end:
            self.e[self.wrq[p].pop(0)]["cw"][p] -= 1
        for p in flush_done:                     # FL-3: nothing of the port can still commit or return
            for x in self.e:
                x["cr"][p] = 0; x["cw"][p] = 0
            self.rdq[p] = []; self.wrq[p] = []; self.flushing[p] = False
        if served is not None:
            self.rr = (served + 1) % self.NP
            if code == 0:
                op, entry, lo, hi, writer, readers, gen = ctl[served]
                x = self.e[entry]
                if op == ACQUIRE:
                    x.update(state=WRITING, lo=lo, hi=hi, mgr=served, wr=writer, readers=set(readers))
                elif op == SEAL and entry not in retire:
                    x["state"] = SEALED
                elif op == RELEASE:
                    retire.add(entry)
        for n, x in enumerate(self.e):
            if n in retire:
                x["state"] = RETIRING
            elif x["state"] == RETIRING and zero_at_start[n] and not held_by_flush[n]:
                x.update(state=FREE, gen=(x["gen"] + 1) % (1 << self.GW), lo=0, hi=0, readers=set())
        for p, (lo, hi, manage) in cfg.items():
            if out["cfg"][p] == "ok":
                self.pending[p] = (lo, hi, manage)
        for p in opening:                        # CLOSED -> OPEN: the active window is latched from the pending configuration (CF-5)
            if self.can_open(p):
                self.open[p] = True; self.window[p] = self.pending[p] if self.cfgv else self.window[p]
        return out

    # ---- invariants of docs/60 (checked by the tests on every state reached)
    def invariants(self):
        live = [x for x in self.e if x["state"] != FREE]
        for i, a in enumerate(live):
            assert 0 <= a["lo"] < a["hi"] <= self.CAP, "OI-1"
            for b in live[i + 1:]:
                assert not (a["lo"] < b["hi"] and b["lo"] < a["hi"]), "OI-1"
        for x in self.e:
            assert all(c >= 0 for c in x["cr"] + x["cw"]), "OI-7"
            if x["state"] == FREE:
                assert sum(x["cr"]) + sum(x["cw"]) == 0, "OI-6 / OI-7"
            if x["state"] == SEALED:
                assert sum(x["cw"]) == 0, "OI-5"
        for p in range(self.NP):
            if self.open[p] and self.cfgv:
                lo, hi, _ = self.window[p]
                assert 0 <= lo <= hi <= self.CAP, "OI-8"
