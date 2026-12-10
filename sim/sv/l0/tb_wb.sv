// Unit bench of the result writer on the banked L0 (phase 5.2.4a, docs/54): rtl/l0/l0_wback.v as write client 0 of
// rtl/l0/l0_banked.v, a random competitor as write client 1, random reads, against a word-level reference.
//   Random tiles (partition, rows, bytes per row, BF16 or binary32 per partition), their destination descriptors pushed
//   per partition at random times, their rows presented in order per partition with random gaps.
//   - a row is not taken before its tile's destination descriptor is in the writer;
//   - every word the writer gets granted is at the address of that word of that row, with the row's bytes and the byte
//     mask of the row's length; every word of a row is written exactly once (partial rows: the words of a row are
//     granted in different cycles when banks are busy);
//   - `rc_valid` exactly when the last word of the row is granted, `c_valid` exactly for a tile's last row, with its
//     partition; at the commit every byte of the tile is in the memory (the reference after this cycle's writes);
//   - reads: a granted read returns the reference's word at the grant (so a read granted after a commit returns the
//     committed data), also when the competitor writes words of the row being written (same-address hazard);
//   - a single-port bank never reads and writes in one cycle, no bank takes two writes in one cycle;
//   - conservation: rows in = rows committed, words expected = words written, descriptors = tiles committed;
//   - at the end every bank word equals the reference.
// Output: "CNT name value" lines and "RESULT: PASS|FAIL".
module tb_wb;
  timeunit 1ns; timeprecision 1ps;
  parameter C = 8, NB = 4, WB = 8, DEPTH = 8192, RLAT = 1, TP = 1, ARB = 0, ACC = 1, MASKG = 1, RDW = 0, WARB = 0, WFIX = 0;
  parameter GLG = $clog2(NB), G0 = 0;       // the result space: 2^GLG banks from bank G0
  parameter NT = 300, MR = 6;                // tiles, rows per tile at most
  localparam NWL = (C*4 + WB - 1) / WB, AWD = $clog2(NB * DEPTH), MKW = WB / MASKG, SW = 8, NBW = $clog2(C*4 + 1), NL = 2, TGW = 1;
  wire [15:0] wr_pri = 16'd0; wire [NB*8-1:0] w_age;      // priority-level write arbitration (phase 5.2.4e.1): levels all equal here
  wire wr_urg = 1'b0;                      // FIFO-aware write arbitration (phase 5.2.4e) is not exercised here: with WARB = 3 the banks arbitrate round robin
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  logic [1:0] cfg_bf16 = 0;
  logic [1:0] t_valid = 0; wire [1:0] t_ready; logic [2*AWD-1:0] t_base = 0; logic [2*SW-1:0] t_stride = 0; logic [2*NBW-1:0] t_nbytes = 0;
  logic r_valid = 0, r_part = 0, r_last = 0; logic [C*32-1:0] r_data = 0; wire r_ready;
  wire [NWL-1:0] w_valid; wire [NWL*AWD-1:0] w_addr; wire [NWL*WB*8-1:0] w_data; wire [NWL*MKW-1:0] w_mask;
  wire c_valid, c_part, rc_valid, busy;
  logic [NWL-1:0] x_valid = 0; logic [NWL*AWD-1:0] x_addr = 0; logic [NWL*WB*8-1:0] x_data = 0; logic [NWL*MKW-1:0] x_mask = 0;      // the competitor
  wire [2*NWL-1:0] wr_valid = {x_valid, w_valid}, wr_ready; wire [2*NWL*AWD-1:0] wr_addr = {x_addr, w_addr};
  wire [2*NWL*WB*8-1:0] wr_data = {x_data, w_data}; wire [2*NWL*MKW-1:0] wr_mask = {x_mask, w_mask};
  logic [NL-1:0] rq_valid = 0; logic [NL*AWD-1:0] rq_addr = 0; logic [NL*TGW-1:0] rq_tag = 0; wire [NL-1:0] rq_grant, rs_valid; wire [NL*TGW-1:0] rs_tag; wire [NL*WB*8-1:0] rs_data;
  wire [NB-1:0] b_rd, b_wr, b_conf, b_wwc;
  l0_wback #(.C(C), .NB(NB), .WB(WB), .AWD(AWD), .MASKG(MASKG), .DQ(4), .SW(SW)) u_wb (.clk(clk), .rst_n(rst_n), .cfg_bf16(cfg_bf16), .cfg_glg(4'(GLG)), .cfg_g0(8'(G0)),
    .t_valid(t_valid), .t_ready(t_ready), .t_base(t_base), .t_stride(t_stride), .t_nbytes(t_nbytes), .r_valid(r_valid), .r_ready(r_ready), .r_part(r_part), .r_last(r_last), .r_data(r_data),
    .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(wr_ready[NWL-1:0]), .c_valid(c_valid), .c_part(c_part), .rc_valid(rc_valid), .busy(busy));
  l0_banked #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .RLAT(RLAT), .TP(TP), .MAP(0), .NRC(1), .NL(NL), .TGW(TGW), .MASKG(MASKG), .RDW(RDW), .ARB(ARB), .ACC(ACC), .FIXED(0),
              .NWC(2), .NWL(NWL), .WARB(WARB), .WFIX(WFIX)) u_l0 (.*);
  // ---------------------------------------------------------------- the tiles and the reference
  int tp [NT], tm [NT], tnb [NT], tbase [NT], tstr [NT]; logic [C*32-1:0] tdat [NT][MR];
  int pl [2][NT], pc [2], pp [2], pt [2], prow [2];         // per partition: its tiles in order, count, descriptors pushed, tile and row presented next
  logic [WB*8-1:0] sh [0:NB*DEPTH-1]; bit dirty [0:NB*DEPTH-1];
  int w_t = -1, w_row = 0, w_wait = 0; int got [64]; logic [NWL*WB*8-1:0] w_bytes = '0;
  int cq [2][NT], cq_w [2], cq_r [2];                         // tiles whose last row was taken, per partition, awaiting the commit pulse
  logic [WB*8-1:0] pipe [NL][4]; bit pv [NL][4];
  int errors = 0, cyc = 0, n_rows = 0, n_rc = 0, n_commit = 0, n_words = 0, n_exp = 0, n_xw = 0, n_rd = 0, n_same = 0, n_partial = 0, n_hold = 0, n_nodesc = 0, n_hot = 0, max_wait = 0, n_ww = 0, n_after = 0;
  int last_t = -1;
  logic [31:0] rnd = 32'h1357_9BDF;
  function automatic logic [31:0] nxt(input logic [31:0] x); nxt = {x[30:0], x[31] ^ x[21] ^ x[1] ^ x[0]}; endfunction
  function automatic int rn(input int m); rnd = nxt(nxt(nxt(nxt(nxt(rnd))))); return int'(rnd[30:8] % m); endfunction
  function automatic int phys(input int u); phys = (u >> GLG) * NB + G0 + (u & ((1 << GLG) - 1)); endfunction
  function automatic logic [NWL*WB*8-1:0] rowbytes(input int t, input int r);
    rowbytes = '0;
    if (cfg_bf16[tp[t]]) begin for (int j = 0; j < C; j++) rowbytes[j*16 +: 16] = tdat[t][r][j*32 +: 16]; end
    else rowbytes[C*32-1:0] = tdat[t][r];
  endfunction
  int o_seed = 1, o_wrp = 6, o_rdp = 8, o_gap = 4, o_hot = 0;
  bit done = 0; int drain = 0;
  always @(posedge clk) if (rst_n && !done) begin : main
    automatic logic [WB*8-1:0] wm, exp_w; automatic logic [WB*8-1:0] merged [64]; automatic int wg [64]; automatic bit all;
    cyc++;
    // ---------------- the writes granted in the cycle that just ended
    if (TP == 0 && (b_rd & b_wr) != 0) begin errors++; $display("ERROR: cycle %0d: a single-port bank read and wrote", cyc); end
    for (int b = 0; b < NB; b++) wg[b] = -1;
    n_ww += (b_wwc != 0);
    for (int x = 0; x < 2*NWL; x++) if (wr_ready[x]) begin
      automatic int a = int'(wr_addr[x*AWD +: AWD]), bk = a % NB;
      if (!wr_valid[x]) begin errors++; $display("ERROR: cycle %0d: write lane %0d granted without a request", cyc, x); end
      if (wg[bk] >= 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d took two writes", cyc, bk); end
      wg[bk] = x;
      for (int m = 0; m < WB; m++) wm[m*8 +: 8] = {8{wr_mask[x*MKW + m / MASKG]}};
      merged[bk] = (sh[a] & ~wm) | (wr_data[x*WB*8 +: WB*8] & wm);
      if (x >= NWL) n_xw++;
    end
    // the result writer's words against the row it holds
    for (int l = 0; l < NWL; l++) begin
      if (w_valid[l] && wr_ready[l]) begin
        n_words++; got[l]++;
        if (w_t < 0 || int'(w_addr[l*AWD +: AWD]) != phys(tbase[w_t] + w_row * tstr[w_t] + l)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result word at %0d, expected %0d", cyc, w_addr[l*AWD +: AWD], (w_t < 0) ? -1 : phys(tbase[w_t] + w_row * tstr[w_t] + l)); end
        else for (int m = 0; m < WB; m++) begin
          automatic bit me = ((l*WB + (m / MASKG) * MASKG) < tnb[w_t]);
          if (w_mask[l*MKW + m / MASKG] != me) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result write mask, lane %0d byte %0d", cyc, l, m); end
          else if (me && w_data[(l*WB + m)*8 +: 8] !== w_bytes[(l*WB + m)*8 +: 8]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result write data, lane %0d byte %0d", cyc, l, m); end
        end
      end
      if (w_valid[l] && !wr_ready[l]) w_wait++;
      if (w_valid[l] && (w_t < 0 || l*WB >= tnb[w_t])) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the writer asks for a word the row does not have", cyc); end
    end
    // reads: the response due now, then this cycle's grants
    for (int l = 0; l < NL; l++) begin
      if (rs_valid[l] != pv[l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: read lane %0d response valid %0d", cyc, l, rs_valid[l]); end
      else if (rs_valid[l] && rs_data[l*WB*8 +: WB*8] !== pipe[l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: read lane %0d data %h, expected %h", cyc, l, rs_data[l*WB*8 +: WB*8], pipe[l][RLAT-1]); end
      for (int st = RLAT - 1; st > 0; st--) begin pv[l][st] = pv[l][st-1]; pipe[l][st] = pipe[l][st-1]; end
      pv[l][0] = rq_grant[l];
      if (rq_grant[l]) begin
        automatic int a = int'(rq_addr[l*AWD +: AWD]);
        n_rd++;
        exp_w = sh[a];
        if (wg[a % NB] >= 0 && int'(wr_addr[wg[a % NB]*AWD +: AWD]) == a) begin n_same++; if (RDW != 0 && TP != 0) exp_w = merged[a % NB]; end
        pipe[l][0] = exp_w;
      end
    end
    for (int b = 0; b < NB; b++) if (wg[b] >= 0) sh[int'(wr_addr[wg[b]*AWD +: AWD])] = merged[b];
    // row and tile commit
    if (rc_valid) begin
      n_rc++;
      if (w_t < 0) begin errors++; $display("ERROR: cycle %0d: row commit without a row", cyc); end
      else begin
        for (int l = 0; l < NWL; l++) if (got[l] != int'(l*WB < tnb[w_t])) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: row committed with word %0d written %0d times", cyc, l, got[l]); end
        if (w_wait > max_wait) max_wait = w_wait;
        if (w_wait > 0) n_partial++;
        if (c_valid != (w_row + 1 == tm[w_t]) || (c_valid && int'(c_part) != tp[w_t])) begin errors++; $display("ERROR: cycle %0d: commit pulse of tile %0d row %0d", cyc, w_t, w_row); end
        if (c_valid) begin                       // every byte of the tile is in the memory now
          n_commit++; last_t = w_t;
          for (int r = 0; r < tm[w_t]; r++) begin
            automatic logic [NWL*WB*8-1:0] eb = rowbytes(w_t, r);
            for (int m = 0; m < NWL*WB; m++) if ((m / MASKG) * MASKG < tnb[w_t]) begin
              automatic int a = phys(tbase[w_t] + r * tstr[w_t] + m / WB);
              if (!dirty[a] && sh[a][(m % WB)*8 +: 8] !== eb[m*8 +: 8]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: tile %0d committed, row %0d byte %0d is not in the memory", cyc, w_t, r, m); end
            end
          end
        end
      end
      w_t = -1;
    end else if (c_valid) begin errors++; $display("ERROR: cycle %0d: tile commit without a row commit", cyc); end
    n_hold += (r_valid && !r_ready);
    // a row taken by the writer
    if (r_valid && r_ready) begin
      automatic int p = int'(r_part), t = pl[p][pt[p]];
      if (pt[p] >= pp[p]) begin errors++; $display("ERROR: cycle %0d: a row of tile %0d was taken before its destination was pushed", cyc, t); end
      if (w_t >= 0) begin errors++; $display("ERROR: cycle %0d: the writer took a row while it held one", cyc); end
      w_t = t; w_row = prow[p]; w_wait = 0; w_bytes = rowbytes(t, prow[p]);
      for (int l = 0; l < NWL; l++) got[l] = 0;
      n_rows++; n_exp += (tnb[t] + WB - 1) / WB;
      prow[p]++; if (prow[p] == tm[t]) begin prow[p] = 0; pt[p]++; end
    end
    // ---------------- stimulus for the next cycle
    t_valid <= 2'b00;
    for (int p = 0; p < 2; p++) if (pp[p] < pc[p] && t_ready[p] && !t_valid[p] && rn(o_gap + 1) == 0) begin
      automatic int t = pl[p][pp[p]];
      t_valid[p] <= 1'b1; t_base[p*AWD +: AWD] <= AWD'(tbase[t]); t_stride[p*SW +: SW] <= SW'(tstr[t]); t_nbytes[p*NBW +: NBW] <= NBW'(tnb[t]);
      pp[p]++;
    end
    if (!r_valid || r_ready) begin
      automatic int p = rn(2);
      r_valid <= 1'b0;
      if (pt[p] >= pc[p] || (r_valid && r_ready && int'(r_part) == p && 0)) p = 1 - p;
      // the row after the one just taken belongs to the next row index: prow / pt were advanced above
      if (pt[p] < pc[p] && (o_gap == 0 || rn(o_gap + 1) != 0) && (pt[p] < pp[p] || rn(6) == 0)) begin
        automatic int t = pl[p][pt[p]];
        if (pt[p] >= pp[p]) n_nodesc++;
        r_valid <= 1'b1; r_part <= 1'(p); r_last <= (prow[p] + 1 == tm[t]); r_data <= tdat[t][prow[p]];
      end
    end
    for (int l = 0; l < NWL; l++) if (!x_valid[l] || wr_ready[NWL + l]) begin
      automatic int a = (DEPTH/2 + rn(DEPTH/2)) * NB + ((WFIX != 0) ? (l + NWL * rn(NB / NWL)) : rn(NB)); automatic bit go = (rn(16) < o_wrp);
      if (o_hot != 0 && WFIX == 0 && w_t >= 0 && rn(o_hot) == 0) begin a = phys(tbase[w_t] + w_row * tstr[w_t] + rn(NWL)); if (go) begin dirty[a] = 1; n_hot++; end end
      x_valid[l] <= go; x_addr[l*AWD +: AWD] <= AWD'(a);
      for (int m = 0; m < WB; m++) x_data[(l*WB + m)*8 +: 8] <= 8'(rn(256));
      x_mask[l*MKW +: MKW] <= MKW'(rn(1 << 12) | (rn(3) == 0 ? '1 : 0));
    end
    for (int l = 0; l < NL; l++) if (!rq_valid[l] || rq_grant[l]) begin
      automatic int a = rn(NB * DEPTH);
      if (w_t >= 0 && rn(3) == 0) a = phys(tbase[w_t] + w_row * tstr[w_t] + rn(NWL));
      else if (last_t >= 0 && rn(2) == 0) begin a = phys(tbase[last_t] + rn(tm[last_t]) * tstr[last_t] + rn((tnb[last_t] + WB - 1) / WB)); n_after++; end
      rq_valid[l] <= (rn(16) < o_rdp); rq_addr[l*AWD +: AWD] <= AWD'(a);
    end
    all = (pt[0] == pc[0] && pt[1] == pc[1] && !busy && !r_valid);
    if (all) begin drain++; o_wrp = 0; o_rdp = 0; end
    if ((drain > 8 && x_valid == '0 && rq_valid == '0) || cyc > 4000 * NT) begin done = 1; x_valid <= '0; rq_valid <= '0; end
  end
  // end of the run: the banks against the reference, conservation
  int mis [0:NB-1]; bit go = 0, img = 0; int fst = 0;
  genvar gi;
  generate
    for (gi = 0; gi < NB; gi = gi + 1) begin : g_chk
      initial begin
        wait (img);
        for (int x = 0; x < DEPTH; x++) u_l0.g_bank[gi].u.mem[x] = sh[x * NB + gi];
      end
      always @(posedge go) begin
        mis[gi] = 0;
        for (int x = 0; x < DEPTH; x++) if (u_l0.g_bank[gi].u.mem[x] !== sh[x * NB + gi]) mis[gi]++;
      end
    end
  endgenerate
  always @(negedge clk) if (done) begin
    if (fst < 6) fst++;
    else if (!go) go = 1;
    else begin
      automatic int m = 0, nt = pc[0] + pc[1], nr = 0;
      for (int b = 0; b < NB; b++) m += mis[b];
      for (int t = 0; t < nt; t++) nr += tm[t];
      if (m != 0) begin errors++; $display("ERROR: %0d bank words differ from the reference", m); end
      if (n_rows != nr || n_rc != nr || n_commit != nt || n_words != n_exp || pt[0] != pc[0] || pt[1] != pc[1]) begin
        errors++; $display("ERROR: conservation: %0d rows of %0d taken, %0d committed, %0d tiles of %0d committed, %0d words written of %0d", n_rows, nr, n_rc, n_commit, nt, n_words, n_exp);
      end
      $display("CNT cycles %0d", cyc); $display("CNT tiles %0d", n_commit); $display("CNT rows %0d", n_rows); $display("CNT result_words %0d", n_words); $display("CNT competitor_words %0d", n_xw);
      $display("CNT reads %0d", n_rd); $display("CNT same_word_read_write_cycles %0d", n_same); $display("CNT rows_written_in_several_cycles %0d", n_partial); $display("CNT max_row_wait_lane_cycles %0d", max_wait);
      $display("CNT row_hold_cycles %0d", n_hold); $display("CNT rows_presented_before_their_descriptor %0d", n_nodesc); $display("CNT competitor_writes_into_the_row_being_written %0d", n_hot);
      $display("CNT write_write_conflict_cycles %0d", n_ww); $display("CNT reads_of_committed_tiles %0d", n_after);
      $display("tb_wb: C=%0d NB=%0d WB=%0d TP=%0d ARB=%0d ACC=%0d MASKG=%0d WARB=%0d WFIX=%0d GLG=%0d G0=%0d RLAT=%0d RDW=%0d: %0d errors", C, NB, WB, TP, ARB, ACC, MASKG, WARB, WFIX, GLG, G0, RLAT, RDW, errors);
      $display("RESULT: %s", (errors == 0) ? "PASS" : "FAIL");
      $finish;
    end
  end
  initial begin
    automatic int cur = 0;
    void'($value$plusargs("seed=%d", o_seed)); void'($value$plusargs("wrp=%d", o_wrp)); void'($value$plusargs("rdp=%d", o_rdp)); void'($value$plusargs("gap=%d", o_gap)); void'($value$plusargs("hot=%d", o_hot));
    rnd = 32'h1357_9BDF ^ (o_seed * 32'h9E37_79B9);
    cfg_bf16 = 2'(rn(4));
    for (int i = 0; i < NB * DEPTH; i++) begin rnd = nxt(nxt(nxt(rnd))); dirty[i] = 0; for (int m = 0; m < WB; m++) sh[i][m*8 +: 8] = 8'(rnd >> (m % 4) * 7) ^ 8'(i + m); end
    for (int p = 0; p < 2; p++) begin pc[p] = 0; pp[p] = 0; pt[p] = 0; prow[p] = 0; cq_w[p] = 0; cq_r[p] = 0; end
    for (int t = 0; t < NT; t++) begin
      automatic int p = rn(2), nw;
      tp[t] = p; tm[t] = 1 + rn(MR);
      tnb[t] = cfg_bf16[p] ? 2 * (1 + rn(C)) : ((rn(3) == 0) ? 4 * C : 1 + rn(4 * C));
      nw = (tnb[t] + WB - 1) / WB;
      tstr[t] = (WFIX != 0) ? NWL : nw + rn(3);
      tbase[t] = cur; cur += tstr[t] * tm[t];
      for (int r = 0; r < MR; r++) for (int j = 0; j < C; j++) tdat[t][r][j*32 +: 32] = {16'(rn(65536)), 16'(rn(65536))};
      pl[p][pc[p]] = t; pc[p]++;
    end
    if (cur + NWL > ((DEPTH / 2) << GLG)) begin $display("ERROR: the tiles need %0d words, the result space has %0d", cur, (DEPTH / 2) << GLG); $display("RESULT: FAIL"); $finish; end
    for (int l = 0; l < NL; l++) for (int s = 0; s < 4; s++) pv[l][s] = 0;
    img = 1;
    repeat (4) @(posedge clk);
    rst_n <= 1'b1;
  end
endmodule
