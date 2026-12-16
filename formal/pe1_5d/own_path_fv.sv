// PE-1.5d, rows FD10, FD15, FD16, FD18 (docs/61 section 4; docs/65 sections 2 and 9): the composed DMA-OUT path UNDER REGION OWNERSHIP, bounded. FORMAL ONLY.
//
//   rtl/dma/l0_dma_out_b.v (the read-out engine, variant B) behind rtl/dma/l0_dma_out_guard_b.v, rtl/dma/dma_link.v, rtl/l1/l1_front.v (CFGV = 1, OWN = 1:
//   rtl/l1/l1_cfg.v, rtl/l1/l1_own.v) and rtl/l1/l1_top.v under port contract version 2, wired as in rtl/matrix_subsystem_top.sv with L1OWN = 1.
//
// The harness is that of stage a (formal/pe1_5a/dmao_path_fv.sv) with its reference moved from ADMISSION to AUTHORIZATION: a descriptor that covers the symbolic
// address `fa` is held when the transaction guard admits it and enters the list of expected writes only when the L1 ACCEPTS its write request. A descriptor the
// L1 refuses for ownership never enters the list, so D1 ("no foreign write") says that a denied descriptor writes nothing.
// Environment: as stage a, and in addition, free in every cycle: the descriptor's token and seal flag; configuration updates, valid or not; region control
// operations of a manager on the same port (ACQUIRE, SEAL, RELEASE, QUERY with any arguments), which give way to the seal operation of the transaction guard.
// Nothing is assumed about tokens, regions or the order of control operations and descriptors.
//   X1, X3, D1 to D5   as stage a, with "accepted" read as "authorized"
//   X2   the L1 never refuses a write request of the engine for a reason of docs/39 (window, alignment, identifier, epoch): no link error from this side
//   O1   DA-2: while no authorized descriptor is incomplete, the engine asks for no L0 read and releases no source; source releases never exceed authorizations
//   O2   RF-3, FD10: a refusal for ownership is not a link error and aborts nothing; FD16: no more DENIED outcomes than refusals
//   O3   AQ-3: an outcome says `sealed` only with status OK
//   O4   the sticky fault flags of the ownership logic stay clear (count overflow, guard mismatch)
// Bounded: the claims hold for the first DEPTH cycles from reset of this small configuration (2 table entries, generation width 2, one port).
module own_path_fv #(parameter RESETS = 0, parameter BYP = 0, parameter PRM = 0, parameter RCM = 0,      // PRM, RCM: the registered permission check and control operations (PE-1.5d.1)
                      parameter TP = 1, parameter RLAT = 1, parameter CQ = 2, parameter NE = 4) (input wire clk);
  // the L0 side and the engine
  localparam NB0 = 2, D0 = 4, AWD = 3, NLO = 2, ORW = 4, NO = 2, TG0 = 2, DQ = 1, LW = 4, IDW = 2, WB = 1, LBW = 1, OW = 2;
  // the L1
  localparam NB = 2, DEPTH = 2, AW = 2, NLW = 2, WQ = 2, WF = 2, NLR = 1, NI = 1, RQ = 1, RB = 2, IW = 1, TGW = 1, FPW = 1, MKW = 1;
  localparam OR = 2, OG = 2, ORW_ = 1, TKW = ORW_ + OG;      // the region table: entries, generation width, token
  (* anyseq *) reg rst_pe_any; (* anyseq *) reg rst_l1_any;
  (* anyseq *) reg g_valid; (* anyseq *) reg [AWD-1:0] g_base; (* anyseq *) reg [LW-1:0] g_words; (* anyseq *) reg [LBW-1:0] g_last; (* anyseq *) reg [3:0] g_glg; (* anyseq *) reg [7:0] g_g0; (* anyseq *) reg [31:0] g_l1; (* anyseq *) reg [IDW-1:0] g_id;
  (* anyseq *) reg [NLO-1:0] g_any; (* anyseq *) reg c_ready;
  (* anyseq *) reg [AW:0] cfg_wlo; (* anyseq *) reg [AW:0] cfg_whi; (* anyseq *) reg cfg_valid, cfg_manage; (* anyseq *) reg [TKW-1:0] g_tok; (* anyseq *) reg g_seal;
  (* anyseq *) reg m_valid; (* anyseq *) reg [1:0] m_op; (* anyseq *) reg [ORW_-1:0] m_ent; (* anyseq *) reg [AW:0] m_lo, m_hi; (* anyseq *) reg m_wr, m_rdm; (* anyseq *) reg [OG-1:0] m_gen; (* anyconst *) reg [OW-1:0] cfg_ew; (* anyconst *) reg [7:0] cfg_wmax; (* anyconst *) reg [3:0] cfg_pri;
  (* anyconst *) reg [AW-1:0] fa; (* anyconst *) reg [(1 << AWD)*8-1:0] rom;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  reg f_up; initial f_up = 1'b0; always @(posedge clk) f_up <= link_up;      // the link was up in the cycle before
  wire rst_pe = !f_init && !(RESETS != 0 && rst_pe_any);
  wire rst_l1 = !f_init && !(RESETS != 0 && rst_l1_any);
  // ---- link, transaction guard, engine
  wire f_fl_req, f_wq_valid, f_rq_valid, cfg_ok, cfg_err, a_wq_err, a_rq_err, st_ovf, x_valid, c_sealed, og_rc_valid, o_await; wire [AW:0] f_wlo, f_whi, a_wlo, a_whi; wire [3:0] a_wq_code, a_rq_code, rc_code; wire [IDW-1:0] x_id;
  wire [TKW-1:0] h_tok; wire [ORW_-1:0] og_rc_ent; wire [OG-1:0] og_rc_gen, rc_gout; wire rc_ready, rc_err; wire [1:0] rc_state; wire [OR*2-1:0] own_state; wire [OR*OG-1:0] own_gen; wire [ORW_:0] own_used;
  wire cw_ready, rc_rvalid_;                                                         // the write request's ready as the PE sees it (the front's); an answer of the control channel
  // one control channel for the guard's seal and the free manager (one port here). With registered operations the answers come two cycles after the acceptances: the
  // harness keeps the two issuers apart (an operation of one is not offered while one of the other is in flight), so that each answer has one addressee
  reg [1:0] og_fl, m_fl; initial begin og_fl = 2'b00; m_fl = 2'b00; end
  wire og_go = og_rc_valid && (RCM == 0 || m_fl == 2'b00); wire m_go = m_valid && !og_rc_valid && (RCM == 0 || og_fl == 2'b00);
  always @(posedge clk) begin og_fl <= {og_fl[0], og_go && rc_ready}; m_fl <= {m_fl[0], m_go && rc_ready}; end
  wire den = a_wq_err && a_wq_code[3];                                               // the refusal of this cycle is for ownership
  wire fl_req, fl_done, link_up, lkab, lrst_n, st_lkerr; wire [7:0] o_aborts;
  wire g_ready, g_err, e_tv, e_tr, e_te, d_valid, c_valid, st_mismatch; wire [2:0] g_code; wire [IDW-1:0] d_id, c_id, sr_id; wire [1:0] c_status; wire [2:0] o_out;
  wire [NLO-1:0] rq_valid; wire [NLO*AWD-1:0] rq_addr; wire [NLO*TG0-1:0] rq_tag; wire [NLO-1:0] rq_grant = rq_valid & g_any;
  wire h_valid, wq_ready, wq_err, sr_valid, busy, o_cwait, o_drop, o_kerr, k_valid; wire [31:0] h_addr; wire [LW-1:0] h_words; wire [LBW-1:0] h_last; wire [IDW-1:0] h_id; wire [1:0] h_epoch, p_epoch, k_epoch; wire [7:0] k_id;
  wire [OW-1:0] e_count, eg_take; wire [NO*WB*8-1:0] e_data; wire [2:0] o_occ, o_resv; wire [10:0] o_egl; wire [2:0] wq_code, rq_code;
  // the L0: latency one, the word of the address
  reg [NLO-1:0] pv; reg [NLO*TG0-1:0] pt; reg [NLO*AWD-1:0] pa; reg [NLO*WB*8-1:0] rs_data; integer l;
  initial pv = {NLO{1'b0}};
  always @(posedge clk) begin pv <= rq_grant; pt <= rq_tag; pa <= rq_addr; end
  always @* for (l = 0; l < NLO; l = l + 1) rs_data[l*8 +: 8] = rom[pa[l*AWD +: AWD]*8 +: 8];
  dma_link u_lk (.clk(clk), .rst_n(rst_pe), .fl_done(fl_done), .lk_err(h_valid && cw_ready && a_wq_err && !den), .fl_req(fl_req), .link_up(link_up), .lkab(lkab), .lrst_n(lrst_n), .st_lkerr(st_lkerr), .o_aborts(o_aborts));
  l0_dma_out_guard_b #(.NB(NB0), .WB(WB), .DEPTH(D0), .AWD(AWD), .LW(LW), .MASKG(1), .IDW(IDW), .WAW(AW), .NT(DQ + CQ + 1), .RW(ORW_), .GW(OG)) u_og (.clk(clk), .rst_n(rst_pe), .link_up(link_up), .lkab(lkab), .cfg_wlo(a_wlo), .cfg_whi(a_whi),
    .g_valid(g_valid), .g_ready(g_ready), .g_err(g_err), .g_code(g_code), .g_base(g_base), .g_words(g_words), .g_last(g_last), .g_glg(g_glg), .g_g0(g_g0), .g_l1(g_l1), .g_id(g_id), .g_tok(g_tok), .g_seal(g_seal),
    .t_valid(e_tv), .t_ready(e_tr), .t_err(e_te), .d_valid(d_valid), .d_id(d_id), .x_valid(x_valid), .x_id(x_id), .c_valid(c_valid), .c_ready(c_ready), .c_id(c_id), .c_status(c_status), .c_sealed(c_sealed),
    .rc_valid(og_rc_valid), .rc_ready(rc_ready && og_go), .rc_rvalid(rc_rvalid_ && (RCM == 0 ? og_go : og_fl[1])), .rc_err(rc_err), .rc_ent(og_rc_ent), .rc_gen(og_rc_gen), .o_out(o_out), .st_mismatch(st_mismatch));
  l0_dma_out_b #(.NB(NB0), .WB(WB), .DEPTH(D0), .AWD(AWD), .NLO(NLO), .ISS(0), .ORW(ORW), .EGQ(0), .NO(NO), .TGW(TG0), .DQ(DQ), .CQ(CQ), .LW(LW), .L1AW(32), .IDW(IDW), .EPW(2), .TKW(TKW), .BYP(BYP)) u_e (.clk(clk), .rst_n(lrst_n), .cfg_epoch(p_epoch),
    .t_valid(e_tv), .t_ready(e_tr), .t_err(e_te), .t_base(g_base), .t_words(g_words), .t_last(g_last), .t_glg(g_glg), .t_g0(g_g0), .t_l1(g_l1), .t_id(g_id), .t_tok(g_tok),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(pv), .rs_tag(pt), .rs_data(rs_data),
    .h_valid(h_valid), .h_ready(cw_ready), .h_addr(h_addr), .h_words(h_words), .h_last(h_last), .h_id(h_id), .h_epoch(h_epoch), .h_tok(h_tok), .h_ref(a_wq_err), .h_den(den), .x_valid(x_valid), .x_id(x_id),
    .e_count(e_count), .e_data(e_data), .e_take(eg_take),
    .k_valid(k_valid), .k_id(k_id[IDW-1:0]), .k_epoch(k_epoch), .d_valid(d_valid), .d_id(d_id), .sr_valid(sr_valid), .sr_id(sr_id), .busy(busy), .o_occ(o_occ), .o_resv(o_resv), .o_cwait(o_cwait), .o_drop(o_drop), .o_kerr(o_kerr), .o_eglevel(o_egl), .o_await(o_await));
  // ---- the front of the L1's port: validated configuration and the region table. The control channel: the transaction guard's seal, else the free manager
  l1_front #(.NP(1), .WB(WB), .AW(AW), .CAPW(NB * DEPTH), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(1), .OWN(1), .R(OR), .GW(OG), .PR(PRM), .RC(RCM)) u_f (.rq_ready(), .wq_ready(cw_ready), .rc_rvalid(rc_rvalid_),.clk(clk), .rst_n(rst_l1),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(cfg_manage), .cfg_ok(cfg_ok), .cfg_err(cfg_err), .fl_req(fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi), .a_wlo(a_wlo), .a_whi(a_whi),
    .rq_valid(1'b0), .rq_addr(32'd0), .rq_words(16'd0), .rq_tok({TKW{1'b0}}), .rq_err(a_rq_err), .rq_code(a_rq_code), .wq_valid(h_valid), .wq_addr(h_addr), .wq_words({{(16-LW){1'b0}}, h_words}), .wq_tok(h_tok), .wq_err(a_wq_err), .wq_code(a_wq_code),
    .i_rq_valid(f_rq_valid), .i_rq_ready(rq_ready), .i_rq_err(rq_err), .i_rq_code(rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(wq_ready), .i_wq_err(wq_err), .i_wq_code(wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(1'b0),
    .rc_valid(og_go || m_go), .rc_ready(rc_ready), .rc_op(og_go ? 2'd1 : m_op), .rc_ent(og_go ? og_rc_ent : m_ent), .rc_lo(m_lo), .rc_hi(m_hi), .rc_wr(m_wr), .rc_rdm(m_rdm), .rc_gen(og_go ? og_rc_gen : m_gen),
    .rc_err(rc_err), .rc_code(rc_code), .rc_state(rc_state), .rc_gout(rc_gout), .o_state(own_state), .o_gen(own_gen), .o_used(own_used), .st_ovf(st_ovf));
  // ---- the L1, port 0
  wire rq_ready, rq_err, o_open, st_illegal; wire [IW-1:0] ig_count; wire [NI*8-1:0] ig_data; wire [7:0] o_rout, o_wout; wire [TGW:0] o_rocc, o_rinfl; wire [FPW:0] o_wfifo; wire o_rwwin, o_rwarb, o_rwlink, o_wwarb, es_fifo, es_nohdr;
  wire [NLR-1:0] ob_rvalid, ob_rgrant; wire [NLW-1:0] ob_wvalid, ob_wgrant; wire [NLW*AW-1:0] ob_waddr; wire [NLW*MKW-1:0] ob_wmask; wire [NB-1:0] b_rd, b_wr; wire [NB*2-1:0] b_req, b_gnt;
  l1_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(1), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(1), .BND(4), .CV(2)) u_l1 (.clk(clk), .rst_n(rst_l1),
    .fl_req(f_fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(f_wlo), .cfg_whi(f_whi), .rq_err(rq_err), .rq_code(rq_code), .wq_err(wq_err), .wq_code(wq_code), .o_open(o_open),
    .cfg_iw(1'b1), .cfg_ew(cfg_ew), .cfg_rmax(8'd1), .cfg_wmax(cfg_wmax), .cfg_pri(cfg_pri), .rq_valid(f_rq_valid), .rq_ready(rq_ready), .rq_addr(32'd0), .rq_words(16'd0), .rq_last(1'b0),
    .ig_count(ig_count), .ig_data(ig_data), .ig_take(1'b0), .wq_valid(f_wq_valid), .wq_ready(wq_ready), .wq_addr(h_addr), .wq_words({{(16-LW){1'b0}}, h_words}), .wq_last(h_last), .wq_id({{(8-IDW){1'b0}}, h_id}), .wq_epoch(h_epoch),
    .eg_count(e_count), .eg_data(e_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .st_illegal(st_illegal), .o_rout(o_rout), .o_wout(o_wout), .o_rocc(o_rocc), .o_rinfl(o_rinfl), .o_wfifo(o_wfifo),
    .o_rwwin(o_rwwin), .o_rwarb(o_rwarb), .o_rwlink(o_rwlink), .o_wwarb(o_wwarb), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .ob_rvalid(ob_rvalid), .ob_rgrant(ob_rgrant), .ob_wvalid(ob_wvalid), .ob_wgrant(ob_wgrant), .ob_waddr(ob_waddr),
    .ob_wmask(ob_wmask), .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  // ---- probes: the write lanes' data and the bank words of the unchanged L1 (connected by the driver; see formal/pe1_5a.py)
  wire [NLW*8-1:0] p_lwd; (* anyseq *) reg [NLW*8-1:0] pf_p_lwd; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW*8), .Y_WIDTH(NLW*8)) pb_p_lwd (.A(pf_p_lwd), .Y(p_lwd));
  wire [NB*DEPTH*8-1:0] p_mem; (* anyseq *) reg [NB*DEPTH*8-1:0] pf_p_mem; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*DEPTH*8), .Y_WIDTH(NB*DEPTH*8)) pb_p_mem (.A(pf_p_mem), .Y(p_mem));
  wire [7:0] m_fa = p_mem[(fa[0] * DEPTH + fa[1]) * 8 +: 8];      // bank = address mod 2, row = address div 2 (formal/pe1_5a/amap_fv.sv)
  // ---- the reference: the descriptors that cover `fa`, oldest first
  function [AWD-1:0] phys; input [AWD-1:0] u; input [3:0] g; input [7:0] o; begin phys = ((u >> g) * NB0) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  wire acc = g_valid && g_ready && !g_err;
  wire [32:0] off33 = {31'd0, fa} - {1'b0, g_l1};                                     // the position of `fa` in the destination run (WB = 1: a byte address is a word address)
  wire cov = acc && ({1'b0, g_l1} <= {31'd0, fa}) && (off33 < {29'd0, g_words});
  wire [AWD-1:0] src = phys(g_base + off33[AWD-1:0], g_glg, g_g0);
  reg [NE-1:0] ev_v, ev_w, ev_d; reg [NE*8-1:0] ev_x; reg [NE*8-1:0] ev_s;              // valid, written, dead (aborted); the expected word; the descriptor's number
  reg [7:0] nacc, ndone, nsr; reg pclosed; reg [2:0] abq;      // nacc: descriptors AUTHORIZED
  reg pd_v, pd_c; reg [7:0] pd_x; reg [7:0] nxd, ncd;                                 // the admitted descriptor whose request is not answered yet (the engine queues one); refusals for ownership, DENIED outcomes
  wire h_fire = h_valid && cw_ready; wire h_acc = h_fire && !a_wq_err;                // the request is answered; AUTHORIZED
  integer i, j; reg [NE-1:0] nv, nw, nd; reg [NE*8-1:0] nx, ns; reg hit; reg [7:0] wdat; reg wmsk; reg found; reg [7:0] na, ndn;
  reg wr_ok, done_ok, mem_ok, later;
  // the bank write to `fa` of this cycle, if any (one bank, so at most one)
  always @* begin
    hit = 1'b0; wdat = 8'd0; wmsk = 1'b0;
    for (i = 0; i < NLW; i = i + 1) if (ob_wgrant[i] && ob_waddr[i*AW +: AW] == fa) begin hit = 1'b1; wdat = p_lwd[i*8 +: 8]; wmsk = ob_wmask[i]; end
  end
  // the oldest entry whose word is not written (index NE: none), and the oldest entry
  reg [2:0] fu; reg [2:0] fh;
  always @* begin
    fu = 3'd4; fh = 3'd4;
    for (i = NE - 1; i >= 0; i = i - 1) begin if (ev_v[i] && !ev_w[i]) fu = i[2:0]; if (ev_v[i]) fh = i[2:0]; end
  end
  // entries are kept compact: entry 0 is the oldest
  wire dead_now = lkab || !rst_pe;                                                    // every descriptor that is not complete ends without a completion
  always @(posedge clk) begin
    nv = ev_v; nw = ev_w; nd = ev_d; nx = ev_x; ns = ev_s; na = nacc; ndn = ndone;
    if (hit && fu != 3'd4) nw[fu] = 1'b1;
    if (d_valid && rst_pe) begin
      if (nv[0] && !nd[0] && ns[0 +: 8] == ndn) begin                                  // the completed descriptor covers `fa`: its entry leaves
        for (j = 0; j < NE - 1; j = j + 1) begin nv[j] = nv[j+1]; nw[j] = nw[j+1]; nd[j] = nd[j+1]; nx[j*8 +: 8] = nx[(j+1)*8 +: 8]; ns[j*8 +: 8] = ns[(j+1)*8 +: 8]; end
        nv[NE-1] = 1'b0;
      end
      ndn = ndn + 8'd1;
    end
    if (h_acc && pd_v && pd_c) begin
      for (j = NE - 1; j >= 0; j = j - 1) if (!nv[j] && (j == 0 || nv[j-1])) begin nv[j] = 1'b1; nw[j] = 1'b0; nd[j] = 1'b0; nx[j*8 +: 8] = pd_x; ns[j*8 +: 8] = na; end
    end
    if (h_acc) na = na + 8'd1;
    if (dead_now) begin nd = nv; ndn = na; end                                         // what is not complete now never completes; later descriptors start a new count
    if (!rst_pe) begin na = 8'd0; ndn = 8'd0; end
    if (pclosed) begin nv = {NE{1'b0}}; nw = {NE{1'b0}}; nd = {NE{1'b0}}; end           // the port was closed for a cycle: nothing of before can be written any more
    ev_v <= nv; ev_w <= nw; ev_d <= nd; ev_x <= nx; ev_s <= ns; nacc <= na; ndone <= ndn;
    nsr <= !rst_pe ? 8'd0 : dead_now ? na : nsr + (sr_valid ? 8'd1 : 8'd0);
    pclosed <= !o_open || !rst_l1;
    if (dead_now || h_fire) pd_v <= 1'b0; else if (acc) begin pd_v <= 1'b1; pd_c <= cov; pd_x <= rom[src*8 +: 8]; end
    nxd <= !rst_pe ? 8'd0 : nxd + (x_valid ? 8'd1 : 8'd0); ncd <= !rst_pe ? 8'd0 : ncd + ((c_valid && c_ready && c_status == 2'd3) ? 8'd1 : 8'd0);
    abq <= {abq[1:0], dead_now || !lrst_n || !rst_l1};
  end
  initial begin ev_v = 0; ev_w = 0; ev_d = 0; nacc = 0; ndone = 0; nsr = 0; pclosed = 1'b1; abq = 3'b111; pd_v = 0; nxd = 0; ncd = 0; end
  always @* begin
    later = 1'b0; for (i = 1; i < NE; i = i + 1) if (ev_v[i]) later = 1'b1;
    if (rst_pe && rst_l1) begin
      assume (!(cov && ev_v[NE-2]));                                                   // the harness holds NE covering descriptors; the bound does not need more
      // ---- X1, X2, X3: what one block assumes of its neighbour, asserted at the boundary
      assert (!(e_tv && e_tr && e_te));                                                // X1
      assert (!(h_valid && cw_ready && a_wq_err && !den));                             // X2: never refused for a reason of docs/39
      // ---- O1 to O4
      if (abq == 3'b000 && nacc == ndone) assert (rq_valid == {NLO{1'b0}} && !sr_valid);  // O1: nothing is read and nothing released without an authorized descriptor
      assert (nsr <= nacc);                                                            //     source releases never exceed authorizations
      if (RESETS == 0) assert (!st_lkerr && !lkab || !f_up);                           // O2: a refusal for ownership never aborts the link
      assert (ncd <= nxd);                                                             //     no DENIED outcome without a refusal for ownership
      if (c_valid && c_sealed) assert (c_status == 2'd0);                              // O3
      assert (!st_ovf);                                                                // O4
      if (abq == 3'b000) assert (!o_kerr);                                             // X3 (not in the cycles around an abort or a reset: the engine is cleared before the port is flushed)
      assert (!st_mismatch);
      if (k_valid) assert (k_id[7:IDW] == {(8-IDW){1'b0}});
      // ---- D1
      if (hit) begin
        assert (fu != 3'd4);                                                           // a descriptor covering `fa` is waiting for this write: no foreign write, no duplicate, D5
        if (fu != 3'd4) begin assert (wdat == ev_x[fu*8 +: 8]); assert (wmsk); end      // its L0 word, a full mask; the oldest unwritten one: stream order
      end
      // ---- D2, D3, D4
      if (d_valid) begin
        assert (k_valid && k_id[IDW-1:0] == d_id && k_epoch == p_epoch);               // D3
        assert (nsr + (sr_valid ? 8'd1 : 8'd0) > ndone);                               // D4: this descriptor's source release has happened (or happens now)
        if (ev_v[0] && !ev_d[0] && ev_s[0 +: 8] == ndone) begin
          assert (ev_w[0]);                                                            // D2: its word for `fa` is written
          if (!later) assert (m_fa == ev_x[0 +: 8]);                                   //     and is what the bank holds
        end
      end
      if (ev_v[0] && !ev_d[0]) assert (ev_s[0 +: 8] >= ndone);                         // no covering descriptor is passed over by the completions
    end
    if (rst_pe && rst_l1) begin
      cover (hit && fu != 3'd4);                                                       // the watched word is committed
      cover (d_valid && ev_v[0] && !ev_d[0] && ev_s[0 +: 8] == ndone && !later);       // a descriptor covering `fa` completes; the bank word is checked
      cover (sr_valid && !d_valid);                                                    // the source is released in a cycle without a completion
      cover (c_valid && c_ready && c_status == 2'd0);                                  // the outcome OK reaches the issuer
      cover (ev_v[1]);                                                                 // two descriptors covering `fa` outstanding
      cover (x_valid);                                                                 // a descriptor is refused for ownership
      cover (c_valid && c_ready && c_status == 2'd3);                                  // ... and its outcome DENIED reaches the issuer
      cover (c_valid && c_ready && c_status == 2'd3 && nacc != 8'd0);                  // ... after another descriptor was authorized on the same link (FD10)
      cover (c_valid && c_ready && c_sealed);                                          // a seal by completion
      cover (rc_rvalid_ && (RCM == 0 ? og_go : og_fl[1]) && rc_err);                                       // the seal by completion refused (the region released meanwhile, or another write outstanding)
      cover (d_valid && own_state[fa[0] ? 3 : 1] && own_state[fa[0] ? 2 : 0]);         // a descriptor completes while an entry is RETIRING (released with it outstanding: PM-6)
      cover (sr_valid && h_valid && !cw_ready);                                        // a source released while the NEXT descriptor still waits for its authorization
    end
  end
  // covers that exist only with resets (an abort caused by a reset of the L1 is raised IN the L1's reset cycle, so these are not restricted to cycles outside that reset)
  generate if (RESETS != 0) begin : g_rc
    always @* if (rst_pe) cover (lkab && ev_v[0] && !ev_w[0]);                    // an abort finds the watched word not yet written
    always @* if (rst_pe && rst_l1) cover (pclosed && ev_v[0] && ev_d[0] && ev_w[0]);               // ... or written although its descriptor never completes (committed words stay)
  end endgenerate
endmodule
