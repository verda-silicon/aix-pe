# 308. PE-2 M-2 amendment M2-A1: SPLIT timing under contention (TD-1, TD-2). PROPOSED acceptance-criterion change, with its non-author review

> Status: **PROPOSED** (owner, docs/304 section 3; Architecture `docs/159` CLR-6 at aix-arch `9e49b72f`). It is recorded for the owner's decision as an acceptance-criterion change. **It does not amend M-2 by itself, does not close M-2 and does not change M-2's status (OPEN).** Until the owner accepts it, M-2 reads as written (docs/265: cycle identity with ENG-R), and no E3 evidence may claim M-2 through it (CLR-7).
> - It replaces the draft of docs/302 section 3.2, which used a different contention definition (ENG-R's `want_n = 11`, worded through "convertible" in docs/297 X-6). CLR-3 requires the definition below.
> - Non-author review: section 5 (R-14).

## 1. Scope

- **Engines compared:** the HS-A corrective implementation **E3** (docs/307) against the accepted Stage 3 engine **ENG-R** (`pe2/stage3/rtl/mx_stream_r.v`), as M-2 / C-2.
- **Domain:** legal shapes only (E4-94; `docs/159` KXI-6). A start outside the legal shape domain is evidenced separately (D-K′, KL-2; docs/307 section 3).
- **Mode:** SPLIT only. FULL is not amended.

## 2. Definitions

- **Final, non-squashed, unaccepted row of partition p (over every row of every valid slot, review R-14 finding A1):** a row r of a valid slot s of p with `!sq[s]`, not `snf[s]` (a product's LAST has launched), `scd[s] = 0`, `r ≤ sel[s]`, and not yet externally accepted (`r ≥ dr[p]` if s is p's draining slot `{p, dsl[p]}`; every row if s is p's newer slot, whose rows are accepted only after the older slot has drained). Written as a predicate of the engine state:
  `fin[p] = OR over p's two slots s of ( sv[s] && !sq[s] && !snf[s] && scd[s] = 0 && (s != {p, dsl[p]} || dr[p] <= sel[s]) )`.
- **Contention cycle (CLR-3):** a cycle in which **both partitions have a final, non-squashed row that has not been externally accepted, whether or not either row is held internally**: `fin[0] && fin[1]`. It reads only slots, finality, squash state and the drain pointer, which ENG-R also has (ENG-R has no `snf`; there the term is absent).
- **This is not ENG-R's `want_n = 11`.** `want_n[p]` reads only the drain-head row `dr[p]`. A newer slot of p can have a final row while the drain head is not final (the older job's final rows all accepted, its next row not yet final). CLR-3 counts that cycle; `want_n = 11` does not. The draft of docs/302 section 3.1 (and the first draft of this section) used `want_n = 11` and is withdrawn.
- **External acceptance (BRA-4):** an engine-enabled cycle with p's offer and p's own consumer ready (`out_valid[p] && out_ready[p]`).
- **Excepted sequence:** an input sequence that contains at least one contention cycle **on ENG-R's run** (`fin[0] && fin[1]` evaluated on ENG-R). This is well defined without any further argument, and it is the restriction X-6 uses: an assumption over ENG-R's own state.

**Engine independence (conditional; X-6a, review R-14 finding A2).** *If* X-6 is established with a relational invariant that includes the slot state `fin` reads (`sv`, `sq`, `snf`, `scd`, `sel`, `dr`, `dsl`), then on the prefix before ENG-R's first contention cycle t₀ both engines have the same `fin`, so t₀ is also E3's first contention cycle. No such invariant exists yet: output identity alone would not imply it. X-6a is therefore an obligation, not a premise of this text.

- TD-2 case of CLR-3: q's row held in HS_q (q's consumer not ready) while p's row is final. q's held row is final, non-squashed and unaccepted, so the cycle **is** a contention cycle. The docs/297 wording ("convertible") excluded it; this definition does not.

## 3. Retained: cycle identity (CLR-2)

On every input sequence that is **not excepted**, E3's outputs equal ENG-R's **cycle for cycle**, as M-2 is written:
- every FULL sequence;
- every SPLIT sequence without a contention cycle;
- **failed launches included** (E4-92), as are aborts, refusals and configuration actions on these sequences.

## 4. The amendment text (proposed)

