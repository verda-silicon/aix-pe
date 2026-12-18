# 222. PE-2 contract directions after the owner's selections of docs/220: the delta to docs/215, docs/216, docs/217 and docs/218

> Status: **MINIMAL DELTA; PROPOSED CLAUSE TEXT FOR SELECTED DIRECTIONS; DOCUMENTATION ONLY** (owner, docs/220 items 4 to 9). Only what the selections change is written here; docs/215 to docs/218 are not edited and stand wherever this document is silent. **No hardware token, state-read port, report encoding, metadata encoding, generation width or region capacity is fixed; the approved PE-1.5 L1 contract (docs/60 revision 5) and its RTL are unchanged; all eleven aliasing paths of docs/206 remain OPEN.** Nothing was run; no bench was executed or modified.

## 1. Admission: protected manager-issued authorization evidence combined with local validation (delta to docs/215)

docs/215 left open whether the PE decides from authoritative local state (AV-3 (a)) or from validated readiness evidence (AV-3 (b)). **The owner selected (b) in a specific form.**

| id | standing | clause |
|---|---|---|
| **AV-3 r1** | replaces AV-3 | **the PE's locally decidable conditions are established from PROTECTED AUTHORIZATION EVIDENCE issued by the system manager, together with the PE's own validation.** "Protected": the PE can tell evidence the manager issued for this allocation instance from anything else, and it cannot be produced or altered by a party other than the manager on its way to the PE. How that protection is achieved is not fixed (no token format, no port) |
| **AV-13** | new | **what the evidence must establish:** IDENTITY (the allocation instance: entry and generation, and the PE port and role it is issued for); BOUNDS (the region's extent, so that the PE can check every range); PERMISSIONS (reader or writer; the role); READINESS (source SEALED, destination WRITING, as of issue); and **PROTECTED LIFETIME: the manager's commitment that the instance will not be released, flushed or have its identity reused while the evidence is outstanding** (section 2, SR-1 and SR-2) |
| **AV-14** | new | **local validation remains the PE's:** it checks that the evidence is the manager's and is for the instance, port and role the command names; that every range is inside the evidenced bounds and the window; that the command is internally consistent; that its own resources allow acceptance. Evidence does not replace these checks, and they do not replace the evidence |
| **AV-15** | new | **no synchronous QUERY per command is required.** Acceptance does not depend on a round trip to the L1 for each command. The L1 still checks every request at its own acceptance (docs/60), which is detection, not admission |
| **AV-4 r1** | sharpens AV-4 | an UNVERIFIED issuer attestation (a field of the command, the mere presentation of a command, evidence whose origin the PE cannot tell) is not authoritative state and establishes nothing |
| **AV-9 r1** | replaces AV-9 | **the race between acceptance and RELEASE is closed on the manager's side, by the protected lifetime.** Evidence outstanding for an instance is an interest of that instance in the sense of section 2: RELEASE and identity reuse are not issued while it is outstanding. The evidence is ended only by the matching PE report with matching identity (LOCAL-CONTEXT RETIREMENT of every command accepted under it, or the manager's withdrawal acknowledged before any acceptance), or by the reset path of docs/216 section 4. Consequently: a command accepted under valid evidence cannot meet a RELEASE of its regions unless the manager violates its own invariant, which the PE then turns into a FAULT at its next refused request. **Withdrawal:** evidence the manager wants back before use must be withdrawn in a way ordered against acceptance; an acceptance that wins the order keeps its lifetime |
| AV-7, AV-10, AV-11, AV-12 | stand, now read for evidence | the evidence is checked in the acceptance step itself; evidence for an earlier instance or epoch is not accepted; nothing is carried across a PE reset; a region not yet SEALED has no readiness evidence and its command is refused |
| AV-3 (a), a PE-held mirror of region state | not selected | may exist as an implementation of holding evidence; never a requirement |
| PR-1 to PR-3e, the eight reports | **preserved unchanged (owner)** | LOCAL-CONTEXT RETIREMENT and SCOPED PORT-FLUSH COMPLETION are now also what ends evidence, so their identity association (PR-3) is load-bearing |
| open | | the form of protection; how evidence reaches the PE (with the command, or before it); whether one piece of evidence covers several commands of a product; verification: AV-13 to AV-15 at Stage 7 against a manager model, protected lifetime at Stage 8 |

## 2. Safe RELEASE: the manager-side interlock as preferred direction, required as BEHAVIOUR (delta to docs/216)

