// PE-2 Stage 3 final formal completion (owner's decision docs/237 sections 6, 7; preregistration docs/239). Included by ONE generated line before `endmodule` of a copy of
// pe2/stage3/rtl/mx_stream_r.v (tools/pe2_s3f.py). Assertions, assumptions on two constants declared HERE, covers, and wires that only READ engine signals: nothing in this
// file drives a signal of the engine. Every property is guarded by rst_n.
//   S3F_SS   scale snapshot: the output scale of a reference-using job is formed from the committed references captured at its launch (the property promised in docs/227
//            section 4, row F-3). Group L of the targeted closure (formal/pe2_s3c/life_list.vh, established by rc_life_*) is ASSUMED.
//   S3F_FL   failed launch (approved outcome, docs/237 section 2): configuration EMPTY, marks cleared, job dropped, no slot, no head activity, no scale capture. Nothing assumed.
//   S3F_AB   abort: staged job dropped, every live slot of the partition squashed and stays squashed, configuration EMPTY, the "gone" indication. Nothing assumed.
//   S3F_CANARY  one deliberately false assertion in the group's model
  reg s3c_live = 1'b0; always @(posedge clk) s3c_live <= rst_n;   // the previous cycle was outside reset: $past values are of a running engine (name used by life_list.vh)
  (* anyconst *) reg [RW:0] s3f_ir;                                // the symbolic row index (logical row of the job; any stored row index)
  (* anyconst *) reg [CW:0] s3f_ic;                                // the symbolic column index
  always @(posedge clk) begin
    a_ixr: assume (s3f_ir < R);
    a_ixc: assume (s3f_ic < C);
  end
`ifdef S3F_SS
  // the scale presented to the converter of the symbolic column: the engine's own `ebase` of every column, selected by the constant
  wire [C*11-1:0] s3f_eb;
  genvar s3g;
  generate
    for (s3g = 0; s3g < C; s3g = s3g + 1) begin : s3f_e
      assign s3f_eb[s3g*11 +: 11] = g_conv[s3g].ebase;
    end
  endgenerate
  wire signed [10:0] s3f_ebx = s3f_eb[s3f_ic*11 +: 11];
`endif
  genvar s3p;
  generate
    for (s3p = 0; s3p < 2; s3p = s3p + 1) begin : s3f_part
      wire [1:0]  st = cst[2*s3p +: 2];
      wire [RW:0] rows = (s3p == 1 || mode) ? H : R;
      wire        stg = pv[s3p] && pu[s3p];
      localparam [1:0] sA = 2*s3p, sB = 2*s3p + 1;                                          // the partition's two job slots (constants)
      wire [1:0]  sD = {s3p[0], dsl[s3p]};                                                  // its draining slot
      wire        l0 = sv[sA] && su[sA] && !sq[sA], l1 = sv[sB] && su[sB] && !sq[sB];      // a live reference-using job in the slot
      wire        cause = abort[s3p] || mode_flush || launch_bad[s3p] || end_ref[s3p] || (acc[s3p] && uref[s3p]) || (cf_ok && cf_part == s3p);
`ifdef S3F_SS
`define S3C_K assume
      always @(posedge clk) if (rst_n) begin
`include "formal/pe2_s3c/life_list.vh"
      end
`undef S3C_K
      wire        rin = (s3p == 0 || s3f_ir < H);                                           // the symbolic row exists in the partition
      wire [RW+1:0] prw = (s3p == 0) ? s3f_ir : (H + s3f_ir);                               // its physical row
      wire [7:0]  vr = rra[s3p*R + s3f_ir];                                                 // the stored reference of the symbolic row / column
      wire [7:0]  vc = rrb[s3p*C + s3f_ic];
      wire [7:0]  eaA = sea[sA*R + prw], eaB = sea[sB*R + prw], ebA = seb[sA*C + s3f_ic], ebB = seb[sB*C + s3f_ic];      // the slots' captured scales at the symbolic row / column
      wire signed [10:0] s3f_want = $signed({3'b0, vr}) + $signed({3'b0, vc}) - 11'sd268 - S;      // the engine's scale expression, on the references
      wire        rd = out_valid[s3p] && su[sD] && !sq[sD] && dr[s3p] == s3f_ir && s3f_ir < sm[sD] && rin && s3f_ic < sn[sD];      // the symbolic row of a reference-using job is offered, at a column of the job
      always @(posedge clk) if (rst_n) begin
        assert (!l0 || (sm[sA] == cm[s3p] && sn[sA] == cn[s3p]));                           // ss_shape: the live job's shape is the committed shape
        assert (!l1 || (sm[sB] == cm[s3p] && sn[sB] == cn[s3p]));
        assert (!(l0 && s3f_ir < sm[sA] && rin) || eaA == vr);                  // ss_row: capture and protection: the slot's row scale IS the stored row reference, from launch to the job's end
        assert (!(l1 && s3f_ir < sm[sB] && rin) || eaB == vr);
        assert (!(l0 && s3f_ic < sn[sA]) || ebA == vc);                      // ss_col
        assert (!(l1 && s3f_ic < sn[sB]) || ebB == vc);
        assert (!rd || s3f_ebx == s3f_want);                                                // ss_out: readout: the scale at the converter is reference(row) + reference(column) - 268 - S
