// Formal harness of rtl/l1/l1_wr.v (PE-1.4, docs/32, requirements F4 to F6, F11). FORMAL ONLY. Bounded checks.
// Environment: write requests are free (any word address, 0 to MAXW words, any count of valid last bytes up to WB, any identifier and
// epoch, in any cycle); the stream offers any number of words with any data; two banks (bank = address bit 0), each of which either
// writes in a cycle or does not, freely; a bank that writes takes the lane l1_xbar would take (the first, in cyclic order from the
// channel's pointer, that holds a word for it: l1_xbar_fv A3); with RESETS = 1 a reset comes in any cycle.
//   C1  the link monitor rtl/interfaces/l1_link_monitor.sv (its FORMAL assertions): a word is taken only if offered and expected (C-3);
//       an acknowledgment only for the oldest request, with its identifier and epoch, after its last word was taken (O-3 (a), E-3, T-1,
//       I-1, I-3); never more requests outstanding than the limit, none accepted at the limit (C-4); nothing in a reset (R-1)
//   C2  one symbolic word address: the harness keeps the word as the granted bank writes leave it, and as the stream says it should be
//       (the words taken, in order, each to request address + index, a last word under its valid bytes). At an acknowledgment, if every
//       word taken so far for that address belongs to the acknowledged request or an older one, the two are equal: the request's words
//       are in the bank, at the right address, under the right mask, in stream order (T-2, C-2); and with no request outstanding the two
//       are equal (nothing else was written)
module l1_wr_fv #(parameter WB = 2, parameter NO = 2, parameter NLW = 2, parameter WQ = 2, parameter WF = 4, parameter AW = 3, parameter MASKG = 1, parameter RESETS = 0, parameter MAXW = 4) (input wire clk);
  localparam OW = $clog2(NO + 1), LBW = $clog2(WB + 1), MKW = WB / MASKG, FWW = (NLW > 1) ? $clog2(NLW) : 1, FPW = (WF > 1) ? $clog2(WF) : 1, QW = (WQ > 1) ? $clog2(WQ) : 1, SH = $clog2(WB);
  (* anyseq *) reg rst_any; (* anyseq *) reg wq_valid; (* anyseq *) reg [AW-1:0] wq_wa; (* anyseq *) reg [15:0] wq_words; (* anyseq *) reg [LBW-1:0] wq_last; (* anyseq *) reg [7:0] wq_id; (* anyseq *) reg [1:0] wq_epoch;
  (* anyseq *) reg [OW-1:0] eg_count; (* anyseq *) reg [NO*WB*8-1:0] eg_data; (* anyseq *) reg [1:0] bank_en;
  (* anyconst *) reg [OW-1:0] cfg_ew; (* anyconst *) reg [7:0] cfg_wmax; (* anyconst *) reg [AW-1:0] fa; (* anyconst *) reg [WB*8-1:0] fm0;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0;
  wire rst_n = !f_init && !(RESETS != 0 && rst_any);
  wire wq_ready, k_valid, es_fifo, es_nohdr, o_warb, st_illegal; wire [OW-1:0] eg_take; wire [7:0] k_id, o_wout; wire [1:0] k_epoch; wire [NLW-1:0] lw_valid; wire [NLW*AW-1:0] lw_addr; wire [NLW*WB*8-1:0] lw_data;
  wire [NLW*MKW-1:0] lw_mask; wire [FWW-1:0] lw_first; wire [FPW:0] o_fifo;
  always @* begin assume (eg_count <= NO); assume (wq_words <= MAXW); assume (wq_last <= WB); assume (MASKG == 1 || (wq_last % MASKG) == 0); end
  // the two banks
  reg [NLW-1:0] lw_grant; integer b, c, l; reg fnd;
  always @* begin
    lw_grant = {NLW{1'b0}};
    for (b = 0; b < 2; b = b + 1) begin
      fnd = 1'b0;
      for (c = 0; c < NLW; c = c + 1) begin
        l = (NLW == 1) ? 0 : ((lw_first + c) % NLW);
        if (!fnd && lw_valid[l] && lw_addr[l*AW] == b) begin fnd = 1'b1; lw_grant[l] = bank_en[b]; end
      end
    end
  end
  l1_wr #(.WB(WB), .NO(NO), .NLW(NLW), .WQ(WQ), .WF(WF), .AW(AW), .MASKG(MASKG)) dut (.clk(clk), .rst_n(rst_n), .flush(1'b0), .cfg_ew(cfg_ew), .cfg_wmax(cfg_wmax), .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_addr({{(32-AW-SH){1'b0}}, wq_wa} << SH),
    .wq_words(wq_words), .wq_last(wq_last), .wq_id(wq_id), .wq_epoch(wq_epoch), .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .lw_valid(lw_valid), .lw_addr(lw_addr),
    .lw_data(lw_data), .lw_mask(lw_mask), .lw_first(lw_first), .lw_grant(lw_grant), .o_wout(o_wout), .o_fifo(o_fifo), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .o_warb(o_warb), .st_illegal(st_illegal));
  // ---- C1
  wire [16*8-1:0] mv; wire [31:0] m0, m1, m2;
  l1_link_monitor #(.NI(1), .NO(NO), .QD(WQ + 1)) mon (.clk(clk), .rst_n(rst_n), .rq_valid(1'b0), .rq_ready(1'b0), .rq_words(16'd0), .ig_count(1'b0), .ig_take(1'b0), .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_words(wq_words), .wq_id(wq_id),
    .wq_epoch(wq_epoch), .eg_count(eg_count), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .lim_r(8'd255), .lim_w((cfg_wmax < WQ) ? cfg_wmax : WQ), .viol(mv), .n_rq(m0), .n_wq(m1), .n_k(m2));
  always @* if (rst_n) begin assert (o_fifo <= WF); assert (eg_take <= cfg_ew && eg_take <= NO); end
  // ---- C2
  reg [WB*8-1:0] fm, gx; reg [7:0] g_owner; reg g_has; reg [7:0] n_acc, n_ack;
  reg [WQ*AW-1:0] ga; reg [WQ*16-1:0] gn; reg [WQ*LBW-1:0] gl; reg [WQ*8-1:0] go_; reg [QW-1:0] gh, gt; reg [QW:0] gc; reg [15:0] goff;      // requests whose words are still being taken, oldest first
  function [QW-1:0] nx; input [QW-1:0] q; begin nx = (q == WQ - 1) ? {QW{1'b0}} : q + 1'b1; end endfunction
  wire acc = wq_valid && wq_ready && rst_n;
  integer i, m, x; reg [WB*8-1:0] nf, ng; reg [QW-1:0] e; reg [QW:0] n; reg [15:0] o; reg [7:0] ow; reg oh; reg [LBW-1:0] lb;
  always @(posedge clk) if (f_init) begin fm <= fm0; gx <= fm0; g_has <= 1'b0; g_owner <= 8'd0; n_acc <= 8'd0; n_ack <= 8'd0; gh <= 0; gt <= 0; gc <= 0; goff <= 0; end
  else if (!rst_n) begin gx <= fm; g_has <= 1'b0; gh <= 0; gt <= 0; gc <= 0; goff <= 0; n_acc <= 8'd0; n_ack <= 8'd0; end      // a reset drops what is in flight: the bank keeps what was written
  else begin
    nf = fm;
    for (i = 0; i < NLW; i = i + 1) if (lw_valid[i] && lw_grant[i] && lw_addr[i*AW +: AW] == fa)
      for (m = 0; m < WB; m = m + 1) if (lw_mask[i*MKW + m / MASKG]) nf[m*8 +: 8] = lw_data[i*WB*8 + m*8 +: 8];
    fm <= nf;
    ng = gx; e = gh; n = gc; o = goff; ow = g_owner; oh = g_has;
    for (x = 0; x < NO; x = x + 1) if (x < eg_take) begin
      if (n != 0) begin
        if (ga[e*AW +: AW] + o[AW-1:0] == fa) begin
          lb = gl[e*LBW +: LBW];
          for (m = 0; m < WB; m = m + 1) if (!(o == gn[e*16 +: 16] - 16'd1 && lb != 0) || (m < lb)) ng[m*8 +: 8] = eg_data[x*WB*8 + m*8 +: 8];
          ow = go_[e*8 +: 8]; oh = 1'b1;
        end
        o = o + 16'd1;
        if (o == gn[e*16 +: 16]) begin o = 16'd0; e = nx(e); n = n - 1'b1; end
      end
    end
    if (acc) begin
      n_acc <= n_acc + 8'd1;
      if (wq_words != 16'd0) begin ga[gt*AW +: AW] <= wq_wa; gn[gt*16 +: 16] <= wq_words; gl[gt*LBW +: LBW] <= wq_last; go_[gt*8 +: 8] <= n_acc; gt <= nx(gt); n = n + 1'b1; end      // a request with no words takes none
    end
    gx <= ng; g_owner <= ow; g_has <= oh; gh <= e; gc <= n; goff <= o;
    if (k_valid) n_ack <= n_ack + 8'd1;
  end
  always @* if (rst_n && !f_init) begin
    if (k_valid && (!g_has || g_owner <= n_ack)) assert (fm == gx);
    if (o_wout == 8'd0) assert (fm == gx);
  end
endmodule
