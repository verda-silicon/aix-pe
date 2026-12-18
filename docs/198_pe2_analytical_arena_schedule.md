# 198. PE-2: analytical preparation schedule of the reusable-arena baseline (existing evidence only)

> Status: **ANALYSIS FOR THE JOINT REVIEW; DOCUMENTATION ONLY** (owner, docs/194 item 5). **No simulation, model run or DSE was made; nothing was executed.** Every relation is algebra on committed parameters and on symbols for quantities this repository has never measured; every number is either a committed parameter, arithmetic on such parameters shown in place, or a figure quoted from an existing document with its evidence class. The baseline analysed is the owner's primary contract-design baseline: FULL mode, one long product, two K-blocks per arena, a ring of four arenas. **It is not a production parameter decision, and nothing here shows that the baseline meets any throughput.** The derived accounting of docs/191 section 3.4 is preserved unchanged: 5 to 6 authorization entries; 4,354 of 8,192 words; assumptions and exclusions as listed in docs/196 section 6.

## 1. Quantities

| symbol | meaning | value and class |
|---|---|---|
| w | L1 words of one K-block's operands (A slice + B slice) at 64 x 64, k = 128 | 512 (DERIVED, docs/167) |
| B_x | system-side endpoint into the L1 | 4 words per cycle (RTL-CONFIG; a port width, not a guaranteed delivery rate: docs/101 section 10.4) |
| B_d | L1-to-L0 DMA-IN | 4 words per cycle (RTL-CONFIG, peak) |
| B_f | feeder: one load port | 128 beats per block: 64 A + 64 B (docs/128 section 6) |
| T_a | array interval of a non-final block | k = 128 cycles (docs/114 D4; lower bound) |
| T | achieved cycles per block in steady state | unknown for this organisation. Existing figures: lower bound 128; 163 for a resident long product in the cycle model, of which about 35 are sequencing gaps that were never decomposed (MODEL-ONLY, docs/120, docs/128 section 6) |
| n | blocks per arena | 2 in the baseline |
| r | arenas in the ring | 4 in the baseline |
| P | arena period in steady state | n T |
| L_x | external request latency (request accepted to first data) | not a PE parameter; the model studies used 32, 128, 512 cycles (docs/107, docs/120) |
| c_a, c_s, c_r, c_q | time for an ACQUIRE, a SEAL, a RELEASE and a QUERY to be issued, served and answered through the system-side endpoint and the L1's single control arbiter | **never measured or modelled** (docs/64 section 1: the arena study does not model control-operation cycles). Symbols only |
| tau_a | authorization tail: from a block's last operand read to its command's completion | at least the block's run (about T_a) plus the completion path; not measured |
| tau_d | the manager's decision latency from the last completion to RELEASE | the system's; unknown |
| T_ret | retirement latency: RELEASE accepted to FREE observed | conditional (docs/60 DP-3); unbounded under DP-5; observed only by QUERY |

## 2. Six different things

