# 281. PE-2 Stage 4.2: non-author review R-6, revised formulations and allocation (revision 2), criterion matrix, blockers and owner decisions (SUBMISSION)

**Revision 2 of the Stage 4.2 plan.** Revision 1 is docs/280 at `4b2a5cc`, reviewed by R-6 and kept unchanged.

**Executed in Stage 4.2:**
- the runner validation (docs/279 section 1);
- the approved MA-3 / SA-1 adjustment;
- the K-accounting reproof (docs/279 sections 3 and 4).

**Nothing else was run.** No new formulation has been executed. **Stopped for review of the revised execution plan** (docs/278 section 17). Stage 4 is not declared accepted, nothing is merged into main, and Stage 5 is not begun. E2 = `b1e0f11` is unchanged, and no functional defect was found.

## 1. Non-author review R-6 of docs/279 and docs/280 revision 1

**Method:** a model reviewer briefed by the author, reading only. It read docs/278–280, ENG-P in full, ENG-R's snapshot and converter lines, the property file, the five harness files, the abstraction and the runner, and traced each claim to RTL lines by hand. Nothing was executed. Reachability arguments are argued, not demonstrated by a trace. It did not read docs/269, docs/276 or the earlier STR implementations. **Not human sign-off.**

Findings and dispositions (all accepted; the author verified findings 1, 6, 8 and 9 and the B0 path of finding 5 against the RTL and runner):

| # | severity | finding | disposition |
|---|---|---|---|
| 1 | BLOCKING | M-2 has three problems: | M-2 reformulated (section 2.1). Output-data correspondence goes to an owner decision (D-5) |
| | | (a) G-mem is false for the snapshot memories `sea`/`seb`: ENG-R stores reference-derived values for reference-using launches (`mx_stream_r.v` 268–270), ENG-P only for reference-free work (`mx_stream_p.v` 350); | |
| | | (b) docs/280 misstated the accepted pm2m model, which compares `ea_max`, `rra`, `rrb` only (`tools/pe2_s4_formal.py` 281); | |
| | | (c) "local arithmetic correspondence needs no solver work" is wrong: ENG-R takes the converter scale from the snapshot and ENG-P from the live references, and the buffer write path is tied off in pm2 | |
| 2 | BLOCKING | M11-T is false as written for aborts, acknowledgments and configuration actions presented "until accepted": acceptance timing depends on drain progress, which depends on the grant, so an abort lands at different points of p's progress in the two copies. That yields a legitimate, non-defect difference | M-11 reformulated with p-local event alignment (section 2.6) |
| 3 | MAJOR | N = 4 cannot contain a product (a FIRST needs m + n WRITEs and a COMMIT first), so the bounded plan was vacuous. Segment induction needs a boundary relation larger than the protected state (`rr`, the row-chain tail and `sea` need not be equal at a boundary) | N chosen per size from the configuration length (section 2.6); the larger-size segment induction goes to an owner decision (D-4) |
| 4 | MAJOR | the abstraction frees `acc` and `y`, so M-11 cannot compare accumulator contents or result data without a stall-invariance argument. That is SA-1 work (VO items), so docs/279 section 3's "removes no necessary evidence" does not hold for the Stage 4.2 plan | cell stall-invariance lemma planned in SA-1 (section 3); docs/279 section 3 corrected by addendum (section 5) |
| 5 | MAJOR | the M11-L1 exclusion set is incomplete. Missing paths: | the structural lemma becomes a CONDITIONAL STR in SPLIT, with listed per-path IND lemmas (section 2.6). The B0 and write-port sharing goes to an owner decision (D-3) |
| | | `mode_ok` / `all_idle` / `prod_idle` (206–213); `ready[1]` through the shared `mode_req`; | |
| | | the `cf_part` multiplexer (543–546); `row_fire[q]` in `rowconf` (406); | |
| | | the shared output bus through `sela` (473–478); the `en` and cut-row multiplexers (245, 397); | |
| | | the shared B0 path through `psh` (436, 529); write ports that reach every row (129) | |
| 6 | MAJOR | the candidate has CARB = 1 (`candidate_configuration.yaml` 42). `rr <= g` (468) is STICKY, not alternating, so a partition can starve whenever the other wants the bank continuously, even with both outputs fair. F5, M8-L4 and EA-4 were wrong | F5 corrected; the owner decision restated as D-2 (section 6) |
| 7 | MAJOR | the M-8 rank argument has three gaps: (a) "no new launch while `rpr`" is false: a reference-free SINGLE is accepted after an abort, and a later abort can squash it, so ρ can increase; (b) EA-1 gives `!stall`, not `enp` (`conflict`); (c) ρ must count the per-row `sel` progress | M-8 reformulated per targeted slot (section 2.5); repeated aborts go to D-6 |
| 8 | MAJOR | M-5 has three gaps: (a) there is no per-slot cell bank (line 20), so T-P1 is really a row-reuse lemma (no `tokfirst` into the product's rows between the FIRST and the LAST's drain); (b) T-K1(b) needs history ghosts and must handle `mode_flush` (394) and the cut-row source switch (397); (c) the delay checks and `sc_slot_free` lacked base cases at 16 x 16 and 64 x 64 | section 2.2 and allocation r2 |
| 9 | MAJOR | M6-L1 assumed `dr < sm` as established; it is in no E2 group | new lemma M6-L0, proved first (section 2.3) |
| 10 | MAJOR | the M6-L2 control does not discriminate: a WRITE is blocked in the acceptance cycle and refused while IN USE, so "capture the next cycle's references" equals the right capture | control replaced (section 2.3) |
| 11 | MINOR | M-7 is sound (equal state, deterministic transition, masked input computed from the shared state; the lifecycle list over-approximates the reachable states soundly). But the refusal covers are trivial on the free-state model and must run from reset, and yosys merges the copies only if the state is structurally shared | covers from reset (allocation r2) |
| 12 | NOTE | the docs/279 K mapping matches `engp_props.vh` 118–134; nothing is over-claimed | - |
| 13 | NOTE | all arithmetic of docs/280 section 8 checks. MA-7 and MA-8 have unused capacity, so a transfer need not come from SA-1 | the SA-1 transfer request is withdrawn (section 3) |

