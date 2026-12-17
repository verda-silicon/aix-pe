# 117. PE-2 P4 submission: microarchitecture specification, for the dedicated P4 review

> Status: SUBMISSION FOR REVIEW. **Stopped at the P4 review.** P4 was specification only: no RTL was written or changed, no simulation, formal or
> synthesis run was made, no model was run (the Gate A budgets were not touched: `results/` and `model/` are identical to the Gate B commit `c2b9d05`),
> no contract amendment applied, no production default changed, `aix-arch` read only (`main` `279919eb`). PE-1.5 stays CONDITIONAL ARCHITECTURAL CLOSURE;
> VERIFICATION OBLIGATIONS OPEN; tag `pe1_5-conditional-closure` = `be36f63`. P5 is not started and not authorized. **No implementation
> authorization exists** until the numerical contract and the integration entry gates have been reviewed (owner, docs/111).

## 1. What is submitted (docs/111 item 12)

| subject | where |
|---|---|
| integrated PE top and module boundaries | docs/112 section 1 |
| command and descriptor interfaces | docs/115 |
| tile sequencer state machines | docs/112 section 3 |
| operand-context manager | docs/112 section 4 |
| persistent accumulator lifecycle | docs/112 section 5; docs/114 sections 3 to 5; docs/115 section 5 |
| engine interface refinements | docs/114 |
| product-wide exponent metadata | docs/113 section 5 |
| L1 and external-service interfaces | docs/112 section 7 |
| queue and credit configuration | docs/112 section 8 |
| backpressure, completion, abort, reset | docs/112 section 9 |
| cross-component correctness invariants | docs/112 section 10; ENG-V1 to ENG-V9 (docs/114); S-G1 to S-G9 (docs/115) |
| parameter and scale definitions | docs/112 section 11 |
| storage and bandwidth requirements | docs/112 section 12; docs/113 section 7 |
| implementation complexity and physical-feasibility risks | docs/112 section 13 |
| updated discrepancies and inherited obligations | sections 4, 5 below; docs/101 section 6 |
| the separate Architecture Decision Request | docs/116 |
| the owner's decision as recorded | docs/111 |

## 2. The specification in brief

- **Top:** six new control modules (command table, tile sequencer, product tracker, operand-context manager, transfer issuer, system-operation
  issuer) around the existing engine (refined on paper), L0, DMA and the PE-1.5 L1; the external-service endpoint is a boundary whose only
  implementation is the stand-in agent.
- **Sequencing:** in order per partition, two commands in progress per partition for overlap; no lookahead.
- **Contexts:** two operand contexts per buffer (turnover per block), ONE accumulator context per partition (one live product, no preemption, no spill).
- **Accumulation (CONDITIONAL):** FIRST / CONT / LAST blocks of a logical product; accumulators persist in the engine; one conversion at the end;
  references delivered with the first block and checked against every block; abort discards.
- **Representation (PROVISIONAL):** static W = 56, S = 24, KPRODUCT_MAX = 32768: the smallest power of two covering every listed workload's longest
  reduction (d_ff = 29,568), with single-job results bit-identical to today.
- **Queues and credits:** static capacities with bounded runtime limits; three profiles (2 / 4, 4 / 8, 8 / 16); a shared pool of as many credits as
  operations in both directions never binds in the stand-in's protocol, which is all the 2 : 1 means.

## 3. Model and validation disposition (owner, docs/111 item 1), restated without change

Holdout thresholds met at 8 x 8, 16 x 16, 64 x 64 in the cycle model's REFERENCE mode only; **32 x 32 is unvalidated**; the start-up constant was
calibrated on development data; Model V2 is unchanged and the PE-2 extension is separately versioned (`pe2-m0.2`); the gated-interface class is the
weakest, with wrong stall attribution on some runs; buffer-level maxima are not predicted. Everything this specification takes from the model about
context counts, sequencing policy, in-flight and credit capacities beyond the exercised points, K-block size and the accumulation mechanism is
MODEL-ONLY. **Neither the sequencer nor the accumulation mechanism is RTL validated.** Findings of P4 that QUALIFY Gate B statements:

