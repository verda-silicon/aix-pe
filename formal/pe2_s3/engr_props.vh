// PE-2 Stage 3 (docs/227 section 5): properties Q-1 to Q-9 of the refined engine, included by ONE generated line before `endmodule` of a copy of rtl/matrix/mx_stream_r.v
// (tools/pe2_s3_formal.py; both hashes in every manifest). Assertions and covers only: nothing here drives a signal of the engine. Every property is guarded by rst_n.
//   S3_F4  reference configuration (Q-1 to Q-6)     S3_F3  launch gate (Q-7)     S3_F5  no row for a stopped job (Q-8, Q-9)     S3_CANARY  one deliberately false assertion
  reg s3_live = 1'b0; always @(posedge clk) s3_live <= rst_n;     // the previous cycle was outside reset: $past values are of a running engine
  function s3_maskr; input [RW:0] mm; input integer idx; begin s3_maskr = (idx < mm); end endfunction
  genvar s3p, s3i;
  generate
    for (s3p = 0; s3p < 2; s3p = s3p + 1) begin : s3_part
      wire [1:0]  st = cst[2*s3p +: 2];
      wire [RW:0] rows = (s3p == 1 || mode) ? H : R;
      wire        stg = pv[s3p] && pu[s3p];                         // a staged reference-using job
      wire        l0 = sv[{s3p[0], 1'b0}] && su[{s3p[0], 1'b0}] && !sq[{s3p[0], 1'b0}], l1 = sv[{s3p[0], 1'b1}] && su[{s3p[0], 1'b1}] && !sq[{s3p[0], 1'b1}];
      wire        cause = abort[s3p] || mode_flush || launch_bad[s3p] || end_ref[s3p] || (acc[s3p] && uref[s3p]) || (cf_ok && cf_part == s3p);
