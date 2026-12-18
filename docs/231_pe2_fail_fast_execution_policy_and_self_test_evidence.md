# 231. PE-2: shared fail-fast execution policy for simulation, formal and synthesis runners; the correction and its self-test evidence

> Status: **INFRASTRUCTURE CORRECTION, recorded before the targeted formal checks are released** (owner, docs/230 section 3). Pure Python and mock processes only: **no project simulation, synthesis, elaboration or solver job was executed to write or test this correction.** The policy is `tools/pe2_exec.py`; its self-tests are `tests/unit/test_pe2_exec.py` (13 tests, all pass; section 4).

## 1. The defect that repeated

| where | what happened | what the runner lacked |
|---|---|---|
| provenance work package (docs/208) | four of six counted elaboration passes failed for ONE cause (the read-back script lacked `proc`) | the batch went on after the first failure; no rehearsal |
| Stage 3 simulation (docs/228 section 9) | **43 runs of one batch ERROR for ONE cause** (a monitor edit put a comment before a declaration) | a new runner without fail-fast; the shared source was not checked before 43 builds were submitted |
| Stage 3 formal and synthesis | four failed builds of one model under four counted names; two synthesis script errors | no separation of "the build is the prerequisite" from "the check"; errors found only by spending counted attempts |
| Stage 3 relocation edit (found now, docs/232) | the path edit of amendment S3-A6 left three definitions (`STUBS`; `MON`, `AUTO`) inside a comment: the committed runners could not have rebuilt anything | no static check of the runner itself |

The fail-fast lines I added to the Stage 3 runners after the 43-run loss were per runner, written three times, and stopped only on the first non-pass. They did not check anything before the first job, did not distinguish kinds of failure, and offered a `retry` entry.

## 2. The policy (one module; every runner hands it its jobs)

| requirement (docs/230 section 3) | how `tools/pe2_exec.py` meets it |
|---|---|
| infrastructure preflight where applicable | `Batch.preflight`: before ANYTHING is started: names unique; no name that was ever started; every limit inside its allocation's per-job maximum; every prerequisite named and ordered; and the runner's own checks (callables): tools present, the plan and harness committed, recorded prerequisites established, **every model of the batch built and audited**. One finding: nothing is started, the findings are written to the ledger |
| immediate termination of an affected batch on unexpected infrastructure failure | class `INFRA_FAILURE` (build, audit, provenance refusal, tool error, crash, any exception of the runner) or `VACUOUS` (a negative control not found, a cover not reached): the WHOLE batch stops; every later job is recorded `NOT_RUN` with the reason and no process is started for it |
| no submission of dependent jobs after a failed prerequisite | a job is started only if every job it `needs` has class `PASS` or `EXPECTED_NEGATIVE`; a `DUT_FAILURE` or `TIMEOUT` also stops the job's whole allocation (its obligation), as docs/230 section 4 requires |
| explicit distinction between expected negative controls, DUT failures and infrastructure failures | seven classes, assigned by one function from the raw status and the plan's expectation: `PASS`, `EXPECTED_NEGATIVE`, `DUT_FAILURE`, `VACUOUS`, `TIMEOUT`, `INFRA_FAILURE`, `NOT_RUN`. A verdict against the design is never recorded as infrastructure, nor the reverse |
| complete attempt accounting | an `attempt` line is written and synced BEFORE the job starts; every job of a batch ends as exactly one of: attempted with a result, or not run with a reason. An attempt without a result (the process died) is charged its full limit. `Batch.accounting()` gives attempts, classes, cost and not-run names per allocation |
| no unauthorized automatic retry | the module has no retry entry. A name with an attempt line is refused at preflight. A rerun is a new name in a plan a human committed |
| separate, non-transferable allocations | a job is started only if its allocation's used cost plus the job's limit fits the allocation's total; another allocation's room is never used |
| expired budgets | a closed stage is listed in `CLOSED`; `closed(stage)` is the first statement of its runners. **`pe2_s3` is closed** (docs/230 section 2) |

`DUT_FAILURE` means "the check ran to a verdict against the design under test". Whether the design or the property is at fault needs analysis; the class only says it is not infrastructure.

## 3. Runner changes (narrow; listed completely)