| id | clause |
|---|---|
| **SR-0** | direction (owner): Q2 is preferred. **What is required is the behaviour SR-1 and SR-2, not a hardware module.** A verified Q1 manager protocol satisfies the requirement if it is shown to provide equivalent enforcement: the same two invariants, established for the manager as built. Q3 (L1-side enforcement) is retained as a FALLBACK if manager-side guarantees cannot be established; it would need an owner decision to reopen docs/60 and is not prepared |
| **SR-1 safe-release invariant** | **a RELEASE is issued for an allocation instance only when no interest in that instance is outstanding.** Interests: authorization evidence outstanding (section 1); a command naming the instance issued, queued or planned; a system-side data operation in flight; another port's consumer; a transaction that still needs the content (docs/216 section 3). Every interest is registered before the reference that creates it leaves the manager and is removed only on evidence with matching identity |
| **SR-2 safe-identity-reuse invariant** | **an identity value (entry, generation value) is issued again only when no reference to an earlier instance with that value survives anywhere it could still be acted on:** no outstanding evidence, no unretired command, no report still expected, no recorded binding (section 3), no retry record. It may block allocation; it never aliases. It is stated and verified SEPARATELY from SR-1: neither implies the other (docs/216 section 2) |
| SR-3 | after a PE reset, SCOPED PORT-FLUSH COMPLETION with an epoch change removes the PE's void interests for condition (a) only; it is not region quiescence. After a manager reset nothing is released or reissued until its interest record is known complete again (docs/216 section 4) |
| relation to docs/205 | SR-1 and SR-2 are the enforceable form of RQ-5. RQ-1 to RQ-10 stand; RQ-10's decision rule now reads: Q2 behaviour preferred; Q1 if equivalent; Q3 fallback |
| unchanged | the approved L1 contract and RTL; eight entries; the 4-bit generation neither widened nor selected; the record that the existing L1 does not enforce safe RELEASE; generation checks alone do not prevent stale aliasing; **AL-1 to AL-11 OPEN; generation-wraparound safety NOT ESTABLISHED**: SR-1 and SR-2 are requirements on a manager that does not exist, verified by nothing yet |

## 3. Reference–Operand Binding: four identities (delta to docs/217)

| identity | names | defined by | where the PE meets it |
|---|---|---|---|
| **architectural tensor identity** | which tensor | **the architecture owner (normative)**; undefined at the pinned `aix-arch` revision | not required in a PE command. **No full global tensor identifier is required in every PE command** |
| **content version** | which written state of that tensor | **the architecture owner (normative)** | as above |
| **operand-view identity** | the view a product consumes: axis, row and column range, K range of a tensor version; and the reference set made for that view | issuer, from the two above | the PE compares whatever view value the approved contract carries for the operands and for the reference set of one product for EQUALITY (docs/217 RC-A1); it need not be globally unique, only sufficient to tell the views of concurrently live products apart |
| **physical authorization identity** | where the bytes are and under what right: entry, generation, port, role, range | system manager and L1 | admission and every L1 request (section 1; docs/215) |

| rule | |
|---|---|
| RB-I1 | the four are distinct. **Physical authorization identity is never the tensor identity, the version or the view:** one view spans many arena instances, and one instance is reused for many views (docs/206 AL-8) |
| RB-I2 | division of ownership (owner): the architecture owner defines tensor and version semantics; **the PE owner defines the consumer checks and lifetime enforcement**: docs/217 RC-M1 to RC-X2, which stand |
| RB-I3 | the mapping from a view to the physical instances that hold it at a given time is the system manager's and is a recorded binding in the sense of SR-2: an instance's identity is not reused while a live view still maps to it |
| preserved | mathematical, association and lifetime validity as three separate obligations (docs/217 section 1); no exactness, no rescanning, no cryptographic identity; no metadata encoding frozen |
| open | the architecture's definitions; whether and which view value is carried; the invalidation indication. The producer contract remains a gate before integrated Architecture B implementation, IO-G before Stage 7 |

## 4. Stage 3 baseline C: the 14 workloads reconciled against required coverage (delta to docs/218 section 2)

Coverage is read from the recorded workload definitions (`legacy/tb/p51.py` of the pinned snapshot; `tools/pe2_s1.py`), by reading; nothing was run.

| required coverage (owner) | workloads of the selection that give it |
|---|---|
| FULL | `two_tiles`, `resident_operands`, `input_stalls`, `s64_stream_full`; FULL segments of `mode_transitions`, `random_stalls`, `reset_mid_run` |
| SPLIT | `split_independent`, `split_shared_weights`, `split_shared_mix`, `split_p1_only`, `backpressure_split_1`, `reset_split`, `s64_split_shared` |
| converter arbitration between partitions (CARB) | both partitions draining: `split_independent`, `split_shared_weights`, `split_shared_mix`; under backpressure: `backpressure_split_1`, `random_stalls`; one partition only: `split_p1_only` |
| B-row loading (NBW) | every workload loads B; reuse and residency: `resident_operands`, `split_shared_weights`, `reset_split`; paced operand delivery: `input_stalls`; shared B between halves: `split_shared_*`, `s64_split_shared` |
| backpressure | `backpressure_split_1`, `random_stalls`, `reset_split` |
| reset | `reset_split` (SPLIT, with backpressure); **`reset_mid_run` (a FULL then SPLIT sequence): ADDED** |
| job boundaries | `two_tiles` (consecutive tiles), `mode_transitions`, every multi-tile workload |
| retirement | last row and completion of every job in every workload; before a mode change: `mode_transitions` |
| matched-width comparison | S-C2 runs the same 14 at W 56 against S-C1's W 48 results, at equal configurations otherwise |
| sizes | 8 x 8 and 64 x 64 |

