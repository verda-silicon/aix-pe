# 97. PE-1.5: charter of the independent review of the OB-2 / OB-3 composition

> Status: CHARTER for a review that has NOT taken place. Written by the implementer of the proof, so it is not the review. It adds no evidence and upgrades
> nothing: **OB-3 is COMPOSITIONAL PROOF PROPOSED — MANUAL REVIEW PENDING; OB-2 is qualified where it relies on the same abstraction** (docs/96). Gate:
> before PE-2 integrated RTL implementation. The object under review is docs/91 at the tag `pe1_5-conditional-closure`, with the records it cites.
>
> The owner's instruction (docs/96 item 1): **the absence of same-cycle signal dependencies alone does not establish a sound assume-guarantee composition.**
> docs/91 section 5.4 rests its non-circularity on exactly that absence. This charter therefore lists, aspect by aspect, what docs/91 does NOT yet show
> and what the reviewer must examine. Where the implementer knows of a weakness, it is stated as one.

## 1. What is claimed, and by which kind of step

| piece | kind | where |
|---|---|---|
| lemmas S3, AMAP, GF, S2, T, J(r) for one real port alone and beside an abstract port | machine-checked, reduced sizes | docs/91 section 3, records in `results/pe1_5f3/formal/` |
| P-c, P-b (reads) hold for a real port | machine-checked (assertions E-c, E-b of the table in the harness) | docs/91 5.3 |
| **P-a, P-b (writes) hold for a real port** | **manually derived** from three RTL assignments and the machine-checked JW | docs/91 5.3 |
| **step P: both real ports keep P, hence J(0) and J(1) hold with two real ports** | **manual**: circular assume-guarantee, argued by induction over time | docs/91 5.4 |
| **step G: from the watched read to every bank read** | **manual**: a ghost oracle and a counting argument | docs/91 6 |
| **step C: the chain to B2 and B4** | **manual** over machine-checked lemmas | docs/91 7 |
| the same four statements and step P as the environment of the TABLE in the write-side proof (OB-2) | as above | section 3 below |

## 2. The five aspects the review must examine

**2.1 Temporal dependencies.**
- docs/91 argues only about the cycle t at which a statement is evaluated. The reviewer must check the dependence of each port's statements on the
  OTHER port's behaviour at EARLIER cycles, through every register: the table's entries and counts, the control arbiter's pointer, the front's trackers.
  The argument needs that every such history is a history the abstract-port harness also has; that is the simulation claim of 5.2, which must be checked
  for the whole prefix, not for one cycle.
- Lemma J(r) is proved under the assumption P(q) in EVERY cycle, including cycles after t. The step uses it for a prefix up to t. That is sound only if
  every prefix that satisfies P(q) can be extended to an execution that satisfies it for ever (the assumptions never become jointly unsatisfiable). docs/91
  asserts it in one line ("all readies low, `fl_done` low"). To be checked: together with the read channel's memory assumption and the guard's two
  assumptions about its write channel; and that the recorded covers of the `rdown_abs_*` runs show the assumptions are not vacuous in the states that matter.
- Combinational control (`RCM = 0`, the historical reference): a control operation is linearized in the cycle it is offered; whether any of a port's four
  statements then depends on the other port's same-cycle control request must be read separately from the registered case. One check exists for port 0.

**2.2 Shared state.**
- The two ports share the table (entries, per-entry counts, the lists of outstanding requests), the control arbiter and, in the full L1, the interconnect
  and the banks. docs/91 treats the interconnect as "grants free" in the joint harness; the reviewer must confirm that nothing else couples the ports:
  in particular the sticky overflow flag of the front, the table's handling of a manager that closes (it acts on entries another port reads or writes), and
  retirement (an entry is freed when EVERY port's count is zero).
- Whether an action of port q that is LEGAL under P(q) can put the shared table into a state from which port r's statements fail later. The machine
  check covers this for the abstract q; the question is again whether the abstract q covers the real one (2.5).

**2.3 Initialization.**
- The base of the induction is stated for the reset cycle in one sentence. To be checked: the first cycles after reset for both ports (HELD, CLOSED,
  first opening), including the corrected flush statement's "since the reset" case; and a reset in the middle of an execution (the L1's reset is common to
  both ports): the with-reset variant was run for port 0 real only.
