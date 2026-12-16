**Finding (docs/86 addition 1).** The formal driver gives a check's `defines` to harness files only; a file under `rtl/` gets a define only through
`rtl_defines`. Stage f.2 declared its `guard_invariant_*` checks with the guard's define in `defines`. Their five records (classed INDUCTIVE, 0.1 s each) were
therefore run on a model WITHOUT the guard's formal block: **no assertion, no proof**. Consequences for what stage f.2 reported: (a) G1 to G5 of the guard at
read latency 3 and 4 were NOT established in stage f.2; obligation OB-10 named them as lemmas, so its status ESTABLISHED was not supported for the guard;
(b) the "regression" of the guard at latency 1 and 2 on the candidate's files was empty (the PE-1.4 closure records of the guard, made with another driver,
are not affected). The five stage-f.2 records are preserved unchanged and are marked here and in docs/89. In stage f.3 the five checks were run with the
corrected declaration: section 2, group `regression` and `rlat4`. No other recorded check of stages d to f.2 that is still defined has an empty model.
"At least one assertion" is a necessary condition only: it does not show that every intended assertion is in the model.
The audit of stage f.2's records was made BEFORE the declaration of `guard_invariant_*` was corrected (`results/pe1_5f3/vacuity_pe1_5f2.json`; it is not
regenerated, because the tool rebuilds a model from the check's present declaration and would no longer show the defect). The audits of stages d, d.1, e and
f rebuild what `formal/pe1_5d/checks.py` still defines of them; checks of removed mechanisms (the urgency hint) are not defined any more and are not rebuilt.