| file | change | why |
|---|---|---|
| `tools/pe2_exec.py` | NEW: the policy | section 2 |
| `tools/pe2_s3c.py` | NEW: the runner of the targeted closure; starts solver processes only through `pe2_exec.Batch`; builds every model in preflight | docs/234 |
| `tools/pe2_s3.py`, `tools/pe2_s3_formal.py`, `tools/pe2_s3_synth.py` | ONE line each at the top of the entry function: `pe2_exec.closed(STAGE)` | the Stage 3 budgets have expired; these runners start nothing any more (their per-runner fail-fast and `retry` entries are thereby unreachable). Their builders are still imported by the closure runner |
| `tools/pe2_s3.py`, `tools/pe2_s3_formal.py` | ONE line each: the definitions of `MON`, `AUTO` and of `STUBS` moved back out of the comment the S3-A6 edit had put them in | a defect of the relocation edit, found now (docs/232). No recorded result is affected: the edit was made after every run and check |

Not changed: `tools/vinfra.py`, `tools/cprov.py`, `tools/pe2_fr.py`, every earlier recorded runner, every ledger, manifest and result of Stage 3 and before. Applicability: the three kinds differ only in what `prepare` and `execute` do and in the unit of the allocation (runs or solver-seconds); **no simulation or synthesis is authorized now, so only the formal runner exists on this policy.** A later simulation or synthesis campaign has to be written on it; the old runners cannot be reused without removing a guard, which is a visible change.

## 4. Self-test evidence (mock processes: a Python child that prints, exits or sleeps)

`python3 -m pytest tests/unit/test_pe2_exec.py -q` -> **13 passed** (recorded on the working tree before the commit of this document; repeated on the committed tree, docs/236).

| test | what it shows |
|---|---|
| an infrastructure failure stops the whole batch at once | job 2 of 5 exits non-zero: jobs 3 to 5 `NOT_RUN`, and NO process was started for them (marker files), also for a job of another allocation |
| **the 43-run defect** | 43 jobs that share one broken build: **one attempt, 42 `NOT_RUN`, the build called once**, zero cost |
| garbage output and runner exceptions are infrastructure | a tool that prints no verdict, and a `KeyError` in the runner: `INFRA_FAILURE`, batch stopped; never a pass, never a design failure |
| a DUT failure stops its allocation and its dependents only | a failed base case: its step and everything that needs the step are not submitted (transitively); an independent job of another allocation still runs; the class is `DUT_FAILURE`, not infrastructure |
| expected negative controls are their own class | a canary that fails is `EXPECTED_NEGATIVE` and the batch continues; a canary that passes is `VACUOUS` and the batch stops |
| a timeout is final | the mock process is killed (its own process group only), cost = the limit, the allocation stops; the same name again is refused at preflight; the module has no retry attribute |
| preflight refuses the whole batch before anything starts | an absent tool, a check that raises, a duplicate name, a limit above the per-job maximum, an unknown allocation, a missing prerequisite: findings, zero attempts |
| allocations are separate and non-transferable | a job that does not fit its allocation is not started although another allocation has room; a dead attempt is charged in full |
| complete attempt accounting | every job is exactly one of attempted-with-result or not-run-with-reason; each attempt line precedes its result; line numbers are gapless |
| the closed Stage 3 runners start nothing | `pe2_s3.sim`, `pe2_s3_formal.run`, `pe2_s3_synth.run`, with and without `retry`: `Closed` is raised with `subprocess.run` and `Popen` replaced by a function that fails the test if called |
| every module-level name the runners use is defined | static (AST): finds the S3-A6 defect class without running anything |
| the closure runner goes through the policy and has no retry | the three A-8 names exactly; limits inside 300 / 100, 1,800 / 300, 600 / 300; total 2,700; the committed plan is the runner's plan |
| expected property counts follow from the property text | elaboration-free count of the harness text against what the runner audits |

## 5. Rehearsal that is NOT part of the evidence above, disclosed

The mechanics of the closure runner that mocks cannot show (Yosys `cutpoint` on a wire of a flattened model, a constant chosen by the solver as symbolic index, one property list included once as assertions and once as assumptions, the count audit, cover and canary parsing) were rehearsed with Yosys and z3 on a **toy design of 20 lines that contains no project logic** (a mark vector, a memory, a shift chain), in the session's scratch directory, not committed. No property of the project and no part of ENG-R was elaborated or solved in that rehearsal; it says nothing about any project result.

## 6. Limits of this correction

| | |
|---|---|
| it does not make a build correct | a model that builds, passes the audit and is wrong is not caught by a policy. The count audit, the cut-point confirmation, the parameter read-back and the negative controls are the checks against that |
| preflight builds are not charged | a model build is not a solver job. A preflight that refuses is recorded in the ledger with its findings and reported (docs/235); a corrected build after a refusal is a manual, recorded step, never automatic |
| the toolchain is one | Yosys 0.71, z3, Python 3.11 |
