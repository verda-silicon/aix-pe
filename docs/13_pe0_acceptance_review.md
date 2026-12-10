# 13. PE-0 acceptance review

The acceptance criteria of the PE-0 brief, each with the evidence that exists in this repository. The table is generated from the
result files (`make docs`); a criterion whose evidence file is missing or negative shows as not met.

<!-- GEN:acceptance_table -->
<!-- /GEN -->

If any row above says "NOT met", PE-0 is incomplete.

Not part of the criteria but worth the reviewer's attention:

- `rtl/matrix_subsystem_top.sv` is the one new piece of RTL: wiring that existed only inside the bench. Its evidence is the
  identity of every output with the bench's own wiring over the suites (docs/10), not an independent review.
- The suite `pe_point` is new stimulus (the candidate point of `config/pe.yaml`), not a reproduction; it has no aix-arch record.
- What does not exist is in docs/11; the proposed order of work is in docs/12. PE-1 has not been started.
