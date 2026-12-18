// PE-2 Stage 3 VERIFICATION CODE (docs/227): monitors and coverage observations, included by one generated line before `endmodule` of a generated copy of the engine
// (the unmodified mx_stream, or ENG-R). It drives nothing of the engine. Results go to the file <+out=prefix>.obs when the simulation ends.
//   S3_REFS  defined for ENG-R (the reference signals exist);   `S3_ACC  the accepted-start vector of the copy
  integer mon_negdef = 0, mon_accdom = 0, ob_both_want = 0, ob_stay = 0, ob_two_brows = 0, ob_backpressure = 0, ob_acc_full = 0, ob_acc_split = 0, ob_done = 0, ob_kmin = 1 << 30, ob_kmax = 0;
  integer ob_rst = 0, ob_rst_staged = 0, ob_rst_feeding = 0, ob_rst_slots = 0, ob_ref_jobs = 0, ob_noref_jobs = 0, ob_cf_ok = 0, ob_cf_refused = 0, ob_st_refused = 0, ob_lc_fail = 0, ob_abt_done = 0, ob_slk_row_max = 0, ob_slk_col_max = 0;
  integer mon_i, mon_n; reg mon_live = 1'b0; reg [1:0] mon_pv = 2'b00, mon_hv = 2'b00; reg [3:0] mon_sv = 4'b0000;
  reg [R-1:0] mon_dom;                       // one registered flag per row (small functions for the simulator's compiler; the count is of cycles, one cycle later)
  wire [R-1:0] mon_na; wire [C-1:0] mon_nb0, mon_nb1;
`ifdef S3_REFS
  reg [CW:0] mon_hn [0:1]; wire [CW:0] mon_n0 [0:C-1]; wire [CW:0] mon_n1 [0:C-1];
  always @(posedge clk) begin if (launch_ok[0]) mon_hn[0] <= pn[0]; if (launch_ok[1]) mon_hn[1] <= pn[1]; end
`endif
  genvar mgi, mgj;
  generate
    for (mgi = 0; mgi < R; mgi = mgi + 1) begin : mon_r
      wire [C-1:0] mon_bad;
      for (mgj = 0; mgj < C; mgj = mgj + 1) begin : mon_c            // the accumulator value is in the sign-extended 48-bit domain: bits W-1 .. 47 all equal
        wire [W-47-1:0] top = acc_w[mgi][mgj][W-1:47];
        assign mon_bad[mgj] = (top != {(W-47){1'b0}}) && (top != {(W-47){1'b1}});
      end
      always @(posedge clk) mon_dom[mgi] <= |mon_bad;
`ifdef S3_REFS
      wire mon_pp = mode && (mgi >= H);
      wire [7:0] mon_ref = rra[(mon_pp ? R : 0) + (mon_pp ? (mgi - H) : mgi)];
      wire [18:0] mon_e = bufA[(xc[mgi]*R + mgi)*KMAX + xk[mgi][KW-1:0]];
      assign mon_na[mgi] = rv[mgi] && xu[mgi] && (mon_ref < mon_e[9:2]);         // a term of a reference-using job whose reference is below the element's effective exponent
`else
      assign mon_na[mgi] = 1'b0;
`endif
    end
    for (mgj = 0; mgj < C; mgj = mgj + 1) begin : mon_b
`ifdef S3_REFS
      wire [18:0] mon_e0 = bufB0[(y0c[mgj]*KMAX + y0k[mgj][KW-1:0])*C + mgj];
      wire [18:0] mon_e1 = y1s[mgj] ? bufB0[(y1c[mgj]*KMAX + y1k[mgj][KW-1:0])*C + mgj] : bufB1[(y1c[mgj]*KMAX + y1k[mgj][KW-1:0])*C + mgj];
      // only the columns of the JOB (j < n): cells of the columns beyond n receive the row's stream as in the existing engine, their sums are never output (masked by n), and
      // no reference exists for them. The job's n travels down the column chain beside the stream (a monitor-only shadow of the chain's `uses references` bit).
      if (mgj == 0) begin : mon_h
        assign mon_n0[mgj] = mon_hn[0]; assign mon_n1[mgj] = mon_hn[1];
      end else begin : mon_s
        reg [CW:0] q0, q1;
        always @(posedge clk) begin if (enp[0]) q0 <= mon_n0[mgj-1]; if (enp[1]) q1 <= mon_n1[mgj-1]; end
        assign mon_n0[mgj] = q0; assign mon_n1[mgj] = q1;
      end
      assign mon_nb0[mgj] = y0v[mgj] && y0u[mgj] && (mgj < mon_n0[mgj]) && (rrb[mgj] < mon_e0[9:2]);
      assign mon_nb1[mgj] = y1v[mgj] && y1u[mgj] && mode && (mgj < mon_n1[mgj]) && (rrb[C + mgj] < mon_e1[9:2]);
