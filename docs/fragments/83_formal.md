**How the classes are to be read.** INDUCTIVE: for unbounded time, in the reduced configuration named. BOUNDED: to the stated depth only. "COVERED n of m" on
the progress checks: their assertions are INDUCTIVE (the rows show bmc PASS and induction PASS); the cover count is a measurement, because covers of the
agent's other formal blocks need an abort, which the service assumptions exclude; the bound's own four covers (an oldest operation reaching the age the bound
allows) are all reached. NOT ESTABLISHED: the two attempts of the read composition (`s2c_*`, `align_reads_attempt`); they hold to their bound and are not
inductive. No check timed out. The five timed-out checks of stages d and e were not run.

**First runs kept.** The first recorded runs of groups `safety` and `rlat4` left two checks each NOT ESTABLISHED at latency 2 and 4 because the read
channel's formal block did not yet say that the memory's stages empty during a flush. The block was completed (assertions only) and the groups were run
again; the first records are `safety_first_run_incomplete_flush_invariant.json` and `rlat4_first_run_incomplete_flush_invariant.json`.

**The composition of "no unauthorized write" and what is missing for reads** are written out, lemma by lemma with the hash of every file each lemma read, in
docs/82 (OB-2, OB-3). **The progress bound and its assumptions:** docs/82 OB-8.
