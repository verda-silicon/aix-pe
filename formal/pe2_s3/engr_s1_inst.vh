// PE-2 Stage 3 (docs/227, obligation F-2, interface part; acceptance A-9, SUPPORTING): the sixteen Stage 1 interface assertions and their twenty invariants for the refined
// engine. This is the S1 section of formal/pe2_pd/mx_stream_inst.vh (unchanged there) with exactly four changes, each marked "ENG-R": the define's name; the ghost counts
// ACCEPTED starts (`acc`); a job dropped by a failed launch check leaves the ghost queue (write pointer and count). Aborts are excluded by the harness (S3_NOABORT):
// an aborted job produces no completion and is outside these assertions. Included by one generated line before `endmodule` of a copy of rtl/matrix/mx_stream_r.v.
`ifdef S3_S1
  // ---------------------------------------------------------------- S1: the sixteen interface assertions of formal/pe2_s1/mxs_fv.sv, with the ghost of that harness, and invariants
  wire [1:0] pd_acc = acc;                               // ENG-R: a start is ACCEPTED only if the configuration state allows it (a refused start is no job)
  wire [1:0] pd_fire = out_valid & out_ready;
  wire [1:0] pd_fin = pd_fire & {2{out_last}};
  reg [TW-1:0] pd_qt [0:7]; reg [RW:0] pd_qm [0:7];
  reg [1:0] pd_wp [0:1]; reg [1:0] pd_rp [0:1]; reg [2:0] pd_cnt [0:1]; reg [RW:0] pd_rc [0:1];
  reg pd_seen_full, pd_seen_done;
  integer pd_p;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    for (pd_p = 0; pd_p < 2; pd_p = pd_p + 1) begin pd_wp[pd_p] <= 0; pd_rp[pd_p] <= 0; pd_cnt[pd_p] <= 0; pd_rc[pd_p] <= 0; end
    pd_seen_full <= 1'b0; pd_seen_done <= 1'b0;
  end else begin
    for (pd_p = 0; pd_p < 2; pd_p = pd_p + 1) begin
      if (pd_acc[pd_p]) begin pd_qt[{pd_p[0], pd_wp[pd_p]}] <= pd_p ? tag1 : tag0; pd_qm[{pd_p[0], pd_wp[pd_p]}] <= pd_p ? m1 : m0; pd_wp[pd_p] <= pd_wp[pd_p] + 2'd1; end
      else if (launch_bad[pd_p]) pd_wp[pd_p] <= pd_wp[pd_p] - 2'd1;      // ENG-R: the staged job (the newest accepted) failed its launch check and is dropped: it leaves the ghost queue
      if (pd_fin[pd_p]) begin pd_rp[pd_p] <= pd_rp[pd_p] + 2'd1; pd_rc[pd_p] <= 0; end else if (pd_fire[pd_p]) pd_rc[pd_p] <= pd_rc[pd_p] + 1'b1;
      pd_cnt[pd_p] <= pd_cnt[pd_p] + (pd_acc[pd_p] ? 3'd1 : 3'd0) - (pd_fin[pd_p] ? 3'd1 : 3'd0) - (launch_bad[pd_p] ? 3'd1 : 3'd0);
    end
    if (pd_acc[0] && !mode_req && m0 > R / 2) pd_seen_full <= 1'b1;
    if (|done) pd_seen_done <= 1'b1;
  end
  reg pd_live = 1'b0;                                    // the previous cycle was outside reset: $past values are of a running engine
  always @(posedge clk) pd_live <= rst_n;
  // the sixteen (names and text of mxs_fv.sv; `cnt`, `rp`, `qt`, `qm`, `rc`, `fire`, `fin`, `acc` are the ghost above)
  always @(posedge clk) if (rst_n) begin
    g_onehot:  assert (!(out_valid[0] && out_valid[1]));
    g_bound0:  assert (pd_cnt[0] <= 3'd3);
    g_bound1:  assert (pd_cnt[1] <= 3'd3);
    g_tag0:    assert (!pd_fire[0] || (pd_cnt[0] != 0 && out_tag == pd_qt[{1'b0, pd_rp[0]}]));
    g_tag1:    assert (!pd_fire[1] || (pd_cnt[1] != 0 && out_tag == pd_qt[{1'b1, pd_rp[1]}]));
    g_last0:   assert (!pd_fire[0] || (out_last == (pd_rc[0] + 1'b1 == pd_qm[{1'b0, pd_rp[0]}])));
    g_last1:   assert (!pd_fire[1] || (out_last == (pd_rc[1] + 1'b1 == pd_qm[{1'b1, pd_rp[1]}])));
    g_busy0:   assert ((pd_cnt[0] != 0) == busy[0]);
    g_busy1:   assert ((pd_cnt[1] != 0) == busy[1]);
    g_quiet0:  assert (busy[0] || !out_valid[0]);
    g_quiet1:  assert (busy[1] || !out_valid[1]);
    g_ready1:  assert (!ready[1] || mode_req);
    if (pd_live) begin
      g_done0: assert (done[0] == $past(pd_fin[0]));
      g_done1: assert (done[1] == $past(pd_fin[1]));
      g_mode:  assert (mode == $past(mode) || $past(|pd_acc));
    end
    if ($past(!rst_n)) begin
      g_reset: assert (busy == 2'b00 && done == 2'b00 && out_valid == 2'b00 && pd_cnt[0] == 0 && pd_cnt[1] == 0);
    end
`ifdef PD_CANARY
    p_canary: assert (!done[0]);
