#!/usr/bin/env python3
"""PE-2 Stage 3 VERIFICATION CODE: the directed bench (tb/pe2_s3/tb_s3.sv) for groups S-C, S-D, S-E of docs/227. Generates the script of a run, builds and runs the bench,
and compares every recorded row with the software model pe2-n2.0 evaluated with the same references (W 56, S 24). Called by tools/pe2_s3.py; every run is counted there."""
import hashlib, json, os, subprocess, sys, time
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [os.path.dirname(__file__), ROOT]
import vinfra as V, cprov as CP  # noqa: E402
from model.pe2 import numerics_n2 as N2, numerics_p41 as N1  # noqa: E402

TB = os.path.join(ROOT, "tb", "pe2_s3", "tb_s3.sv")
SIZES = {"8": (8, 8, 16), "16": (16, 16, 128), "64": (64, 64, 128)}
ENGP = {"H": dict(NBW=1, CARB=0), "C": dict(NBW=2, CARB=1)}
lg = lambda x: max(1, int(np.ceil(np.log2(x)))) + 1
EMPTY, OPEN, COMMITTED, INUSE, ANY = 0, 1, 2, 3, 9


class Gen:
    """a script and the expected observations of one run"""
    def __init__(self, size, cfg, seed):
        self.R, self.C, self.KMAX = SIZES[size]; self.H = self.R // 2; self.nbw = ENGP[cfg]["NBW"]; self.rng = np.random.default_rng(seed); self.L = []; self.exp = {}; self.none = set(); self.slk = {}; self.tag = 0; self.ctx = [0, 0]

    def ops(self, m, k, n, kind="mid"):
        r = self.rng; sh = lambda rows, cols: (rows, cols)
        def blk(rows, cols):
            e = r.integers(110, 150, (rows, cols)) if kind in ("mid", "special") else r.integers(1, 255, (rows, cols)) if kind == "wide" else r.integers(2, 40, (rows, cols))
            x = ((r.integers(0, 2, (rows, cols)) << 15) | (e << 7) | r.integers(0, 128, (rows, cols))).astype(np.uint16)
            if kind == "special":
                pool = np.array([0x0000, 0x8000, 0x0001, 0x007F, 0x7F80, 0xFF80, 0x7FC0, 0x7F7F, 0x0080], np.uint16); x = np.where(r.random((rows, cols)) < 0.08, r.choice(pool, (rows, cols)), x).astype(np.uint16)
            return x
        return blk(m, k), blk(k, n)

    def maxima(self, A, B):
        return N1.decode(A)[2].max(1), N1.decode(B)[2].max(0)

    def load(self, p, A, B, shared=False, ctx=None):
        """operands of a job of partition p into context ctx; -> (actx, bctx). Partition 1 reads buffer B1 unless shared"""
        c = self.ctx[p] if ctx is None else ctx; self.ctx[p] ^= 1; m, k = A.shape; n = B.shape[1]
        for i in range(m):
            self.L.append(f"A {c} {(self.H + i) if p == 1 else i} {k} " + " ".join(f"{int(v):04x}" for v in A[i]))
        if not (p == 1 and shared):
            Bp = np.zeros((k, self.C), np.uint16); Bp[:, :n] = B
            for k0 in range(0, k, self.nbw):
                nr = min(self.nbw, k - k0); self.L.append(f"B {1 if p == 1 else 0} {c} {k0} {nr} {1 if k0 == 0 else 0} " + " ".join(f"{int(v):04x}" for q in range(nr) for v in Bp[k0 + q]))
        return c, c

    def refs(self, p, ra, rb, commit=True, m=None, n=None):
        for i, v in enumerate(ra): self.L.append(f"W {p} 0 {i} {int(v)} 1")
        for j, v in enumerate(rb): self.L.append(f"W {p} 1 {j} {int(v)} 1")
        if commit: self.L.append(f"K {p} {len(ra) if m is None else m} {len(rb) if n is None else n} 1")

    def expect(self, A, B, ra, rb, tag, rows=True):
        m, k = A.shape; n = B.shape[1]; da = N1.decode(A); out = np.zeros((m, self.C), np.uint64)
        for j in range(n):
            db = N1.decode(np.tile(B[:, j], (m, 1))); r = N2.product_b(da, db, [(0, k)], None if ra is None else ra, None if rb is None else int(rb[j]), W=56, S=24, kmax=self.KMAX)
            assert r["outcome"] == N2.OK, r["outcome"]; out[:, j] = r["result"]
        if rows: self.exp[tag] = out
        else: self.none.add(tag)
        if ra is not None and rows:
            ma, mb = self.maxima(A, B); self.slk[tag] = (int((np.asarray(ra) - ma).max()), int((np.asarray(rb) - mb).max()))

    def start(self, p, uref, m, k, n, ac, bc, mode, exp=1, shared=0):
        self.tag += 1; self.L.append(f"S {p} {uref} {m} {k} {n} {ac} {bc} {shared} {mode} {self.tag} {exp}"); return self.tag

    def job(self, p, m, k, n, mode, t=None, kind="mid", bp=None, wait=True):
        """a complete legal job: load, references t above the maxima (None: no references), start, wait. -> tag"""
        A, B = self.ops(m, k, n, kind); ac, bc = self.load(p, A, B); ra = rb = None
        if t is not None:
            ma, mb = self.maxima(A, B); tt = (lambda x: self.rng.integers(0, 31, x.shape)) if t == "mix" else (lambda x: np.full(x.shape, 254)) if t == "max" else (lambda x: np.full(x.shape, t))
            ra, rb = np.minimum(254, ma + tt(ma)), np.minimum(254, mb + tt(mb)); self.refs(p, ra, rb)
        tag = self.start(p, 0 if t is None else 1, m, k, n, ac, bc, mode); self.expect(A, B, ra, rb, tag)
        if wait: self.L.append(f"Q {p} 0")
        return tag

    def text(self):
        return "\n".join(self.L + ["E"]) + "\n"