`ifdef S3_F4
      for (s3i = 0; s3i < R; s3i = s3i + 1) begin : s3_row
        always @(posedge clk) if (rst_n) begin
          assert (!wra[s3p*R + s3i] || (rra[s3p*R + s3i] >= 8'd1 && rra[s3p*R + s3i] <= 8'd254));                                   // Q-1
          assert (st < CF_COMMITTED || wra[s3p*R + s3i] == (s3i < cm[s3p]));                                                        // Q-2
          if (s3_live) begin
            assert (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || rra[s3p*R + s3i] == $past(rra[s3p*R + s3i]));              // Q-3
            assert (rra[s3p*R + s3i] == $past(rra[s3p*R + s3i]) || $past(cf_ok && cf_op == 2'd1 && cf_part == s3p && !cf_axis && cf_idx == s3i));      // Q-4: a value changes only by an accepted write of that index
            assert (wra[s3p*R + s3i] == $past(wra[s3p*R + s3i]) || $past(cause));                                                   // Q-4
          end
        end
      end
      for (s3i = 0; s3i < C; s3i = s3i + 1) begin : s3_col
        always @(posedge clk) if (rst_n) begin
          assert (!wrb[s3p*C + s3i] || (rrb[s3p*C + s3i] >= 8'd1 && rrb[s3p*C + s3i] <= 8'd254));
          assert (st < CF_COMMITTED || wrb[s3p*C + s3i] == (s3i < cn[s3p]));
          if (s3_live) begin
            assert (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || rrb[s3p*C + s3i] == $past(rrb[s3p*C + s3i]));
            assert (rrb[s3p*C + s3i] == $past(rrb[s3p*C + s3i]) || $past(cf_ok && cf_op == 2'd1 && cf_part == s3p && cf_axis && cf_idx == s3i));
            assert (wrb[s3p*C + s3i] == $past(wrb[s3p*C + s3i]) || $past(cause));
          end
        end
      end
      always @(posedge clk) if (rst_n) begin
        /* q2_shape */ assert (st < CF_COMMITTED || (cm[s3p] >= 1 && cm[s3p] <= rows && cn[s3p] >= 1 && cn[s3p] <= C));                 // Q-2
        /* q5_empty */ assert (st != CF_EMPTY || (wra[s3p*R +: R] == {R{1'b0}} && wrb[s3p*C +: C] == {C{1'b0}}));                        // Q-5
        /* q6_inuse */ assert ((st == CF_INUSE) == (stg || l0 || l1));                                                                   // Q-6: IN USE exactly while one reference-using job of the partition is staged or live
        /* q6_one */   assert (!(stg && l0) && !(stg && l1) && !(l0 && l1));                                                             //      and never two
        /* q6_shape */ assert (!stg || (pm[s3p] == cm[s3p] && pn[s3p] == cn[s3p]));
        /* q6_plain */ assert (!(acc[s3p] && !uref[s3p]) || st == CF_EMPTY);
        /* q6_split */ assert (s3p == 0 || mode || st == CF_EMPTY);                                                                      // partition 1 has a configuration only in SPLIT
        if (s3_live) begin
          /* q3_state */ assert (!($past(st) >= CF_COMMITTED && st >= CF_COMMITTED) || (cm[s3p] == $past(cm[s3p]) && cn[s3p] == $past(cn[s3p])));      // Q-3
          /* q4_state */ assert (st == $past(st) || $past(cause));                                                                       // Q-4: the state changes only by a cause of this partition; a refused action is not one
          /* q4_cm */    assert ((cm[s3p] == $past(cm[s3p]) && cn[s3p] == $past(cn[s3p])) || $past(cf_ok && cf_op == 2'd2 && cf_part == s3p));
          /* q5_abort */ assert (!$past(abort[s3p]) || st == CF_EMPTY);                                                                  // Q-5
        end
        if ($past(!rst_n)) begin /* q5_reset */ assert (st == CF_EMPTY); end
        if (s3p == 0) begin c_inuse0: cover (st == CF_INUSE && l0); end else begin c_inuse1: cover (st == CF_INUSE && l0); end                      // a reference-using job is live
      end
`endif
`ifdef S3_F3
      for (s3i = 0; s3i < R; s3i = s3i + 1) begin : s3_lrow         // Q-7, written independently of the design's own comparison
        always @(posedge clk) if (rst_n)
          assert (!(launch_ok[s3p] && pu[s3p] && s3i < pm[s3p] && (s3p == 0 || s3i < H)) || rra[s3p*R + s3i] >= ea_max[pac[s3p]*R + ((s3p == 0) ? s3i : (H + s3i))]);
      end
      for (s3i = 0; s3i < C; s3i = s3i + 1) begin : s3_lcol
        always @(posedge clk) if (rst_n)
          assert (!(launch_ok[s3p] && pu[s3p] && s3i < pn[s3p]) || rrb[s3p*C + s3i] >= ((s3p == 1 && !psh) ? eb_max1[pbc[s3p]*C + s3i] : eb_max0[pbc[s3p]*C + s3i]));
      end
      always @(posedge clk) if (rst_n) begin
        /* q7_gate */ assert (!(launch_ok[s3p] && pu[s3p]) || cst[2*s3p +: 2] == CF_INUSE);
        if (s3_live) begin
          /* q7_fail */ assert (lc_fail[s3p] == $past(launch_bad[s3p]));
        end
        if (s3p == 0) begin c_launch0: cover (launch_ok[s3p] && pu[s3p]); end else begin c_launch1: cover (launch_ok[s3p] && pu[s3p]); end                // a reference-using job is launched
        if (s3p == 0) begin c_fail0: cover (lc_fail[s3p]); end else begin c_fail1: cover (lc_fail[s3p]); end                             // and one fails its launch check
      end
`endif
`ifdef S3_F5
      always @(posedge clk) if (rst_n) begin
        /* q8_valid */ assert (!out_valid[s3p] || (sv[{s3p[0], dsl[s3p]}] && !sq[{s3p[0], dsl[s3p]}]));                                  // Q-8: a row is offered only for a valid slot that was not aborted
        if (s3_live) begin
          /* q8_slot0 */ assert (!(sv[{s3p[0], 1'b0}] && !$past(sv[{s3p[0], 1'b0}])) || $past(launch_ok[s3p] && !wsl[s3p]));             //      a slot becomes valid only by a launch that passed
          /* q8_slot1 */ assert (!(sv[{s3p[0], 1'b1}] && !$past(sv[{s3p[0], 1'b1}])) || $past(launch_ok[s3p] && wsl[s3p]));
          /* q8_bad */   assert (!$past(launch_bad[s3p]) || (!pv[s3p] && sv[{s3p[0], 1'b0}] <= $past(sv[{s3p[0], 1'b0}]) && sv[{s3p[0], 1'b1}] <= $past(sv[{s3p[0], 1'b1}]) && hv[s3p] <= $past(hv[s3p])));
          /* q8_done */  assert (!done[s3p] || $past(row_fire[s3p] && !sq[{s3p[0], dsl[s3p]}]));                                         //      no completion for an aborted job
          /* q9_stage */ assert (!(pv[s3p] && !$past(pv[s3p])) || $past(acc[s3p]));                                                      // Q-9: a job is staged only by an ACCEPTED start
          /* q9_uref */  assert (pu[s3p] == $past(pu[s3p]) || $past(acc[s3p]));
        end
      end
`endif
    end
  endgenerate
`ifdef S3_F5
  always @(posedge clk) if (rst_n && s3_live) begin
    q9_mode: assert (mode == $past(mode) || $past(|acc));           // Q-9: the mode changes only by an accepted start
  end
`endif
`ifdef S3_CANARY
  always @(posedge clk) if (rst_n) begin
    p_canary: assert (cst == 4'b0000);                              // deliberately false: a configuration can be written
  end
`endif
