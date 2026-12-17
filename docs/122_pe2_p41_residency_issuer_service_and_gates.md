# 122. PE-2 P4.1: product residency in FULL and SPLIT; engine refinement stages; region-authorization boundary; external-service assumptions; entry gates; physical risks

> Status: P4.1 REVIEW MATERIAL, PROPOSED. Refines the provisional specification docs/112, 114, 115 as the owner's decision (docs/118) asks. No RTL
> exists or was changed; performance statements are MODEL-ONLY (docs/120); every guarantee and invariant below is a REQUIREMENT, not a proof.

## 1. Product residency

**Recommendation: one live logical product per independently operating compute partition, i.e. one in FULL and up to two in SPLIT, with the conditions
below; the one-product-per-PE restriction is kept as a configuration-level FALLBACK.** Basis (preregistered rule, docs/119 section 4): two live products
in SPLIT improve total cycles by 12 %, 16 % and 12 % on the three mixtures (MODEL-ONLY), and the independence analysis finds no shared STATE:

| what each partition must maintain independently (owner's list) | in the specification | shared with the other partition? |
|---|---|---|
| product identity | product tracker record per partition (docs/112 section 3) | no |
| accumulator state | the partition's own rows (rows < R/2, rows >= R/2); `own` bits per row | no (disjoint rows; ENG-V9 must re-establish that a job in one half never writes the other) |
| reference exponents | `aref` per row (hence per partition); **`bref` per partition**, also when the B operand is shared (two register sets of C bytes) | no |
| K-block progress | block index and running K per partition | no state; a CONTROL coupling when B is shared (below) |
| completion | per command; in acceptance order per partition (L-2) | no |
| abort and reset | `prod_abort` per partition; the flush must clear only that partition's valid chain and ownership. **Today's `mode_flush` clears the whole row chain: a per-partition flush is a NEW requirement (added to D10 of docs/114)** | reset is common |
| output drain | each product drains its own rows once | **the converter bank is shared in the candidate (`NCB = 1`)**: two products finalizing together alternate row by row (`CARB`); a performance coupling at finalization only, not a correctness dependency |

| shared resource | effect | disposition |
|---|---|---|
| operand contexts | A contexts are per half: independent. B: partition 0 uses B0, partition 1 uses B1, or reads B0 when `shared_b1`. **With a shared B the two products advance in lockstep** (the B block is replaced only when both have consumed it): a control dependency | allowed only when the two live products are the two halves of ONE logical product (the case modelled); two unrelated live products use separate B buffers. **The approved operand-context capacity (two per buffer) is not increased** |
| mode | a live product pins SPLIT: no FULL job can run until both partitions are idle | a starvation risk for FULL work: the issuer's to manage; stated in the contract |
| L1 port, DMA-IN / DMA-OUT, external credits | one PE port and one credit pool serve both streams: under 4 / 8 the other partition's traffic lengthens a product's blocks by 1.5 %; under 2 / 4 at latency 128 by 48 % | performance coupling; a reason for the 4 / 8 starting profile |
| command table, sequencer | one table; one sequencer instance per partition | none |

**Fallback.** `one live product per PE` (a second FIRST is refused while any product is live) costs no hardware beyond a comparison at acceptance and
is retained as a CONFIGURE-time restriction. In the model it isolates short products but costs 24 to 48 % in total cycles (`S_R1`). Not introduced:
preemption, spill / reload, switching between unfinished products.

**Head-of-line blocking** is inherent in non-preemptive long products (docs/120 section 4): bounded by one product (about 42,000 cycles at K = 32768),
moved between items by the issuer's order, removable inside one PE only by dedicating a partition (at the throughput cost above).

## 2. Engine refinement: separated implementation stages (for a FUTURE plan; none authorized)

| stage | content | exit evidence required | obligations |
|---|---|---|---|
| E0 existing-engine compatibility | the refined engine with every new input tied off (`kpos` = SINGLE, no references), W = 48 | equivalence with `mx_stream` (cycle and bit) | ENG-C1, ENG-V1 |
| E1 accumulator datapath widening | W 48 to 56 in every cell and in the converter; nothing else. **A compute-datapath change of all R x C cells** | single jobs still identical (ENG-V1 at W = 56); no overflow invariant; timing of the cell adder and the converter attributed (AC-76) | ENG-V1, ENG-V2 |
| E2 product-wide reference support | reference registers, the deficit multiplexers, the launch check; still one job per product | references equal to the block maxima reproduce E1; a higher reference shifts as specified; an underestimate is refused | ENG-V5, ENG-V6 |
| E3 persistent accumulator control | `kpos`, suppressed `first`, ownership across blocks, no drain for non-final blocks, FINAL, abort with per-partition flush | ownership and drain accounting | ENG-V3, ENG-V7, ENG-V8, ENG-V9 |
| E4 multi-K-block numerical behaviour | products of several blocks against the software reference (`pe2-n1`): partitions, order, stalls | bit equality with the software reference for every partition tried; stall invariance | ENG-V4 |
| E5 sequencer and context-manager integration | the new control around the engine | the cross-component invariants | X-1 to X-10, S-G1 to S-G9 |

E0 to E4 are ISOLATED COMPONENT refinement of the engine (they need neither the L1 nor the sequencer); E5 is integrated implementation. All nine
verification obligations ENG-V1 to ENG-V9 are preserved. No physical feasibility follows from storage-bit counts.

## 3. Region-authorization boundary and responsibilities

**Rule.** The PE issues a system-side operation (ACQUIRE, REFILL, SEAL, DRAIN, RELEASE) only for an L1 region entry and word range that an ACCEPTED
command names explicitly in a SOURCE or DESTINATION descriptor, and only the operations that descriptor implies. It has no other authority.

| responsibility | upstream system (global processor, compiler, allocator) | PE sequencer (CQ, SEQ, SOI, TI) | external service |
|---|---|---|---|
| allocation of L1 space: which entry, which range, for which data, for how long | **decides**; names them in commands; guarantees that concurrently accepted commands do not name overlapping regions for conflicting uses | never chooses an entry or a range; refuses a command outside the configured window; does not detect upstream's overlaps beyond what the L1's ownership table refuses | none |
| address mapping: what an external address or handle means | **decides**; passes `ext` in the descriptor | passes `ext` through UNINTERPRETED | interprets it |
| scheduling: order of commands, cross-PE dependencies, retries, aging of long products | **decides** | executes in acceptance order per partition; honours local dependencies; never reorders, never retries (RF-2) | none |
| ownership operations on a named region | holds the managing right it configures for the PE port | issues ACQUIRE before first use as writer or for a fetch; SEAL after its last write / read-out; RELEASE only when the descriptor says `release` and no accepted command names the entry; uses only generations it was returned or given | none |
| data movement external <-> L1 for a named region | none | issues REFILL (`fetch`) and DRAIN (`export`) for exactly the named range | performs it under PE2-IF-EXT |
| credits and in-flight limits | sets the runtime limits (CONFIGURE), within the static capacity | respects them | honours bounded service |
| what the PE can NOT do | - | acquire, write, seal, release or drain a region no accepted command names; allocate; choose placement; map addresses; start work it was not commanded | - |

**Enforcement.** Requirement AUTH-1 (new, mandatory): every operation SOI issues is attributable to exactly one accepted command and lies inside that
command's named entry and range (an invariant over SOI's outstanding table and the command table; it extends S-G2 and X-7). The L1's own checks (window,
ownership, generation) remain the last line: they refuse, they do not replace AUTH-1.