| Gate B statement | qualification found in P4 |
|---|---|
| resident accumulation, K = 512: 4,600 cycles | excludes reference delivery (small, unquantified), any sidecar reduction, any pre-scan (which would add about 3,000 cycles and make it slower than per-block conversion), and all engine-change timing (docs/113 section 7) |
| "no change of `mx_cell`'s datapath"; S "a parameter today" | S is a literal in the cell's datapath; the proposal now keeps S = 24 and widens W, which changes every cell's accumulator width (docs/113 section 8) |
| product-wide references make K-blocking "numerically invisible" | for EXACT references; and B is not uniformly more accurate than binary32 combination (docs/116 section 4) |
| a resident product is the fastest mechanism | it also raises the operand demand of a block stream to 1.00 of the link: long products run with zero bandwidth margin (docs/113 section 7) |

## 4. Upstream architecture discrepancies (reported; `aix-arch` not modified)

| id | discrepancy or gap | kind | change since Gate B |
|---|---|---|---|
| AD-1 | no mechanism for PE-local accumulation across K-blocks upstream | GAP | specified conditionally (docs/114) |
| AD-2 | docs/42: "Blocks are combined in binary32"; PE-2 is required to accumulate at accumulator precision | **DISCREPANCY** | Architecture Decision Request docs/116 (A / B / C) |
| AD-2b | the pinned window (W = 48, S = 24) has growth bits for K <= 128 only | consequence of AD-2 | proposal W = 56, S = 24, KPRODUCT_MAX = 32768; lowering S is withdrawn |
| AD-3 | no command set or completion semantics for a streaming PE; the ISA draft cannot express continuation of a product | GAP | PE-local interface specified (docs/115); the ISA side stays upstream's |
| AD-4 | the external-service contract exists only as the stand-in agent's proof assumptions | GAP | first statement of PE2-IF-EXT (docs/112 section 7), PROPOSED |
| AD-5 | the provisional roadmap places commands and K-blocking later | superseded by docs/99 | none |
| AD-6 | no operand metadata (reference exponents) in any upstream format; PE-2 does not produce BF16 tensors, so run-time references are an obligation of the epilogue / vector unit / compiler | GAP; **blocking for direction B** | made precise (docs/113 section 5, docs/116 section 6) |
| AD-7 (new) | the longest reduction length the architecture intends ONE PE to execute is not stated (the cost model shards output columns, leaving K whole) | GAP | KPRODUCT_MAX = 32768 is a provisional feasibility target only |

## 5. Inherited obligations (nothing waived, upgraded or reinterpreted; register: docs/101 section 6)

| obligation | status after P4 |
|---|---|
| OB-2, OB-3 | unchanged: mandatory safety review gates before integrated RTL implementation. P4 adds no evidence |
| OB-8 | unchanged: NOT ESTABLISHED; mandatory integration entry gate. It appears in the specification as invariant X-9 / Q-5 and is not assumed |
| AC-70 | unchanged: PARTIALLY SATISFIED; amendment not applied; the specification does not use the lane bounds |
| C1, C2, C3 | unchanged: open, before integrated RTL implementation. The issuer-side statements they need are S-G1, S-G3, S-G4, S-G5 and X-4: PROPOSED, not proofs |
| AC-73 | the owner APPROVED mapping the reduced-scale runs of P3 (18 at 8 x 8, 24 at 16 x 16, 2 at 32 x 32) to it; disposition stays PARTIALLY SATISFIED |
| AC-75 | section 6 below (the analysis the owner asked for) |
| AC-76 | unchanged; two new places where it matters are named (risks R-2, R-3) |
| AC-57, AC-79, AC-80, C5, C6, C7, the top-level check | unchanged dispositions and proposed milestones, unconfirmed |
| AC-38 / AC-81, Docker, verification infrastructure (docs/94) | unchanged: NO CI RESULT; nothing was run in P4 |
| NEW obligations created by this specification (all open) | ENG-V1 to ENG-V9; S-G1 to S-G9; X-1 to X-10; Q-4; the upstream decision of docs/116; the metadata producers (AD-6) |

## 6. AC-75: does aligning its remaining half with AC-76 defer a functional-safety obligation?

**The exact requirement** (docs/101): "Registered descriptor validation and registered memory-interface boundaries are investigated, with their
overhead in cycles and credits quantified." Disposition PARTIALLY SATISFIED (owner, docs/80).

