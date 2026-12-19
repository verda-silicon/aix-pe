// PE-2 Stage 4.4 (docs/290 section 2; M-7 at 16 x 16): observer of formal/pe2_s44/m7_top.sv, inserted by tools/pe2_s44_m7.py into the flattened model. It drives nothing but
// the three symbolic buffer addresses it reads. Every flip-flop bit of the two engine copies is classified by the runner into ONE component:
//   ca / cb  ctl  the control registers (every register bit that is not one of the others)
//   ma / mb  mem  the small memories, flattened: ea_max, eb_max0, eb_max1, sea, seb, rra, rrb (every entry)
//   ra / rb  arr  the array: row-chain stages g_row[*].g_stage, column feeders g_bfeed[*].g_stage, cell control g_row[*].g_col[*].u_cell
// The deep operand buffers bufA, bufB0, bufB1 stay memories; each is read at ONE symbolic, constant entry (xa, x0, x1, free at the start and held). Their write address,
// enable and data come only from the write ports (shared by the two copies) and their own entry, so the transition of an entry is determined by that entry and the
// ports (docs/287 section 1.3): the entry-local relation is sound for the buffer component, and with the entry arbitrary it covers every entry.
// oa / ob: the outputs that are functions of the state (the refusal diagnostics are excluded by m7_top.sv).
// Every check assumes ctl, mem and arr equal in cycle 0 (the buffer check also the selected entries) and asserts ONE component (defines S44_M7_CTL, _MEM, _ARR, _BUF) in
// cycle 1, or the outputs in cycle 0 (S44_M7_OUT: with the state equal in every cycle by the component checks, outputs equal in cycle 0 from an arbitrary equal state is
// the output part of the relation). Verification harness: no functional RTL.
module m7_obs #(parameter NCT = 1, parameter NM = 1, parameter NR = 1, parameter NO = 1, parameter DA = 1, parameter DB = 1) (
  input wire clk, input wire [NCT-1:0] ca, input wire [NCT-1:0] cb, input wire [NM-1:0] ma, input wire [NM-1:0] mb, input wire [NR-1:0] ra, input wire [NR-1:0] rb,
  input wire [NO-1:0] oa, input wire [NO-1:0] ob,
  output wire [31:0] a_ba, output wire [31:0] a_b0, output wire [31:0] a_b1,
  input wire [18:0] ba_a, input wire [18:0] ba_b, input wire [18:0] b0_a, input wire [18:0] b0_b, input wire [18:0] b1_a, input wire [18:0] b1_b);
  (* anyconst *) reg [31:0] xa; (* anyconst *) reg [31:0] x0; (* anyconst *) reg [31:0] x1;
  assign a_ba = xa; assign a_b0 = x0; assign a_b1 = x1;
  reg init = 1'b1; always @(posedge clk) init <= 1'b0;
  always @(posedge clk) begin
    a_xa: assume (xa < DA); a_x0: assume (x0 < DB); a_x1: assume (x1 < DB);
    if (init) a_seq: assume (ca == cb && ma == mb && ra == rb);    // cycle 0: the SAME arbitrary state (satisfying the lifecycle list, assumed in each copy)
`ifdef S44_M7_BUF
    if (init) a_beq: assume (ba_a == ba_b && b0_a == b0_b && b1_a == b1_b);
    if (!init) m7_buf: assert (ba_a == ba_b && b0_a == b0_b && b1_a == b1_b);
`endif
`ifdef S44_M7_CTL
    if (!init) m7_ctl: assert (ca == cb);
`endif
`ifdef S44_M7_MEM
    if (!init) m7_mem: assert (ma == mb);
`endif
`ifdef S44_M7_ARR
    if (!init) m7_arr: assert (ra == rb);
`endif
`ifdef S44_M7_OUT
    if (init) m7_out: assert (oa == ob);
`endif
  end
endmodule
