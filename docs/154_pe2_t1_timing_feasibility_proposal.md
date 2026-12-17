# 154. PE-2: T-1 timing-feasibility proposal for the accumulator feedback path (plan only)

> Status: PROPOSAL (docs/149 item 6). **No synthesis, static timing analysis, placement, routing or RTL optimization was run for it or is authorized by it.** Section 1 is an inspection of artifacts that already exist. T-1 stays OPEN. No frequency, area or N4P statement is made anywhere in this document. W = 64 and alternative accumulator architectures are outside it.

## 1. Cause of the increased generic depth (inspection of the saved Stage 2 netlists)

Source: `build/pe2_s2/synth/cell_w48/netlist.json`, `cell_w56/netlist.json` and their logs; the per-bit profile is saved as `results/pe2_s2/t1_cell_depth_profile.json` (post-processing, no run).

| observation | W = 48 | W = 56 |
|---|---|---|
| longest path from any accumulator flip-flop to the D input of accumulator bit i | 5 at bit 0; 23 at bit 8; 39 at bit 16; 55 at bit 24; 71 at bit 32; 87 at bit 40; **103 at bit 47** | 5; 23; 39; 54; 71; 87; 103 at bit 48; **117 at bit 55** |
| the same from accumulator bit 0 only | 102 at bit 47 | 116 at bit 55 |
| from an accumulator bit to its OWN D input | 5 to 8 cells at every bit | the same |
| longest path from any start to accumulator bit i | 60 at bit 0, **162 at bit 47** | 60 at bit 0, **176 at bit 55** |

**Reading.** The depth into accumulator bit i grows by 2 cells per bit position, linearly, at both widths, and the two profiles coincide bit for bit up to position 47 (within one cell). The feedback path is therefore a RIPPLE carry chain of the accumulate adder, two NAND levels per bit; widening by 8 bits adds 8 positions to it (+14 cells measured). The longest path into the accumulator is that same chain behind a front end of about 60 cells (the 8 x 8 multiplier, the alignment shifter and the negation), which does not depend on W; hence +14 on 162.

**Why it is a ripple chain.** The logs show that Yosys mapped the adder (`$alu`, `mx_cell.v:31`) with its Brent-Kung carry-lookahead template (`_90_lcu_brent_kung`), a logarithmic structure. The subsequent `abc -g NAND` step runs an area-oriented script on a library of unit gates with no delay target (`strash; &fraig; scorr; dc2; dretime; &dch -f; &nf`), and its result has the linear profile above: the mapper traded the lookahead structure for fewer cells. **The +13.6 % is thus a property of an area-driven generic mapping without a timing constraint, in which adder depth is linear in the width by construction.** It shows that the feedback path gets longer in THAT mapping; it does not show what a timing-driven flow, which selects an adder architecture against a clock constraint, would do. In a logarithmic adder 48 -> 56 bits is at most one additional prefix level; whether that level, or the wider wiring, costs anything at a given clock is exactly what is not known. No conclusion about frequency is drawn in either direction.

## 2. Proposed study: matched W = 48 / W = 56 technology-mapped synthesis and static timing

### 2.1 Tools

| need | available now | to be obtained (free, open source) |
|---|---|---|
| synthesis to a cell library | Yosys 0.71 with its ABC (`abc -liberty`, `dfflibmap`, `-constr`, `-D <period>`), installed | - |
| static timing analysis | Yosys's own `sta` pass (a simple topological estimate from Liberty tables; not a sign-off tool) | OpenSTA (GPL-3.0, the timing engine of OpenROAD): NOT installed; a local build or package would be needed and its exact revision pinned. Without it the study can only use ABC's own delay report and Yosys `sta`, a weaker result that would be labelled so |
| placement, routing, parasitics | none; **not proposed** in this first study | OpenROAD exists; a wire-load-free, pre-layout comparison is the proposed scope |
| commercial tools, foundry libraries | none; none are available to this repository | - |

### 2.2 Legally accessible standard-cell libraries (none is on this machine; none was downloaded)

| library | licence | what it is | role proposed |
|---|---|---|---|
| ASAP7 (Arizona State University, 7.5-track cells) | BSD 3-Clause | a PREDICTIVE 7 nm FinFET kit for academic use: not a foundry process, not calibrated to any product | primary PROXY: the only openly licensed FinFET-class library; nearest in device type to the target, still two nodes and a different (fictitious) process away |
| NanGate FreePDK45 Open Cell Library | open licence of the kit (distributed with OpenROAD flow scripts) | predictive 45 nm planar | second proxy: checks whether a conclusion is an artefact of one library |
| SkyWater SKY130 `sky130_fd_sc_hd` | Apache-2.0 | a real, manufacturable 130 nm process | third proxy, real silicon data, far from the target node |
| TSMC N4P | not accessible | the target of the architecture documents | **NOT USED. No N4P timing or area statement can come from this study** |

Exact library revision (git commit of the distribution), file names and sha256 are to be recorded at download, in the preregistration, before any run. Corners proposed: for each library its typical corner (ASAP7: RVT cells, TT, 0.7 V, 25 C) as the primary comparison, and its slow corner as a sensitivity; one threshold-voltage flavour, no multi-Vt optimization.

