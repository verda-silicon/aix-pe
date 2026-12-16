// Read channel of one L1 port (PE-1.4, docs/30): read requests in, a word stream out. EXPERIMENTAL.
//
//   read request (rq_*, ready / valid; ready depends on registered state only): byte address (a multiple of WB), words, valid bytes of
//   the last word (0 = all; the rest of the last word is sent as zero). At most min(RQ, cfg_rmax) requests are accepted and not yet
//   sent completely (the outstanding-request limit).
//   stream (ig_*, count / take, docs/15 CT1 to CT4): the words of the requests in acceptance order, each request's words in address
//   order, without a gap and without a foreign word (the proposed clauses O-1 (a) and E-1 (a)); at most min(NI, cfg_iw) per cycle.
//
//   One request at a time is on the NLR read lanes: lane j reads the words j, j + NLR, ... of the request. Every word has a position
//   in the stream; its place in the reorder store is that position modulo RB, and a lane asks for a word only while the position is
//   less than RB ahead of the oldest word not yet taken. A response therefore always finds its place free, and the memory is never
//   back-pressured (check F1). The store is drained in position order.
//   A request with no words is accepted and ignored; it and a request whose address is not a multiple of WB raise `st_illegal`
//   (sticky). Addresses wrap at the capacity (the range check is the top's, which knows the capacity).
//   Port contract version 2 (docs/39; l1_top with CV = 2): requests reach this module only through rtl/l1/l1_guard.v, which refuses the illegal ones, and
//   `flush` (synchronous, level) empties the channel: no request is accepted, no bank read is asked for, no word is offered, every response is ignored,
//   and the state is that after a reset. The guard holds it until no response of a read granted before can still return (clauses FL-2, FL-3).
//   With `flush` low for ever the channel is exactly that of version 1.
module l1_rd #(parameter WB = 8, parameter NI = 4, parameter NLR = 4, parameter RQ = 4, parameter RB = 16, parameter AW = 10,
               parameter TGW = (RB > 1) ? $clog2(RB) : 1, parameter IW = $clog2(NI + 1), parameter LBW = $clog2(WB + 1),
               parameter SQ = TGW + 2, parameter QPW = (RQ > 1) ? $clog2(RQ) : 1, parameter SBW = (WB > 1) ? $clog2(WB) : 1) (
  input  wire clk, input wire rst_n, input wire flush,
  input  wire [IW-1:0] cfg_iw, input wire [7:0] cfg_rmax,
  input  wire rq_valid, output wire rq_ready, input wire [31:0] rq_addr, input wire [15:0] rq_words, input wire [LBW-1:0] rq_last,
  output reg  [IW-1:0] ig_count, output reg [NI*WB*8-1:0] ig_data, input wire [IW-1:0] ig_take,
  output reg  [NLR-1:0] lq_valid, output reg [NLR*AW-1:0] lq_addr, output reg [NLR*TGW-1:0] lq_tag, input wire [NLR-1:0] lq_grant,
  input  wire [NLR-1:0] ls_valid, input wire [NLR*TGW-1:0] ls_tag, input wire [NLR*WB*8-1:0] ls_data,
  // observation: requests outstanding, words stored, words in flight; why a lane or the link waits; sticky illegal-request flag
  output wire [7:0] o_rout, output reg [TGW:0] o_occ, output wire [TGW:0] o_infl, output wire o_wwin, output wire o_warb, output wire o_wlink, output reg st_illegal
`ifdef FORMAL_RDJ
  // formal only (PE-1.5 stage f.3, docs/86 section 3): observation for the joint invariant with the front's read-end tracker; no logic
  , output wire [QPW:0] fj_qc, output wire [QPW-1:0] fj_qh, output wire [RQ*16-1:0] fj_qn, output wire [RQ*AW-1:0] fj_qa, output wire fj_cv, output wire [AW-1:0] fj_cb, output wire [15:0] fj_cw,
    output wire signed [20:0] fj_fd, output wire [RB-1:0] fj_last, output wire fj_li, output wire fj_accq
`endif
);
  generate
    if (RB < 2 || RB < NLR || RB < NI || (RB & (RB - 1)) != 0 || RQ < 1 || RQ > 128 || NLR < 1 || NI < 1 || (WB & (WB - 1)) != 0) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_rd u(); end
  endgenerate
  // ---- requests accepted and not yet on the lanes
  reg [AW-1:0] qa [0:RQ-1]; reg [15:0] qn [0:RQ-1]; reg [LBW-1:0] ql [0:RQ-1];
  reg [QPW-1:0] qh, qt; reg [QPW:0] qc;
  reg [7:0] rc;                                       // accepted and not sent completely
  assign rq_ready = rst_n && !flush && (rc < RQ) && (rc < cfg_rmax);
  assign o_rout = rc;
  wire acc = rq_valid && rq_ready;
  wire acc_q = acc && (rq_words != 16'd0);
  wire [31:0] rq_w = rq_addr >> $clog2(WB);
  // ---- the request on the lanes
  reg c_valid; reg [AW-1:0] c_base; reg [15:0] c_words; reg [LBW-1:0] c_last; reg [SQ-1:0] c_s;      // c_s: stream position of its word 0 (modulo 4 RB)
  reg [16:0] l_w [0:NLR-1];                           // per lane: the next word of the request it reads
  reg [SQ-1:0] hs;                                    // stream position of the oldest word not yet taken
  reg [NLR-1:0] l_act, l_win; reg [SQ-1:0] l_seq [0:NLR-1]; reg [SQ-1:0] l_d;
  integer j;
  always @* begin
    for (j = 0; j < NLR; j = j + 1) begin
      l_act[j] = c_valid && (l_w[j] < {1'b0, c_words});
      l_seq[j] = c_s + l_w[j][SQ-1:0];
      l_d = l_seq[j] - hs;
      l_win[j] = (l_d < RB);
      lq_valid[j] = l_act[j] && l_win[j] && !flush;
      lq_addr[j*AW +: AW] = c_base + l_w[j];
      lq_tag[j*TGW +: TGW] = l_seq[j][TGW-1:0];
    end
  end
  reg c_done; integer jd;
  always @* begin
    c_done = c_valid;
    for (jd = 0; jd < NLR; jd = jd + 1) if (l_act[jd] && !(lq_grant[jd] && (l_w[jd] + NLR >= {1'b0, c_words}))) c_done = 1'b0;
  end
  wire load = (c_done || !c_valid) && (qc != 0);
  assign o_wwin = |(l_act & ~l_win); assign o_warb = |(lq_valid & ~lq_grant);
  // ---- the reorder store: one place per stream position modulo RB
  reg [WB*8-1:0] sd [0:RB-1]; reg [RB-1:0] sv, sl, sr;      // valid; the word is the last of its request; reserved (granted, response not yet in)
  reg [LBW-1:0] sb [0:RB-1];                                 // valid bytes of that last word
  // ---- the stream: the valid places from the oldest position on
  reg run; integer i, bb; reg [TGW-1:0] hx; reg [IW-1:0] lim, n_off;
  always @* begin
    lim = (cfg_iw < NI) ? cfg_iw : NI;
    run = 1'b1; n_off = {IW{1'b0}}; ig_data = {(NI*WB*8){1'b0}};
    for (i = 0; i < NI; i = i + 1) begin
      hx = hs[TGW-1:0] + i;
      if (run && sv[hx] && (i < lim)) begin n_off = n_off + 1'b1; ig_data[i*WB*8 +: WB*8] = sd[hx]; end else run = 1'b0;
    end
    ig_count = (rst_n && !flush) ? n_off : {IW{1'b0}};
  end
  wire [IW-1:0] tk = (ig_take < ig_count) ? ig_take : ig_count;
  assign o_wlink = (ig_count > tk);
  integer oc; reg [TGW:0] rsv_n;
  always @* begin o_occ = 0; rsv_n = 0; for (oc = 0; oc < RB; oc = oc + 1) begin o_occ = o_occ + sv[oc]; rsv_n = rsv_n + sr[oc]; end end
  assign o_infl = rsv_n;
  // ---- state
  integer k, x; reg [7:0] nlast; reg [TGW-1:0] tx, gx_; reg [WB*8-1:0] md;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; qc <= {(QPW+1){1'b0}}; rc <= 8'd0; c_valid <= 1'b0; c_base <= {AW{1'b0}}; c_words <= 16'd0; c_last <= {LBW{1'b0}}; c_s <= {SQ{1'b0}};
    hs <= {SQ{1'b0}}; sv <= {RB{1'b0}}; sl <= {RB{1'b0}}; sr <= {RB{1'b0}}; st_illegal <= 1'b0;
    for (k = 0; k < NLR; k = k + 1) l_w[k] <= k[16:0];
  end else begin
    // a new request
    if (acc && (rq_words == 16'd0 || (WB > 1 && rq_addr[SBW-1:0] != {SBW{1'b0}}))) st_illegal <= 1'b1;
    if (acc_q) begin qa[qt] <= rq_w[AW-1:0]; qn[qt] <= rq_words; ql[qt] <= rq_last; qt <= (qt == RQ - 1) ? {QPW{1'b0}} : qt + 1'b1; end
    // the lanes: a granted lane goes to its next word; when all words of the request are granted the next request is loaded
    for (k = 0; k < NLR; k = k + 1) if (lq_valid[k] && lq_grant[k]) begin
      l_w[k] <= l_w[k] + NLR;
      gx_ = l_seq[k][TGW-1:0];
      sr[gx_] <= 1'b1; sl[gx_] <= (l_w[k] == {1'b0, c_words} - 17'd1); sb[gx_] <= c_last;
    end
    if (load) begin
      c_valid <= 1'b1; c_base <= qa[qh]; c_words <= qn[qh]; c_last <= ql[qh]; c_s <= c_valid ? c_s + c_words[SQ-1:0] : c_s;
      qh <= (qh == RQ - 1) ? {QPW{1'b0}} : qh + 1'b1;
      for (k = 0; k < NLR; k = k + 1) l_w[k] <= k[16:0];
    end else if (c_done) begin c_valid <= 1'b0; c_s <= c_s + c_words[SQ-1:0]; end
    qc <= qc + (acc_q ? 1'b1 : 1'b0) - (load ? 1'b1 : 1'b0);
    // responses: into the place reserved at the grant; of a last word only the valid bytes
    for (k = 0; k < NLR; k = k + 1) if (ls_valid[k]) begin
      tx = ls_tag[k*TGW +: TGW];
      md = ls_data[k*WB*8 +: WB*8];
      for (x = 0; x < WB; x = x + 1) if (sl[tx] && sb[tx] != {LBW{1'b0}} && x >= sb[tx]) md[x*8 +: 8] = 8'h00;
      sd[tx] <= md; sv[tx] <= 1'b1; sr[tx] <= 1'b0;
    end
    // the words taken
    nlast = 8'd0;
    for (k = 0; k < NI; k = k + 1) if (k < tk) begin
      tx = hs[TGW-1:0] + k;
      sv[tx] <= 1'b0;
      if (sl[tx]) nlast = nlast + 8'd1;
    end
    hs <= hs + tk;
    rc <= rc + (acc_q ? 8'd1 : 8'd0) - nlast;
    if (flush) begin      // version 2: the state after a reset, whatever arrived in this cycle (st_illegal stays: it is a diagnostic)
      qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; qc <= {(QPW+1){1'b0}}; rc <= 8'd0; c_valid <= 1'b0; c_base <= {AW{1'b0}}; c_words <= 16'd0; c_last <= {LBW{1'b0}}; c_s <= {SQ{1'b0}};
      hs <= {SQ{1'b0}}; sv <= {RB{1'b0}}; sl <= {RB{1'b0}}; sr <= {RB{1'b0}};
      for (k = 0; k < NLR; k = k + 1) l_w[k] <= k[16:0];
    end
  end
`ifdef FORMAL_L1
  // Requirement F1 (formal/pe1_4.py). ASSUMED of the memory: a granted read returns after FRLAT cycles on its lane with its tag, and nothing else returns
  // (what rtl/l1/l1_xbar.v is shown to do: formal/pe1_4/l1_xbar_fv.sv, A4). SHOWN, as an inductive invariant of this module: a response finds its
  // place reserved and empty; a granted read's place is free; the places in use are exactly the stream positions that were issued and not yet
  // taken, all less than RB ahead of the oldest; so stored + in flight never exceeds the store and the memory is never back-pressured.
  parameter FRLAT = 1;
  reg [NLR-1:0] f_v1, f_v2, f_v3, f_v4; reg [NLR*TGW-1:0] f_t1, f_t2, f_t3, f_t4;      // (FRLAT 3 and 4: PE-1.5 stage f.2, AC-74)
  always @(posedge clk or negedge rst_n) if (!rst_n) begin f_v1 <= {NLR{1'b0}}; f_v2 <= {NLR{1'b0}}; f_v3 <= {NLR{1'b0}}; f_v4 <= {NLR{1'b0}}; end else begin f_v1 <= lq_valid & lq_grant; f_v2 <= f_v1; f_v3 <= f_v2; f_v4 <= f_v3; end
  always @(posedge clk) begin f_t1 <= lq_tag; f_t2 <= f_t1; f_t3 <= f_t2; f_t4 <= f_t3; end
  wire [NLR-1:0] f_vl = (FRLAT == 1) ? f_v1 : (FRLAT == 2) ? f_v2 : (FRLAT == 3) ? f_v3 : f_v4; wire [NLR*TGW-1:0] f_tl = (FRLAT == 1) ? f_t1 : (FRLAT == 2) ? f_t2 : (FRLAT == 3) ? f_t3 : f_t4;
  // f_d: the stream position of word 0 of the request on the lanes (or, with none there, of the next request) minus the position of the oldest word not
  // taken, as a number (the design keeps both positions modulo 4 RB only; negative while words of the request on the lanes are being taken)
  reg signed [20:0] f_d;
  always @(posedge clk or negedge rst_n) if (!rst_n) f_d <= 21'sd0;
    else if (flush) f_d <= 21'sd0;
    else f_d <= f_d - $signed({17'd0, tk}) + ((c_done) ? $signed({5'd0, c_words}) : 21'sd0);
  integer f, fk; reg [RB-1:0] f_in; reg [7:0] f_n, f_p; reg signed [20:0] f_w; reg f_iss; reg [TGW-1:0] f_s; reg [SQ-1:0] f_x;
  // PE-1.5 stage f.2: the invariant is stated OUTSIDE a flush. ASSUMED of the port's guard (its property G4, formal/pe1_4c.py and stage f.2): a flush lasts at
  // least FRLAT cycles, so that no response of a read granted before it is still in flight when it ends. With `flush` low for ever this is the block of PE-1.4.
  // PE-1.5 stage f.3 (docs/86 section 4, an audit finding): the statement of stage f.2, `a flush that ends lasted at least FRLAT cycles`, EXCLUDED a legal
  // behaviour at FRLAT 3 and 4: after a reset the guard may open after two cycles (HELD, CLOSED), and nothing was granted before a reset. Corrected to what the
  // contract gives (FL-2, FL-3): a flush that ends lasted at least FRLAT cycles OR `flush` has been high without interruption since the reset (f_fr). The
  // statement is PROVED of rtl/l1/l1_guard.v with this same monitor (formal/pe1_5d/guard_fl_ind.sv) and, with FORMAL_RD_FLUSH_ASSERT, ASSERTED here in the
  // harnesses that contain the real guard.
  reg [2:0] f_flc; reg f_flq; reg f_fr;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin f_flc <= 3'd0; f_flq <= 1'b0; f_fr <= 1'b1; end else begin f_flq <= flush; f_flc <= !flush ? 3'd0 : (f_flc == 3'd7) ? 3'd7 : f_flc + 3'd1; if (!flush) f_fr <= 1'b0; end
  always @* if (rst_n) begin
    assume (ls_valid == f_vl);
    for (f = 0; f < NLR; f = f + 1) if (f_vl[f]) assume (ls_tag[f*TGW +: TGW] == f_tl[f*TGW +: TGW]);
`ifdef FORMAL_RD_FLUSH_ASSERT
    if (f_flq && !flush) assert (f_flc >= FRLAT || f_fr);
`else
    if (f_flq && !flush) assume (f_flc >= FRLAT || f_fr);
`endif
    if (f_fr) assert (f_v1 == {NLR{1'b0}} && f_v2 == {NLR{1'b0}} && f_v3 == {NLR{1'b0}} && f_v4 == {NLR{1'b0}});      // nothing was granted since the reset
    if (flush) begin      // a flushed channel asks for no bank access, so what was granted before the flush leaves the memory's stages one by one
      assert (lq_valid == {NLR{1'b0}});
      if (f_flc >= 3'd1) assert (f_v1 == {NLR{1'b0}});
      if (f_flc >= 3'd2) assert (f_v2 == {NLR{1'b0}});
      if (f_flc >= 3'd3) assert (f_v3 == {NLR{1'b0}});
      if (f_flc >= 3'd4) assert (f_v4 == {NLR{1'b0}});
    end
  end
  always @* if (rst_n && !flush) begin
    // the reads in flight hold distinct places, and those are exactly the reserved ones
    f_in = {RB{1'b0}}; f_n = 8'd0; f_p = 8'd0;
    for (f = 0; f < NLR; f = f + 1) begin
      if (f_v1[f]) begin f_in[f_t1[f*TGW +: TGW]] = 1'b1; f_n = f_n + 8'd1; end
      if (FRLAT != 1 && f_v2[f]) begin f_in[f_t2[f*TGW +: TGW]] = 1'b1; f_n = f_n + 8'd1; end
      if (FRLAT >= 3 && f_v3[f]) begin f_in[f_t3[f*TGW +: TGW]] = 1'b1; f_n = f_n + 8'd1; end
      if (FRLAT >= 4 && f_v4[f]) begin f_in[f_t4[f*TGW +: TGW]] = 1'b1; f_n = f_n + 8'd1; end
    end
    for (f = 0; f < RB; f = f + 1) f_p = f_p + f_in[f];
    assert (f_p == f_n);
    assert (f_in == sr);
    assert ((sv & sr) == {RB{1'b0}});
    assert (o_occ + rsv_n <= RB);
    // the request on the lanes: lane j reads the words j, j + NLR, ...; a granted word was inside the window
    f_x = c_s - hs;
    assert (f_d[SQ-1:0] == f_x);
    assert (f_d <= RB && f_d >= -21'sd65535);
    assert (!c_valid || c_words != 16'd0);
    assert (!c_valid || l_act != {NLR{1'b0}});      // (stage f.3) a request stays on the lanes only while a word of it is not issued
    // S2 (PE-1.5 stage f.2, docs/81 section 6): a lane asks for a word only of the request on the lanes (an accepted request), at an address inside that
    // request's range
`ifdef FORMAL_S2C
    for (f = 0; f < NLR; f = f + 1) if (lq_valid[f]) assert (rc != 8'd0);      // ATTEMPT (stage f.2): the request on the lanes is still counted while a lane asks for one of its words
`endif
    for (f = 0; f < NLR; f = f + 1) if (lq_valid[f]) begin assert (c_valid); assert ({{(17-AW){1'b0}}, lq_addr[f*AW +: AW] - c_base} < {1'b0, c_words}); end
    assert (c_valid || f_d >= 0);
    assert (!c_valid || f_d + $signed({5'd0, c_words}) >= 0);      // no more words of the request on the lanes are taken than it has
    // the queue: pointers and count agree; no queued request is empty
    assert (qh < RQ && qt < RQ && qc <= RQ && ((qh + qc) % RQ) == qt);
    // requests accepted and not sent completely: those queued, the one on the lanes while its last word is not issued, and one per last word in the store or in flight
    f_n = 8'd0;
    for (f = 0; f < RB; f = f + 1) f_n = f_n + (sl[f] && (sv[f] || sr[f]));
    assert ({24'd0, rc} == {28'd0, qc} + ((c_valid && !({3'd0, l_w[(c_words - 16'd1) % NLR]} > {4'd0, c_words} - 20'd1)) ? 32'd1 : 32'd0) + {24'd0, f_n});
    assert (rc <= RQ);
    for (f = 0; f < RQ; f = f + 1) if (f < qc) assert (qn[(qh + f) % RQ] != 16'd0);
    for (f = 0; f < NLR; f = f + 1) begin
      assert (l_w[f] >= f && ((l_w[f] - f) % NLR) == 0 && l_w[f] < 17'd65536 + NLR);
      if (c_valid && l_w[f] >= NLR + f) assert ($signed({4'd0, l_w[f]}) - NLR + f_d < RB);
      if (c_valid) assert ($signed({4'd0, l_w[f]}) + f_d >= 0);      // every word older than the oldest one not taken was issued
    end
    // a place is in use exactly if its position in the window was issued
    for (fk = 0; fk < RB; fk = fk + 1) begin
      f_w = fk - f_d;
      if (f_w < 0) f_iss = 1'b1;
      else f_iss = c_valid && (f_w < $signed({5'd0, c_words})) && ($signed({4'd0, l_w[f_w % NLR]}) > f_w);
      f_s = hs[TGW-1:0] + fk;
      assert ((sv[f_s] | sr[f_s]) == f_iss);
    end
    for (f = 0; f < NLR; f = f + 1) if (lq_valid[f] && lq_grant[f]) assert (!sr[lq_tag[f*TGW +: TGW]] && !sv[lq_tag[f*TGW +: TGW]]);
    for (f = 0; f < NLR; f = f + 1) if (ls_valid[f]) assert (sr[ls_tag[f*TGW +: TGW]] && !sv[ls_tag[f*TGW +: TGW]]);
  end
`ifdef FORMAL_RD_SVC
  // PE-1.5 stage f.3 (docs/86 section 5, step 3 (b); formal/pe1_5d.py, group l1svc): the read channel's SERVICE GUARANTEE, by induction, this module alone, every
  // input free. ASSUMED: a lane that asks is granted within SG cycles (L-grant(SG); shown of the interconnect's round robin with this channel:
  // formal/pe1_5d/lane_wait_fv.sv, SG = NC - 1), and of the memory what the block above assumes. Outside a flush:
  //   V3  while a request is outstanding, the oldest stream word not yet taken is in the store (so it is offered, if the limit cfg_iw allows a word) within
  //       SG + FRLAT + 2 cycles: it is in flight (at most FRLAT more cycles), or its lane asks for it (at most SG more, then the latency), or its request is
  //       loaded onto the lanes in this cycle. A potential that falls in every cycle. A finite bound; tightness is not claimed
  localparam SG = `FORMAL_RD_SVC;
  reg [7:0] v_w [0:NLR-1]; reg [11:0] v_to; integer vv; reg [11:0] v_phi; reg signed [20:0] v_fw; reg [TGW-1:0] v_hx; reg v_fl;
  wire v_need = !flush && (rc != 8'd0) && !sv[hs[TGW-1:0]];
  always @(posedge clk or negedge rst_n) if (!rst_n) begin for (vv = 0; vv < NLR; vv = vv + 1) v_w[vv] <= 8'd0; v_to <= 12'd0; end else begin
    for (vv = 0; vv < NLR; vv = vv + 1) v_w[vv] <= (lq_valid[vv] && !lq_grant[vv]) ? v_w[vv] + 8'd1 : 8'd0;
    v_to <= v_need ? v_to + 12'd1 : 12'd0;
  end
  always @* if (rst_n) begin
    for (vv = 0; vv < NLR; vv = vv + 1) assume (v_w[vv] <= SG);                                 // L-grant(SG)
    if (v_need) begin
      v_hx = hs[TGW-1:0]; v_fw = -f_d; v_phi = SG + FRLAT + 2; v_fl = 1'b0;                     // (the request is loaded in this cycle: the largest value)
      for (vv = 0; vv < NLR; vv = vv + 1) begin                                                 // in flight: the stage it is in
        if (f_v1[vv] && f_t1[vv*TGW +: TGW] == v_hx) begin v_phi = FRLAT; v_fl = 1'b1; end
        if (FRLAT >= 2 && f_v2[vv] && f_t2[vv*TGW +: TGW] == v_hx) begin v_phi = FRLAT - 1; v_fl = 1'b1; end
        if (FRLAT >= 3 && f_v3[vv] && f_t3[vv*TGW +: TGW] == v_hx) begin v_phi = FRLAT - 2; v_fl = 1'b1; end
        if (FRLAT >= 4 && f_v4[vv] && f_t4[vv*TGW +: TGW] == v_hx) begin v_phi = FRLAT - 3; v_fl = 1'b1; end
      end
      assert (v_fl == sr[v_hx]);
      if (!v_fl && c_valid) begin                                                               // its lane asks for it
        assert (v_fw >= 0 && v_fw < $signed({5'd0, c_words}) && l_w[v_fw % NLR] == v_fw[16:0] && lq_valid[v_fw % NLR]);
        v_phi = SG - v_w[v_fw % NLR] + 1 + FRLAT;
      end
      if (!v_fl && !c_valid) assert (qc != 0 && f_d == 0);                                      // its request is the oldest queued one and is loaded in this cycle
      assert (v_to + v_phi <= SG + FRLAT + 2);
    end
    cover (v_need && v_to == SG + FRLAT + 1); cover (!v_need && v_to != 0 && rc != 8'd0);
  end
`endif
`ifdef FORMAL_RDJ
  genvar gj;
  generate
    for (gj = 0; gj < RQ; gj = gj + 1) begin : g_fjq assign fj_qn[gj*16 +: 16] = qn[gj]; assign fj_qa[gj*AW +: AW] = qa[gj]; end
    for (gj = 0; gj < RB; gj = gj + 1) begin : g_fjl wire [TGW-1:0] fp_ = hs[TGW-1:0] + gj; assign fj_last[gj] = sl[fp_] && (sv[fp_] || sr[fp_]); end      // by window position: a last word stored or in flight
  endgenerate
  wire [16:0] fj_lw = l_w[(c_words - 16'd1) % NLR];
  assign fj_qc = qc; assign fj_qh = qh; assign fj_cv = c_valid; assign fj_cb = c_base; assign fj_cw = c_words; assign fj_fd = f_d; assign fj_accq = acc_q;
  assign fj_li = c_valid && ({3'd0, fj_lw} > {4'd0, c_words} - 20'd1);      // the last word of the request on the lanes is issued
`endif
`endif
endmodule