| term | definition here | for the baseline |
|---|---|---|
| **preparation latency** | time from the start of an arena's preparation to its FIRST block being loaded: c_a + L_x + refill of the whole arena + c_s + DMA-IN of the first block (+ the load where it does not overlap the DMA-IN) | at least n w / B_x + w / B_d = 256 + 128 = **384 cycles** plus c_a + L_x + c_s. A property of ONE arena |
| **initiation interval** | how often a new preparation must START to sustain the rate | one arena per P = n T: **256 cycles at the lower bound** (326 at the model's T) |
| **sustainable bandwidth** | the long-run blocks per cycle each stage can carry | refill B_x / w, DMA-IN B_d / w, feeder, array: each **one block per 128 cycles** at best. Section 3 |
| **management overhead** | cycles and channel occupancy that are per arena generation, not per word: ACQUIRE, SEAL, RELEASE, QUERY; a request's latency where it is not overlapped; the gap between consecutive refills | c_a + c_s + c_r + c_q per arena, **(c_a + c_s + c_r + c_q) / n per block**; unknown in cycles |
| **retirement latency** | T_ret: how long a released arena's entry and range stay unusable | not a rate: it consumes ring SLOTS (section 5) |
| **backpressure** | what happens when one side is ahead | section 6. Safe in both directions; it is a rate loss, not a hazard |

Latency and bandwidth are independent: a long preparation latency is harmless if preparations overlap at the initiation interval (a pipeline); an insufficient bandwidth cannot be repaired by starting earlier.

## 3. Sustainable bandwidth: every stage is at the same limit

| stage | capacity | per block | note |
|---|---|---|---|
| refill into the L1 (system-side endpoint) | B_x = 4 words per cycle | 512 / 4 = 128 cycles | one data stream; consecutive arenas refill one after another |
| DMA-IN, L1 to L0 | B_d = 4 words per cycle | 128 cycles | cannot start on an arena before its seal |
| feeder load | one port | 128 beats | may overlap the DMA-IN (not assumed) |
| array | - | k = 128 cycles | non-final block |

**The four stages have the same best-case capacity, one block per 128 cycles, and none has slack** (the load path's "no slack against the array even at its lower bound", docs/128 section 6, extended here to the refill by the same arithmetic). Consequences:

1. The best sustainable rate of the stream is one block per 128 cycles whatever n and r are. Arena size and ring depth do not appear in any stage's capacity.
2. Every cycle a stage loses per block (a gap between refills, a latency not overlapped, a SEAL that waits, a control operation that must be answered before data can move) lowers the sustained rate by exactly that much, because no other stage can absorb it. The model's 163 against 128 is the only existing indication of the size of such losses, for a different organisation (a resident product, no arenas), and its 35 cycles were not attributed.
3. If the external side delivers less than B_x on average (the architecture's own effective-delivery sensitivities are 32, 64 and 128 B per cycle against this port's 256: docs/101 section 10.4), the stream is bounded by that delivery rate. Nothing in the PE changes that.

## 4. Why two blocks per arena, and when it helps

**One arena per block, prepared one at a time** (the preparation of block i + 1 starts when block i starts to run): the preparation latency is at least 256 cycles (refill 128, then DMA-IN 128) and the initiation interval available is one block. The preparation does not fit its interval, so the rate is one block per 256 cycles or worse: an INITIATION problem, not a bandwidth problem, since both stages could carry twice that if two preparations overlapped.

**Two blocks per arena, prepared one ARENA ahead:** the refill of arena X + 1 (256 cycles) overlaps the consumption of arena X (two blocks, at least 256 cycles); the DMA-IN of X + 1's blocks then overlaps the refill of X + 2. Two preparations are in flight, in different stages, with a lookahead of one unit. At the lower bound the refill of X + 1 ends exactly when X is exhausted: matched, with zero slack.

| a two-block arena IMPROVES throughput or amortizes overhead when | why |
|---|---|
| (i) preparation can be initiated only one unit ahead, and the unit is the arena | the lookahead, counted in blocks, doubles. This is the case for a manager that acquires the next arena when the current one starts to be consumed, and it is why n = 1 with one-ahead preparation halves the rate |
| (ii) the per-arena management overhead is not negligible against a block | (c_a + c_s + c_r + c_q) / n per block: halved. Also half the control operations per unit time on the endpoint's control queue (4 entries in the stand-in) and on the L1's one-operation-per-cycle control arbiter |
| (iii) a per-request external latency L_x is paid once per request and requests are per arena | L_x / n per block where it is not overlapped |
| (iv) generation consumption matters | each entry sees 256 / (n r) generations per K = 32,768 product: 32 instead of 64 at r = 4. Still above the detector's 16: this reduces how often wraparound occurs, it does not remove it |

| a two-block arena does NOT help, or costs | why |
|---|---|
| any stage's bandwidth | words per cycle are unchanged (section 3). If the mean preparation rate is below the consumption rate, n does nothing |
| n = 1 with preparation initiated TWO blocks ahead | reaches the same rate as n = 2 one arena ahead. The two differ in entries (a ring of at least 4 against 3) and in overhead per block, not in bandwidth |
| start-up | the first block waits for the whole arena: 128 more cycles of refill per additional block |
| holding time and bytes | an arena stays authorized until its LAST block's command retires: the first block's slices are held about one block interval longer than needed; a RELEASED-NOT-FREE arena pins 512 n words |
| a late fault | redelivery granularity is the arena |
| readiness | no block of an arena can be issued before the whole arena is sealed (docs/197 SH-7) |

## 5. What the ring depth does and does not do

In steady state, with arena j consumed during [j P, (j + 1) P) and refilled during the period before:

| event for arena j | time |
|---|---|
| its last block's command completes | (j + 1) P + tau_a |
| RELEASE accepted | + tau_d + c_r |
| observed FREE | + T_ret |
| its entry is needed again, for arena j + r, whose ACQUIRE must be answered before that arena's refill starts | (j + r - 1) P - L_x - c_a |

**Condition for the stream not to wait for an entry:**

> tau_a + tau_d + c_r + T_ret + L_x + c_a <= (r - 2) P

| r | budget (r - 2) P at the lower bound (P = 256) | at the model's T (P = 326) |
|---|---|---|
| 3 | 256 cycles | 326 |
| **4 (baseline)** | **512 cycles** | **652** |
| 5 | 768 | 978 |
| 6 | 1,024 | 1,304 |

The left side is not known: tau_a is at least about 128; L_x in the model studies was 32, 128 or 512; the control and retirement terms have never been measured. Illustration only, with those L_x values and every unmeasured term set to zero: at L_x = 128 the baseline's budget of 512 leaves 256 cycles for all the unmeasured terms together; at L_x = 512 the baseline's budget is exhausted by tau_a and L_x alone, and r = 5 or 6 would be needed (6 or 7 entries with the destination; words 512 n r + 258 = 5,378 or 6,402, inside 8,192). For comparison, the existing ANALYTICAL latency-hiding figures (docs/107 section 4: 54,728 B resident ahead at latency 128, 120,607 B at 512, stream class, compute-bound) correspond to about 1.7 and 3.7 blocks ahead, that is about one and two arenas of two blocks. These are not folded into the baseline's accounting, which excludes external latency.

**What a deeper ring buys: LEAD TIME and tolerance.** More arenas let the next ACQUIRE be issued earlier relative to the retirement of the oldest, so a longer L_x, a slower retirement or a slower manager is hidden. Each added arena adds one arena period P to the budget, costs one entry of the eight and 512 n words.

**What a deeper ring does NOT buy: RATE.** Let mu_p be the sustained preparation rate (blocks per cycle, bounded by section 3 and by the external delivery rate) and mu_c the rate at which the engine can consume. The stream runs at min(mu_p, mu_c). If mu_p < mu_c, the number of prepared blocks waiting falls at mu_c - mu_p and any ring empties after

> (prepared blocks at the start) / (mu_c - mu_p) cycles,

after which the engine waits for every arena. A ring of r arenas holds at most (r - 2) n prepared blocks ahead of the one being consumed, so its depth sets how long a TRANSIENT is absorbed, never the steady rate. **A sustained preparation-rate deficit is not resolved by a deeper ring;** it needs bandwidth (a stage that carries more words per cycle, which no clause proposes) or a lower consumption rate (which backpressure provides by itself).

## 6. Backpressure, in both directions

| situation | what happens | why it is safe | cost |
|---|---|---|---|
| preparation is behind consumption | no command for the next block can be issued (its arena is not sealed: docs/197 SH-7); the product waits between blocks | the product stays live, accumulators and references hold, the result does not depend on waits (docs/183 PA-P3, PA-P7) | the partition is held for the wait (RES-9); the rate is mu_p |
| consumption is behind preparation (an output stall in the final block; a slow engine) | arenas stay authorized longer; the manager finds no FREE entry and issues no ACQUIRE | data can only flow into an ACQUIRED range ("authorization before external effect", the endpoint's rule): nothing can overflow; an in-flight refill completes into its own range | the refill stream idles; credits are held by in-flight refills only |
| retirement is slow | the released arena stays RELEASED-NOT-FREE; the ring has one slot less | the range is protected until FREE (docs/60 AQ-5) | lead time is lost (section 5); if the budget is exceeded the stream waits per arena |
| a control operation is slow or refused BUSY (a SEAL while a write is outstanding) | the arena's readiness is delayed | refusals have no side effect (docs/60 RF-1) | preparation latency grows; with zero slack (section 3) the sustained rate falls by the per-block share |

Under the selected authority direction one term has a structural bound: the manager releases an arena only after the PE has reported the retirement of every command naming it (docs/196 PA-U3 r1 (d)), so at RELEASE the PE has no request outstanding on it; if no other port reads it, the L1's condition for FREE holds at once and T_ret reduces to the QUERY round trip c_q. That is a consequence of the clauses by reading, not a measured figure, and it fails if another reader port is slow (DP-5).

## 7. Summary for the baseline (n = 2, r = 4)

| property | statement | status |
|---|---|---|
| entries, words | 5 to 6 of 8; 4,354 of 8,192 | DERIVED; assumptions and exclusions of docs/196 section 6 |
| best sustainable rate | one block per 128 cycles, zero slack on four stages | DERIVED lower bound on cycles per block; not a prediction |
| lookahead | one arena, which equals two blocks: enough to overlap refill and consumption at the bound | DERIVED |
| lead-time budget for retirement, latency and management | 512 cycles at the bound | DERIVED relation; the terms it must cover are unmeasured |
| sensitivity to a rate deficit | not helped by ring depth | by the argument of section 5 |
| what is unknown | c_a, c_s, c_r, c_q; tau_a, tau_d; T_ret with other readers; the external delivery rate; the achieved T | no existing evidence; obtaining it needs an authorized model or RTL study, which is not requested here |