`else
      assign mon_nb0[mgj] = 1'b0; assign mon_nb1[mgj] = 1'b0;
`endif
    end
  endgenerate
  always @(posedge clk) begin
    if (rst_n) begin
      mon_live <= 1'b1; mon_pv <= pv; mon_hv <= hv; mon_sv <= sv;
      if (|mon_dom) mon_accdom = mon_accdom + 1;
      if ((|mon_na) || (|mon_nb0) || (|mon_nb1)) mon_negdef = mon_negdef + 1;
      if (want == 2'b11) ob_both_want = ob_both_want + 1;
      if (want == 2'b11 && (|(out_valid & out_ready)) && (out_valid[1] == rr)) ob_stay = ob_stay + 1;      // both final, a row taken, by the partition last served
      mon_n = 0; for (mon_i = 0; mon_i < NBW; mon_i = mon_i + 1) mon_n = mon_n + wb_valid[mon_i];
      if (mon_n >= 2) ob_two_brows = ob_two_brows + 1;
      mon_n = 0; for (mon_i = NBW; mon_i < 2*NBW; mon_i = mon_i + 1) mon_n = mon_n + wb_valid[mon_i];
      if (mon_n >= 2) ob_two_brows = ob_two_brows + 1;
      if (|(out_valid & ~out_ready)) ob_backpressure = ob_backpressure + 1;
      if (`S3_ACC & 2'b01) begin if (mode_req) ob_acc_split = ob_acc_split + 1; else ob_acc_full = ob_acc_full + 1; if (k0 < ob_kmin) ob_kmin = k0; if (k0 > ob_kmax) ob_kmax = k0; end
      if (`S3_ACC & 2'b10) begin ob_acc_split = ob_acc_split + 1; if (k1 < ob_kmin) ob_kmin = k1; if (k1 > ob_kmax) ob_kmax = k1; end
      ob_done = ob_done + done[0] + done[1];
`ifdef S3_REFS
      ob_ref_jobs = ob_ref_jobs + (acc[0] && uref[0]) + (acc[1] && uref[1]); ob_noref_jobs = ob_noref_jobs + (acc[0] && !uref[0]) + (acc[1] && !uref[1]);
      ob_cf_ok = ob_cf_ok + cf_ok; ob_cf_refused = ob_cf_refused + cf_refused; ob_st_refused = ob_st_refused + st_refused[0] + st_refused[1];
      ob_lc_fail = ob_lc_fail + lc_fail[0] + lc_fail[1]; ob_abt_done = ob_abt_done + abt_done[0] + abt_done[1];
      for (mon_i = 0; mon_i < 2; mon_i = mon_i + 1) if (slk_valid[mon_i]) begin
        if (slk_row[mon_i*8 +: 8] > ob_slk_row_max) ob_slk_row_max = slk_row[mon_i*8 +: 8];
        if (slk_col[mon_i*8 +: 8] > ob_slk_col_max) ob_slk_col_max = slk_col[mon_i*8 +: 8];
      end
`endif
    end else if (mon_live) begin                                    // a reset after the engine had run: what it interrupted (the registers' values of the cycle before)
      mon_live <= 1'b0; ob_rst = ob_rst + 1;
      if (|mon_pv) ob_rst_staged = ob_rst_staged + 1;
      if (|mon_hv) ob_rst_feeding = ob_rst_feeding + 1;
      if (|mon_sv) ob_rst_slots = ob_rst_slots + 1;
    end
  end
  string mon_out; integer mon_fd;
  final begin
    if ($value$plusargs("out=%s", mon_out)) begin
      mon_fd = $fopen({mon_out, ".obs"}, "w");
      $fwrite(mon_fd, "mon_negdef %0d\nmon_accdom %0d\nob_both_want %0d\nob_stay %0d\nob_two_brows %0d\nob_backpressure %0d\nob_acc_full %0d\nob_acc_split %0d\nob_done %0d\nob_kmin %0d\nob_kmax %0d\n",
              mon_negdef, mon_accdom, ob_both_want, ob_stay, ob_two_brows, ob_backpressure, ob_acc_full, ob_acc_split, ob_done, ob_kmin, ob_kmax);
      $fwrite(mon_fd, "ob_rst %0d\nob_rst_staged %0d\nob_rst_feeding %0d\nob_rst_slots %0d\nob_ref_jobs %0d\nob_noref_jobs %0d\nob_cf_ok %0d\nob_cf_refused %0d\nob_st_refused %0d\nob_lc_fail %0d\nob_abt_done %0d\nob_slk_row_max %0d\nob_slk_col_max %0d\n",
              ob_rst, ob_rst_staged, ob_rst_feeding, ob_rst_slots, ob_ref_jobs, ob_noref_jobs, ob_cf_ok, ob_cf_refused, ob_st_refused, ob_lc_fail, ob_abt_done, ob_slk_row_max, ob_slk_col_max);
      $fclose(mon_fd);
    end
  end
