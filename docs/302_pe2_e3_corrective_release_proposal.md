# 302. PE-2 E3 corrective release: HS-A output path and the local K legality delta, the explicit M-2 amendment, progress statements and the evidence-transfer plan. PROPOSAL, not authorized

> Status: **PROPOSED corrective release** (owner, docs/299 sections 5 and 6). **No implementation of HS-A or of the K check is authorized.** No RTL is written; E2 `b1e0f11` is unchanged. Nothing is simulated, synthesized or solved for this proposal.
> - Architecture source, read with `git show`: aix-arch `docs/157` at `ce05a3e0`: CRC-1 to CRC-11, **BRA-1 to BRA-16**, **MTX-1 to MTX-5**. With it, Clarification 2 (`docs/155` at `2bb1e175`, E4-103 to E4-108, SBD-1 to SBD-4) and RPI-A / RPI-B are in force (CRC-2, CRC-5).
> - It supersedes the budget-free docs/297 where the two differ: section 2 maps docs/297 onto BRA, and section 3 replaces docs/297 section 4's open question CL-1 by an explicit amendment.
> - The NCB-2 comparison of docs/297 section 7 stands.

## 1. Release content

**E3** is an isolated copy of E2 with exactly two deltas. E2 stays immutable, as ENG-R did.

| delta | content | source |
|---|---|---|
| **D-HS** | HS-A output path:<br>- per-partition holding stage HS_p;<br>- skid bypass;<br>- N = 1 grant on convertible rows;<br>- `rr` updated on two-candidate conversions;<br>- abort clear;<br>- **row ownership, `dr`, slot retirement and `done` driven by external acceptance only** | docs/297 section 2, confirmed by docs/299 section 6 |
| **D-K** | the local, overflow-safe block-length check `1 ≤ k ≤ KMAX` for **every** start (section 5) | docs/299 section 5 |

Nothing else changes: lifecycle, products, references, launch check, interlock, arithmetic and converter.

## 2. HS-A against BRA-1 to BRA-16

| BRA | the rule | HS-A element | obligation |
|---|---|---|---|
| BRA-1 conversion | the last reference read; the words are fixed by the converter-input tuple | a grant of the shared converter to p: `ea_sel` / `eb_sel` read `rra` / `rrb` or the snapshot in that cycle only | X-1 |
| BRA-2 capture | internal; not acceptance, delivery or completion | write of HS_p at the end of an unaccepted bypass offer. It changes no `dr`, `own`, `sv`, `done` or `pret` | X-1, X-5 |
| BRA-3 offer | presentation at p's interface | `out_valid[p]`: from HS_p if valid, else the bypass of p's conversion | X-2 |
| BRA-4 external acceptance | an engine-enabled cycle with the offer and p's own consumer ready; the only exit | `out_valid[p] && out_ready[p]`. The only event that advances `dr[p]` and releases `own` | X-3 |
| BRA-5 withdrawal | only an abort of p or a reset | HS_p cleared by `abort[p]` (not by `abort[q]`) and by reset; never by anything else | X-2, X-5 |
| BRA-6 retention | identity, order and contents until acceptance or withdrawal; partitions independent | HS_p is row `dr[p]` of slot `dsl[p]` at the slot's current generation, with the words captured; one entry per partition | X-1, X-3 |
| BRA-7 capture only complete rows | a squashed or faulted row is never captured | squashed rows drain by `want & sqd` without conversion; a faulted product's rows are `snf`, not final | X-5; the lifecycle list (p_error_slot) |
| BRA-8 no re-conversion | — | HS_p holds the words. While HS_p is valid, nothing of p is re-converted | X-1 |
| BRA-9 internal release | permitted at capture, but not retirement | **not used:** HS-A keeps the row's ownership and the slot through external acceptance (docs/299 section 6). Stronger than BRA-9 requires, and needed for MTX-1 | X-6 |
| BRA-10 retirement and completion | not before the last row's acceptance | `pret`, `done`, `abt_done` as in E2, at acceptance or discard | X-3 |
| BRA-11 reference protection | capture creates no reference read; no protection is shortened | the slot stays valid until acceptance, so `end_ref`, `rret` and the configuration are untouched by capture. AM-31 (`rpr` through `rret`) unchanged | the lifecycle list, VR-1 (held) |
| BRA-12 abort | withdraws p's captured and offered rows; not q's; bounded independently of either consumer | precedence in one cycle: reset > acceptance > abort clear > capture (docs/297 section 3.5). Squashed drain needs no consumer | X-5, M8-A |
| BRA-13 fault | does not withdraw a captured or offered row | a launch fault concerns the next block. HS_p's row belongs to an older, fault-free slot or block | X-5 |
| BRA-14 reset | withdraws everything | `hsv <= 0` | X-2 |
| BRA-15 mode change | no captured row may be outstanding; a mode change never withdraws one | `hsv[p]` implies `sv` of its slot, and `mode_ok` needs `all_idle`. So HS is empty at every mode change, and a mode request is not ready while a row is held | X-5 |
| BRA-16 internal eligibility | arbitration on room in HS_p is internal | the grant reads `want_n`, `hsv`, `rr`. **E4-103 to E4-107 are stated and evidenced at the result interface** (section 4) | X-4 |