`endif
    c_full_done: cover (done[0] && pd_seen_full);
    c_p1_done:   cover (done[1]);
    c_two_out:   cover (pd_cnt[0] >= 3'd2);
  end
  // invariants (proved together with the sixteen; none is assumed). Per partition p: the jobs in flight are, oldest first, slot dsl, slot ~dsl, the staged job.
  genvar pd_q;
  generate
    for (pd_q = 0; pd_q < 2; pd_q = pd_q + 1) begin : pd_inv
      wire [1:0] sd = {pd_q[0], dsl[pd_q]}, sn_ = {pd_q[0], ~dsl[pd_q]}, sw_ = {pd_q[0], ~wsl[pd_q]};      // draining slot, the other slot, the newest launched slot
      wire [1:0] ns = {1'b0, sv[sd]} + {1'b0, sv[sn_]};
      always @(posedge clk) if (rst_n) begin
        assert (pd_cnt[pd_q] == {2'b00, pv[pd_q]} + {1'b0, ns});   // v_cnt
        assert (pd_wp[pd_q] - pd_rp[pd_q] == pd_cnt[pd_q][1:0]);   // v_ptr
        assert ((sv[sd] || !sv[sn_]) && ((sv[sd] ^ sv[sn_]) == (wsl[pd_q] != dsl[pd_q])));   // v_slot
        assert (!sv[sd] || (pd_qm[{pd_q[0], pd_rp[pd_q]}] == sm[sd] && pd_qt[{pd_q[0], pd_rp[pd_q]}] == stag[sd]));   // v_q0
        assert (!sv[sn_] || (pd_qm[{pd_q[0], pd_rp[pd_q] + 2'd1}] == sm[sn_] && pd_qt[{pd_q[0], pd_rp[pd_q] + 2'd1}] == stag[sn_]));   // v_q1
        assert (!pv[pd_q] || (pd_qm[{pd_q[0], pd_rp[pd_q] + ns}] == pm[pd_q] && pd_qt[{pd_q[0], pd_rp[pd_q] + ns}] == ptag[pd_q]));   // v_qp
        assert (pd_rc[pd_q] == dr[pd_q] && (sv[sd] ? dr[pd_q] < sm[sd] : dr[pd_q] == 0));   // v_dr
        assert ((!sv[sd] || (sm[sd] >= 1 && sn[sd] >= 1 && sel[sd] < sm[sd])) && (!sv[sn_] || (sm[sn_] >= 1 && sn[sn_] >= 1 && sel[sn_] < sm[sn_])) && (!pv[pd_q] || (pm[pd_q] >= 1 && pk[pd_q] >= 1 && pn[pd_q] >= 1)));   // v_shape
        assert (!hv[pd_q] || (sv[sw_] && hk[pd_q] < hkl[pd_q] && scd[sw_] + hk[pd_q] + 1'b1 == hkl[pd_q] + sn[sw_]));   // v_head
        assert (pd_q == 0 || mode || !(pv[1] || hv[1] || sv[2] || sv[3]));   // v_part1
      end
    end
  endgenerate
`endif
