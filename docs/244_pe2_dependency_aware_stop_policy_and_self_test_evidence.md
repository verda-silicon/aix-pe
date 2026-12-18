# 244. PE-2: dependency-aware execution stop policy (policy 2); the correction and its self-test evidence

> Status: **EXECUTION-POLICY CORRECTION, committed before the residual checks** (owner, docs/243 section 3). Pure Python and mock processes only: **no project elaboration, simulation, synthesis or solver job, and no toy elaboration or toy solver job, was run to write or test it.** The policy is `tools/pe2_exec.py` (`POLICY = "pe2-exec-2"`); self-tests `tests/unit/test_pe2_exec.py`: **19 tests, all pass** (13 of policy 1, three of them changed where the policy changed; 6 new).

## 1. What was wrong with policy 1 (docs/231)

A `DUT_FAILURE` or `TIMEOUT` stopped the job's whole ALLOCATION. In docs/239 I put two independent obligations (failed launch, scale snapshot) into one allocation; `fl_ind_64x64k128` timed out and the four scale-snapshot checks, which did not depend on it, were not run (docs/241 section 1). The rule conflated "the budget of an allocation" with "the dependency of one check on another".

## 2. Policy 2

| event | class | what stops | what continues |
|---|---|---|---|
| solver timeout | `TIMEOUT` | the attempt is final (never started again); every job that NEEDS its successful result, directly or through other jobs | every independent job, also in the same allocation, within that allocation's budget |
| DUT or property failure | `DUT_FAILURE` | the same: the attempt and its dependents | independent jobs |
| unexpected infrastructure failure | `INFRA_FAILURE` | **the whole batch, at once** (unchanged from policy 1): build, audit, provenance refusal, tool error, crash, any runner exception | nothing |
| failed negative control | `NEGATIVE_CONTROL_FAILED` (new class; was part of `VACUOUS`) | **the whole batch**: a control that is not found shows the harness cannot detect a failure | nothing |
| cover not reached | `VACUOUS` | the whole batch | nothing |
| expected negative-control detection | `EXPECTED_NEGATIVE` | nothing; counts as established for its dependents | everything |
| budget exhaustion | not-run reason `BUDGET_EXHAUSTED` | the job that does not fit, and its dependents | a later independent job that fits; other allocations. Nothing is transferred |
| a shared prerequisite fails | - | every job that names it in `needs`, transitively (reason `PREREQUISITE`, with the prerequisite's class) | jobs that do not depend on it |

| rule | |
|---|---|
| explicit dependencies | every job carries `needs` (a list, possibly empty). **Preflight refuses a batch in which a job does not state its dependencies.** The preregistration states the same relationships (docs/245) |
| not-run lines | carry `reason_class`: `PREFLIGHT_REFUSED`, `BATCH_STOPPED`, `PREREQUISITE`, `BUDGET_EXHAUSTED` |
| a final attempt | a line `attempt_final` names the class and the dependents that will not run |
| no retry | unchanged: no retry entry; a name with an attempt line is refused at preflight |
| preflight, attempt accounting, separate allocations, closed stages | unchanged from policy 1 |
| closed stages | `pe2_s3`, and now `pe2_s3c` and `pe2_s3f`: their unused budgets have expired (docs/237, docs/243); a batch for them is refused |

Six outcomes are distinguished as docs/243 section 3 lists them: solver timeout; unexpected infrastructure failure; DUT or property failure; failed negative control; expected negative-control detection; budget exhaustion.

Choice made here and stated: a failed negative control and an unreached cover stop the whole batch, not only dependents. A blind harness affects every result of the batch in a way a dependency list does not capture; stopping is the cautious reading of "preserve the existing fail-fast requirements".

## 3. Changes (complete)

| file | change |
|---|---|
| `tools/pe2_exec.py` | stopping logic as section 2; class `NEGATIVE_CONTROL_FAILED`; `reason_class` on not-run lines; `attempt_final` line; preflight requires `needs`; `CLOSED` extended; header text. No other tool is changed: the runners of the two finished campaigns already pass `needs` for every job and are now closed |
| `tests/unit/test_pe2_exec.py` | three tests changed to the new behaviour (a DUT failure and a timeout no longer stop the independent job of their allocation; a control not found is `NEGATIVE_CONTROL_FAILED`); five tests added |
| `tests/unit/test_pe2_s3f_plan.py` | one assertion: `pe2_s3f` is now a closed stage |

The ledgers of the finished campaigns were written under policy 1 and are not touched; their `allocation_stopped` line (docs/241) stays as recorded.

## 4. Self-test evidence (mock processes)

`python3 -m pytest tests/unit/test_pe2_exec.py -q` -> **19 passed** (working tree before the commit of this document; repeated on the committed tree, docs/248).

| test | what it shows |
|---|---|
| **the case of 2026-12-18** | allocation B as it was (failed-launch base and step, then four scale-snapshot checks, one allocation): the step times out; **all four independent checks run**; the two jobs that need the step, one of them transitively, are not started; the timed-out name is still refused afterwards |
| a DUT failure stops its dependents only, also inside its allocation | the independent job of the same allocation runs; the dependent and the dependent's dependent do not; reasons name the prerequisite and its class; no batch or allocation stop is written |
| a timeout is final | the mock process is ended by the timeout, cost = the limit, the independent job of the allocation runs, the name is refused at a second attempt |
| infrastructure failure and failed negative control still stop everything | a crashing tool, a tool without a verdict, and a control that passes: every later job, independent or in another allocation, is `NOT_RUN` with `BATCH_STOPPED`, and no process is started |
| a shared prerequisite that fails stops every job that shares it | two jobs on one failed base, and a third on those two: none started; an unrelated job runs |
| budget exhaustion is its own reason | the job that does not fit is not started (`BUDGET_EXHAUSTED`), its dependent is `PREREQUISITE`, a later small job of the same allocation and a job of another allocation run; nothing moves between allocations |
| unreached cover; results that satisfy `needs` (added after the narrow non-author review, docs/245 section 7) | an expected negative control counts as established for its dependent; an unreached cover stops the batch and keeps its cost; a prerequisite established in an EARLIER batch of the same ledger is accepted; **a prerequisite that failed in an earlier batch makes preflight refuse the whole new batch (nothing starts, nothing is charged)**; a dependent listed before its prerequisite is refused |
| dependencies must be explicit; six outcomes distinct | a job without `needs`: preflight refuses the batch, nothing starts; the five classes and the budget reason are six different values; no retry attribute |
| unchanged from policy 1 | the 43-run defect (one attempt, 42 not run); garbage output and runner exceptions are infrastructure; preflight refusals; separate allocations and full charge for a dead attempt; complete attempt accounting; the closed runners start nothing (now also `pe2_s3c`, `pe2_s3f`); every name a runner uses is defined; the closure runner's plan and property counts |

## 5. Limits

A batch that names a prerequisite which failed, timed out or was not run in an EARLIER batch is refused as a whole at preflight (independent jobs included): nothing starts and nothing is charged, and the plan has to be split. Inside one batch only the dependents are skipped. A dependency that is not declared is not seen: the policy is as good as the `needs` lists. For the residual checks they are reviewed with the preregistration. One toolchain; no project job was used to test the policy.
