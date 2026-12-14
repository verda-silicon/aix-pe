// Formal harness of rtl/dma/l0_dma_in.v: the DMA-IN path end to end, bounded (PE-1.4 closure; plan section 13.4; docs/39 clauses IN-1 to IN-5, PW-3).
// FORMAL ONLY. Environment: descriptors are free (legal or not, any identifier, in any cycle); the L1 accepts a read request in any cycle; the source
// stream offers any number of words in any cycle, but never more than the read requests issued so far still owe, in their order; the banks grant any
// write lane in any cycle; the issuer takes outcomes in any cycle. No abort in this harness (the link is up): aborts are in the module's invariant and
// in the protocol scenarios.
//   The harness keeps two models of its own: the read requests the controller issued (which L1 word every stream word is), and the descriptors that
//   were accepted (which L0 word gets which L1 word). One symbolic L1 word address `xa` holds the symbolic value `xv`: the stream carries `xv` whenever
//   the word of `xa` comes.
//   E1  every L0 write is a word of the descriptor being written: its address is the physical address of one of the descriptor's logical words (no write
//       outside the descriptor's region), and at most one grant per word
//   E2  if that word's L1 source is `xa`, its valid bytes are `xv`, and its mask is the full mask or, for the last word of a descriptor with a partial
//       last word, exactly the mask of the valid bytes (clause PW-3: the other bytes of the L0 word are not written)
//   E3  a descriptor completes (d_valid) only when every one of its words was granted, in the cycle of the last grant
//   E4  read requests are issued in descriptor order, each with the descriptor's L1 address, words and last-word bytes
//   E5  outcomes come in descriptor order, with the descriptor's identifier, status OK
module l0_dma_in_fv #(parameter NB = 2, parameter WB = 2, parameter DEPTH = 4, parameter AWD = 3, parameter NWL = 2, parameter DQ = 2, parameter OQ = 2, parameter LW = 3, parameter MASKG = 1, parameter IDW = 2, parameter WAW = 4) (input wire clk);
  localparam MKW = WB / MASKG, CW = $clog2(NWL + 1), LBW = $clog2(WB + 1), NBL = (NB > 1) ? $clog2(NB) : 0, NQ = 4, QW = 2, MAXW = (1 << LW) - 1, XW = WAW + 1;      // XW: an L1 word address inside any window (the window's limit has WAW + 1 bits)
  (* anyseq *) reg t_valid; (* anyseq *) reg [AWD-1:0] t_base; (* anyseq *) reg [LW-1:0] t_words; (* anyseq *) reg [LBW-1:0] t_last; (* anyseq *) reg [3:0] t_glg; (* anyseq *) reg [7:0] t_g0; (* anyseq *) reg [WAW+1:0] t_l1w; (* anyseq *) reg [IDW-1:0] t_id;
  (* anyseq *) reg rq_ready; (* anyseq *) reg [CW-1:0] s_count; (* anyseq *) reg [NWL*WB*8-1:0] s_data; (* anyseq *) reg [NWL-1:0] w_grant; (* anyseq *) reg c_ready;
  (* anyconst *) reg [WAW:0] cfg_wlo; (* anyconst *) reg [WAW:0] cfg_whi; (* anyconst *) reg [XW-1:0] xa; (* anyconst *) reg [WB*8-1:0] xv;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init;
  wire t_ready, t_err, rq_valid, c_valid, d_valid, busy, lk_err; wire [2:0] t_code; wire [31:0] rq_addr; wire [15:0] rq_words; wire [LBW-1:0] rq_last; wire [CW-1:0] s_take;
  wire [NWL-1:0] w_valid; wire [NWL*AWD-1:0] w_addr; wire [NWL*WB*8-1:0] w_data; wire [NWL*MKW-1:0] w_mask; wire [IDW-1:0] c_id; wire [1:0] c_status; wire [23:0] o_owed;
  wire [31:0] t_l1 = {{(30-WAW){1'b0}}, t_l1w} << $clog2(WB);
  l0_dma_in #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NWL(NWL), .DQ(DQ), .OQ(OQ), .LW(LW), .MASKG(MASKG), .IDW(IDW), .WAW(WAW)) dut (.clk(clk), .rst_n(rst_n), .link_up(1'b1), .lkab(1'b0), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi),
    .t_valid(t_valid), .t_ready(t_ready), .t_err(t_err), .t_code(t_code), .t_base(t_base), .t_words(t_words), .t_last(t_last), .t_glg(t_glg), .t_g0(t_g0), .t_l1(t_l1), .t_id(t_id),
    .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_err(1'b0), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last), .s_count(s_count), .s_data(s_data), .s_take(s_take),
    .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(w_grant), .c_valid(c_valid), .c_ready(c_ready), .c_id(c_id), .c_status(c_status), .d_valid(d_valid), .busy(busy), .lk_err(lk_err),
    .o_out(), .o_iss(), .o_owed(o_owed));
  function [AWD-1:0] fphys; input [AWD-1:0] u; input [3:0] g; input [7:0] o; begin fphys = ((u >> g) * NB) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  function [QW-1:0] nx; input [QW-1:0] q; begin nx = q + 1'b1; end endfunction
  // ---- model B: the accepted descriptors, oldest first (NQ = 4 places: more than the controller can hold)
  reg [AWD-1:0] db [0:NQ-1]; reg [LW-1:0] dn [0:NQ-1]; reg [LBW-1:0] dl [0:NQ-1]; reg [3:0] dg [0:NQ-1]; reg [7:0] dz [0:NQ-1]; reg [XW-1:0] da [0:NQ-1]; reg [IDW-1:0] di [0:NQ-1];
  reg [QW-1:0] bh, bt, bi, bo; reg [QW:0] bc, bic, boc;      // bh: being written; bi: next to be issued; bo: next outcome
  reg [LW:0] hc; reg seen;                                    // words of the head already granted; the word whose source is xa was granted
  wire acc = t_valid && t_ready && !t_err && rst_n;
  // ---- model A: the read requests issued and not yet delivered completely
  reg [NQ*XW-1:0] ra; reg [NQ*LW-1:0] rn; reg [QW-1:0] rh, rt; reg [QW:0] rc; reg [LW:0] roff; reg [7:0] owed;      // (ra, rn packed: chained look-ups into one memory are a loop for the SMT backend)
  wire iss = rq_valid && rq_ready && rst_n;
  // (every block has temporaries of its own)
  integer xa_, xc_, ic_, lc_, xk_, ik_, lk_; reg [QW-1:0] ea, ec; reg [QW:0] na, nc; reg [LW:0] oa, oc; reg found; reg [LW:0] gc, gk; reg [LW-1:0] ix; reg [MKW-1:0] em; reg sc;
  always @* begin
    assume (s_count <= NWL); assume ({4'd0, s_count} <= owed);
    ea = rh; na = rc; oa = roff;                              // the stream: the word of xa carries xv
    for (xa_ = 0; xa_ < NWL; xa_ = xa_ + 1) if (xa_ < s_count && na != 0) begin
      if (ra[ea*XW +: XW] + {{(XW-LW-1){1'b0}}, oa} == xa) assume (s_data[xa_*WB*8 +: WB*8] == xv);
      oa = oa + 1'b1; if (oa == {1'b0, rn[ea*LW +: LW]}) begin oa = 0; ea = nx(ea); na = na - 1'b1; end
    end
  end
  always @(posedge clk) if (!rst_n) begin bh <= 0; bt <= 0; bi <= 0; bo <= 0; bc <= 0; bic <= 0; boc <= 0; hc <= 0; seen <= 1'b0; rh <= 0; rt <= 0; rc <= 0; roff <= 0; owed <= 8'd0; end else begin
    if (acc) begin db[bt] <= t_base; dn[bt] <= t_words; dl[bt] <= t_last; dg[bt] <= t_glg; dz[bt] <= t_g0; da[bt] <= t_l1w[XW-1:0]; di[bt] <= t_id; bt <= nx(bt); end
    bc <= bc + (acc ? 1'b1 : 1'b0) - (d_valid ? 1'b1 : 1'b0);
    bic <= bic + (acc ? 1'b1 : 1'b0) - (iss ? 1'b1 : 1'b0); if (iss) bi <= nx(bi);
    boc <= boc + (acc ? 1'b1 : 1'b0) - ((c_valid && c_ready) ? 1'b1 : 1'b0); if (c_valid && c_ready) bo <= nx(bo);
    if (iss) begin ra[rt*XW +: XW] <= rq_addr[XW+$clog2(WB)-1:$clog2(WB)]; rn[rt*LW +: LW] <= rq_words[LW-1:0]; rt <= nx(rt); end
    ec = rh; nc = rc; oc = roff;
    for (xc_ = 0; xc_ < NWL; xc_ = xc_ + 1) if (xc_ < s_take && nc != 0) begin oc = oc + 1'b1; if (oc == {1'b0, rn[ec*LW +: LW]}) begin oc = 0; ec = nx(ec); nc = nc - 1'b1; end end
    rh <= ec; rc <= nc + (iss ? 1'b1 : 1'b0); roff <= oc;
    owed <= owed + (iss ? {{(8-LW){1'b0}}, rq_words[LW-1:0]} : 8'd0) - {{(8-CW){1'b0}}, s_take};
    gc = hc; sc = seen;
    for (lc_ = 0; lc_ < NWL; lc_ = lc_ + 1) if (w_valid[lc_] && w_grant[lc_]) begin gc = gc + 1'b1; for (ic_ = 0; ic_ < MAXW; ic_ = ic_ + 1) if (ic_ < dn[bh] && fphys(db[bh] + ic_[AWD-1:0], dg[bh], dz[bh]) == w_addr[lc_*AWD +: AWD] && da[bh] + ic_[XW-1:0] == xa) sc = 1'b1; end
    if (d_valid) begin bh <= nx(bh); hc <= 0; seen <= 1'b0; end else begin hc <= gc; seen <= sc; end
  end
  initial begin bh = 0; bt = 0; bi = 0; bo = 0; bc = 0; bic = 0; boc = 0; hc = 0; seen = 1'b0; rh = 0; rt = 0; rc = 0; roff = 0; owed = 8'd0; end
  always @* begin
    gk = hc; found = 1'b0; ix = {LW{1'b0}}; em = {MKW{1'b0}};      // (defaults: no latch)
    if (rst_n) begin
    for (lk_ = 0; lk_ < NWL; lk_ = lk_ + 1) if (w_valid[lk_] && w_grant[lk_]) begin
      assert (bc != 0);                                                                                                           // E1: a descriptor is being written
      found = 1'b0; ix = {LW{1'b0}};
      for (ik_ = 0; ik_ < MAXW; ik_ = ik_ + 1) if (ik_ < dn[bh] && fphys(db[bh] + ik_[AWD-1:0], dg[bh], dz[bh]) == w_addr[lk_*AWD +: AWD]) begin found = 1'b1; ix = ik_[LW-1:0]; end
      assert (found);                                                                                                             // E1: inside the descriptor's region
      for (xk_ = 0; xk_ < MKW; xk_ = xk_ + 1) em[xk_] = !(ix == dn[bh] - 1'b1 && dl[bh] != {LBW{1'b0}}) || (xk_ * MASKG < dl[bh]);
      assert (w_mask[lk_*MKW +: MKW] == em);                                                                                      // E2: the mask
      if (da[bh] + {{(XW-LW){1'b0}}, ix} == xa) begin
        assert (!seen);                                                                                                           // E1: once
        for (xk_ = 0; xk_ < WB; xk_ = xk_ + 1) if (em[xk_ / MASKG]) assert (w_data[lk_*WB*8 + xk_*8 +: 8] == xv[xk_*8 +: 8]);      // E2: the data
      end
      gk = gk + 1'b1;
    end
    assert (gk <= {1'b0, dn[bh]} || bc == 0);
    if (d_valid) assert (bc != 0 && gk == {1'b0, dn[bh]});                                                                        // E3
    if (rq_valid) begin assert (bic != 0); assert (rq_addr == ({{(32-XW){1'b0}}, da[bi]} << $clog2(WB)) && rq_words[LW-1:0] == dn[bi] && rq_words[15:LW] == 0 && rq_last == dl[bi]); end      // E4
    if (c_valid) assert (boc != 0 && c_id == di[bo] && c_status == 2'd0);                                                         // E5
    // reachability: a partial last word whose source is the watched word is written; two descriptors finish; a refusal between two acceptances
    cover (d_valid && seen && dl[bh] != {LBW{1'b0}});
    cover (d_valid && bh == 2'd1);
    cover (t_err && bc != 0);
    cover (c_valid && c_ready && bo == 2'd1);
    end
  end
endmodule
