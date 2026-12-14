// Write channel of one L1 port, LANE-LOCAL receive stores (PE-1.4 closure, optimisation package O1; docs/43). EXPERIMENTAL ALTERNATIVE of
// rtl/l1/l1_wr.v: the same ports, the same contract (docs/31, docs/39), another organisation. rtl/l1/l1_wr.v is the reference and the default; this
// file is selected by l1_top with ORG bit 1 and selects nothing.
//
//   The reference takes the stream into ONE circular FIFO and moves words from it to the NLW lane registers, to the longest run of free lanes, in the
//   cycle of the grants: every lane can take any FIFO place (a multiplexer of the whole word per lane and place), and the path grant -> free lanes ->
//   how many words -> which FIFO place -> lane register is the deepest of the L1 (docs/33, finding 16). Here stream word n goes, when it is taken, to
//   the store of lane n mod NLW (NLW circular stores of WF / NLW words), with its bank address, its mask and the number of its request; a lane offers
//   the head of ITS store, and a grant only advances that store's read pointer. There are no lane registers beside the stores.
//   Order (docs/39 clauses OR-1, OR-2): two words of one request for one bank are in the same lane whenever the bank count is at least NLW, and
//   otherwise have different addresses; words of DIFFERENT requests could meet in one bank from different lanes, so a lane offers a word only of the
//   request `wr_e`, the oldest one with unwritten words (a request barrier). The pointer moves on in the cycle of the request's last grant, so the
//   next request's words are offered in the following cycle: no cycle is lost between requests.
//   Acknowledgment, limits, the rule for taking words (only if offered, expected by an accepted request and with a place in the lane's store) and
//   the flush are those of the reference. `lw_first` is a HINT here, not a condition of the order: the lane the stream's oldest unwritten word is
//   expected in, so that banks fewer than the lanes drain the stores in turn (a fixed first lane empties one store while the others stay full, and
//   the stream waits for a place in a full one: measured, docs/43).
//   Conditions (refused at elaboration otherwise): NLW a power of two (as the reference), WF a multiple of NLW, NO <= NLW.
//   A request WITHOUT WORDS is not supported: under port contract version 2 the guard refuses it before it reaches the channel, and l1_top refuses
//   this organisation with version 1 (where the reference serves such a request by acknowledging it in its turn).
module l1_wr_ll #(parameter WB = 8, parameter NO = 4, parameter NLW = 4, parameter WQ = 4, parameter WF = 16, parameter AW = 10, parameter MASKG = 1,
                  parameter OW = $clog2(NO + 1), parameter LBW = $clog2(WB + 1), parameter MKW = WB / MASKG, parameter FWW = (NLW > 1) ? $clog2(NLW) : 1,
                  parameter QPW = (WQ > 1) ? $clog2(WQ) : 1, parameter FPW = (WF > 1) ? $clog2(WF) : 1, parameter SBW = (WB > 1) ? $clog2(WB) : 1,
                  parameter DL = WF / NLW, parameter DLW = (DL > 1) ? $clog2(DL) : 1) (
  input  wire clk, input wire rst_n, input wire flush,
  input  wire [OW-1:0] cfg_ew, input wire [7:0] cfg_wmax,
  input  wire wq_valid, output wire wq_ready, input wire [31:0] wq_addr, input wire [15:0] wq_words, input wire [LBW-1:0] wq_last, input wire [7:0] wq_id, input wire [1:0] wq_epoch,
  input  wire [OW-1:0] eg_count, input wire [NO*WB*8-1:0] eg_data, output wire [OW-1:0] eg_take,
  output wire k_valid, output wire [7:0] k_id, output wire [1:0] k_epoch,
  output reg  [NLW-1:0] lw_valid, output reg [NLW*AW-1:0] lw_addr, output reg [NLW*WB*8-1:0] lw_data, output reg [NLW*MKW-1:0] lw_mask, output wire [FWW-1:0] lw_first,
  input  wire [NLW-1:0] lw_grant,
  output wire [7:0] o_wout, output reg [FPW:0] o_fifo, output wire es_fifo, output wire es_nohdr, output wire o_warb, output reg st_illegal
);
  generate
    if (WF < 2 || WF < NO || WF < NLW || (WF & (WF - 1)) != 0 || WQ < 1 || WQ > 32 || NLW < 1 || (NLW & (NLW - 1)) != 0 || NO < 1 || (WB & (WB - 1)) != 0 || (WB % MASKG) != 0 ||
        (WF % NLW) != 0 || NO > NLW) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_wr_ll u(); end
  endgenerate
  // ---- requests accepted and not acknowledged; q_rem: words of the request not yet written to a bank
  reg [AW-1:0] qa [0:WQ-1]; reg [15:0] qn [0:WQ-1]; reg [LBW-1:0] ql [0:WQ-1]; reg [7:0] qi [0:WQ-1]; reg [1:0] qe [0:WQ-1]; reg [16:0] q_rem [0:WQ-1];
  reg [QPW-1:0] qh, qt, ee, wr_e;                     // oldest not acknowledged; next free; the request the next stream word belongs to; the request whose words may be written
  reg [7:0] wc; reg [QPW:0] en, wn;                   // accepted and not acknowledged; accepted and not completely taken from the stream; accepted and not completely written
  reg [16:0] e_left; reg [AW-1:0] a_cur;              // of request `ee`: words not yet taken from the stream; the bank address of the next one
  assign wq_ready = rst_n && !flush && (wc < WQ) && (wc < cfg_wmax);
  assign o_wout = wc;
  wire acc = wq_valid && wq_ready;
  wire [31:0] wq_w = wq_addr >> $clog2(WB);
  function [QPW-1:0] nq; input [QPW-1:0] x; begin nq = (x == WQ - 1) ? {QPW{1'b0}} : x + 1'b1; end endfunction
  // ---- the lane stores: data and, per word, its bank address, its mask and the number of its request
  reg [WB*8-1:0] fd [0:WF-1]; reg [AW-1:0] fa [0:WF-1]; reg [MKW-1:0] fm [0:WF-1]; reg [QPW-1:0] fe [0:WF-1];      // place: lane * DL + index
  reg [DLW:0] wp [0:NLW-1], rp [0:NLW-1];             // free-running modulo 2 DL: the difference is the level
  reg [FWW-1:0] el;                                   // the lane of the next stream word
  // ---- taking words: the longest run from lane `el` on with a place, within what is offered, allowed and expected, and never beyond the request
  // after the one the stream is in. Everything about the stream's place in its request is kept in REGISTERS (e_left: words of request ee not yet
  // taken; a_cur: the bank address of its next word), and a cycle moves at most NO words, so every comparison here is with a number of at most NO:
  // no wide arithmetic lies between the link and the stores. (A first version walked through the words of a cycle one after the other and a second
  // computed the request's remainder each cycle; their longest paths were 204 and 139 NAND2 levels against the reference's 97.)
  wire [QPW-1:0] ne = nq(ee);
  wire e_big = (e_left > NO);                                              // more words left in request ee than a cycle can take
  wire [OW-1:0] es = e_left[OW-1:0];                                       // otherwise: how many
  wire n_big = (qn[ne] > NO);
  wire [OW-1:0] ns = qn[ne][OW-1:0];
  wire [OW+1:0] sp_w = {2'b00, es} + ((en > 1) ? (n_big ? NO : {2'b00, ns}) : {(OW+2){1'b0}});
  wire [OW-1:0] tspan = (en == 0) ? {OW{1'b0}} : (e_big || sp_w > NO) ? NO : sp_w[OW-1:0];      // words this cycle may take: the rest of request ee and the next request
  // what follows the number of words taken is SELECTED among candidates computed beside it (one per possible number, 0 .. NO), not computed from it
  reg [16:0] el_m [0:NO]; reg [AW-1:0] ac_p [0:NO]; reg [16:0] nl_m [0:NO]; reg [AW-1:0] na_p [0:NO]; integer cj;
  always @* for (cj = 0; cj <= NO; cj = cj + 1) begin
    el_m[cj] = e_left - cj; ac_p[cj] = a_cur + cj; nl_m[cj] = {1'b0, qn[ne]} - cj; na_p[cj] = qa[ne] + cj;
  end
  reg [OW-1:0] et; reg trun; integer ti; reg [FWW-1:0] tl; reg [DLW:0] tc; reg [OW-1:0] tlim;
  always @* begin
    tlim = eg_count; if (tlim > cfg_ew) tlim = cfg_ew; if (tlim > NO) tlim = NO;
    if (tlim > tspan) tlim = tspan;
    et = {OW{1'b0}}; trun = 1'b1;
    for (ti = 0; ti < NO; ti = ti + 1) begin
      tl = (NLW == 1) ? {FWW{1'b0}} : el + ti[FWW-1:0];
      tc = wp[tl] - rp[tl];
      if (trun && (ti < tlim) && (tc < DL)) et = et + 1'b1; else trun = 1'b0;
    end
    if (!rst_n || flush) et = {OW{1'b0}};
  end
  assign eg_take = et;
  wire [DLW:0] c_el = wp[el] - rp[el];
  assign es_fifo = (eg_count != 0) && (c_el >= DL);
  assign es_nohdr = (eg_count != 0) && (c_el < DL) && (en == 0);      // no accepted request expects a word (the span limit below is zero)
  integer oc; reg [DLW:0] od;
  always @* begin o_fifo = 0; for (oc = 0; oc < NLW; oc = oc + 1) begin od = wp[oc] - rp[oc]; o_fifo = o_fifo + od; end end
  // The word a lane store receives in this cycle (at most one): stream word (lane - el) mod NLW of this cycle, with the address and the mask it has in
  // its request: request ee or, behind its end, the next one. Every word's request, address and mask follow from its position and from registers, in
  // parallel: nothing is carried from one word of the cycle to the next.
  reg [NLW-1:0] in_v; reg [WB*8-1:0] in_d [0:NLW-1]; reg [AW-1:0] in_a [0:NLW-1]; reg [MKW-1:0] in_m [0:NLW-1]; reg [QPW-1:0] in_e [0:NLW-1];
  integer xi, xm, xl; reg [FWW-1:0] xlane; reg [LBW-1:0] xlb; reg xcur, xlast; reg [OW:0] xn;
  always @* begin
    in_v = {NLW{1'b0}};
    for (xl = 0; xl < NLW; xl = xl + 1) begin in_d[xl] = {(WB*8){1'b0}}; in_a[xl] = {AW{1'b0}}; in_m[xl] = {MKW{1'b0}}; in_e[xl] = {QPW{1'b0}}; end
    xlane = {FWW{1'b0}}; xcur = 1'b0; xn = {(OW+1){1'b0}}; xlb = {LBW{1'b0}}; xlast = 1'b0;
    for (xi = 0; xi < NO; xi = xi + 1) if (xi < et) begin
      xlane = (NLW == 1) ? {FWW{1'b0}} : el + xi[FWW-1:0];
      xcur = e_big || (xi < es);                                          // the word is one of request ee
      xn = xi - es;                                                       // otherwise: its index in the next request
      in_v[xlane] = 1'b1; in_d[xlane] = eg_data[xi*WB*8 +: WB*8];
      in_a[xlane] = xcur ? ac_p[xi] : na_p[xn[OW-1:0]];
      in_e[xlane] = xcur ? ee : ne;
      xlb = xcur ? ql[ee] : ql[ne];
      xlast = xcur ? (!e_big && (xi + 1 == es)) : (!n_big && ({1'b0, ns} == xn + 1'b1));
      for (xm = 0; xm < MKW; xm = xm + 1) in_m[xlane][xm] = !(xlast && xlb != {LBW{1'b0}}) || (xm * MASKG < xlb);
    end
  end
  // the stream's place after this cycle's words
  wire t_end1 = (en != 0) && !e_big && (et >= es);                         // request ee is taken completely
  wire [OW-1:0] t_k = et - es;                                            // words of this cycle that belong to the next request
  wire t_end2 = t_end1 && (en > 1) && !n_big && (ns == t_k);               // and the next one too
  wire [QPW-1:0] ee_n = t_end2 ? nq(ne) : t_end1 ? ne : ee;
  wire [QPW:0] en_d = (t_end1 ? 1'b1 : 1'b0) + (t_end2 ? 1'b1 : 1'b0);
  wire [16:0] eleft_n = t_end2 ? {1'b0, qn[nq(ne)]} : t_end1 ? nl_m[t_k] : el_m[et];
  wire [AW-1:0] acur_n = t_end2 ? qa[nq(ne)] : t_end1 ? na_p[t_k] : ac_p[et];
  wire e_none = (en == en_d);                                             // after this cycle the stream is at a request that is not accepted yet: the next acceptance is it
  // ---- the lanes: the head of each store, offered if it belongs to the request that may be written
  reg [DLW:0] hc; integer hl; reg [FPW-1:0] hp;
  always @* for (hl = 0; hl < NLW; hl = hl + 1) begin
    hc = wp[hl] - rp[hl];
    hp = hl * DL + ((DL == 1) ? 0 : rp[hl][DLW-1:0]);
    lw_valid[hl] = (hc != 0) && (fe[hp] == wr_e) && (wn != 0) && !flush;
    lw_addr[hl*AW +: AW] = fa[hp]; lw_data[hl*WB*8 +: WB*8] = fd[hp]; lw_mask[hl*MKW +: MKW] = fm[hp];
  end
  assign o_warb = |(lw_valid & ~lw_grant);
  // the words of request wr_e written in this cycle; the request is completely written when its count reaches zero
  reg [FWW:0] gcnt; integer gi;
  always @* begin gcnt = {(FWW+1){1'b0}}; for (gi = 0; gi < NLW; gi = gi + 1) if (lw_valid[gi] && lw_grant[gi]) gcnt = gcnt + 1'b1; end
  reg [16:0] rm_m [0:NLW]; integer rj;                 // candidates again: the count after 0 .. NLW grants
  always @* for (rj = 0; rj <= NLW; rj = rj + 1) rm_m[rj] = q_rem[wr_e] - rj;
  wire [16:0] rem_n = rm_m[gcnt];
  // the hint: it moves over the lanes granted in this cycle from itself on
  reg [FWW-1:0] wl; assign lw_first = wl;
  reg [FWW:0] wrun; reg wgo; integer wi; reg [FWW-1:0] wx;
  always @* begin
    wrun = {(FWW+1){1'b0}}; wgo = 1'b1;
    for (wi = 0; wi < NLW; wi = wi + 1) begin
      wx = (NLW == 1) ? {FWW{1'b0}} : wl + wi[FWW-1:0];
      if (wgo && lw_valid[wx] && lw_grant[wx]) wrun = wrun + 1'b1; else wgo = 1'b0;
    end
  end
  wire w_adv = (wn != 0) && (q_rem[wr_e] == {{(16-FWW){1'b0}}, gcnt});
  // ---- acknowledgment of the oldest request
  assign k_valid = rst_n && !flush && (wc != 8'd0) && (q_rem[qh] == 17'd0);
  assign k_id = qi[qh]; assign k_epoch = qe[qh];
  integer k, e;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; ee <= {QPW{1'b0}}; wr_e <= {QPW{1'b0}}; wc <= 8'd0; en <= {(QPW+1){1'b0}}; wn <= {(QPW+1){1'b0}}; e_left <= 17'd0; a_cur <= {AW{1'b0}}; el <= {FWW{1'b0}}; wl <= {FWW{1'b0}}; st_illegal <= 1'b0;
    for (k = 0; k < NLW; k = k + 1) begin wp[k] <= {(DLW+1){1'b0}}; rp[k] <= {(DLW+1){1'b0}}; end
    for (e = 0; e < WQ; e = e + 1) q_rem[e] <= 17'd0;
  end else begin
    if (acc) begin
      qa[qt] <= wq_w[AW-1:0]; qn[qt] <= wq_words; ql[qt] <= wq_last; qi[qt] <= wq_id; qe[qt] <= wq_epoch;
      qt <= nq(qt);
      if (wq_words == 16'd0 || (WB > 1 && wq_addr[SBW-1:0] != {SBW{1'b0}}) || (MASKG > 1 && (wq_last % MASKG) != 0)) st_illegal <= 1'b1;
    end
    // words from the stream into the lane stores
    for (k = 0; k < NLW; k = k + 1) if (in_v[k]) begin
      fd[k*DL + ((DL == 1) ? 0 : wp[k][DLW-1:0])] <= in_d[k]; fa[k*DL + ((DL == 1) ? 0 : wp[k][DLW-1:0])] <= in_a[k]; fm[k*DL + ((DL == 1) ? 0 : wp[k][DLW-1:0])] <= in_m[k]; fe[k*DL + ((DL == 1) ? 0 : wp[k][DLW-1:0])] <= in_e[k];
      wp[k] <= wp[k] + 1'b1;
    end
    el <= (NLW == 1) ? {FWW{1'b0}} : el + et[FWW-1:0];
    ee <= ee_n;
    if (acc && e_none) begin e_left <= {1'b0, wq_words}; a_cur <= wq_w[AW-1:0]; end else begin e_left <= eleft_n; a_cur <= acur_n; end
    en <= en + (acc ? 1'b1 : 1'b0) - en_d;
    // grants: the store's read pointer; the request's count; the barrier moves on with the last grant
    for (k = 0; k < NLW; k = k + 1) if (lw_valid[k] && lw_grant[k]) rp[k] <= rp[k] + 1'b1;
    for (e = 0; e < WQ; e = e + 1) begin
      if (acc && qt == e) q_rem[e] <= {1'b0, wq_words};
      else if (wr_e == e && wn != 0) q_rem[e] <= rem_n;
    end
    if (w_adv) wr_e <= nq(wr_e);
    wl <= (NLW == 1) ? {FWW{1'b0}} : wl + wrun[FWW-1:0];
    wn <= wn + (acc ? 1'b1 : 1'b0) - (w_adv ? 1'b1 : 1'b0);
    if (k_valid) qh <= nq(qh);
    wc <= wc + (acc ? 8'd1 : 8'd0) - (k_valid ? 8'd1 : 8'd0);
    if (flush) begin      // port contract version 2: the state after a reset
      qh <= {QPW{1'b0}}; qt <= {QPW{1'b0}}; ee <= {QPW{1'b0}}; wr_e <= {QPW{1'b0}}; wc <= 8'd0; en <= {(QPW+1){1'b0}}; wn <= {(QPW+1){1'b0}}; e_left <= 17'd0; a_cur <= {AW{1'b0}}; el <= {FWW{1'b0}}; wl <= {FWW{1'b0}};
      for (k = 0; k < NLW; k = k + 1) begin wp[k] <= {(DLW+1){1'b0}}; rp[k] <= {(DLW+1){1'b0}}; end
      for (e = 0; e < WQ; e = e + 1) q_rem[e] <= 17'd0;
    end
  end
`ifdef FORMAL_L1
  // For this organisation (formal/pe1_4c.py, group org), as an inductive invariant with every input free: no lane store overflows (a word is taken
  // only into a store with a place: the link is never asked for a word that is then lost), and no more is taken than is offered and allowed.
  // NOT shown inductively here: the counting invariant the reference has (requirements F4, F5); for this organisation the contract is checked
  // bounded, through l1_top (the round trips of group org), and in simulation. docs/43 lists this as a condition of any adoption.
  integer f; reg [DLW:0] f_l;
  always @* if (rst_n) begin
    for (f = 0; f < NLW; f = f + 1) begin f_l = wp[f] - rp[f]; assert (f_l <= DL); end
    assert (eg_take <= eg_count && eg_take <= cfg_ew && eg_take <= NO);
  end
`endif
endmodule
