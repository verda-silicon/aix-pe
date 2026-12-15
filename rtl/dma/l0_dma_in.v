// DMA-IN source controller and write engine of the banked L0 (PE-1.4 closure, docs/39: DMA contract version 3). EXPERIMENTAL.
// The synthesizable path from a direction-0 descriptor to the L1 read request, to the L0 writes and to the outcome. It replaces, on the
// version 3 path, two things of the earlier phases: the harness, which issued the L1 read request beside the descriptor, and the write
// engine rtl/dma/l0_dma.v (imported, untouched, still used with DMAC = 0), which wrote whole words and had no identifier.
//
//   descriptor (t_*)   the whole record: a run of `t_words` LOGICAL words of an L0 bank region (first word, 2^glg banks from bank g0: the
//                      mapping of rtl/dma/l0_dma.v), the valid bytes of the last word (`t_last`, 0 = all), the L1 byte address of the source
//                      and an identifier. Checked in the cycle it is offered; an illegal one is REFUSED (`t_err` with t_valid && t_ready, and
//                      a code): it is not stored, moves nothing and has no outcome. Codes (clause VA-2): 1 ZERO no words; 2 ALIGN the L1
//                      address is not a multiple of the word; 3 LAST more valid bytes than a word, or not a multiple of the mask granule;
//                      4 RANGE the L1 run is not inside the port's window [cfg_wlo, cfg_whi) of word addresses (33-bit arithmetic on the
//                      whole address, never wrapped); 5 DUPID the identifier is that of a descriptor whose outcome is not delivered;
//                      7 REGION the bank region is illegal or the run leaves L0. The lowest code that applies is reported.
//   table              DQ descriptors can be accepted and not yet reported. They are issued, written and reported in acceptance order.
//   L1 read request    (rq_*) one per descriptor, derived from the record: address, words, valid bytes of the last word. Issued only while
//                      the link is up, in order, at most OQ issued and not written completely (OQ = 1: one descriptor at a time; more:
//                      pipelined request generation). The L1 answers read requests in order with exactly their words (docs/31), so the
//                      words of the source stream belong to the issued descriptors in order, by count.
//                      If the L1 refuses a request (`rq_err`), the two sides disagree about the contract: `lk_err` (the link controller
//                      aborts the link) and the descriptor ends REFUSED-LATE.
//   source stream      (s_*, count / take) the output of the ingress buffer. A word is taken only into a free write lane.
//   write lanes        NWL lanes to the L0 interconnect, as rtl/dma/l0_dma.v. The last word of a descriptor is written under the byte mask
//                      of its valid bytes: the L0 bytes outside the transfer keep their contents (clause PW-3).
//   outcome            (c_*, ready / valid) one per accepted descriptor, in acceptance order: identifier and status 0 OK (its last word was
//                      granted by its bank: from the next cycle on a read returns the block), 1 ABORTED, 2 REFUSED-LATE. `d_valid` pulses
//                      in the cycle of the last grant of a descriptor that ends OK (the completion event of contract version 1, CP1).
//   abort              (synchronous, one cycle; the link controller: the L1 was reset, or a link error) every descriptor that is not yet
//                      finished ends ABORTED; write lanes that are not granted in that cycle are withdrawn; what was granted is committed
//                      and stays (clause OR-5). The outcomes are then delivered in order.
// The controller does not know what a region holds: that a transfer never overwrites an operand somebody still reads is the schedule's.
//
// PE-1.5d (docs/60 section 7; OWN = 1, EXPERIMENTAL; with OWN = 0, the default, the module is what it was at the tag pe1_4-closure): the descriptor
// carries a TOKEN (`t_tok`), presented with its one L1 read request (`rq_tok`). That request is the descriptor's AUTHORIZATION (clause DA-1). If the L1
// refuses it for ownership (`rq_den` beside `rq_err`), the descriptor ends DENIED, status 3: nothing was read, nothing is written, no other descriptor
// is touched and it is NOT a link error. Nothing of a descriptor has an effect before its request is accepted: the write engine starts only issued
// descriptors (clause DA-2).
module l0_dma_in #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter AWD = 8, parameter NWL = 4, parameter DQ = 4, parameter OQ = 1,
                   parameter LW = 16, parameter MASKG = 1, parameter IDW = 8, parameter WAW = 10,
                   parameter OWN = 0, parameter TKW = 1,
                   parameter MKW = WB / MASKG, parameter CW = $clog2(NWL + 1), parameter LBW = $clog2(WB + 1), parameter SBW = (WB > 1) ? $clog2(WB) : 1,
                   parameter DQW = (DQ > 1) ? $clog2(DQ) : 1, parameter NBL = (NB > 1) ? $clog2(NB) : 0) (
  input  wire clk, input wire rst_n,
  input  wire link_up, input wire lkab,
  input  wire [WAW:0] cfg_wlo, input wire [WAW:0] cfg_whi,
  input  wire t_valid, output wire t_ready, output wire t_err, output wire [2:0] t_code,
  input  wire [AWD-1:0] t_base, input wire [LW-1:0] t_words, input wire [LBW-1:0] t_last, input wire [3:0] t_glg, input wire [7:0] t_g0, input wire [31:0] t_l1, input wire [IDW-1:0] t_id,
  input  wire [TKW-1:0] t_tok, output wire [TKW-1:0] rq_tok, input wire rq_den,
  output wire rq_valid, input wire rq_ready, input wire rq_err, output wire [31:0] rq_addr, output wire [15:0] rq_words, output wire [LBW-1:0] rq_last,
  input  wire [CW-1:0] s_count, input wire [NWL*WB*8-1:0] s_data, output reg [CW-1:0] s_take,
  output wire [NWL-1:0] w_valid, output wire [NWL*AWD-1:0] w_addr, output wire [NWL*WB*8-1:0] w_data, output wire [NWL*MKW-1:0] w_mask, input wire [NWL-1:0] w_grant,
  output wire c_valid, input wire c_ready, output wire [IDW-1:0] c_id, output wire [1:0] c_status,
  output wire d_valid, output wire busy, output wire lk_err,
  // observation: descriptors accepted and not reported; issued and not written completely; words asked of the L1 and not yet taken from the stream
  output wire [DQW:0] o_out, output wire [DQW:0] o_iss, output reg [23:0] o_owed
);
  generate
    if (DQ < 1 || DQ > 64 || OQ < 1 || OQ > DQ ||      // DQ at most 64: `o_owed` (24 bits) then covers 64 descriptors of 65,535 words
        NWL < 1 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0 || (NB & (NB - 1)) != 0 || (1 << AWD) < NB * DEPTH || AWD > LW || LW > 16) begin : g_illegal PE_ILLEGAL_PARAMETERS_l0_dma_in u(); end
  endgenerate
  // ---------------------------------------------------------------- the table: [hd, wr) finished, [wr, is) issued, [is, tl) queued
  reg [AWD-1:0] qb [0:DQ-1]; reg [LW-1:0] qn [0:DQ-1]; reg [LBW-1:0] ql [0:DQ-1]; reg [3:0] qg [0:DQ-1]; reg [7:0] qo [0:DQ-1]; reg [31:0] qa [0:DQ-1]; reg [IDW-1:0] qi [0:DQ-1]; reg [1:0] qs [0:DQ-1];
  reg [TKW-1:0] qk [0:DQ-1];
  reg [DQW-1:0] hd, wr, is, tl; reg [DQW:0] n_tot, n_fin, n_iss;
  wire [DQW:0] n_que = n_tot - n_fin - n_iss;
  function [DQW-1:0] nxt; input [DQW-1:0] x; begin nxt = (x == DQ - 1) ? {DQW{1'b0}} : x + 1'b1; end endfunction
  // ---------------------------------------------------------------- validation at acceptance
  wire [31:0] t_w = t_l1 >> $clog2(WB);
  wire [32:0] t_lend = {1'b0, t_w} + {{(33-LW){1'b0}}, t_words};
  wire [LW:0] t_end = {1'b0, {(LW-AWD){1'b0}}, t_base} + {1'b0, t_words} - 1'b1;                                   // the last logical L0 word
  wire v_zero = (t_words == {LW{1'b0}});
  wire v_align = (WB > 1) && (t_l1[SBW-1:0] != {SBW{1'b0}});
  wire v_last = ({{(32-LBW){1'b0}}, t_last} > WB) || (MASKG > 1 && (t_last % MASKG) != 0);
  wire v_range = ({1'b0, t_w} < {{(32-WAW){1'b0}}, cfg_wlo}) || (t_lend > {{(32-WAW){1'b0}}, cfg_whi});
  wire v_region = (t_glg > NBL) || ({1'b0, t_g0} + (9'd1 << t_glg) > NB) || ((t_end >> t_glg) >= DEPTH);
  reg v_dup; integer vd; reg [DQW-1:0] vx;
  always @* begin
    v_dup = 1'b0; vx = hd;
    for (vd = 0; vd < DQ; vd = vd + 1) begin if (vd < n_tot && qi[vx] == t_id) v_dup = 1'b1; vx = nxt(vx); end
  end
  wire t_bad = v_zero || v_align || v_last || v_range || v_dup || v_region;
  assign t_code = v_zero ? 3'd1 : v_align ? 3'd2 : v_last ? 3'd3 : v_range ? 3'd4 : v_dup ? 3'd5 : v_region ? 3'd7 : 3'd0;
  assign t_ready = rst_n && link_up && !lkab && (n_tot != DQ);      // not in the cycle of an abort: a descriptor taken then would be neither stored nor reported (found by the protocol scenarios of the closure)
  assign t_err = t_valid && t_ready && t_bad;
  wire push = t_valid && t_ready && !t_bad && !lkab;
  // ---------------------------------------------------------------- the L1 read request of the next queued descriptor
  assign rq_valid = rst_n && link_up && !lkab && (n_que != 0) && (n_iss < OQ);
  assign rq_addr = qa[is]; assign rq_words = {{(16-LW){1'b0}}, qn[is]}; assign rq_last = ql[is];
  wire issue = rq_valid && rq_ready;
  wire den = (OWN != 0) && rq_den;                       // refused for ownership: DENIED, not a link error
  assign lk_err = issue && rq_err && !den;
  assign rq_tok = qk[is];
  // ---------------------------------------------------------------- the descriptor being written and the lanes
  reg act; reg [AWD-1:0] cur; reg [LW-1:0] left; reg [3:0] glg; reg [7:0] g0; reg [LBW-1:0] lastb;
  reg [NWL-1:0] lv; reg [AWD-1:0] la [0:NWL-1]; reg [WB*8-1:0] ld [0:NWL-1]; reg [MKW-1:0] lm [0:NWL-1];
  wire [NWL-1:0] free = ~lv | w_grant;
  function [AWD-1:0] phys; input [AWD-1:0] u; input [3:0] g; input [7:0] o;
    begin phys = ((u >> g) * NB) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  integer l, k, nf, x;
  reg [NWL-1:0] fill; reg [31:0] kof [0:NWL-1]; reg [MKW-1:0] pm;
  always @* begin
    nf = 0;
    for (l = 0; l < NWL; l = l + 1) nf = nf + (free[l] ? 1 : 0);
    s_take = 0;
    if (act && !lkab) begin
      s_take = (s_count < nf) ? s_count : nf[CW-1:0];
      if ({{(LW-CW){1'b0}}, s_take} > left) s_take = left[CW-1:0];
    end
    k = 0; fill = {NWL{1'b0}};
    for (l = 0; l < NWL; l = l + 1) begin
      kof[l] = k;
      if (free[l] && k < s_take) begin fill[l] = 1'b1; k = k + 1; end
    end
    for (x = 0; x < MKW; x = x + 1) pm[x] = (lastb == {LBW{1'b0}}) || (x * MASKG < lastb);      // the mask of the descriptor's last word
  end
  wire done_now = act && (left == {LW{1'b0}}) && ((lv & ~w_grant) == {NWL{1'b0}});
  // the next issued descriptor starts when none is being written, or in the cycle the one before finishes; one that was refused late is finished at once
  wire [DQW-1:0] wr_n = done_now ? nxt(wr) : wr;
  wire [DQW:0] iss_n = n_iss - (done_now ? 1'b1 : 1'b0);
  wire start = (!act || done_now) && (iss_n != 0) && !lkab;
  wire skip = start && (qs[wr_n] != 2'd0);
  assign d_valid = done_now;
  assign busy = act || (n_tot != n_fin);
  assign c_valid = rst_n && (n_fin != 0); assign c_id = qi[hd]; assign c_status = qs[hd];
  wire pop = c_valid && c_ready;
  assign o_out = n_tot; assign o_iss = n_iss;
  integer i, e; reg [DQW-1:0] ex;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    hd <= {DQW{1'b0}}; wr <= {DQW{1'b0}}; is <= {DQW{1'b0}}; tl <= {DQW{1'b0}}; n_tot <= {(DQW+1){1'b0}}; n_fin <= {(DQW+1){1'b0}}; n_iss <= {(DQW+1){1'b0}};
    act <= 1'b0; cur <= {AWD{1'b0}}; left <= {LW{1'b0}}; glg <= 4'd0; g0 <= 8'd0; lastb <= {LBW{1'b0}}; lv <= {NWL{1'b0}}; o_owed <= 24'd0;
  end else if (lkab) begin
    // every descriptor that is not finished ends ABORTED (one that was refused late keeps that status; one whose last word is granted in this very cycle
    // is complete and ends OK); lanes not granted in this cycle are withdrawn
    ex = wr;
    for (e = 0; e < DQ; e = e + 1) begin if (e < n_tot - n_fin && qs[ex] == 2'd0 && !(e == 0 && done_now)) qs[ex] <= 2'd1; ex = nxt(ex); end
    wr <= tl; is <= tl; n_fin <= n_tot - (pop ? 1'b1 : 1'b0); n_tot <= n_tot - (pop ? 1'b1 : 1'b0); n_iss <= {(DQW+1){1'b0}};
    if (pop) hd <= nxt(hd);
    act <= 1'b0; left <= {LW{1'b0}}; lv <= {NWL{1'b0}}; o_owed <= 24'd0;
  end else begin
    if (push) begin
      qb[tl] <= t_base; qn[tl] <= t_words; ql[tl] <= t_last; qg[tl] <= t_glg; qo[tl] <= t_g0; qa[tl] <= t_l1; qi[tl] <= t_id; qs[tl] <= 2'd0; qk[tl] <= t_tok;
      tl <= nxt(tl);
    end
    if (issue) begin is <= nxt(is); if (rq_err) qs[is] <= den ? 2'd3 : 2'd2; end
    if (pop) hd <= nxt(hd);
    n_tot <= n_tot + (push ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
    n_fin <= n_fin + ((done_now || skip) ? 1'b1 : 1'b0) + ((done_now && skip) ? 1'b1 : 1'b0) - (pop ? 1'b1 : 1'b0);
    n_iss <= n_iss + (issue ? 1'b1 : 1'b0) - (done_now ? 1'b1 : 1'b0) - (skip ? 1'b1 : 1'b0);
    o_owed <= o_owed + ((issue && !rq_err) ? {8'd0, rq_words} : 24'd0) - {{(24-CW){1'b0}}, s_take};
    if (skip) begin wr <= nxt(wr_n); act <= 1'b0; end
    else if (start) begin
      wr <= wr_n; act <= 1'b1; cur <= qb[wr_n]; left <= qn[wr_n]; glg <= qg[wr_n]; g0 <= qo[wr_n]; lastb <= ql[wr_n];
    end else if (done_now) begin wr <= wr_n; act <= 1'b0; end
    else if (act) begin cur <= cur + s_take; left <= left - s_take; end
    for (i = 0; i < NWL; i = i + 1) begin
      if (fill[i]) begin
        lv[i] <= 1'b1; la[i] <= phys(cur + kof[i][AWD-1:0], glg, g0); ld[i] <= s_data[kof[i]*WB*8 +: WB*8];
        lm[i] <= ({{(32-LW){1'b0}}, left} == kof[i] + 32'd1) ? pm : {MKW{1'b1}};      // word kof[i] of this cycle is the last of the descriptor when exactly that many are left
      end else if (w_grant[i]) lv[i] <= 1'b0;
    end
  end
`ifdef FORMAL_DMAI
  // PE-1.4 closure (formal/pe1_4c.py, group dmain). An inductive invariant of this module with every input free (descriptors, the L1's ready and refusal,
  // the source stream, the bank grants, the link state and aborts, the issuer taking outcomes or not).
  //   I1  the table: the three regions [hd, wr) finished, [wr, is) issued, [is, tl) queued are consistent with their counts; never more than DQ descriptors
  //       accepted and not reported, never more than OQ issued and not written
  //   I2  the identifiers of the descriptors accepted and not reported are pairwise distinct (live transaction identity uniqueness, clause ID-2)
  //   I3  conservation (clause IN-4): the words asked of the L1 and not yet taken from the stream are exactly the words left of the descriptor being written
  //       plus the words of the descriptors issued after it; an abort leaves none
  //   I4  a descriptor is being written only if it is the oldest issued one and was not refused; without one no lane holds a word; every stored
  //       descriptor has words; completion (d_valid) only with nothing left of the descriptor and no lane ungranted
  integer f, g; reg [DQW-1:0] fx, fy; reg [23:0] f_sum; reg [DQW:0] f_k;
  always @* if (rst_n) begin
    assert (hd < DQ && wr < DQ && is < DQ && tl < DQ);                                                                              // I1
    assert (n_tot <= DQ);                                                                                                           // (the sums below in 8 bits: the counters have just the bits they need)
    assert ({4'd0, n_fin} + {4'd0, n_iss} <= {4'd0, n_tot});
    assert (n_iss <= OQ);
    assert ((({4'd0, hd} + {4'd0, n_fin}) % DQ) == {4'd0, wr});
    assert ((({4'd0, wr} + {4'd0, n_iss}) % DQ) == {4'd0, is});
    assert ((({4'd0, hd} + {4'd0, n_tot}) % DQ) == {4'd0, tl});
    fx = hd;                                                                                                                         // I2
    for (f = 0; f < DQ; f = f + 1) begin
      fy = nxt(fx);
      for (g = f + 1; g < DQ; g = g + 1) begin if (g < n_tot) assert (qi[fx] != qi[fy]); fy = nxt(fy); end
      if (f < n_tot) assert (qn[fx] != {LW{1'b0}});
      fx = nxt(fx);
    end
    f_sum = act ? {{(24-LW){1'b0}}, left} : 24'd0; fx = act ? nxt(wr) : wr; f_k = n_iss - (act ? 1'b1 : 1'b0);                         // I3
    for (f = 0; f < DQ; f = f + 1) begin if (f < f_k && qs[fx] == 2'd0) f_sum = f_sum + {{(24-LW){1'b0}}, qn[fx]}; fx = nxt(fx); end
    assert (o_owed == f_sum);
    assert (!act || (n_iss != 0 && qs[wr] == 2'd0 && left <= qn[wr]));                                                               // I4
    assert (act || lv == {NWL{1'b0}});
    fx = hd;
    for (f = 0; f < DQ; f = f + 1) begin if (f >= {4'd0, n_fin} + {4'd0, n_iss} && f < n_tot) assert (qs[fx] == 2'd0); fx = nxt(fx); end          // a queued descriptor has no status yet
    assert (!d_valid || (act && left == {LW{1'b0}}));
    assert (!c_valid || n_fin != 0);
    // reachability (cover runs): the table full; the issue limit reached; an abort with a descriptor being written and others issued; a descriptor that
    // completes in the cycle of an abort; one that completes while the next starts; a late refusal; a partial last word; outcomes of each status
    cover (n_tot == DQ);
    if (OQ > 1) begin cover (n_iss == OQ); cover (lkab && act && n_iss > 1); cover (done_now && start && !skip); end      // need two descriptors issued
    cover (lkab && done_now);
    cover (skip);
    cover (|fill && lastb != {LBW{1'b0}} && left == {{(LW-1){1'b0}}, 1'b1});
    cover (c_valid && c_ready && c_status == 2'd0); cover (c_valid && c_ready && c_status == 2'd1); cover (c_valid && c_ready && c_status == 2'd2);
    cover (t_err && t_code == 3'd5); cover (t_err && t_code == 3'd7); cover (t_err && t_code == 3'd4);
    cover (n_fin == DQ && !c_ready);
  end
`endif
  genvar gl;
  generate
    for (gl = 0; gl < NWL; gl = gl + 1) begin : g_lane
      assign w_valid[gl] = lv[gl];
      assign w_addr[gl*AWD +: AWD] = la[gl];
      assign w_data[gl*WB*8 +: WB*8] = ld[gl];
      assign w_mask[gl*MKW +: MKW] = lm[gl];
    end
  endgenerate
endmodule