def shape(g, full=True, kmax=None):
    r = g.rng; return int(r.integers(1, (g.R if full else g.H) + 1)), int(r.integers(1, (kmax or g.KMAX) + 1)), int(r.integers(1, g.C + 1))


def gen_sc(profile, cfg):
    size, prof = profile.split("_", 1); g = Gen(size, cfg, int(hashlib.sha256((profile + cfg).encode()).hexdigest()[:8], 16)); split = prof.startswith("split"); prof = prof.replace("split_", "")
    t = "mix" if prof == "tmix" else "max" if prof == "tmax" else int(prof[1:]); njobs = 12 if size != "64" else 6; kinds = ["mid", "special", "wide", "low"]
    if size == "8": g.L.append("P 25")                                # backpressure in the small runs
    if split:
        g.job(0, *shape(g, False), 1)                               # a job without references changes the mode to SPLIT (a reference-using job cannot)
        for q in range(njobs // 2):
            J = []
            for p in (0, 1):
                m, k, n = shape(g, False); A, B = g.ops(m, k, n, kinds[(q + p) % 4]); ac, bc = g.load(p, A, B); ma, mb = g.maxima(A, B)
                ra, rb = np.minimum(254, ma + g.rng.integers(0, 31, ma.shape)), np.minimum(254, mb + g.rng.integers(0, 31, mb.shape)); g.refs(p, ra, rb); J.append((m, k, n, ac, bc, A, B, ra, rb))
            t0, t1 = g.tag + 1, g.tag + 2; g.tag += 2; a, b = J
            g.L.append(f"T 1 {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {t0} 1 {b[0]} {b[1]} {b[2]} {b[3]} {b[4]} 0 {t1}"); g.expect(a[5], a[6], a[7], a[8], t0); g.expect(b[5], b[6], b[7], b[8], t1)
            g.L += ["Q 0 3"]
    else:
        for q in range(njobs):
            m, k, n = shape(g) if q else (g.R, g.KMAX, g.C)            # the first job has the largest legal shape (k = KMAX)
            if q == 1: m, k, n = 1, 1, 1
            g.job(0, m, k, n, 0, t, kinds[q % 4])
    return g


def gen_sd(case, cfg):
    g = Gen("8", cfg, int(hashlib.sha256((case + cfg).encode()).hexdigest()[:8], 16)); L = g.L; R, C, H = g.R, g.C, g.H
    def legal(p=0, mode=0, t=1): return g.job(p, *shape(g, mode == 0), mode, t)
    def prep(p=0, m=None, k=None, n=None, full=True):
        m_, k_, n_ = shape(g, full); m, k, n = m or max(2, m_), k or k_, n or max(2, n_); A, B = g.ops(m, k, n); ac, bc = g.load(p, A, B); ma, mb = g.maxima(A, B); return m, k, n, A, B, ac, bc, ma + 1, mb + 1
    if case.startswith("ir1_"):
        m, k, n, A, B, ac, bc, ra, rb = prep(); ma, mb = g.maxima(A, B)
        if "row" in case: i = 0 if case.endswith("first") else m - 1; ra[i] = ma[i] - 1
        else: j = 0 if case.endswith("first") else n - 1; rb[j] = mb[j] - 1
        g.refs(0, ra, rb); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.none.add(tag); L += ["Q 0 1", f"G {EMPTY} {ANY}"]; legal()
    elif case == "ir2_illegal_value":
        m, k, n, A, B, ac, bc, ra, rb = prep()
        L += ["W 0 0 0 0 0", "W 0 0 0 255 0", f"G {EMPTY} {ANY}", "W 0 1 0 0 0", "W 0 1 0 255 0", f"G {EMPTY} {ANY}"]; g.refs(0, ra, rb); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0"]; legal()
    elif case == "ir3_missing":
        m, k, n, A, B, ac, bc, ra, rb = prep(); tag = g.start(0, 1, m, k, n, ac, bc, 0, exp=0); g.none.add(tag)
        for i in range(m - 1): L.append(f"W 0 0 {i} {int(ra[i])} 1")
        for j in range(n): L.append(f"W 0 1 {j} {int(rb[j])} 1")
        L += [f"K 0 {m} {n} 0", f"G {OPEN} {ANY}", f"W 0 0 {m - 1} {int(ra[m - 1])} 1", "L 0 1", f"G {EMPTY} {ANY}"]
        for i in range(m): L.append(f"W 0 0 {i} {int(ra[i])} 1")
        for j in range(n - 1): L.append(f"W 0 1 {j} {int(rb[j])} 1")
        L += [f"K 0 {m} {n} 0", f"W 0 1 {n - 1} {int(rb[n - 1])} 1", f"K 0 {m} {n} 1"]; tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0"]; legal()
    elif case == "ir4_wrong_length":
        m, k, n, A, B, ac, bc, ra, rb = prep(m=3, n=3); g.refs(0, ra, rb, commit=False)
        L += [f"W 0 0 {m} 120 1", f"K 0 {m} {n} 0", f"G {OPEN} {ANY}", f"W 0 0 {R} 120 0", f"W 0 1 {C} 120 0", "L 0 1"]; g.refs(0, ra, rb, commit=False); L += [f"W 0 1 {n} 120 1", f"K 0 {m} {n} 0", f"K 0 {m} {n + 1} 1", "L 0 1"]
        g.refs(0, ra, rb); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0"]; legal()
    elif case == "ir5_duplicate":
        m, k, n, A, B, ac, bc, ra, rb = prep()
        L += [f"W 0 0 0 {int(ra[0])} 1", f"W 0 0 0 {int(ra[0])} 0", f"W 0 0 0 {int(ra[0]) + 7} 0", f"G {OPEN} {ANY}", f"W 0 1 0 {int(rb[0])} 1", f"W 0 1 0 {int(rb[0]) + 9} 0"]
        for i in range(1, m): L.append(f"W 0 0 {i} {int(ra[i])} 1")
        for j in range(1, n): L.append(f"W 0 1 {j} {int(rb[j])} 1")
        L.append(f"K 0 {m} {n} 1"); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0"]; legal()      # the result is the one for the FIRST values
    elif case == "ir6_invalid_index":
        L += [f"W 0 0 {R} 120 0", f"W 0 1 {C} 120 0", "W 1 0 0 120 0", "W 1 1 0 120 0", f"G {EMPTY} {EMPTY}", f"W 0 0 {R - 1} 120 1", "L 0 1"]; g.job(0, *shape(g, False), 1)      # to SPLIT
        L += [f"W 0 0 {H} 120 0", f"W 1 0 {H} 120 0", f"W 0 0 {H - 1} 120 1", f"W 1 0 {H - 1} 120 1", f"G {OPEN} {OPEN}", "L 0 1", "L 1 1"]; legal(1, 1); legal(0, 1)
    elif case == "ir7_partial":
        m, k, n, A, B, ac, bc, ra, rb = prep(); L.append(f"W 0 0 0 {int(ra[0])} 1"); t1 = g.start(0, 1, m, k, n, ac, bc, 0, exp=0); t2 = g.start(0, 0, m, k, n, ac, bc, 0, exp=0); g.none |= {t1, t2}
        L += ["D 300", f"G {OPEN} {ANY}"]
        for i in range(1, m): L.append(f"W 0 0 {i} {int(ra[i])} 1")
        for j in range(n): L.append(f"W 0 1 {j} {int(rb[j])} 1")
        L.append(f"K 0 {m} {n} 1"); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0"]; legal()
    elif case == "ir8_in_use":
        m, k, n, A, B, ac, bc, ra, rb = prep(); g.refs(0, ra, rb); L.append("P 100"); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag)
        L += ["D 60", f"G {INUSE} {ANY}", "W 0 0 0 200 0", f"W 0 0 {m} 200 0", f"K 0 {m} {n} 0", "L 0 0", f"G {INUSE} {ANY}", "P 0", "Q 0 0", f"G {EMPTY} {ANY}"]; legal()
    elif case == "ir9_reconfiguration":
        m, k, n, A, B, ac, bc, ra, rb = prep(); g.refs(0, ra + 5, rb + 5); L += [f"G {COMMITTED} {ANY}", "W 0 0 0 100 0", f"K 0 {m} {n} 0", "L 0 1", f"G {EMPTY} {ANY}"]; g.refs(0, ra, rb)
        tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0", f"G {EMPTY} {ANY}"]; legal(t=3); legal(t=None)
    elif case == "ir10_mode_change":
        m, k, n, A, B, ac, bc, ra, rb = prep(full=False); g.refs(0, ra, rb); t1 = g.start(0, 0, m, k, n, ac, bc, 1, exp=0); t2 = g.start(0, 1, m, k, n, ac, bc, 1, exp=0); g.none |= {t1, t2}
        L += [f"G {COMMITTED} {ANY}", "L 0 1"]; tag = g.start(0, 0, m, k, n, ac, bc, 1); g.expect(A, B, None, None, tag); L += ["Q 0 0"]            # the mode is now SPLIT
        m1, k1, n1, A1, B1, ac1, bc1, ra1, rb1 = prep(p=1, full=False); g.refs(1, ra1, rb1); L.append(f"G {EMPTY} {COMMITTED}")
        m2, k2, n2, A2, B2, ac2, bc2, _, _ = prep(p=0, full=True); tag = g.start(0, 0, m2, k2, n2, ac2, bc2, 0); g.expect(A2, B2, None, None, tag)      # a FULL job without references: the mode changes, every configuration is emptied
        L += ["Q 0 0", f"G {EMPTY} {EMPTY}"]; legal()
    elif case.startswith("ir11_reset_"):
        m, k, n, A, B, ac, bc, ra, rb = prep(k=g.KMAX); st = case.split("_")[-1] if not case.endswith("in_use") else "in_use"
        if st == "open": L += [f"W 0 0 0 {int(ra[0])} 1", f"G {OPEN} {ANY}", "R"]
        elif st == "committed": g.refs(0, ra, rb); L += [f"G {COMMITTED} {ANY}", "R"]
        else: g.refs(0, ra, rb); L.append("P 100"); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.none.add(tag); L += ["D 12", f"G {INUSE} {ANY}", "R", "P 0"]
        L.append(f"G {EMPTY} {EMPTY}"); tag = g.start(0, 1, m, k, n, ac, bc, 0, exp=0); g.none.add(tag); g.ctx = [0, 0]; legal(); legal(t=None)
    elif case == "ir13_abort_idle":
        m, k, n, A, B, ac, bc, ra, rb = prep(); L += [f"W 0 0 0 {int(ra[0])} 1", "X 0", f"G {EMPTY} {ANY}"]; g.refs(0, ra, rb); L += [f"G {COMMITTED} {ANY}", "X 0", f"G {EMPTY} {ANY}"]
        tag = g.start(0, 1, m, k, n, ac, bc, 0, exp=0); g.none.add(tag); legal()
    elif case == "ir13_abort_in_use":
        for delay in (2, 40):                                       # while the job is still being fed; and when its rows are final and held back
            m, k, n, A, B, ac, bc, ra, rb = prep(k=g.KMAX); g.refs(0, ra, rb); L.append("P 100"); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.none.add(tag)
            L += [f"D {delay}", f"G {INUSE} {ANY}", "X 0", f"G {EMPTY} {ANY}", "P 0", "Q 0 3"]; legal()
    elif case == "ir13_abort_other_partition":
        g.job(0, *shape(g, False), 1); J = []
        for p in (0, 1):
            m, k, n, A, B, ac, bc, ra, rb = prep(p=p, k=g.KMAX, full=False); g.refs(p, ra, rb); J.append((m, k, n, ac, bc, A, B, ra, rb))
        t0, t1 = g.tag + 1, g.tag + 2; g.tag += 2; a, b = J; L.append("P 100")
        L.append(f"T 1 {a[0]} {a[1]} {a[2]} {a[3]} {a[4]} {t0} 1 {b[0]} {b[1]} {b[2]} {b[3]} {b[4]} 0 {t1}"); g.none.add(t0); g.expect(b[5], b[6], b[7], b[8], t1)
        L += ["D 40", f"G {INUSE} {INUSE}", "X 0", f"G {EMPTY} {INUSE}", "P 0", "Q 1 0", "Q 0 3", f"G {EMPTY} {EMPTY}"]; legal(0, 1); legal(1, 1)
    elif case == "ir14_start_without_references_while_configured":
        m, k, n, A, B, ac, bc, ra, rb = prep(); L.append(f"W 0 0 0 {int(ra[0])} 1"); t1 = g.start(0, 0, m, k, n, ac, bc, 0, exp=0); L.append("L 0 1"); g.refs(0, ra, rb); t2 = g.start(0, 0, m, k, n, ac, bc, 0, exp=0); g.none |= {t1, t2}
        L.append(f"G {COMMITTED} {ANY}"); tag = g.start(0, 1, m, k, n, ac, bc, 0); g.expect(A, B, ra, rb, tag); L += ["Q 0 0"]; legal(t=None)
    else:
        raise KeyError(case)
    return g