## 2. Revised formulations (revision 2; deltas to docs/280)

### 2.1 M-2

**Scope stated exactly.** The Stage 4 M-2 harness (pm2) compares ENG-R and ENG-P control, status and refinement state, and the launch-comparison data `ea_max`, `rra`, `rrb`, on the control abstraction. It does not compare output data. The revision keeps that scope, and output-data correspondence is a separate question (D-5).

- **M2-L1 (control relation, cut reads).** As in revision 1, but the cut covers the read ports of `ea_max`, `rra`, `rrb` only.
- **M2-L2 (memory relation).** A symbolic entry of `ea_max`, `rra`, `rrb` only.
- **New M2-L3 (snapshot refinement mapping).** The snapshots are related, not equal. For each slot:
  - if the slot is not reference-using (`!su`), `sea_R = sea_P` and `seb_R = seb_P`;
  - if it is reference-using, `sea_R` and `seb_R` equal ENG-P's `rra` / `rrb` at that slot's launch.
  - While the slot is valid, those equal ENG-P's live `rra` / `rrb`. This needs the established M-6 hold lemma (`s41_sca` `sc_hold_r`, `sc_hold_c`, assumed at sizes where established) and AM-31 (`rpr`) for squashed slots.
  - Proved at a symbolic slot and entry.
- **Composition.** Temporal induction on G-ctl ∧ G-mem(3) ∧ L3. The cut of M2-L1 is discharged by G-mem. The cut-completeness STR covers the three memories.
- **Output-data correspondence (outside the current scope).** If D-5 requires it, it needs three things:
  - L3 above, so the converter scale agrees whether taken from ENG-R's snapshot or ENG-P's live references;
  - the buffer write path exercised (it is tied off in pm2);
  - the concrete cells, or the stall-invariance lemma of section 3, in place of the free `acc` / `y`.
