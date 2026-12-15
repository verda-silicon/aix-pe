**Reading the tables.**

- **State.** The table at the working point (8 entries, 2 ports) is 525 flip-flops, about 66 per entry. The estimate of docs/61 was 42 per entry for the table plus 12 for
  the counts: the estimate left out what turned out to be needed to make the counts EXACT, the order of each port's outstanding requests (which entry each one
  names) with its occupancy. The whole acceptance logic of two ports goes from 159 flip-flops (the guards of the tag) to 289 with validated configuration and to 1,176
  with the table at 8 entries: about 1,000 flip-flops for ownership at this point, against the 6,233 control and metadata flip-flops of the two-port reference L1 of the
  closure (docs/46). State grows linearly with the entries and with the ports.
- **Logic.** About 14,100 NAND2 equivalents are added at 8 entries and 2 ports; the overlap check (two comparators per entry, on the control channel only) and the
  per-port entry multiplexers dominate. It doubles roughly from 8 to 16 entries.
- **The acceptance path: the structural cost of this mechanism.** From a request's fields to the channel's valid and the refusal, the depth goes from 53 NAND2 levels
  (mechanisms off) to 69 to 75 with the table (69 at 8 entries); from a request to the registers it sets, from 63 to about 100. Validated configuration alone adds
  nothing to it (51 and 61: the window comes from registers either way). The table size hardly matters to this path (the entry is selected by index: 70, 75, 69, 71
  levels at 2, 4, 8, 16 entries; the differences are mapping noise): what costs is that the permission check sits BEHIND the 33-bit end-address addition and in
  front of the guard's own checks, in series. docs/61 named this as the open structural question and listed a registered variant (the request checked one cycle
  before it can be accepted) for stage f; these numbers are the case for it. They are generic-mapping depths, not timing.
- **A second long path that was not anticipated:** from a request to the answer of a control operation, about 90 levels. It is clause CT-3: a SEAL must be refused BUSY
  when a write of its region is accepted in the same cycle, so the write's whole permission check feeds the SEAL's answer. A SEAL answered one cycle later, or a
  contract in which a SEAL beside an accepted write is refused on the registered request alone, would cut it. This is a contract-level trade-off and is listed for
  the owner (section 9).
- **The PE's controllers.** The engine variant B is the size of the original (8,737 against 8,738 flip-flops: the L1 request registers are gone, the slot is
  smaller; almost all of the engine is its response store) and 4 levels deeper (2 with the bypass). The guard variant B doubles (78 to 165 flip-flops, 3,089 to
  7,005 NAND2 equivalents, depth 87 to 109): one more table place, the token, flag, denial and seal bits per place, and the associative match of a denial by
  identifier. Its depth is the modulo arithmetic of its pointers, inherited from the original and not optimized here. The DMA-IN controller gains the tokens of its
  table (24 flip-flops).