### 2.3 Method (matched pairs; only W differs)

| | |
|---|---|
| designs, in this order | (1) `mx_cell` alone, W = 48 and W = 56: the accumulator feedback path is entirely inside one cell. (2) `win2f32` alone, both widths: converter timing. (3) a REDUCED array, engine 4 x 4 with KMAX = 4: read-out selection and converter in context, with the operand buffers small. (4) engine 8 x 8, KMAX = 16, only if (1) to (3) leave a question open. No 64 x 64 and no full-engine physical campaign in this study |
| sources | the pinned, unmodified modules at `be36f63`, parameterized exactly as in Stage 2. No RTL change, no retiming directive, no manual adder selection |
| flow | `read_verilog -sv; hierarchy; proc; flatten; synth; dfflibmap -liberty; abc -liberty -constr -D <period>; opt_clean; stat -liberty`, then timing with the chosen STA tool. One script for both widths |
| constraints, identical for both widths | one clock; the same period target; the same input and output delays; the same driving cell and load; no wire-load model (stated as a limitation) |
| clock sweep | the constraint decides the adder the mapper builds, so a single period is not meaningful. Each design is mapped at a ladder of period targets (proposal: 8 values, from clearly relaxed to clearly unachievable for that library), and the achieved worst slack recorded at each. The comparison is the minimum achieved period of each width, and the area at equal achieved period |
| paths reported | (a) accumulator feedback: every flip-flop of `acc` to every flip-flop of `acc`, endpoint by endpoint; (b) the longest path into `acc` from the operand registers (multiplier, shifter, adder); (c) accumulator to converter output and to the next register (read-out, converter), in designs (2) to (4); (d) the design's overall worst path and its class, to see whether (a) is the limiting path at all |
| area | cell area from the Liberty data, total and by hierarchy (cell, converter, read-out, control, operand buffers) where the hierarchy is kept; flip-flop and combinational area separately. The operand buffers are flip-flops in this flow and would be memory macros in a product: reported separately and excluded from any ratio that is quoted |

### 2.4 Configurations and budget (proposal; nothing granted)

| item | count |
|---|---|
| synthesis-and-timing runs, primary library | cell: 2 widths x 8 periods = 16; converter: 16; 4 x 4 array: 2 x 4 = 8; 8 x 8 (conditional): 2 x 2 = 4. Total 44 |
| second and third library, cell and converter only, 4 periods | 2 x (2 x 4 + 2 x 4) = 32 |
| development and failures | 12, all counted |
| **total proposed** | **88 runs**, each with a limit of 1,800 s and 16 GB |
| expected run time | a cell or converter run: under a minute; the 4 x 4 array: minutes; 8 x 8 KMAX 16: tens of minutes. A few hours in all (expectation) |
| storage | libraries: ASAP7 about 1 to 2 GB as distributed (the Liberty files alone far less), the others below 1 GB; netlists and reports below 2 GB. Within the 62 GiB now free |
| preregistration | libraries with revisions and hashes, corners, the period ladder per library, the path classes, the tables to be produced and the decision rule, all fixed before the first run; every run in a ledger; failures and unachievable periods preserved |

### 2.5 Decision criteria (proposal) and what each outcome would mean

| outcome on the PRIMARY proxy, cell level | proposed reading |
|---|---|
| minimum achieved period of W = 56 within 5 % of W = 48, and the accumulator feedback is not the cell's worst path at either width | T-1 answered at proxy level: the generic +13.6 % does not carry over to a timing-driven mapping. T-1 could be CLOSED AT PROXY LEVEL with the limitation stated; physical targets stay NOT EVALUATED for the target technology |
| between 5 % and 10 % | reported as within the owner's reassessment band at proxy level; T-1 stays open for the owner's judgement |
| above 10 %, or the feedback path becomes the worst path only at W = 56 | T-1 CONFIRMED as a risk at proxy level; an accumulator-architecture question for the owner (not studied here) |
| the libraries disagree in direction | reported as inconclusive; no library is chosen after the fact |

The same percentages are the owner's stated physical targets (docs/139 section 4); using them as the reading rule is a proposal.

### 2.6 Limitations, stated in advance

A proxy library is not the target process: ratios between two widths transfer better than absolute numbers, but they do not transfer with any guarantee, and **no N4P feasibility claim follows from any outcome**. Pre-layout timing ignores wires, which matter for a 4,096-cell array and for the read-out selection far more than for one cell. Yosys and ABC are not a production synthesis flow: their adder and multiplier architectures and their timing-driven optimization are weaker than a commercial tool's, so both widths may look slower than they would be, and the ratio is the object, not the level. A predictive kit's absolute delays describe no real device. The study says nothing about power, clock distribution, or the memory macros that replace the operand buffers. AC-76 is not closed by it. If OpenSTA cannot be installed, the study falls back to ABC's and Yosys's own estimates and is labelled accordingly, or is not run: the owner's choice.