## 3. M-2: cycle identity where MTX requires it, and the explicit amendment for SPLIT under contention

### 3.1 Cycle identity retained (MTX-1, MTX-3)

**Contention cycle (CT, the exact definition).** A cycle is a contention cycle of a pair of runs (E3, ENG-R) on the same inputs when, in that cycle, ENG-R/E2 has `want_n = 2'b11`: both partitions have a final, non-squashed, offerable row. That is also the cycle in which E3's two partitions both have a convertible or held row.

This covers exactly the two MTX-3 situations:
- **TD-1:** both contend for the converter;
- **TD-2:** one partition's row is held because its own consumer is not ready while the other is to be served. In ENG-R that is a cycle with `want_n = 11` in which the grant cannot move.

**Retained requirement M2-C (unchanged M-2):** on every input sequence with **no contention cycle**, E3's outputs equal ENG-R's cycle for cycle. The outputs compared are:
- result words, rows, tags, last marks;
- `done`, `abt_done`, `ready`, `busy`, refusals, `lc_fail`;
- configuration and product state, `ka_state`, `a_use` / `b_use`.

**Scope:**
- this includes every FULL sequence, since FULL has one partition;
- it includes every SPLIT sequence in which one partition is idle or the two never have final rows in the same cycle;
- failed launches are included (E4-92).

**Evidence:** X-6, a relational product machine as `e2_pm1` / `e2_pm2m`. The no-contention condition is a named, checkable restriction of the compared inputs: an assumption over ENG-R's own `want_n`.

### 3.2 The explicit amendment (M2-A1), for review as an acceptance-criterion change (MTX-4 (i))

> **M-2 amendment 1 (proposed text).** In SPLIT mode only, on an input sequence that contains at least one contention cycle (section 3.1), the cycle-for-cycle comparison of M-2 is replaced, **for the result-interface timing only**, by per-partition stream equivalence. For each partition p, E3 and ENG-R must agree on all of the following:
> - (a) **numerical:** every result word of p equal, bit for bit;
> - (b) **transaction:** the same rows of p in the same order, with the same tags and last marks, each accepted exactly once; and the same completions (`done`, `abt_done`), refusals, failure and abort indications and configuration and product states of p, each in the same order relative to p's own accepted rows and inputs.
>
> The engine-enabled cycle in which p's rows are offered and accepted may differ.
>
> Not amended, in any case:
> - FULL mode;
> - SPLIT sequences without contention;
> - (a) and (b);
> - the requirement of section 3.1.
>
> The exception exists only for MTX-5's reason: ENG-R's shared converter offers combinational data and meets neither E4-105 nor E4-106 under contention.

**Evidence for M2-A1:** X-7, a two-copy relation with per-partition FIFO ghosts of accepted rows and completions. Until M2-A1 is recorded by the owner, **M-2 stands unchanged and its status (OPEN) is not changed** (MTX-4).

### 3.3 To the architecture for final reconciliation

**CL-1 (revised).** MTX-3 permits timing differences in SPLIT "in cycles in which both partitions contend for the shared conversion resource, or in which a row of one partition is held because its own consumer is not ready while the other partition is served". Section 3.1 defines that set at the PE as ENG-R's `want_n = 11` cycles. The question is whether the architecture reads its two situations exactly so.

Two points of the PE reading need confirmation:
- **"from that cycle on":** after the first contention cycle, the rest of the sequence may stay offset in time. A row held in TD-2 is offered earlier or later than in ENG-R even after contention has ended.
- **comparison:** the comparison is per-partition stream equivalence for the whole sequence, not only for the contention cycles.

