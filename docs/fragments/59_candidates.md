Candidates are points to carry into stage f for confirmation, each with the condition under which it is the right one and the evidence it has. None is
selected. No L1 capacity, bank organisation, physical bandwidth or product architecture is frozen.

**L1 capacity** (a capacity is a candidate FOR A WORKLOAD SHAPE AND AN INTERFACE, never by itself):

| candidate | it is enough when | what it gives, against static scheduling at 512 KiB | evidence |
|---|---|---|---|
| 512 KiB | the external interface does not limit the run (256 or 128 bytes per cycle, steady); or the workload streams (set K); or it uses data again with a skew | every run of this stage under static scheduling has its knee here or below. With reuse-aware residency at 64 bytes per cycle: 8 %, 10 % and 19 % fewer cycles on classes i, ii and iii (RV-held), and 28 % to 63 % fewer bytes from outside at any interface | RTL-SIMULATED (xc4) and MODEL |
| 1 MiB | a cyclic working set between 512 KiB and 1 MiB on an interface that limits the run | a further 8 % on class ii (0.896 to 0.824 of static), all of it from one layered workload | RTL-SIMULATED (xc4): one workload; MODEL: section 5 |
| 2 MiB | a cyclic working set between 1 MiB and 2 MiB on an interface that limits the run | a further 10 % on class iii (0.806 to 0.729), from the two layered workloads | RTL-SIMULATED (xc4): two workloads; MODEL: section 5 |
| 256 KiB | (exploratory) the same conditions as 512 KiB on these workloads: 59 of 72 capacity curves have their knee here | no loss against 512 KiB under static scheduling in the model | MODEL ONLY. No RTL run, outside the approved RTL scope; not a candidate until it has RTL evidence |

How the L1 is divided matters as much as its size: the result region bridges gaps of the external interface and the operand region is the cache
(section 5, point 4). A capacity recommendation without that division is incomplete.

**Bandwidth:**

| quantity | candidate | basis | evidence |
|---|---|---|---|
| external interface per PE | 128 bytes per cycle, steady | the revisit workloads are within 0.2 % to 0.7 % of their cycles at 256 bytes per cycle; at 64 bytes per cycle they are 42 % to 51 % slower under static scheduling, and that is where residency policy and capacity start to matter | MODEL (xc5); the 64 bytes per cycle points RTL-SIMULATED (xc4) |
| external interface, availability | any pattern whose longest gap the result region can absorb | an interface available half of every 4,096 cycles costs nothing against a steady one when the result region is a quarter of the L1, and 33 % to 44 % when it is fitted to two read-outs | RTL-SIMULATED (xc4) for the loss; MODEL for the remedy (section 5a) |
| DMA-IN / DMA-OUT, built | 256 / 256 (the reference); 256 / 128 for small-M workloads | under 0.4 % loss on the revisit workloads; 16 % on set K, which has large results (docs/57 section 7) | MODEL here; RTL-SIMULATED in the closure (docs/44) |
| width of the L1's write channels | NOT below the external interface's width | 256 / 64 costs 10 % to 22 % here because the same parameter limits the system side's refills | MODEL (xc5) |
| reorder store and receive FIFO | eight words or more | four words cost 9 % to 11 % | MODEL (xc5); the closure's RTL window-exhaustion runs are the region where the model is weakest (docs/58 limit L2) |
| outstanding requests | two | one costs 2 % more, with four-word stores only | MODEL (xc5) |
| refill-ahead depth (a scheduling parameter) | four blocks or unlimited | depth 1 and 2 cost 8 % to 63 % | RTL-SIMULATED (docs/58 section 6) and MODEL |

**What the candidates do not cover.** Workloads with large M and large results on a limited interface (set K was run at 512 KiB to 2 MiB in the model
only: docs/57 section 7, where capacity changed nothing at 256 bytes per cycle steady and up to 8 % at 64 bytes per cycle, on the gated interface or
with a request latency: a larger staging buffer on a run of finite length, the effect the closure measured in docs/44); more than one PE on an interface;
a real system side. The proxies are traffic patterns, not models of any network.
