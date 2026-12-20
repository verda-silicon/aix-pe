# 332. PE-2 Stage 4.12: the owner's decision on the Stage 4.11 submission (record)

> Status: **DECISION RECORD** (owner; on docs/331 at `42345c2`). Branch `pe2/stage4.12` from `f63bac4` (the Stage 4.11 record test and plan-test fix on top of `42345c2`). **Stage 4 remains NOT ACCEPTED. Stage 5 is not authorized.**

## 1. S411-1: the execution record is accepted

- **Accepted:** the INFRA_FAILURE of `s411_cs_4x4k4`, as a structural-loader defect.
- **Preserved:** the original failed ledger entry, and every Stage 4.10 timeout record.
- **No new KL-1 or KL-2 evidence** was established. KL-0 and the accepted KL-2 control (`s410_kl2c_4x4k4`) keep their existing scopes.

## 2. S411-2: S411-R is authorized (docs/329 section 4)

**Counting convention (confirmed):** one structural yosys invocation that elaborates an engine pair counts as **one** model elaboration under this allocation. Both engine elaborations and the actual wall time are recorded, for transparency.

**Loader correction:**
- support the expected parameter-derived module names;
- require a unique, valid top module;
- verify module identity, parameters, register coverage and the cut mapping;
- fail closed on ambiguous, unexpected or malformed netlists;
- add a regression fixture that reflects the actual retained yosys JSON format, not only a synthetic plain-name module;
- use explicit top renaming for every later structural elaboration.

**Before any verification check:** a non-author delta review, and the recovery preregistration committed.

**Retained control:**
- every retained artifact hash is verified against docs/329;
- the retained C-S netlists are re-analysed under a **new check identifier**;
- **no fresh elaboration** of the retained control is authorized;
- the corrected control must meet **every original discrimination criterion**, not merely produce some mismatch.

**Remaining execution:** in the original dependency order.

| size | remaining elaboration ceiling | solver allocation ceiling |
|---|---:|---:|
| 4x4 | 5 | 180 s |
| 16x16 | 6 | 240 s |
| 64x64 | 6 | 480 s |

- The individual check limits of docs/328 are unchanged. **The allocation margins are not retry allowances.**
- The original failed elaboration stays counted.
- Each larger size is released only after every required check of the preceding size meets its preregistered classification.
- **No return to a full-engine miter.**

## 3. S411-3: Route A for the KL-4 premise transfer, conditionally

- **Route A (docs/330) is the preferred route.** Its additional observations are in the structural report **before** the positive comparison is executed.
- **T-1 to T-6 are to be established and independently reviewed.** In particular:
  - show that the admission boundary results extend to live writes, rather than assuming it from the tied-write proofs;
  - verify the complete dependency cones of the relevant admission signals;
  - show correspondence under the additional free grant cut `g`;
  - check that introducing the grant cut invalidates no boundary lemma used in the transfer;
  - verify the correspondence of reset semantics, initial states, environment assumptions and every internal signal the transferred properties actually read;
  - do **not** infer equality of the excluded `out_data` or `out1_data` from theorem S.
- **A matched grant-driving cone alone is not sufficient** if the boundary lemmas or the transferred properties depend on grant behaviour that changes when the grant is cut.
- **Route A keeps zero additional elaborations and zero additional solver time.**

**Conditional fallbacks (mutually exclusive, not cumulative):**

| condition | fallback | ceiling |
|---|---|---|
| Route A fails its live-write dependency condition, the other transfer obligations sound | Route B, after a reviewed preregistration | 4 elaborations, 100 solver-s |
| the structural transfer cannot establish the grant-cut or property correspondence | Route C (preferred in this case), after a reviewed preregistration | 4 elaborations, 140 solver-s |

- If the selected fallback fails: **stop and report.** The other fallback is not executed automatically.
- All solver time counts against the original Stage 4 cumulative ceiling.

## 4. KL-3 and KL-4 boundaries

- **KL-3** only after KL-1 and KL-2 are established at all three sizes, with review R-19 and its committed preregistration; the conditional 430 s and 13 elaborations are retained.
- **KL-4 is not released.** The completed premise-transfer evidence is submitted for KL-4 review. Established KL-4 premises are **not** an established KL-4 result.
- The 820 s / 28-elaboration KL-4 proposal stays reserved, not authorized.

## 5. S411-4: architecture coordination

- docs/324 remains the controlling Architecture handoff; the Architecture owner is separately addressing AQ-2b, AQ-3 and AQ-5 to AQ-10.
- S411-R is **not** delayed for those dispositions. The even-R scope and every other established assumption are retained.
- No approval of M2-A1 r3, M2-A2, D-A, DF-1, SQR or any E3 implementation is inferred.

## 6. Submission requirements

- E2 and the D-K′ intermediate unchanged.
- Every failure, timeout, control, artifact hash, assumption and applicability limitation preserved.
- The proof-dependency graph and the mandatory-criterion matrix updated.
- The actual remaining unresolved obligations reported, including M-5 and M-11.
- The review branch committed and pushed with `[skip ci]`. No main merge, remote CI, E3 implementation, Stage 4 acceptance or Stage 5 authorization.