**CL-2 (revised by docs/299 section 6).** Proposed reading, which keeps a partition-local stall from waiving the other partition's progress:
- E2's `stall[p]` is a **partition-local hold**, not SBD-1's engine-wide stall.
- An engine-enabled cycle (SBD-1) is a cycle in which **no engine-wide stall** is asserted. There is no engine-wide stall input in E2/E3, so every non-reset cycle is engine-enabled.
- **`stall[q]` never appears in a bound of p.** `stall[p]` appears only in p's pre-finality bound (section 4), named as p-enabled cycles.

Confirmation is asked that SBD-1 has this reading for the two-partition engine.

## 4. Progress statements, kept apart (E4-104, E4-105, E4-107; SBD-1 to SBD-4)

| # | progress class | statement for E3 | counted in | assumes |
|---|---|---|---|---|
| PR-1 | **offerable-row service** (E4-103, E4-104) | p's offerable row that is eligible (p's consumer ready, SBD-3) in every engine-enabled cycle is accepted within **2 engine-enabled cycles**: at most one conversion of q, then p's bypass offer. `stall[0]` and `stall[1]` do not gate conversion, offer or acceptance | engine-enabled cycles | p's consumer ready while eligible; SBD-4. **Nothing about q**: not its consumer, stall, inputs or faults |
| PR-2 | **isolation** (E4-105) | q's consumer not ready for any length of time leaves PR-1 unchanged. HS_q holds q's row, and q then has no convertible row | engine-enabled cycles | nothing about q |
| PR-3 | **pre-finality** (precondition of offerability) | a row of p becomes final within `k + n − 1 + i` cycles in which `enp[p] = !stall[p] && !conflict[p]` holds, after its block's first term (the exact timing of M8-L) | **p-enabled cycles**: a partition-local count, named as such and **never presented as engine-enabled** | p's own stall and p's own row conflicts only; `conflict[p]` reads only p's rows in SPLIT |
| PR-4 | **abort cleanup** (E4-107 (3)) | the squashed rows of p drain without conversion, without an offer and without either consumer, within the M8-A rank bound | p-enabled cycles, for the finality of the squashed slot's rows (`scd`, `sel` count `enp[p]`) | nothing about either consumer or q |
| PR-5 | **fault cleanup** (E4-107 (2)) | older non-squashed rows ahead of the faulted slot: by PR-1; the faulted slot: by PR-4 | as PR-1 / PR-4 | as PR-1 / PR-4 |
| PR-6 | wall clock (SBD-2) | none promised | — | — |

**Consequences of the separation:**
- **PR-1 and PR-2 are the interface obligations of Clarification 2.** They hold with `stall[p]` asserted: a final row is offered and accepted while p's array is held.
- PR-3 and PR-4 are p's own progress. They are delayed only by p's own stall and conflicts, **never by q's** (in SPLIT, `enp[p]` reads only p's stall and rows).
- No bound of p is waived because q is stalled. No bound of p is stated in engine-enabled cycles where it is really in p-enabled cycles.

## 5. D-K: the local K legality delta

**Today (E2):**
- `pos_ok` for a SINGLE reads `(!uref[p] || klen_ok[p])`, so a SINGLE without references is accepted with any k.
- FIRST, CONT and LAST already require `klen_ok`.
- `klen_ok = (k != 0) && (k <= KMAX)` on the whole KW + 1-bit field. That is overflow-safe: no arithmetic, and no truncation to KW bits.

**Delta:**
- `pos_ok[p]` for `P_SINGLE` becomes `(ps == PS_IDLE) && cfg_s[p] && klen_ok[p]`.
- Nothing else changes: the same `klen_ok`, no new state, no new output.

**Refusal handling, reconciled:**
- An illegal k makes the start **refused**: `st_refused[p]` pulses, nothing is accepted, and there is no state change. This is E2's handling of every other locally detected start illegality (shape mismatch with references, illegal product positions, the K checks of AM-2 to AM-4).
- **It is not a held fault (ERROR):** a SINGLE is not a product. docs/262 keeps the standalone single job's Stage 3 behaviour, and ENG-R's behaviour for k outside 1 to KMAX was never defined (NA-K, IO-K).
- **On every input satisfying NA-K the delta is invisible:** `klen_ok` is then 1, so `pos_ok`, `acc`, `st_refused` and everything downstream are unchanged.

