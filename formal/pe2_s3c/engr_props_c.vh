// PE-2 Stage 3 targeted closure (owner's decision docs/230 section 5; preregistration docs/234): the reference-configuration properties (F-4) and the launch gate (F-3) of the
// refined engine, REFORMULATED for the candidate size. Included by ONE generated line before `endmodule` of a copy of pe2/stage3/rtl/mx_stream_r.v (tools/pe2_s3c.py).
// Assertions, assumptions on two constants declared HERE, and covers only: nothing in this file drives a signal of the engine. Every property is guarded by rst_n.
//   S3C_LIFE   group L:  the 28 lifecycle properties (formal/pe2_s3c/life_list.vh), ASSERTED
//   S3C_IX     group IX: the per-index properties Q-1 to Q-4 at ONE symbolic row index and ONE symbolic column index (constants chosen freely by the solver, the same in every
//              cycle: what holds for the symbolic index holds for each of the R rows and C columns). Group L is ASSUMED here; it is established first, without IX.
//   S3C_LG     group LG: the launch comparison Q-7 at the symbolic indices. Nothing is assumed beyond the environment: neither group L nor any property of the comparison.
//   S3C_CANARY one deliberately false assertion in the group's model
  reg s3c_live = 1'b0; always @(posedge clk) s3c_live <= rst_n;   // the previous cycle was outside reset: $past values are of a running engine
`ifndef S3C_LIFE
  (* anyconst *) reg [RW:0] s3c_ir;                                // the symbolic row index
  (* anyconst *) reg [CW:0] s3c_ic;                                // the symbolic column index
  always @(posedge clk) begin
    a_ixr: assume (s3c_ir < R);
    a_ixc: assume (s3c_ic < C);
  end
`endif
  genvar s3p;
  generate
    for (s3p = 0; s3p < 2; s3p = s3p + 1) begin : s3c_part
      wire [1:0]  st = cst[2*s3p +: 2];
      wire [RW:0] rows = (s3p == 1 || mode) ? H : R;
      wire        stg = pv[s3p] && pu[s3p];                         // a staged reference-using job
      wire        l0 = sv[{s3p[0], 1'b0}] && su[{s3p[0], 1'b0}] && !sq[{s3p[0], 1'b0}], l1 = sv[{s3p[0], 1'b1}] && su[{s3p[0], 1'b1}] && !sq[{s3p[0], 1'b1}];
      wire        cause = abort[s3p] || mode_flush || launch_bad[s3p] || end_ref[s3p] || (acc[s3p] && uref[s3p]) || (cf_ok && cf_part == s3p);
`ifdef S3C_LIFE
`define S3C_K assert
      always @(posedge clk) if (rst_n) begin
`include "formal/pe2_s3c/life_list.vh"
        if (s3p == 0) begin c_inuse0: cover (st == CF_INUSE && l0); end else begin c_inuse1: cover (st == CF_INUSE && l0); end                    // a reference-using job is live
        if (s3p == 0) begin c_launch0: cover (launch_ok[s3p] && pu[s3p]); end else begin c_launch1: cover (launch_ok[s3p] && pu[s3p]); end        // one is launched
        if (s3p == 0) begin c_fail0: cover (lc_fail[s3p]); end else begin c_fail1: cover (lc_fail[s3p]); end                                      // and one fails its launch check
      end
`undef S3C_K
`endif
`ifdef S3C_IX
`define S3C_K assume
      always @(posedge clk) if (rst_n) begin
`include "formal/pe2_s3c/life_list.vh"
      end