- **Controls:** one per lemma, as in revision 1. For L3: a copy that captures ENG-P's references one launch late (must fail when a WRITE precedes the next launch).

### 2.2 M-5

The premise matrix of docs/280 section 2 stands, with these corrections:
- **P7 (product association) becomes row reuse.** T-P1 is an IND lemma: between a product's FIRST launch and its LAST's last row draining, no `tokfirst` enters the rows the product occupies, so its cells' sums are not re-initialized or reused by other work. In the same model: `mode_flush` cannot occur while the product is not IDLE (`fl_mode`, established).
- **T-K1(b) (systolic delay).** History ghosts per symbolic cell record the head's valid / first at the cell's distance. The cut-row source switch (397) is an explicit case: the cut row takes B0 or B1 per `y1s`.
- **Base cases** are added for the delay lemma at 16 x 16 and 64 x 64.

### 2.3 M-6

- **New M6-L0:** `dr < sm` of the draining slot, plus the `sel` bound. IND, as an extension of the lifecycle group, proved at 3 sizes BEFORE M6-L1 assumes it.
- **M6-L2's control is replaced.** The ghost captures the reference of a DIFFERENT index (ir + 1 mod m). It must fail whenever two references differ.
- **Base cases** are added for `sc_slot_free` at 16 x 16 and 64 x 64.

### 2.4 M-7

Unchanged in form. The refusal-class covers run on the reset model, not the free-state model. The two copies are built from one shared state vector, so that yosys sees the shared structure.

### 2.5 M-8 (assessment, revised)

**F5 corrected:** with CARB = 1 the grant is sticky (`rr <= g`). A partition that wants the bank keeps it as long as it wants it.

**Claim, per targeted squashed slot.** Let S be a squashed slot of partition p that exists at cleanup start: the slots squashed by the abort (F4), or the product slot squashed by the acknowledgment.

**Rank:** ρ(S) = the countdown of the slots ahead of or equal to S in p's drain order, plus their undrained rows, plus the `sel` gaps.

Slots launched AFTER the cleanup starts drain after S. The drain order alternates `dsl` and a new launch takes the other slot. So they do not enter ρ(S), and the repeated-abort objection does not apply to ρ(S).

**Lemmas (IND):**
- **L1:** ρ(S) never increases.
- **L2:** in a cycle with `enp`, ρ(S) strictly decreases.
- **L3:** `enp` = `!stall && !conflict`, and `conflict` of p's rows ahead of S is caused only by rows of slots in ρ(S) (older rows), never by later work.
- **L4:** ρ(S) = 0 implies S has gone, so (`rret`) `rpr` clears, and for a faulted product IDLE follows.

