# 264. PE-2 Stage 4: final joint reconciliation: clause mapping, contradiction disposition, decision disposition

> Status: **RECONCILIATION, documentation only** (owner, docs/262 section 13). PE text: S4C r2 = docs/255 with the amendments AM-1 to AM-19 of docs/263. Architecture text: `aix-arch` docs/134 revision 1 (E4-1 to E4-97), docs/135, docs/136, and the Stage 3 amendments docs/123 (A1), docs/126 (A2), docs/128 (C1), all read with `git show` at **`f59d8d75`**; `aix-arch` is not modified. **No item is resolved by precedence: each records the owner's decision if there is one, what each side's text says, and whether the two now agree.** Where the architecture text still says otherwise, the item is marked **PA** (pending architecture-side amendment: only the architecture owner can make it). The last column has three values: **NO**; **YES (RB-n)**, an unresolved mandatory semantic difference; **FREEZE CONDITION (PA-n)**, semantics decided by the owner and the architecture text still to be amended. An item the owner's review does not speak to is marked NOT ADDRESSED and is not counted as approved.

## 1. Final architecture-to-PE clause mapping (E4 revision 1 against S4C r2)

| E4 clauses | content | S4C r2 | relation |
|---|---|---|---|
| E4-1, E4-3 | one product in one partition; block positions; "a single block is FIRST and FINAL at once" | G-4; AM-2, AM-6 | same arithmetic. PE names the one-block product SINGLE and gives it no product state: **CX-14, PA-2** |
| E4-2 | a one-block product is the Stage 3 job | G-3, C-2, annex S | same |
| E4-4 | legal block shape ASSUMED; the engine compares nothing with KMAX | AM-3, N-1 | **differs: CX-3, PA-1** (owner: local check required) |
| E4-5, E4-72 | binding assumed; operand-load assumption | N-7, N-3, N-4; N-8 | same |
| E4-6 | block membership: what is compared locally is checked, the rest is assumed | L-5 with AM-11; N-2 | same (tag, successor index, shape) |
| E4-7 | outside the contract | G-6 | same |
| E4-8, E4-9, E4-11 | lifetime; one live product; local guarantee; exactly one terminal outcome | L-1, L-2, A-9, L-8, X-clauses | same |
| E4-10 | logical identity assigned outside the engine | N-2 | same |
| E4-12 | 1 <= Kd <= KPRODUCT_MAX, declared with the first block of EVERY product | AM-2: 2 <= KT for a persistent product; a standalone SINGLE declares NO total and has no K check | **differs for the one-block product:** in E4-3, E4-12, E4-14 it is FIRST and FINAL at once, declares Kd = k and is accepted only if k = Kd. Follows from the owner's decision on standalone jobs: **CX-14, PA-2** |
| E4-13, E4-73, E4-75 | accepted K; accumulated K; a faulted block is in Ka, never in Ks | K-6, K-7; AM-5 | same |
| E4-74 | exactly one term per accumulated inner index per element | annex B premise B-4; docs/265 M-5 | same |
| E4-14 | non-final: Ka + k < Kd; final: Ka + k = Kd; decided at presentation | AM-2 (k < KT for FIRST), K-4, K-5 | same |
| E4-15 | completion needs Ks = Ka = Kd | K-8; AM-5 | same |
| E4-16, E4-17 | three limits never substituted; terms per cell at most Ka | G-5; K-11 | same; "k <= KMAX assumed" in E4-16 is CX-3 |
| E4-18, E4-19, E4-24 | one configuration per product; meaning of references; several blocks need references | R-1, R-2; annex S | same |
| E4-20, E4-21 | IN USE from FIRST acceptance to retirement, through the whole output; EMPTY at every terminal outcome | R-3, R-8; AM-10 | same |
| E4-22 | cells outside the footprint | annex B (B-4 note) | same |
| E4-23, E4-30 | validation of every block on the data loaded; block maxima never enter alignment or scale of a product | R-4, R-6 | same |
| E4-76, E4-25, E4-26, E4-77, E4-27, E4-28, E4-29 | persistent state; initialization REPLACES; continuation ADDS; no intermediate conversion; retention; terms; independence | A-1 to A-5, A-7; L-6 | same. Block order: mathematical, not separately exercised (CX-2) |
| E4-31, E4-32, E4-78, E4-34, E4-36, E4-38, E4-83 | one scale per product; single source; the four-way association; continuation; finalization; validity is not association; the single job | R-5, R-6; docs/265 M-6 | same |
| E4-79, E4-33, E4-80, E4-81, E4-35, E4-82, E4-37 | direct derivation preferred; copies; lifetime under backpressure; concurrency per row; reuse; partitions; fault, abort, reset | AM-10; annex LT | same. Owner: direct derivation APPROVED for reference-enabled execution |
| E4-39 to E4-42 | bound; overflow is not an outcome; what it rests on; KPRODUCT_MAX provisional | A-6, AM-1, AM-14; docs/257 | same numbers. "provisional" in E4-42: **PA-4** (owner approved for isolated Stage 4) |
| E4-84 | overflow safety and K accounting established for the configuration at which acceptance is claimed; "a result at a reduced size supports a claim at that size only" (the architecture text itself marks it "differs in part"; JR-7) | docs/265 sections 1, 2: 64 x 64 by direct proof, sound abstraction, structural correspondence or non-circular composition | **differs in wording:** routes T-c and T-d use a 16 x 16 proof with an applicability argument, which the owner permits (docs/262 section 10): **CX-18, PA-3** |
| E4-43, E4-85, E4-86, E4-44 to E4-46, E4-87 | converter domain; K <= 129 sufficient; data bound per element; converter-input tuple; converted results; separation; AE-1; bounded set | V-1 to V-4; AM-12, AM-13 | same. Editorial: docs/135 BD-6, BD-19 assert that the bound is attained; the PE withdraws that as a claim (AM-12): PA-4 |
| E4-47 | refused block; changes nothing | X-1, X-2; G-7 | same; not-ready is kept apart (CX-16) |
| E4-48 to E4-52, E4-53 to E4-56 | first-block, continuation, final-block fault; no other finalization fault; invalidation; no early visibility; legitimate independent completion | X-3, X-10, X-11, L-7 | same |
| E4-88, E4-89, E4-91 | held product error; while held; cleanup | X-4, X-5; AM-7, AM-9 | same for persistent products. **Scope for a one-block product differs: CX-14, PA-2** |
| E4-90 | two states; whether references may be written while held is open (JR-4) | X-9; AM-8 | same; the open point is DECIDED: refused |
| E4-92 | Stage 3 transition preserved; single-job comparison after a fault open (JR-3) | AM-6 | DECIDED by the owner: standalone SINGLE unchanged. **PA-2** |
| E4-57 | reporting is local; IO-F1 to IO-F5 | X-13 | same |
| E4-58 to E4-61 | finalization once; conversion; completion once; slack report open | L-7, A-8, L-8; R-10 | same; slack over several blocks open on both sides (J-20) |
| E4-62, E4-93, E4-63, E4-64 | abort; abort during output; reset; retirement exactly once, release when no work remains | X-6, X-12, N-9, L-11, L-8; AM-9 | same |
| E4-65, E4-67, E4-68 | Stage 4 covers a product in FULL and in ONE partition; a product in each partition at once is a later stage; non-interference; the other partition may run jobs | L-1 ("up to two in SPLIT"), P-1 to P-4; AM-18; docs/265 M-11 | **differs: r1 L-1 permits two live products, which Stage 4 neither covers on the architecture side nor verifies: CX-20, RB-3** |
| E4-66 | mode lock: no change while a product is live, an error is held **or a configuration is not EMPTY** | L-10; AM-7, AM-15 | **differs in the last condition: CX-19, RB-2** |
| E4-69, E4-70, E4-71, E4-94 | conformance by converter-input tuple and by converted result where permitted; reference function not changed; evidence at the built configuration; compatibility | V-2 to V-4; C-1, C-2 | same; the tuple's reference source is open on both sides (**RB-1**) |
| E4-95 | "established by proof" only with base, step, cover and negative control | docs/265 section 1 (evidence by proof type) | **differs: CX-18, PA-3** (owner: do not require the four mechanically) |
| E4-96, E4-97 | the two carried obligations mandatory; no acceptance by precedent | docs/265 M-6, M-8, M-9; class M rule | same |