> **M2-A1.** For an excepted sequence (section 2), the cycle-for-cycle comparison of M-2 is replaced by **per-partition stream equivalence**, with each partition's environment given as the same transaction sequence on both engines (so that a shifted `ready` does not change what is presented).
>
> **(0) Prefix:** on an excepted sequence, cycle identity is kept on the prefix before ENG-R's first contention cycle t₀.
>
> **(1) Never relaxed (CLR-5), for each partition p:**
> - (a) **numerical:** every result word, bit for bit;
> - (b) **transaction:** the same accepted starts and the same refusals, with the same outcomes, in the same order; the same rows in the same output order, each accepted exactly once; the same identities (partition, job or product tag, row index, last mark); the same completion and abort-completion indications, one per job or product, in order; the same failure, fault, held-ERROR and cleanup semantics (E4-88 to E4-92); the same configuration states, in the same order. **A difference in any of these is not a timing difference and is not permitted.**
>
> **(2) Permitted, timing only, and only these (CLR-4):**
> - **TD-1:** both partitions' consumers ready: E3 alternates the shared converter on each conversion with two candidates, where ENG-R at CARB = 1 stays with the partition last served;
> - **TD-2:** q's consumer not ready: E3 holds q's row in HS_q and serves p, where ENG-R blocks p.
>
> The difference permitted is, **literally as CLR-4 states it**: the engine-enabled cycles at which rows are offered and accepted in contention, and the cycles of the same partition's later events that follow from those acceptances: **the `done` pulse, the release of row ownership, and therefore the cycles at which that partition's later starts are ready.** Nothing else is permitted by M2-A1.
>
> **(2a) Consequences NOT covered by this text, sent to the Architecture as CL-1b (review R-14 finding A3):** a later start that is ready later is also accepted, launched and computed later, so in an excepted sequence the following of p's events can also move: launch and a failed launch (`lc_fail`); finality of later rows (through `conflict` on a row released later); `abt_done`, `slk_valid`, `a_use` / `b_use`, the configuration transitions at `end_ref`; and, cross-partition, the cycle at which a mode request becomes acceptable (`mode_ok` needs both partitions idle), which then also shifts q. A shifted launch reads the operand buffers and maxima at a different cycle: with cycle-timed loader writes this could change a launch-check outcome, which (1) forbids, so the comparator must present loader writes in an order fixed against `a_use` / `b_use` (section 4 (4)). After a return to FULL, an excepted sequence's FULL part is also offset in time, which "SPLIT only" (CLR-6) does not cover. **Until the Architecture answers CL-1b, M2-A1 claims none of (2a); X-7 would have to fail any sequence where one of them occurs.**
>
> **(4) Comparator (CLR-6, review R-14 finding A5).** Each partition's environment is the same transaction sequence on both engines: p's starts with all their fields, aborts, acknowledgments, configuration actions, and p's loader writes, each presented when the engine is ready for it (a write to a context only when `a_use` / `b_use` shows the context free, ordered against p's starts). `out_ready[p]` and `stall[p]` stay **cycle-timed inputs** shared by both runs (TD-2 is defined by a timed `out_ready`); a transaction is presented again until accepted, so a shifted `ready` does not change what is presented.
>
> **(3) Not amended:** FULL; SPLIT without contention; (1) in every cycle of every sequence; the other acceptance criteria; M-2's status.
>
> **Reason (MTX-5):** ENG-R's shared converter offers combinational data and meets neither E4-105 nor E4-106 under contention.

## 5. Evidence it would require (none exists; none authorized)

| # | evidence | on |
|---|---|---|
| X-6 | relational product machine (as `e2_pm1` / `e2_pm2m`), E3 against ENG-R, cycle identity of all outputs **and** of the row state of section 2, under the named restriction "ENG-R has no contention cycle" (an assumption over ENG-R's own state); FULL unrestricted | E3 |
| X-7 | two-copy relation with per-partition FIFO ghosts of accepted rows, completions, refusals and configuration states; the environment of each partition presented as the same transaction sequence; checks (1) | E3, only after the owner records M2-A1 |
| X-6a | the engine-independence argument of section 2 as a checked lemma: on the first contention cycle of ENG-R, E3 also has one (falls out of X-6's invariant) | E3 |

## 6. Non-author review R-14 (criterion amendment)

A reviewer who did not write this document read it against aix-arch `docs/159` (CLR-1 to CLR-7) at `9e49b72f`, `docs/157` at `ce05a3e0` and E2. Read-only; nothing run.

| # | finding | class | disposition |
|---|---|---|---|
| A1 | the contention definition was ENG-R's `want_n = 11` (drain-head row only), not CLR-3: a newer slot's final row while the drain head is not final is contention under CLR-3 | **BLOCKING** | **fixed:** `fin[p]` over every row of every valid slot (section 2) |
| A2 | engine independence written as established; the X-6 row-state invariant does not exist | NB | **fixed:** "excepted" defined on ENG-R's run; independence is the conditional obligation X-6a |
| A3 | the list of later events went beyond CLR-4 (launch, `lc_fail`, finality, `abt_done`, `slk_valid`, `a_use` / `b_use`, `end_ref`, cross-partition mode-change acceptability); "exhaustively" contradicted CL-1b; FULL after an excepted SPLIT part | **BLOCKING** | **fixed:** (2) is CLR-4's literal list; the rest is (2a), claimed by nothing and sent to the Architecture as CL-1b; prefix identity stated as (0) |
| A4 | CLR-5's closing sentence missing | NB | added |
| A5 | the comparator was named, not defined | NB | (4) added |
| A6 | CLR-7 respected; docs/307's "with ENG-R through E2's M-2 evidence" should be conditional (M-2 is OPEN) | note | corrected in docs/307 |

No blocking finding remains. **M2-A1 does not close M-2 and does not change its status.**
