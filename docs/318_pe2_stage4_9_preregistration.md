# 318. PE-2 Stage 4.9 preregistration: the RF-1b diagnostic trace and P1a (KL-0, KL-1, KL-2 and its control)

> Status: **PREREGISTRATION**, committed before any Stage 4.9 solver run (owner, docs/317 sections 1, 2). E2 `b1e0f11` unchanged; the D-K′ intermediate `pe2/stage4.7/dk/mx_stream_pk.v` unchanged since `2a1f0692`.
> - Runner `tools/pe2_s49_formal.py` (own loop, patches nothing, **counts every elaboration** in `results/pe2_s4/p1_elaborations.jsonl` and refuses beyond the caps); plan `results/pe2_s4/plan_formal_s49.json` (11 checks); test `tests/unit/test_pe2_p1_plan.py`.
> - Harness `formal/pe2_p1/`: `fc_top_pk.sv` (single engine), `kl_top.sv` (two copies), `kl_obs.sv` (observer), `kl_props.vh` (KL-0).
> - Ledger before Stage 4.9: 1,470 lines; 4,883.7 of 10,393 s used.

## 1. Allocations

| allocation | ceiling | content | source |
|---|---|---|---|
| **MA-7** | 30 s | one diagnostic trace | MA-7 balance 571.6 → at most 541.6 |
| **P1A** | 575 s; **13 elaborations** (3 lint / parameter-check, at most 10 formal models) | KL-0, KL-1, KL-2, the KL-2 control | P1 (AM-P1) |

## 2. MA-7: the diagnostic (S48-2)

| name | model | mode, depth | limit |
|---|---|---|---|
| `s48_m8t_ind_4x4k4__trace` | `g48:m8t:4x4k4`, the identical Stage 4.8 model (sha `78e46c88…`, checked against the ledger at preflight; memoized, so no new elaboration) | induction 2 | 30 s |

Protocol D-a to D-e of docs/305 section 2. The state is classified **reachable** only with a reachability argument or witness, **unreachable** only with an established lemma or a reviewable text argument, otherwise **reachability not determined**. No reformulation and no rerun follow (docs/317).

## 3. P1A

### 3.1 The obligations and their form

| # | statement | model | form |
|---|---|---|---|
| **KL-0** | the engine-local predicate `shp_ok[p]` equals the NA-K predicate (the text of `fc_top_p.sv` lines 40-41 inside `!start[p] \|\| (…)`, unchanged) on the whole presented m, k, n fields: p = 0 for both values of `mode_req`; p = 1 for `mode_req = 1` (the only value with which partition 1 can be ready) | `kl0:<size>`: the intermediate on `fc_top_pk.sv` with **no shape assumption** (`P1_NOSHAPE`), the two `kl_props.vh` lines | **induction depth 2**: the checked step reads a free state and free inputs (erratum E-7), so the combinational equality is checked for every state and every field value |
| **KL-1** | **legal-shape cycle identity with E2:** E2 (`u0`) and the intermediate (`u1`) with the same inputs under NA-K (`a_shape0`, `a_shape1` unchanged): from **any pair of equal states**, all states stay equal and every output is equal in the next two cycles | `kl1:<size>`: `kl_top.sv` (P1_KL1) | **two-copy one-step relational check, bmc depth 3** (cycle 0 equal states assumed; cycles 0 and 1 compared at solver steps 1 and 2). With both engines reset to the same state, it gives identity on every legal-shape sequence by induction on time |
| **KL-2** | **refusal and frame:** two intermediates with the same inputs except that `u1` sees only the legal starts (`start & lg`); no shape assumption; both partitions, both modes, all four positions, with and without references, every value of the k, m, n fields (including k above KMAX with legal low token bits, m in (H, R] for partition 0 in SPLIT, and 0): from any pair of equal states, **all states stay equal** (the refused start changed nothing of either partition), **every output is equal** except `st_refused` of an illegal start, and **an illegal start presented to a ready partition is refused** (`u_ref`) | `kl2:<size>` (P1_KL2) | as KL-1 |
| **KL-2c** (control) | the KL-2 environment with E2 in both copies: E2 accepts an illegal non-reference SINGLE, so `u_state`, `u_out` or `u_ref` must fail, and nothing else | `kl2c:4x4k4` (P1_KL2C) | as KL-1, must fail |

