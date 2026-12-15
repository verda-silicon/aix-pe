Formal side (FD11): `dma_in_own_off_invariant` runs the closure's own check on the edited `rtl/dma/l0_dma_in.v` with `OWN = 0` (section 5, group dmain). Every other
file a default build elaborates is byte-identical to the tag except the top, whose additions are generate branches and wires that the default parameters remove. The
synthesis rows `dma_in_off` and `port_off` of section 7 are the default logic.