## 2. Disposition of the seventeen contradictions and gaps of docs/256, and two found in this reconciliation

| id | affected clauses | approved semantic decision | architecture-side disposition (at `f59d8d75`) | PE-side disposition | local enforcement or named assumption | acceptance evidence (docs/265) | blocks release? |
|---|---|---|---|---|---|---|---|
| CX-1 | PN-5 / E4-39, E4-42; A-6 | bound approved: T = 65,025 x 2^24; 2^55 - 511 x 2^39 at K = 32,768; both endpoints; arithmetic maximum 33,025; KPRODUCT_MAX = 32,768 approved for isolated Stage 4 (docs/262 section 2) | E4-39 has the same figures; docs/135 confirms. E4-42 still says "provisional": **PA-4** | AM-1, AM-14 | local: K accounting; nine premises mandatory | M-5 | FREEZE CONDITION (PA-4, editorial) |
| CX-2 | PN-6 / E4-29; A-7 | none new | E4-29 names division, block order, term order, timing; not the mode | A-7; block order mathematical | not applicable | M-10 (division, lengths, stalls) | NO |
| **CX-3** | V-e, PN-19 / E4-4, E4-16; K-2, N-1 | **local block-length check REQUIRED** for reference-enabled SINGLE, FIRST, CONT, LAST; legacy path unchanged; IO-K stays OPEN (docs/262 section 4) | **E4-4 still says the shape is ASSUMED and "the engine compares nothing with KMAX": PA-1** | AM-3 | LOCAL for the four reference-enabled kinds; named assumption N-1 for a SINGLE without references | M-4 (acceptance conditions), M-7 | **FREEZE CONDITION (PA-1)** |
| CX-4 | V-f / E4-13, E4-73, E4-75; K-6 to K-9 | accepted and accumulated K distinct; one counter preferred, conditional on six invariants (section 8) | same (Ka, Ks) | AM-5 | local | M-4, M-9 | NO |
| CX-5 | V-g / E4-6, E4-10; L-5, N-2 | local continuation association required (docs/254 section 5); form not decided by the owner | E4-6, JR-9: tag, successor index, shape locally; the rest assumed | **AM-11 aligns: tag, successor index, shape** | local for the three; N-2 for destination and global identity | M-3, M-7 | NO, provided the freeze confirms the PE-side alignment (not an owner decision) |
| CX-6 | PC-5 / E3-27; X-3 | failed launch empties the configuration (docs/237) | **A2 (docs/126) ISSUED; E4-48, E4-21** | X-3 | local | M-8 | NO: resolved |
| CX-7 | PL-9; X-13 | failing-index reporting optional (docs/243 section 8) | **docs/128 FG-7: optional**; E4-57: no encoding fixed | X-13 | none (not provided) | not applicable | NO: resolved |
| CX-8 | PL-9, PL-10 / E4-88, E4-64, E4-91; X-4, X-5 | held product error until explicit cleanup (docs/254 section 8; docs/262 sections 5, 6) | E4-88, E4-89, E4-91, E4-64 | X-4, X-5; AM-7, AM-9 | local | M-8 | NO for persistent products; the one-block scope is CX-14 |
| CX-9 | PO-3 / E4-61; R-10 | NOT ADDRESSED | open (JR-12) | R-10: slack per launched block as in Stage 3; product-wide value not defined | not applicable | supporting only | NO (not a mandatory semantic); J-20 |
| CX-10 | PN-20 / E4-69, E4-44; V-2 to V-4 | converter boundary approved (section 9) | same | V-clauses; AM-12, AM-13 | verification code (no run-time checker) | M-10 | NO: resolved |
| **CX-11** | PN-21 / E4-70; M-10 | NOT ADDRESSED | **open (JR-10):** "a checker in the PE's verification code is not the architecture's reference function; a new model version needs authorization" | J-9: no model change made; proposal: verification-code checker | not applicable (a verification comparator) | M-10 and the DIF parts of M-5, M-6 depend on it | **YES (RB-1)**; the architecture side lists it for decision before the Stage 4 release (its UR-51) |
| CX-12 | E3-19, E3-24; R-1 | atomic refusal (docs/224, docs/230) | **A1 (docs/123) ISSUED** | R-1, annex S | local | M-7 | NO: resolved |
| CX-13 | PN-14; docs/257 section 5 | magnitude safety and correctness under valid references are distinct (section 2) | docs/135 BA-12 acknowledges the PE's stronger cell-level formulation | AM-14 | not applicable | M-5 | NO |
| **CX-14** | V-f, PL-9, PL-10 / E4-2, E4-3, E4-88, E4-92; AM-6 | **a standalone single job keeps the accepted Stage 3 failed-launch behaviour; no held state for it; it must not bypass an ERROR of a persistent product** (docs/262 section 5) | **position JR-3: "every product" is held, the single block included; E4-88 as written covers it: PA-2** | AM-6, AM-7 | local | M-2 (cycle identity with the accepted engine, failures included), M-8 | **FREEZE CONDITION (PA-2)** |
| CX-15 | PL-10 destination; N-2 | none | E4-10: assigned outside the engine | N-2 | named assumption | not applicable | NO |
| CX-16 | PO-2; G-7 | distinguish not-ready, refusal, fault; legacy readiness unchanged (section 4) | no E4 clause on not-ready; E4-47 refusals concern product blocks | G-7; AM-7 | local | M-7 (two-run form covers a not-ready start) | NO |
| CX-17 | "limit in force" / E4-12; K-1 | **no separate programmable maximum-K register; KT is the run-time limit; 32,768 the hard ceiling** (section 3) | E4-12: Kd <= KPRODUCT_MAX; JR-11 "no objection" to a run-time limit, now moot | AM-2 | local | M-4 | NO: resolved |
| **CX-18** (new) | E4-95; docs/265 section 1 | evidence appropriate to proof type; base, step, cover and negative control not required mechanically (docs/254 section 12; docs/262 section 10) | **E4-95 still requires all four for every "established by proof" (it adopted the rule of docs/252): PA-3** | docs/265 evidence types | not applicable | all | **FREEZE CONDITION (PA-3)** |
| **CX-19** (new) | E4-66; L-10, AM-15; accepted Stage 3 (E3-32) | **NONE.** | E4-66: the mode does not change while a configuration is not EMPTY | the accepted engine changes the mode (when idle) and thereby empties every configuration, e.g. a committed configuration of the other partition; S4C keeps that | local either way | M-3 | **YES (RB-2)** |
| **CX-20** (new) | E4-65, E4-7; L-1, AM-18; M-11 | **NONE.** docs/254 section 11 and docs/262 section 7 preserve one live product per independent partition as the direction; neither says what Stage 4 implements or verifies in SPLIT | E4-65: a product in FULL and in one partition; a product in each partition at once is a later stage | r1 L-1 permits two; AM-18 proposes that Stage 4 refuse a FIRST while the other partition's product is not IDLE | local (a refusal) if AM-18's proposal is taken; otherwise a named, unverified capability | M-11 covers a product against jobs of the other partition, not two products | **YES (RB-3)** |

