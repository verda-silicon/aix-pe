#!/usr/bin/env python3
"""Explicit stimulus stream of sim/sv/fwd/tb_fwd_det.sv (docs/20_pe1_1_engineering_closure.md).

    python3 tools/fwd_stimulus.py <out dir> [--tests 300] [--seed 1] [--c 8]   -> tests.hex rows.hex draws.hex stimulus.json

The generator state is explicit: a 64-bit SplitMix64 counter generator implemented here (no library generator, so the stream does not
depend on a Python or numpy version). stimulus.json records the seed, the sizes and the SHA-256 of each file and of the whole stream.
The per-test rules (sink mode t mod 5, forward configuration fixed every third test, an empty second stream every fourth) and the special
values of a row follow tb_fwd.sv; the values themselves are a new stream.
"""
import hashlib, json, os, sys

MAXROWS, NDRAW = 12, 262144
M = (1 << 64) - 1


class SplitMix64:
    def __init__(self, seed):
        self.s = seed & M

    def next(self):
        self.s = (self.s + 0x9E3779B97F4A7C15) & M
        z = self.s
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M
        return z ^ (z >> 31)

    def u32(self):
        return self.next() >> 32


def generate(out, tests=300, seed=1, C=8):
    os.makedirs(out, exist_ok=True)
    g = SplitMix64(seed)
    T, R = [], []
    for t in range(tests):
        op = g.u32() % 16
        if op & 3 == 3:
            op &= ~3
        if (op >> 2) & 3 == 3:
            op &= ~12
        bf = g.u32() % 4
        fwd = 2 if t % 3 == 0 else g.u32() % 4
        n0 = 1 + g.u32() % 12
        n1 = 0 if t % 4 == 1 else 1 + g.u32() % 12
        T.append(f"{(n1 << 12) | (n0 << 8) | (fwd << 6) | (bf << 4) | op:04x}")
        for p in range(2):
            for r in range(MAXROWS):
                w = []
                for j in range(C):
                    v, k = g.u32(), g.u32() % 12
                    v = {0: 0x7FC00001, 1: 0x80000000, 2: (v & 0xFFFF0000) | 0x8000, 3: (v & 0xFFFE0000) | 0x18000, 4: 0xFF800000}.get(k, v)
                    w.append(v)
                R.append("".join(f"{v:08x}" for v in reversed(w)))      # element 0 in the low bits
    D = [f"{g.u32():08x}" for _ in range(NDRAW)]
    files = {}
    for name, lines in (("tests.hex", T), ("rows.hex", R), ("draws.hex", D)):
        text = "\n".join(lines) + "\n"
        open(os.path.join(out, name), "w").write(text)
        files[name] = dict(sha256=hashlib.sha256(text.encode()).hexdigest(), records=len(lines))
    man = dict(format="aix-pe-fwd-stimulus", version=1, generator="tools/fwd_stimulus.py (SplitMix64, explicit state)", seed=seed, tests=tests, C=C, max_rows=MAXROWS, draws=NDRAW, files=files,
               stream_sha256=hashlib.sha256("".join(files[k]["sha256"] for k in sorted(files)).encode()).hexdigest())
    json.dump(man, open(os.path.join(out, "stimulus.json"), "w"), indent=1)
    return man


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    m = generate(a[0], opt("--tests", 300), opt("--seed", 1), opt("--c", 8))
    print(m["stream_sha256"])