**Abort cleanup:**
- every slot in ρ(S) is squashed and drains without the output (F1);
- **conditional progress holds under EA-1 alone** (p's `stall` low infinitely often).

**Fault cleanup:**
- slots ahead of S may be non-squashed;
- they need EA-3 (p's `out_ready` infinitely often) and the converter grant;
- under CARB = 1 the grant needs EA-4′: the other partition's demand for the bank is not permanent. This is an assumption about the OTHER partition: D-2.

**Not claimed:**
- that p returns to full quiescence while new work keeps being accepted (D-6);
- any latency bound;
- any cover as a proof.

### 2.6 M-11 (revised)

**M11-L1 becomes a conditional structural lemma.** In SPLIT, with the mode constant (`fl_mode`), the cone of p's protected state contains q's state only through an enumerated list of paths. Each path gets an IND lemma stating that in SPLIT it does not change p's protected state:

| path | lemma |
|---|---|
| the `cf_part` multiplexer | a configuration action presented for q leaves p's configuration state unchanged |
| `mode_ok` / `ready` | they affect p's acceptance only through the mode (M11-L2) |
| `row_fire[q]` in `rowconf` | only q's rows; in SPLIT p's rows are disjoint (`lowmask`) |
| the output bus through `sela` | timing only, and the data are p's own row |
| the `en` and cut-row multiplexers | p's rows only in SPLIT |

Two paths are not closed by a lemma; they need environment conditions:
- **the shared operand buffer B0 through `psh`;**
- **the loader write ports reaching every row.**

They are p-protected only if q's loader writes neither p's rows nor a buffer p is reading. That is an environment assumption (D-3), unless the contract requires the engine to enforce it.

**M11-L3 uses p-local event alignment.** Every p-input that is not a start is presented relative to p's own events, not to cycles:
- an abort at "after p's i-th accepted row" or "after p's j-th acceptance";
- an acknowledgment at "after p's ERROR is entered";
- a configuration action at "after p's j-th acceptance".

The two copies then see the same p-transaction sequence at the same p-progress points, and grant-timing differences can only stretch time. Comparison at p's transaction boundaries is of:
- the control and accounting state;
- the configuration and references;
- the row tags and order;
- with the stall-invariance lemma, accumulator contents and row data.

**N per size:** configuration (m + n WRITEs and a COMMIT) plus FIRST, CONT, LAST plus one abort or start.
- At 4 x 4: N = 16, from reset.
- At 16 x 16 and 64 x 64 a from-reset N is impractical (up to 128 WRITEs). The larger sizes need segment induction from an arbitrary pair of states related by a BOUNDARY RELATION. That relation is larger than the protected state: it must cover `rr`, the row-chain tail and the snapshots, or show they do not matter. **This formulation is not ready; D-4.**

**New lemma (SA-1): cell stall invariance.** Two copies of the pinned `mx_cell` receive the same sequence of enabled (`en && v_in`) operand pairs with different enable schedules. Their `acc` is equal after the same number of enabled terms. This lets M11-L3 and an output-data M-2 (D-5) compare accumulator contents and row data, even though the abstraction frees `acc`.

## 3. Revised per-job allocation (revision 2, PROPOSED: needs approval before execution)

**Default:** 300 s per check; no exception. Every new model passes a non-author review of its properties, assumptions, cuts and ghosts BEFORE its first solver attempt.

**Remaining capacity after the K reproof:**

| | MA-1 | MA-2 | MA-3 | MA-4 | MA-5 | MA-6 | MA-7 | MA-8 | SA-1 | DG | sum |
|---|---|---|---|---|---|---|---|---|---|---|---|
| s | 1,014.6 | 576.3 | 588.9 | 958.3 | 340.7 | 514.8 | 1,298.6 | 570.0 | 1,480.0 | 600.0 | 7,942.2 |

**M-2, MA-1 (1,005 of 1,014.6):**

| check | limits (s) | total |
|---|---|---|
| `s42_m2_ctl` | 4 x 4 (30, 30, 30, 30); 16 x 16 (35, 60); 64 x 64 (50, 300) | 565 |
| `s42_m2_mem` | 4 x 4 (20, 20, 20); 16 x 16 (20, 40); 64 x 64 (40, 60) | 220 |
| `s42_m2_snap` | the same as `s42_m2_mem` | 220 |
| `s42_m2_cut_str` | STR | 0 |

**M-6 lemma M6-L0, MA-2 (350 of 576.3):**

| check | limits (s) | total |
|---|---|---|
| `s42_lc_dr` | 4 x 4 (30, 30); 16 x 16 (40, 40); 64 x 64 (60, 150) | 350 |

**M-7, MA-3 (490 of 588.9):**

| check | limits (s) | total |
|---|---|---|
| `s42_m7_one` | free-state checks 30, 60, 250 | 340 |
| `s42_m7_one` controls | 4 x 4 30; 64 x 64 60 | 90 |
| `s42_m7_one` refusal covers | from reset, 16 x 16 | 60 |

**M-5, MA-4 (940 of 958.3):**

| check | limits (s) | total |
|---|---|---|
| `s42_m5_feed`, including T-P1 row reuse | 4 x 4 (30, 30, 40, 30); 16 x 16 (40, 50); 64 x 64 (100, 230) | 550 |
| `s42_m5_delay` | 4 x 4 (20, 30, control 20); 16 x 16 (30, 60); 64 x 64 (60, 170) | 390 |
| `s42_m5_inst_16` | STR | 0 |

**M-6:**

| check | alloc | limits (s) | total |
|---|---|---|---|
| `s42_m6_assoc` | MA-5 (290 of 340.7) | 64 x 64 (60, 200); control 4 x 4 30 | 290 |
| `s42_m6_der` | MA-6 | control 4 x 4 30; 16 x 16 60; 64 x 64 150 | 240 |
| `s42_m6_snap` | MA-6 | 16 x 16 (free 20, base 20, step 50); 64 x 64 (free 50, base 40, step 90) | 270 |

MA-6 total: 510 of 514.8.

**M-8, MA-7 (650 of 1,298.6):**

| check | limits (s) | total |
|---|---|---|
| `s42_m8_rank` | 4 x 4 (30, 30, 60, 30); 16 x 16 (60, 60); 64 x 64 (100, 280) | 650 |

**M-11, MA-8 (420 of 570.0):**

| check | limits (s) | total |
|---|---|---|
| `s42_m11_cone` | conditional STR, 3 sizes | 0 |
| `s42_m11_paths` (the per-path lemmas) | inside the M11-L3 models | - |
| `s42_m11_sched`, p = 0 and p = 1, N = 16 from reset | 4 x 4 (30, 90, 60, 30) each | 420 |

**Cell stall invariance, SA-1 (240 of 1,480):**

| check | limits (s) | total |
|---|---|---|
| `s42_cell_stall` | base 60, step 120, control 60 | 240 |

**Totals:**

| | s |
|---|---|
| proposed | **4,895** |
| unallocated | **3,047.2** |

**No transfer is requested.** The docs/280 request to move SA-1 → MA-8 is withdrawn. 16 x 16 and 64 x 64 M-11 checks are not proposed until D-4 is decided.

**Order:**
1. STR checks;
2. M6-L0 (`s42_lc_dr`), because M6-L1 assumes it;
3. the 4 x 4 rungs with their controls;
4. 16 x 16;
5. 64 x 64.

**Stop rules:**
- obligation-scoped: a lemma's timeout or failure stops that lemma's ladder only;
- a functional counterexample stops everything and is preserved; a corrective release is then requested;
- no automatic retry.

**Simulation:** none planned; 14 attempts in reserve.

## 4. Mandatory-criterion matrix (E2, after the K reproof)

| criterion | status (docs/278 disposition plus Stage 4.2) | open obligations |
|---|---|---|
| M-1 | MET (accepted) | final applicability recheck at submission of Stage 4 |
| M-2 | 4 x 4 ACCEPTED within scope | 16 x 16 / 64 x 64 via M2-L1 to L3; scope question D-5 |
| M-3 | MET (accepted) | - |
| M-4 | K accounting **ESTABLISHED on E2 at 3 sizes (account level)**; relation 4 x 4 accepted within scope | relation at 16 x 16 / 64 x 64 (M7-L1); the cell-level accumulated K (T-K1, with M-5) |
| M-5 | **MANDATORY OPEN.** Premises P1, P2, P3, P9 ESTABLISHED; P11 at 4 x 4 and 64 x 64 | P4 (B-4), P5, P6, P7 (row reuse), P10, P11 at 16 x 16 |
| M-6 | lifetime and isolation at 3 sizes, derivation and association at 4 x 4 / 16 x 16, all accepted within scope | M6-L0 to L3 at 64 x 64; snapshots at 16 x 16 / 64 x 64 |
| M-7 | 4 x 4 accepted within scope | M7-L1 at 16 x 16 / 64 x 64 |
| M-8 | safety MET at 3 sizes (accepted) | conditional progress (section 2.5); D-2, D-6 |
| M-9 | MET (accepted) | - |
| M-10 | MET (accepted) | - |
| M-11 | **MANDATORY OPEN.** SPLIT simulation 8/8 on E2; structural closure on E1 only | conditional STR and path lemmas; M11-L3 at 4 x 4; larger sizes D-4; environment conditions D-3 |
| M-12 | MET (accepted) | recheck on the final candidate at the Stage 4 submission |

**AM-31 (docs/278 section 2):**
- **Distinctions kept:** product invalidation (the product state goes IDLE or ERROR at once); abort acknowledgement (`ack_ok`, held ERROR); squashed-slot draining (`sq`, F1); outstanding-consumer retirement (`rret` when the squashed slot's last row has gone); reference mutation eligibility (`rpr` refuses WRITE / COMMIT / CLEAR until then).
- **Scope:** partition-local, no global idle. It is not broadened.
- **SPLIT interaction:** covered by M-11 (`rpr[q]` not in p's cone; p's aborts in p's sequence) and by the SPLIT simulations already run on E2.

## 5. Addendum to docs/279 section 3 (SA-1 check), recorded here without changing docs/279

docs/279 section 3 said that no mandatory criterion's plan uses SA-1. That was true of the plan at the time of the adjustment. **Revision 2 of the Stage 4.2 plan now uses SA-1** for the cell stall-invariance lemma, which M-11's data comparison needs (R-6 finding 4). The adjustment leaves 1,480 s in SA-1, of which revision 2 plans 240 s. So the approved adjustment still removes no evidence the plan needs. **No further reduction of SA-1 is requested.**

## 6. Remaining blockers and owner decisions

**Blockers to Stage 4 acceptance:**
- M-5 and M-11 (mandatory open);
- M-2, M-6 and M-7 at the larger sizes;
- M-8 conditional progress;
- the cell-level K items of M-4.

**Decisions requested:**
1. **D-1. Approve the revision-2 allocation (section 3) for execution.** Each new model would go through a non-author review before its first attempt, and the stop rules above would apply.
2. **D-2. Cross-partition progress under CARB = 1.** The candidate's converter arbitration is sticky (`rr <= g`). While one partition keeps wanting the single converter bank, the other partition's normal drain is blocked indefinitely, even when both outputs are ready, and so is its fault cleanup when it has an earlier non-squashed row. Abort cleanup is not affected. Options:
   - (a) accept this as shared-resource timing interference, under the environment assumption that neither partition's bank demand is permanent;
   - (b) treat it as a fairness defect, which needs a separate corrective release (RTL), outside Stage 4.2.
3. **D-3. Cross-partition data paths in SPLIT.** These are the shared operand buffer B0 (through `psh`) and the loader write ports that reach every row. They keep p's state protected only if q's loader never writes p's rows or a buffer p is reading. Is that an approved environment obligation (the loader's), or must the engine enforce it?
4. **D-4. M-11 at 16 x 16 and 64 x 64.** These need a segment-induction formulation with a boundary relation larger than the protected state, which is not yet ready. Options:
   - (a) accept that M-11 at those sizes stays open until that formulation is preregistered;
   - (b) direct a different route.
5. **D-5. Scope of M-2.** Does M-2 require output-data correspondence between ENG-R and ENG-P, or the control, refinement and launch-comparison data of the Stage 4 harness?
6. **D-6. Scope of M-8 progress.** Is it the per-squashed-slot claim of section 2.5 (each squashed slot drains and `rpr` clears), or does it also require the partition to reach quiescence while new work keeps being accepted? The latter needs a bound on new acceptances.

**Regression:** the committed-tree regression of docs/277 (364 passed, four standing exclusions) is preserved and was not repeated (docs/278 section 16). The Stage 4.2 tests (runner validation, record tests) were run on the files they test.
