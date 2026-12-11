// Formal harness of the DMA read-out engine rtl/dma/l0_dma_out.v (PE-1.3, docs/25, docs/18). FORMAL ONLY. Bounded checks from reset.
// Environment, all of it symbolic within the contract:
//   descriptors   any descriptor in any cycle, held until taken (RV); legal and illegal ones
//   read lanes    a lane is granted in any cycle in which it asks, or not (other clients, bank conflicts). A granted read comes back on its
//                 lane RLAT cycles later with its tag; the data of word a is a itself. The response pipeline is NOT reset with the engine
//                 (STALE = 1): a response of a read granted before a reset arrives after it, and must not be taken.
//   egress link   takes any number of words up to what is presented
//   L1            takes a write request in any cycle or not; gives ANY acknowledgment in any cycle (any identifier, any epoch): right ones,
//                 early ones, wrong ones, repeated ones
//   reset         in any cycle (RESETS = 1)
// Checked:
//   order and data      every word on the egress stream is the next word of the oldest descriptor that still has words to send: no loss,
//                       no duplication, no reordering, no word of a refused descriptor, no word a response of before the reset brought
//   refusal             a descriptor is refused exactly when it is illegal (no words, illegal region, leaves L0, too many valid bytes)
//   L1 write request    one per accepted descriptor, in order, with its address, length, valid bytes and identifier; held until taken (RV)
//   completion          the read-out completion monitor (rtl/interfaces/out_completion_monitor.sv): only with an acknowledgment that names the
//                       oldest outstanding descriptor and the current epoch, only when all its words have left, never twice, in order
//   reservation         stored + reserved <= capacity (the engine's observation outputs), and the lane requests obey RV2 / RV3
module dmao_contract #(parameter ISS = 0, parameter NB = 2, parameter DEPTH = 4, parameter NLO = 2, parameter ORW = 4, parameter EGQ = 0, parameter NO = 2, parameter RLAT = 1, parameter RESETS = 1, parameter LEGAL = 0,      // LEGAL = 1: only legal descriptors are offered (the refusal of illegal ones is a check of its own, with LEGAL = 0)
                      
                       parameter WB = 1, parameter AWD = 3, parameter TGW = 2, parameter DQ = 1, parameter CQ = 2, parameter LW = 4, parameter IDW = 2, parameter L1AW = 4, parameter QD = 4,
                       parameter OW = $clog2(NO + 1), parameter SCW = $clog2(ORW + 1), parameter LBW = $clog2(WB + 1)) (
  input wire clk, input wire rst_n,
  input wire t_valid, input wire [AWD-1:0] t_base, input wire [LW-1:0] t_words, input wire [LBW-1:0] t_last, input wire [3:0] t_glg, input wire [7:0] t_g0, input wire [L1AW-1:0] t_l1, input wire [IDW-1:0] t_id,
  input wire [NLO-1:0] g_any, input wire h_ready, input wire [OW-1:0] e_any, input wire k_valid, input wire [IDW-1:0] k_id, input wire [1:0] k_epoch, input wire [1:0] cfg_epoch
);
  wire t_ready, t_err, h_valid, d_valid, sr_valid, busy, o_cwait, o_drop, o_kerr; wire [L1AW-1:0] h_addr; wire [LW-1:0] h_words; wire [LBW-1:0] h_last; wire [IDW-1:0] h_id, d_id, sr_id; wire [1:0] h_epoch;
  wire [NLO-1:0] rq_valid; wire [NLO*AWD-1:0] rq_addr; wire [NLO*TGW-1:0] rq_tag; wire [OW-1:0] e_count; wire [NO*WB*8-1:0] e_data; wire [SCW-1:0] o_occ, o_resv; wire [SCW+7:0] o_egl;
  wire [NLO-1:0] rq_grant = rq_valid & g_any;
  wire [OW-1:0] e_take = (e_any < e_count) ? e_any : e_count;
  // the memory's response pipeline (never reset)
  reg [NLO-1:0] pv [0:RLAT-1]; reg [NLO*TGW-1:0] pt [0:RLAT-1]; reg [NLO*AWD-1:0] pa [0:RLAT-1]; integer s;
  initial for (s = 0; s < RLAT; s = s + 1) pv[s] = {NLO{1'b0}};
  always @(posedge clk) begin pv[0] <= rst_n ? rq_grant : {NLO{1'b0}}; pt[0] <= rq_tag; pa[0] <= rq_addr; for (s = 1; s < RLAT; s = s + 1) begin pv[s] <= pv[s-1]; pt[s] <= pt[s-1]; pa[s] <= pa[s-1]; end end
  reg [NLO*WB*8-1:0] rs_data; integer l;
  always @(*) for (l = 0; l < NLO; l = l + 1) rs_data[l*WB*8 +: WB*8] = {{(WB*8-AWD){1'b0}}, pa[RLAT-1][l*AWD +: AWD]};
  l0_dma_out #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .NLO(NLO), .ISS(ISS), .ORW(ORW), .EGQ(EGQ), .NO(NO), .TGW(TGW), .DQ(DQ), .CQ(CQ), .LW(LW), .L1AW(L1AW), .IDW(IDW), .EPW(2)) dut (.clk(clk), .rst_n(rst_n), .cfg_epoch(cfg_epoch),
    .t_valid(t_valid), .t_ready(t_ready), .t_err(t_err), .t_base(t_base), .t_words(t_words), .t_last(t_last), .t_glg(t_glg), .t_g0(t_g0), .t_l1(t_l1), .t_id(t_id),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(pv[RLAT-1]), .rs_tag(pt[RLAT-1]), .rs_data(rs_data),
    .h_valid(h_valid), .h_ready(h_ready), .h_addr(h_addr), .h_words(h_words), .h_last(h_last), .h_id(h_id), .h_epoch(h_epoch), .e_count(e_count), .e_data(e_data), .e_take(e_take),
    .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .d_valid(d_valid), .d_id(d_id), .sr_valid(sr_valid), .sr_id(sr_id), .busy(busy), .o_occ(o_occ), .o_resv(o_resv), .o_cwait(o_cwait), .o_drop(o_drop), .o_kerr(o_kerr), .o_eglevel(o_egl));
  // completion (asserts inside the monitor under FORMAL)
  wire [15:0] mv; wire [31:0] m0, m1, m2;
  out_completion_monitor #(.LW(LW), .IDW(IDW), .EPW(2), .CW(OW), .QD(QD)) mon (.clk(clk), .rst_n(rst_n), .t_valid(t_valid), .t_ready(t_ready), .t_err(t_err), .t_words(t_words), .t_id(t_id), .e_take(e_take),
    .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .cfg_epoch(cfg_epoch), .d_valid(d_valid), .d_id(d_id), .viol(mv), .accepted(m0), .completed(m1), .words(m2));
  // environment rules: reset pattern, held descriptor (RV), a constant epoch between resets
  reg f_init = 1'b1; reg f_past = 1'b0; reg pt_v, pt_r; reg [AWD+LW+LBW+4+8+L1AW+IDW-1:0] pt_p; reg [1:0] pe;
  wire [AWD+LW+LBW+4+8+L1AW+IDW-1:0] tp = {t_base, t_words, t_last, t_glg, t_g0, t_l1, t_id};
  always @(posedge clk) begin f_init <= 1'b0; f_past <= rst_n; pt_v <= t_valid; pt_r <= t_ready; pt_p <= tp; pe <= cfg_epoch; end
  always @(*) begin
    if (f_init) assume (!rst_n);
    if (RESETS == 0 && !f_init) assume (rst_n);
    if (!rst_n) assume (!t_valid);
    if (LEGAL != 0 && t_valid) assume (!bad);
    if (rst_n && f_past) begin assume (cfg_epoch == pe); if (pt_v && !pt_r) assume (t_valid && tp == pt_p); end
  end
  // the reference stream: the accepted descriptors in order (first word, words, region, L1 address, valid bytes, identifier), how many requests
  // L1 has taken and how many words of the oldest sending descriptor have left
  function [AWD-1:0] phys; input [AWD-1:0] u; input [3:0] g; input [7:0] o; begin phys = ((u >> g) * NB) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  localparam QN = $clog2(QD + 1);
  // packed vectors, not memories: a read whose address depends on another read of the same memory is a structural loop for the SMT backend
  reg [QD*AWD-1:0] qb; reg [QD*LW-1:0] qn; reg [QD*4-1:0] qg; reg [QD*8-1:0] qo; reg [QD*L1AW-1:0] qa; reg [QD*LBW-1:0] ql; reg [QD*IDW-1:0] qi;
  reg [QN-1:0] wn, sn, hn;      // descriptors accepted (modulo the queue is not needed: the bound keeps the count below QD), sending, with a request taken
  reg [LW-1:0] sofs;            // words of descriptor `sn` that have left
  wire bad = (t_words == 0) || (t_glg > $clog2(NB)) || ({1'b0, t_g0} + (9'd1 << t_glg) > NB) || (t_last > WB) || ((({1'b0, t_base} + t_words - 1'b1) >> t_glg) >= DEPTH);
  wire acc = t_valid && t_ready;
  integer w; reg [QN-1:0] cs; reg [LW-1:0] co; reg ok; reg hp_v; reg [L1AW+LW+LBW+IDW-1:0] hp_p;
  // the words taken in this cycle against the reference stream; the egress port of this harness has two words (NO = 2), written out stage
  // by stage as separate nets (a loop over a shared variable is a structural loop for the tool)
  generate if (NO != 2) begin : g_illegal PE_ILLEGAL_PARAMETERS_dmao_contract_needs_NO_2 u(); end endgenerate
  wire [AWD-1:0] x0 = phys(qb[sn*AWD +: AWD] + sofs[AWD-1:0], qg[sn*4 +: 4], qo[sn*8 +: 8]);
  wire e0 = (sofs + 1'b1 == qn[sn*LW +: LW]);
  wire [QN-1:0] s1 = e0 ? sn + 1'b1 : sn; wire [LW-1:0] f1 = e0 ? {LW{1'b0}} : sofs + 1'b1;
  wire [AWD-1:0] x1 = phys(qb[s1*AWD +: AWD] + f1[AWD-1:0], qg[s1*4 +: 4], qo[s1*8 +: 8]);
  wire e1 = (f1 + 1'b1 == qn[s1*LW +: LW]);
  wire [QN-1:0] s2 = e1 ? s1 + 1'b1 : s1; wire [LW-1:0] f2 = e1 ? {LW{1'b0}} : f1 + 1'b1;
  wire ok0 = (sn < wn) && (e_data[0 +: WB*8] == {{(WB*8-AWD){1'b0}}, x0});
  wire ok1 = (s1 < wn) && (e_data[WB*8 +: WB*8] == {{(WB*8-AWD){1'b0}}, x1});
  always @(*) begin
    ok = (e_take < 1 || ok0) && (e_take < 2 || ok1);
    cs = (e_take >= 2) ? s2 : (e_take == 1) ? s1 : sn;
    co = (e_take >= 2) ? f2 : (e_take == 1) ? f1 : sofs;
  end
  always @(*) if (!f_init && rst_n) begin
    if (acc) assert (t_err == bad);
    else assert (!t_err);
    assert ({1'b0, o_occ} + o_resv <= ORW);
    assert (ok);
    if (h_valid) begin assert (hn < wn); if (hn < wn) assert (h_addr == qa[hn*L1AW +: L1AW] && h_words == qn[hn*LW +: LW] && h_last == ql[hn*LBW +: LBW] && h_id == qi[hn*IDW +: IDW] && h_epoch == cfg_epoch); end
    if (f_past && hp_v) assert (h_valid && {h_addr, h_words, h_last, h_id} == hp_p);
    assume (wn < QD - 1);      // the harness's queue is long enough for the bound
  end
  always @(posedge clk) if (!rst_n) begin wn <= 0; sn <= 0; hn <= 0; sofs <= 0; hp_v <= 1'b0; end else begin
    if (acc && !bad) begin qb[wn*AWD +: AWD] <= t_base; qn[wn*LW +: LW] <= t_words; qg[wn*4 +: 4] <= t_glg; qo[wn*8 +: 8] <= t_g0; qa[wn*L1AW +: L1AW] <= t_l1; ql[wn*LBW +: LBW] <= t_last; qi[wn*IDW +: IDW] <= t_id; wn <= wn + 1'b1; end
    sn <= cs; sofs <= co;
    if (h_valid && h_ready) hn <= hn + 1'b1;
    hp_v <= h_valid && !h_ready; hp_p <= {h_addr, h_words, h_last, h_id};
  end
  // the read lanes obey request / grant: a request stays, with its address, until granted
  reg [NLO-1:0] lq_v, lq_g; reg [NLO*AWD-1:0] lq_a;
  always @(posedge clk) begin lq_v <= rst_n ? rq_valid : {NLO{1'b0}}; lq_g <= rq_grant; lq_a <= rq_addr; end
  always @(*) if (!f_init && rst_n && f_past) for (l = 0; l < NLO; l = l + 1) if (lq_v[l] && !lq_g[l]) assert (rq_valid[l] && rq_addr[l*AWD +: AWD] == lq_a[l*AWD +: AWD]);
endmodule
