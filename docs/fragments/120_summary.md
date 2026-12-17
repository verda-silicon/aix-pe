**Outcome in one paragraph.** All three budgets were kept (457 of 512, 75 of 96, 45 of 64; three failed runs, all tool or check defects, recorded and
counted). **Study A (software, synthetic operands):** the five preregistered criteria for B are met: the software agrees with the imported reference
model and with a transcription of the cell; single jobs are bit-identical (0 of 48,000 elements differ); B is identical across K-block partitions (0 of
16,608); on the three realistic stand-ins B is correctly rounded on 99.2 to 100 % of the elements at every product length (maximum 0.5001 ulp) where A
is correctly rounded on 9 to 44 % (maximum 1,664 ulp); no window overflow. **B is not uniformly better:** where large terms cancel exactly and the result
lives 30 or more binades below them, both architectures lose most of the result, and when the large cancelling terms are confined to one K-block
(`quiet`) A keeps a usable result (median relative error 2e-5 to 4 %) where B's is 0.3 % (`quiet30`) or lost entirely (`quiet44`: B returns zero on
every element). **Study B (model-only):** a long product is a steady stream of 163 cycles per K-block resident against 191 with conversion per block,
at every K from 4096 to 32768 (42,300 against 49,598 cycles at K = 32768); **the bottleneck is the operand load from the L0 into the engine, not the
link**: doubling the link changes the product by 0.4 %. A pre-scan for the references adds 77 %. External latency 512 needs the 8 / 16 profile.
**Study C (model-only):** in FULL a long product delays every short product behind it by its whole length; SPLIT with a live product in each partition
is 12 to 16 % faster in total than FULL on all three mixtures; SPLIT with one live product in the PE isolates the shorts but costs 24 to 48 % in total.
**Limits:** no real workload trace; no RTL for anything new; the cycle model's weakest class (gated interface) and its unsimulated L0 arbitration apply.