**Mandatory implementation-contract requirements (owner, docs/118 item 5):** S-G1 to S-G9 (docs/115 section 6), X-1 to X-10 and Q-4 (docs/112
sections 8, 10), AUTH-1. All are PROPOSED statements about RTL that does not exist; none is proved. **C1, C2, C3 remain OPEN** obligations; S-G1, S-G3,
S-G4, S-G5 and X-4 are the issuer-side statements they need and do not discharge them.

## 4. External service and concurrency

Profiles (specification candidates, not production defaults): **4 in flight / 8 shared credits = the provisional P5 planning starting point**; 2 / 4 =
compatibility; 8 / 16 = high concurrency. Operation capacity (XOPW, XOPR) and credit capacity (XCR) are INDEPENDENT parameters. Model results that
bear on the choice (docs/120): 2 / 4 costs a long product 22 % at latency 128 and both SPLIT arrangements 67 to 75 %; 4 / 8 hides latency 128;
only 8 / 16 hides latency 512.

**The two-to-one relation is specific to the stand-in agent.** It follows from three of ITS semantics: (i) a data operation makes exactly one external
request; (ii) a credit is held from that request's acceptance to the operation's last word; (iii) one pool is shared by two directions with equal
in-flight limits. Then credits held <= XOPW + XOPR, so XOPW + XOPR credits never bind. Change any of the three and the relation changes.

