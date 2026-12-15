## 5. Checks, exceptions and limits of this study

- **Legality.** No plan of this study breaks a safety rule. 1,125 arena plans break a waste rule only. Most are stream-arena plans on revisit workloads,
  which are reuse-unaware like the static baseline (rule C6, as in docs/59). The CACHE-arena plans are reuse-aware and are meant as candidates, so
  their exceptions are stated explicitly, as docs/63 section 3 asks: the "waste-rule exceptions" column of section 3 (55, 25 and 3 plans-worth of
  re-fetches at 512 KiB with 4, 8 and 16 entries; none at the larger capacities). Their cause is one thing: a content is fetched again although it is
  still physically in the L1, in an arena that has been released. Under ownership a released arena is not accessible, so the checker's physical rule
  counts as waste what the contract makes unavoidable. No block was fetched ahead and evicted unread.
- **Not modelled.** The cycles of the control operations (1.5 to 5.9 per tile in section 2; they are off the data path); retirement; resets.
- **Validity.** Differences of a fraction of a percent decide nothing (docs/58 section 5). On the gated interface the statements below rest on means
  over 18 or 22 workloads and on differences of 20 % and more; single-workload numbers there are not evidence. No arena plan has run on RTL.
- **My expectation for the first added list was wrong.** I expected the gated-interface loss of the cache arenas to come from their small result
  arenas. With sixteen read-outs per result arena the loss is unchanged (section 4). The cause is in the weight-cache arenas themselves: a new
  generation can be refilled only after every reader of the generation it replaces is done, and that generation was in use most recently, so the
  refill cannot run far ahead of the matrix and cannot bridge a long gap of the interface. The stream arenas, which are reused in turn, do not have
  this problem when there are enough of them.

## 6. Answer to the owner's question, and proposals

**Can 2, 4, 8 or 16 entries support practical schedules without unacceptable loss?** Against the 2 % engineering target (a target, not a threshold),
at 512 KiB unless said otherwise; "staging" is static scheduling, the performance reference, under arena ownership; "caching" is reuse-aware residency:

| entries | staging, steady interfaces | staging, gated interface | caching, steady interfaces | caching, gated interface |
|---|---|---|---|---|
| 2 | NO: +3 % at 256 bytes per cycle (set K +19 %), +22 % at 64 | NO: +56 % | not possible (a cache needs more than one arena beside results) | - |
| 4 | yes: +0.1 % mean; worst workload +2.5 % (`kx64_result_heavy`) | NO: +23 % mean, +33 % worst | NO: +8 % (256) and +32 % (64) against the best block-level policy | NO: +64 % |
| 8 | yes: within 0.3 % | yes IF the arena sizes are chosen per workload: +0.6 % mean, +2.7 % worst. With one configuration for all workloads: +7.5 % mean, +24 % worst | marginal: +1.6 % at 256; +12 % at 64 | NO: +38 % |
| 16 | yes: within 0.3 % | yes: within 0.3 % per workload; +5.5 % mean with one configuration | yes at 512 KiB: +0.4 % (256) and +1.2 % (64), worst +2.9 %. **Not at larger capacities: +7 % at 1 MiB and +16 % at 2 MiB at 64 bytes per cycle**, because with a fixed table a larger L1 means larger arenas | NO: +29 % to +34 % |

So:

1. **Arena-level ownership with 8 entries preserves the performance reference** (static scheduling with unlimited refill-ahead and eager drain) on all
   three interfaces within the target, provided software sizes the arenas for the workload and the interface; 4 entries are enough on steady
   interfaces. On the steady interfaces the revisit workloads lose at most 0.2 % from 4 entries on; set K, which has the largest blocks, is the
   family that needs the entries (section 2, by family).
2. **Arena-level ownership materially limits reuse-aware residency.** Whole-arena sealing delays every block until its arena is full, and
   whole-arena release ties the refill of a new generation to the readers of an old one. At 512 KiB sixteen entries keep the loss near the target on
   steady interfaces; at 1 MiB and 2 MiB, and on the gated interface at every capacity, they do not. The gains of reuse-aware residency that stage c
   measured on RTL at block level (8 % to 19 % fewer cycles at 64 bytes per cycle) are therefore NOT available under arena ownership with these
   table sizes beyond 512 KiB, and partly not at 512 KiB with fewer than sixteen entries.
3. **The more entries a table has, the smaller the arenas and the loss; the gated interface needs entries for both sides** (the factor rows of
   section 2: a single operand arena or a single result arena costs 3 % to 63 % depending on the interface; with four of each the loss is under 1 % on
   the steady interfaces; the gated interface wants eight of each).

**Simpler alternatives where arenas limit reuse, with what each costs** (docs/63 section 7; none is adopted, none is in the contract):

| alternative | what it recovers (MODEL, section 4) | hardware cost (ESTIMATE) | what it needs |
|---|---|---|---|
| a sealed-up-to mark per arena: a block is readable as soon as it is in; acquisition, eviction and release stay per arena | at 16 entries and 64 bytes per cycle the loss falls from +1.2 % to +0.2 % at 512 KiB, from +7 % to +3 % at 1 MiB, from +16 % to +12 % at 2 MiB; at 8 entries from +12 % to +6 % at 512 KiB. It removes the sealing delay and leaves the eviction coupling | one word address per entry (16 bits at 2 MiB) and one comparator on the read check | a change of the contract: a region that is partly readable while it is still written, which revision 2 excludes (AQ-2, "partial release is not part of this contract"). The owner's approval |
| more entries (32, 64) | not run. By section 3's trend (two blocks per arena keep the loss near 1 %) 1 MiB would want about 32 entries and 2 MiB about 64 | about 54 flip-flops per entry and two comparators per entry on the control path (docs/61): about 3,500 flip-flops and 128 comparators at 64 entries | separate approval (docs/63 Q6) |
| no reuse-aware residency under ownership: static scheduling in arenas | the reference performance (point 1) | none beyond the 8-entry table | accepting that the L1 is a staging store while ownership is on; the block-level cache policies stay available with the mechanism off |
| a sub-region scoreboard or a hardware scheduler | - | - | not proposed (docs/63 section 7) |

**Proposed for the contract-delta review (nothing is selected by this document):**

- the working implementation configuration of stage d: a table of 8 entries, with 2, 4 and 16 as the sweep the manifest already has; arenas used
  for staging; generation width 4 as a starting value;
- reuse-aware residency under ownership treated as OPEN: either the sealed-up-to mark is taken into the contract (a question for the owner), or a
  larger table is approved separately, or it is left out of stage d;
- the arena candidates for the RTL confirmation of stage f (XF11): 8 entries as 4 operand + 4 result arenas and as 6 + 2, one tile per operand
  arena, one and four read-outs per result arena; 16 entries as 8 + 8; on set K and RV-held, at 256 and 64 bytes per cycle and on the gated interface.
