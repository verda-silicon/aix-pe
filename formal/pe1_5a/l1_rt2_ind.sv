// PE-1.5a, FA8 (acceptance criterion AC-48): the WHOLE ROUND TRIP through rtl/l1/l1_top.v under port contract version 2, as an INDUCTIVE invariant of the
// composed L1 (port guard, read channel, write channel, interconnect, banks; all unchanged). FORMAL ONLY.
// This is formal/pe1_5a/l1_rt_ind.sv (the read half: its claims R1 to R3 and its invariant B, F, C, A, W are repeated here unchanged) plus the WRITE HALF and
// the composition of the two. Nothing is assumed about the L1; the environment is that of formal/pe1_4c/l1_top_v2_fv.sv.
//
// THE CLAIM (property D2 of formal/pe1_4c/l1_top_v2_fv.sv, the "checked delivery"). `fa` is a symbolic word address. A read request that is accepted while
//   (q1) the write stream has put a word at `fa` since the port opened,  (q2) no write request is outstanding,  (q3) no write request is accepted in the
//   same cycle, and while no write request is accepted before the read's word for `fa` is delivered,
// returns for `fa` the word the write stream last put there.
//
// HOW IT IS STATED HERE. The harness keeps the CLIENT's model of the write stream (the accepted write requests and the words taken, by count; `gx` is the
// last word taken for `fa`). One WATCHED WRITE WORD is chosen freely among the taken words for `fa` (`tv` is its data). The read half chooses a watched read
// word; when the read is accepted under q1 to q3 AND the watched write word is the last word taken for `fa` (flag `rchk`; `rx` = `gx` then), the claim is
//   T   the word the stream offers at the watched read position is `rx`.
// The choice of the watched words is free and does not influence the design, so for every execution and every read that meets q1 to q3 there is a choice
// for which T speaks about that read and the last written word: T for all choices is D2 for all reads.
//
// THE WRITE HALF, as an invariant (every line an assertion):
//   V   the write channel's own invariant (the one of rtl/l1/l1_wr.v's formal block, requirements F3 to F5 of PE-1.4) restated on the probed registers
//   M   the client's model agrees with the channel: the requests not completely taken are the last requests of the channel's queue, and the next word the
//       stream gives is the word of the same request and offset in both
//   K   where the watched write word is: the words for `fa` that are in the channel, in stream order (the lanes in cyclic order from the lane of the next
//       stream word, then the receive FIFO), are `zold` older ones, the watched one with its data `tv` and a full mask, and `znew` newer ones; after it is
//       written only the newer ones
//   O   ORDER and DATA at the bank: a bank write to `fa` while the watched word is the oldest word for `fa` in the channel writes `tv` with a full mask
//       (so the words for one address reach the bank in stream order, each once, with their data)
//   J   the bank history `fm` is `tv` while the watched word is the last word WRITTEN for `fa`; the stream's `gx` is `tv` while it is the last word TAKEN
//   Q   no write request outstanding: the channel holds no word; the watched word is written
// and the composition:
//   X   a watched read accepted under `rchk` waits, flies and is stored with `wval` = `tv` = `rx`: no bank write to `fa` can happen while no write request
//       is outstanding, and a write request accepted before the delivery ends the check
// A proof by induction holds for every reachable state of this configuration (two banks of two one-byte words, two lanes, two requests each way, a read
// store of four, a write FIFO of two; requests of at most MAXW words). No depth is involved. The result is a result for this configuration.
module l1_rt2_ind #(parameter NB = 2, parameter DEPTH = 2, parameter WB = 1, parameter TP = 0, parameter RLAT = 2, parameter NI = 2, parameter NO = 2, parameter NLR = 2, parameter NLW = 2, parameter RQ = 2, parameter WQ = 2,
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
  // ================================================================ the write half
  // ---- probes of the write channel (rtl/l1/l1_wr.v, unchanged)
  wire [WQ*AW-1:0] p_wqa; (* anyseq *) reg [WQ*AW-1:0] pf_p_wqa; \$pos #(.A_SIGNED(0), .A_WIDTH(WQ*AW), .Y_WIDTH(WQ*AW)) pb_p_wqa (.A(pf_p_wqa), .Y(p_wqa));
  wire [WQ*16-1:0] p_wqn; (* anyseq *) reg [WQ*16-1:0] pf_p_wqn; \$pos #(.A_SIGNED(0), .A_WIDTH(WQ*16), .Y_WIDTH(WQ*16)) pb_p_wqn (.A(pf_p_wqn), .Y(p_wqn));
  wire [WQ*LBW-1:0] p_wql; (* anyseq *) reg [WQ*LBW-1:0] pf_p_wql; \$pos #(.A_SIGNED(0), .A_WIDTH(WQ*LBW), .Y_WIDTH(WQ*LBW)) pb_p_wql (.A(pf_p_wql), .Y(p_wql));
  wire [VW-1:0] p_wqh; (* anyseq *) reg [VW-1:0] pf_p_wqh; \$pos #(.A_SIGNED(0), .A_WIDTH(VW), .Y_WIDTH(VW)) pb_p_wqh (.A(pf_p_wqh), .Y(p_wqh));
  wire [VW-1:0] p_wqt; (* anyseq *) reg [VW-1:0] pf_p_wqt; \$pos #(.A_SIGNED(0), .A_WIDTH(VW), .Y_WIDTH(VW)) pb_p_wqt (.A(pf_p_wqt), .Y(p_wqt));
  wire [VW-1:0] p_wde; (* anyseq *) reg [VW-1:0] pf_p_wde; \$pos #(.A_SIGNED(0), .A_WIDTH(VW), .Y_WIDTH(VW)) pb_p_wde (.A(pf_p_wde), .Y(p_wde));
  wire [8-1:0] p_wwc; (* anyseq *) reg [8-1:0] pf_p_wwc; \$pos #(.A_SIGNED(0), .A_WIDTH(8), .Y_WIDTH(8)) pb_p_wwc (.A(pf_p_wwc), .Y(p_wwc));
  wire [(VW+1)-1:0] p_wdn; (* anyseq *) reg [(VW+1)-1:0] pf_p_wdn; \$pos #(.A_SIGNED(0), .A_WIDTH((VW+1)), .Y_WIDTH((VW+1))) pb_p_wdn (.A(pf_p_wdn), .Y(p_wdn));
  wire [16-1:0] p_wdoff; (* anyseq *) reg [16-1:0] pf_p_wdoff; \$pos #(.A_SIGNED(0), .A_WIDTH(16), .Y_WIDTH(16)) pb_p_wdoff (.A(pf_p_wdoff), .Y(p_wdoff));
  wire [21-1:0] p_wexw; (* anyseq *) reg [21-1:0] pf_p_wexw; \$pos #(.A_SIGNED(0), .A_WIDTH(21), .Y_WIDTH(21)) pb_p_wexw (.A(pf_p_wexw), .Y(p_wexw));
  wire [WF*WB*8-1:0] p_wfd; (* anyseq *) reg [WF*WB*8-1:0] pf_p_wfd; \$pos #(.A_SIGNED(0), .A_WIDTH(WF*WB*8), .Y_WIDTH(WF*WB*8)) pb_p_wfd (.A(pf_p_wfd), .Y(p_wfd));
  wire [FPW-1:0] p_wfh; (* anyseq *) reg [FPW-1:0] pf_p_wfh; \$pos #(.A_SIGNED(0), .A_WIDTH(FPW), .Y_WIDTH(FPW)) pb_p_wfh (.A(pf_p_wfh), .Y(p_wfh));
  wire [FPW-1:0] p_wft; (* anyseq *) reg [FPW-1:0] pf_p_wft; \$pos #(.A_SIGNED(0), .A_WIDTH(FPW), .Y_WIDTH(FPW)) pb_p_wft (.A(pf_p_wft), .Y(p_wft));
  wire [(FPW+1)-1:0] p_wfc; (* anyseq *) reg [(FPW+1)-1:0] pf_p_wfc; \$pos #(.A_SIGNED(0), .A_WIDTH((FPW+1)), .Y_WIDTH((FPW+1))) pb_p_wfc (.A(pf_p_wfc), .Y(p_wfc));
  wire [NLW-1:0] p_wlv; (* anyseq *) reg [NLW-1:0] pf_p_wlv; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW), .Y_WIDTH(NLW)) pb_p_wlv (.A(pf_p_wlv), .Y(p_wlv));
  wire [NLW*AW-1:0] p_wla; (* anyseq *) reg [NLW*AW-1:0] pf_p_wla; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW*AW), .Y_WIDTH(NLW*AW)) pb_p_wla (.A(pf_p_wla), .Y(p_wla));
  wire [NLW*WB*8-1:0] p_wld; (* anyseq *) reg [NLW*WB*8-1:0] pf_p_wld; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW*WB*8), .Y_WIDTH(NLW*WB*8)) pb_p_wld (.A(pf_p_wld), .Y(p_wld));
  wire [NLW*MKW-1:0] p_wlm; (* anyseq *) reg [NLW*MKW-1:0] pf_p_wlm; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW*MKW), .Y_WIDTH(NLW*MKW)) pb_p_wlm (.A(pf_p_wlm), .Y(p_wlm));
  wire [NLW*VW-1:0] p_wle; (* anyseq *) reg [NLW*VW-1:0] pf_p_wle; \$pos #(.A_SIGNED(0), .A_WIDTH(NLW*VW), .Y_WIDTH(NLW*VW)) pb_p_wle (.A(pf_p_wle), .Y(p_wle));
  wire [FWW-1:0] p_wdl; (* anyseq *) reg [FWW-1:0] pf_p_wdl; \$pos #(.A_SIGNED(0), .A_WIDTH(FWW), .Y_WIDTH(FWW)) pb_p_wdl (.A(pf_p_wdl), .Y(p_wdl));
  wire [WQ*17-1:0] p_wqrem; (* anyseq *) reg [WQ*17-1:0] pf_p_wqrem; \$pos #(.A_SIGNED(0), .A_WIDTH(WQ*17), .Y_WIDTH(WQ*17)) pb_p_wqrem (.A(pf_p_wqrem), .Y(p_wqrem));
  wire [WQ-1:0] p_gov; (* anyseq *) reg [WQ-1:0] pf_p_gov; \$pos #(.A_SIGNED(0), .A_WIDTH(WQ), .Y_WIDTH(WQ)) pb_p_gov (.A(pf_p_gov), .Y(p_gov));      // the port guard's table of outstanding write identifiers (valid bits)
  wire [VW-1:0] p_goh; (* anyseq *) reg [VW-1:0] pf_p_goh; \$pos #(.A_SIGNED(0), .A_WIDTH(VW), .Y_WIDTH(VW)) pb_p_goh (.A(pf_p_goh), .Y(p_goh));
  wire [VW-1:0] p_got; (* anyseq *) reg [VW-1:0] pf_p_got; \$pos #(.A_SIGNED(0), .A_WIDTH(VW), .Y_WIDTH(VW)) pb_p_got (.A(pf_p_got), .Y(p_got));
  wire wacc = wq_valid && wq_ready && !wq_err && live;
  function [VW-1:0] zx; input [VW-1:0] zx_h; input integer zx_i; begin zx = (zx_h + zx_i) % WQ; end endfunction
  function [VW-1:0] znx; input [VW-1:0] q; begin znx = (q == WQ - 1) ? {VW{1'b0}} : q + 1'b1; end endfunction
  // ---- the client's model of the write stream: the accepted requests whose words are not all taken, oldest first, and the offset in the oldest;
  //      `gx`: the last word the stream gave for `fa` since the port opened (known: gknown)
  reg [WQ*AW-1:0] ma; reg [WQ*16-1:0] mn; reg [VW-1:0] mh, mt; reg [VW:0] mc; reg [15:0] mo; reg [WB*8-1:0] gx; reg gknown;
  // ---- the watched write word (chosen freely among the taken words for `fa`): 0 none, 1 in the channel, 2 written. tv: its data. zold: words for `fa` in
  //      the channel that are older; znew: newer ones (taken after it and not written); zlt: it is the last word taken for `fa`; zlb: the last written
  (* anyseq *) reg [NO-1:0] wpick;
  reg [1:0] zs; reg [WB*8-1:0] tv; reg [3:0] zold, znew; reg zlt, zlb;
  // ---- what the channel holds for `fa`, in stream order, from the probed registers (all temporaries assigned in every path)
  reg [3:0] ztot; reg zwf, zwok; integer zi, zp, zf; reg [FWW-1:0] zlx; reg signed [20:0] zrem; reg zfnd; reg [AW-1:0] zad; reg [VW-1:0] zeq;
  always @* begin
    ztot = 4'd0; zwf = 1'b0; zwok = 1'b0;
    for (zi = 0; zi < NLW; zi = zi + 1) begin
      zlx = (NLW == 1) ? 1'b0 : (p_wdl + zi);
      if (p_wlv[zlx] && p_wla[zlx*AW +: AW] == fa) begin
        if (ztot == zold) begin zwf = 1'b1; zwok = (p_wld[zlx*WB*8 +: WB*8] == tv) && (&p_wlm[zlx*MKW +: MKW]); end
        ztot = ztot + 4'd1;
      end
    end
    for (zp = 0; zp < WF; zp = zp + 1) begin
      zrem = $signed({5'd0, p_wdoff}) + zp; zfnd = 1'b0; zad = {AW{1'b0}};
      for (zf = 0; zf < WQ; zf = zf + 1) begin
        zeq = zx(p_wde, zf);
        if (zf < p_wdn && !zfnd) begin
          if (zrem < $signed({5'd0, p_wqn[zeq*16 +: 16]})) begin zfnd = 1'b1; zad = p_wqa[zeq*AW +: AW] + zrem[AW-1:0]; end
          else zrem = zrem - $signed({5'd0, p_wqn[zeq*16 +: 16]});
        end
      end
      if (zp < p_wfc && zfnd && zad == fa) begin
        if (ztot == zold) begin zwf = 1'b1; zwok = (p_wfd[((p_wfh + zp) % WF)*WB*8 +: WB*8] == tv); end
        ztot = ztot + 4'd1;
      end
    end
  end
  // the bank write to `fa` of this cycle, if any (one bank, so at most one)
  reg zhit; reg [WB*8-1:0] zdat; reg zmsk; integer zh;
  always @* begin
    zhit = 1'b0; zdat = {(WB*8){1'b0}}; zmsk = 1'b0;
    for (zh = 0; zh < NLW; zh = zh + 1) if (ob_wgrant[zh] && ob_waddr[zh*AW +: AW] == fa) begin zhit = 1'b1; zdat = p_lwd[zh*WB*8 +: WB*8]; zmsk = &ob_wmask[zh*MKW +: MKW]; end
  end
  integer zt; reg [VW-1:0] ze; reg [VW:0] zn; reg [15:0] zo; reg [1:0] s_; reg [3:0] o_, n_, tkn; reg lt_, lb_, pk, gk_; reg [WB*8-1:0] tv_, gx_;
  initial begin mh = 0; mt = 0; mc = 0; mo = 0; gknown = 1'b0; zs = 2'd0; zold = 0; znew = 0; zlt = 1'b0; zlb = 1'b0; end
  always @(posedge clk) if (!live) begin mh <= 0; mt <= 0; mc <= 0; mo <= 16'd0; gknown <= 1'b0; zs <= 2'd0; zold <= 4'd0; znew <= 4'd0; zlt <= 1'b0; zlb <= 1'b0; end else begin
    ze = mh; zn = mc; zo = mo; s_ = zs; o_ = zold; n_ = znew; lt_ = zlt; lb_ = zlb; tv_ = tv; gx_ = gx; gk_ = gknown; tkn = 4'd0; pk = 1'b0;
    for (zt = 0; zt < NO; zt = zt + 1) if (zt < eg_take && zn != 0) begin
      if (ma[ze*AW +: AW] + zo[AW-1:0] == fa) begin                                   // the stream gives a word for `fa`
        gx_ = eg_data[zt*WB*8 +: WB*8]; gk_ = 1'b1;
        if (s_ != 2'd0) begin n_ = n_ + 4'd1; lt_ = 1'b0; end
        else if (wpick[zt]) begin s_ = 2'd1; tv_ = eg_data[zt*WB*8 +: WB*8]; o_ = ztot + tkn; n_ = 4'd0; lt_ = 1'b1; lb_ = 1'b0; pk = 1'b1; end
        tkn = tkn + 4'd1;
      end
      zo = zo + 16'd1;
      if (zo == mn[ze*16 +: 16]) begin zo = 16'd0; ze = znx(ze); zn = zn - 1'b1; end
    end
    if (wacc) begin ma[mt*AW +: AW] <= wq_wa; mn[mt*16 +: 16] <= wq_words; mt <= znx(mt); zn = zn + 1'b1; end
    if (zhit) begin                                                                    // a bank write to `fa`: of a word that was in the channel at the start of the cycle
      if (zs == 2'd1 && zold == 4'd0) begin s_ = 2'd2; lb_ = 1'b1; end                  // the watched word itself
      else if (zs == 2'd1 || pk) o_ = o_ - 4'd1;                                       // an older one
      else if (zs == 2'd2) begin n_ = n_ - 4'd1; lb_ = 1'b0; end                       // a newer one
    end
    mh <= ze; mc <= zn; mo <= zo; zs <= s_; zold <= o_; znew <= n_; zlt <= lt_; zlb <= lb_; tv <= tv_; gx <= gx_; gknown <= gk_;
  end
  // ---- the composition: a watched read accepted under q1 to q3 while the watched write word is the last word taken for `fa`
  reg rchk; reg [WB*8-1:0] rx; initial rchk = 1'b0;
  wire rpick = (wst == 3'd0) && racc && pick && ({14'd0, po} < rq_words);
  always @(posedge clk) if (!live) rchk <= 1'b0; else if (rpick) begin rchk <= gknown && (o_wout == 8'd0) && !wacc && (mc == 0) && (zs == 2'd2) && zlt; rx <= gx; end else if (wacc) rchk <= 1'b0;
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
  reg [23:0] v_sum, v_un; reg [7:0] v_ln; reg [VW:0] v_nd, v_ix, v_skip; reg [VW-1:0] v_e, v_m; reg [WQ-1:0] v_in;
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
    // ================================================================ the write half: V, M, K, O, J, Q and the composition X
    if (rst_n && !g_open && !g_fl1) begin                                               // F for the write channel and the harness's own state
      assert (p_wwc == 8'd0 && p_wdn == 0 && p_wfc == 0 && p_wlv == 0 && p_wexw == 21'd0 && p_wdoff == 16'd0 && p_wqh == 0 && p_wqt == 0 && p_wde == 0 && p_wfh == 0 && p_wft == 0 && p_wdl == 0);
      assert (mc == 0 && mh == 0 && mt == 0 && mo == 16'd0 && zs == 2'd0 && !gknown && !rchk);
    end
    for (f = 0; f < WQ; f = f + 1) if (rst_n && !g_open && !g_fl1) assert (p_wqrem[f*17 +: 17] == 17'd0);
    // ---- V: the write channel's own invariant
    if (ck) begin
      assert (p_wfc <= WF && ((p_wfh + p_wfc[FPW-1:0]) & (WF - 1)) == p_wft);
      assert (p_wqh < WQ && p_wqt < WQ && p_wde < WQ && p_wwc <= WQ && {{(8-VW-1){1'b0}}, p_wdn} <= p_wwc && ((p_wqh + p_wwc) % WQ) == p_wqt && ((p_wde + p_wdn) % WQ) == p_wqt);
      if (p_wdn != 0) assert (p_wdoff < p_wqn[p_wde*16 +: 16]); else assert (p_wdoff == 16'd0);
    end
    v_sum = 24'd0;
    for (f = 0; f < WQ; f = f + 1) if (f < p_wdn) v_sum = v_sum + p_wqn[zx(p_wde, f)*16 +: 16];
    if (ck) assert ({3'd0, p_wexw} + p_wfc + p_wdoff == v_sum);
    v_nd = p_wwc - p_wdn;
    for (f = 0; f < WQ; f = f + 1) begin
      v_e = zx(p_wqh, f);
      v_un = (f < v_nd) ? 24'd0 : (f == v_nd) ? {8'd0, p_wqn[v_e*16 +: 16]} - {8'd0, p_wdoff} : {8'd0, p_wqn[v_e*16 +: 16]};
      v_ln = 8'd0;
      for (fk = 0; fk < NLW; fk = fk + 1) if (p_wlv[fk] && p_wle[fk*VW +: VW] == v_e) v_ln = v_ln + 8'd1;
      if (ck && f < p_wwc) begin
        assert ({7'd0, p_wqrem[v_e*17 +: 17]} == v_un + v_ln);
        assert (p_wqn[v_e*16 +: 16] != 16'd0 && p_wqn[v_e*16 +: 16] <= MAXW && p_wql[v_e*LBW +: LBW] == {LBW{1'b0}});      // what the harness offers: at most MAXW words, whole last words
      end
    end
    for (fk = 0; fk < NLW; fk = fk + 1) begin
      v_ix = (p_wle[fk*VW +: VW] + WQ - p_wqh) % WQ;
      if (ck && p_wlv[fk]) begin
        assert (p_wle[fk*VW +: VW] < WQ);
        assert (v_ix < v_nd || (v_ix == v_nd && p_wdn != 0 && p_wdoff != 16'd0));
        assert (&p_wlm[fk*MKW +: MKW]);                                                // whole words only: every lane writes with a full mask
      end
    end
    // ---- G: the boundary between the port guard and the write channel. rtl/l1/l1_guard.v ASSUMES in its own inductive proof (guard_invariant) that the channel
    //      accepts a write request only while fewer than WQ are outstanding and acknowledges only an outstanding one. Here the two are composed and the
    //      assumption is ASSERTED: the guard's table holds exactly the channel's outstanding requests
    v_ln = 8'd0; for (fk = 0; fk < WQ; fk = fk + 1) v_ln = v_ln + p_gov[fk];
    v_in = {WQ{1'b0}}; v_e = p_goh;                                                    // the guard's table: the valid entries are the v_ln entries from its head on (its own invariant, restated)
    for (fk = 0; fk < WQ; fk = fk + 1) begin if (fk < v_ln) v_in[v_e] = 1'b1; v_e = znx(v_e); end
    if (ck) begin
      assert (p_goh < WQ && p_got < WQ && v_in == p_gov && ((p_goh + v_ln) % WQ) == p_got);
      assert (v_ln == p_wwc);
      if (wq_ready) assert (v_ln < WQ);
      if (k_valid) assert (g_open && v_ln != 8'd0);
    end
    if (rst_n && !g_open && !g_fl1) assert (p_gov == {WQ{1'b0}} || p_gst == S_FLUSH);
    // ---- M: the client's model and the channel
    v_skip = p_wdn - mc; v_sum = 24'd0;
    for (f = 0; f < WQ; f = f + 1) if (f < v_skip) v_sum = v_sum + p_wqn[zx(p_wde, f)*16 +: 16];
    if (ck) begin
      assert (mh < WQ && mt < WQ && mc <= WQ && ((mh + mc) % WQ) == mt && mc <= p_wdn);
      if (mc != 0) assert ({8'd0, p_wdoff} + p_wfc == v_sum + mo && mo < mn[mh*16 +: 16]);
      else assert (p_wexw == 21'd0 && mo == 16'd0);
    end
    for (f = 0; f < WQ; f = f + 1) begin
      v_e = zx(p_wde, v_skip + f); v_m = zx(mh, f);
      if (ck && f < mc) assert (ma[v_m*AW +: AW] == p_wqa[v_e*AW +: AW] && mn[v_m*16 +: 16] == p_wqn[v_e*16 +: 16]);
    end
    // ---- K, O, J, Q
    if (ck) begin
      assert (zs != 2'd3);
      if (zs == 2'd1) begin assert (ztot == zold + 4'd1 + znew); assert (zwf && zwok); end
      if (zs == 2'd2) assert (ztot == znew);
      if (zhit && zs == 2'd1 && zold == 4'd0) assert (zdat == tv && zmsk);               // O
      if (zs == 2'd2 && zlb) assert (fm_known && fm == tv);                              // J
      if (zs != 2'd0 && zlt) assert (gknown && gx == tv && znew == 4'd0 && (zs != 2'd2 || zlb));
      if (p_wwc == 8'd0) assert (ztot == 4'd0 && zs != 2'd1 && mc == 0);                 // Q
      // ---- X: the composition
      if (wst == 3'd1 && rchk) assert (p_wwc == 8'd0 && zs == 2'd2 && zlt && zlb && rx == tv);
      if (wst >= 3'd2 && rchk) assert (zs == 2'd2 && wkn && wval == tv && rx == tv);      // (the watched write word stays the same while the port is open)
    end
    // ---- R1, R3: what the client sees. The word offered at the watched position was read from the bank for it and is the bank word as it was then
    for (x = 0; x < NI; x = x + 1) if (rst_n && x < ig_count && wst != 3'd0 && wd == x) begin
      assert (wst == 3'd4);
      if (wkn) assert (ig_data[x*WB*8 +: WB*8] == wval);
      if (rchk) assert (ig_data[x*WB*8 +: WB*8] == rx);                                  // T: the round trip (D2)
    end
    // ---- reachability (non-vacuity)
    if (rst_n) begin
      cover (zs == 2'd1 && zold != 4'd0);                                               // the watched write word behind an older word for the same address
      cover (zs == 2'd2 && znew != 4'd0);                                               // written, a newer word for the address still in the channel
      cover (wst == 3'd1 && rchk);                                                      // a read accepted under q1 to q3
      cover (wst == 3'd4 && rchk && ig_count > wd[IW-1:0] && wd < NI);                  // THE CHECKED DELIVERY: the round trip is exercised
      cover (wst == 3'd1);
      cover (wst == 3'd4);
      cover (wst == 3'd4 && ig_count > wd[IW-1:0] && wd < NI);                       // the watched word is offered
      cover (wst == 3'd4 && wkn && ig_count > wd[IW-1:0] && wd < NI);                // ... and its content is known: a write of `fa`, then the checked delivery
      cover (wst == 3'd2 && p_gst == S_FLUSH);                                        // a flush finds the watched word in flight
    end
  end
endmodule
