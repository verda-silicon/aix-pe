// PE-1.5d, obligation C4 / FF8 (docs/61 section 5; docs/65 section 7): the composed DMA-OUT path of stage a (formal/pe1_5a/dmao_path_fv.sv: X1 to X3, D1 to D5,
// all unchanged below) with VALIDATED CONFIGURATION (mechanism M1) and WITHOUT the environmental assumption E1 of stage a. FORMAL ONLY.
//
//   the window   no longer a constant that is assumed to lie inside the capacity: a configuration update (valid bit, lower and upper limit) is FREE IN EVERY CYCLE,
//                valid or not, before the port opens and while it is open. rtl/l1/l1_front.v (CFGV = 1, OWN = 0) is between the PE side and the L1 as in
//                rtl/matrix_subsystem_top.sv: the port guard gets the pending configuration, the transaction guard validates against the active window.
//   X2           "the L1 never refuses a write request that the transaction guard passed" was FALSE at the tag without E1 (finding F-1 of docs/55:
//                path_window_beyond_capacity, an expected counterexample). Here it is asserted with nothing assumed about the configuration.
// Everything else is the harness of stage a, text for text.
module path_cfg_fv #(parameter RESETS = 0, parameter TP = 1, parameter RLAT = 1, parameter CQ = 2, parameter NE = 4) (input wire clk);
  // the L0 side and the engine
  localparam NB0 = 2, D0 = 4, AWD = 3, NLO = 2, ORW = 4, NO = 2, TG0 = 2, DQ = 1, LW = 4, IDW = 2, WB = 1, LBW = 1, OW = 2;
  // the L1
  localparam NB = 2, DEPTH = 2, AW = 2, NLW = 2, WQ = 2, WF = 2, NLR = 1, NI = 1, RQ = 1, RB = 2, IW = 1, TGW = 1, FPW = 1, MKW = 1;
  (* anyseq *) reg rst_pe_any; (* anyseq *) reg rst_l1_any;
  (* anyseq *) reg g_valid; (* anyseq *) reg [AWD-1:0] g_base; (* anyseq *) reg [LW-1:0] g_words; (* anyseq *) reg [LBW-1:0] g_last; (* anyseq *) reg [3:0] g_glg; (* anyseq *) reg [7:0] g_g0; (* anyseq *) reg [31:0] g_l1; (* anyseq *) reg [IDW-1:0] g_id;
  (* anyseq *) reg [NLO-1:0] g_any; (* anyseq *) reg c_ready;
  (* anyseq *) reg [AW:0] cfg_wlo; (* anyseq *) reg [AW:0] cfg_whi; (* anyseq *) reg cfg_valid; (* anyconst *) reg [OW-1:0] cfg_ew; (* anyconst *) reg [7:0] cfg_wmax; (* anyconst *) reg [3:0] cfg_pri;
  (* anyconst *) reg [AW-1:0] fa; (* anyconst *) reg [(1 << AWD)*8-1:0] rom;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_pe = !f_init && !(RESETS != 0 && rst_pe_any);
  wire rst_l1 = !f_init && !(RESETS != 0 && rst_l1_any);
  // ---- link, transaction guard, engine
  wire f_fl_req, f_wq_valid, f_rq_valid, cfg_ok, cfg_err, a_wq_err, a_rq_err, st_ovf; wire [AW:0] f_wlo, f_whi, a_wlo, a_whi; wire [3:0] a_wq_code, a_rq_code;
  wire fl_req, fl_done, link_up, lkab, lrst_n, st_lkerr; wire [7:0] o_aborts;
  wire g_ready, g_err, e_tv, e_tr, e_te, d_valid, c_valid, st_mismatch; wire [2:0] g_code; wire [IDW-1:0] d_id, c_id, sr_id; wire [1:0] c_status; wire [1:0] o_out;
  wire [NLO-1:0] rq_valid; wire [NLO*AWD-1:0] rq_addr; wire [NLO*TG0-1:0] rq_tag; wire [NLO-1:0] rq_grant = rq_valid & g_any;
  wire h_valid, wq_ready, wq_err, sr_valid, busy, o_cwait, o_drop, o_kerr, k_valid; wire [31:0] h_addr; wire [LW-1:0] h_words; wire [LBW-1:0] h_last; wire [IDW-1:0] h_id; wire [1:0] h_epoch, p_epoch, k_epoch; wire [7:0] k_id;
  wire [OW-1:0] e_count, eg_take; wire [NO*WB*8-1:0] e_data; wire [2:0] o_occ, o_resv; wire [10:0] o_egl; wire [2:0] wq_code, rq_code;
  // the L0: latency one, the word of the address
  reg [NLO-1:0] pv; reg [NLO*TG0-1:0] pt; reg [NLO*AWD-1:0] pa; reg [NLO*WB*8-1:0] rs_data; integer l;
  initial pv = {NLO{1'b0}};
  always @(posedge clk) begin pv <= rq_grant; pt <= rq_tag; pa <= rq_addr; end
  always @* for (l = 0; l < NLO; l = l + 1) rs_data[l*8 +: 8] = rom[pa[l*AWD +: AWD]*8 +: 8];
  dma_link u_lk (.clk(clk), .rst_n(rst_pe), .fl_done(fl_done), .lk_err(h_valid && wq_ready && a_wq_err), .fl_req(fl_req), .link_up(link_up), .lkab(lkab), .lrst_n(lrst_n), .st_lkerr(st_lkerr), .o_aborts(o_aborts));
  l0_dma_out_guard #(.NB(NB0), .WB(WB), .DEPTH(D0), .AWD(AWD), .LW(LW), .MASKG(1), .IDW(IDW), .WAW(AW), .NT(DQ + CQ)) u_og (.clk(clk), .rst_n(rst_pe), .link_up(link_up), .lkab(lkab), .cfg_wlo(a_wlo), .cfg_whi(a_whi),
    .g_valid(g_valid), .g_ready(g_ready), .g_err(g_err), .g_code(g_code), .g_base(g_base), .g_words(g_words), .g_last(g_last), .g_glg(g_glg), .g_g0(g_g0), .g_l1(g_l1), .g_id(g_id),
    .t_valid(e_tv), .t_ready(e_tr), .t_err(e_te), .d_valid(d_valid), .d_id(d_id), .c_valid(c_valid), .c_ready(c_ready), .c_id(c_id), .c_status(c_status), .o_out(o_out), .st_mismatch(st_mismatch));
  l0_dma_out #(.NB(NB0), .WB(WB), .DEPTH(D0), .AWD(AWD), .NLO(NLO), .ISS(0), .ORW(ORW), .EGQ(0), .NO(NO), .TGW(TG0), .DQ(DQ), .CQ(CQ), .LW(LW), .L1AW(32), .IDW(IDW), .EPW(2)) u_e (.clk(clk), .rst_n(lrst_n), .cfg_epoch(p_epoch),
    .t_valid(e_tv), .t_ready(e_tr), .t_err(e_te), .t_base(g_base), .t_words(g_words), .t_last(g_last), .t_glg(g_glg), .t_g0(g_g0), .t_l1(g_l1), .t_id(g_id),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(pv), .rs_tag(pt), .rs_data(rs_data),
    .h_valid(h_valid), .h_ready(wq_ready), .h_addr(h_addr), .h_words(h_words), .h_last(h_last), .h_id(h_id), .h_epoch(h_epoch), .e_count(e_count), .e_data(e_data), .e_take(eg_take),
    .k_valid(k_valid), .k_id(k_id[IDW-1:0]), .k_epoch(k_epoch), .d_valid(d_valid), .d_id(d_id), .sr_valid(sr_valid), .sr_id(sr_id), .busy(busy), .o_occ(o_occ), .o_resv(o_resv), .o_cwait(o_cwait), .o_drop(o_drop), .o_kerr(o_kerr), .o_eglevel(o_egl));
  // ---- the front of the L1's port (PE-1.5d): configuration validity; requests pass (OWN = 0)
  l1_front #(.NP(1), .WB(WB), .AW(AW), .CAPW(NB * DEPTH), .RQ(RQ), .WQ(WQ), .NI(NI), .CFGV(1), .OWN(0), .R(2), .GW(2)) u_f (.clk(clk), .rst_n(rst_l1),
    .cfg_valid(cfg_valid), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .cfg_manage(1'b0), .cfg_ok(cfg_ok), .cfg_err(cfg_err), .fl_req(fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi), .a_wlo(a_wlo), .a_whi(a_whi),
    .rq_valid(1'b0), .rq_addr(32'd0), .rq_words(16'd0), .rq_tok(3'd0), .rq_err(a_rq_err), .rq_code(a_rq_code), .wq_valid(h_valid), .wq_addr(h_addr), .wq_words({{(16-LW){1'b0}}, h_words}), .wq_tok(3'd0), .wq_err(a_wq_err), .wq_code(a_wq_code),
    .i_rq_valid(f_rq_valid), .i_rq_ready(rq_ready), .i_rq_err(rq_err), .i_rq_code(rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(wq_ready), .i_wq_err(wq_err), .i_wq_code(wq_code),
    .o_open(o_open), .fl_done(fl_done), .k_valid(k_valid), .ig_count(ig_count), .ig_take(1'b0),
    .rc_valid(1'b0), .rc_ready(), .rc_op(2'd0), .rc_ent(1'b0), .rc_lo({(AW+1){1'b0}}), .rc_hi({(AW+1){1'b0}}), .rc_wr(1'b0), .rc_rdm(1'b0), .rc_gen(2'd0), .rc_err(), .rc_code(), .rc_state(), .rc_gout(),
    .o_state(), .o_gen(), .o_used(), .st_ovf(st_ovf));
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
  reg [7:0] nacc, ndone, nsr; reg pclosed; reg [2:0] abq;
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
    if (cov) begin
      for (j = NE - 1; j >= 0; j = j - 1) if (!nv[j] && (j == 0 || nv[j-1])) begin nv[j] = 1'b1; nw[j] = 1'b0; nd[j] = 1'b0; nx[j*8 +: 8] = rom[src*8 +: 8]; ns[j*8 +: 8] = na; end
    end
    if (acc) na = na + 8'd1;
    if (dead_now) begin nd = nv; ndn = na; end                                         // what is not complete now never completes; later descriptors start a new count
    if (!rst_pe) begin na = 8'd0; ndn = 8'd0; end
    if (pclosed) begin nv = {NE{1'b0}}; nw = {NE{1'b0}}; nd = {NE{1'b0}}; end           // the port was closed for a cycle: nothing of before can be written any more
    ev_v <= nv; ev_w <= nw; ev_d <= nd; ev_x <= nx; ev_s <= ns; nacc <= na; ndone <= ndn;
    nsr <= !rst_pe ? 8'd0 : dead_now ? na : nsr + (sr_valid ? 8'd1 : 8'd0);
    pclosed <= !o_open || !rst_l1;
    abq <= {abq[1:0], dead_now || !lrst_n || !rst_l1};
  end
  initial begin ev_v = 0; ev_w = 0; ev_d = 0; nacc = 0; ndone = 0; nsr = 0; pclosed = 1'b1; abq = 3'b111; end
  always @* begin
    later = 1'b0; for (i = 1; i < NE; i = i + 1) if (ev_v[i]) later = 1'b1;
    if (rst_pe && rst_l1) begin
      assume (!(cov && ev_v[NE-1]));                                                   // the harness holds NE covering descriptors; the bound does not need more
      // ---- X1, X2, X3: what one block assumes of its neighbour, asserted at the boundary
      assert (!(e_tv && e_tr && e_te));                                                // X1
      assert (!(h_valid && wq_ready && a_wq_err));                                     // X2: with NOTHING assumed about the configuration
      assert (!st_ovf);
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
      cover (cfg_err && o_open && ev_v[0] && !ev_w[0]);                               // an INVALID update while a watched descriptor is outstanding: it completes all the same (FD21)
      cover (cfg_err && cfg_whi > NB * DEPTH && !o_open);                             // a limit beyond the capacity is offered before the port opens (the situation of finding F-1)
    end
  end
  // covers that exist only with resets (an abort caused by a reset of the L1 is raised IN the L1's reset cycle, so these are not restricted to cycles outside that reset)
  generate if (RESETS != 0) begin : g_rc
    always @* if (rst_pe) cover (lkab && ev_v[0] && !ev_w[0]);                    // an abort finds the watched word not yet written
    always @* if (rst_pe && rst_l1) cover (pclosed && ev_v[0] && ev_d[0] && ev_w[0]);               // ... or written although its descriptor never completes (committed words stay)
  end endgenerate
endmodule