**Evidence plan:**

| # | obligation | kind |
|---|---|---|
| KL-1 | **unchanged behaviour on legal inputs:** E3 with D-K only, against E2, cycle for cycle on all outputs, under NA-K (`a_shape0/1`), at 4x4, 16x16, 64x64 | relational product machine (as `e2_pm1`), base and step |
| KL-2 | **refusal:** a start presented to a ready partition with k = 0 or k > KMAX is refused in that cycle and changes no state | single-engine, one step, every k of the KW + 1-bit field |
| KL-3 | **isolation without NA-K's k bound:** XK-0 (`formal/pe2_s46/s46_props.vh`) proved on E3 with the block-length bounds removed from the environment (the `S46_NOK` environment of this stage's control). On E2 that control must fail (Stage 4.6, R46-X); on E3 it must pass | the XK-0 models at 3 sizes |
| KL-4 | the M-11 out component (RF-2) re-run on E3 with the k bound removed | the RF-2 models |

**Not claimed:** IO-K closure. D-K makes isolation independent of the upstream k guarantee. The guarantee's other content (the job is the job the compiler meant) stays upstream.

**Finding beside the decision's scope (for the owner).**
- The same upstream dependence exists for **m and n of a SINGLE without references**. E2 checks neither: `cfg_s` compares m and n only with references.
- A SPLIT start of partition 0 with m0 > H would be accepted. Its slot would drain rows `prow0 = dr ≥ H`, which are **partition 1's rows**: it would release `own` and offer partition 1's accumulators as partition 0's rows.
- NA-K (`a_shape`) excludes this today.
- **Recommendation D-K′:** extend the local check to the whole shape (1 ≤ m ≤ the partition's rows in the requested mode, 1 ≤ n ≤ C), with the same refusal and the same KL-1 to KL-4 evidence. Not part of the authorized design; for the owner's decision.

## 6. Evidence-transfer plan (E2 → E3)

| established on E2 (scope) | transfer to E3 | why |
|---|---|---|
| lifecycle list e2_lc2 (3 sizes, tied); LC-W (4x4 live) | **re-run** on E3 | engine file changed; statements unchanged (`row_fire` keeps its meaning: acceptance or discard) |
| s42_dr, M-5 head (m5h3), M-5 I-r / I-l, M-6 L0 / L2, K group, ILK-0, I-1 | **re-run** on E3 | they read array, staging, slot and lifecycle state only. D-K changes `pos_ok` for illegal k only, which NA-K excludes in these environments |
| XK-0 (Stage 4.6) | re-run, **plus KL-3** (without the k bound) | D-K removes the dependence |
| m9_row, m9_snf, lt2_ref (the offer) | **restated**: offer from HS_p or the bypass | the offer's source changes |
| M-6 derivation (`m6_der`, `sc_scale`) | **restated** at the conversion cycle, plus X-1 (HS_p holds the derived words) | BRA-1, BRA-8 |
| M-7 relations | restated over accepted rows | the offer timing differs under contention |
| M-8 (M8-T, M8-K; M8-L, M8-A if established) | **re-run** | `dr`, `own` and retirement unchanged in meaning |
| M-2 (`e2_pm1`, `e2_pm2m`) | **replaced** by X-6 (no contention) and, if M2-A1 is recorded, X-7 | section 3 |
| M-11 part B | **re-run** with HS_p in P's state. The grant is no longer cut: it depends only on `want_n`, `hsv`, `rr` (X-8) | HS-A |
| new | X-1 to X-5 (docs/297 section 6), KL-1, KL-2 | the deltas |

**Order:** KL-1, KL-2 (D-K alone, on an E2 + D-K intermediate). Then X-2, X-5, X-3, X-4, X-6, X-1. Then the re-runs. Then X-8 and KL-4. X-7 only after M2-A1.

**Sizes:** 4x4 and 16x16 first; 64x64 where the E2 analogue completed.

**Budget:** to be proposed with the release request. **Not requested here.**

## 7. Not done

**No RTL.** No E3 file exists, and no HS-A or D-K implementation was started.

**Nothing executed for this proposal:** no simulation, synthesis or solver run.

**Open:**
- M2-A1: the owner's acceptance-criterion decision;
- CL-1 and CL-2: for the architecture's final reconciliation;
- D-K′: the owner's decision.
