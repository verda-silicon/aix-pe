// Unit bench of the DMA refill client on the banked L0 (phase 5.2.4b, docs/55): rtl/l0/l0_dma.v as write client 0 of
// rtl/l0/l0_banked.v, a random competitor as write client 1 (with or without priority over it), random reads.
//   Random transfers (first word, length, bank group), descriptors pushed at random times, a source stream that offers
//   0 .. NWL words per cycle at random.
//   - the DMA takes at most what is offered, at most what its free lanes hold, and exactly the words of the transfer;
//   - every word it writes is a word of the transfer in progress, at its address, with its data, written exactly once;
//   - `d_valid` pulses exactly once per transfer, in the cycle its last word is granted, in descriptor order; at that
//     pulse every word of the transfer is in the memory (the reference after this cycle's writes);
//   - reads return the reference's word at the grant; no bank takes two writes per cycle; a single-port bank never
//     reads and writes together;
//   - conservation: words offered and taken = words written; at the end every bank word equals the reference.
// Output: "CNT name value" lines and "RESULT: PASS|FAIL".
module tb_dma;
  timeunit 1ns; timeprecision 1ps;
  parameter NB = 4, WB = 8, DEPTH = 4096, RLAT = 1, TP = 1, ARB = 0, ACC = 1, WARB = 0, NWL = 4, GLG = $clog2(NB), G0 = 0, NT = 200, MAXW = 40;
  localparam AWD = $clog2(NB * DEPTH), MKW = WB, LW = 16, CW = $clog2(NWL + 1), NL = 2, TGW = 1;
  wire [15:0] wr_pri = 16'd0; wire [NB*8-1:0] w_age;      // priority-level write arbitration (phase 5.2.4e.1): levels all equal here
  wire wr_urg = 1'b0;                      // FIFO-aware write arbitration (phase 5.2.4e) is not exercised here: with WARB = 3 the banks arbitrate round robin
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  logic t_valid = 0; wire t_ready; logic [AWD-1:0] t_base = 0; logic [LW-1:0] t_words = 0;
  logic [CW-1:0] s_count = 0; logic [NWL*WB*8-1:0] s_data = 0; wire [CW-1:0] s_take;
  wire [NWL-1:0] w_valid; wire [NWL*AWD-1:0] w_addr; wire [NWL*WB*8-1:0] w_data; wire [NWL*MKW-1:0] w_mask; wire d_valid, busy;
  logic [NWL-1:0] x_valid = 0; logic [NWL*AWD-1:0] x_addr = 0; logic [NWL*WB*8-1:0] x_data = 0; logic [NWL*MKW-1:0] x_mask = 0;
  wire [2*NWL-1:0] wr_valid = {x_valid, w_valid}, wr_ready; wire [2*NWL*AWD-1:0] wr_addr = {x_addr, w_addr};
  wire [2*NWL*WB*8-1:0] wr_data = {x_data, w_data}; wire [2*NWL*MKW-1:0] wr_mask = {x_mask, w_mask};
  logic [NL-1:0] rq_valid = 0; logic [NL*AWD-1:0] rq_addr = 0; logic [NL*TGW-1:0] rq_tag = 0; wire [NL-1:0] rq_grant, rs_valid; wire [NL*TGW-1:0] rs_tag; wire [NL*WB*8-1:0] rs_data;
  wire [NB-1:0] b_rd, b_wr, b_conf, b_wwc;
  l0_dma #(.NB(NB), .WB(WB), .AWD(AWD), .NWL(NWL), .DQ(2), .LW(LW)) u_dma (.clk(clk), .rst_n(rst_n), .t_valid(t_valid), .t_ready(t_ready), .t_base(t_base), .t_words(t_words), .t_glg(4'(GLG)), .t_g0(8'(G0)),
    .s_count(s_count), .s_data(s_data), .s_take(s_take), .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(wr_ready[NWL-1:0]), .d_valid(d_valid), .busy(busy));
  l0_banked #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .RLAT(RLAT), .TP(TP), .MAP(0), .NRC(1), .NL(NL), .TGW(TGW), .MASKG(1), .RDW(0), .ARB(ARB), .ACC(ACC), .FIXED(0),
              .NWC(2), .NWL(NWL), .WARB(WARB), .WFIX(0)) u_l0 (.*);
  int tbase [NT], tw [NT], toff [NT]; logic [WB*8-1:0] dw [NT * MAXW];
  logic [WB*8-1:0] sh [0:NB*DEPTH-1]; int wcnt [0:NB*DEPTH-1];
  logic [WB*8-1:0] pipe [NL][4]; bit pv [NL][4];
  int pushed = 0, sp = 0, cur_t = 0, taken_t = 0, written_t = 0, errors = 0, cyc = 0, n_take = 0, n_wr = 0, n_xw = 0, n_done = 0, n_rd = 0, n_ww = 0, n_part = 0, n_full = 0, n_srcidle = 0;
  logic [31:0] rnd = 32'h0BAD_F00D;
  function automatic logic [31:0] nxt(input logic [31:0] x); nxt = {x[30:0], x[31] ^ x[21] ^ x[1] ^ x[0]}; endfunction
  function automatic int rn(input int m); rnd = nxt(nxt(nxt(nxt(nxt(rnd))))); return int'(rnd[30:8] % m); endfunction
  function automatic int phys(input int u); phys = (u >> GLG) * NB + G0 + (u & ((1 << GLG) - 1)); endfunction
  int o_seed = 1, o_wrp = 6, o_rdp = 8, o_src = 12, o_gap = 3;
  bit done = 0; int drain = 0;
  always @(posedge clk) if (rst_n && !done) begin : main
    automatic logic [WB*8-1:0] merged [64]; automatic int wg [64]; automatic int tk = int'(s_take);
    cyc++;
    if (TP == 0 && (b_rd & b_wr) != 0) begin errors++; $display("ERROR: cycle %0d: a single-port bank read and wrote", cyc); end
    n_ww += (b_wwc != 0);
    for (int b = 0; b < NB; b++) wg[b] = -1;
    for (int x = 0; x < 2*NWL; x++) if (wr_ready[x]) begin
      automatic int a = int'(wr_addr[x*AWD +: AWD]), bk = a % NB; automatic logic [WB*8-1:0] wm;
      if (!wr_valid[x]) begin errors++; $display("ERROR: cycle %0d: lane %0d granted without a request", cyc, x); end
      if (wg[bk] >= 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d took two writes", cyc, bk); end
      wg[bk] = x;
      for (int m = 0; m < WB; m++) wm[m*8 +: 8] = {8{wr_mask[x*MKW + m]}};
      merged[bk] = (sh[a] & ~wm) | (wr_data[x*WB*8 +: WB*8] & wm);
      if (x >= NWL) n_xw++;
      else begin                               // a word of the DMA: a word of the transfer in progress, with its data, once
        automatic int u = -1;
        n_wr++; written_t++;
        if (cur_t >= pushed) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the DMA wrote without a transfer", cyc); end
        else begin
          for (int i = 0; i < tw[cur_t]; i++) if (phys(tbase[cur_t] + i) == a) u = i;
          if (u < 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the DMA wrote word %0d, not a word of transfer %0d", cyc, a, cur_t); end
          else begin
            if (wr_data[x*WB*8 +: WB*8] !== dw[toff[cur_t] + u] || wr_mask[x*MKW +: MKW] !== '1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: DMA data / mask of transfer %0d word %0d", cyc, cur_t, u); end
            wcnt[a]++;
            if (wcnt[a] != 1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: transfer %0d word %0d written %0d times", cyc, cur_t, u, wcnt[a]); end
          end
        end
      end
    end
    for (int l = 0; l < NL; l++) begin
      if (rs_valid[l] != pv[l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: read lane %0d response valid", cyc, l); end
      else if (rs_valid[l] && rs_data[l*WB*8 +: WB*8] !== pipe[l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: read lane %0d data", cyc, l); end
      for (int st = RLAT - 1; st > 0; st--) begin pv[l][st] = pv[l][st-1]; pipe[l][st] = pipe[l][st-1]; end
      pv[l][0] = rq_grant[l];
      if (rq_grant[l]) begin n_rd++; pipe[l][0] = sh[int'(rq_addr[l*AWD +: AWD])]; end
    end
    for (int b = 0; b < NB; b++) if (wg[b] >= 0) sh[int'(wr_addr[wg[b]*AWD +: AWD])] = merged[b];
    // the source handshake of the cycle that just ended
    if (tk > int'(s_count)) begin errors++; $display("ERROR: cycle %0d: the DMA took %0d words, %0d were offered", cyc, tk, s_count); end
    n_take += tk; taken_t += tk; sp += tk;
    n_part += (tk > 0 && tk < int'(s_count)); n_full += (tk == NWL);
    if (d_valid) begin
      n_done++;
      if (cur_t >= pushed || taken_t != tw[cur_t] || written_t != tw[cur_t]) begin errors++; $display("ERROR: cycle %0d: transfer %0d done after %0d words taken, %0d written of %0d", cyc, cur_t, taken_t, written_t, tw[cur_t]); end
      else for (int i = 0; i < tw[cur_t]; i++) if (sh[phys(tbase[cur_t] + i)] !== dw[toff[cur_t] + i]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: transfer %0d done, word %0d is not in the memory", cyc, cur_t, i); end
      cur_t++; taken_t = 0; written_t = 0;
    end
    // ---------------- stimulus
    t_valid <= 1'b0;
    if (pushed < NT && t_ready && !t_valid && rn(o_gap + 1) == 0) begin
      t_valid <= 1'b1; t_base <= AWD'(tbase[pushed]); t_words <= LW'(tw[pushed]); pushed++;
    end
    begin                                       // the source: the words of the pushed transfers, in order, 0 .. NWL per cycle
      automatic int avail = ((pushed > 0) ? (toff[pushed-1] + tw[pushed-1]) : 0) - sp, c = (rn(16) < o_src) ? rn(NWL + 1) : 0;
      if (c > avail) c = avail;
      n_srcidle += (c == 0);
      s_count <= CW'(c);
      for (int i = 0; i < NWL; i++) s_data[i*WB*8 +: WB*8] <= (sp + i < NT * MAXW) ? dw[sp + i] : '0;
    end
    for (int l = 0; l < NWL; l++) if (!x_valid[l] || wr_ready[NWL + l]) begin
      x_valid[l] <= (rn(16) < o_wrp); x_addr[l*AWD +: AWD] <= AWD'((DEPTH/2 + rn(DEPTH/2)) * NB + rn(NB));
      for (int m = 0; m < WB; m++) x_data[(l*WB + m)*8 +: 8] <= 8'(rn(256));
      x_mask[l*MKW +: MKW] <= MKW'(rn(1 << 12) | (rn(3) == 0 ? '1 : 0));
    end
    for (int l = 0; l < NL; l++) if (!rq_valid[l] || rq_grant[l]) begin
      automatic int a = rn(NB * DEPTH);
      if (cur_t > 0 && rn(2) == 0) a = phys(tbase[cur_t-1] + rn(tw[cur_t-1]));
      rq_valid[l] <= (rn(16) < o_rdp); rq_addr[l*AWD +: AWD] <= AWD'(a);
    end
    if (cur_t == NT && !busy) begin drain++; o_wrp = 0; o_rdp = 0; end
    if ((drain > 8 && x_valid == '0 && rq_valid == '0) || cyc > 3000 * NT) begin done = 1; x_valid <= '0; rq_valid <= '0; end
  end
  int mis [0:NB-1]; bit go = 0, img = 0; int fst = 0;
  genvar gi;
  generate
    for (gi = 0; gi < NB; gi = gi + 1) begin : g_chk
      initial begin wait (img); for (int x = 0; x < DEPTH; x++) u_l0.g_bank[gi].u.mem[x] = sh[x * NB + gi]; end
      always @(posedge go) begin mis[gi] = 0; for (int x = 0; x < DEPTH; x++) if (u_l0.g_bank[gi].u.mem[x] !== sh[x * NB + gi]) mis[gi]++; end
    end
  endgenerate
  always @(negedge clk) if (done) begin
    if (fst < 6) fst++;
    else if (!go) go = 1;
    else begin
      automatic int m = 0, tot = 0;
      for (int b = 0; b < NB; b++) m += mis[b];
      for (int t = 0; t < NT; t++) tot += tw[t];
      if (m != 0) begin errors++; $display("ERROR: %0d bank words differ from the reference", m); end
      if (n_done != NT || n_take != tot || n_wr != tot || cur_t != NT) begin errors++; $display("ERROR: conservation: %0d transfers of %0d done, %0d words taken, %0d written of %0d", n_done, NT, n_take, n_wr, tot); end
      $display("CNT cycles %0d", cyc); $display("CNT transfers %0d", n_done); $display("CNT dma_words %0d", n_wr); $display("CNT competitor_words %0d", n_xw); $display("CNT reads %0d", n_rd);
      $display("CNT write_write_conflict_cycles %0d", n_ww); $display("CNT cycles_with_fewer_words_taken_than_offered %0d", n_part); $display("CNT cycles_with_all_lanes_filled %0d", n_full); $display("CNT source_idle_cycles %0d", n_srcidle);
      $display("tb_dma: NB=%0d WB=%0d TP=%0d ARB=%0d ACC=%0d WARB=%0d NWL=%0d GLG=%0d G0=%0d: %0d errors", NB, WB, TP, ARB, ACC, WARB, NWL, GLG, G0, errors);
      $display("RESULT: %s", (errors == 0) ? "PASS" : "FAIL");
      $finish;
    end
  end
  initial begin
    automatic int cur = 0, off = 0;
    void'($value$plusargs("seed=%d", o_seed)); void'($value$plusargs("wrp=%d", o_wrp)); void'($value$plusargs("rdp=%d", o_rdp)); void'($value$plusargs("src=%d", o_src)); void'($value$plusargs("gap=%d", o_gap));
    rnd = 32'h0BAD_F00D ^ (o_seed * 32'h9E37_79B9);
    for (int i = 0; i < NB * DEPTH; i++) begin rnd = nxt(nxt(nxt(rnd))); wcnt[i] = 0; for (int m = 0; m < WB; m++) sh[i][m*8 +: 8] = 8'(rnd >> (m % 4) * 7) ^ 8'(i + m); end
    for (int t = 0; t < NT; t++) begin
      tw[t] = 1 + rn(MAXW); tbase[t] = cur; toff[t] = off; cur += tw[t] + rn(3); off += tw[t];
      for (int i = 0; i < tw[t]; i++) for (int m = 0; m < WB; m++) dw[toff[t] + i][m*8 +: 8] = 8'(rn(256));
    end
    if (cur > ((DEPTH / 2) << GLG)) begin $display("ERROR: the transfers need %0d words", cur); $display("RESULT: FAIL"); $finish; end
    for (int l = 0; l < NL; l++) for (int s = 0; s < 4; s++) pv[l][s] = 0;
    img = 1;
    repeat (4) @(posedge clk);
    rst_n <= 1'b1;
  end
endmodule
