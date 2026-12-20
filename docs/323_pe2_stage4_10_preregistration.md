# 323. PE-2 Stage 4.10 preregistration: P1a-R, and the rule that releases P1b

> Status: **PREREGISTRATION** (owner, docs/322 S49-2, S49-3). Committed before any P1a-R elaboration or solver run, after the non-author review R-18 (section 5).
> - Runner `tools/pe2_s410_formal.py`; plan `results/pe2_s4/plan_formal_s410.json`; test `tests/unit/test_pe2_s410_plan.py`.
> - E2 `b1e0f11` and the D-K′ intermediate `pe2/stage4.7/dk/mx_stream_pk.v` unchanged.
> - The Stage 4.9 runner and the harness `formal/pe2_p1/` are unchanged since `85f49cd` (test).

## 1. What P1a-R is

**The Stage 4.9 P1A plan, unchanged except in two ways:**
- **Names:** every check gets a new name, `s49_` → `s410_`, recorded as `same_as`.
- **The control's acceptance (S49-2):**

| | Stage 4.9 (`s49_kl2c_4x4k4`) | P1a-R (`s410_kl2c_4x4k4`) |
|---|---|---|
| acceptance | `u_state` among the failed assertions, and failed ⊆ {`u_state`, `u_out`} | failed **non-empty** and failed ⊆ {`u_out`, `u_state`}, **and** the attribution of section 2.2 holds |
| model | `kl2c:4x4k4`, elaborated (record 4 of the elaboration ledger) | the **same stored file**, loaded, never rebuilt: refused unless its sha is `b30d55b7…d849` (the elaboration ledger's record and ledger line 1,476 both name it); its memo key must also still match |
| trace | none | the counterexample is written by the same solver invocation (`--dump-vcd`); it is the input of the attribution |

**Unchanged:** the model, mode, depth, limit and dependencies of the nine KL checks; the harness; the builders (`tools/pe2_s49_formal.py`, imported read-only); the elaboration ledger and its cap.

**The historical `s49_kl2c_4x4k4` INFRA_FAILURE and ledger lines 1,474 to 1,486 are not touched.**

| check | model | mode, depth | limit (s) | needs |
|---|---|---|---|---|
| `s410_kl2c_4x4k4` | `kl2c:4x4k4` (stored) | bmc 3 | 20 | — |
| `s410_kl0_4x4k4`, `_16x16k128`, `_64x64k128` | `kl0:<size>` | induction 2 | 10, 15, 40 | the smaller sizes |
| `s410_kl1_4x4k4`, `_16x16k128`, `_64x64k128` | `kl1:<size>` | bmc 3 | 20, 40, 150 | the smaller sizes |
| `s410_kl2_4x4k4`, `_16x16k128`, `_64x64k128` | `kl2:<size>` | bmc 3 | 20, 40, 180 | the control and the smaller sizes |

## 2. Acceptance criteria (each check, as preregistered)

### 2.1 Budget and elaborations

- **Solver time:** 535 s planned, against the P1A ledger balance of 574.1 s. The runner refuses to start unless the recorded P1A use is exactly 0.9 s.
- **Model elaborations:** 9, exactly the remaining 9 (KL-0, KL-1 and KL-2 at three sizes). The shared counter (`results/pe2_s4/p1_elaborations.jsonl`, cap 10) refuses a 10th.
  - A failed build counts, and so does a build with findings (R-18 finding 6).
  - Either makes its check ERROR, hence INFRA_FAILURE, which stops the batch (policy 2).
  - No margin exists, and none is requested.

### 2.2 The control `s410_kl2c_4x4k4`

Accepted (EXPECTED_NEGATIVE) **only if all of the following hold**:

1. **Model:** the stored model loads with the recorded sha and without findings. That no elaboration record is added is **guaranteed by construction** (the control's load path calls no builder; test), not checked after the run (R-18 finding 10).
2. **Verdict:** the solver reports FAIL, and the runner's status agrees with the solver log.
3. **Property attribution:** the failed assertions are non-empty and a subset of {`u_obs.u_out`, `u_obs.u_state`}. That the model elaborates no other assertion (2 assertions: `u_ref` is not in the control) follows from the sha and its recorded elaboration, by construction (R-18 finding 10).
4. **Cause attribution:** the counterexample trace's steps are contiguous from 0, and it has a step s **before its last step** and a partition p with all of the following. The last step is excluded because it is the step in which the solver reports the failure; under E-7 its assertions read the step before, so its inputs are unconstrained (R-18 finding 1, blocking, fixed):
   - `start[p] = 1` and `lg[p] = 0`: an illegal start is presented;
   - `ready_a[p] = 1`: u0's partition p is ready;
   - `u0.acc[p] = 1`: E2 in u0 accepts it;
   - `u1.acc[p] = 0`: u1, which sees `start & lg`, does not accept it.

   **Why this attributes the failure to the injected cause:**
   - The two copies share every input except `start` (`start_b = start & lg`; checked by the test), and they start from an equal state (`a_seq`).
   - The only other per-copy free values are the 8 `$anyseq` outputs `y` of the `win2f32` stubs (`formal/pe2_pd/stubs.sv:13`), 4 per copy. They drive only `out_data` / `out1_data` (E2 lines 494-495, 511-512), which are not compared (R-18 finding 2).
   - `start` enters E2 only through `acc` and `st_refused` (lines 236-237), and `st_refused` is compared only under `lg`.
   - So, from equal states, a difference can arise only from `u0.acc[p] = 1`, `u1.acc[p] = 0` with `start[p] = 1`, `lg[p] = 0`, `ready_a[p] = 1`.
   - Its earliest consequence is `u_out` at the next solver step: E2's `acc` feeds `cf_ok` / `cf_refused` combinationally (lines 211, 546; docs/320 section 3). This is the Stage 4.9 outcome, which the corrected criterion admits (R-18 finding 4).

**Otherwise:**
- If any of conditions 1 to 4 fails, the check is ERROR, hence INFRA_FAILURE, and the batch stops.
- If the solver reports PASS, the check is NEGATIVE_CONTROL_FAILED, and the batch stops.

### 2.3 The nine KL checks

**PASS** (the solver's verdict, agreeing with the log; the model built without findings):

| check | what it establishes |
|---|---|
| **KL-0** (induction depth 2) | both `kl0_*` lines of `formal/pe2_p1/kl_props.vh` hold |
| **KL-1** (bmc depth 3) | no failure of `u_state`, `u_out` or `u_ref` (vacuous under NA-K) in cycles 0 and 1, from any equal state pair |
| **KL-2** (bmc depth 3) | no failure of `u_state`, `u_out` or `u_ref`, from any equal state pair |

- **Any other outcome:** policy 2 classifies it (DUT_FAILURE and TIMEOUT are final, and their dependents are NOT_RUN).
- **Independent obligations:** KL-0, KL-1 and KL-2 are independent of one another. KL-2 needs only the control.
- **No retry.**

### 2.4 What P1a-R would establish, and its scope

**If every check has its required class:**
- **KL-0:** the engine-local shape predicate `shp_ok` equals the NA-K predicate on the whole presented fields, at 4x4, 16x16 and 64x64. For partition 0 this holds in both modes; for partition 1 only with `mode_req = 1`, the only combination in which it can be ready (R-18 finding 9). Environment: `formal/pe2_p1/fc_top_pk.sv` with `PD_RST_FREE` and `P1_NOSHAPE`.
- **KL-1:** under NA-K, the intermediate and E2 take an identical step from any equal state pair. "Identical" means every register and every output compared, except `out_data` / `out1_data` (free under the control abstraction).
- **KL-2:** a start with an illegal **shape** (outside `lg`; not other legality such as position, block length or configuration state) presented to a ready partition of the intermediate is refused. It leaves the state and every compared output, other than `st_refused` (and, as in KL-1, `out_data` / `out1_data`, which are not compared), as if no start had been presented (R-18 finding 9).

**Scope:**
- **Environment (KL-1, KL-2):** `formal/pe2_s4/fc_top_p.sv`'s environment, with the operand write ports **tied**, the registered `out_ready` and the control abstraction `formal/pe2_pd/stubs.sv`.
- **Domain:** PART = 1, even R. The checks are one-step relational checks (bmc 3 = cycles 0 and 1, erratum E-7), not from reset.
- **Not established:** any statement about live operand writes, cell data or odd R.

## 3. The rule that releases P1b (S49-3)

- **Released without another owner round only if all ten P1a-R checks have their required class:**
  - `s410_kl2c_4x4k4` is EXPECTED_NEGATIVE under section 2.2;
  - the nine KL checks are PASS.
- **Otherwise P1b is not executed.** The round stops and reports.
- **Before any P1b elaboration**, P1b gets its own preregistration (docs/325) and a non-author review of its actual harnesses, committed first.
  - It reconciles docs/320 section 4's allocation arithmetic: the KL-3 per-check caps sum to 430 s, not about 545 s.
  - It stays within 1,365 solver-seconds and 41 model elaborations.
  - It states unallocated slack explicitly as unusable (no retry, no automatic expansion).
- **Nothing of P1b is preregistered here.**

## 4. Not done

- No retry or resumption of the Stage 4.9 batch.
- No E2 change and no change to the D-K′ intermediate.
- No E3 build.
- No simulation, synthesis, second solver or remote CI.

## 5. Non-author review R-18 (before any elaboration or run)

A non-author reviewer read the runner, the test, the Stage 4.9 builders, the harness, the policy, the stored control model and a real trace. It ran only `plan`, the test, and read-only calls (`control_model()`, `pre_committed410()`, `vcd_steps()`): no elaboration and no solver.

| # | finding | disposition |
|---|---|---|
| 1 | **BLOCKING:** the attribution accepted a hit at any step, including the last one, whose inputs the failure does not constrain (E-7). An unanticipated divergence plus an illegal start in the last step would pass | **fixed:** the hit must be before the last step, and the steps must be contiguous from 0. Test fixture: the only hit at the last step is rejected |
| 2 | the "share every input" argument omitted the stubs' `$anyseq` outputs (per copy, data only) | stated in section 2.2 |
| 3 | the parser was tested only on a synthetic VCD | test added on the real Stage 4.8 trace (the step values of docs/320's table D-a) |
| 4 | a correct control is not rejected: `u_out` at step 1 with the hit at step 0 | recorded in section 2.2 |
| 5 | no path rebuilds the control model. `smtbmc_kept` overwrites the build directory's copy of the solver log (not the record; the model is untouched) | recorded; no change |
| 6 | budget and elaborations correct; "a build with findings counts" missing | wording fixed in section 2.1 |
| 7, 8 | fail-fast acceptable; the nine checks unchanged | no change |
| 9 | section 2.4 overstated the scope: KL-0's partition 1 combination, KL-0's environment, KL-2's uncompared outputs, the meaning of "illegal" | fixed in section 2.4 |
| 10 | two conditions in 2.2 hold by construction, not by a post-run check | stated in section 2.2 |
