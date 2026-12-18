# 233. PE-2 Stage 3: the failed launch check: what the engine does, why, and the contract question for joint resolution

> Status: **QUESTION FOR JOINT RESOLUTION; NOTHING APPROVED** (owner, docs/230 section 8, "Failed launch"). The return-to-EMPTY behaviour of ENG-R after a failed launch check is the implementer's reading of two clauses (docs/225 R-5 (c)); **it is not treated as approved.** No functional RTL is modified. No proof of the targeted closure asserts the configuration state after a failed launch check (section 6). The facts below are read from `pe2/stage3/rtl/mx_stream_r.v` (line numbers of that file) and from the recorded simulation runs.

## 1. Exact launch-check failure conditions

| | |
|---|---|
| when the check is evaluated | in the cycle the engine launches a staged job by itself: `launch[p]` = a job is staged in partition p (`pv[p]`), the partition is enabled (no stall, no row conflict), the slot to be allocated is free, the previous job's row 0 is final in the next enabled cycle or earlier, and the head feeder is free or at its last element (lines 196, 197) |
| the comparison (`chk_ok[p]`, lines 432 to 444) | holds iff for EVERY row i < m of the job (partition 1: also i < R / 2) the stored row reference is at least the block exponent maximum of that row of the A context the job names, AND for EVERY column j < n the stored column reference is at least the block exponent maximum of that column of the B context the job reads (B0, or B1 for partition 1 not shared), on the maxima as they are in that cycle |
| failure (`launch_bad[p]`, line 199) | `launch[p]` AND no abort of the partition in that cycle AND the staged job uses references (`pu[p]`) AND NOT `chk_ok[p]`: at least one compared reference is below its block maximum |
| not a failure | a job without references is never checked; an abort in the same cycle wins (the job is dropped by the abort, no failure is indicated); references above their maxima pass (slack is reported, never a condition) |
| what the check depends on outside the engine | the block maxima are those of the data loaded into the named contexts at the launch cycle (named assumption NA-L, docs/226 section 2: operands loaded, maxima complete, before launch). The check says nothing about whether the references belong to those operands (NA-A) |

## 2. Has the operation been accepted?

**Yes.** The failure can only occur for a job whose `start` was ACCEPTED in an earlier cycle. Acceptance of a reference-using start (line 182 to 184, 213 to 221) required: the partition ready, configuration state COMMITTED, the start's (m, n) equal to the committed (m, n), no mode change, no abort. At acceptance the engine: staged the job (`pv`, shape, contexts, tag, `pu`), and moved the configuration **COMMITTED -> IN USE** (line 480). From then on the engine reports the partition busy and not ready, reports the named operand contexts in use, and refuses every WRITE, COMMIT and CLEAR of the partition (IN USE).

So in the engine's own terms the failed launch check is **after acceptance**. It is also **before any execution**: the check is the last gate before the job's first element is fed.

A refusal BEFORE acceptance exists separately and is not this case: a start presented in the wrong configuration state or with another shape is refused in its own cycle (`st_refused`), is not staged, and changes nothing (docs/226 section 3.2; directed cases `ir3`, `ir7`, `ir14`).

## 3. Arithmetic and lifecycle side effects at the failure

| item | before the failing cycle | effect of the failure (the next clock edge) | source line |
|---|---|---|---|
| the staged job | staged (`pv` = 1) | **dropped** (`pv` <- 0). It never enters the head feeder; no job slot is allocated | 242 |
| arithmetic | nothing of the job has been fed | **none.** No element of the job reaches a cell; no accumulator is written for it; no exponent snapshot is taken (the snapshot is taken only by `launch_ok`, line 266) | 248, 266 |
| output | none of the job | **no row, no completion** (`done`), ever | 238 |
| error indication | - | `lc_fail[p]` pulses for one cycle | 211 |
| slack indication | - | not produced (only by `launch_ok`) | 475 to 477 |
| **configuration state** | **IN USE** | **EMPTY**; every written mark of the partition cleared. The stored reference values are not erased but are unreachable (a value is read only where it is marked written, and a mark needs a new accepted WRITE) | 478, 479 |
| committed shape (m, n) | the committed pair | registers keep their values; meaningless outside COMMITTED / IN USE | - |
| a configuration action presented in the failing cycle | - | **refused, no effect** (`c_blocked`, line 453) | 453 |
| a start presented in the failing cycle | not ready (a job is staged) | not accepted | 179, 180 |
| other jobs of the same partition already launched (they can only be jobs WITHOUT references accepted earlier) | computing or draining | **unaffected**: their slots, rows, completion are untouched | 242 only writes `pv` |
| the other partition | any | **unaffected**: its jobs, its configuration | per-partition indices |
| mode | - | unchanged | - |
| readiness, busy, context-use outputs | busy, not ready, contexts named | the staged job's contribution ends: the partition is ready again in the next cycle (if nothing else blocks it) and its named contexts are released by this job | 179, 186, 362 |
| K accounting, product state | not implemented in this stage (single job, isolated engine) | none exists to change | docs/226 section 1 |

After the failure the partition accepts: a start WITHOUT references (state EMPTY), or a new WRITE ... COMMIT sequence followed by a start with references. It does not accept a start with references without a new configuration.

## 4. The actual configuration-state transition, and the evidence for it

**COMMITTED --(start with references accepted)--> IN USE --(launch check fails)--> EMPTY, marks cleared.**

