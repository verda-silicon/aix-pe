**Reading of the sensitivity results.**

- **The knee of capacity against performance is at the smallest capacity that can be planned for static scheduling and for skewed (grouped) reuse, and
  at the size of the distinct weight set for cyclic (layered) reuse.** Of the curves above, the ones with any slope are the layered workloads at
  64 bytes per cycle under a reuse-aware policy; every `static` curve is flat down to the model-only 256 KiB. A knee at 256 KiB is a MODEL-ONLY statement.
- **Stores of four words cost 9 % to 11 %; eight words cost 0.2 %; one outstanding request instead of two or four costs 2 % more, and only with
  four-word stores.** The reorder store and the receive FIFO matter below eight words; the outstanding-request limit hardly matters for these workloads.
- **Built link widths.** 256 / 128 and 128 / 128 bytes per cycle cost under 0.4 % on these workloads (small M: small operands per tile, small
  results). 256 / 64 costs 10 % to 22 %, and NOT through the read-out: the built width of the L1's write channels is one parameter for every port
  (`DONO`), so a DMA-OUT link of one word per cycle also limits the system side's refills to one word per cycle. The width of the L1's write channel
  and the width of the PE's read-out link are different questions that one parameter answers today; separating them is a proposal for stage f.
- **Bank organisation at 512 KiB**: single-port banks cost 0.3 % and four banks of twice the depth cost nothing on these workloads; the bank-wait
  counts are in the row above.
- **Model uncertainty.** The differences this section and sections 4 to 6 rest on are 10 % to 49 %, far above the model's error on these plans (section 6), and their
  direction is confirmed by the RTL wherever the RTL ran. Differences of a fraction of a percent (the 128 bytes per cycle rows, the eight-word stores)
  are inside the model's uncertainty and decide nothing.
