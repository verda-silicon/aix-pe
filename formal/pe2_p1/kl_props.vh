// PE-2 Stage 4.9 P1a (docs/317, docs/318): KL-0, included by a generated line before `endmodule` of a copy of pe2/stage4.7/dk/mx_stream_pk.v (the D-K' intermediate).
// Reads engine signals only. Under P1_KL0: the engine-local shape predicate shp_ok equals the NA-K predicate of formal/pe2_s4/fc_top_p.sv lines 40-41 (the text inside
// `!start[p] || (...)`, copied unchanged; checked by tests/unit/test_pe2_p1_plan.py), on the whole presented fields, in every combination in which partition p can be
// ready (p = 0: both values of mode_req, PART = 1; p = 1: mode_req = 1). Unguarded by rst_n: the equality is combinational and holds in every cycle.
`ifdef P1_KL0
  always @(posedge clk) begin
    assert (shp_ok[0] == (m0 >= 1 && m0 <= (mode_req ? R / 2 : R) && k0 >= 1 && k0 <= KMAX && n0 >= 1 && n0 <= C));            // [kl0_p0]
    assert (!mode_req || shp_ok[1] == (m1 >= 1 && m1 <= R / 2 && k1 >= 1 && k1 <= KMAX && n1 >= 1 && n1 <= C));               // [kl0_p1]
  end
`endif