| part of the text | what it requires | state | safety content |
|---|---|---|---|
| "registered descriptor validation ... investigated ... overhead in cycles" | an investigation and a quantity | DONE in stage f (three variants; the registered boundary a negative result behind its parameter) | the SAFETY of the registered check is not AC-75's: it is the registered-permission clauses of docs/60 and their guard checks, with OB-2 / OB-3 pending review |
| "registered memory-interface boundaries are investigated" | an investigation of where registers could cut the paths between the L1's channels and its banks | NOT DONE: none was built | none in the text: it asks for an investigation |
| "overhead in cycles and credits quantified" | two numbers | cycles: done for the validation half; credits: not done | none |

**Analysis.** (1) The criterion's verbs are "investigated" and "quantified": it obliges a study and numbers, not a property of the design. (2) The
candidate configuration contains no registered boundary inside the memory interface (`L1RLAT = 1`, no such parameter set), so no behaviour of the
selected design is unverified BECAUSE of the missing study. (3) The functional properties a registered memory-interface boundary WOULD touch are
tracked under their own identifiers and are not moved by this alignment: response-pipeline and round-trip alignment at higher read latency (C5),
parameter sensitivity (C6), the composed read ownership (OB-3), bank service bounds (AC-70). (4) The P4 specification adds no register at the L1's
memory interface; its new timing-relevant logic is in the engine (risks R-2, R-3), outside AC-75's subject.

**Conclusion offered for the owner's decision: no functional-safety obligation is deferred by the alignment, ON ONE CONDITION** that should be recorded
with it: if a registered boundary inside the memory interface is ever proposed (in P5 or at the physical feasibility review), it is a design change, and
before it is used (a) AC-75's quantification is due for it, and (b) its functional consequences fall under C5 / C6 / OB-3 for the new latency, which
must then be re-established for that configuration. Limit of this analysis: it is a reading of the requirement text and the register; it is not a check.

## 7. Additional modelling: bounded follow-ups PROPOSED (none run; the unused Gate A budget is not assumed to be available)

| id | question | what | bound proposed | evidence class it would give |
|---|---|---|---|---|
| F-1 | typical accuracy of direction B against A and against the exact sum for K up to 32768 (docs/116) | a software study with the pinned numerics model read from `aix-arch` (not modified), extended locally by a product-level function; the distributions of aix-arch docs/42 plus cross-block cancellation; W / S of docs/113 section 4 | at most 6 distributions x 5 product lengths x 3 (W, S) settings, fixed seeds, recorded before execution | software numerical results; no RTL |
| F-2 | long products in the cycle model: K = 4096 ... 32768, with reference delivery cost and the three profiles | an extension of `pe2-m0` (separately versioned; V2 untouched) | at most 48 model configurations | MODEL-ONLY |
| F-3 | head-of-line blocking of mixed workloads (long products among single jobs, FULL against SPLIT) | the same extension | at most 24 model configurations | MODEL-ONLY |

No RTL simulation is proposed. Without F-1 the choice among A, B and C rests on worst-case bounds only.

## 8. Decisions requested at the P4 review

1. **docs/116** (architecture level): A, B or C; W, S, KPRODUCT_MAX; exact or valid references; the metadata definition and its producers.
2. **Accumulator contexts:** one live product per PARTITION (two in SPLIT, on disjoint rows), or strictly one per PE?
3. **Engine change set** (docs/114 D1 to D11, ENG-C1, ENG-V1 to ENG-V9): accepted as the specification an implementation would follow, if B or C?
4. **Command interface** (docs/115): fields, refusal codes, lifecycle rules L-1 to L-8; is the PE the issuer of the system-side operations (ACQUIRE,
   REFILL, SEAL, DRAIN, RELEASE) for the regions its commands name, as specified, with placement decided upstream?
5. **Issuer guarantees** S-G1 to S-G9 and invariants X-1 to X-10 as implementation-contract requirements (PE2-R-08)?
6. **External-service contract** PE2-IF-EXT as stated; the endpoint as a boundary bound to the stand-in agent; the three profiles as candidates; which
   profile is the P5 starting point?
7. **Long products:** is the occupancy (a K = 32768 product holds its partition for 33,000 to 49,000 cycles at 64 x 64 with zero operand-bandwidth
   margin) acceptable, or is a wider link, a lower KPRODUCT_MAX, or K sharding across PEs wanted?
8. **AC-75:** the conclusion and condition of section 6.
9. **Follow-ups** F-1 to F-3: authorize, change or drop.
10. **Entry gates before any implementation authorization:** OB-2, OB-3 review; OB-8; C1 to C3; the docs/116 decision; AD-6. Is the list complete?