Summary of the seventeen: **ten have both texts in agreement with nothing pending** (CX-2, 4, 6, 7, 10, 12, 13, 15, 16, 17); **one agrees after a PE-side alignment that is not an owner decision** (CX-5); **one agrees up to an editorial amendment** (CX-1); **one is resolved for persistent products, its one-block scope being CX-14** (CX-8); **two are decided by the owner with the architecture text still to be amended** (CX-3, CX-14); **one is unaddressed and not mandatory** (CX-9); **one is unaddressed and blocks** (CX-11). Found in this reconciliation: CX-18 (decided; amendment pending), CX-19 and CX-20 (undecided; they block).

## 3. Disposition of the twenty-one joint decisions of docs/261 section 3

| id | affected clauses | approved semantic decision | architecture-side disposition | PE-side disposition | local enforcement or named assumption | acceptance evidence | blocks release? |
|---|---|---|---|---|---|---|---|
| J-1 | K-2, N-1; E4-4 | **DECIDED (section 4):** check for reference-enabled SINGLE, FIRST, CONT, LAST; legacy tied-off path unchanged; IO-K open | PA-1 | AM-3 | local / N-1 | M-4, M-7 | FREEZE CONDITION (PA-1) |
| J-2 | X-7; E4-88, E4-92 | **DECIDED (section 5):** standalone single job unchanged; no held state for it | PA-2 (JR-3 said otherwise) | AM-6 | local | M-2, M-8 | FREEZE CONDITION (PA-2) |
| J-3 | X-9, R-3; E4-90 | **DECIDED (section 6):** configuration actions not accepted in ERROR; observation, cleanup, abort, reset permitted | JR-4 position: the same; E4-90 "open" to be closed (editorial) | AM-8 | local | M-8 | NO |
| J-4 | R-7; E4-79, E4-80, SL-6 | **DECIDED (section 7):** same-partition drain-to-next-product overlap NOT required; direct derivation approved for reference-enabled execution; snapshot retained for execution without references | E4-79; SL-6, SL-12 note the cost; JR-8 agrees | AM-10 | local: IN USE through the last accepted row; every configuration action refused while IN USE | M-6 | NO |
| J-5 | G-2, K-1; E4-12, E4-42 | **DECIDED (sections 2, 3):** 32,768 approved for isolated Stage 4, hard ceiling; no programmable limit | PA-4 ("provisional") | AM-1, AM-2 | local | M-4, M-5 | FREEZE CONDITION (PA-4, editorial) |
| J-6 | K-1, K-5; E4-14, E4-12 | NOT ADDRESSED explicitly ("exact finalization coverage", section 3) | E4-14 says the same for a CONTINUATION block (Ka + k < Kd; JR-2). For the one-block product the texts differ (E4-12: it declares Kd = k; PE: a SINGLE declares nothing): that part is CX-14 | AM-2, K-5 | local | M-4 | NO for the continuation rule (texts agree; confirmed only by the freeze); the one-block part is FREEZE CONDITION (PA-2) |
| J-7 | L-5; E4-6 | NOT ADDRESSED as to form | JR-9: tag, successor index, shape | AM-11 (aligned) | local; N-2 | M-3, M-7 | NO: aligned; mechanism deferred |
| J-8 | whole contract; section 2 above | contract direction accepted (section 1); final reconciliation ordered (section 13) | docs/134 r1 submitted for approval (JR-1) | S4C r2 submitted | not applicable | all | **the freeze itself**: RB-1, RB-2, RB-3 and the conditions PA-1 to PA-4 |
| **J-9** | M-10; E4-70 | **NOT ADDRESSED** | open (JR-10) | proposal: checker in verification code; `model/` unchanged | not applicable | M-10; DIF parts of M-5, M-6 | **YES (RB-1)** |
| J-10 | X-5; E4-91 | **DECIDED in semantics (section 6):** explicit cleanup; acknowledgment alone never authorizes reuse; outstanding work squashed, drained or retired first; no encoding or FSM frozen | E4-91, E4-64; JR-6 | AM-9 | local | M-8 | NO: mechanism deferred |
| J-11 | docs/265 section 4 | **DECIDED in direction (section 12):** a narrowly scoped second-solver cross-check; nothing installed or run yet | none (JR-15: the PE's and the owner's) | proposal: docs/265 section 4 | not applicable | supporting | NO |
| J-12 | G-1 (new file) | NOT ADDRESSED | JR-15: no objection | proposal stands: `pe2/stage4/rtl/`, ENG-R unchanged | not applicable | M-2 | NO: an implementation mechanism; to be stated in the release |
| **J-13** | L-1, P-1; E4-65 | **NOT ADDRESSED** (section 10 accepts an evidence approach, not a SPLIT scope; section 7 preserves independent-partition concurrency) | E4-65: FULL and one partition; two products at once later | AM-18 (proposal) | see CX-20 | M-11 | **YES (RB-3)** |
| J-14 | X-3; E4-51, E4-55 | NOT ADDRESSED explicitly | **E4-51, E4-55, JR-14: accepted** | X-3 | local | M-8, M-9 | NO: the two texts agree |
| J-15 | X-12, N-9; E4-93 | NOT ADDRESSED explicitly | **E4-93, JR-13: accepted as a boundary; entered as an obligation of the integrated result path** | X-12, N-9 | named boundary | not applicable | NO |
| J-16 | X-5, X-6 (discard) | covered in semantics by section 6 (squash, drain or retirement before reuse) | JR-15: no objection | mechanism deferred | local | M-8 | NO |
| J-17 | infrastructure | **DECIDED for now (section 14): no toy execution** | not applicable | none | not applicable | not applicable | NO |
| J-18 | C-1; M-1 | NOT ADDRESSED explicitly (section 10 preserves the twelve criteria; it does not decide baselines and widths) | JR-15: no objection | proposal stands: M-1 as written (H and C; W 48 and W 56) | not applicable (a verification configuration) | M-1 | NO; confirmed only by the freeze |
| J-19 | docs/265 section 3 | **DECIDED (section 11): planning ceilings accepted, NOT released** | not applicable | docs/265 section 3 | not applicable | not applicable | NO (release is a separate decision) |
| J-20 | R-10; E4-61 | NOT ADDRESSED | open (JR-12) | R-10 | not applicable | supporting | NO |
| J-21 | A-7; E4-29, E4-65 | NOT ADDRESSED | E4-29 does not require mode independence; E4-65 limits the scope | not in Stage 4 | not applicable | not applicable | NO |

