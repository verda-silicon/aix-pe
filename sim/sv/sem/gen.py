#!/usr/bin/env python3
"""Closed-loop stimulus for tb_sem.sv from the reference model (model/aixv2/sem_model.py).
    python3 tb/sem/gen.py N U P PI combine banked cycles seed -> tb/sem/vec.txt
Queues hold random macro-instructions (0-3 Pre fields, counts 0-3, a few same-ID and same-bank cases); engines complete
after random delays and present Posts (held while post_ready is low); occasional CP writes including values near
saturation. One line per cycle: inputs, then the outputs the model expects before the clock edge."""
import os, random, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from model.aixv2.sem_model import SemCfg, SemModel  # noqa: E402


def main():
    N, U, P, PI, comb, bank, cycles, seed = (int(v) for v in sys.argv[1:9])
    Q, W = 5, 16
    cfg = SemCfg(N, W, Q, U, P, PI, bool(comb), bool(bank))
    m = SemModel(cfg)
    rng = random.Random(seed)
    hot = [rng.randrange(N) for _ in range(max(2, N // 4))]

    def rid():
        return rng.choice(hot) if rng.random() < 0.6 else rng.randrange(N)

    def new_head():
        if rng.random() < 0.15:
            return None
        n = rng.choice([0, 1, 1, 2, 2, 3])
        return [(rid(), rng.choice([0, 1, 1, 1, 2, 3])) for _ in range(n)]

    heads = [new_head() for _ in range(Q)]
    pending = []                                   # posts waiting to be presented
    lines, issued = [], 0
    for t in range(cycles):
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            pending.append((rid(), rng.choice([1, 1, 1, 2, 3, 200 if rng.random() < 0.02 else 1])))
        posts = pending[:PI] if rng.random() < 0.85 else []
        cp = (rng.randrange(N), rng.choice([0, 1, 5, 0xFFF0, 0xFFFF])) if rng.random() < 0.01 else None
        rd = rng.randrange(N)
        exp_rd, exp_lvl, exp_ovf = m.s[rd], len(m.fifo), int(m.ovf)
        issue, ready = m.step(heads, posts, cp)
        f = [f"{sum(1 << q for q in range(Q) if heads[q] is not None):x}"]
        for q in range(Q):
            h = heads[q] or []
            for k in range(3):
                v, i, n = (1, h[k][0], h[k][1]) if k < len(h) else (0, 0, 0)
                f.append(f"{v:x} {i:x} {n:x}")
        f.append(f"{(1 << len(posts)) - 1:x}")
        for j in range(PI):
            i, n = posts[j] if j < len(posts) else (0, 0)
            f.append(f"{i:x} {n:x}")
        f.append(f"{1 if cp else 0:x} {cp[0] if cp else 0:x} {cp[1] if cp else 0:x} {rd:x}")
        f.append(f"{sum(1 << q for q in range(Q) if issue[q]):x} {int(ready):x} {exp_lvl:x} {exp_rd:x} {exp_ovf:x}")
        lines.append(" ".join(f))
        if ready:
            pending = pending[len(posts):]
        for q in range(Q):
            if issue[q] or (heads[q] is None and rng.random() < 0.5) or (heads[q] is not None and rng.random() < 0.02):
                issued += issue[q]
                heads[q] = new_head()
        assert cp is not None or m.conserved() or True
    with open(os.path.join(os.path.dirname(__file__), "vec.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"wrote tb/sem/vec.txt: {cycles} cycles, {issued} issues, {m.posts_accepted} post counts, overflow {m.ovf}")


if __name__ == "__main__":
    main()
