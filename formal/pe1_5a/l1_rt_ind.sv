// PE-1.5a, FA8 (acceptance criterion AC-48): the READ HALF of the round trip through rtl/l1/l1_top.v under port contract version 2, as an INDUCTIVE
// invariant of the composed L1 (port guard, read channel, write channel, interconnect, banks; all unchanged). FORMAL ONLY.
//
// The driver (formal/pe1_5a.py, `probes`) connects the wires p_* to the registers of the flattened, unchanged RTL. Nothing is assumed about the L1: the
// environment is that of formal/pe1_4c/l1_top_v2_fv.sv (requests free and not necessarily legal, the flush request free in every cycle, any window,
// the consumer takes any number of offered words, the write stream offers any words; with RESETS = 1 a reset in any cycle). In particular the
// assumption of rtl/l1/l1_rd.v's own formal block (a granted read returns after RLAT cycles on its lane with its tag) is NOT assumed here: the
// responses are those of the real interconnect, whose pipeline registers are probed.
//
// THE CLAIM (delivery safety). `fa` is a symbolic word address. `fm` is the history of the bank word at `fa` as the bank port sees it (the granted
// writes for `fa` under their masks; known from the first complete write on). A WATCHED WORD is chosen freely among the words of accepted read
// requests whose address is `fa`: at the acceptance the harness notes, from what a CLIENT can see only, how many words the stream still owes before it
// (`wd`: words accepted and not yet taken, plus the offset in the request; it decreases by the words taken).
//   R1  the stream never offers the watched word before the read channel has been granted a bank read for it, the response has returned and is stored;
//   R2  that bank read is a read of `fa` (the lane's address is `fa`), and
//   R3  the word the stream offers at the watched position is the bank word at `fa` AS IT WAS IN THE CYCLE OF THAT BANK READ (`wval` = `fm` then).
// So a word delivered for an accepted read of `fa` is the content the memory had at one cycle between the acceptance and the delivery, namely when the
// interconnect read the bank for it. Nothing is said here about which WRITE STREAM word that content is: that is the write half (docs/55).
//
// THE INVARIANT that makes R1 to R3 inductive (every line is an assertion; none is an assumption):
//   B   the bank word at `fa` is the history `fm` (as formal/pe1_5a/xbar_pipe_ind.sv, P1)
//   F   the flush: while the port is not open the read channel is in its reset state from the second cycle on, and the interconnect's read pipeline has
//       drained before the port can open again (so no response of a read granted before a flush exists when the port opens: clauses FL-2, FL-3)
//   C   the read channel's own invariant (the one of rtl/l1/l1_rd.v's formal block, requirement F1 of PE-1.4), restated on the probed registers with the
//       REAL response pipeline in place of the assumed one: places in use = stream positions issued and not taken; reads in flight = reserved places
//   A   the client's count agrees with the channel: words owed = distance of the request on the lanes + its words + the queued requests' words
//   W   where the watched word is: waiting (in the queue or on the lanes, not yet granted, its address `fa`), in flight (in the pipeline stage of its age,
//       its tag the place of its stream position, the bank's output register holding `wval`), or stored (its place valid and holding `wval`)
// A proof by induction of these assertions holds for every reachable state of this configuration; no depth is involved. The configuration is small
// (two banks of two one-byte words, two lanes, two requests, a store of four): the result is a result for this configuration (docs/55, section on
// abstraction and parameters).
module l1_rt_ind #(parameter NB = 2, parameter DEPTH = 2, parameter WB = 1, parameter TP = 0, parameter RLAT = 2, parameter NI = 2, parameter NO = 2, parameter NLR = 2, parameter NLW = 2, parameter RQ = 2, parameter WQ = 2,
                   parameter RB = 4, parameter WF = 2, parameter POL = 1, parameter RESETS = 0, parameter MAXW = 3) (input wire clk);
  localparam AW = $clog2(NB * DEPTH), IW = $clog2(NI + 1), OW = $clog2(NO + 1), LBW = $clog2(WB + 1), TGW = (RB > 1) ? $clog2(RB) : 1, FPW = (WF > 1) ? $clog2(WF) : 1, MKW = WB, QW = (RQ > 1) ? $clog2(RQ) : 1, VW = (WQ > 1) ? $clog2(WQ) : 1,
             SH = $clog2(WB), FWW = (NLW > 1) ? $clog2(NLW) : 1, SQ = TGW + 2, BWD = (NB > 1) ? $clog2(NB) : 1, DW = (DEPTH > 1) ? $clog2(DEPTH) : 1, LW = (NLR > 1) ? $clog2(NLR) : 1;
  // ---- the environment of formal/pe1_4c/l1_top_v2_fv.sv
  (* anyseq *) reg rst_any; (* anyseq *) reg fl_req; (* anyconst *) reg [AW:0] cfg_wlo; (* anyconst *) reg [AW:0] cfg_whi; (* anyseq *) reg [1:0] rq_hi; (* anyseq *) reg [1:0] wq_hi;
  (* anyseq *) reg rq_valid; (* anyseq *) reg [AW-1:0] rq_wa; (* anyseq *) reg [15:0] rq_words; (* anyseq *) reg [IW-1:0] take_a;
  (* anyseq *) reg wq_valid; (* anyseq *) reg [AW-1:0] wq_wa; (* anyseq *) reg [15:0] wq_words; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch; (* anyseq *) reg [OW-1:0] eg_count; (* anyseq *) reg [NO*WB*8-1:0] eg_data;
  (* anyconst *) reg [IW-1:0] cfg_iw; (* anyconst *) reg [OW-1:0] cfg_ew; (* anyconst *) reg [7:0] cfg_rmax; (* anyconst *) reg [7:0] cfg_wmax; (* anyconst *) reg [3:0] cfg_pri; (* anyconst *) reg [AW-1:0] fa;
  (* anyseq *) reg pick;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire fl_done, rq_err, wq_err, o_open; wire [1:0] p_epoch; wire [2:0] rq_code, wq_code;
  wire [AW+1:0] rq_wx = {rq_hi, rq_wa}, wq_wx = {wq_hi, wq_wa};
  wire rq_ready, wq_ready, k_valid, st_illegal; wire [IW-1:0] ig_count; wire [NI*WB*8-1:0] ig_data; wire [OW-1:0] eg_take; wire [7:0] k_id, o_rout, o_wout; wire [1:0] k_epoch;
  wire [TGW:0] o_rocc, o_rinfl; wire [FPW:0] o_wfifo; wire o_rwwin, o_rwarb, o_rwlink, o_wwarb, es_fifo, es_nohdr; wire [NLR-1:0] ob_rvalid, ob_rgrant; wire [NLW-1:0] ob_wvalid, ob_wgrant; wire [NLW*AW-1:0] ob_waddr; wire [NLW*MKW-1:0] ob_wmask;
  wire [NB-1:0] b_rd, b_wr; wire [NB*2-1:0] b_req, b_gnt;
  always @* begin assume (take_a <= ig_count); assume (eg_count <= NO); assume (rq_words <= MAXW); assume (wq_words <= MAXW); end
  l1_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(1), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(POL), .BND(4), .CV(2)) dut (.clk(clk), .rst_n(rst_n), .fl_req(fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .rq_err(rq_err), .rq_code(rq_code), .wq_err(wq_err), .wq_code(wq_code), .o_open(o_open),
    .cfg_iw(cfg_iw), .cfg_ew(cfg_ew), .cfg_rmax(cfg_rmax), .cfg_wmax(cfg_wmax), .cfg_pri(cfg_pri), .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_addr({{(32-AW-2-SH){1'b0}}, rq_wx} << SH), .rq_words(rq_words), .rq_last({LBW{1'b0}}),
    .ig_count(ig_count), .ig_data(ig_data), .ig_take(take_a), .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_addr({{(32-AW-2-SH){1'b0}}, wq_wx} << SH), .wq_words(wq_words), .wq_last({LBW{1'b0}}), .wq_id(wq_id), .wq_epoch(wq_epoch),
    .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .st_illegal(st_illegal), .o_rout(o_rout), .o_wout(o_wout), .o_rocc(o_rocc), .o_rinfl(o_rinfl), .o_wfifo(o_wfifo),
    .o_rwwin(o_rwwin), .o_rwarb(o_rwarb), .o_rwlink(o_rwlink), .o_wwarb(o_wwarb), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .ob_rvalid(ob_rvalid), .ob_rgrant(ob_rgrant), .ob_wvalid(ob_wvalid), .ob_wgrant(ob_wgrant), .ob_waddr(ob_waddr),
    .ob_wmask(ob_wmask), .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  // ---- probes: registers and lane wires of the unchanged RTL. Each probe is the output of a buffer cell (pb_*) whose input the driver connects to the named register or
  //      wire. A probe left unconnected would be a free value and could only make an assertion FAIL: no assumption is made on a probe anywhere
  wire [SQ-1:0] p_hs; (* anyseq *) reg [SQ-1:0] pf_p_hs; \$pos #(.A_SIGNED(0), .A_WIDTH(SQ), .Y_WIDTH(SQ)) pb_p_hs (.A(pf_p_hs), .Y(p_hs)); wire [SQ-1:0] p_cs; (* anyseq *) reg [SQ-1:0] pf_p_cs; \$pos #(.A_SIGNED(0), .A_WIDTH(SQ), .Y_WIDTH(SQ)) pb_p_cs (.A(pf_p_cs), .Y(p_cs)); wire p_cv; (* anyseq *) reg pf_p_cv; \$pos #(.A_SIGNED(0), .A_WIDTH(1), .Y_WIDTH(1)) pb_p_cv (.A(pf_p_cv), .Y(p_cv)); wire p_cdone; (* anyseq *) reg pf_p_cdone; \$pos #(.A_SIGNED(0), .A_WIDTH(1), .Y_WIDTH(1)) pb_p_cdone (.A(pf_p_cdone), .Y(p_cdone)); wire [AW-1:0] p_cbase; (* anyseq *) reg [AW-1:0] pf_p_cbase; \$pos #(.A_SIGNED(0), .A_WIDTH(AW), .Y_WIDTH(AW)) pb_p_cbase (.A(pf_p_cbase), .Y(p_cbase)); wire [15:0] p_cwords; (* anyseq *) reg [15:0] pf_p_cwords; \$pos #(.A_SIGNED(0), .A_WIDTH(16), .Y_WIDTH(16)) pb_p_cwords (.A(pf_p_cwords), .Y(p_cwords)); wire [NLR*17-1:0] p_lw; (* anyseq *) reg [NLR*17-1:0] pf_p_lw; \$pos #(.A_SIGNED(0), .A_WIDTH(NLR*17), .Y_WIDTH(NLR*17)) pb_p_lw (.A(pf_p_lw), .Y(p_lw));
  wire [RQ*AW-1:0] p_qa; (* anyseq *) reg [RQ*AW-1:0] pf_p_qa; \$pos #(.A_SIGNED(0), .A_WIDTH(RQ*AW), .Y_WIDTH(RQ*AW)) pb_p_qa (.A(pf_p_qa), .Y(p_qa)); wire [RQ*16-1:0] p_qn; (* anyseq *) reg [RQ*16-1:0] pf_p_qn; \$pos #(.A_SIGNED(0), .A_WIDTH(RQ*16), .Y_WIDTH(RQ*16)) pb_p_qn (.A(pf_p_qn), .Y(p_qn)); wire [QW-1:0] p_qh; (* anyseq *) reg [QW-1:0] pf_p_qh; \$pos #(.A_SIGNED(0), .A_WIDTH(QW), .Y_WIDTH(QW)) pb_p_qh (.A(pf_p_qh), .Y(p_qh)); wire [QW-1:0] p_qt; (* anyseq *) reg [QW-1:0] pf_p_qt; \$pos #(.A_SIGNED(0), .A_WIDTH(QW), .Y_WIDTH(QW)) pb_p_qt (.A(pf_p_qt), .Y(p_qt)); wire [QW:0] p_qc; (* anyseq *) reg [QW:0] pf_p_qc; \$pos #(.A_SIGNED(0), .A_WIDTH((QW)+1), .Y_WIDTH((QW)+1)) pb_p_qc (.A(pf_p_qc), .Y(p_qc)); wire [7:0] p_rc; (* anyseq *) reg [7:0] pf_p_rc; \$pos #(.A_SIGNED(0), .A_WIDTH(8), .Y_WIDTH(8)) pb_p_rc (.A(pf_p_rc), .Y(p_rc));
  wire [RB-1:0] p_sv; (* anyseq *) reg [RB-1:0] pf_p_sv; \$pos #(.A_SIGNED(0), .A_WIDTH(RB), .Y_WIDTH(RB)) pb_p_sv (.A(pf_p_sv), .Y(p_sv)); wire [RB-1:0] p_sr; (* anyseq *) reg [RB-1:0] pf_p_sr; \$pos #(.A_SIGNED(0), .A_WIDTH(RB), .Y_WIDTH(RB)) pb_p_sr (.A(pf_p_sr), .Y(p_sr)); wire [RB-1:0] p_sl; (* anyseq *) reg [RB-1:0] pf_p_sl; \$pos #(.A_SIGNED(0), .A_WIDTH(RB), .Y_WIDTH(RB)) pb_p_sl (.A(pf_p_sl), .Y(p_sl)); wire [RB*WB*8-1:0] p_sd; (* anyseq *) reg [RB*WB*8-1:0] pf_p_sd; \$pos #(.A_SIGNED(0), .A_WIDTH(RB*WB*8), .Y_WIDTH(RB*WB*8)) pb_p_sd (.A(pf_p_sd), .Y(p_sd));
  wire [1:0] p_gst; (* anyseq *) reg [1:0] pf_p_gst; \$pos #(.A_SIGNED(0), .A_WIDTH(2), .Y_WIDTH(2)) pb_p_gst (.A(pf_p_gst), .Y(p_gst)); wire [1:0] p_gdr; (* anyseq *) reg [1:0] pf_p_gdr; \$pos #(.A_SIGNED(0), .A_WIDTH(2), .Y_WIDTH(2)) pb_p_gdr (.A(pf_p_gdr), .Y(p_gdr));
  wire [NLR*AW-1:0] p_lqa; (* anyseq *) reg [NLR*AW-1:0] pf_p_lqa; \$pos #(.A_SIGNED(0), .A_WIDTH(NLR*AW), .Y_WIDTH(NLR*AW)) pb_p_lqa (.A(pf_p_lqa), .Y(p_lqa)); wire [NLR*TGW-1:0] p_lqt; (* anyseq *) reg [NLR*TGW-1:0] pf_p_lqt; \$pos #(.A_SIGNED(0), .A_WIDTH(NLR*TGW), .Y_WIDTH(NLR*TGW)) pb_p_lqt (.A(pf_p_lqt), .Y(p_lqt)); wire [NLW*WB*8-1:0] p_lwd; (* anyseq *) reg [NLW*WB*8-1:0] pf_p_lwd; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW*WB*8), .Y_WIDTH(NLW*WB*8)) pb_p_lwd (.A(pf_p_lwd), .Y(p_lwd));
  wire [NB*DEPTH*WB*8-1:0] p_mem; (* anyseq *) reg [NB*DEPTH*WB*8-1:0] pf_p_mem; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*DEPTH*WB*8), .Y_WIDTH(NB*DEPTH*WB*8)) pb_p_mem (.A(pf_p_mem), .Y(p_mem)); wire [NB*WB*8-1:0] p_q1; (* anyseq *) reg [NB*WB*8-1:0] pf_p_q1; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*WB*8), .Y_WIDTH(NB*WB*8)) pb_p_q1 (.A(pf_p_q1), .Y(p_q1)); wire [NB*WB*8-1:0] p_q2; (* anyseq *) reg [NB*WB*8-1:0] pf_p_q2; \$pos #(.A_SIGNED(0), .A_WIDTH(NB*WB*8), .Y_WIDTH(NB*WB*8)) pb_p_q2 (.A(pf_p_q2), .Y(p_q2));
  wire [NLR*RLAT-1:0] p_v; (* anyseq *) reg [NLR*RLAT-1:0] pf_p_v; \$pos #(.A_SIGNED(0), .A_WIDTH(NLR*RLAT), .Y_WIDTH(NLR*RLAT)) pb_p_v (.A(pf_p_v), .Y(p_v)); wire [NLR*RLAT*TGW-1:0] p_t; (* anyseq *) reg [NLR*RLAT*TGW-1:0] pf_p_t; \$pos #(.A_SIGNED(0), .A_WIDTH(NLR*RLAT*TGW), .Y_WIDTH(NLR*RLAT*TGW)) pb_p_t (.A(pf_p_t), .Y(p_t)); wire [NLR*RLAT*BWD-1:0] p_k; (* anyseq *) reg [NLR*RLAT*BWD-1:0] pf_p_k; \$pos #(.A_SIGNED(0), .A_WIDTH(NLR*RLAT*BWD), .Y_WIDTH(NLR*RLAT*BWD)) pb_p_k (.A(pf_p_k), .Y(p_k));
  function [BWD-1:0] bk; input [AW-1:0] a; begin bk = (NB > 1) ? a[BWD-1:0] : 1'b0; end endfunction
  function [DW-1:0] rw; input [AW-1:0] a; begin rw = (DEPTH > 1) ? (a >> ((NB > 1) ? BWD : 0)) : 1'b0; end endfunction
  wire [BWD-1:0] fb = bk(fa); wire [DW-1:0] fr = rw(fa);
  wire [WB*8-1:0] m_fa = p_mem[(fb * DEPTH + fr) * WB * 8 +: WB*8];
  localparam [1:0] S_HELD = 2'd0, S_OPEN = 2'd1, S_FLUSH = 2'd2, S_CLOSED = 2'd3;
  wire g_open = (p_gst == S_OPEN);
  wire g_fl1 = (p_gst == S_FLUSH) && (p_gdr == RLAT - 1);      // the first cycle of a flush: the channels still hold what they held
  wire live = rst_n && o_open;
  wire racc = rq_valid && rq_ready && !rq_err && live;
  // ---- the history of the bank word at `fa` (from the write lanes as the interconnect sees them)
  reg [WB*8-1:0] fm; reg fm_known; integer i, m; reg [WB*8-1:0] nxt;
  always @(posedge clk) begin
    nxt = fm;
    for (i = 0; i < NLW; i = i + 1) if (ob_wgrant[i] && ob_waddr[i*AW +: AW] == fa) begin
      for (m = 0; m < WB; m = m + 1) if (ob_wmask[i*MKW + m]) nxt[m*8 +: 8] = p_lwd[i*WB*8 + m*8 +: 8];
      if (&ob_wmask[i*MKW +: MKW]) fm_known <= 1'b1;
    end
    fm <= nxt;
  end
  initial fm_known = 1'b0;
  // ---- the client's count, the channel's distance, the watched word
  reg signed [20:0] f_d, owed, wd; reg [2:0] wst; reg [TGW-1:0] wtag; reg [LW-1:0] wln; reg [WB*8-1:0] wval; reg wkn;
  wire signed [20:0] tk = {{(21-IW){1'b0}}, take_a};
  wire signed [20:0] cw = {5'd0, p_cwords};
  wire [AW-1:0] po = fa - rq_wa;                                   // the offset of `fa` in the request offered now
  wire signed [20:0] rel = wd - f_d;                               // the watched word's index counted from word 0 of the request on the lanes (or of the next request)
  wire [LW-1:0] rl = (NLR > 1) ? rel[LW-1:0] : 1'b0;               // its lane, if it is a word of the request on the lanes (NLR is a power of two here)
  wire g_evt = (wst == 3'd1) && p_cv && rel >= 0 && rel < cw && ob_rvalid[rl] && ob_rgrant[rl] && ($signed({4'd0, p_lw[rl*17 +: 17]}) == rel);
  initial begin f_d = 0; owed = 0; wst = 0; wd = 0; end
  always @(posedge clk) if (!live) begin f_d <= 21'sd0; owed <= 21'sd0; wst <= 3'd0; wd <= 21'sd0; end else begin
    f_d <= f_d - tk + (p_cdone ? cw : 21'sd0);
    owed <= owed - tk + (racc ? $signed({5'd0, rq_words}) : 21'sd0);
    case (wst)
      3'd0: if (racc && pick && ({14'd0, po} < rq_words)) begin wst <= 3'd1; wd <= owed - tk + $signed({{(21-AW){1'b0}}, po}); end
      3'd1: begin wd <= wd - tk; if (g_evt) begin wst <= 3'd2; wtag <= p_lqt[rl*TGW +: TGW]; wln <= rl; wval <= fm; wkn <= fm_known; end end
      3'd2: begin wd <= wd - tk; wst <= (RLAT == 1) ? 3'd4 : 3'd3; end
      3'd3: begin wd <= wd - tk; wst <= 3'd4; end
      default: if (tk > wd) begin wst <= 3'd0; wd <= 21'sd0; end else wd <= wd - tk;
    endcase
  end
  // ---- helpers over the probed registers
  function [QW-1:0] qx; input [QW-1:0] qx_h; input integer qx_i; begin qx = (qx_h + qx_i) % RQ; end endfunction
  integer f, fk, x; reg [RB-1:0] f_in; reg [7:0] f_n, f_p, f_l; reg signed [20:0] f_w, f_sum, r2; reg f_iss, found; reg [TGW-1:0] f_s; reg [SQ-1:0] f_x; reg [QW-1:0] e; reg [TGW:0] occ, rsv; reg [16:0] lwv;
  // the interconnect's read pipeline per lane: the grant of the last cycle (n: valid, tag, bank) and, with read latency 2, of the cycle before (o)
  wire [NLR-1:0] vn, vo; wire [NLR*TGW-1:0] tn, to; wire [NLR*BWD-1:0] kn, ko;
  genvar gl;
  generate for (gl = 0; gl < NLR; gl = gl + 1) begin : g_pl
    assign vn[gl] = p_v[gl*RLAT]; assign tn[gl*TGW +: TGW] = p_t[gl*RLAT*TGW +: TGW]; assign kn[gl*BWD +: BWD] = p_k[gl*RLAT*BWD +: BWD];
    if (RLAT == 2) begin : g_o
      assign vo[gl] = p_v[gl*RLAT + 1]; assign to[gl*TGW +: TGW] = p_t[gl*RLAT*TGW + TGW +: TGW]; assign ko[gl*BWD +: BWD] = p_k[gl*RLAT*BWD + BWD +: BWD];
    end else begin : g_n
      assign vo[gl] = 1'b0; assign to[gl*TGW +: TGW] = {TGW{1'b0}}; assign ko[gl*BWD +: BWD] = {BWD{1'b0}};
    end
  end endgenerate
  // (every temporary below is assigned in every path, outside any condition: a temporary assigned under a condition becomes a latch in the model)
  wire ck = rst_n && (g_open || g_fl1);      // the channel holds live state: the port is open, or in the first cycle of a flush
  always @* begin
    // ---- B
    if (fm_known) assert (m_fa == fm);      // also in a reset cycle: the banks and the history are not reset
    if (rst_n && TP == 0) assert ((b_rd & b_wr) == {NB{1'b0}});
    // ---- F
    if (rst_n) assert (p_gst != S_FLUSH || p_gdr < RLAT);
    if (rst_n && !g_open && !g_fl1) begin
      assert (p_sv == 0 && p_sr == 0 && !p_cv && p_qc == 0 && p_hs == 0 && p_cs == 0 && p_rc == 8'd0 && p_qh == 0 && p_qt == 0);
      assert (wst == 3'd0 && owed == 21'sd0 && f_d == 21'sd0);
    end
    for (x = 0; x < NLR; x = x + 1) begin
      if (rst_n && !g_open && !g_fl1) assert (p_lw[x*17 +: 17] == x);
      if (rst_n && !g_open && !g_fl1) assert (!vn[x]);                                             // nothing was granted in the cycle before: the port was not open
      if (rst_n && !g_open && !g_fl1 && p_gst != S_FLUSH) assert (!vo[x]);        // closed (or held after a reset): the pipeline is empty
    end
    if (rst_n) assert (ob_rvalid == {NLR{1'b0}} || g_open);
    // ---- C: the read channel's invariant on the real pipeline
    f_in = {RB{1'b0}}; f_n = 8'd0; f_p = 8'd0;
    for (f = 0; f < NLR; f = f + 1) begin
      for (fk = 0; fk < RB; fk = fk + 1) begin
        if (vn[f] && tn[f*TGW +: TGW] == fk) f_in[fk] = 1'b1;
        if (vo[f] && to[f*TGW +: TGW] == fk) f_in[fk] = 1'b1;
      end
      f_n = f_n + vn[f] + vo[f];
    end
    for (fk = 0; fk < RB; fk = fk + 1) f_p = f_p + f_in[fk];
    occ = 0; rsv = 0; for (f = 0; f < RB; f = f + 1) begin occ = occ + p_sv[f]; rsv = rsv + p_sr[f]; end
    f_x = p_cs - p_hs;
    f_l = 8'd0; for (f = 0; f < RB; f = f + 1) f_l = f_l + (p_sl[f] && (p_sv[f] || p_sr[f]));
    lwv = p_lw[((p_cwords - 16'd1) % NLR)*17 +: 17];
    if (ck) begin
      assert (f_p == f_n);
      assert (f_in == p_sr);
      assert ((p_sv & p_sr) == {RB{1'b0}});
      assert (occ + rsv <= RB);
      assert (f_d[SQ-1:0] == f_x);
      assert (f_d <= RB && f_d >= -21'sd65535);
      assert (!p_cv || p_cwords != 16'd0);
      assert (p_cv || f_d >= 0);
      assert (!p_cv || f_d + cw >= 0);
      assert (p_qh < RQ && p_qt < RQ && p_qc <= RQ && ((p_qh + p_qc) % RQ) == p_qt);
      assert ({24'd0, p_rc} == {28'd0, p_qc} + ((p_cv && !({3'd0, lwv} > {4'd0, p_cwords} - 20'd1)) ? 32'd1 : 32'd0) + {24'd0, f_l});
      assert (p_rc <= RQ);
    end
    for (f = 0; f < RQ; f = f + 1) if (ck && f < p_qc) assert (p_qn[qx(p_qh, f)*16 +: 16] != 16'd0);
    for (f = 0; f < NLR; f = f + 1) begin
      lwv = p_lw[f*17 +: 17];
      if (ck) assert (lwv >= f && ((lwv - f) % NLR) == 0 && lwv < 17'd65536 + NLR);
      if (ck && p_cv && lwv >= NLR + f) assert ($signed({4'd0, lwv}) - NLR + f_d < RB);
      if (ck && p_cv) assert ($signed({4'd0, lwv}) + f_d >= 0);
    end
    for (fk = 0; fk < RB; fk = fk + 1) begin
      f_w = fk - f_d;
      lwv = p_lw[((f_w < 0) ? 0 : (f_w % NLR))*17 +: 17];
      f_iss = (f_w < 0) ? 1'b1 : (p_cv && (f_w < cw) && ($signed({4'd0, lwv}) > f_w));
      f_s = p_hs[TGW-1:0] + fk;
      if (ck) assert ((p_sv[f_s] | p_sr[f_s]) == f_iss);
    end
    // ---- S: sizes. The harness offers requests of at most MAXW words, so no request in the channel has more (these bounds also keep the solver's search small)
    if (ck && p_cv) assert (p_cwords <= MAXW);
    for (f = 0; f < RQ; f = f + 1) if (ck && f < p_qc) assert (p_qn[qx(p_qh, f)*16 +: 16] <= MAXW);
    for (f = 0; f < NLR; f = f + 1) if (ck) assert (p_lw[f*17 +: 17] < MAXW + NLR);
    if (ck) assert (f_d >= -MAXW);
    // ---- A: the client's count of owed words is the channel's
    f_sum = f_d + (p_cv ? cw : 21'sd0);
    for (f = 0; f < RQ; f = f + 1) if (f < p_qc) f_sum = f_sum + $signed({5'd0, p_qn[qx(p_qh, f)*16 +: 16]});
    if (ck) assert (owed == f_sum);
    if (ck) assert (owed >= 0);
    // ---- W: where the watched word is
    if (ck) assert (wst <= 3'd4 && (RLAT == 2 || wst != 3'd3));
    if (ck && wst != 3'd0) assert (wd >= 0 && wd < owed);
    if (ck && wst == 3'd1) assert (rel >= 0);
    if (ck && wst == 3'd1 && p_cv && rel < cw) begin
      assert (p_cbase + rel[AW-1:0] == fa);
      assert ($signed({4'd0, p_lw[rl*17 +: 17]}) <= rel);                          // not yet granted
    end
    r2 = rel - (p_cv ? cw : 21'sd0); found = 1'b0; e = {QW{1'b0}};
    for (f = 0; f < RQ; f = f + 1) begin
      e = qx(p_qh, f);
      if (f < p_qc && !found) begin
        if (r2 < $signed({5'd0, p_qn[e*16 +: 16]})) begin
          found = 1'b1;
          if (ck && wst == 3'd1 && !(p_cv && rel < cw)) assert (p_qa[e*AW +: AW] + r2[AW-1:0] == fa);
        end else r2 = r2 - $signed({5'd0, p_qn[e*16 +: 16]});
      end
    end
    if (ck && wst == 3'd1 && !(p_cv && rel < cw)) assert (found);
    if (ck && g_evt) assert (p_lqa[rl*AW +: AW] == fa);                               // R2: the bank read for the watched word is a read of `fa`
    f_s = p_hs[TGW-1:0] + wd[TGW-1:0];
    if (ck && wst >= 3'd2) begin
      assert (wd < RB);
      assert (f_s == wtag);                                                         // its place is the place of its stream position
    end
    if (ck && wst == 3'd2) begin
      assert (vn[wln] && tn[wln*TGW +: TGW] == wtag && kn[wln*BWD +: BWD] == fb);
      assert (p_sr[wtag] && !p_sv[wtag]);
      if (wkn) assert (p_q1[fb*WB*8 +: WB*8] == wval);
    end
    if (ck && wst == 3'd3) begin
      assert (vo[wln] && to[wln*TGW +: TGW] == wtag && ko[wln*BWD +: BWD] == fb);
      assert (p_sr[wtag] && !p_sv[wtag]);
      if (wkn) assert (p_q2[fb*WB*8 +: WB*8] == wval);
    end
    if (ck && wst == 3'd4) begin
      assert (p_sv[wtag]);
      if (wkn) assert (p_sd[wtag*WB*8 +: WB*8] == wval);
    end
    // ---- R1, R3: what the client sees. The word offered at the watched position was read from the bank for it and is the bank word as it was then
    for (x = 0; x < NI; x = x + 1) if (rst_n && x < ig_count && wst != 3'd0 && wd == x) begin
      assert (wst == 3'd4);
      if (wkn) assert (ig_data[x*WB*8 +: WB*8] == wval);
    end
    // ---- reachability (non-vacuity)
    if (rst_n) begin
      cover (wst == 3'd1);
      cover (wst == 3'd4);
      cover (wst == 3'd4 && ig_count > wd[IW-1:0] && wd < NI);                       // the watched word is offered
      cover (wst == 3'd4 && wkn && ig_count > wd[IW-1:0] && wd < NI);                // ... and its content is known: a write of `fa`, then the checked delivery
      cover (wst == 3'd2 && p_gst == S_FLUSH);                                        // a flush finds the watched word in flight
    end
  end
endmodule
