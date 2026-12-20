# 329. PE-2 Stage 4.11 results: the 4x4 batch stopped at its first check (harness defect), and a proposal

> Status: **RESULTS of an executed, preregistered batch** (owner, docs/327; preregistration docs/328 at `df46da7`, review R-20 before any run); ledger `3e41f02`.
> - E2 and the intermediate unchanged.
> - **Nothing of KL-1 or KL-2 was compared or proved.** The structural correspondence map is **not** produced.
> - The 16x16 and 64x64 allocations were not started. KL-3 is not released.

## 1. What ran

| check | class | solver s | detail |
|---|---|---|---|
| `s411_cs_4x4k4` (control C-S) | **INFRA_FAILURE** | 0.0 | the yosys run **succeeded**: both netlists, E2 and the verification-only mutant, were written. The Python loader then raised `KeyError: 'mx_stream_p'` before any comparison (section 2) |
| `s411_st_4x4k4`, `s411_cb1_4x4k4`, `s411_cb2_4x4k4`, `s411_b1_4x4k4`, `s411_b2_4x4k4` | NOT_RUN (batch stopped, policy 2) | 0 | — |
| 16x16, 64x64 | not started (release rule) | 0 | — |

**Accounting:**
- **Solver time:** 0.0 of 180 s at 4x4 (240 s and 480 s untouched).
- **Elaborations:** **1 of 6 at 4x4** (`st:e2mut:4x4k4`, wall time 2.3 s, recorded FAILED).
- **Cumulative solver time:** unchanged at 4,926.4 of 10,393 s.

## 2. Diagnosis (from the retained files; nothing re-run)

- **The cause:** `chparam` on the engine makes `hierarchy` derive the top as `$paramod$<hash>\mx_stream_p` (respectively `\mx_stream_pk`). The netlist JSON keys the module by that name.
- **Why the other builders were unaffected:** they `rename -top <name>` before `write_json`.
- **The fault:** `build_struct` looked up `["modules"]["mx_stream_p"]`.
- **Why it escaped:** review R-20 had no netlist to read, and the unit tests use synthetic module dictionaries.
- **Classification:** INFRA (a harness defect). It says nothing about E2, the intermediate or the construction.
- **The same defect would have stopped `s411_st_*` at every size.** The boundary models (`b:*`) use `rename -top kl_top` and are not affected.
- **Retained:** `build/pe2_s4/formal411/models/st_e2mut_4x4k4/` keeps the files below. They have not been analyzed; their sha256 values are recorded now, before any analysis:

| file | sha256 |
|---|---|
| `a.json` (E2 netlist) | `3f046a791fdaf3dea254e08dbf48e94b23b0873fae5de2c55c0892669531ccf7` |
| `b.json` (mutant netlist) | `a57ee47c9b039d4a5504f3489129767b1ea7c8271c522f822904eca0edaabab9` |
| `a_rb.json` | `68396c714c6e176ee654ddbf3ecb750dc03632886b977ecee8c21b18b5089c76` |
| `b_rb.json` | `f225611ceda4f5de801525d84cb7ffbf2edb493ab7c808f02560e99762af7abc` |
| `struct.ys` | `3849b3fc8b42083bb8a954e08b228494def2097404e674b6126cd41e5cb9dc48` |

## 3. Why the round stops here

- **No resumption without a decision:** policy 2 stops the batch, and no retry or resumption is authorized (docs/327 section 4).
- **docs/328 section 6 (R-20 finding 8):** "A Python failure after a successful yosys run leaves the netlists in `build/`; **a re-analysis of them needs the owner's acceptance**."
- **The elaboration cap:** a fresh 4x4 batch would need 6 elaborations, and 5 remain. The elaboration ledger also refuses a second `st:e2mut:4x4k4`.

## 4. Proposal (not authorized): S411-R

1. **The fix:** a corrected loader. It takes the **single** module of each netlist JSON, and is a finding unless there is exactly one, named `mx_stream_p` / `mx_stream_pk` or their `$paramod$…\` forms. It also adds `rename -top` to `build_struct` for every later structural run. A unit test reads a JSON whose module key is a `$paramod` name.
2. **Re-analysis of C-S:** of the retained `st:e2mut:4x4k4` netlists (sha256 recorded before analysis), with the corrected loader, as a new check name. **No new elaboration.** This is the acceptance docs/328 section 6 reserves to the owner.
3. **The rest of 4x4 under new names:** `st:e2pk`, `b:kl1mut`, `b:kl2c`, `b:kl1`, `b:kl2`. That is **5 elaborations, exactly the 5 remaining**, and 100 s of the 180 s.
4. **16x16 and 64x64 as preregistered:** the release rule, limits and elaboration caps unchanged.
5. **Review:** a non-author review of the corrected loader before any run.

**The construction (S, B1, B2, the composition, the controls) is unchanged.**

## 5. Not done

- No re-analysis of the retained netlists.
- No new elaboration.
- No solver run.
- No KL-3.
- No E2 or intermediate change.