Decided or decided in direction by docs/262 (nine): J-1, J-2, J-3, J-4, J-5, J-10, J-11, J-17, J-19. Not addressed, the proposal stands and where an architecture text exists it agrees; confirmed only by the freeze (seven): J-6 (continuation rule), J-7, J-12, J-14, J-15, J-16, J-18. Not addressed and blocking (two): J-9, J-13. Not addressed, not blocking (two): J-20, J-21. J-8 is the freeze.

## 4. The architecture side's own open decisions (docs/136 section 5) against docs/262

| JR | subject | now |
|---|---|---|
| JR-1 | approval of docs/134 r1 | the freeze; with PA-1 to PA-4 |
| JR-2 | non-final block reaching the total | agreed (E4-14 = AM-2, K-5) |
| JR-3 | scope of the held error | **decided by the owner AGAINST the architecture position: PA-2** |
| JR-4, JR-5 | writes while held; a held error also refuses independent jobs without references | decided as the architecture position (AM-8, AM-7) |
| JR-6 | form of the acknowledgment | semantics fixed, mechanism deferred (AM-9) |
| JR-7 | size at which overflow safety and K accounting are mandatory | decided: 64 x 64 by direct proof, sound abstraction, structural correspondence or non-circular composition (section 10); docs/265 M-4, M-5 |
| JR-8 | direct scale derivation | approved (AM-10) |
| JR-9 | what identity the engine compares | aligned (AM-11) |
| **JR-10** | source of the reference converter-input tuple | **open: RB-1** |
| E4-65 (no JR) | a product in each partition at once | **open: RB-3** (CX-20) |
| E4-66 (no JR) | mode lock while a configuration is not EMPTY | **open: RB-2** (CX-19). E4-66 also differs from the architecture side's own approved Stage 3 clauses E3-27 and E3-32 ("withdrawn ... by a mode change"; "leaves every configuration EMPTY"), unless it is meant as a rule for the environment |
| JR-11 | run-time product limit | decided: none (AM-2) |
| JR-12 | slack over several blocks; completion report | open; not blocking |
| JR-13, JR-14 | rows before an abort; no finalization fault after launch | agreed |
| JR-15 | PE and owner matters | section 3 |
| JR-16 | the PE cites the architecture repository at an old revision | corrected: AM-16 |

## 5. Pending architecture-side amendments (the architecture owner's; `aix-arch` is read-only here)

| id | architecture text | to say, per the owner's decision |
|---|---|---|
| PA-1 | E4-4, E4-16 | the engine checks block length locally for reference-enabled single jobs and for every block of a persistent product; the legacy path is unchanged; IO-K stays open |
| PA-2 | E4-2, E4-3, E4-12, E4-14, E4-88, E4-89, E4-92 | the held product-error disposition applies to persistent products; a standalone single job keeps the accepted Stage 3 failed-launch behaviour, declares no total, and cannot bypass a held error |
| PA-3 | E4-95, E4-84 (with JR-7) | applicability at the primary configuration by direct proof, sound abstraction, structural correspondence or non-circular composition; evidence appropriate to the proof type; base and step for inductive claims; premises, abstraction correspondence and non-circularity for compositional ones; applicable non-vacuity and harness validation |
| PA-4 | E4-42 (and E4-90, JR-4, JR-11; docs/135 BD-6, BD-19: editorial) | KPRODUCT_MAX = 32,768 approved for isolated Stage 4; configuration actions refused while an error is held; no programmable limit; attainability of the bound not claimed as a witness |