- **Compared:** every register bit **in the fan-in cone of the compared outputs** of both copies (review R-17 finding 1: the observed nets carry `keep` so that `opt_clean` leaves the engines' cones; registers outside every output's cone are removed in both copies alike), paired by name after flattening and mapping the memories (the runner refuses an unpaired or unnamed bit). KL-2's frame therefore covers all **observable** state; every output except `out_data` / `out1_data` (free values under the control abstraction: `formal/pe2_pd/stubs.sv`) and `st_refused` (compared under the legality mask). The operand buffers are dead under the control abstraction (the cell stubs ignore operand data) and are removed by `opt_clean`; the runner refuses a model in which a memory is left after `memory_map`.
- **Datapath:** E2 and the intermediate differ only in the D-K′ lines (`tests/unit/test_pe2_s47_dk_candidate.py`), so the data path is the same text; KL-1's control and state identity carries to the data by that structural identity.
- **Domain enforced:** the harness instantiates the intermediate with PART = 1; the intermediate's elaboration-time check refuses odd R and unrepresentable bounds; the provenance check of every elaboration refuses PART ≠ 1 or odd R and checks every parameter against the candidate (Stage 4 record function, one engine module at a time).
- **Refusal is atomic and engine-local:** KL-2's `u_state` is the frame; KL-2 says nothing about the ISA (an engine refusal is not an ISA fault or zero-work outcome, DKS-5).

### 3.2 Elaborations (13; counted)

| kind | items | count |
|---|---|---|
| lint / parameter check | `lint:4x4k4`, `lint:16x16k128`, `lint:64x64k128`: one yosys invocation per size that elaborates the intermediate inside each of the four P1a configurations (read, `hierarchy -check`, `proc`; the two-copy ones also flattened and memory-mapped), reads back every parameter (provenance) and runs the register pairing. **Writes no model** | 3 |
| formal models | `kl0` × 3 sizes, `kl1` × 3, `kl2` × 3, `kl2c` × 1 (4x4) | **10** |

Order: the three lints first (a model of a size is built only after the lint of that size is OK). **Each check builds its own model when it is reached** (memoized; a later check of the same model reuses it). A build failure or a build finding makes that check ERROR (class INFRA), which under policy 2 **stops the batch**: no further model is elaborated, so one systematic harness defect cannot consume the remaining elaborations (review R-17 finding 2). **A failed elaboration counts and is not repeated beyond the cap.** The models are memoized: every check reuses its built model (no further elaboration at run time).

### 3.3 The checks (P1A, 535 of 575 s preregistered)

| name | mode, depth | limit (s) | needs |
|---|---|---|---|
| `s49_kl2c_4x4k4` | bmc 3 | 20 | — (NEGATIVE) |
| `s49_kl0_4x4k4` / `_16x16k128` / `_64x64k128` | induction 2 | 10 / 15 / 40 | the smaller size |
| `s49_kl1_4x4k4` / `_16x16k128` / `_64x64k128` | bmc 3 | 20 / 40 / 150 | the smaller size |
| `s49_kl2_4x4k4` / `_16x16k128` / `_64x64k128` | bmc 3 | 20 / 40 / 180 | the control, the smaller size |

- KL-0, KL-1 and KL-2 are **independent obligations**; each escalates in size (a failure or timeout stops only its larger sizes). KL-2 needs its control.
- **Limits** take the R48-O lesson into account (a two-copy 4x4 model of that kind needed about 5 s to load before step 0): the KL models carry no lemma assumptions, but every limit leaves load time; the 64x64 limits are the larger part of the ceiling.
- Policy 2; no retry; 40 s unallocated and expiring.

- **Form note:** KL-1 and KL-2 are one-step relational checks from any equal pair of states (bmc depth 3), not the "base and step" form docs/314 section 1.3 names; a one-step relation from every related pair is the induction step of the identity, and the reset states are equal by text.

## 4. Non-author review R-17 (of the harness text, before any elaboration)

A reviewer who did not write the files read the harness, runner, plan and test; no elaboration was run (every elaboration is counted).

| # | finding | class | disposition |
|---|---|---|---|
| 1 | `opt_clean` before the observer exists would delete both engines (`kl_top` has no outputs); every build would fail | **BLOCKING** | **fixed:** `setattr -set keep 1` on the observed nets before `flatten` (lint and build); scope "registers in the fan-in cone of the compared outputs" recorded |
| 2 | no fail-fast, no per-model isolation in the preflight: one defect could burn all ten model elaborations; a finding refused the whole batch | **BLOCKING** | **fixed:** no model is built in the preflight; each check builds its own model; a build failure or finding is INFRA and stops the batch; a size's models need its lint OK |
| 3 | `test_nothing_instantiates_the_candidate` (Stage 4.7) fails with the new harness | NB | the test allowlists exactly `formal/pe2_p1/` and `tools/pe2_s49_formal.py` (P1a, authorized), stated in the test |
| 4 | the control would stop at `u_ref` in step 1 and never exercise the frame | NB | **fixed:** `u_ref` not elaborated under P1_KL2C; the control is found only if `u_state` fails |
| 5 | the trace model could be rebuilt without being counted | NB | **fixed:** used only from its memo with the recorded sha |
| 6 | the memo checked only the model sha | NB | **fixed:** key over sources, tools and parameters |
| 7 | Python errors after a yosys run could leave a counted `begin` without an `end` | NB | **fixed:** wrapped; recorded FAILED |
| 8 | lint hygiene (`design -reset-vlog`; diagnostic names for unpaired bits) | note | done |
| 9 | widths, names, runner calls, provenance, KL-0 / KL-1 / KL-2 soundness, budget | note | — |

No blocking finding remains open.
