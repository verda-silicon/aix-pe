# 313. PE-2 M-2 amendment M2-A1, revision 2: reconciled with Architecture r5 (HSR-2, HSR-3, HSR-4). PROPOSED acceptance-criterion change, with its non-author review

> Status: **PROPOSED** (owner, docs/311 section 2; aix-arch `docs/161` HSR-2 to HSR-4 at `44a9dd77`). Supersedes docs/308 section 4; docs/308 stays as history.
> - **It is not recorded, does not amend M-2, does not close M-2 and does not change M-2's status (OPEN)** (CLR-7, HSR-4). No E3 evidence may claim M-2 through it.
> - **No general timing waiver.** Every output whose timing may differ is listed in section 4, with the chain that permits it; every other output is compared cycle for cycle or as a transaction-equivalent sequence.
> - Non-author review: section 8 (R-16).

## 1. Domain

- **Engines:** E3 (HS-A corrective implementation, docs/307) against ENG-R (`pe2/stage3/rtl/mx_stream_r.v`), as M-2 / C-2.
- **Input domain:** legal shapes (E4-94, KXI-6); **single jobs only**, i.e. the product inputs tied off (`pos = 0`, `ack = 0`), as M-2 is written. In that domain `prod_state` is IDLE, `ka_state` is 0 and `ack_ok`, `ack_refused` are 0 on both engines in every cycle; they are compared cycle for cycle and never enter the propagation set.
- **Mode:** an exception can start only at a SPLIT contention cycle (section 2). FULL parts are governed by section 5.

## 2. The contention definition: HSR-2 against R-14 finding A1, unresolved, returned to the Architecture

**HSR-2 reads** ENG-R `want_n = 2'b11` as equivalent to CLR-3, on the ground that in ENG-R/E2 no converted row is held outside the shared converter. **R-14 (docs/308 finding A1) found** that `want_n[p]` reads only the drain-head row `dr[p]` of the older slot, while CLR-3 counts any final, non-squashed, unaccepted row, including a row of p's newer slot.

**Reachable-state analysis (static, from E2's text; not a check — no elaboration is released to check it):**
- The slot timers `scd`, `sel` of both of p's slots advance only in cycles with `enp[p]` (E2 lines 283-292). The drain pointer `dr[p]` advances at every acceptance (`row_fire`), which reads no `enp` (lines 296-304, 464-474).
- Sequence: p's older slot D drains a job with m ≥ 3; p's newer slot O holds a job with small `k + n − 1`, launched when D's row 0 became final (line 249). In an enabled cycle t₁, `scd[O]` reaches 0 while `sel[D] + 1 < sm[D]`: **O's row 0 is final**. In cycle t₂ > t₁, `stall[p] = 1` (or `conflict[p] = 1`): D's last final row `dr = sel[D]` is accepted, so `dr[p] = sel[D] + 1` and `want[p] = 0`, while `sel[D]` is frozen. **p now has a final, non-squashed, unaccepted row (O's row 0) and `want_n[p] = 0`.** If q has `want_n[q] = 1` in t₂, t₂ is a CLR-3 contention cycle but not a `want_n = 2'b11` cycle.
- No established lemma excludes the state: `m8t_ts` and `m8t_x` (M8-T) bound O's wavefront by D's final and drained rows, which this state satisfies (`fpO ≥ 1`, `fpO ≤ dr`); and M8-T itself is not established.
- **Consequence:** the equivalence is **not established over reachable states**, and the static reading indicates it is false. **M2-A1 r2 therefore keeps the all-valid-slot definition** (docs/308 section 2):
  `fin[p] = OR over p's slots s of ( sv[s] && !sq[s] && !snf[s] && scd[s] = 0 && (s != {p, dsl[p]} || dr[p] <= sel[s]) )`, and a **contention cycle is `fin[0] && fin[1]`**, evaluated on ENG-R's run (ENG-R has no `snf`).
- **Returned to the Architecture as AQ-1** (docs/315): confirm that HSR-2's equivalence sentence is withdrawn or restricted, or show the reachable-state equivalence.

