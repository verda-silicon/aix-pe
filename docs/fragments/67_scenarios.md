The directed tests the owner listed (docs/65 section 9), and where each is:

| directed test | scenario | seeded bug (simulation) | formal |
|---|---|---|---|
| a completion attempting to seal a RETIRING region | `result_arena_seal_by_completion` (second generation) | `seal_revives_retiring` | T6; `bug_own_seal_revives_retiring` |
| a RELEASE concurrent with a newly authorized request | `seal_busy_and_same_cycle_release` (both accepted in one cycle, shown by the log) | `request_accepted_with_a_release_not_counted` | T2, T7 and its cover |
| the final outstanding-count decrement concurrent with control operations | `release_with_a_write_outstanding_and_reuse` | `free_without_waiting` | T6 and its cover (the last decrement in the cycle of a control operation) |
| source release before successful authorization | `denied_is_isolated` (a denied read-out that meets the engine busy, and one that meets it idle) | `reads_before_authorization` | `engine_b_*`, O1 of `own_path_*` |
| DENIED after any committed effect | `denied_is_isolated` | `denial_for_the_oldest` | Q4 of `guard_b_*`, D1 of `own_path_*` |
| an L1 reset while a token-bearing PE survives | `l1_reset_while_the_pe_survives` | `configuration_survives_the_l1_reset` | `own_table_l1_reset`, `own_path_resets`, `own_token_across_l1_reset` |
| reuse of a range while old requests can still complete | `release_with_a_write_outstanding_and_reuse`, `manager_flush_with_the_pe_writing` | `retiring_left_out_of_overlap` | T7; B1, B2, B4 of `own_l1_*` |
| an invalid configuration affecting unrelated transactions | `invalid_configuration_and_boundaries` | `invalid_update_closes_the_port` | `cfg_invalid_changes_nothing*` |

Three things the scenarios taught, all corrected before the recorded runs:

1. **The completion monitors.** The simulation-only monitors of the closure count a descriptor from its admission. A DENIED descriptor is admitted and never executed,
   so the read-out completion monitor reported a violation in the first run of `denied_is_isolated`. Under ownership a descriptor counts from its authorization
   (clause DA-1); the monitors now watch port 0's request channel when `L1OWN = 1` (unchanged otherwise). The RTL under test was right; the monitor encoded contract version 3.
2. **A directed test that did not test.** The first `denied_is_isolated` could not see the seeded bug "reads before authorization": every denied read-out arrived while
   the read stage was busy and was dropped before it could start. A denied read-out that meets an IDLE engine was added; the bug is then detected. The formal checks had
   caught it from the start.
3. **A manager's flush retires its arenas.** In `invalid_configuration_and_boundaries` port 1 is flushed to change its window and is the manager: its arena retires
   (clause RS-3). My first expectation said the table would be untouched; the contract says otherwise and the RTL follows the contract. A system that changes a manager's
   window loses that manager's regions: a consequence for software, listed in section 9.

**The two expected aliases** (`l1_reset_while_the_pe_survives`, `generation_wraparound`) are not failures: they show in simulation what the two formal expected
counterexamples show. A holder that keeps a token across an L1 reset or across 2^GW generations, against clause TK-2, has it accepted again. No hardware property
depends on tokens for safety: what the hardware guarantees without any token is retirement (T3, T7).
