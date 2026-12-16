// Read channel of one L1 port, LANE-BANKED store (PE-1.4 closure, optimisation package O1; docs/43). EXPERIMENTAL ALTERNATIVE of rtl/l1/l1_rd.v:
// the same ports, the same contract (docs/31, docs/39), another organisation of the store. rtl/l1/l1_rd.v is the reference and the default;
// this file is selected by l1_top with ORG = 1 and selects nothing.
//
//   The reference keeps the words in ONE store addressed by stream position: every response can go to any place and every link position can come
//   from any place, which is a multiplexer of the whole word per place and per link position. Here the store is NLR circular stores of RB / NLR
//   words, one per RESIDUE of the stream position modulo NLR:
//     - lane j of the request on the lanes reads the words j, j + NLR, ... (as in the reference), so all its words have the residue
//       (start position of the request + j) mod NLR: a lane writes ONE store for the whole request;
//     - one request at a time is on the lanes and a lane's responses return in the order of its grants (one read latency for every bank), so every
//       store is written at most once per cycle and in stream order: a write pointer, no tag. The response's tag carries the residue (it has to
//       reach the right store when the next request, with another start residue, is already on the lanes);
//     - the stream is the heads of the stores taken in residue order from the residue of the oldest word: with NI <= NLR every store gives at most
//       one word per cycle.
//   A place is RESERVED at the grant (the count wg - rp of a store never exceeds its depth), so a response always finds its place and the memory is
//   never back-pressured, as in the reference; whether the word of a place is the last of its request, and its valid bytes, are written at the
//   grant and the data at the arrival.
//   Conditions (refused at elaboration otherwise): NLR a power of two, RB a multiple of NLR, NI <= NLR. The reference has none of the three.
//   Differences from the reference that a client can see: none in the contract. The window is per residue instead of global, so with an unevenly
//   taken stream a lane may wait in a cycle in which the reference's lane does not, or the reverse; cycle counts can differ (docs/43 reports them).
module l1_rd_lb #(parameter WB = 8, parameter NI = 4, parameter NLR = 4, parameter RQ = 4, parameter RB = 16, parameter AW = 10,
                  parameter TGW = (RB > 1) ? $clog2(RB) : 1, parameter IW = $clog2(NI + 1), parameter LBW = $clog2(WB + 1),
                  parameter QPW = (RQ > 1) ? $clog2(RQ) : 1, parameter SBW = (WB > 1) ? $clog2(WB) : 1,
                  parameter DP = RB / NLR, parameter DPW = (DP > 1) ? $clog2(DP) : 1, parameter LNW = (NLR > 1) ? $clog2(NLR) : 1) (
  input  wire clk, input wire rst_n, input wire flush,
  input  wire [IW-1:0] cfg_iw, input wire [7:0] cfg_rmax,
  input  wire rq_valid, output wire rq_ready, input wire [31:0] rq_addr, input wire [15:0] rq_words, input wire [LBW-1:0] rq_last,
  output reg  [IW-1:0] ig_count, output reg [NI*WB*8-1:0] ig_data, input wire [IW-1:0] ig_take,
  output reg  [NLR-1:0] lq_valid, output reg [NLR*AW-1:0] lq_addr, output reg [NLR*TGW-1:0] lq_tag, input wire [NLR-1:0] lq_grant,
  input  wire [NLR-1:0] ls_valid, input wire [NLR*TGW-1:0] ls_tag, input wire [NLR*WB*8-1:0] ls_data,
  output wire [7:0] o_rout, output reg [TGW:0] o_occ, output wire [TGW:0] o_infl, output wire o_wwin, output wire o_warb, output wire o_wlink, output reg st_illegal
);
  generate
    if (RB < 2 || RB < NLR || RB < NI || (RB & (RB - 1)) != 0 || RQ < 1 || RQ > 128 || NLR < 1 || NI < 1 || (WB & (WB - 1)) != 0 ||
        (NLR & (NLR - 1)) != 0 || (RB % NLR) != 0 || NI > NLR) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_rd_lb u(); end
  endgenerate
  // ---- requests accepted and not yet on the lanes (as the reference)
  reg [AW-1:0] qa [0:RQ-1]; reg [15:0] qn [0:RQ-1]; reg [LBW-1:0] ql [0:RQ-1];
  reg [QPW-1:0] qh, qt; reg [QPW:0] qc;
  reg [7:0] rc;
  assign rq_ready = rst_n && !flush && (rc < RQ) && (rc < cfg_rmax);
  assign o_rout = rc;
  wire acc = rq_valid && rq_ready;
  wire acc_q = acc && (rq_words != 16'd0);
  wire [31:0] rq_w = rq_addr >> $clog2(WB);
  // ---- the request on the lanes; c_r: the residue of the stream position of its word 0
  reg c_valid; reg [AW-1:0] c_base; reg [15:0] c_words; reg [LBW-1:0] c_last; reg [LNW-1:0] c_r;
  reg [16:0] l_w [0:NLR-1];
  // ---- the stores: per residue, pointers of the next place to reserve (grant), to fill (arrival) and to take
  reg [DPW:0] wg [0:NLR-1], wa [0:NLR-1], rp [0:NLR-1];      // free-running modulo 2 DP: the difference is the count
  reg [LNW-1:0] hr;                                           // the residue of the oldest word not yet taken
  reg [NLR-1:0] l_act, l_room; reg [LNW-1:0] l_res [0:NLR-1]; reg [DPW:0] l_cg;
  integer j;
  always @* begin
    for (j = 0; j < NLR; j = j + 1) begin
      l_act[j] = c_valid && (l_w[j] < {1'b0, c_words});
      l_res[j] = (NLR == 1) ? {LNW{1'b0}} : c_r + j[LNW-1:0];
      l_cg = wg[l_res[j]] - rp[l_res[j]];
      l_room[j] = (l_cg < DP);
      lq_valid[j] = l_act[j] && l_room[j] && !flush;
      lq_addr[j*AW +: AW] = c_base + l_w[j];
      lq_tag[j*TGW +: TGW] = {{(TGW){1'b0}}, l_res[j]};      // the tag carries the residue of the word
    end
  end
  reg c_done; integer jd;
  always @* begin
    c_done = c_valid;
    for (jd = 0; jd < NLR; jd = jd + 1) if (l_act[jd] && !(lq_grant[jd] && (l_w[jd] + NLR >= {1'b0, c_words}))) c_done = 1'b0;
  end
  wire load = (c_done || !c_valid) && (qc != 0);
  assign o_wwin = |(l_act & ~l_room); assign o_warb = |(lq_valid & ~lq_grant);
  reg [WB*8-1:0] sd [0:RB-1]; reg [RB-1:0] sl; reg [LBW-1:0] sb [0:RB-1];      // place: residue * DP + index
  // ---- the stream: the heads of the stores from the residue hr on
  // first the head of every store (a selection among the DP places of ONE store), then the rotation of the NLR heads to the link positions: the two
  // steps are written apart so that no link position is selected from all RB places at once, which is what this organisation is for
  reg [WB*8-1:0] hd_d [0:NLR-1]; reg [NLR-1:0] hd_v, hd_l; reg [DPW:0] ca; integer hs_;
  always @* for (hs_ = 0; hs_ < NLR; hs_ = hs_ + 1) begin
    ca = wa[hs_] - rp[hs_];
    hd_v[hs_] = (ca != 0);
    hd_d[hs_] = sd[hs_*DP + ((DP == 1) ? 0 : rp[hs_][DPW-1:0])];
    hd_l[hs_] = sl[hs_*DP + ((DP == 1) ? 0 : rp[hs_][DPW-1:0])];
  end
  reg run; integer i; reg [LNW-1:0] rx; reg [IW-1:0] lim, n_off;
  always @* begin
    lim = (cfg_iw < NI) ? cfg_iw : NI;
    run = 1'b1; n_off = {IW{1'b0}}; ig_data = {(NI*WB*8){1'b0}};
    for (i = 0; i < NI; i = i + 1) begin
      rx = (NLR == 1) ? {LNW{1'b0}} : hr + i[LNW-1:0];
      if (run && hd_v[rx] && (i < lim)) begin n_off = n_off + 1'b1; ig_data[i*WB*8 +: WB*8] = hd_d[rx]; end else run = 1'b0;
    end
    ig_count = (rst_n && !flush) ? n_off : {IW{1'b0}};
  end
  wire [IW-1:0] tk = (ig_take < ig_count) ? ig_take : ig_count;
  assign o_wlink = (ig_count > tk);
  integer oc; reg [TGW:0] rsv_n; reg [DPW:0] d1, d2;
  always @* begin
    o_occ = 0; rsv_n = 0;
    for (oc = 0; oc < NLR; oc = oc + 1) begin d1 = wa[oc] - rp[oc]; d2 = wg[oc] - wa[oc]; o_occ = o_occ + d1; rsv_n = rsv_n + d2; end
  end
  assign o_infl = rsv_n;
  // ---- state
  // the response a store receives in this cycle (at most one: see the header): the lane whose tag names the store. Written per STORE, so that a place
  // has one data input, its store's, and not one per lane
  reg [NLR-1:0] in_v; reg [WB*8-1:0] in_d [0:NLR-1]; integer is_, il_, ix_; reg [TGW-1:0] ip; reg [WB*8-1:0] im;
  always @* for (is_ = 0; is_ < NLR; is_ = is_ + 1) begin
    in_v[is_] = 1'b0; im = {(WB*8){1'b0}};
    for (il_ = 0; il_ < NLR; il_ = il_ + 1) if (ls_valid[il_] && ls_tag[il_*TGW +: LNW] == is_) begin in_v[is_] = 1'b1; im = im | ls_data[il_*WB*8 +: WB*8]; end
    ip = is_ * DP + ((DP == 1) ? 0 : wa[is_][DPW-1:0]);                 // the place it goes to; of a last word only the valid bytes
    for (ix_ = 0; ix_ < WB; ix_ = ix_ + 1) if (sl[ip] && sb[ip] != {LBW{1'b0}} && ix_ >= sb[ip]) im[ix_*8 +: 8] = 8'h00;
    in_d[is_] = im;
  end
  integer k, x; reg [7:0] nlast; reg [LNW-1:0] tr, gr_; reg [TGW-1:0] pl;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; qc <= {(QPW+1){1'b0}}; rc <= 8'd0; c_valid <= 1'b0; c_base <= {AW{1'b0}}; c_words <= 16'd0; c_last <= {LBW{1'b0}}; c_r <= {LNW{1'b0}};
    hr <= {LNW{1'b0}}; sl <= {RB{1'b0}}; st_illegal <= 1'b0;
    for (k = 0; k < NLR; k = k + 1) begin l_w[k] <= k[16:0]; wg[k] <= {(DPW+1){1'b0}}; wa[k] <= {(DPW+1){1'b0}}; rp[k] <= {(DPW+1){1'b0}}; end
  end else begin
    if (acc && (rq_words == 16'd0 || (WB > 1 && rq_addr[SBW-1:0] != {SBW{1'b0}}))) st_illegal <= 1'b1;
    if (acc_q) begin qa[qt] <= rq_w[AW-1:0]; qn[qt] <= rq_words; ql[qt] <= rq_last; qt <= (qt == RQ - 1) ? {QPW{1'b0}} : qt + 1'b1; end
    // the lanes: a granted lane reserves the next place of its store and goes to its next word
    for (k = 0; k < NLR; k = k + 1) if (lq_valid[k] && lq_grant[k]) begin
      l_w[k] <= l_w[k] + NLR;
      gr_ = l_res[k]; pl = gr_ * DP + ((DP == 1) ? 0 : wg[gr_][DPW-1:0]);
      sl[pl] <= (l_w[k] == {1'b0, c_words} - 17'd1); sb[pl] <= c_last;
      wg[gr_] <= wg[gr_] + 1'b1;
    end
    if (load) begin
      c_valid <= 1'b1; c_base <= qa[qh]; c_words <= qn[qh]; c_last <= ql[qh]; c_r <= c_valid ? c_r + c_words[LNW-1:0] : c_r;
      qh <= (qh == RQ - 1) ? {QPW{1'b0}} : qh + 1'b1;
      for (k = 0; k < NLR; k = k + 1) l_w[k] <= k[16:0];
    end else if (c_done) begin c_valid <= 1'b0; c_r <= c_r + c_words[LNW-1:0]; end
    qc <= qc + (acc_q ? 1'b1 : 1'b0) - (load ? 1'b1 : 1'b0);
    // responses: into the next place of the store their tag names; of a last word only the valid bytes
    for (k = 0; k < NLR; k = k + 1) if (in_v[k]) begin
      sd[k*DP + ((DP == 1) ? 0 : wa[k][DPW-1:0])] <= in_d[k]; wa[k] <= wa[k] + 1'b1;
    end
    // the words taken
    nlast = 8'd0;
    for (k = 0; k < NI; k = k + 1) if (k < tk) begin
      tr = (NLR == 1) ? {LNW{1'b0}} : hr + k[LNW-1:0];
      rp[tr] <= rp[tr] + 1'b1;
      if (hd_l[tr]) nlast = nlast + 8'd1;
    end
    hr <= (NLR == 1) ? {LNW{1'b0}} : hr + tk[LNW-1:0];
    rc <= rc + (acc_q ? 8'd1 : 8'd0) - nlast;
    if (flush) begin      // port contract version 2: the state after a reset
      qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; qc <= {(QPW+1){1'b0}}; rc <= 8'd0; c_valid <= 1'b0; c_base <= {AW{1'b0}}; c_words <= 16'd0; c_last <= {LBW{1'b0}}; c_r <= {LNW{1'b0}};
      hr <= {LNW{1'b0}}; sl <= {RB{1'b0}};
      for (k = 0; k < NLR; k = k + 1) begin l_w[k] <= k[16:0]; wg[k] <= {(DPW+1){1'b0}}; wa[k] <= {(DPW+1){1'b0}}; rp[k] <= {(DPW+1){1'b0}}; end
    end
  end
`ifdef FORMAL_L1
  // Requirement F1 for this organisation (formal/pe1_4c.py). ASSUMED of the memory, as for the reference: a granted read returns after FRLAT cycles
  // on its lane with its tag, and nothing else returns. SHOWN, as an inductive invariant: per store, taken <= filled <= reserved <= taken + DP (a
  // response finds its place reserved; the memory is never back-pressured); the responses in flight for a store are exactly its reserved and not
  // yet filled places; the outstanding count covers the queue, the request on the lanes and the last words stored or in flight.
  parameter FRLAT = 1;
  reg [NLR-1:0] f_v1, f_v2, f_v3, f_v4; reg [NLR*TGW-1:0] f_t1, f_t2, f_t3, f_t4;      // (FRLAT 3 and 4: PE-1.5 stage f.2, AC-74)
  always @(posedge clk or negedge rst_n) if (!rst_n) begin f_v1 <= {NLR{1'b0}}; f_v2 <= {NLR{1'b0}}; f_v3 <= {NLR{1'b0}}; f_v4 <= {NLR{1'b0}}; end else begin f_v1 <= lq_valid & lq_grant; f_v2 <= f_v1; f_v3 <= f_v2; f_v4 <= f_v3; end
  always @(posedge clk) begin f_t1 <= lq_tag; f_t2 <= f_t1; f_t3 <= f_t2; f_t4 <= f_t3; end
  wire [NLR-1:0] f_vl = (FRLAT == 1) ? f_v1 : (FRLAT == 2) ? f_v2 : (FRLAT == 3) ? f_v3 : f_v4; wire [NLR*TGW-1:0] f_tl = (FRLAT == 1) ? f_t1 : (FRLAT == 2) ? f_t2 : (FRLAT == 3) ? f_t3 : f_t4;
  integer f, g; reg [DPW+1:0] f_c; reg [7:0] f_n; reg [DPW:0] f_fa, f_fg;
  always @* if (rst_n) begin
    assume (ls_valid == f_vl);
    for (f = 0; f < NLR; f = f + 1) if (f_vl[f]) assume (ls_tag[f*TGW +: TGW] == f_tl[f*TGW +: TGW]);
    for (f = 0; f < NLR; f = f + 1) begin
      f_fa = wa[f] - rp[f]; f_fg = wg[f] - rp[f];
      assert (f_fa <= f_fg && f_fg <= DP);                                 // taken <= filled <= reserved <= taken + depth
      f_c = 0;                                                             // responses in flight for store f = reserved and not filled
      for (g = 0; g < NLR; g = g + 1) begin
        if (f_v1[g] && f_t1[g*TGW +: LNW] == f) f_c = f_c + 1'b1;
        if (FRLAT != 1 && f_v2[g] && f_t2[g*TGW +: LNW] == f) f_c = f_c + 1'b1;
        if (FRLAT >= 3 && f_v3[g] && f_t3[g*TGW +: LNW] == f) f_c = f_c + 1'b1;
        if (FRLAT >= 4 && f_v4[g] && f_t4[g*TGW +: LNW] == f) f_c = f_c + 1'b1;
      end
      assert ({1'b0, f_fg - f_fa} == f_c);
    end
    assert (qh < RQ && qt < RQ && qc <= RQ && ((qh + qc) % RQ) == qt);
    assert (!c_valid || c_words != 16'd0);
    for (f = 0; f < RQ; f = f + 1) if (((f + RQ - qh) % RQ) < qc) assert (qn[f] != 16'd0);          // no queued request is without words
    // two responses of one cycle never go to one store (the lanes of a cycle have different residues)
    for (f = 0; f < NLR; f = f + 1) for (g = 0; g < NLR; g = g + 1) if (f != g) begin
      assert (!(f_v1[f] && f_v1[g] && f_t1[f*TGW +: LNW] == f_t1[g*TGW +: LNW]));
      if (FRLAT != 1) assert (!(f_v2[f] && f_v2[g] && f_t2[f*TGW +: LNW] == f_t2[g*TGW +: LNW]));
      if (FRLAT >= 3) assert (!(f_v3[f] && f_v3[g] && f_t3[f*TGW +: LNW] == f_t3[g*TGW +: LNW]));
      if (FRLAT >= 4) assert (!(f_v4[f] && f_v4[g] && f_t4[f*TGW +: LNW] == f_t4[g*TGW +: LNW]));
    end
    // the outstanding count: the queued requests, the request on the lanes while its last word is not granted, and the last words in reserved places
    f_n = {{(7-QPW){1'b0}}, qc};
    if (c_valid && l_act[(c_words - 16'd1) % NLR]) f_n = f_n + 8'd1;
    for (f = 0; f < NLR; f = f + 1) for (g = 0; g < DP; g = g + 1) begin
      f_fg = wg[f] - rp[f]; f_fa = (g - rp[f]) & (DP - 1);
      if (f_fa < f_fg && sl[f*DP + g]) f_n = f_n + 8'd1;
    end
    assert (rc == f_n);
    assert (rc <= RQ);
    for (f = 0; f < NLR; f = f + 1) assert (l_w[f] >= f && ((l_w[f] - f) % NLR) == 0 && l_w[f] < 17'd65536 + NLR);
    for (f = 0; f < NLR; f = f + 1) if (ls_valid[f]) begin f_fa = wa[ls_tag[f*TGW +: LNW]] - rp[ls_tag[f*TGW +: LNW]]; assert (f_fa < DP); end      // a response has a place
  end
`endif
endmodule
