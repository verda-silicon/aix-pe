// Write channel of one L1 port (PE-1.4, docs/30): write requests and a word stream in, commits to the banks, acknowledgments out.
// EXPERIMENTAL.
//
//   write request (wq_*, ready / valid; ready depends on registered state only): byte address (a multiple of WB), words, valid bytes of
//   the last word (0 = all), identifier, epoch. At most min(WQ, cfg_wmax) requests are accepted and not yet acknowledged.
//   stream (eg_*, count / take): the channel takes at most min(NO, cfg_ew) words per cycle, never more than offered, than the free
//   places of its receive FIFO (WF words) or than the accepted requests still expect (a word is taken only if it can be held until
//   it is committed: clause C-3; a request accepted in a cycle counts from the next cycle on).
//   The words belong to the requests in acceptance order, by count. They go to the NLW write lanes in stream order (stream word n to
//   lane n mod NLW, one request at a time); a lane holds its word until its bank grants the write. `lw_first` names the lane that
//   can hold the oldest word, so that the interconnect writes two words of this channel for one bank oldest first.
//   acknowledgment (k_*): one cycle, for the oldest request only, when all its words are written to the banks (from that cycle on a
//   read request returns them); identifier and epoch are the request's (clauses O-3 (a), E-3, T-1, T-2, I-1, I-3).
//   A request with no words is acknowledged in its turn and writes nothing; it, an address that is not a multiple of WB and a count
//   of valid bytes that is not a multiple of MASKG (rounded up to one) raise `st_illegal` (sticky). Addresses wrap at the capacity.
//   Port contract version 2 (docs/39; l1_top with CV = 2): requests reach this module only through rtl/l1/l1_guard.v, which refuses the illegal ones, and
//   `flush` (synchronous, level) empties the channel: no request is accepted, no word is taken, nothing is acknowledged, the receive FIFO and the request
//   queue are emptied and every lane that is not granted in the first cycle of the flush is withdrawn (a lane granted in that cycle is written: its word
//   is committed and stays). With `flush` low for ever the channel is exactly that of version 1.
module l1_wr #(parameter WB = 8, parameter NO = 4, parameter NLW = 4, parameter WQ = 4, parameter WF = 16, parameter AW = 10, parameter MASKG = 1,
               parameter OW = $clog2(NO + 1), parameter LBW = $clog2(WB + 1), parameter MKW = WB / MASKG, parameter FWW = (NLW > 1) ? $clog2(NLW) : 1,
               parameter QPW = (WQ > 1) ? $clog2(WQ) : 1, parameter FPW = (WF > 1) ? $clog2(WF) : 1, parameter SBW = (WB > 1) ? $clog2(WB) : 1) (
  input  wire clk, input wire rst_n, input wire flush,
  input  wire [OW-1:0] cfg_ew, input wire [7:0] cfg_wmax,
  input  wire wq_valid, output wire wq_ready, input wire [31:0] wq_addr, input wire [15:0] wq_words, input wire [LBW-1:0] wq_last, input wire [7:0] wq_id, input wire [1:0] wq_epoch,
  input  wire [OW-1:0] eg_count, input wire [NO*WB*8-1:0] eg_data, output wire [OW-1:0] eg_take,
  output wire k_valid, output wire [7:0] k_id, output wire [1:0] k_epoch,
  output wire [NLW-1:0] lw_valid, output reg [NLW*AW-1:0] lw_addr, output reg [NLW*WB*8-1:0] lw_data, output reg [NLW*MKW-1:0] lw_mask, output wire [FWW-1:0] lw_first,
  input  wire [NLW-1:0] lw_grant,
  // observation: requests outstanding, FIFO level; words offered and not taken because the FIFO is full / no accepted request expects them;
  // a lane waits for its bank; sticky illegal-request flag
  output wire [7:0] o_wout, output wire [FPW:0] o_fifo, output wire es_fifo, output wire es_nohdr, output wire o_warb, output reg st_illegal
);
  generate
    // WQ at most 32: `exw`, the words the accepted requests still expect, has 21 bits, and 32 requests of 65,535 words are the most it holds (parameter-safety
    // review of the closure, plan section 3.3; before it the limit here was 128, which the counter did not cover)
    if (WF < 2 || WF < NO || WF < NLW || (WF & (WF - 1)) != 0 || WQ < 1 || WQ > 32 || NLW < 1 || (NLW & (NLW - 1)) != 0 || NO < 1 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0)
      begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_wr u(); end
  endgenerate
  // ---- requests accepted and not acknowledged; q_rem: words of the request not yet written to a bank
  reg [AW-1:0] qa [0:WQ-1]; reg [15:0] qn [0:WQ-1]; reg [LBW-1:0] ql [0:WQ-1]; reg [7:0] qi [0:WQ-1]; reg [1:0] qe [0:WQ-1]; reg [16:0] q_rem [0:WQ-1];
  reg [QPW-1:0] qh, qt, de;                           // oldest not acknowledged; next free; the request whose words go to the lanes
  reg [7:0] wc; reg [QPW:0] dn;                       // accepted and not acknowledged; accepted and not completely on the lanes
  reg [15:0] d_off;                                   // words of request `de` already given to lanes
  reg [20:0] exw;                                     // words the accepted requests still expect from the stream
  assign wq_ready = rst_n && !flush && (wc < WQ) && (wc < cfg_wmax);
  assign o_wout = wc;
  wire acc = wq_valid && wq_ready;
  wire [31:0] wq_w = wq_addr >> $clog2(WB);
  // ---- receive FIFO
  reg [WB*8-1:0] fd [0:WF-1]; reg [FPW-1:0] fh, ft; reg [FPW:0] fc;
  wire [FPW:0] room = WF - fc;
  reg [OW-1:0] et;
  always @* begin
    et = eg_count;
    if (et > cfg_ew) et = cfg_ew;
    if (et > NO) et = NO;
    if ({{(FPW+1){1'b0}}, et} > {{(OW){1'b0}}, room}) et = room[OW-1:0];
    if ({{21{1'b0}}, et} > {{(OW){1'b0}}, exw}) et = exw[OW-1:0];
    if (!rst_n || flush) et = {OW{1'b0}};
  end
  assign eg_take = et;
  assign o_fifo = fc;
  assign es_fifo = (eg_count != 0) && (room == 0);
  assign es_nohdr = (eg_count != 0) && (room != 0) && (exw == 21'd0);
  // ---- write lanes
  reg [NLW-1:0] l_v; reg [AW-1:0] l_a [0:NLW-1]; reg [WB*8-1:0] l_d [0:NLW-1]; reg [MKW-1:0] l_m [0:NLW-1]; reg [QPW-1:0] l_e [0:NLW-1];
  reg [FWW-1:0] dl;                                   // the lane of the next stream word
  assign lw_valid = l_v; assign lw_first = dl; assign o_warb = |(l_v & ~lw_grant);
  integer a;
  always @* for (a = 0; a < NLW; a = a + 1) begin lw_addr[a*AW +: AW] = l_a[a]; lw_data[a*WB*8 +: WB*8] = l_d[a]; lw_mask[a*MKW +: MKW] = l_m[a]; end
  wire [NLW-1:0] l_free = ~l_v | lw_grant;
  // words of request `de` that go to lanes in this cycle: the longest run of free lanes from `dl` on, within the FIFO level and the request
  wire [16:0] d_left = {1'b0, qn[de]} - {1'b0, d_off};
  reg [FWW:0] kd; reg run; integer i; reg [FWW-1:0] li;
  always @* begin
    kd = {(FWW+1){1'b0}}; run = (dn != 0);
    for (i = 0; i < NLW; i = i + 1) begin
      li = dl + i;
      if (run && l_free[(NLW == 1) ? 0 : li] && (i < fc) && (i < d_left)) kd = kd + 1'b1; else run = 1'b0;
    end
  end
  wire d_end = (dn != 0) && ({1'b0, d_off} + kd == {1'b0, qn[de]});      // the request is completely on the lanes after this cycle
  // ---- acknowledgment of the oldest request
  assign k_valid = rst_n && !flush && (wc != 8'd0) && (q_rem[qh] == 17'd0);
  assign k_id = qi[qh]; assign k_epoch = qe[qh];
  // ---- state
  integer k, e, x; reg [FWW-1:0] ix; reg [FWW:0] pos; reg [16:0] woff; reg [16:0] dec; reg [LBW-1:0] lb; reg [MKW-1:0] mk;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; de <= {QPW{1'b0}}; wc <= 8'd0; dn <= {(QPW+1){1'b0}}; d_off <= 16'd0; exw <= 21'd0;
    fh <= {FPW{1'b0}}; ft <= {FPW{1'b0}}; fc <= {(FPW+1){1'b0}}; l_v <= {NLW{1'b0}}; dl <= {FWW{1'b0}}; st_illegal <= 1'b0;
    for (e = 0; e < WQ; e = e + 1) q_rem[e] <= 17'd0;
  end else begin
    // a new request
    if (acc) begin
      qa[qt] <= wq_w[AW-1:0]; qn[qt] <= wq_words; ql[qt] <= wq_last; qi[qt] <= wq_id; qe[qt] <= wq_epoch;
      qt <= (qt == WQ - 1) ? {QPW{1'b0}} : qt + 1'b1;
      if (wq_words == 16'd0 || (WB > 1 && wq_addr[SBW-1:0] != {SBW{1'b0}}) || (MASKG > 1 && (wq_last % MASKG) != 0)) st_illegal <= 1'b1;
    end
    // words from the stream into the FIFO
    for (k = 0; k < NO; k = k + 1) if (k < et) fd[ft + k[FPW-1:0]] <= eg_data[k*WB*8 +: WB*8];
    ft <= ft + et; fh <= fh + kd; fc <= fc + et - kd;
    exw <= exw + (acc ? {5'd0, wq_words} : 21'd0) - et;
    // lanes: a granted lane is free; the next words of request `de` go to the free lanes in stream order
    for (k = 0; k < NLW; k = k + 1) begin
      ix = k; pos = (NLW == 1) ? {(FWW+1){1'b0}} : {1'b0, ix - dl};      // the stream word lane k would get: (k - dl) mod NLW words after the next one
      if (pos < kd) begin
        woff = {1'b0, d_off} + pos[FWW-1:0];
        l_v[k] <= 1'b1; l_a[k] <= qa[de] + woff; l_d[k] <= fd[fh + pos[FWW-1:0]]; l_e[k] <= de;
        lb = ql[de];
        for (x = 0; x < MKW; x = x + 1) mk[x] = !(woff == {1'b0, qn[de]} - 17'd1 && lb != {LBW{1'b0}}) || (x * MASKG < lb);
        l_m[k] <= mk;
      end else if (lw_grant[k]) l_v[k] <= 1'b0;
    end
    dl <= (NLW == 1) ? {FWW{1'b0}} : dl + kd[FWW-1:0];
    if (d_end) begin de <= (de == WQ - 1) ? {QPW{1'b0}} : de + 1'b1; d_off <= 16'd0; end else d_off <= d_off + kd;
    dn <= dn + (acc ? 1'b1 : 1'b0) - (d_end ? 1'b1 : 1'b0);
    // words written to a bank; the acknowledgment
    for (e = 0; e < WQ; e = e + 1) begin
      dec = 17'd0;
      for (k = 0; k < NLW; k = k + 1) if (l_v[k] && lw_grant[k] && l_e[k] == e) dec = dec + 17'd1;
      if (acc && qt == e) q_rem[e] <= {1'b0, wq_words}; else q_rem[e] <= q_rem[e] - dec;
    end
    if (k_valid) qh <= (qh == WQ - 1) ? {QPW{1'b0}} : qh + 1'b1;
    wc <= wc + (acc ? 8'd1 : 8'd0) - (k_valid ? 8'd1 : 8'd0);
    if (flush) begin      // version 2: the state after a reset (st_illegal stays: it is a diagnostic)
      qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; de <= {QPW{1'b0}}; wc <= 8'd0; dn <= {(QPW+1){1'b0}}; d_off <= 16'd0; exw <= 21'd0;
      fh <= {FPW{1'b0}}; ft <= {FPW{1'b0}}; fc <= {(FPW+1){1'b0}}; l_v <= {NLW{1'b0}}; dl <= {FWW{1'b0}};
      for (e = 0; e < WQ; e = e + 1) q_rem[e] <= 17'd0;
    end
  end
`ifdef FORMAL_L1
  // Requirements F3 to F5 (formal/pe1_4.py), as an inductive invariant of this module with every input free (requests, the stream, the grants):
  //   the FIFO never overflows and its pointers agree with its level; the words the requests still expect plus the words in the FIFO are the words not yet
  //   given to a lane; a request's count of unwritten words is its words not yet on a lane plus the lanes that hold one of its words. An acknowledgment
  //   (count zero, oldest request) is therefore given only when every word of the request has been granted its bank write, and one per request.
  integer f, g; reg [23:0] f_sum; reg [QPW-1:0] f_e; reg [QPW:0] f_nd; reg [23:0] f_un; reg [7:0] f_ln; reg [QPW:0] f_ix;
  always @* if (rst_n) begin
    assert (fc <= WF && ((fh + fc[FPW-1:0]) & (WF - 1)) == ft);
    assert (qh < WQ && qt < WQ && de < WQ && wc <= WQ && {{(8-QPW-1){1'b0}}, dn} <= wc && ((qh + wc) % WQ) == qt && ((de + dn) % WQ) == qt);
    assert (NLW == 1 ? dl == 0 : 1'b1);
    if (dn != 0) assert (d_off <= qn[de] && (d_off < qn[de] || qn[de] == 16'd0)); else assert (d_off == 16'd0);
    f_sum = 24'd0;
    for (f = 0; f < WQ; f = f + 1) if (f < dn) f_sum = f_sum + qn[(de + f) % WQ];
    assert ({3'd0, exw} + fc + d_off == f_sum);
    f_nd = wc - dn;                                                   // requests completely on the lanes or written, from the oldest on
    for (f = 0; f < WQ; f = f + 1) if (f < wc) begin
      f_e = (qh + f) % WQ;
      f_un = (f < f_nd) ? 24'd0 : (f == f_nd) ? {8'd0, qn[f_e]} - {8'd0, d_off} : {8'd0, qn[f_e]};
      f_ln = 8'd0;
      for (g = 0; g < NLW; g = g + 1) if (l_v[g] && l_e[g] == f_e) f_ln = f_ln + 8'd1;
      assert ({7'd0, q_rem[f_e]} == f_un + f_ln);
    end
    for (g = 0; g < NLW; g = g + 1) if (l_v[g]) begin                  // a lane holds a word of a request that is outstanding and has given words to lanes
      assert (l_e[g] < WQ);
      f_ix = (l_e[g] + WQ - qh) % WQ;
      assert (f_ix < f_nd || (f_ix == f_nd && dn != 0 && d_off != 16'd0));
      // S1 (PE-1.5 stage f.2, docs/81 section 6): the word address a lane asks for lies in the range of the request it belongs to, which is accepted and not
      // acknowledged (the lines above). So a bank write of this channel is always a write of an outstanding request of this channel, inside that request's range
      assert ({{(17-AW){1'b0}}, l_a[g] - qa[l_e[g]]} < {1'b0, qn[l_e[g]]});
    end
  end
`ifdef FORMAL_WR_SVC
  // PE-1.5 stage f.3 (docs/86 section 5, step 3 (a); formal/pe1_5d.py, group l1svc): the write channel's SERVICE GUARANTEE, by induction, this module alone, every
  // input free. ASSUMED, and that is all: a lane that asks is granted within SG cycles (L-grant(SG); shown of the interconnect's round robin with this channel:
  // formal/pe1_5d/lane_wait_fv.sv, SG = NLW x NC - 1). Outside a flush:
  //   V1  a stream word that is offered and expected (an accepted request still expects words) and can be taken as far as the limits go, is taken within SG + 1
  //       cycles: while it is not, the FIFO is full and the lane of the oldest word waits
  //   V2  once the oldest request has received all its words, it is acknowledged within (SG + 2) WF + SG + 1 cycles: a potential (SG + 2) x (its words still in
  //       the FIFO) + (the longest remaining wait of a lane that holds one of its words) falls in every cycle. A finite bound; tightness is not claimed
  localparam SG = `FORMAL_WR_SVC;
  reg [7:0] v_w [0:NLW-1]; reg [11:0] v_tk, v_tf; integer vv; reg [11:0] v_m, v_rf;
  wire [QPW:0] v_nd = wc[QPW:0] - dn;                                                       // requests completely on the lanes or written, from the oldest on
  wire v_cmp = (wc != 8'd0) && (v_nd != 0 || {{(17-FPW-1){1'b0}}, fc} >= d_left);          // the oldest request has received all its words
  wire v_want = (eg_count != 0) && (cfg_ew != 0) && (exw != 21'd0);
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (vv = 0; vv < NLW; vv = vv + 1) v_w[vv] <= 8'd0; v_tk <= 12'd0; v_tf <= 12'd0; end else begin
    for (vv = 0; vv < NLW; vv = vv + 1) v_w[vv] <= (l_v[vv] && !lw_grant[vv] && !flush) ? v_w[vv] + 8'd1 : 8'd0;
    v_tf <= (!flush && v_want && et == 0) ? v_tf + 12'd1 : 12'd0;
    v_tk <= (!flush && v_cmp && !k_valid) ? v_tk + 12'd1 : 12'd0;
  end
  always @* if (rst_n) begin
    for (vv = 0; vv < NLW; vv = vv + 1) assume (v_w[vv] <= SG);                                 // L-grant(SG)
    // L-nonzero, ASSUMED of the port's guard (its G1; docs/39 code 1): no request of zero words reaches this channel. (This module alone accepts one and gives
    // it a turn of one cycle without a word, in which a full FIFO does not move: found by the first run of this lemma.) With it: no outstanding request is empty
    if (acc) assume (wq_words != 16'd0);
    for (vv = 0; vv < WQ; vv = vv + 1) if (vv < wc) assert (qn[(qh + vv) % WQ] != 16'd0);
    if (!flush) begin
      // V1
      // (v_tf: the stalled cycles BEFORE this one. A stall that goes on means that no word left the FIFO in the cycle before: the lane of the oldest word was
      // held and not granted; so the stall is at most that lane's wait, and with L-grant at most SG + 1 cycles in all)
      if (v_want && et == 0) begin assert (room == 0); assert (v_tf == 12'd0 || (l_v[dl] && {4'd0, v_w[dl]} >= v_tf)); end
      // V2
      v_m = 12'd0; for (vv = 0; vv < NLW; vv = vv + 1) if (l_v[vv] && l_e[vv] == qh && (SG + 1 - v_w[vv]) > v_m) v_m = SG + 1 - v_w[vv];
      v_rf = (v_nd == 0) ? d_left[11:0] : 12'd0;
      if (v_cmp) assert (v_tk + (SG + 2) * v_rf + v_m <= (SG + 2) * WF + SG + 1);
      cover (v_cmp && v_tk == SG + 2); cover (v_tf == SG); cover (k_valid && v_tk != 0);
    end
  end
`endif
`endif
endmodule
