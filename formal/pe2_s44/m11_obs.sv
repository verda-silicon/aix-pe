// PE-2 Stage 4.4 (docs/291): observer of formal/pe2_s44/m11_top.sv, inserted by tools/pe2_s44_m11.py into the flattened two-copy model.
// R_P = ctl & mem & buf & arr: every register bit of the observed partition P, classified by the runner (tools/pe2_s44_m11.py: classify by register name):
//   ctl  P's control registers (staging, head, slots, countdowns, drain pointer, product and configuration state, accounts, protection, tags, interface registers)
//   mem  P's entries of ea_max, eb_max0, eb_max1, sea, seb, rra, rrb
//   buf  P's entries of bufA, bufB0, bufB1
//   arr  P's row-chain stages, B-feed stages and cell-control registers (the data of the cells is free under the control abstraction)
// oa / ob: P's outputs (ready, busy, acknowledgment, refusals, P's configuration outcome, out_valid[P], P's row / last / tag while offered, product and configuration
// state, a_use, accepted K, B1 use); ea / eb with va / vb: the converter scale (ebase) of every column, compared while P is offered (va = out_valid[P]); ia / ib: P's cell-input bundles (row inputs of P's rows, the B input of
// P's entry row, P's enable). ga / gb: the cut converter grant of the two copies (E2's wire g): the EXTERNALLY CONTROLLED grant schedule.
// Exactly one of the defines selects what is asserted: S44_M11_CTL, _MEM, _BUF, _ARR (cycle 1), _OUT (outputs and cell inputs, cycles 0 and 1); S42_CANARY asserts ctl and mem.
// It drives nothing. Verification harness: no functional RTL.
module m11_obs #(parameter NC_ = 1, parameter NM = 1, parameter NB = 1, parameter NA = 1, parameter NO = 1, parameter NI = 1, parameter NE = 1) (input wire clk,
  input wire [NC_-1:0] ca_, input wire [NC_-1:0] cb_, input wire [NM-1:0] ma, input wire [NM-1:0] mb, input wire [NB-1:0] ba, input wire [NB-1:0] bb,
  input wire [NA-1:0] aa, input wire [NA-1:0] ab, input wire [NO-1:0] oa, input wire [NO-1:0] ob, input wire [NI-1:0] ia, input wire [NI-1:0] ib, input wire [NE-1:0] ea, input wire [NE-1:0] eb, input wire va, input wire vb, input wire ga, input wire gb);
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    if (init) a_peq: assume (ca_ == cb_ && ma == mb && ba == bb && aa == ab);       // cycle 0: R_P (the FULL relation, in every model); anything else free
    a_gsched: assume (ga == gb);                                                   // the same externally controlled grant schedule (the cut arbitration decision)
`ifdef S42_CANARY
    if (!init) u_ctl: assert (ca_ == cb_);
    if (!init) u_mem: assert (ma == mb);
`elsif S44_M11_CTL
    if (!init) u_ctl: assert (ca_ == cb_);                                         // cycle 1: P's control registers equal
`elsif S44_M11_MEM
    if (!init) u_mem: assert (ma == mb);
`elsif S44_M11_BUF
    if (!init) u_buf: assert (ba == bb);
`elsif S44_M11_ARR
    if (!init) u_arr: assert (aa == ab);
`elsif S44_M11_OUT
    u_out: assert (oa == ob && ia == ib && (va ? ea : {NE{1'b0}}) == (vb ? eb : {NE{1'b0}}));                                        // cycles 0 and 1: P's outputs (incl. out_valid[P], ebase of P's served row) and cell inputs
`endif
  end
endmodule
