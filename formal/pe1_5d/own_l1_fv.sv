// PE-1.5d, rows FD1, FD2, FD3, FD7, FD12, FD14 composed with the L1 (docs/61 section 4): rtl/l1/l1_front.v (CFGV = 1, OWN = 1) in front of rtl/l1/l1_top.v (unchanged,
// port contract version 2: guards, channels, interconnect, banks), two ports. BOUNDED. FORMAL ONLY.
//
// Environment: NOTHING is assumed. Free in every cycle and on both ports: configuration updates (valid or not), flush requests, read and write requests with any
// address, length, token, identifier and epoch, the words offered and taken, region control operations with any arguments; RESETS = 1: the L1's reset.
//
// The reference is built from the CONTROL CHANNEL alone, not from the table: for every entry, the range, writer and readers of the last ACQUIRE that was accepted
// (`g_*`), and the entry's state as the L1 reports it. One symbolic word address `fa`.
//   B1  ONE WRITER (OI-2, OI-1): a bank WRITE to `fa` for port p happens only while an entry that is WRITING or RETIRING covers `fa` and names p as its writer
//   B2  READERS (OI-3, VP-1): a bank READ of `fa` for port p happens only while an entry that is not FREE covers `fa`; if that entry is WRITING, p is its writer;
//       otherwise p is one of its readers or its writer. So a dependent consumer reads no word of a region before the region is sealed, whether or not the
//       word is already committed (visibility is not permission, FD7), and a refused request causes no bank access (FD2)
//   B3  OI-1 seen from outside: the ranges of the entries that are not FREE are pairwise disjoint and inside the capacity
//   B4  NO REUSE UNDER AN OLD REQUEST (OI-6, FD14): an entry is acquired again only when it is FREE; with B1 and B2: after a range is acquired again, no bank access
//       of a port that the NEW generation does not name can touch it
//   B5  the count of outstanding read requests in the front never overflows (the bound RQF of rtl/l1/l1_front.v)
module own_l1_fv #(parameter TP = 1, parameter RLAT = 1, parameter RESETS = 0, parameter PRM = 0, parameter RCM = 0, parameter POL = 1, parameter PRIF = 0, parameter RBM = 0, parameter ORG = 0) (input wire clk);
  localparam NP = 2, NB = 2, DEPTH = 2, AW = 2, CAPW = 4, WB = 1, NI = 1, NO = 1, NLR = 1, NLW = 1, RQ = 1, WQ = 2, RB = 2, WF = 2, IW = 1, OW = 1, TGW = 1, FPW = 1, MKW = 1, LBW = 1;
  localparam R = 2, GW = 2, RW = 1, PW = 1, TKW = RW + GW;
  (* anyseq *) reg rst_any; (* anyseq *) reg [NP-1:0] cfg_valid, cfg_manage, fl_req, rq_valid, wq_valid, rc_valid; (* anyseq *) reg [NP*(AW+1)-1:0] cfg_wlo, cfg_whi, rc_lo, rc_hi;
  (* anyseq *) reg [NP*32-1:0] rq_addr, wq_addr; (* anyseq *) reg [NP*16-1:0] rq_words, wq_words; (* anyseq *) reg [NP*TKW-1:0] rq_tok, wq_tok; (* anyseq *) reg [NP*8-1:0] wq_id; (* anyseq *) reg [NP*2-1:0] wq_epoch, rc_op;
  (* anyseq *) reg [NP*IW-1:0] ig_take; (* anyseq *) reg [NP*OW-1:0] eg_count; (* anyseq *) reg [NP*NO*8-1:0] eg_data; (* anyseq *) reg [NP*RW-1:0] rc_ent; (* anyseq *) reg [NP*PW-1:0] rc_wr; (* anyseq *) reg [NP*NP-1:0] rc_rdm; (* anyseq *) reg [NP*GW-1:0] rc_gen;
  (* anyconst *) reg [AW-1:0] fa; (* anyconst *) reg [NP*4-1:0] cfg_pri; (* anyseq *) reg [NP*4-1:0] cfg_pri_s;      // PRIF (stage e, FE5): the arbitration levels FREE IN EVERY CYCLE, which covers every hint
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire [NP-1:0] c_rq_ready, c_wq_ready, rc_rvalid; reg [NP-1:0] f_a1, f_a2; reg [NP*2-1:0] f_o1, f_o2; reg [NP*RW-1:0] f_e1, f_e2; reg [NP*(AW+1)-1:0] f_l1, f_l2, f_h1, f_h2; reg [NP*PW-1:0] f_w1, f_w2; reg [NP*NP-1:0] f_r1, f_r2;
  wire [NP-1:0] cfg_ok, cfg_err, f_fl_req, f_rq_valid, f_wq_valid, a_rq_err, a_wq_err, g_rq_err, g_wq_err, rq_ready, wq_ready, o_open, fl_done, k_valid, rc_ready, rc_err, st_illegal;
  wire [NP*(AW+1)-1:0] f_wlo, f_whi, a_wlo, a_whi; wire [NP*4-1:0] a_rq_code, a_wq_code, rc_code; wire [NP*3-1:0] g_rq_code, g_wq_code; wire [NP*IW-1:0] ig_count; wire [NP*NI*8-1:0] ig_data; wire [NP*OW-1:0] eg_take;
  wire [NP*8-1:0] k_id, o_rout, o_wout; wire [NP*2-1:0] k_epoch, p_epoch, rc_state; wire [NP*GW-1:0] rc_gout; wire [R*2-1:0] o_state; wire [R*GW-1:0] o_gen; wire [RW:0] o_used; wire st_ovf;
  wire [NP*(TGW+1)-1:0] o_rocc, o_rinfl; wire [NP*(FPW+1)-1:0] o_wfifo; wire [NP-1:0] o_rwwin, o_rwarb, o_rwlink, o_wwarb, es_fifo, es_nohdr;
  wire [NP*NLR-1:0] ob_rvalid, ob_rgrant; wire [NP*NLW-1:0] ob_wvalid, ob_wgrant; wire [NP*NLW*AW-1:0] ob_waddr; wire [NP*NLW*MKW-1:0] ob_wmask; wire [NB-1:0] b_rd, b_wr; wire [NB*2*NP-1:0] b_req, b_gnt;
  wire [NP*32-1:0] g_rq_addr, g_wq_addr; wire [NP*16-1:0] g_rq_words, g_wq_words;
  l1_front #(.NP(NP), .WB(WB), .AW(AW), .CAPW(CAPW), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(1), .OWN(1), .R(R), .GW(GW), .PR(PRM), .RC(RCM), .RB(RBM)) u_f (.g_rq_addr(g_rq_addr), .g_rq_words(g_rq_words), .g_wq_addr(g_wq_addr), .g_wq_words(g_wq_words), .rq_ready(c_rq_ready), .wq_ready(c_wq_ready), .rc_rvalid(rc_rvalid),.clk(clk), .rst_n(rst_n),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err), .fl_req(fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi), .a_wlo(a_wlo), .a_whi(a_whi),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_words(rq_words), .rq_tok(rq_tok), .rq_err(a_rq_err), .rq_code(a_rq_code), .wq_valid(wq_valid), .wq_addr(wq_addr), .wq_words(wq_words), .wq_tok(wq_tok), .wq_err(a_wq_err), .wq_code(a_wq_code),
    .i_rq_valid(f_rq_valid), .i_rq_ready(rq_ready), .i_rq_err(g_rq_err), .i_rq_code(g_rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(wq_ready), .i_wq_err(g_wq_err), .i_wq_code(g_wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(ig_take),
    .rc_valid(rc_valid), .rc_ready(rc_ready), .rc_op(rc_op), .rc_ent(rc_ent), .rc_lo(rc_lo), .rc_hi(rc_hi), .rc_wr(rc_wr), .rc_rdm(rc_rdm), .rc_gen(rc_gen), .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout),
    .o_state(o_state), .o_gen(o_gen), .o_used(o_used), .st_ovf(st_ovf));
  l1_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(NP), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(POL), .BND(4), .CV(2), .ORG(ORG)) u_l1 (.clk(clk), .rst_n(rst_n),
    .fl_req(f_fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(f_wlo), .cfg_whi(f_whi), .rq_err(g_rq_err), .rq_code(g_rq_code), .wq_err(g_wq_err), .wq_code(g_wq_code), .o_open(o_open),
    .cfg_iw({NP{1'b1}}), .cfg_ew({NP{1'b1}}), .cfg_rmax({NP{8'd1}}), .cfg_wmax({NP{8'd2}}), .cfg_pri(PRIF ? cfg_pri_s : cfg_pri), .rq_valid(f_rq_valid), .rq_ready(rq_ready), .rq_addr(g_rq_addr), .rq_words(g_rq_words), .rq_last({NP{1'b0}}),
    .ig_count(ig_count), .ig_data(ig_data), .ig_take(ig_take), .wq_valid(f_wq_valid), .wq_ready(wq_ready), .wq_addr(g_wq_addr), .wq_words(g_wq_words), .wq_last({NP{1'b0}}), .wq_id(wq_id), .wq_epoch(wq_epoch),
    .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .st_illegal(st_illegal), .o_rout(o_rout), .o_wout(o_wout), .o_rocc(o_rocc), .o_rinfl(o_rinfl), .o_wfifo(o_wfifo),
    .o_rwwin(o_rwwin), .o_rwarb(o_rwarb), .o_rwlink(o_rwlink), .o_wwarb(o_wwarb), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .ob_rvalid(ob_rvalid), .ob_rgrant(ob_rgrant), .ob_wvalid(ob_wvalid), .ob_wgrant(ob_wgrant), .ob_waddr(ob_waddr),
    .ob_wmask(ob_wmask), .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  // ---- probe: the word addresses the read lanes ask the interconnect for (a wire of the unchanged L1; connected by the driver)
  wire [NP*NLR*AW-1:0] p_lqa; (* anyseq *) reg [NP*NLR*AW-1:0] pf_p_lqa; \$pos #(.A_SIGNED(0), .A_WIDTH(NP*NLR*AW), .Y_WIDTH(NP*NLR*AW)) pb_p_lqa (.A(pf_p_lqa), .Y(p_lqa));
  // ---- the reference: what the accepted ACQUIREs said
  reg [AW:0] g_lo [0:R-1]; reg [AW:0] g_hi [0:R-1]; reg [PW-1:0] g_wr [0:R-1]; reg [NP-1:0] g_rd [0:R-1]; reg [1:0] f_st [0:R-1]; reg f_pv;
  integer i, p, n; reg hit_w, ok_w, hit_r, ok_r; reg [1:0] s;
  initial begin f_pv = 1'b0; f_a1 = 0; f_a2 = 0; end
  // an accepted ACQUIRE as the reference sees it: in the cycle of its answer, with the arguments it was given
  wire [NP*RW-1:0] a_e = (RCM != 0) ? f_e2 : rc_ent; wire [NP*(AW+1)-1:0] a_l = (RCM != 0) ? f_l2 : rc_lo; wire [NP*(AW+1)-1:0] a_h = (RCM != 0) ? f_h2 : rc_hi; wire [NP*PW-1:0] a_w = (RCM != 0) ? f_w2 : rc_wr; wire [NP*NP-1:0] a_r = (RCM != 0) ? f_r2 : rc_rdm;
  wire [NP*2-1:0] a_o = (RCM != 0) ? f_o2 : rc_op; reg [NP-1:0] a_ok; integer ap;
  always @* for (ap = 0; ap < NP; ap = ap + 1) a_ok[ap] = rc_rvalid[ap] && !rc_err[ap] && a_o[ap*2 +: 2] == 2'd0;
  always @(posedge clk) begin
    f_pv <= rst_n;
    // the arguments of the operations accepted in the last two cycles (registered control operations answer two cycles after the acceptance, clause RC-5)
    f_a1 <= rst_n ? (rc_valid & rc_ready) : {NP{1'b0}}; f_a2 <= rst_n ? f_a1 : {NP{1'b0}}; f_o1 <= rc_op; f_o2 <= f_o1; f_e1 <= rc_ent; f_e2 <= f_e1; f_l1 <= rc_lo; f_l2 <= f_l1; f_h1 <= rc_hi; f_h2 <= f_h1; f_w1 <= rc_wr; f_w2 <= f_w1; f_r1 <= rc_rdm; f_r2 <= f_r1;
    for (p = 0; p < NP; p = p + 1) if (rst_n && a_ok[p]) begin
      g_lo[a_e[p*RW +: RW]] <= a_l[p*(AW+1) +: AW+1]; g_hi[a_e[p*RW +: RW]] <= a_h[p*(AW+1) +: AW+1]; g_wr[a_e[p*RW +: RW]] <= a_w[p*PW +: PW]; g_rd[a_e[p*RW +: RW]] <= a_r[p*NP +: NP];
    end
    for (n = 0; n < R; n = n + 1) f_st[n] <= o_state[n*2 +: 2];
  end
  // the reference as of THIS cycle: with registered control operations the answer of an ACQUIRE comes in the first cycle in which the entry is WRITING (clause RC-5), so
  // the arguments of an ACQUIRE answered now already describe the entry
  reg [AW:0] ge_lo [0:R-1]; reg [AW:0] ge_hi [0:R-1]; reg [PW-1:0] ge_wr [0:R-1]; reg [NP-1:0] ge_rd [0:R-1]; integer en_, ep_;
  always @* for (en_ = 0; en_ < R; en_ = en_ + 1) begin
    ge_lo[en_] = g_lo[en_]; ge_hi[en_] = g_hi[en_]; ge_wr[en_] = g_wr[en_]; ge_rd[en_] = g_rd[en_];
    for (ep_ = 0; ep_ < NP; ep_ = ep_ + 1) if (RCM != 0 && a_ok[ep_] && a_e[ep_*RW +: RW] == en_) begin ge_lo[en_] = a_l[ep_*(AW+1) +: AW+1]; ge_hi[en_] = a_h[ep_*(AW+1) +: AW+1]; ge_wr[en_] = a_w[ep_*PW +: PW]; ge_rd[en_] = a_r[ep_*NP +: NP]; end
  end
  always @* if (rst_n) begin
    for (p = 0; p < NP; p = p + 1) begin
      // B1
      hit_w = 1'b0; for (i = 0; i < NLW; i = i + 1) if (ob_wgrant[p*NLW + i] && ob_waddr[(p*NLW + i)*AW +: AW] == fa) hit_w = 1'b1;
      ok_w = 1'b0; for (n = 0; n < R; n = n + 1) begin s = o_state[n*2 +: 2]; if ((s == 2'd1 || s == 2'd3) && ge_lo[n] <= {1'b0, fa} && {1'b0, fa} < ge_hi[n] && ge_wr[n] == p) ok_w = 1'b1; end
      if (hit_w) assert (ok_w);
      // B2
      hit_r = 1'b0; for (i = 0; i < NLR; i = i + 1) if (ob_rgrant[p*NLR + i] && p_lqa[(p*NLR + i)*AW +: AW] == fa) hit_r = 1'b1;
      ok_r = 1'b0; for (n = 0; n < R; n = n + 1) begin s = o_state[n*2 +: 2];
        if (s != 2'd0 && ge_lo[n] <= {1'b0, fa} && {1'b0, fa} < ge_hi[n] && ((s == 2'd1) ? (ge_wr[n] == p) : (ge_rd[n][p] || ge_wr[n] == p))) ok_r = 1'b1; end
      if (hit_r) assert (ok_r);
      // B4: an accepted ACQUIRE finds its entry FREE
      if (RCM == 0 && a_ok[p]) assert (o_state[a_e[p*RW +: RW]*2 +: 2] == 2'd0);      // (with registered operations the answer comes a cycle after the entry became WRITING: B3 and the table's T5 say the same)
      cover (hit_w && o_state[1:0] == 2'd1);                                                                         // a word is committed into a WRITING region
      cover (hit_r && o_state[1:0] == 2'd2 && ge_wr[0] != p);                                                         // a reader reads a SEALED region
      cover (hit_r && o_state[1:0] == 2'd1);                                                                         // the writer reads its own WRITING region
      cover (rq_valid[p] && c_rq_ready[p] && a_rq_err[p] && a_rq_code[p*4 +: 4] == 4'd9 && o_state[1:0] == 2'd1);      // a reader's request for a WRITING region is refused STATE
      cover (hit_w && o_state[1:0] == 2'd3);                                                                         // a write commits into a RETIRING region (released, or its manager flushed, with the write outstanding)
      cover (hit_r && o_state[1:0] == 2'd3);
    end
    // B3
    for (n = 0; n < R; n = n + 1) if (o_state[n*2 +: 2] != 2'd0) begin
      assert (ge_lo[n] < ge_hi[n] && {28'd0, ge_hi[n]} <= CAPW);
      for (i = 0; i < R; i = i + 1) if (n < i && o_state[i*2 +: 2] != 2'd0) assert (ge_hi[n] <= ge_lo[i] || ge_hi[i] <= ge_lo[n]);
    end
    assert (!st_ovf);                                                                                                // B5
    cover (f_pv && f_st[0] == 2'd3 && o_state[1:0] == 2'd0);                                                         // a retirement completes
    cover (f_pv && f_st[0] == 2'd3 && o_state[1:0] == 2'd0 && o_wout[7:0] == 8'd0 && o_wout[15:8] == 8'd0 && f_st[1] != 2'd0);
  end
endmodule
