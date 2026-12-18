// PE-2 final formal residue (docs/176): COUPLING OBSERVER for the correspondence between the ORIGINAL Stage 1 harness (formal/pe2_s1/mxs_fv.sv, unchanged) and the
// RESTATED assertions inside the instrumented engine copy (formal/pe2_pd/mx_stream_inst.vh, unchanged). It is instantiated by tools/pe2_fr.py inside the FLATTENED model that
// contains both (one inserted cell in the RTLIL text; the tool connects each port to the net named in the comment). It drives nothing. Verification harness: no functional RTL.
//   a_h, en_h   condition (A) and enable (EN) inputs of the sixteen labelled property cells of the harness, in the order below;   a_c, en_c   the same of the copy (dut.<label>)
//   *_h / *_c   ghost registers of the harness / of the copy: cnt, wp, rp ({[1], [0]}), rc, live, seen_full, and the ghost queues qt, qm as registers (entry 7 .. entry 0)
//   acc, fire   the harness's own nets;   init   the harness's first-cycle flag (the one its assumption a_reset is written with)
// Order of the labels (bit 0 first): g_onehot, g_bound0, g_bound1, g_tag0, g_tag1, g_last0, g_last1, g_busy0, g_busy1, g_quiet0, g_quiet1, g_ready1, g_done0, g_done1, g_mode, g_reset
// Defines: SC_EQ (pointwise equality of enables and conditions, covers), SC_FWD (the queue-occupancy invariant needed when the restated properties are ASSUMED), SC_CANARY.
module sc_couple #(parameter TW = 4, parameter RW = 3) (
  input wire clk, input wire rst_n, input wire init,
  input wire [15:0] a_h, input wire [15:0] en_h, input wire [15:0] a_c, input wire [15:0] en_c,
  input wire [5:0] cnt_h, input wire [5:0] cnt_c, input wire [3:0] wp_h, input wire [3:0] wp_c, input wire [3:0] rp_h, input wire [3:0] rp_c,
  input wire [2*(RW+1)-1:0] rc_h, input wire [2*(RW+1)-1:0] rc_c, input wire live_h, input wire live_c, input wire seenf_h, input wire seenf_c,
  input wire [8*TW-1:0] qt_h, input wire [8*TW-1:0] qt_c, input wire [8*(RW+1)-1:0] qm_h, input wire [8*(RW+1)-1:0] qm_c,
  input wire [1:0] acc, input wire [1:0] fire
);
  // an entry of the ghost queues has been WRITTEN (the queues have no reset and arbitrary initial contents: the harness's and the copy's agree on written entries only)
  reg [7:0] seen = 8'b0;
  always @(posedge clk) if (rst_n) begin
    if (acc[0]) seen[{1'b0, wp_h[1:0]}] <= 1'b1;
    if (acc[1]) seen[{1'b1, wp_h[3:2]}] <= 1'b1;
  end
  wire [1:0] srp = {seen[{1'b1, rp_h[3:2]}], seen[{1'b0, rp_h[1:0]}]};          // the entry at the read pointer of partition p has been written
  wire [7:0] meq, occ;
  genvar gi;
  generate
    for (gi = 0; gi < 8; gi = gi + 1) begin : g_e
      assign meq[gi] = (qt_h[gi*TW +: TW] == qt_c[gi*TW +: TW]) && (qm_h[gi*(RW+1) +: (RW+1)] == qm_c[gi*(RW+1) +: (RW+1)]);
      wire [1:0] rpp = gi[2] ? rp_h[3:2] : rp_h[1:0];
      wire [1:0] dist = gi[1:0] - rpp;
      wire [2:0] cn = gi[2] ? cnt_h[5:3] : cnt_h[2:0];
      assign occ[gi] = ({1'b0, dist} < cn);                                    // entry gi is one of the cn entries from the read pointer on
    end
  endgenerate
  // in EVERY cycle, the first included (nothing has been written then): the queues have no reset, so this is not re-established by a reset and must not lapse in any cycle
  always @(posedge clk) begin
    k_mem:   assert ((~seen | meq) == 8'hFF);
  end
  always @(posedge clk) if (!init) begin
    // ---- coupling: the copy's ghost IS the harness's ghost (register by register; queue entries once written)
    k_cnt:   assert (cnt_h == cnt_c);
    k_wp:    assert (wp_h == wp_c);
    k_rp:    assert (rp_h == rp_c);
    k_rc:    assert (rc_h == rc_c);
    k_live:  assert (live_h == live_c);
    k_seenf: assert (seenf_h == seenf_c);
`ifdef SC_FWD
    i_occ:   assert ((~occ | seen) == 8'hFF);                                  // every occupied entry has been written (needs the restated bounds, which are ASSUMED in this mode)
`endif
`ifdef SC_EQ
    // ---- every guard: the harness's property is enabled exactly when the copy's is
    e_en_onehot: assert (en_h[0] == en_c[0]);
    e_en_bound0: assert (en_h[1] == en_c[1]);
    e_en_bound1: assert (en_h[2] == en_c[2]);
    e_en_tag0: assert (en_h[3] == en_c[3]);
    e_en_tag1: assert (en_h[4] == en_c[4]);
    e_en_last0: assert (en_h[5] == en_c[5]);
    e_en_last1: assert (en_h[6] == en_c[6]);
    e_en_busy0: assert (en_h[7] == en_c[7]);
    e_en_busy1: assert (en_h[8] == en_c[8]);
    e_en_quiet0: assert (en_h[9] == en_c[9]);
    e_en_quiet1: assert (en_h[10] == en_c[10]);
    e_en_ready1: assert (en_h[11] == en_c[11]);
    e_en_done0: assert (en_h[12] == en_c[12]);
    e_en_done1: assert (en_h[13] == en_c[13]);
    e_en_mode: assert (en_h[14] == en_c[14]);
    e_en_reset: assert (en_h[15] == en_c[15]);
    // ---- every condition: when enabled, the same truth value (the four that read the ghost queue: when the entry read has been written, or is not read)
    e_a_onehot: assert (!en_h[0] || a_h[0] == a_c[0]);
    e_a_bound0: assert (!en_h[1] || a_h[1] == a_c[1]);
    e_a_bound1: assert (!en_h[2] || a_h[2] == a_c[2]);
    e_a_tag0: assert (!en_h[3] || !(!fire[0] || cnt_h[2:0] == 3'd0 || srp[0]) || a_h[3] == a_c[3]);
    e_a_tag1: assert (!en_h[4] || !(!fire[1] || cnt_h[5:3] == 3'd0 || srp[1]) || a_h[4] == a_c[4]);
    e_a_last0: assert (!en_h[5] || !(!fire[0] || srp[0]) || a_h[5] == a_c[5]);
    e_a_last1: assert (!en_h[6] || !(!fire[1] || srp[1]) || a_h[6] == a_c[6]);
    e_a_busy0: assert (!en_h[7] || a_h[7] == a_c[7]);
    e_a_busy1: assert (!en_h[8] || a_h[8] == a_c[8]);
    e_a_quiet0: assert (!en_h[9] || a_h[9] == a_c[9]);
    e_a_quiet1: assert (!en_h[10] || a_h[10] == a_c[10]);
    e_a_ready1: assert (!en_h[11] || a_h[11] == a_c[11]);
    e_a_done0: assert (!en_h[12] || a_h[12] == a_c[12]);
    e_a_done1: assert (!en_h[13] || a_h[13] == a_c[13]);
    e_a_mode: assert (!en_h[14] || a_h[14] == a_c[14]);
    e_a_reset: assert (!en_h[15] || a_h[15] == a_c[15]);
    // ---- non-vacuity: each property can be enabled and VIOLATED, in both at once (reachable only where the engine's outputs are cut free)
    cv_onehot: cover (en_h[0] && !a_h[0] && en_c[0] && !a_c[0]);
    cv_bound0: cover (en_h[1] && !a_h[1] && en_c[1] && !a_c[1]);
    cv_bound1: cover (en_h[2] && !a_h[2] && en_c[2] && !a_c[2]);
    cv_tag0: cover (en_h[3] && !a_h[3] && en_c[3] && !a_c[3]);
    cv_tag1: cover (en_h[4] && !a_h[4] && en_c[4] && !a_c[4]);
    cv_last0: cover (en_h[5] && !a_h[5] && en_c[5] && !a_c[5]);
    cv_last1: cover (en_h[6] && !a_h[6] && en_c[6] && !a_c[6]);
    cv_busy0: cover (en_h[7] && !a_h[7] && en_c[7] && !a_c[7]);
    cv_busy1: cover (en_h[8] && !a_h[8] && en_c[8] && !a_c[8]);
    cv_quiet0: cover (en_h[9] && !a_h[9] && en_c[9] && !a_c[9]);
    cv_quiet1: cover (en_h[10] && !a_h[10] && en_c[10] && !a_c[10]);
    cv_ready1: cover (en_h[11] && !a_h[11] && en_c[11] && !a_c[11]);
    cv_done0: cover (en_h[12] && !a_h[12] && en_c[12] && !a_c[12]);
    cv_done1: cover (en_h[13] && !a_h[13] && en_c[13] && !a_c[13]);
    cv_mode: cover (en_h[14] && !a_h[14] && en_c[14] && !a_c[14]);
    cv_reset: cover (en_h[15] && !a_h[15] && en_c[15] && !a_c[15]);
    cm_tag0_pass: cover (en_h[3] && fire[0] && cnt_h[2:0] != 3'd0 && srp[0] && a_h[3] && a_c[3]);       // through the queue read, holding
    cm_tag0_fail: cover (en_h[3] && fire[0] && cnt_h[2:0] != 3'd0 && srp[0] && !a_h[3] && !a_c[3]);     // through the queue read, violated
    cm_tag1_pass: cover (en_h[4] && fire[1] && cnt_h[5:3] != 3'd0 && srp[1] && a_h[4] && a_c[4]);       // through the queue read, holding
    cm_tag1_fail: cover (en_h[4] && fire[1] && cnt_h[5:3] != 3'd0 && srp[1] && !a_h[4] && !a_c[4]);     // through the queue read, violated
    cm_last0_pass: cover (en_h[5] && fire[0] && cnt_h[2:0] != 3'd0 && srp[0] && a_h[5] && a_c[5]);       // through the queue read, holding
    cm_last0_fail: cover (en_h[5] && fire[0] && cnt_h[2:0] != 3'd0 && srp[0] && !a_h[5] && !a_c[5]);     // through the queue read, violated
    cm_last1_pass: cover (en_h[6] && fire[1] && cnt_h[5:3] != 3'd0 && srp[1] && a_h[6] && a_c[6]);       // through the queue read, holding
    cm_last1_fail: cover (en_h[6] && fire[1] && cnt_h[5:3] != 3'd0 && srp[1] && !a_h[6] && !a_c[6]);     // through the queue read, violated
`ifdef SC_CANARY
    p_canary: assert (!en_h[7] || a_h[7] == a_c[8]);                           // deliberately false: g_busy0 of the harness against g_busy1 of the copy. Must be FOUND
`endif
`endif
  end
endmodule
