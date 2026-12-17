# 130. PE-2 Gate C submission (end of P5 documentation and implementation planning)

> Status: SUBMISSION FOR REVIEW. **Stopped at Gate C.** P5 produced documents only: no RTL was written or changed, no simulation, formal, synthesis or
> numerical run was made, no DSE, no budget of Gate A or P4.1 was used, no production default changed, no contract amended, `aix-arch` read only.
> PE-1.5: CONDITIONAL ARCHITECTURAL CLOSURE; VERIFICATION OBLIGATIONS OPEN; tag `pe1_5-conditional-closure` = `be36f63`. **Architecture A remains
> normative; architecture B is the conditional design assumption of everything below. No implementation stage is authorized.**

## 1. What is submitted (docs/124 item 12)

| item | where |
|---|---|
| final proposed PE-2 implementation contract | docs/128 (binding docs/112, 114, 115, 122, 125) |
| stage-specific acceptance matrix | docs/129 section 2 |
| verification plan and budgets | docs/129 sections 0, 1 (proposals; nothing authorized) |
| conditional numerical architecture specification | docs/125 |
| architecture-level decision request and metadata-producer handoff | docs/126; docs/116 revision 3 |
| real-tensor evaluation plan | docs/127 (not executed) |
| exact isolated-engine and integrated-PE entry gates | docs/129 section 3 |
| inherited-obligation register | docs/101 section 8 (and sections 1 to 7) |
| physical-feasibility risks | section 3 below; docs/125 section 3 |
| remaining blockers | section 4 below |
| explicit implementation authorization requests | section 5 below |
| the owner's decision as recorded | docs/124 |

## 2. The plan in brief

Nine stages (docs/129). Stages 1 to 6 refine the ENGINE in isolation (compatibility baseline; accumulator widening as its own compute-datapath stage;
references; persistent lifecycle; multi-K-block numerical verification; partition isolation). Stages 7 to 9 are INTEGRATED (sequencer and context
manager; PE top with the L1 and the external-service interface; acceptance). Proposed budgets in total: 1,184 simulation runs, 148 solver-hours,
34 synthesis runs, each stage to be authorized separately.

## 3. Physical-feasibility risks (qualitative unless marked; nothing synthesized)

| risk | what is known | what would settle it |
|---|---|---|
| P-1 the widened accumulator in every cell: +8 flip-flops per cell (+32,768 at 64 x 64), +8 adder positions on the cell's longest path, +16.7 % accumulator read-out wiring, a 56-bit converter | static counts (docs/125 section 3); upstream's 11 % per cell for 64 bits is the only cost figure and is not ours | stage 2: synthesis comparison and path attribution |
| P-2 reference multiplexers and launch comparators on the operand-buffer-to-cell feed path | location known; timing unknown | stage 3 synthesis of the feed path |
| P-3 the array's full-scale critical path was never attributed (AC-76) | open since PE-1.5 | stage 2 and stage 9 |
| P-4 the operand load path has no slack against the array (128 beats per 128-cycle block on one load port) and is the long-product bottleneck in the model | static count and model-only result (docs/128 section 6) | accepted as the baseline's rate; a later feeder refinement milestone, not planned here |
| P-5 SPLIT residency adds a second reference set and a per-partition flush | small state; new control in the engine | stage 6 |
| P-6 six new control modules with ten cross-component invariants | none proved | stages 7, 8 |
| P-7 formal scalability: every inductive PE-1.5 result is at reduced size | unchanged | the proof architecture of docs/94; stage budgets |
| P-8 endpoint capacities beyond 2 / 4 are little exercised on RTL (4 / 8: four development runs) or not at all (8 / 16) | docs/112 | stage 8, 9 |

## 4. Remaining blockers

| blocker | blocks | owner of the resolution |
|---|---|---|
| B-1 architecture-level approval of B (docs/126 part I) | stages 3 to 6 as implementations of B; everything integrated | architecture owner (`aix-arch`) |
| B-2 the metadata-producer contract (docs/126 part III): no producer, format, identity or transport exists upstream | stage 5's result counting beyond a component exercise; stages 7 to 9 | architecture owner |
| B-3 no real-tensor evidence (docs/127 needs approved sources and budget) | the "real-workload relevance" part of B-1; the reserve W = 64, S = 32 question | architecture owner / PE-2 owner |
| B-4 OB-2, OB-3 independent composition review (not done) | stage 7 | independent reviewer |
| B-5 OB-8 NOT ESTABLISHED | stage 8 | implementer, when authorized |
| B-6 C1 to C3 open | stage 7 | implementer, when authorized |
| B-7 AC-70 amendment not applied / contract unresolved | finalizing the sequencer contract (stage 7) | PE-2 owner |
| B-8 verification infrastructure, Docker, CI (NO CI RESULT) | the campaigns of every stage at the milestones of docs/129 section 0 | implementer, when authorized |
| B-9 PE2-IF-EXT is a first statement, not approved | stage 8 | PE-2 owner |
| B-10 physical feasibility of the widened array unknown | approval of B (it must address it); can be addressed by stage 2 alone | PE-2 owner (authorization of stage 2) |

## 5. Implementation authorization requests (each separate; none assumed)

| # | request | depends on | proposed budget |
|---|---|---|---|
| R-1 | the infrastructure items of docs/129 section 0 needed for stage 1 | nothing | no simulation, formal or synthesis budget; tooling only |
| R-2 | **stage 1** (existing-engine compatibility baseline) | R-1; the stage contract (docs/129) | 64 simulation runs, 8 solver-hours |
| R-3 | **stage 2** (accumulator datapath refinement) as the physical-feasibility investigation, ahead of the approval of B if the owner so decides | R-2 accepted | 64 simulation runs, 4 solver-hours, 12 synthesis runs |
| R-4 | execution of the real-tensor evaluation (docs/127) | approved sources and budget | at most 384 numerical configurations, 64 prompts per model |
| R-5 | stages 3 to 6 | B approved (B-1); R-3 accepted | as docs/129 |
| R-6 | stages 7 to 9 | B-2, B-4 to B-9 | as docs/129 |

Recommended order: R-1, R-2, R-3 can proceed without the architecture-level decision (stages 1 and 2 do not implement B's semantics and touch nothing
of the L1 or the external side) and would supply the physical-feasibility evidence that decision needs; R-4 in parallel if sources are approved.

## 6. Decisions requested at Gate C

1. The handoff of docs/126 to the architecture level (and whether PE-2 work waits for it beyond stages 1 and 2).
2. The implementation contract docs/128: accepted as the contract an authorized implementation would follow?
3. The stage plan and its proposed budgets (docs/129); the acceptance matrix.
4. The entry gates of docs/129 section 3, in particular: OB-2 / OB-3 and C1 to C3 at stage 7; **OB-8 at stage 8 or at stage 7**; the rule that isolation is shown by the instantiated-module list.
5. `slack_max` semantics: an over-slack product is INVALIDATED when a limit is configured (docs/125 section 4.4), or only reported?
6. The authorization requests R-1 to R-6.
7. The real-tensor plan: sources and budget (docs/127 section 2, 7).

## 7. What Gate C does not establish

Anything on RTL; that B is approved or accurate on real tensors; any physical feasibility; any safety, ordering or progress property (OB-2, OB-3,
OB-8, C1 to C3, AC-70 are exactly where they were); that the proposed budgets suffice.