def gen_se(case, cfg):
    g = Gen("8", cfg, 5); m, k, n = 3, 5, 4; A, B = g.ops(m, k, n); ac, bc = g.load(0, A, B)
    mm, kk, nn = {"k_zero": (m, 0, n), "k_above_kmax": (m, g.KMAX + 1, n), "m_out_of_range": (g.R + 1, k, n), "n_out_of_range": (m, k, g.C + 1)}[case]
    g.tag += 1; g.L += [f"S 0 0 {mm} {kk} {nn} {ac} {bc} 0 0 {g.tag} 1", "D 2000"]; g.observe = True
    return g


def check(g, log):
    """-> (findings, summary) from the bench's log"""
    f = []; rows = {}; ev = {"DONE": 0, "LCFAIL": 0, "ABTDONE": 0, "STREFUSED": 0, "RESET": 0, "ABORT": 0, "ERROR": 0}; slk = []; starts = {}; cf = 0
    for l in open(log):
        w = l.split()
        if not w: continue
        if w[0] == "ROW": rows.setdefault(int(w[3]), []).append((int(w[4]), int(w[5]), [int(x, 16) for x in w[6:]]))
        elif w[0] == "SLK": slk.append((int(w[3]), int(w[4])))
        elif w[0] == "START": starts[int(w[3])] = int(w[4])
        elif w[0] == "CF": cf += 1
        elif w[0] == "ERROR": ev["ERROR"] += 1; f.append("bench: " + " ".join(w[1:])[:160])
        elif w[0] in ev: ev[w[0]] += 1
    for tag, exp in g.exp.items():
        got = rows.get(tag)
        if got is None: f.append(f"job {tag}: no row, {len(exp)} expected"); continue
        if [r[0] for r in got] != list(range(len(exp))) or [r[1] for r in got] != [0] * (len(exp) - 1) + [1]: f.append(f"job {tag}: row order or last flag {[(r[0], r[1]) for r in got][:6]}")
        bad = [(r[0], j) for r in got if r[0] < len(exp) for j in range(g.C) if r[2][j] != int(exp[r[0]][j])]
        if bad: f.append(f"job {tag}: {len(bad)} result words differ from pe2-n2.0, first at row {bad[0][0]} column {bad[0][1]}")
    for tag in g.none:
        if tag in rows: f.append(f"job {tag}: {len(rows[tag])} rows of a job that must produce none")
    extra = set(rows) - set(g.exp) - g.none
    if extra: f.append(f"rows with unexpected tags {sorted(extra)[:5]}")
    want = sorted(g.slk.values()); 
    if sorted(slk)[:len(slk)] != want and not g.none:               # every launched reference-using job reports its slack (runs with stopped jobs report fewer; compared as a multiset when none was stopped)
        f.append(f"slack reports {sorted(slk)[:4]} differ from the generated slack {want[:4]}")
    return f, dict(jobs_with_rows=len(rows), expected=len(g.exp), expected_none=len(g.none), events=ev, configuration_actions=cf, slack_reports=len(slk), max_slack=max([max(s) for s in slk], default=0))


