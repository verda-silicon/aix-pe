# 338. PE-2 Stage 4.13 U-1 / U-2: the undefined-bit semantics of the proof models, and why the shared-x comparator premise is NOT established

> Status: **SOUNDNESS-GATE RECORD** (owner, docs/337 section 2), after non-author review R-22 (section 7). Source-text review and inspection of existing artifacts only: **no yosys run, no SMT model generation, no solver run.**
> - **Result: the U-2 premise is not established.** Under docs/337 the recovery **stops here**.
> - The comparator is not changed, U-3 is not implemented, the retained control is **not** re-analysed (the one authorized re-analysis is unused), and no check runs.
> - Alternatives are in section 5.

## 1. The tool and its source (U-1: revision and provenance)

| item | value |
|---|---|
| executable | `/opt/homebrew/bin/yosys` → `/opt/homebrew/Cellar/yosys/0.71/bin/yosys`, sha256 `7ea50dc9192c02f22c755fcaf0f8ab21737fb37f3f7f34a526edd3176497a1aa`. A poured Homebrew bottle (`INSTALL_RECEIPT.json`) |
| formula | `/opt/homebrew/Cellar/yosys/0.71/.brew/yosys.rb` lines 4-5: url `…/releases/download/v0.71/yosys.tar.gz`, sha256 `2ec7c2ee63bb9b4065d6d5fff2786a1455e834f90ede8eb1d47791153ebef2a5`; the same checksum is in `sbom.spdx.json` |
| version string | `Yosys 0.71+post (git sha1 5628c13240f670b97aaaca3d47940c4afb8ff572, Release, …)`; it is also the `creator` of the retained netlists |
| source text read | that tarball (sha256 `2ec7c2ee…`, **equal to the formula's**), already in the session scratch space; its `.gitcommit` is `5628c132…`, the binary's revision |
| corroboration | <ul><li>`share/yosys/python3/smtio.py` and `ywio.py`: byte-identical to the tarball's.</li><li>`yosys-smtbmc` against `smtbmc.py`: they differ only by install-time substitutions. These are the path line, and `@@step_idx@@` → `@@` in the vlogtb / constraint dump paths, which the bmc flow does not use.</li><li>The binary contains the string `x-bit in input` of `opt_expr.cc`.</li></ul> |
| files cited (each equal to its tarball member) | `backends/smt2/smt2.cc` `7b17cdf0…`, `passes/opt/opt_expr.cc` `01e71ffd…`, `techlibs/common/prep.cc` `468f34d1…`, `passes/proc/proc.cc`, `passes/proc/proc_mux.cc`, `passes/opt/wreduce.cc` |

## 2. The SMT back end (U-1: representation, fixed or symbolic, z)

- **Constants:** `smt2.cc` `get_bool` (lines 338-339) and `get_bv` (376-382) emit a constant bit as `true` / `#b1` only if it is `S1`. **Every other constant bit, x and z included, becomes `false` / `#b0`.**
- **So a literal x or z that reaches `write_smt2` is the fixed value 0** at every occurrence. It is not a fresh symbolic variable.
- **Implicit x:** an out-of-range `$shiftx` result is also 0 (`bvlshr`, lines 661-668).
- **Free values come only from:**
  - primary inputs;
  - `$anyconst`, `$anyseq`, `$allconst`, `$allseq`, `$anyinit` (614-641);
  - uninitialised registers: undefined init bits stay unconstrained (1075-1100);
  - **undriven wire bits**, which become an external per-state function (341-345, `makebits`).
- **Before encoding,** `write_smt2` runs `bmuxmap` and `demuxmap` (1776-1777). In default mode they add no x; `bmuxmap.cc:70` adds x only with `-pmux`.
- **z is treated exactly like x by this back end.** This is a recorded fact. It does **not** license equating z with x in a comparator (docs/337 U-2). The retained netlists contain no z.

## 3. The two flows, and where undefined values are exploited (U-1)

**Where the x bits come from:** `proc_mux` gives the default of an incompletely assigned signal as x (`proc_mux.cc:434`, also `:394`). Those are the 1,896 x bits per engine: `$mux` A 1,226, `$mux` B 472, `$pmux` A 198. There are no `$_MUX_` cells.

**Both flows run `opt_expr -keepdc`.** `proc` itself ends with it (`proc.cc:139-140`). The flows differ in what follows and in what the optimiser can see:

| flow | after `proc` (with its `opt_expr -keepdc`) | what is visible to the optimiser |
|---|---|---|
| **structural** (`st:*`, docs/328 section 2.1) | the engine **alone**: `flatten; opt_clean; memory_collect; memory_map; opt_clean` | every engine input is a **free port**: no constant select is created by the environment |
| **boundary** (`b:*`, `S411.build_bound`, a **separate elaboration**) | `kl_top.sv` with both engines; `setattr keep` (`S49.KEEP`); `flatten; opt_clean; memory_collect; memory_map; opt_clean; rename; write_rtlil`; then `read_rtlil`, the observer, **`prep -top kl_top`** (`hierarchy` at about `prep.cc:190`, then lines 197-231: `proc` again with its `opt_expr -keepdc`, `future`, **`opt_expr -keepdc`**, `check`, `opt_clean`, **`opt -noff -keepdc`, `wreduce -keepdc`**, `opt_clean`, `memory_collect`, `opt -noff -keepdc -fast`, `sort`, then `stat` and `check`), then `flatten; opt_clean; async2sync; chformal -lower; dffunmap; write_smt2 -wires` | `kl_top` **ties every `wa_*` / `wb_*` write input to 0** (`kl_top.sv:50-51, 60-61`). After flatten, the optimiser sees these constants, so **mux selects become constant** and x leaves the mux data inputs |

**The x-exploiting rewrites that `-keepdc` does not stop** (`opt_expr.cc`):

| lines | rewrite |
|---|---|
| 1036-1059 (`x-bit in input`) | a `$add`, `$sub`, `$mul`, `$div`, `$mod`, `$pow`, `$neg`, `$lt`, `$le`, `$ge`, `$gt`, `$reduce_xor` or `$reduce_xnor` with a constant x input bit, or a shift with an x bit **in B** (A is cleared at 1042-1043), is replaced by constant x |
| 1263-1265 | a 1-bit `$eq` / `$ne` against a constant x becomes x |
| 1226-1227 | `$eq` / `$ne` bit pairs with a[i] == b[i] are dropped, **x == x included** |
| 1065 | x is trimmed off the top of a `$shiftx` A |
| 1682 | a `$mux` with a defined constant select is folded: **the step that releases x downstream** |
| `wreduce.cc:82` | unused mux output bits are tied to x |
| 1182-1184 | fine-grained `$_MUX_` patterns (none in these netlists) |

`mux_undef` is not enabled anywhere in either flow (`opt_expr.cc:1185, 1513`; `wreduce.cc:88` under `-keepdc`). So an x on a mux whose select stays non-constant survives to `write_smt2` and is encoded as 0.

**A firing site exists.** This is R-22's read-only analysis of the retained `st:e2mut:4x4k4` netlists, with ternary constant propagation and the writes set to 0. It is **diagnosis, not evidence**:
- 615 muxes per engine get a constant select, and 38 mux outputs become literal x;
- that x reaches `$gt` port B (24 bits; `mx_stream_p.v:134`, `pv_[9:2] > mx`, with `mx` = x when `wa_valid = 0`). That is a cell of the 1036-1059 list, so **the rewrite fires in the boundary models**;
- x also reaches 35 bits of the `memory_map` address decoders' `$eq` port A (multi-bit, so no rewrite there).

The `$gt` site lies on the write path that `wa_valid = 0` deselects. Whether any **observable** site exists depends on further folding by implication (`opt_muxtree`), which only the pipeline itself decides.

**The retained solver models** (docs/337 U-1 item), built by the same pipeline with the observer `kl_obs.sv`:

| model | `model.smt2` sha256 | `base.ys` sha256 |
|---|---|---|
| `build/pe2_s4/formal49/models/kl1_4x4k4` | `64c495518d9fb793…` | `598218aa54e95265…` |
| `…/kl2_4x4k4` | `86f1c99ac5fa9c7d…` | `b401c4622304113f…` |
| `…/kl2c_4x4k4` | `b30d55b746bcfae6…` | `043e4e0d5664ee4c…` |

- **What they confirm:** their `base.ys` / `model.ys` record the pipeline above (`prep -top kl_top`, then `write_smt2 -wires`).
- **Why they cannot settle U-1:** the encoding erases x. An x-derived `#b0` cannot be told apart from a defined 0 in the model text.

## 4. Conclusion of the gate (U-1, U-2)

| question (docs/337 U-1) | answer |
|---|---|
| representation of literal x in SMT | constant 0 |
| fixed or symbolic per occurrence | **fixed**, the same 0 everywhere |
| do earlier passes exploit undefined values? | **yes:** `opt_expr` (even with `-keepdc`) and `wreduce` rewrite cells with x inputs, before the encoding. In the boundary models such a site is demonstrated (`$gt`, `mx_stream_p.v:134`) |
| are the structural and boundary models compatible? | **not shown:** the boundary models optimise after flatten with kl_top's constants visible; the structural netlist does not |
| z | 0 in the back end, like x; kept distinct |

**Why the shared-x representation fails, stated precisely** (R-22 finding 5):
- **What a shared x token gives:** hash-cons identity with a shared x token implies that E2 and the intermediate compute **the same 4-valued function** at each matched cone.
- **What the passes preserve:** every **defined** (0/1) output bit, under Verilog's pessimistic don't-care semantics. A rewrite such as `a + x` → `x` is valid only under that semantics, not under "x is one fixed unknown value". Once the 0-encoding is applied, the solver model may give either value where the 4-valued value was x.
- **So S would carry over exactly at cone bits whose 4-valued value is defined,** and fail where a cone can evaluate to x.
- **S quantifies over every state, reachable or not.** R-22's conservative x-taint analysis of the retained netlists, tied environment (diagnosis), finds that, under pessimistic propagation, the following **may be x**:
  - **106 flip-flop cells per engine:** 90 `$procdff` cells from the always blocks at `mx_stream_p.v:255` (49), 393 (15), 565 (10), 429 (9), 427 (6) and 468 (1), plus the 16 memory-mapped `rra[0..7]` / `rrb[0..7]` registers;
  - **the outputs** `out_valid`, `out_row`, `out_data`, `out_last`, `out_tag`, the `out1_*` group, `cf_ok` and `cf_refused`. This matters because `u_out` compares outputs.

  `acc` is not tainted.
- **So no syntactic definedness argument exists.** Equality of the two solver models at those bits would need a definedness obligation (alternative A5), which is a solver question.

**U-2 is not met.** By docs/337 section 2 the recovery **stops**:
- no comparator change;
- no U-3 implementation;
- no re-analysis of the retained control;
- no check run.

**Effect on theorem T (docs/337 section 5):** none. T and its conditions are unchanged and unevaluated, and no fallback is selected.

## 5. Alternatives (proposals, not authorized; each needs a new preregistration and review)

### A1 (recommended for KL-1 / KL-2): structural correspondence on the proof models themselves

**What changes:**
- Each boundary model writes its final flattened design **immediately before `write_smt2`**, as an added `write_json`. `write_json` does not modify the design (`json.cc`: no `Pass::call`, bits sigmapped at :86).
- The comparator matches the cones of `u0` and `u1` there.
- Literal x and z are each a **shared constant meaning 0**, kept distinct from each other and from the defined 0.

**Soundness basis:**
- Between that design and the model only `write_smt2` runs. It encodes every literal x / z as 0 (section 2).
- Its `bmuxmap` / `demuxmap` must be made irrelevant: **no `$bmux` / `$demux` may be present (fail closed).**
- The trusted-tool premise of docs/328 is thereby **replaced by a back-end premise:** `write_json` and `write_smt2` see the same design, and `yosys-smtbmc` reads the model correctly.

**What it establishes, per model** (R-22 finding 11):

| model | what u0 = u1 establishes |
|---|---|
| `b:kl1` (E2 / intermediate, same starts) | theorem S proper |
| `b:kl2` (both copies the intermediate, u1 sees `start & lg`) | the start-free identity the KL-2 composition needs (docs/328 section 3), **not** E2 against the intermediate |

**Implementation requirements:**
- the u1 start leaf cut at the `u0.start` / `u1.start` netnames;
- the outputs mapped through the kept `*_a` / `*_b` wires;
- registers paired by the final netlist's aliases (cross-copy `opt_merge` may merge cells and even FFs whose D reads only shared inputs, which is sound for hash-consing);
- the cell allow-list extended to the types left after `async2sync`, `chformal` and `dffunmap`.

**Feasibility risk:** optimisation across the `acc` cut (for example `opt_reduce`) would give a spurious mismatch. That is fail-closed, not unsound.

**Cost (4x4):** exactly the **5 remaining elaborations**:
- `b:kl1`, `b:kl2`, `b:kl1mut`, `b:kl2c`;
- **one elaborated two-copy C-S control** (`P1_KL1` with the intermediate replaced by the `mutant("ns")` copy; no harness change).

At 16x16 and 64x64: 2 of 6 each. Solver limits unchanged.

**It needs owner decisions** because:
- the elaborated C-S control replaces docs/337 section 3's zero-elaboration re-analysis and changes the section 4 order;
- `st:e2pk` disappears, so `build_bound`'s check against `struct_report(size)` (`pe2_s411_formal.py:330-335`) must be replaced;
- it changes docs/328 section 2.1.

**Effect on T:**
- S then holds in kl_top's **tied-write** environment only.
- T (live writes, `g` cut) needs the same comparison on the live-write premise models (E2 in `fc_top_lw.sv` against the intermediate in `fc_top_lwk.sv`, `g` cut). That means new elaborations, decided separately, within the Route B / C ceilings only by a separate decision.

### A2 to A5

| # | alternative | soundness basis | cost / consequence |
|---|---|---|---|
| A2 | show per model that no literal x reaches an observable x-exploiting rewrite | needs the pipeline's own transformation log of each model: a run | instrumented builds, not authorized for U-1 |
| A3 | `setundef -zero` **after `proc`** (proc creates the x, `proc_mux.cc:394, 434`) in the structural flow **and every** solver flow | removes the literal x only if the flow is `proc -noopt; setundef -zero; opt_expr -keepdc`. With `setundef` merely placed after `proc`, proc's own trailing `opt_expr -keepdc` (`proc.cc:139-140`) sees the x first, on the engine alone and before flatten | **a proof-contract change**. It does not remove the **implicit** x sources created later (`$shiftx` out of range, `wreduce.cc:82`), which need their own rule. The new models differ from those of the established E2 evidence that T transfers |
| A4 | leave the structural route: local solver checks of the x-tainted register classes on the two-copy model | the solver model itself | solver time beyond the docs/328 limits; a new allocation |
| A5 | keep the docs/328 structural route, add a **definedness obligation:** the 106 possibly-x flip-flop cells and the listed outputs (and any observed net) evaluate to defined values in the boundary environment | the passes preserve defined bits (section 4) | a solver obligation; a new allocation |

## 6. Retained artifacts

- **Not touched:** the docs/329 files and the Stage 4.12 report.
- **Re-verified** when this record was written:
  - `a.json` `3f046a79…`, `b.json` `a57ee47c…`, `a_rb.json` `68396c71…`, `b_rb.json` `f225611c…`, `struct.ys` `3849b3fc…` (docs/329);
  - `results/pe2_s4/s412_csr_4x4k4_report.json` `ce719fc7…` (docs/334).

## 7. Non-author review R-22

The reviewer read this record, the cited yosys sources, the runners and the retained netlists, using read-only host scripts only. **Verdict: the negative conclusion is correct, and no sound source-text argument rescues the shared-x rule.**

| # | finding | disposition |
|---|---|---|
| 1 | **BLOCKING:** "no `opt_expr` has run" was false (`proc` ends with `opt_expr -keepdc`; `prep` reruns `proc`) | **fixed** (section 3) |
| 2 | **BLOCKING:** the boundary model is a separate elaboration; kl_top's tied writes create the constant selects | **fixed** (section 3) |
| 3 | **BLOCKING:** the retained solver models were not inspected | **fixed:** listed with hashes, and why they cannot settle U-1 (section 3) |
| 4 | reachability is partly decidable from the artifacts: a firing `$gt` site exists | **adopted** as diagnosis (section 3) |
| 5 | the precise reason is definedness (106 possibly-x D inputs), not "refinement" | **adopted** (section 4); A5 added |
| 6 | the provenance limit was wrong: the formula's checksum equals the tarball's | **fixed** (section 1) |
| 7 | the `yosys-smtbmc` differences restated | **fixed** |
| 8 | free-value sources incomplete; shift rule (B only) | **fixed** (sections 2, 3) |
| 9 | other x handling not gated by `-keepdc`; `mux_undef` off | **fixed** (section 3) |
| 10 | A1's basis: `bmuxmap` / `demuxmap`, and a back-end premise rather than none | **fixed** (A1) |
| 11 | A1 per-model statements, start leaves, aliases, allow-list, cut risk | **fixed** (A1) |
| 12 | A1 cost right; its decision and preregistration consequences | **stated** (A1) |
| 13 | **BLOCKING:** A3's basis was wrong (x is created by `proc`; implicit x arises later) | **fixed** (A3) |
| 14 | the hash re-verification was not listed | **fixed** (section 6) |
| 15 | the effect on T was not stated | **fixed** (section 4) |

**Re-review of the rewrite (the same reviewer):**
- Findings 1, 2, 3 and 13 are resolved.
- **Two new errors were found and fixed:**
  - **BLOCKING:** the taint result was misstated. It is 106 flip-flop cells (90 `$procdff` plus 16 memory-mapped), and outputs are tainted too; the path claim is dropped.
  - **BLOCKING:** A3 needs `proc -noopt` before `setundef`.
- **Minor, fixed:** the prep order and line range; "no, not shown".
- These last fixes were made by the author after the re-review and **were not reviewed a third time**.
