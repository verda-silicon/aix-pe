// Unit bench of the banked L0 and its readers (phase 5.2.3, docs/53): randomized descriptors, writes and backpressure
// against a word-level reference.
//   - every granted word request must return, on its lane, RLAT cycles later, with its tag and with the data the
//     reference had for that word at the grant (the old word, or the word being written in the same cycle if RDW = 1);
//   - every descriptor must produce exactly one beat, in the order of the descriptors, with its header and with the bytes
//     [shift, shift + nbytes) of its words, zero above (words of one beat are granted in different cycles and may come
//     from the same bank);
//   - a single-port bank never reads and writes in one cycle; no bank takes more than one read or one write per cycle;
//   - writes with a byte mask from NWC clients with NWL lanes each (phase 5.2.4a): a bank takes at most one write per
//     cycle; a lane is granted only for the bank it names (and, with WFIX, only for a bank it is wired to); every word
//     issued is written exactly once; with round-robin write arbitration no client loses a bank to the other clients
//     more than NWC - 1 times in a row; at the end every bank word equals the reference;
//   - conservation: descriptors = beats, granted words = returned words, nothing left in the readers.
// Output: "CNT name value" lines and "RESULT: PASS|FAIL".
module tb_l0;
  timeunit 1ns; timeprecision 1ps;
  parameter NB = 4, WB = 8, DEPTH = 64, RLAT = 1, TP = 1, MAP = 0, ARB = 0, ACC = 1, FIXED = 0, NRC = 1, RB = 6, RDW = 0, MASKG = 1, BUSB = 32;
  parameter NWC = 1, NWL = 1, WARB = 0, WFIX = 0;
  parameter ND = 3000;                       // descriptors per client
  localparam NL = BUSB / WB + ((FIXED != 0) ? 0 : 1);
  localparam AWD = $clog2(NB * DEPTH), TGW = (RB > 1) ? $clog2(RB) : 1, NWW = $clog2(NL + 1), SHW = (WB > 1) ? $clog2(WB) : 1, NBW = $clog2(BUSB + 1), MW = 16;
  wire [15:0] wr_pri = 16'd0; wire [NB*8-1:0] w_age;      // priority-level write arbitration (phase 5.2.4e.1): levels all equal here
  wire wr_urg = 1'b0;                      // FIFO-aware write arbitration (phase 5.2.4e) is not exercised here: with WARB = 3 the banks arbitrate round robin
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  logic [NRC-1:0] d_valid = 0; logic [NRC*NWW-1:0] d_nw = 0; logic [NRC*NL*AWD-1:0] d_addr = 0; logic [NRC*SHW-1:0] d_shift = 0; logic [NRC*NBW-1:0] d_nbytes = 0; logic [NRC*MW-1:0] d_meta = 0;
  wire [NRC-1:0] d_ready, d_rdy_nxt, o_valid, stall; logic [NRC-1:0] o_ready = 0;
  wire [NRC*BUSB*8-1:0] o_data; wire [NRC*MW-1:0] o_meta;
  wire [NRC*NL-1:0] rq_valid, rq_grant, rs_valid; wire [NRC*NL*AWD-1:0] rq_addr; wire [NRC*NL*TGW-1:0] rq_tag, rs_tag; wire [NRC*NL*WB*8-1:0] rs_data;
  localparam NWX = NWC * NWL, MKW = WB / MASKG;
  logic [NWX-1:0] wr_valid = 0; logic [NWX*AWD-1:0] wr_addr = 0; logic [NWX*WB*8-1:0] wr_data = 0; logic [NWX*MKW-1:0] wr_mask = 0; wire [NWX-1:0] wr_ready;
  wire [NB-1:0] b_rd, b_wr, b_conf, b_wwc;
  l0_banked #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .RLAT(RLAT), .TP(TP), .MAP(MAP), .NRC(NRC), .NL(NL), .TGW(TGW), .MASKG(MASKG), .RDW(RDW), .ARB(ARB), .ACC(ACC), .FIXED(FIXED), .NWC(NWC), .NWL(NWL), .WARB(WARB), .WFIX(WFIX)) u_l0 (.*);
  genvar gi;
  generate
    for (gi = 0; gi < NRC; gi = gi + 1) begin : g_rd
      wire [TGW:0] su;
      l0_reader #(.NL(NL), .WB(WB), .AWD(AWD), .BUSB(BUSB), .RB(RB), .TGW(TGW), .MW(MW), .SHW(SHW), .NBW(NBW), .NWW(NWW)) u (.clk(clk), .rst_n(rst_n),
        .d_valid(d_valid[gi]), .d_ready(d_ready[gi]), .d_ready_nxt(d_rdy_nxt[gi]), .d_nw(d_nw[gi*NWW +: NWW]), .d_addr(d_addr[gi*NL*AWD +: NL*AWD]), .d_shift(d_shift[gi*SHW +: SHW]),
        .d_nbytes(d_nbytes[gi*NBW +: NBW]), .d_meta(d_meta[gi*MW +: MW]), .rq_valid(rq_valid[gi*NL +: NL]), .rq_addr(rq_addr[gi*NL*AWD +: NL*AWD]), .rq_tag(rq_tag[gi*NL*TGW +: NL*TGW]),
        .rq_grant(rq_grant[gi*NL +: NL]), .rs_valid(rs_valid[gi*NL +: NL]), .rs_tag(rs_tag[gi*NL*TGW +: NL*TGW]), .rs_data(rs_data[gi*NL*WB*8 +: NL*WB*8]),
        .o_valid(o_valid[gi]), .o_ready(o_ready[gi]), .o_data(o_data[gi*BUSB*8 +: BUSB*8]), .o_meta(o_meta[gi*MW +: MW]), .slots_used(su), .stall(stall[gi]));
    end
  endgenerate
  // ---------------------------------------------------------------- reference
  logic [WB*8-1:0] sh [0:NB*DEPTH-1];        // the memory as the reference sees it
  logic [WB*8-1:0] exw [2][64][16];          // [client][slot][lane]: the word expected for a granted request
  logic [WB*8-1:0] pipe [2][16][4]; logic [TGW-1:0] ptag [2][16][4]; bit pv [2][16][4];      // expected responses in flight: [client][lane][stage]
  int s_nw [2][64], s_shift [2][64], s_nb [2][64], s_meta [2][64]; int tailm [2], headm [2];
  int nwi = 0, ww_cycles = 0, max_wwait = 0, wwait [64], lostrun [8][64], max_lostrun = 0, wgb [64], multi_w = 0;
  int nd [2], nbeat [2], ngrant = 0, nresp = 0, nwr = 0, errors = 0, cyc = 0, same_rw = 0, multi_bank = 0, partial = 0, bp_cycles = 0, conf_cycles = 0, max_out = 0;
  logic [31:0] rnd = 32'h2468_ACE1;
  function automatic logic [31:0] nxt(input logic [31:0] x); nxt = {x[30:0], x[31] ^ x[21] ^ x[1] ^ x[0]}; endfunction
  function automatic int rn(input int m); rnd = nxt(nxt(nxt(nxt(nxt(rnd))))); return int'(rnd[30:8] % m); endfunction
  function automatic int bank_of(input int w); return (MAP == 0) ? (w % NB) : (w / DEPTH); endfunction
  int o_seed = 1, o_wrp = 8, o_bpp = 12, o_hot = 0;
  bit done = 0; int drain = 0;
  always @(posedge clk) if (rst_n && !done) begin : main
    automatic logic [WB*8-1:0] wm, exp_w; automatic logic [WB*8-1:0] merged [64]; automatic int wgrant_b [64]; automatic int ngw; automatic logic [BUSB*8-1:0] expd; automatic logic [NL*WB*8-1:0] cat;
    cyc++;
    // ---------------- checks on the cycle that just ended
    if (TP == 0 && (b_rd & b_wr) != 0) begin errors++; $display("ERROR: cycle %0d: a single-port bank read and wrote", cyc); end
    conf_cycles += (b_conf != 0);
    // the writes granted in the cycle that just ended: at most one per bank, each for the bank its lane names
    for (int b = 0; b < NB; b++) wgrant_b[b] = -1;
    ngw = 0; ww_cycles += (b_wwc != 0);
    for (int x = 0; x < NWX; x++) begin
      automatic int a = int'(wr_addr[x*AWD +: AWD]), bk;
      bk = bank_of(a);
      if (wr_ready[x]) begin
        ngw++;
        if (!wr_valid[x]) begin errors++; $display("ERROR: cycle %0d: write lane %0d granted without a request", cyc, x); end
        if (wgrant_b[bk] >= 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d took two writes", cyc, bk); end
        if (!b_wr[bk]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: write granted but bank %0d did not write", cyc, bk); end
        if (WFIX != 0 && (bk % NWL) != (x % NWL)) begin errors++; $display("ERROR: fixed write wiring: lane %0d granted bank %0d", x % NWL, bk); end
        wgrant_b[bk] = x;
        for (int m = 0; m < WB; m++) wm[m*8 +: 8] = {8{wr_mask[x*MKW + m / MASKG]}};
        merged[bk] = (sh[a] & ~wm) | (wr_data[x*WB*8 +: WB*8] & wm);
        if (wwait[x] > max_wwait) max_wwait = wwait[x];
        wwait[x] = 0;
      end else if (wr_valid[x]) wwait[x]++;
    end
    if (ngw > 1) multi_w++;
    for (int b = 0; b < NB; b++) begin
      if (b_wr[b] != (wgrant_b[b] >= 0)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d write flag %0d without a matching grant", cyc, b, b_wr[b]); end
      for (int c = 0; c < NWC; c++) begin           // fairness between the write clients on this bank
        automatic bit wants = 0;
        for (int l = 0; l < NWL; l++) if (wr_valid[c*NWL + l] && bank_of(int'(wr_addr[(c*NWL + l)*AWD +: AWD])) == b && (WFIX == 0 || (b % NWL) == l)) wants = 1;
        if (wgrant_b[b] >= 0 && wgrant_b[b] / NWL == c) lostrun[c][b] = 0;
        else if (wants && wgrant_b[b] >= 0) begin lostrun[c][b]++; if (lostrun[c][b] > max_lostrun) max_lostrun = lostrun[c][b]; end
      end
    end
    if (WARB == 1 && max_lostrun > NWC - 1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: a write client lost a bank %0d times in a row to the other clients", cyc, max_lostrun); end
    for (int c = 0; c < NRC; c++) begin
      automatic int out = 0;
      for (int l = 0; l < NL; l++) begin
        automatic int x = c * NL + l;
        // the response that is due now
        if (rs_valid[x] != pv[c][l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: client %0d lane %0d response valid %0d, expected %0d", cyc, c, l, rs_valid[x], pv[c][l][RLAT-1]); end
        else if (rs_valid[x]) begin
          nresp++;
          if (rs_tag[x*TGW +: TGW] !== ptag[c][l][RLAT-1] || rs_data[x*WB*8 +: WB*8] !== pipe[c][l][RLAT-1]) begin
            errors++; if (errors < 20) $display("ERROR: cycle %0d: client %0d lane %0d response tag %0d data %h, expected tag %0d data %h", cyc, c, l, rs_tag[x*TGW +: TGW], rs_data[x*WB*8 +: WB*8], ptag[c][l][RLAT-1], pipe[c][l][RLAT-1]);
          end
        end
        for (int st = RLAT - 1; st > 0; st--) begin pv[c][l][st] = pv[c][l][st-1]; pipe[c][l][st] = pipe[c][l][st-1]; ptag[c][l][st] = ptag[c][l][st-1]; end
        pv[c][l][0] = rq_grant[x];
        if (rq_grant[x]) begin
          automatic int a = int'(rq_addr[x*AWD +: AWD]);
          ngrant++;
          if (!rq_valid[x]) begin errors++; $display("ERROR: grant without a request"); end
          if (FIXED != 0 && (bank_of(a) % NL) != l) begin errors++; $display("ERROR: fixed wiring: lane %0d granted bank %0d", l, bank_of(a)); end
          exp_w = sh[a];
          if (wgrant_b[bank_of(a)] >= 0 && int'(wr_addr[wgrant_b[bank_of(a)]*AWD +: AWD]) == a) begin same_rw++; if (RDW != 0 && TP != 0) exp_w = merged[bank_of(a)]; end
          pipe[c][l][0] = exp_w; ptag[c][l][0] = rq_tag[x*TGW +: TGW];
          exw[c][int'(rq_tag[x*TGW +: TGW])][l] = exp_w;
        end
      end
      // a beat leaves
      if (o_valid[c] && o_ready[c]) begin
        automatic int sl = headm[c] % RB;
        cat = '0;
        for (int l = 0; l < s_nw[c][sl]; l++) cat[l*WB*8 +: WB*8] = exw[c][sl][l];
        cat = cat >> (s_shift[c][sl] * 8);
        expd = '0;
        for (int m = 0; m < BUSB; m++) if (m < s_nb[c][sl] && m < NL * WB) expd[m*8 +: 8] = cat[m*8 +: 8];
        if (int'(o_meta[c*MW +: MW]) != s_meta[c][sl]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: client %0d beat %0d out of order (header %0d)", cyc, c, s_meta[c][sl], o_meta[c*MW +: MW]); end
        if (o_data[c*BUSB*8 +: BUSB*8] !== expd) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: client %0d beat %0d data %h expected %h", cyc, c, s_meta[c][sl], o_data[c*BUSB*8 +: BUSB*8], expd); end
        headm[c]++; nbeat[c]++;
      end
      bp_cycles += (o_valid[c] && !o_ready[c]);
      out = tailm[c] - headm[c]; if (out > max_out) max_out = out;
      if (d_valid[c] && d_ready[c]) begin tailm[c]++; end
      if (d_valid[c] && !d_ready[c]) begin errors++; $display("ERROR: descriptor driven into a full reader"); end
    end
    for (int b = 0; b < NB; b++) if (wgrant_b[b] >= 0) begin sh[int'(wr_addr[wgrant_b[b]*AWD +: AWD])] = merged[b]; nwr++; end
    // ---------------- stimulus for the next cycle
    d_valid <= '0;
    for (int c = 0; c < NRC; c++) begin
      if (nd[c] < ND && d_rdy_nxt[c] && rn(4) != 0) begin
        automatic int nw = 1 + rn(NL), sl = tailm[c] % RB + 0, shf = (FIXED != 0) ? 0 : rn(WB), nb, used [64], dup = 0;
        automatic int slot = (tailm[c] + ((d_valid[c] && d_ready[c]) ? 0 : 0)) % RB;
        nb = 1 + rn(nw * WB - shf); if (nb > BUSB) nb = BUSB;
        if (nb < nw * WB - shf) partial++;
        d_valid[c] <= 1'b1; d_nw[c*NWW +: NWW] <= NWW'(nw); d_shift[c*SHW +: SHW] <= SHW'(shf); d_nbytes[c*NBW +: NBW] <= NBW'(nb); d_meta[c*MW +: MW] <= MW'(nd[c]);
        for (int b = 0; b < NB; b++) used[b] = 0;
        for (int l = 0; l < NL; l++) begin
          automatic int a = (o_hot != 0) ? rn(o_hot) : rn(NB * DEPTH);          // o_hot: few words, so reads and writes meet
          if (FIXED != 0) a = (MAP == 0) ? ((a / NB) * NB + l + NL * rn(NB / NL)) : ((l + NL * rn(NB / NL)) * DEPTH + (a % DEPTH));
          d_addr[(c*NL + l)*AWD +: AWD] <= AWD'(a);
          if (l < nw) begin if (used[bank_of(a)] != 0) dup = 1; used[bank_of(a)] = 1; end
        end
        multi_bank += dup;
        slot = tailm[c] % RB;
        s_nw[c][slot] = nw; s_shift[c][slot] = shf; s_nb[c][slot] = nb; s_meta[c][slot] = nd[c];
        nd[c]++;
      end
      o_ready[c] <= (rn(16) < o_bpp);
    end
    for (int x = 0; x < NWX; x++) if (!wr_valid[x] || wr_ready[x]) begin
      automatic int a = (o_hot != 0) ? rn(o_hot) : rn(NB * DEPTH); automatic bit go_ = (rn(16) < o_wrp);
      if (WFIX != 0) a = (MAP == 0) ? ((a / NB) * NB + (x % NWL) + NWL * rn(NB / NWL)) : (((x % NWL) + NWL * rn(NB / NWL)) * DEPTH + (a % DEPTH));
      wr_valid[x] <= go_; nwi += int'(go_);
      wr_addr[x*AWD +: AWD] <= AWD'(a);
      for (int m = 0; m < WB; m++) wr_data[(x*WB + m)*8 +: 8] <= 8'(rn(256));
      wr_mask[x*MKW +: MKW] <= MKW'(rn(1 << 12) | (rn(4) == 0 ? '1 : 0));
    end
    begin
      automatic bit all = 1;
      for (int c = 0; c < NRC; c++) if (nd[c] < ND || nbeat[c] < ND) all = 0;
      if (all) drain++;
      if (all && o_wrp != 0) o_wrp = 0;                 // stop issuing writes; the ones outstanding must still be granted
      if ((drain > 8 && wr_valid == '0) || cyc > 400 * ND) begin done = 1; if (wr_valid != '0) begin errors++; $display("ERROR: writes still pending at the end"); end wr_valid <= '0; end
    end
  end
  // end of the run: the banks against the reference, conservation
  int mis [0:NB-1]; bit go = 0, img = 0; int fst = 0;
  generate
    for (gi = 0; gi < NB; gi = gi + 1) begin : g_chk
      initial begin
        wait (img);
        for (int x = 0; x < DEPTH; x++) u_l0.g_bank[gi].u.mem[x] = sh[(MAP == 0) ? (x * NB + gi) : (gi * DEPTH + x)];
      end
      always @(posedge go) begin
        mis[gi] = 0;
        for (int x = 0; x < DEPTH; x++) if (u_l0.g_bank[gi].u.mem[x] !== sh[(MAP == 0) ? (x * NB + gi) : (gi * DEPTH + x)]) mis[gi]++;
      end
    end
  endgenerate
  always @(negedge clk) if (done) begin
    if (fst < 6) fst++;                       // let the last accepted write land
    else if (!go) go = 1;
    else begin
      automatic int m = 0;
      for (int b = 0; b < NB; b++) m += mis[b];
      if (m != 0) begin errors++; $display("ERROR: %0d bank words differ from the reference", m); end
      for (int c = 0; c < NRC; c++) if (nd[c] != ND || nbeat[c] != ND) begin errors++; $display("ERROR: client %0d: %0d descriptors, %0d beats", c, nd[c], nbeat[c]); end
      if (ngrant != nresp) begin errors++; $display("ERROR: %0d words granted, %0d returned", ngrant, nresp); end
      if (nwi != nwr) begin errors++; $display("ERROR: %0d words issued by the write lanes, %0d written", nwi, nwr); end
      $display("CNT writes_issued %0d", nwi); $display("CNT write_write_conflict_cycles %0d", ww_cycles); $display("CNT cycles_with_several_banks_written %0d", multi_w);
      $display("CNT max_write_wait_cycles %0d", max_wwait); $display("CNT max_losses_in_a_row_to_other_write_clients %0d", max_lostrun);
      $display("CNT cycles %0d", cyc); $display("CNT descriptors %0d", nd[0] + nd[1]); $display("CNT beats %0d", nbeat[0] + nbeat[1]); $display("CNT words_granted %0d", ngrant); $display("CNT words_returned %0d", nresp);
      $display("CNT writes %0d", nwr); $display("CNT same_word_read_write_cycles %0d", same_rw); $display("CNT beats_with_two_words_in_one_bank %0d", multi_bank); $display("CNT partial_beats %0d", partial);
      $display("CNT backpressure_cycles %0d", bp_cycles); $display("CNT bank_conflict_cycles %0d", conf_cycles); $display("CNT max_outstanding_beats %0d", max_out);
      $display("tb_l0: NB=%0d WB=%0d RLAT=%0d TP=%0d MAP=%0d ARB=%0d ACC=%0d FIXED=%0d NRC=%0d RB=%0d RDW=%0d: %0d errors", NB, WB, RLAT, TP, MAP, ARB, ACC, FIXED, NRC, RB, RDW, errors);
      $display("RESULT: %s", (errors == 0) ? "PASS" : "FAIL");
      $finish;
    end
  end
  initial begin
    void'($value$plusargs("seed=%d", o_seed)); void'($value$plusargs("wrp=%d", o_wrp)); void'($value$plusargs("bpp=%d", o_bpp)); void'($value$plusargs("hot=%d", o_hot));
    rnd = 32'h2468_ACE1 ^ (o_seed * 32'h9E37_79B9);
    for (int i = 0; i < NB * DEPTH; i++) begin rnd = nxt(nxt(nxt(rnd))); for (int m = 0; m < WB; m++) sh[i][m*8 +: 8] = 8'(rnd >> (m % 4) * 7) ^ 8'(i + m); end
    img = 1;
    for (int x = 0; x < 64; x++) begin wwait[x] = 0; for (int c = 0; c < 8; c++) lostrun[c][x] = 0; end
    for (int c = 0; c < 2; c++) begin nd[c] = (c < NRC) ? 0 : ND; nbeat[c] = (c < NRC) ? 0 : ND; tailm[c] = 0; headm[c] = 0; for (int l = 0; l < 16; l++) for (int s = 0; s < 4; s++) pv[c][l][s] = 0; end
    repeat (4) @(posedge clk);
    rst_n <= 1'b1;
  end
endmodule