**Assumptions that must remain valid when the stand-in agent is replaced** (each is used by a result or an invariant of this program):

| assumption | used by |
|---|---|
| authorization before external effect: nothing is asked of the outside for an operation the L1 has not accepted | the ownership contract's "no side effect on refusal" (docs/60 RF-1) |
| exactly one response per accepted operation, also under flush | L-1, X-8 / Q-3, Q-4 |
| credit and operation conservation (Q-1, Q-2), whatever a credit denotes | PE2-R-06; the proofs A1 to A5 exist for the stand-in ONLY and must be re-established |
| data in request order per direction; whole words; persistence of offered data | S-G4, the L1 channels' assumptions |
| the word-account alignment between the endpoint and the L1 (Q-5) | **OB-8, NOT ESTABLISHED** for the stand-in either |
| bounded service of the external side (X-req, X-data) | conditional progress only (PE2-R-12) |
| flush returns every credit and leaves nothing outstanding outside | abort accounting X-10 |
| the cycle model's external component (latency, in-flight, credits, link width, gating) describes the endpoint | every MODEL-ONLY latency result; it describes the stand-in, validated only in the reference mode |

## 5. Remaining physical-feasibility risks (qualitative; no area, timing or power claim)

| risk | status after P4.1 |
|---|---|
| wider accumulator in every cell and a 56-bit converter (compute datapath) | open; AC-76 |
| reference multiplexers and the launch check on the operand-buffer-to-cell path | open; AC-76 |
| the operand load path as the long-product bottleneck | NEW (model-only finding): the limit is inside the PE (L0 to engine), on a path the model takes from closed forms and no RTL run of a resident product exists |
| per-partition flush and two reference register sets for SPLIT residency | NEW; small state, new control |
| zero-margin link | WITHDRAWN as stated in P4 (the link has margin in the model); replaced by sensitivity to latency, L1 read latency and gating (docs/120) |
| metadata producers upstream | open; outside PE-2 (AD-6) |
| formal scalability; unexercised endpoint capacities; model coverage of new mechanisms | unchanged from docs/112 section 13 |

## 6. Implementation entry gates (updated; NO implementation is authorized)

Every inherited obligation and deadline is preserved; an obligation not in this table is NOT waived (register: docs/101).

| gate | applies to ISOLATED component refinement (engine stages E0 to E4 of section 2) | applies to INTEGRATED implementation (E5 and the PE top) |
|---|---|---|
| approved architecture-level numerical semantics (docs/116 rev 2) | **yes, for E2 to E4** (they implement B's semantics); E0 and E1 are meaningful under A as well | yes |
| a feasible and specified metadata-producer contract, if B is selected | not for E0 to E3; **yes for accepting E4** as more than a component exercise | yes |
| approved P5 implementation contract and acceptance matrix | yes (per stage) | yes |
| verification-infrastructure readiness (docs/94) | yes | yes |
| Docker and CI at their established milestones (AC-38 / AC-81: still NO CI RESULT) | yes, at those milestones | yes |
| OB-2 and OB-3 independent composition review | no (L1-side; the engine is not involved) | **yes, before integrated RTL implementation** |
| OB-8 end-to-end progress and word-account alignment | no | **yes: mandatory integration entry gate** |
| C1, C2, C3 DMA-OUT ordering | no | **yes, before integrated RTL implementation** |
| AC-70 arbitration-contract resolution | no | **yes, before the scheduler (sequencer) contract is finalized** |
| approved external-service interface contract (PE2-IF-EXT) | no | yes |
| ENG-C1 and ENG-V1 to ENG-V9 | they ARE the exit criteria of E0 to E4 | prerequisites of E5 |
| S-G1 to S-G9, X-1 to X-10, Q-4, AUTH-1 stated in the implementation contract | no | yes |
| AC-76 full-scale path attribution; AC-75 under its condition | before any timing or physical decision on the widened datapath | before the PE-2 physical feasibility review |
| AC-57, AC-73, AC-79, AC-80, C5, C6, C7, the top-level check | unchanged dispositions and milestones | unchanged |