def run(led, p, name):
    import pe2_s3 as T
    cfg = p["config"]; grp = p["group"]
    g = gen_sc(p["profile"], cfg) if grp == "S-C" else gen_sd(p["case"], cfg) if grp == "S-D" else gen_se(p["case"], cfg)
    par = dict(R=g.R, C=g.C, KMAX=g.KMAX, RW=lg(g.R), CW=lg(g.C), KW=lg(g.KMAX), TW=10, W=56, NCB=1, **ENGP[cfg]); tag = f"dir_{cfg.lower()}_{g.R}x{g.C}x{g.KMAX}"
    src, deriv = T.variant("dir", 56); work = os.path.join(T.BUILD, "directed", tag); os.makedirs(work, exist_ok=True); script = os.path.join(work, name + ".script"); open(script, "w").write(g.text())
    srcs = [TB, src, T.ENGR, T.MON, os.path.join(V.SNAP, "rtl/matrix/mx_cell.v"), os.path.join(V.SNAP, "rtl/matrix/win2f32.v"), os.path.join(ROOT, "tools/pe2_s3_directed.py"), os.path.join(ROOT, "tools/pe2_s3.py"),
            os.path.join(ROOT, "model/pe2/numerics_n2.py"), os.path.join(ROOT, "model/pe2/numerics_p41.py"), os.path.join(ROOT, CP.MAP_FILE_S3)]
    m = V.manifest(T.STAGE, "sim__" + name, srcs, dict(group=grp, baseline=cfg, parameters=par, case=p.get("case") or p.get("profile"), script_sha256=V.sha(script), engine_source=deriv, checker=N2.VERSION),
                   f"python3 tools/pe2_s3.py sim {name}", out=os.path.join(T.RES, "manifests"))
    base = ["--timing", "-Wno-fatal", "-Wno-WIDTH", "-Wno-UNOPTFLAT", "-Wno-UNUSED", "-Wno-CASEINCOMPLETE", "-Wno-MULTIDRIVEN", "-Wno-BLKSEQ"] + [f"-G{a}={b}" for a, b in par.items()] + ["--top-module", "tb_s3", TB, src, os.path.join(V.SNAP, "rtl/matrix/mx_cell.v"), os.path.join(V.SNAP, "rtl/matrix/win2f32.v")]
    mdir = os.path.join(T.BUILD, "obj", "obj_" + tag); exe = os.path.join(mdir, "sim"); stamp = os.path.join(mdir, "stamp"); key = CP.H([V.sha(s) for s in (TB, src, T.MON)] + [par])
    def plan(lab, h, extra=None):
        return led.plan("sim", m["key"], 1, dict(name=name, group=grp, manifest=m["name"], config_label=lab, config_hash=h, baseline=cfg, W=56, design=p["design"], tool_version=CP.VERSION, **(extra or {})))
    try:
        memo = os.path.join(T.BUILD, "readback", tag + ".json"); os.makedirs(os.path.dirname(memo), exist_ok=True)
        if os.path.exists(memo) and json.load(open(memo))["key"] == key:
            rb = json.load(open(memo))["rb"]
        else:
            tree = os.path.join(work, "tree.json"); CP.resolved_verilator(base + ["--Mdir", os.path.join(work, "rb_obj")], ROOT, tree); rb = CP.parse_verilator_tree(tree, gparam_only=True); os.remove(tree)
            rb = {k: rb[k] for k in ("mx_stream_r", "mx_cell", "win2f32") if k in rb}; json.dump(dict(key=key, rb=rb), open(memo, "w"))
        cand = CP.candidate(map_file=CP.MAP_FILE_S3); cv = cand["values"]["mx_stream_r"]; res = rb["mx_stream_r"][0]; dd = {}; it = {}
        for q in ("R", "C", "KMAX", "RW", "CW", "KW", "AW"):
            if res[q] != cv[q]: dd[q] = f"declared reduced size of the directed run ({g.R} x {g.C}, KMAX {g.KMAX})"
        for q in res: it[q] = ("harness", "set by the directed bench") if q in par else it.get(q, None) or ("default", "")
        it = {q: v for q, v in it.items() if v[0] == "harness"}
        if cfg == "H": dd["CARB"] = T.BASE_H; dd["NBW"] = T.BASE_H
        dd["W"] = "the stage's width W = 56 (B56); the candidate and production default is W = 48"
        recs = [CP.consistency("mx_stream_r", res, it, CP.declared_parameters(T.ENGR, "mx_stream_r"), cand, dd)]
        for mod, fn in (("mx_cell", "mx_cell.v"), ("win2f32", "win2f32.v")):
            for v in rb.get(mod, []): recs.append(CP.consistency(mod, v, {"W": ("harness", "passed by the engine")}, CP.declared_parameters(os.path.join(V.SNAP, "rtl/matrix", fn), mod), cand, {"W": dd["W"]}))
        h, lab = CP.combine(recs)
    except CP.Refused as e:
        rid = plan("REFUSED", "-"); led.result(rid, m["key"], "REFUSED: CONFIGURATION", 1, dict(name=name, reasons=str(e)[-900:])); return "REFUSED: CONFIGURATION", str(e)[-400:]
    except Exception as e:
        rid = plan("NONE: no read-back", "-"); led.result(rid, m["key"], "ERROR", 1, dict(name=name, error=f"{type(e).__name__}: {e}"[-1500:])); return "ERROR", str(e)[-1200:]
    rid = plan(lab, h, dict(read_back=dict(engine=res)))
    if not (os.path.exists(exe) and os.path.exists(stamp) and open(stamp).read() == key):
        r = subprocess.run(["verilator", "--binary", "-j", "0", "-CFLAGS", "-std=gnu++20"] + base + ["--Mdir", mdir, "-o", "sim"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            led.result(rid, m["key"], "ERROR", 1, dict(name=name, error="BUILD: " + (r.stdout + r.stderr)[-2500:])); return "ERROR", "BUILD: " + (r.stdout + r.stderr)[-1500:]
        open(stamp, "w").write(key)
    pfx = os.path.join(work, name); t0 = time.time(); r = subprocess.run([exe, f"+script={script}", f"+out={pfx}"], cwd=ROOT, capture_output=True, text=True); wall = round(time.time() - t0, 2)
    obs = {a: int(b) for a, b in (l.split() for l in open(pfx + ".obs") if l.strip())} if os.path.exists(pfx + ".obs") else {}
    if not os.path.exists(pfx + ".log"):
        led.result(rid, m["key"], "ERROR", 1, dict(name=name, error="no log: " + (r.stdout + r.stderr)[-1500:])); return "ERROR", (r.stdout + r.stderr)[-800:]
    f, summ = check(g, pfx + ".log"); ok = "RESULT: PASS" in r.stdout
    if grp == "S-E":
        out = "OBSERVED"                                            # no pass criterion (docs/227): what the engine did with an illegal shape
    else:
        if not ok: f.append("bench: " + (r.stdout.strip().splitlines() or ["no result line"])[-1][:200])
        if obs.get("mon_negdef") or obs.get("mon_accdom"): f.append(f"monitor: negative deficit {obs.get('mon_negdef')}, accumulator outside the 48-bit domain {obs.get('mon_accdom')}")
        out = "PASS" if not f else "FAIL"
    led.result(rid, m["key"], out, 1, dict(name=name, findings=f[:12], summary=summ, obs=obs, wall=wall, script_sha256=V.sha(script), log_sha256=V.sha(pfx + ".log"), bench_result=(r.stdout.strip().splitlines() or [""])[-1][:120]))
    return out, "; ".join(f[:4]) + f" {json.dumps(summ)[:400]} obs {json.dumps({k: v for k, v in obs.items() if v})[:400]}"