**Why the wider definition is safe under HSR-3:** the set of `fin` contention cycles contains every `want_n = 2'b11` cycle. A larger set only moves t₀ earlier or excepts more sequences; but under (b) below a timing difference may **originate** only at an arbitration event (TD-1 or TD-2), which needs both partitions' drain-head rows final or held, i.e. an ENG-R `want_n = 2'b11` cycle in an R-related state. So identity is still required until the first arbitration event, and again after every re-alignment.

## 3. The five HSR-3 conditions

> **(a) Prefix identity.** On a sequence with a contention cycle, every M2-C output (section 4) is equal cycle for cycle in every cycle before the first contention cycle t₀.
>
> **(b) Causal confinement.** From t₀ on, a timing difference may originate only at an **arbitration event** of a contention cycle: TD-1 (both consumers ready; E3 alternates, ENG-R at CARB = 1 stays with the partition last served) or TD-2 (q's consumer not ready; E3 holds q's row in HS_q and serves p, ENG-R blocks p). It may propagate only along the chain of HSR-3 (b), exactly: the arbitration outcome → the offer and acceptance cycles of the rows concerned → `dr`, `own` and slot retirement of that partition → its `done`, `abt_done`, `conflict` and launch cycles → its `ready`, `busy`, `a_use`, `b_use` and the acceptance cycle of its later starts → the same chain for those later rows. The outputs this permits are the **propagation set** of section 4; **no other output's timing may differ**.
>
> **(c) Re-alignment.** The correspondence **R** between an E3 state and an ENG-R state at the same cycle: every register ENG-R has is equal in E3, except the arbitration memory (`rr`), whose meaning differs (TD-1); both HS stages of E3 are empty (`hsv = 0`). **X-6 is stated from any R-related pair of states, not from reset only:** if R holds at t and no contention cycle occurs in [t, t′], every M2-C output is equal cycle for cycle in [t, t′] and R holds at t′. Any timing difference in an R-related, contention-free interval is a non-conformance.
>
> **(d) Input relation (scoped, review R-16 findings A3 to A5).**
> - **(d-0) Scope.** ENG-R's run is driven by an **arbitrary cycle-timed input sequence** (CLR-2 (b) is required for every sequence without contention). **E3 receives the identical cycle-timed inputs in every cycle before t₀.** Only from t₀ on are E3's inputs derived from ENG-R's by the replay of (d-1) to (d-5). The replay is a function of ENG-R's input sequence and of each run's own outputs; it is not a restriction of the domain before t₀.
> - **(d-1) Starts and aborts.** From t₀, each of p's starts (with all its fields) is presented until it is accepted or refused, in ENG-R's order; refusals are compared as outcomes of the same presented transaction. **An abort of p is presented at the same position relative to p's events as in ENG-R:** after the same number of p's accepted rows and accepted starts, and in the same relation to p's next acceptance (before or after it), so that the rows accepted before the abort are the same rows.
> - **(d-2) Consumer readiness.** For the n-th row of p offered from t₀, `out_ready[p]` is low for the same number w(p, n) of cycles after that row is first offered as in ENG-R, then high until it is accepted.
> - **(d-3) Stall, defined exactly.** From t₀, `stall[p]` is replayed by p's **launch-relative position**: the value ENG-R saw in the i-th cycle after p's j-th launch (or, before p's first launch after t₀, the i-th cycle after t₀) is presented in the i-th cycle after p's j-th launch on E3. (Launches are E2's `launch_ok[p]` events; no other notion of "term" is used.)
> - **(d-4) Shared inputs.** `mode_req`, the configuration port (`cf_op`, `cf_part`, …: one action per cycle), the A write port and the B ports when `shared_b1` is set are shared by the two partitions. From t₀ the two partitions' transactions on them are merged by **one fixed rule on both runs**: in ENG-R's transaction order, each presented when the presenting run is ready for it (a configuration action until accepted or refused; a loader write when `a_use` / `b_use` shows its context free; a mode-changing start only in a cycle in which the presenting run is all-idle, so that `mode_req` changes only there and never blocks `ready[q]` while q has work). Their presentation cycles may therefore shift; that shift is an **input-relation consequence**, listed in section 4 and put to the Architecture (AQ-2b), not a permitted output difference of its own.
> - **(d-5) Loader writes of one partition** keep their order relative to p's starts and to `a_use` / `b_use` (L-1a, E4-108).
> - The cycle-timed form of docs/308 section 4 (4) is withdrawn.
>
> **(e) Finite comparison.** At every cycle, for each partition, the accepted-row stream (words, row, tag, last mark) and the completion stream (`done`, `abt_done`, refusal and failure outcomes, configuration-state transitions) of one run is a prefix of the other run's, and the streams are equal once both runs are quiescent (no presented transaction pending, both partitions idle).
>
> **(f) Never relaxed (CLR-5)**, in every cycle of every sequence: numerical equivalence (every result word bit for bit) and transaction equivalence per partition (the same accepted starts and refusals with the same outcomes in the same order; the same rows in the same order, each accepted exactly once; the same identities; the same completion and abort-completion indications, one per job, in order; the same failure, fault and cleanup semantics; the same configuration states in the same order). **A difference in any of these is not a timing difference and is not permitted.**

## 4. Every M2-C output, classified (proposed resolution of CL-1b for the outputs)

| output | before t₀ and in R-related contention-free intervals | from t₀, along the chain of (b) |
|---|---|---|
| `out_valid[p]`, `out_row`, `out_data`, `out_last`, `out_tag` (and `out1_*`) | cycle identity | **propagation set**: offer and acceptance cycles; values by (f) |
| `done[p]`, `abt_done[p]` | cycle identity | **propagation set** (retirement cycles); one per job, in order (f) |
| `ready[p]`, `busy[p]` | cycle identity | **propagation set** |
| `a_use`, `b_use` (p's contexts) | cycle identity | **propagation set** |
| `lc_fail[p]`, `slk_valid`, `slk_row`, `slk_col` (p's) | cycle identity | **propagation set** as launch-cycle events (HSR-3 (b) "launch cycles"); outcomes and values by (f) and (d) |
| `st_refused[p]` | cycle identity | **propagation set** as the acceptance cycle of a later start; outcome by (d), (f) |
| `cf_ok`, `cf_refused` | cycle identity | **input-relation consequence** (d-4): the action is presented later, not a step of the HSR-3 (b) chain; outcome by (f); put to the Architecture (AQ-2b) |
| `cfg_state` (p's half) | cycle identity | **propagation set** for transitions caused by p's acceptance, launch or retirement (`acc && uref`, `end_ref`, `launch_bad`); the sequence of states by (f) |
| `mode` | cycle identity | **propagation set** only through section 5 (the acceptance cycle of a mode-changing start) |
| `prod_state`, `ka_state`, `ack_ok`, `ack_refused` | constant in the domain (section 1) | constant in the domain; never in the propagation set |
| **q's** outputs | cycle identity | q's own chain, rooted at the same arbitration event (TD-1 delays or advances q's row; TD-2 holds q's row) |

**Cross-partition items (proposed resolution, narrow):**
- a mode-changing start is presented only in an all-idle cycle of its run (d-4), so `mode_req` never blocks `ready[q]` while q has work; its acceptance cycle may follow q's retirement, which is in q's chain. Admitted **only** for the presentation and acceptance cycle of a mode-changing start;
- shared-port transactions (d-4): their presentation cycles; outcomes by (f);
- `a_use` / `b_use` with `shared_b1` set mix both partitions' contexts (E2 lines 455-457): each bit is in the propagation set of the partition(s) whose reads it reports.

## 5. Later FULL execution after a SPLIT contention (proposed resolution of CL-1b for the mode; AQ-2 stays open)

- A return to FULL is accepted only with both partitions idle and every product IDLE (`mode_ok`, AM-22); `mode_flush` empties the row chain and the configurations. At that acceptance cycle both runs are idle with HS empty. The arbitration memory `rr` may differ; it is harmless in FULL because the grant then has one candidate (g = 0).
- **Requirement, stated as X-6 from a shifted R-pair (review R-16 finding A7):** let δ = t(E3) − t(ENG-R) be the difference of the two acceptance cycles. **If** the environment from that acceptance on is time-invariant (every input of the FULL part presented to E3 at cycle t + δ equals ENG-R's at t, for both partitions' ports, which requires that partition 1's pending loader writes and configuration actions have the same offset δ), then the FULL part is cycle-identical up to δ: out_E3(t + δ) = out_ENG-R(t) until the next mode change. If a partition's own offset differs (δq ≠ δ), the FULL part is compared only by (e) and (f), and that case is put to the Architecture with AQ-2.
- No FULL-originated difference is permitted.
- A later return to SPLIT starts again from an R-related (shifted) state; (a) to (f) apply to it with its own first contention cycle.
- **This is the whole extent of M2-A1 in FULL**: a shift inherited from the SPLIT part, no FULL-originated difference. If the Architecture reads CLR-6 "SPLIT only" as excluding even the inherited shift, M2-A1 cannot be met by any engine that differs in SPLIT at all; that reading is put to the Architecture as AQ-2 (docs/315).

## 6. Evidence (none exists; none authorized)

| # | evidence | from |
|---|---|---|
| X-6 | relational product machine, E3 against ENG-R: from any R-related pair, under **"no ENG-R `want_n = 2'b11` cycle"** (HSR-2's form, stronger than "no `fin` cycle": it also covers `fin` cycles that are not arbitration events, review R-16 A2), all M2-C outputs equal and R preserved (an inductive relation, not from reset) | (a), (b), (c) |
| X-6c | a reachability cover of the section 2 state (a `fin` cycle that is not `want_n = 2'b11`), when an elaboration is released | section 2 |
| X-6a | at an ENG-R arbitration event in an R-related state, the event exists on E3 too (the same `want_n = 2'b11`) | (b) |
| X-7 | two-copy relation with per-partition stream ghosts under the transaction-relative environment: (e), (f), and the propagation set of section 4 (every other output cycle-identical) | after the owner records M2-A1 |
| X-7f | the FULL part after a mode change: X-6 from a shifted R-pair under a time-invariant environment | section 5 |