`ifdef S3F_CANARY
        if (s3p == 0) begin p_canary: assert (!rd || s3f_ebx == s3f_want + 11'sd1); end     // deliberately false: off by one
`endif
        if (s3p == 0) begin c_ss0: cover (rd); end else begin c_ss1: cover (rd); end
      end
`endif
`ifdef S3F_FL
      // every value compared with its previous cycle is read through a wire (the pattern of the executed group IX): $past is of a wire, never of an indexed read
      wire [RW:0] smA = sm[sA], smB = sm[sB]; wire [CW:0] snA = sn[sA], snB = sn[sB]; wire [TW-1:0] stA = stag[sA], stB = stag[sB];
      wire [7:0]  faA = sea[sA*R + s3f_ir], faB = sea[sB*R + s3f_ir], fbA = seb[sA*C + s3f_ic], fbB = seb[sB*C + s3f_ic];
      wire [KW:0] hk_ = hk[s3p], hkl_ = hkl[s3p]; wire [RW:0] hm_ = hm[s3p];
      always @(posedge clk) if (rst_n) begin
        assert (!(acc[s3p] && uref[s3p]) || st == CF_COMMITTED);                            // fl_need: a start with references is accepted only under a committed configuration
        if (s3c_live && $past(launch_bad[s3p])) begin
          assert (st == CF_EMPTY);                                                          // fl_empty
          assert (wra[s3p*R +: R] == {R{1'b0}} && wrb[s3p*C +: C] == {C{1'b0}});            // fl_marks: every written mark of the partition cleared
          assert (lc_fail[s3p] && !slk_valid[s3p]);                                         // fl_ind: the error indication, and no slack report
          assert (!pv[s3p]);                                                                // fl_drop: the job is no longer staged
          assert (sv[sA] <= $past(sv[sA]) && sv[sB] <= $past(sv[sB]) && wsl[s3p] == $past(wsl[s3p]));      // fl_slot: no job slot was allocated
          assert (smA == $past(smA) && snA == $past(snA) && stA == $past(stA) && su[sA] == $past(su[sA]) &&
                  smB == $past(smB) && snB == $past(snB) && stB == $past(stB) && su[sB] == $past(su[sB]));      // fl_slotreg: the slots' shape, tag and kind untouched
          assert (hv[s3p] <= $past(hv[s3p]) && hkl_ == $past(hkl_) && hm_ == $past(hm_) && hac[s3p] == $past(hac[s3p]) && hbc[s3p] == $past(hbc[s3p]) && hu[s3p] == $past(hu[s3p]) &&
                  (hk_ == $past(hk_) || hk_ == $past(hk_) + 1'b1));         // fl_head: the head feeder was not started: no element of the failed job enters the array
          assert (faA == $past(faA) && faB == $past(faB) && fbA == $past(fbA) && fbB == $past(fbB));      // fl_scale: no scale captured (any physical row, any column)
          if (s3p == 1) begin assert (hsh == $past(hsh)); end                               // fl_hsh
`ifdef S3F_CANARY
          if (s3p == 0) begin p_canary: assert (st != CF_EMPTY); end                        // deliberately false: the configuration IS emptied
`endif
        end
        if (s3p == 0) begin c_fl0: cover (s3c_live && $past(launch_bad[s3p])); end else begin c_fl1: cover (s3c_live && $past(launch_bad[s3p])); end
      end
`endif
`ifdef S3F_AB
      wire        goneD = row_fire[s3p] && sq[sD] && (dr[s3p] + 1'b1 == sm[sD]);             // the last row of a squashed draining job is discarded in this cycle
      always @(posedge clk) if (rst_n && s3c_live) begin
        if ($past(abort[s3p])) begin
          assert (!pv[s3p]);                                                                // ab_stage: nothing staged after an abort (the staged job dropped; no start accepted in the abort cycle)
          assert ((!sv[sA] || sq[sA]) && (!sv[sB] || sq[sB]));                              // ab_squash: every job of the partition still in flight is squashed
          assert (st == CF_EMPTY && wra[s3p*R +: R] == {R{1'b0}} && wrb[s3p*C +: C] == {C{1'b0}});      // ab_empty
        end
        assert (!($past(sv[sA] && sq[sA]) && sv[sA]) || sq[sA]);                            // ab_sticky: a squashed job stays squashed until its slot is free
        assert (!($past(sv[sB] && sq[sB]) && sv[sB]) || sq[sB]);
        assert (!abt_done[s3p] || $past(goneD));          // ab_gone: the "gone" indication only for a squashed job whose last row was discarded
        assert (!(abt_done[s3p] && done[s3p]));                                             // ab_excl: never together with a completion
`ifdef S3F_CANARY
        if (s3p == 0) begin p_canary: assert (!abt_done[s3p]); end                          // deliberately false: an aborted job in flight does go
`endif
        if (s3p == 0) begin c_ab0: cover (abt_done[s3p]); end else begin c_ab1: cover (abt_done[s3p]); end
      end
`endif
    end
  endgenerate