`undef S3C_K
      wire [7:0] vr = rra[s3p*R + s3c_ir]; wire mr = wra[s3p*R + s3c_ir];
      wire [7:0] vc = rrb[s3p*C + s3c_ic]; wire mc = wrb[s3p*C + s3c_ic];
      always @(posedge clk) if (rst_n) begin
        assert (!mr || (vr >= 8'd1 && vr <= 8'd254));                                                                                       // Q-1 row
        assert (st < CF_COMMITTED || mr == (s3c_ir < cm[s3p]));                                                                             // Q-2 row: COMMITTED means the written rows are exactly 0 .. m - 1
        assert (!mc || (vc >= 8'd1 && vc <= 8'd254));                                                                                       // Q-1 column
        assert (st < CF_COMMITTED || mc == (s3c_ic < cn[s3p]));                                                                             // Q-2 column
        if (s3c_live) begin
          assert (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || vr == $past(vr));                                                   // Q-3 row
          assert (vr == $past(vr) || $past(cf_ok && cf_op == 2'd1 && cf_part == s3p && !cf_axis && cf_idx == s3c_ir));                      // Q-4 row: a value changes only by an accepted write of that index
          assert (mr == $past(mr) || $past(cause));                                                                                         // Q-4 row
          assert (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || vc == $past(vc));                                                   // Q-3 column
          assert (vc == $past(vc) || $past(cf_ok && cf_op == 2'd1 && cf_part == s3p && cf_axis && cf_idx == s3c_ic));                       // Q-4 column
          assert (mc == $past(mc) || $past(cause));                                                                                         // Q-4 column
        end
`ifdef S3C_CANARY
        if (s3p == 0) begin p_canary: assert (!(mr && st == CF_COMMITTED)); end                                                             // deliberately false: a row reference can be written and committed
`endif
        if (s3p == 0) begin c_ixr0: cover (st == CF_INUSE && l0 && mr && s3c_ir + 1'b1 == cm[s3p]); end else begin c_ixr1: cover (st == CF_INUSE && l0 && mr && s3c_ir + 1'b1 == cm[s3p]); end      // the symbolic row is the last row of a live job's configuration
        if (s3p == 0) begin c_ixc0: cover (st == CF_INUSE && l0 && mc && s3c_ic + 1'b1 == cn[s3p]); end else begin c_ixc1: cover (st == CF_INUSE && l0 && mc && s3c_ic + 1'b1 == cn[s3p]); end
      end
`endif
`ifdef S3C_LG
      // Q-7, written independently of the design's own comparison, at the symbolic indices
      wire [7:0] lgr = rra[s3p*R + s3c_ir];
      wire [7:0] lga = ea_max[pac[s3p]*R + ((s3p == 0) ? s3c_ir : (H + s3c_ir))];
      wire [7:0] lgc = rrb[s3p*C + s3c_ic];
      wire [7:0] lgb = (s3p == 1 && !psh) ? eb_max1[pbc[s3p]*C + s3c_ic] : eb_max0[pbc[s3p]*C + s3c_ic];
      wire       lgrow = launch_ok[s3p] && pu[s3p] && s3c_ir < pm[s3p] && (s3p == 0 || s3c_ir < H);
      wire       lgcol = launch_ok[s3p] && pu[s3p] && s3c_ic < pn[s3p];
      always @(posedge clk) if (rst_n) begin
        assert (!lgrow || lgr >= lga);                                                                                                      // Q-7 row
        assert (!lgcol || lgc >= lgb);                                                                                                      // Q-7 column
`ifdef S3C_CANARY
        if (s3p == 0) begin p_canary: assert (!lgrow || lgr > lga); end                                                                     // deliberately false: a reference EQUAL to its block maximum passes the launch check
`endif
        if (s3p == 0) begin c_lgr0: cover (lgrow && s3c_ir + 1'b1 == pm[s3p]); end else begin c_lgr1: cover (lgrow && s3c_ir + 1'b1 == pm[s3p]); end      // a reference-using job is launched and the symbolic row is its last row
        if (s3p == 0) begin c_lgc0: cover (lgcol && s3c_ic + 1'b1 == pn[s3p]); end else begin c_lgc1: cover (lgcol && s3c_ic + 1'b1 == pn[s3p]); end
      end
`endif
    end
  endgenerate
