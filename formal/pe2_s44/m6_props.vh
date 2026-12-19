// PE-2 Stage 4.4 M-6 property groups of ENG-P (decision docs/290 section 2; preregistration docs/291). Included after formal/pe2_s4/engp_props.vh and
// formal/pe2_s42/s42_props.vh in a copy of pe2/stage4/rtl/mx_stream_p.v. Only reads engine signals. Tags `// [name]`; S44_CANARY adds [p_canary44].
//   S44_M6DS  M6-L1 derivation at the symbolic column s4_ic. Review R-9 (M-6, finding B1): this is word for word [sc_scale] of engp_props.vh (S4_SCB), whose
//             64 x 64 step timed out in Stage 4.1, plus S42_DR assumed: NOT a new formulation. It is WITHDRAWN from the Stage 4.4 plan (no check uses it); kept for the record
//   S44_M6DP  M6-L1 derivation, SNAPSHOT path (review R-9 finding B3, the missing link): the converter scale of an offered row WITHOUT references of the symbolic logical row
//             is derived from the slot's snapshot (sea at the physical row, seb at the symbolic column); combinational (induction step); S42_DR assumed
//   S44_M6FS  M6-L3 frame, STRUCTURAL part, WITHOUT the lifecycle list: a snapshot entry at the symbolic row / column changes only in a cycle after a launch WITHOUT
//             references into its slot (the write enable of mx_stream_p.v lines 349-355). It holds in every state, reachable or not
//   S44_M6FL  M6-L3 frame, LIFECYCLE part: a launch without references is never a continuation block (lifecycle list assumed)
//   M6-L3 (the Stage 4.2 lines m6_snap_*: exception "launch without references, not a continuation, into the slot") = S44_M6FS and S44_M6FL, by composition
  genvar s46p;
  generate
    for (s46p = 0; s46p < 2; s46p = s46p + 1) begin : s46_part
      wire [1:0]  sD = {s46p[0], dsl[s46p]};
      localparam [1:0] sA = 2*s46p, sB = 2*s46p + 1;
`ifdef S44_M6DS
      wire [7:0] dvr = rra[s46p*R + s4_ir]; wire [7:0] dvc = rrb[s46p*C + s4_ic]; wire drin = (s46p == 0 || s4_ir < H);
      always @(posedge clk) if (rst_n) begin
        assert (!(out_valid[s46p] && su[sD] && dr[s46p] == s4_ir && drin && s4_ic < sn[sD]) || s4_ebx == $signed({3'b0, dvr}) + $signed({3'b0, dvc}) - 11'sd268 - 11'sd24);   // [m6ds_der] M6-L1 at the symbolic column
`ifdef S44_CANARY
        assert (!(out_valid[s46p] && su[sD] && dr[s46p] == s4_ir && drin && s4_ic < sn[sD]) || s4_ebx == $signed({3'b0, dvr}) + $signed({3'b0, dvc}) - 11'sd268 - 11'sd25);   // deliberately false (offset 25)  // [p_canary44]
`endif
      end
`endif
`ifdef S44_M6DP
      wire [RW:0] dpr = (s46p == 1) ? H + s4_ir : s4_ir; wire dpin = (s46p == 0 || s4_ir < H);
      wire [7:0] dsa = sea[sD*R + dpr]; wire [7:0] dsc = seb[sD*C + s4_ic];
      always @(posedge clk) if (rst_n) begin
        assert (!(out_valid[s46p] && !su[sD] && dr[s46p] == s4_ir && dpin && s4_ic < sn[sD]) || s4_ebx == $signed({3'b0, dsa}) + $signed({3'b0, dsc}) - 11'sd268 - 11'sd24);   // [m6dp_der] M6-L1 snapshot path
`ifdef S44_CANARY
        assert (!(out_valid[s46p] && !su[sD] && dr[s46p] == s4_ir && dpin && s4_ic < sn[sD]) || s4_ebx == $signed({3'b0, dsa}) + $signed({3'b0, dsc}) - 11'sd268 - 11'sd25);   // deliberately false (offset 25)  // [p_canary44]
`endif
      end
`endif
`ifdef S44_M6FS
      wire [7:0] fsna = sea[sA*R + s4_ir], fsnb = sea[sB*R + s4_ir], fsnca = seb[sA*C + s4_ic], fsncb = seb[sB*C + s4_ic];
      wire [0:0] wq0 = 1'b0, wq1 = 1'b1;
      always @(posedge clk) if (rst_n && s4_live) begin
        assert (fsna == $past(fsna) || $past(launch_ok[s46p] && !pu[s46p] && wsl[s46p] == wq0));            // [m6fs_a]
        assert (fsnb == $past(fsnb) || $past(launch_ok[s46p] && !pu[s46p] && wsl[s46p] == wq1));            // [m6fs_b]
        assert (fsnca == $past(fsnca) || $past(launch_ok[s46p] && !pu[s46p] && wsl[s46p] == wq0));          // [m6fs_ca]
        assert (fsncb == $past(fsncb) || $past(launch_ok[s46p] && !pu[s46p] && wsl[s46p] == wq1));          // [m6fs_cb]
        assert (su[sA] == $past(su[sA]) || $past(launch_ok[s46p] && !pcl[s46p] && wsl[s46p] == wq0));       // [m6fs_su_a] (review R-9 B3) a slot's reference flag changes only at a new launch into it
        assert (su[sB] == $past(su[sB]) || $past(launch_ok[s46p] && !pcl[s46p] && wsl[s46p] == wq1));       // [m6fs_su_b]
`ifdef S44_CANARY
        assert (fsna == $past(fsna) || $past(launch_ok[s46p] && !pu[s46p] && wsl[s46p] == wq1));            // deliberately false: the exception names the OTHER slot  // [p_canary44]
`endif
      end
`endif
`ifdef S44_M6FL
      always @(posedge clk) if (rst_n) begin
        assert (!(launch_ok[s46p] && !pu[s46p]) || !pcl[s46p]);                                             // [m6fl_ncont] a launch without references is not a continuation
        cover (launch_ok[s46p] && !pu[s46p]);                                                               // [c_m6fl]
`ifdef S44_CANARY
        assert (!(launch_ok[s46p] && !pu[s46p]));                                                           // deliberately false  // [p_canary44]
`endif
      end
`endif
    end
  endgenerate