## 7. What M2-A1 r2 does not do

It does not cover abort-cleanup timing (that is M2-A2, docs/314 section 3.6, CUD-3), any FULL-originated difference, any product sequence (outside the domain), or any output not in section 4.

## 8. Non-author review R-16

A reviewer who did not write this document read it against aix-arch `docs/161` HSR-2 to HSR-4, `docs/159` CLR-1 to CLR-7 and E2. Read-only; nothing run.

| # | finding | class | disposition |
|---|---|---|---|
| A1 | section 2's static argument holds; keeping `fin` relaxes nothing; add a reachability cover | note | X-6c added |
| A2 | (b) lacks evidence for `fin` cycles that are not arbitration events | NB | X-6 stated under "no ENG-R `want_n = 2'b11`" |
| A3 | (d) left out abort: an abort at an absolute cycle hits different rows on shifted runs, breaking CLR-5 | **BLOCKING** | **fixed:** (d-1) presents aborts at the same position relative to p's events |
| A4 | shared inputs (`mode_req`, the configuration port, shared loader ports, `shared_b1` / `b_use`) cannot belong to one partition's environment; the mode-change item was not narrow | **BLOCKING** | **fixed:** (d-4) one fixed merge rule; mode changes presented only in all-idle cycles; shared-port shifts are input-relation consequences (AQ-2b); `b_use` mixing listed |
| A5 | (d) restricted the whole domain; `stall` relativity undefined | **BLOCKING** | **fixed:** (d-0) identical cycle-timed inputs before t₀, replay only from t₀; (d-3) launch-relative `stall` |
| A6 | `cf_ok` / `cf_refused` shift by the input relation, not the chain | NB | relabelled; AQ-2b |
| A7 | section 5 unproven, close to a general shift; δq ≠ δ; `rr` | NB | restated as X-6 from a shifted R-pair under a time-invariant environment; δq ≠ δ to the Architecture; AQ-2 open |
| A8 | "CL-1b resolved" should be "proposed resolution"; section 8 empty | note | corrected |

After the fixes no blocking finding remains open. **M2-A1 r2 is submitted as a reviewed proposal; it is not recorded and does not close M-2.**