| evidence | what it shows |
|---|---|
| RTL text | lines 198, 199, 242, 478 to 480 as cited: `launch_bad` is one of the four events that empty a partition's configuration, with abort, mode change and the end of the reference-using job |
| simulation, recorded (docs/228 section 5; `results/pe2_s3/ledger.jsonl`) | the four directed cases `sd_c_ir1_row_first`, `_row_last`, `_col_first`, `_col_last` at baseline C and `sd_h_ir1_row_first` at baseline H: one reference one below its block maximum; the configuration commits, the start is accepted, `lc_fail` is observed once, **the bench then reads `cfg_state` and requires EMPTY**, no row and no completion appear for the job, and a following legal job with a new configuration is correct. All five PASS. Sizes 8 x 8; W 56 |
| formal, recorded | `q8_bad` (F-5: base case and inductive step at 4 x 4; the inductive step alone at 16 x 16 and 64 x 64): after a failed launch check nothing is staged, no slot became valid, no head activity started. `q7_fail`: the indication equals the failure of the previous cycle (F-3: 4 x 4 and 16 x 16; 64 x 64 in the targeted closure). **No formal property asserts the configuration state after the failure** |
| not evidence | nothing here shows that EMPTY is the RIGHT state. It shows what the engine does |

## 5. The two clauses used to justify the transition (docs/225 R-5 (c))

| clause (`aix-arch` docs/120 at `d3c19951`) | text | how I read it |
|---|---|---|
| **E3-34** launch check | "Before a job is launched, every row and column reference is compared with the corresponding maximum effective exponent of the data ACTUALLY LOADED. If any reference is below its maximum the job is not launched: no output row, nothing accumulated, product error. The engine reads no operand data it would not otherwise read" | the job is stopped with the product error: for this job the outcome is final |
| **E3-29** ends with the job | "When the job ends, by its last row being accepted, the configuration becomes EMPTY. References are never carried to the next job, also when the next job's would be identical" | a configuration belongs to ONE job and is not carried over. I read "the job ends" to include "the job ends in error", and concluded EMPTY |

What neither clause says: E3-29 names one way a job ends, "by its last row being accepted"; a job stopped by E3-34 has no last row. E3-34 says nothing about the configuration. E3-27 lists how a committed configuration is withdrawn ("only as a whole: by a clear, a reset, an abort or a mode change") and does not list a failed launch check; E3-31 says "an abort never leaves a configuration committed", which is about aborts. **So the transition is an inference, not a clause.** The release (docs/224 section 6) adds: "an illegal block detected before acceptance is refused without changing the existing product state"; "a violation detected after acceptance must follow the applicable fault or invalidation semantics".

## 6. Pre-acceptance refusal or post-acceptance fault: the two readings

| | reading A: POST-ACCEPTANCE FAULT (what the RTL does) | reading B: DEFERRED PRE-ACCEPTANCE REFUSAL |
|---|---|---|
| view of the launch check | the start was accepted; the check is a fault detected after acceptance, before execution | the launch check is the last part of admission, evaluated later only because the block maxima are known late; until it passes the operation is not really accepted |
| configuration after failure | invalidated: EMPTY, references discarded | preserved: back to COMMITTED for the same (m, n), references kept |
| consequence for the user of the engine | must write and commit the references again, even if only the operand load was wrong | may reload the operands (or abort / clear) and present the start again with the same committed references |
| risk it avoids | a reference set that has just been shown NOT to cover the loaded data stays usable; the failed check is evidence that references and operands do not belong together (NA-A is in doubt) | a correct reference set is thrown away because of a wrong or late operand load |
| risk it carries | an avoidable reconfiguration (m + n writes and a commit) after an operand-side error | a retry loop on a mismatched pair without any forced re-derivation; "IN USE -> COMMITTED" is a transition no clause of docs/120 names |
| owner's general rule (docs/230) | "a post-acceptance fault follows the applicable invalidation and retirement semantics" | "a pre-acceptance refusal ordinarily preserves existing configuration state unless an explicit approved rule states otherwise" |
| RTL change needed | none | yes: line 478 (and the state encoding of the return); every lifecycle proof of the partition would have to be redone on the changed RTL |

## 7. The precise contract question

**Q-FL.** When the launch check of E3-34 fails for a job whose start with references was accepted:

1. Is the event a **post-acceptance fault** of that job, or the **completion of a deferred admission check** (a refusal)?
2. Accordingly, does the partition's reference configuration become **EMPTY** (invalidated with the job; current RTL), or return to **COMMITTED** for the same (m, n) with its references intact?
3. If EMPTY: is the clause an extension of E3-29 ("a job ends by its last row being accepted **or by a product error raised before launch**") or a new entry in the withdrawal list of E3-27?
4. In either case: is `lc_fail` the complete indication at the isolated engine, or must the failing index or axis be reported? (The engine reports neither today.)

Not part of the question, because all readings agree and the evidence covers it: no row, no completion, nothing accumulated, an error indication, other jobs and the other partition unaffected (E3-34, E3-44, E3-59).

## 8. What does not depend on the answer in the targeted closure

| check group (docs/234) | does a property assert the state after a failed launch check? |
|---|---|
| A-8 job length | no: no property mentions the configuration |
| group L (lifecycle), incl. `q6_inuse`: "IN USE exactly while a reference-using job of the partition is staged or live" | **no.** After the failure no such job exists, so the property requires only "not IN USE". It holds for EMPTY (reading A, the RTL) and would hold for COMMITTED (reading B). `q4_state` allows a state change at the failure and does not require one |
| group IX (per index), group LG (launch comparison) | no |
| interface assertions | no: the ghost removes the dropped job from its queue under both readings |

So no check of the closure **presupposes** the choice, and none is evidence FOR reading A. All of them are statements about the RTL as it is. **If the joint resolution is reading B, the RTL changes, and every result of groups L and IX and of the interface group is a result about the previous RTL and has to be re-established.** That dependency is recorded in docs/236.
