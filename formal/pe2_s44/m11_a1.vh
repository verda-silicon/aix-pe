// PE-2 Stage 4.4 (docs/291, docs/287 section 1.5): STUTTER LEMMA A-1 of M-11 part A, included into the instrumented copy of E2 by tools/pe2_s44_formal.py (g44 models).
// In a cycle in which partition p offers a row that is NOT accepted (out_valid[p] && !out_ready[p]) and p has no accepted or attempted action of its own in that cycle
// (no start accepted, no configuration action of p accepted, no acknowledgment presented, no abort, no launch, no mode flush), the following of p are unchanged in the
// next cycle: staging (pv, ppos, pk, pm, pn), product state, accepted and declared K (pka, pkt), p's references (rra, rrb), p's snapshots (sea, seb of p's two slots) and
// p's drain pointer. EXCLUDED from the frame (they may move in such a cycle): the head feeder (hk, hv), the slot countdowns and final-row counters (scd, sel), the row
// chains and cells (enabled cycles), the operand buffers and block maxima (loader writes, an upstream obligation), the ownership bits, the arbiter pointer, everything of
// the other partition. Verification only: reads E2's signals, drives nothing.
`ifdef S44_A1
  genvar s44a;
  generate for (s44a = 0; s44a < 2; s44a = s44a + 1) begin : s44_a1p
    wire still = out_valid[s44a] && !out_ready[s44a] && !acc[s44a] && !(cf_ok && cf_part == s44a) && !ack[s44a] && !abort[s44a] && !launch_ok[s44a] && !launch_bad[s44a] && !mode_flush;
    reg [8*R-1:0] ra; reg [8*C-1:0] rb; reg [16*R-1:0] sa; reg [16*C-1:0] sb; integer s44i;
    always @* begin
      for (s44i = 0; s44i < R; s44i = s44i + 1) begin ra[8*s44i +: 8] = rra[s44a*R + s44i]; sa[8*s44i +: 8] = sea[{s44a[0], 1'b0}*R + s44i]; sa[8*(R + s44i) +: 8] = sea[{s44a[0], 1'b1}*R + s44i]; end
      for (s44i = 0; s44i < C; s44i = s44i + 1) begin rb[8*s44i +: 8] = rrb[s44a*C + s44i]; sb[8*s44i +: 8] = seb[{s44a[0], 1'b0}*C + s44i]; sb[8*(C + s44i) +: 8] = seb[{s44a[0], 1'b1}*C + s44i]; end
    end
    always @(posedge clk) if (rst_n && s4_live && $past(rst_n)) begin
      if ($past(still)) begin
        assert ({pv[s44a], ppos[2*s44a +: 2], pk[s44a], pm[s44a], pn[s44a]} == $past({pv[s44a], ppos[2*s44a +: 2], pk[s44a], pm[s44a], pn[s44a]}));   // [a1_stg]
        assert (pst[2*s44a +: 2] == $past(pst[2*s44a +: 2]));                                                                 // [a1_pst]
        assert (pka[s44a] == $past(pka[s44a]));                                                                               // [a1_pka]
        assert (pkt[s44a] == $past(pkt[s44a]));                                                                               // [a1_pkt]
        assert (ra == $past(ra));                                                                                             // [a1_rra]
        assert (rb == $past(rb));                                                                                             // [a1_rrb]
        assert (sa == $past(sa));                                                                                             // [a1_sea]
        assert (sb == $past(sb));                                                                                             // [a1_seb]
        assert (dr[s44a] == $past(dr[s44a]));                                                                                 // [a1_dr]
      end
      cover ($past(still) && $past(sv[{s44a[0], dsl[s44a]}]));                                                                // [c_a1]: an offered row waits for its consumer
    end
`ifdef S44_CANARY
    if (s44a == 0) begin : cy                                                                                                 // one control line (partition 0)
      always @(posedge clk) if (rst_n && s4_live && $past(rst_n))
        if ($past(out_valid[0] && !out_ready[0] && !acc[0] && !launch_ok[0] && !launch_bad[0])) assert (pv[0] == $past(pv[0]));   // deliberately false: the abort exclusion dropped  // [p_canary44]
    end
`endif
  end endgenerate
`endif
