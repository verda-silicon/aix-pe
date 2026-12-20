# 335. PE-2: KL-4 premise transfer (Route A, theorem T): status after Stage 4.12

> Status: **EVIDENCE RECORD: nothing established.** (owner, docs/332 section 3; conditions preregistered in docs/333 section 4).
> - **KL-4 is not released.** Established premises would not be KL-4.
> - Route A keeps zero additional elaborations and solver time. **No fallback is selected or preregistered.**

## 1. Where T-0 to T-6 stand

| condition | status | why |
|---|---|---|
| T-0 the E2 premises (`s45_lcw_*`, `s46_drc_*` at 4x4) | met in the ledger (PASS) | earlier stages |
| T-1 theorem S at 4x4 | **NOT EVALUATED** | `s412_st_4x4k4` NOT_RUN (docs/334) |
| T-2 acceptance under live writes (B1, B2; write and clean parts of the admission supports) | **NOT EVALUATED** | needs `s412_st_4x4k4`, `s412_b1_4x4k4`, `s412_b2_4x4k4` |
| T-3 every engine net read by the 31 + 14 transferred lines | text part met (no read of `start`, `st_refused`, `out_data`, `out1_data`; 39 nets resolved by name; constants identical text); **netlist part NOT EVALUATED** | needs the observations of `s412_st_4x4k4` |
| T-4 environments | **met** (text): `env_text_ok()` reports no finding | runner and test |
| T-5 the grant cut `g` | **NOT EVALUATED** | needs the {`acc`, `g`} comparison of `s412_st_4x4k4` |
| T-6 reset, initial states | **NOT EVALUATED** in the engine pair. The retained control netlists have no `init` attribute (docs/334), which is not the engine pair | — |

**Route decision:** not computed. `python3 tools/pe2_s412_formal.py transfer` returns STOP ("no structural report"; checked). Under docs/333 section 4.2 that is **no fallback**: Route B or C is not selected by a missing S.

**Effect of the x / z rule (docs/334 section 3) on Route A:**
- The observations O-1 to O-7 use the same comparator. Under the preregistered x / z rule every observed net whose cone reads a `proc` don't-care mux would be FREE, and T-3 / T-5 would fail.
- **With the docs/334 section 4 rule they would be evaluated as preregistered.** The route decision table is unchanged.

## 2. Independent review

Not yet: there is no T evidence to review. The review of T-1 to T-6 is to be recorded here before any claim of established premises (docs/333 section 4.2).