- The harness's assumptions are not in force during a reset cycle; that the real signals need no constraint there must be confirmed.
- The ghost state (the watched read, the harness's counters) after a reset and after a port flush.

**2.4 Inductive preservation.**
- Each machine-checked lemma is an invariant by k-induction INSIDE its harness. The composition uses it as a property of the reachable states of the
  two-real-port system. The reviewer must check the inclusion "reachable states of the real system, projected, are reachable states of the harness" as a
  statement about executions (it follows from 2.5 if that holds), and that no lemma is used for a state outside it.
- The invariants are asserted "if the port is open" in several places; what holds while a port is closed, flushing or just reopened is carried by
  deterministic resets of the channel and the tracker. docs/91 does not spell this out; the harness comments do (`formal/pe1_5d/rdown_fv.sv`).
- Step G's counting ("the tracker's count is at most the acceptances of this opening") is not an assertion of any check.

**2.5 Abstraction coverage.**
- Completeness of the interface: docs/91 lists the signals a port's modules give to the front and the table "by reading the port list". To be verified
  against `rtl/l1/l1_top.v` and `rtl/matrix_subsystem_top.sv` as instantiated, not against the harness.
- The harnesses' wiring is a hand copy of `rtl/l1/l1_top.v` (and `rdown_abs_fv.sv` is generated from `rdown_fv.sv` by text substitution); it is not
  machine-compared with the design's wiring.
- Whether the abstract port admits EVERY legal behaviour of a real port: free signals, minus the four statements. The two manually derived statements
  (P-a, P-b for writes) are the place where a real port could, if the derivation is wrong, do something the abstract port cannot.
- Parameters: every lemma is for reduced sizes (docs/91 section 8); two ports; the abstract-port harness was not run at read latency 2, and with port 1
  real only at latency 1 with registered control. The composition is argued for the candidate's sizes; the lemmas are not proved there.
- The memory is abstracted in the joint harnesses (responses free under the read channel's assumption); data alignment is outside OB-3.

## 3. OB-2 (write side): where it relies on the same abstraction

| part of OB-2's proof | status |
|---|---|
| S3 (interconnect), S1 (write channel alone) | independently established, inductive |
| JW (table write count = channel write count) with TWO REAL ports in one induction | independently established in stage f.2 (`align_writes_2_ports*`, records on that stage's files; the table's assumptions are not in force in them) |
| the table's invariants T1 to T8, among them "an outstanding write's entry stays WRITING or RETIRING with its writer, generation and range" | inductive UNDER the table's environment assumptions E-a to E-d for every port |
| **E-a to E-d for both ports of a two-port table at once** | E-b for reads was an OPEN assumption until stage f.3. For ONE port they are asserted and proved in the one-port joint harness. For TWO ports they are discharged only through the abstract-port step P: **this is where OB-2 depends on the unreviewed composition** |
| the chain (bank write -> lane -> outstanding request -> table entry) and the generalization from the watched write | manual steps of the same form as OB-3's steps C and G; never independently reviewed |

Consequence, recorded in docs/82: the conclusion "no unauthorized write with two ports, for unbounded time" is QUALIFIED by this review. The lemmas in the
first three rows stand on their own.

## 4. What the review should produce

For each of 2.1 to 2.5 and for section 3: accepted, or a counter-argument, or a named additional obligation (a lemma that would have to be machine-checked,
e.g. P-a and P-b for writes as assertions of the abstract-port harness; the tracker-count inequality of step G; the harness wiring against the design's).
No solver run is authorized under PE-1.5 to supply such a lemma; if the review asks for one, that is a request to the owner. The dispositions stay as
they are until the owner decides on the review's result.
