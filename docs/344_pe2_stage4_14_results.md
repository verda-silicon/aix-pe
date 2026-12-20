# 344. PE-2 Stage 4.14 results: A1 stopped at its control; Route C established its premises at 4x4

> Status: **RESULTS of two executed, preregistered units** (owner, docs/340).
> - **Preregistrations:** docs/341 (A1) and docs/342 (Route C), both at `d45bf66`.
> - **Ledgers:** `40b00b0` (A1), `beebd14` (Route C).
> - E2 and the intermediate unchanged.

## 1. A1 (KL-1 / KL-2 on the proof models): STOPPED at C-S

| check | class | solver s | elaborations | detail |
|---|---|---|---|---|
| `s414_cs_4x4k4` (`a1:cs:4x4k4`, the elaborated two-copy C-S control) | **INFRA_FAILURE** | 0.0 | 1 (wall 4.5 s, yosys 3.8 s; engines E2 and the C-S mutant) | **the soundness checks all passed:** model, JSON-SMT tie, observer correspondence, ownership, inventory, no free cone, no z, the delta seen. **The comparison was not exactly the injected deltas** |
| `s414_cb1`, `s414_cb2`, `s414_s1`, `s414_b1`, `s414_s2`, `s414_b2` at 4x4 | NOT_RUN (batch stopped) | 0 | 0 | — |
| 16x16, 64x64 | not started | 0 | 0 | — |

**The model** (`model.smt2` sha256 `9e40dd8a…`; `final.json.gz` `1ad3fcd9…`):
- 919 paired register bits and 1,570 owned flip-flop bits;
- 11 unowned: 10 async2sync assertion-trigger flip-flops and `u_obs.init`, as expected;
- 1,204 literal x, 0 z;
- one same-name merge across the copies (`out_ready`);
- the injected deltas found: `dr[*]` and `done[*]` unmatched, and the START leak in u1 on `done[0]`, `done[1]` only.

**Why it failed** (a read-only diagnosis of the retained final netlist, `results/pe2_s4/s414_cs_diagnosis.py`; **diagnosis, not evidence**):

| unmatched register groups | first divergence |
|---:|---|
| 433 | **one `$lt` cell of `mx_stream_p.v:403`** (`lrow < xm[gi]`). In u0 its A operand is 4 bits with two constant-0 high bits (`A_WIDTH = 4`); in u1 the optimiser reduced the same source cell to `A_WIDTH = 2`. The same root explains the outputs `cf_ok`, `cf_refused` and `a_use` |
| 8 | `dr[*]`: the injected `+ 2'd2` (`$add`, line 297) |
| 2 | `done[*]`: the injected start leak |

**What follows:**
- **The difference is semantically neutral:** an unsigned compare of a zero-extended operand. But it is structurally different, and the comparator does exact hash-consing with no width normalisation.
- **This is the "optimisation across the cut / non-identical transformation" feasibility risk** that R-22 finding 11 and R-23 named, here between two copies of the same source cell. It is fail-closed, not unsound.
- **Under docs/340 section 4 the A1 lane stops.** No comparator recovery is begun without review. A proposal is in docs/345 section 6.

**Consumption:** 0 solver-seconds; S411-4 now 2 of 6 elaborations used (4 remain); S411-16 and S411-64 untouched.

## 2. Route C (KL-4's premises on the intermediate, 4x4): ESTABLISHED as preregistered

| check | class | solver s (limit) | model sha256 | detail |
|---|---|---|---|---|
| `s414c_drc_base_4x4k4` | **PASS** | 15.8 (50) | `8556d79f…` | bmc 10; 106 assertions (the lifecycle list and `S42_DR`, both partitions), 7 named assumptions, 10 covers elaborated |
| `s414c_drc_ind_4x4k4` | **PASS** | 2.2 (35) | `8556d79f…` | induction 2 |
| `s414c_drc_cover_4x4k4` | **PASS** | 3.3 (25) | `db923547…` | **6 of 6 covers reached:** `c_dr_last` ×2, `c_dr_two` ×2, and the live-write covers `c_lw_wr`, `c_lw_lb` |
| `s414c_drc_canary_4x4k4` | **EXPECTED_NEGATIVE** | 0.5 (15) | `c871e19f…` | failed only `formal/pe2_s42/s42_props.vh:67` |
| `s414c_lw_canary_4x4k4` | **EXPECTED_NEGATIVE** | 0.4 (15) | `deb60260…` | failed only `formal/pe2_s45/s45_props.vh:32` (the live-write control) |

**Consumption:** 22.2 of 140 s; 4 of 4 elaborations (each about 2.1 s of wall time).

**What is established:** on the D-K′ intermediate at 4x4, in the live-write environment, the lifecycle list (31 lines) and `S42_DR` (14 lines) hold in every reachable state, by base and inductive step. The environment is:
- the docs/325 `fc_top_lwk.sv`;
- L-1a;
- no NA-K;
- `PD_RST_FREE`;
- the grant `g` a free cut point.

The covers and the two negative controls make the proof non-vacuous.

**Scope and limits:**
- the control-abstraction model of the intermediate, as E2's evidence;
- 4x4 only;
- the lifecycle list's S4_LC covers in the live-write environment remain an **open** obligation (as on E2);
- **using these premises in KL-4 carries the docs/342 / docs/343 item L premise:** definedness of the cones the lines read, or identical refinement between Route C's flow and KL-4's.

**Not established:** KL-1, KL-2, theorem S, theorem T, M-11 and KL-4. **KL-4 is not released.**

## 3. Cumulative

- **Stage 4 solver time:** 4,926.4 + 22.2 = **4,948.6 of 10,393 s**.
- **Elaborations this stage:** 1 (A1) + 4 (Route C).
