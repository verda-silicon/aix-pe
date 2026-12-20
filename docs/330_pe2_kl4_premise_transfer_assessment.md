# 330. PE-2: proof-transfer assessment for KL-4's premises (the lifecycle list and `S42_DR`) on the D-K′ intermediate, with live writes and without NA-K, and a bounded proposal

> Status: **ASSESSMENT AND PROPOSAL** (owner, docs/327 section 5). Nothing here is established or authorized. **KL-4 is not released;** its 820 s and 28 elaborations stay unreleased, and the 115 s stays unusable.
> - **The tied-write KL-1 / KL-2 results** (when established) **do not by themselves establish these live-write premises.** This document says what would.

## 1. The premises and where they stand

KL-4 (the inert draft, `docs/fragments/325_p1b_draft/`) assumes, in both copies of the RF-2 two-copy model on the intermediate with L-1a live writes and the grant `g` cut:

| premise | lines | established on E2 (NA-K, L-1a live writes) | on the intermediate without NA-K |
|---|---|---|---|
| lifecycle list (`S4_ANY`) | `formal/pe2_s4/engp_props.vh` (`S4_L`) | 4x4: `s45_lcw_base_4x4k4`, `s45_lcw_ind_4x4k4` PASS; 16x16 and 64x64 (Stage 4.6) | **not established** |
| `S42_DR` | `formal/pe2_s42/s42_props.vh` lines 47-59 | 4x4 with `g` a free cut: `s46_drc_base_4x4k4`, `s46_drc_ind_4x4k4` PASS (with control and cover) | **not established** |
| XK-0 | `formal/pe2_s46/s46_props.vh` | 4x4 | KL-3 (conditional, not yet released) |

## 2. Three routes

### Route A: the structural correspondence with a live-write extension of the boundary lemmas (no new lemma proof)

**Transfer theorem T (to be evidenced):**
- Take any run of the intermediate from reset under any inputs that satisfy `a_reset` and L-1a, with **shapes free**.
- Take the run of **E2** from the same initial state under the same inputs, but with `start` replaced by `start & lg` (the masked start).
- **Claim:** the two runs have **identical register states in every cycle**, and identical outputs except `st_refused`.
- **Consequence:** the masked inputs satisfy NA-K, so every reachable-state invariant of E2 in its lemma environment holds in every reachable state of the intermediate in the same environment without NA-K. This holds wherever the invariant reads only registers and signals equal in both runs.

**Proof obligations of T:**

| # | obligation | how it would be met |
|---|---|---|
| T-1 | Theorem S at 4x4: the next state and every output other than `st_refused` are the same function of (state, inputs, `acc`) in both engines, **for every input value, write ports included**, and read `start` only through `acc` | `s411_st_4x4k4` (docs/328); S quantifies over all inputs, so live writes are covered |
| T-2 | **acceptance correspondence under live writes:** `acc_pk(σ, i) = acc_pk(σ, i masked) = acc_E2(σ, i masked)` for every state and every input including the write ports | B2 then B1 (docs/328), **if their cones read no write port**. The structural report records exactly that flag (`boundary_reads_write_ports.acc`, computed over the inputs of `acc`'s driver cells; R-20 finding 3). If it is false, B1 / B2 proved with the writes tied hold for every write value, because the lemmas' cones do not contain those inputs (a cone argument, not a claim about the tied-write results as such). **If it is true, Route B is needed** |
| T-3 | the lemma lines read no signal that differs between the two runs | text check (to be a test): no line of `S4_L`, `S42_DR` or XK-0 reads `start` or `st_refused` (verified by reading: none does). Every other internal signal reads `start` only through `acc`, by the source premise of docs/328 section 1 |
| T-4 | the environments correspond | the masked inputs satisfy NA-K and leave the writes (L-1a), `a_reset` and the free inputs unchanged, so they lie inside E2's lemma environments |
| T-5 | **the grant cut:** `S42_DR` on E2 holds with `g` a free cut, and KL-4 assumes it in a model where `g` is cut | S must hold with `g` also a leaf: S with cut {`acc`, `g`}. This follows from S with cut {`acc`} **if `g`'s own cone is matched** (replacing a matched node by a common leaf preserves the identity of every cone). That is one more datum of the same structural comparison (the id of `g` in both netlists): **no new elaboration**, but the comparator must report it (a preregistered addition) |
| T-6 | initial states | S's register keys include the reset values; free initial values are paired by name |

**Cost:** 0 solver-seconds and **no new elaboration** beyond the structural and boundary models of the KL-1 / KL-2 construction at 4x4, plus:
- the T-5 datum, from the same structural model;
- a unit test for T-3;
- the written theorem T, reviewed.

### Route B: live-write boundary lemmas (if T-2's write flag is true)

- **The models:** B1 and B2 on a two-copy live-write top: `kl_top.sv`'s copy with the write ports free and shared, and L-1a assumed.
- **Elaborations:** 2 at 4x4 (`b:kl1w`, `b:kl2w`).
- **Solver time:** about 30 s each, by the 4x4 B estimate of docs/328.
- **Controls:** C-B1 / C-B2 analogues, 2 more elaborations at 20 s.
- **Total:** 4 elaborations, **≤ 100 s**.

### Route C: direct reproof on the intermediate without NA-K

- **The models:** the Stage 4.5 / 4.6 groups `lw` (the lifecycle list, live writes) and `drc` (`S42_DR` with the list, `g` cut) on the intermediate, in `fc_top_lwk.sv` (the inert draft's top, no shape assumptions).
- **Checks:** base and step, the drc cover and control, at 4x4.
- **Elaborations:** 4: `lw`, `drc`, `drcv`, `drcv_c`.
- **Solver time:** E2's costs were `s45_lcw` 11.1 + 1.0 s and `s46_drc` 25.8 + 2.5 s (+ cover and control limits 15 + 15). The limits of the Stage 4.6 plan, 60 + 28 + 20 + 15 + 15, sum to **≤ 140 s**.
- **No transfer argument is needed,** but it repeats proofs that Route A would carry over.

## 3. Recommendation

- **Route A,** with B or C as its fallbacks, decided by the recorded write flag (T-2) and the `g` datum (T-5). It needs no solver time.
- **Its premises are:**
  - S, B1 and B2 at 4x4, the KL-1 / KL-2 construction, now pending S411-R (docs/329 section 4);
  - two additions to the structural report: the `g` id and the already recorded write flag;
  - a written and reviewed theorem T.
- **If T-2 or T-5 fails, Route B** (4 elaborations, ≤ 100 s) **or Route C** (4 elaborations, ≤ 140 s). Each is to be preregistered and reviewed before it runs, within an allocation the owner sets.
- **KL-4 itself stays unreleased until the chosen route has established both premises at 4x4.**