| change to the selection | |
|---|---|
| removed | `s16_split_shared`: a shared SPLIT at an intermediate size, already given by `split_shared_weights` (8 x 8) and `s64_split_shared` (64 x 64); 16 x 16 is not a required coverage item |
| added | `reset_mid_run`: the selection had reset in SPLIT only |
| **count** | **14, unchanged. No missing acceptance requirement was found that needs a fifteenth.** Planned runs 188, ceiling 235, unchanged |
| the reconciled selection | `two_tiles`, `resident_operands`, `split_independent`, `split_shared_weights`, `split_shared_mix`, `split_p1_only`, `mode_transitions`, `backpressure_split_1`, `random_stalls`, `input_stalls`, `reset_split`, `reset_mid_run`, `s64_stream_full`, `s64_split_shared` |
| limit of this reconciliation | by reading of workload definitions written for configuration H. Whether a given workload exercises arbitration or two-row B loading AT configuration C can only be seen by running it; the stage's preregistration must state a coverage observation (not a pass criterion) for both |

| first infrastructure task of a future Stage 3 release (owner) | |
|---|---|
| T-0a | **candidate-bench compatibility assessment:** can the recorded bench drive the engine at CARB 1, NBW 2 (its feeder was built at one B row per cycle)? Read-back of the simulator's elaboration at C under CP-3 before any run labelled C |
| T-0b | provenance annotation of docs/221 (map pmap-1.2) with its self-tests |
| separation | **testbench adaptation is verification code and is reported separately from functional RTL changes**; an adaptation never touches `rtl/`. If the bench cannot be adapted, baseline C is reported as not available rather than approximated |
| now | **no bench execution or modification** |

## 5. Reference configuration: atomic refusal (revision 3 of the invalid-write behaviour; delta to docs/218 section 4)

| point | revision 2 (docs/218) | **revision 3 (owner's default)** |
|---|---|---|
| a refused WRITE | stores nothing; a refused write in OPEN made the configuration INVALID | **ATOMIC REFUSAL: stores nothing, sets no WRITTEN indication, and changes NO existing valid reference value, NO completeness state and NOT the configuration's state.** OPEN stays OPEN; EMPTY stays EMPTY |
| a refused duplicate | first value kept; configuration INVALID | first value kept, still WRITTEN; the configuration stays OPEN and can still be completed and committed with the values legally written |
| the INVALID state | entered by any refused write | **no longer entered by a refusal.** It remains available only for a separately specified PROTOCOL FAULT, if the final contract specifies one; none is specified here |
| refusal against fault | - | **a refusal is the outcome of one write at the boundary and has no effect. A protocol fault, if specified, is a distinct outcome with its own definition, indication and recovery.** Neither is reported as the other |
| unchanged from revision 2 | | write-time legality checks; per-index completeness, never counted; explicit COMMIT (m, n), refused unless the WRITTEN set is exactly the job's; abort empties the configuration; committed state protected for the product's lifetime; dependent execution only under a complete, legal, committed configuration; the launch check still applies |
| properties | RC-8 as stated in docs/218 | RC-8 r1: a refused WRITE changes no stored value, no WRITTEN indication and no configuration state. RC-2 is unaffected: COMMITTED still implies every index of the job was legally written exactly once and no other |
| coverage | IR-5 expected INVALID after a duplicate | IR-5 r1: after a refused duplicate the first value is stored, the state is OPEN, and a COMMIT of the otherwise complete set SUCCEEDS with the first value; IR-2 r1 likewise for an illegal value followed by a legal write of the same index |

**Reconciliation against the numerical contract (required by the owner; NOT completed here, because the numerical contract is not final):**

| question the final numerical contract must answer | why atomic refusal raises it |
|---|---|
| N-R1 | docs/183 PA-R3 and PA-R7 treat "a set with an illegal value, the wrong length or axis" as INVALID METADATA of the product. Under atomic refusal an illegal value never enters the set. Is a refused write merely refused (the issuer may correct it), or must the product be marked invalid because its issuer presented illegal metadata? |
| N-R2 | the carried AE-14 case: the model pe2-n2.0 gives the invalid-format outcome for a wrong-length reference vector. At the engine a too-long vector is a refused write (index beyond the job) or a refused COMMIT; a too-short one is a refused COMMIT. Which engine-level observation corresponds to the model's outcome, and is a refused COMMIT a refusal or a protocol fault? |
| N-R3 | if a duplicate write carries a DIFFERENT value, the committed set holds the first. Is that acceptable to the numerical contract (the launch check still guarantees the bound), or must a conflicting duplicate be a protocol fault? |

## 6. Stage 3 planning ceilings (owner: accepted in principle; not released, not to be expanded)

| class | ceiling |
|---|---|
| simulation | 235 runs (188 planned) |
| formal | 9,900 solver-seconds; 900 s per check |
| synthesis | 6 runs |
| not repeated | the candidate-equivalence campaign (docs/214) |
| preserved | every inherited integration gate and deadline (docs/200 section 10; docs/101) |
