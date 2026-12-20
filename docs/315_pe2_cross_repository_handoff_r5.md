# 315. PE-2 cross-repository handoff to the Architecture, after r5 (aix-arch `docs/161`, `docs/162` at `44a9dd77`)

> Status: **HANDOFF prepared** (owner, docs/311 S47-6). It changes nothing in any other repository; the sibling repositories are read only. Each item names the PE record it rests on, at branch `pe2/stage4.8`.
> - `docs/161` reviewed the PE at `6b11be31` (Stage 4.6). Stage 4.7 (`7ec0ced1`: docs/304 to docs/310) and Stage 4.8 (docs/311 to docs/316) are new to the Architecture.

## 1. Questions for the Architecture

| # | question | PE basis | PE position until answered |
|---|---|---|---|
| **AQ-1** | **HSR-2 equivalence.** HSR-2 reads ENG-R `want_n = 2'b11` as equivalent to CLR-3. `want_n[p]` reads only p's drain-head row; a static reading of E2 shows a reachable-looking state (p's newer slot has a final row while the older slot's final rows are all accepted, during a cycle with `stall[p]` or `conflict[p]`) in which p has a final, non-squashed, unaccepted row and `want_n[p] = 0`. Withdraw or restrict the HSR-2 equivalence sentence, or show it over reachable states | docs/313 section 2; docs/308 R-14 A1 | M2-A1 r2 keeps the all-valid-slot `fin` definition; differences may originate only at arbitration events (`want_n = 2'b11` in an R-related state) |
| **AQ-2** | **FULL after a SPLIT contention.** M2-A1 r2 section 5 admits, in a later FULL part, only a constant time shift inherited from the SPLIT part (cycle identity up to the shift, transaction-relative environment). Confirm that this is within CLR-6 "SPLIT only" and HSR-4 "only along the propagation chain" | docs/313 sections 4, 5 | no FULL-originated difference is claimed |
| **AQ-3** | **Odd R.** DKS-3 sets partition 1's SPLIT limit to R − H; DKS-4 requires the local predicate to equal NA-K's `a_shape1` (R / 2); E2's COMMIT bound for partition 1 is H. For odd R these differ (R − H = H + 1). The PE restricts D-K′'s parameter domain to even R (PART ≠ 0), checked at elaboration. Confirm, or state the bound for odd R | docs/314 section 1.1; `pe2/stage4.7/dk/mx_stream_pk.v` | even R only |
| **AQ-4** | **M2-A2.** CUD-3 requires a separate amendment for abort-cleanup timing under an asserted stall. M2-A2 (docs/314 section 3.6) is drafted narrowly: single-job sequences, from the first cycle `stall[p]` is asserted while p has squashed work; CLR-5 retained, q cycle-identical. q is cycle-identical except the presentation and acceptance cycle of a mode-changing start of q and what follows from it; stale `out_data` in non-valid cycles is listed. Confirm its scope before the PE owner records it | docs/314 sections 3.5, 3.6 | not recorded |
| **AQ-5** | **DA-4 and the cell pipeline.** D-A clears p's cell pipelines by gating `mx_cell`'s reset with a registered per-partition clear (`mx_cell` unchanged). Confirm that this is within the converter / arithmetic boundary (the contract keeps `mx_cell` unchanged), or name the alternative | docs/314 sections 3.2, 3.3 | design proposal |
| **AQ-2b** | **Shared inputs after a contention.** `mode_req`, the configuration port and the shared loader ports serve both partitions; from t₀ M2-A1 r2 presents their transactions by one fixed merge rule, so their presentation cycles (and `cf_ok` / `cf_refused`) may shift as an input-relation consequence. Confirm that this is within HSR-3 (d) | docs/313 (d-4), section 4 | not claimed beyond the stated rule |
| **AQ-7** | **End point of abort cleanup with new work.** CUD-1 ends cleanup with "p idle". If a new start is accepted after the abort (p is ready), p may never be idle; D-A uses "no aborted work remains" then. Confirm | docs/314 sections 3.2, 3.3 | that reading |
| **AQ-6** | **DF-1 out-of-order slot retirement.** DF-1 retires the faulted (newer) slot while an older slot still drains. Confirm that E4-64's "product record released" and BRA-10 (retirement not before the last row's acceptance) are read per job: the faulted product has no accepted rows, the older job's retirement is unchanged | docs/314 section 3.4 | design proposal |

## 2. Statements of the PE owner requested by r5

| r5 item | PE statement | record |
|---|---|---|
| STL-2 | **S-1 selected in direction:** `stall[p]` is an operand-availability or loader hold, owned by the future C-LDR contract; no driver and no service bound exist; G-A, G-F not used | docs/314 section 3.1 |
| CUD-2 | **D-A is a named delta of its own** (within D-CLEAN, not a part of D-HS), with regimes N and F | docs/314 section 3.2 |
| CUD-6 | **DF-1 (decoupled discard) chosen**; DF-2 not used | docs/314 section 3.4 |
| CUD-7 | the withdrawn PLS-5 (A) phrase is not used; the fault-cleanup bound starts at the cleanup request | docs/314 section 3.4 |
| DKS-3 | the check is applied at every start; the mode compared is `mode_req`; the commit-path check exists per mode (COMMIT `k_ok`, `mode_flush`) | docs/314 section 1.1 |
| DKS-4 | KL-0 (equality with `a_shape`) added | docs/314 section 1.3 |
| DKS-5 | an engine refusal is not an ISA fault or zero-work outcome | docs/314 section 1.2 |
| HSR-3 | M2-A1 r2 covers (a) to (e), plus (f) CLR-5; the propagation set lists every M2-C output | docs/313 |

## 3. Status for the obligation matrix (`docs/162`), as the PE records it

| XOM | PE status after Stage 4.8 | record |
|---|---|---|
| XOM-24 / XOM-24a | RF-1 diagnosed (Stage 4.7: staged n = 0); RF-1b executed (step DUT_FAILURE on `m8t_pnew`); **M8-L and M8-A NOT_RUN** (prerequisite); **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** M-5 I-l 64x64 base-only (accepted S47-1); Stage 4 not accepted | docs/306, docs/316 |
| XOM-23 | I-2C2 executed: TIMEOUT; the two steps NOT_RUN; I-2 open **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** | docs/316 |
| XOM-42 | M2-A1 r2 proposed with HSR-3 (a) to (e) and the `fin` definition (AQ-1); not recorded | docs/313 |
| XOM-51, XOM-56 to XOM-58 | D-A (regimes N / F), DF-1, S-1; M2-A2 drafted; nothing implemented | docs/314 |
| XOM-52, XOM-59 | D-K′ with R − H and KL-0; P1 **not executed**: the revised obligations need about 1,150 solver-s against 1,000 released, and the elaboration unit is undefined (amendment AM-P1) | docs/314 section 1.5 |
| XOM-54 | XK-0 16x16 separate covers executed (`c_xk_pk` reached; `c_xk_row`, `c_xk_col` TIMEOUT); **XK-0 at 64x64 NOT_RUN** (cover prerequisite); **[Corrected in Stage 4.9 (docs/320): the docs/316 ledger controls]** | docs/316 |
| XOM-44 (IO-K) | open upstream; not discharged by D-K′ | docs/314 section 1.2 |
| XOM-62 (WP-I) | the PE inputs to C-LDR (`stall[p]` meaning, OB-8) and C-ISS (engine refusals, zero extents) are in docs/314 sections 1.2 and 3.1 | — |

## 4. Not handed off

No RTL, no E3 file other than the unbuilt D-K′ candidate, no evidence for any E3 obligation. Nothing in this handoff closes an XOM item.
