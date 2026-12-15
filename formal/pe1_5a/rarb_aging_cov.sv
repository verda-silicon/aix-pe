// PE-1.5a, FA12 (acceptance criterion AC-50; target of AC-25 of the PE-1.4 plan): an ARBITRATION DECISION CAUSED BY AGING is reachable in the very model
// in which the waiting bound of policy R3 is proved. FORMAL ONLY.
// The arbiter rtl/memory/l0_rarb.v (unchanged) is instantiated with its own formal block (FORMAL_RARB: its assumptions, its safety assertions and the bound
// FBND on waiting), as in the checks arb_wait_4_R3_bound_4 and arb_wait_4_R3_bound_16 of formal/pe1_4.py. This wrapper adds nothing but an observer of
// the ports and the cover statements; the proof obligations of the module are checked again in this model, so the covers show that they are not vacuous.
//   an aging decision: the channel that gets the bank has a WORSE level (a higher number) than another channel that asks in the same cycle. Under R3 the
//   lowest level goes first unless a channel has asked for BND cycles; a grant against the level order is therefore a grant caused by an age.
module rarb_aging_cov #(parameter NC = 4, parameter BND = 4, parameter AGW = 4, parameter FBND = 7, parameter TIGHT = 0) (input wire clk);
  (* anyseq *) reg rst_n; (* anyseq *) reg [NC-1:0] req; (* anyseq *) reg [NC*2-1:0] pri; (* anyseq *) reg fire;
  wire [NC-1:0] sel;
  l0_rarb #(.NC(NC), .POL(3), .BND(BND), .AGW(AGW), .FBND(FBND), .FMASK((1 << NC) - 1), .FFREE(0)) dut (.clk(clk), .rst_n(rst_n), .req(req), .pri(pri), .fire(fire), .sel(sel));
  // the observer: how long each channel has asked without a grant (ports only)
  reg [7:0] age [0:NC-1]; integer i, a, b;
  initial for (i = 0; i < NC; i = i + 1) age[i] = 8'd0;
  always @(posedge clk) for (i = 0; i < NC; i = i + 1) age[i] <= (!rst_n || !req[i] || (fire && sel[i])) ? 8'd0 : (age[i] == 8'hFF) ? 8'hFF : age[i] + 8'd1;
  reg aged, aged_old;
  always @* begin
    aged = 1'b0; aged_old = 1'b0;
    for (a = 0; a < NC; a = a + 1) for (b = 0; b < NC; b = b + 1)
      if (a != b && req[a] && req[b] && sel[b] && fire && pri[a*2 +: 2] < pri[b*2 +: 2]) begin aged = 1'b1; if (age[b] >= BND) aged_old = 1'b1; end
  end
  // TIGHT = 1 (a separate, informative run): how close to the proved bound FBND = BND + NC - 1 a wait can come
  genvar gt;
  generate if (TIGHT != 0) begin : g_t
    for (gt = 0; gt < NC; gt = gt + 1) begin : g_j
      reg hit; integer q;
      always @* begin hit = 1'b0; for (q = 0; q < NC; q = q + 1) if (age[q] == BND + gt && sel[q] && fire) hit = 1'b1; end
      always @* if (rst_n) cover (hit);      // a channel granted after exactly BND + gt cycles
    end
  end endgenerate
  always @* if (rst_n) begin
    cover (aged);                 // a grant against the level order
    cover (aged_old);             // ... to a channel that has asked for at least BND cycles
    assert (!aged || aged_old);   // a grant against the level order happens ONLY to a channel that has reached the age bound
  end
endmodule
