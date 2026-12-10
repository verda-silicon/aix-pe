// Unit bench of the synthetic vector-unit memory client on the banked L0 (phase 5.2.4d, docs/57): rtl/l0/l0_vsyn.v as
// read client 1 and write client 1 of rtl/l0/l0_banked.v, a random competitor as read client 0 and write client 0.
//   Random operations (move, unary, binary, reductions of one and two streams, fill; some in place), descriptors pushed
//   at random times.
//   - every word the client reads is a word of a source stream of the operation in progress, read exactly once;
//   - every word it writes is a word of the destination stream, written exactly once, and its data is the function of
//     the words that were READ (the values the memory returned), whatever was written elsewhere in between;
//   - `d_valid` pulses exactly once per operation, in descriptor order, when every word has been read and written; the
//     checksum of everything read equals the one computed from the values returned, in step order;
//   - reads of both clients return the reference's word at the grant; no bank takes two reads or two writes per cycle;
//     a single-port bank never reads and writes together; no lane is granted without a request;
//   - at the end every bank word equals the reference.
// Output: "CNT name value" lines and "RESULT: PASS|FAIL".
module tb_vs;
  timeunit 1ns; timeprecision 1ps;
  parameter NB = 4, WB = 8, DEPTH = 4096, RLAT = 1, TP = 1, ARB = 0, ACC = 1, WARB = 0, RARB = 0, NL = 4, NWL = 4, RB = 6, FIXED = 0, WFIX = 0;
  parameter GLG = $clog2(NB), G0 = 0, NT = 160, MAXW = 40, RBND = 8;
  localparam AWD = $clog2(NB * DEPTH), MKW = WB, LW = 16, TGW = (RB > 1) ? $clog2(RB) : 1, VW = $clog2(((NL > NWL) ? NL : NWL) + 1), ALIGN = (FIXED != 0 || WFIX != 0) ? NB : 1;
  wire [15:0] wr_pri = 16'd0; wire [NB*8-1:0] w_age;      // priority-level write arbitration (phase 5.2.4e.1): levels all equal here
  wire wr_urg = 1'b0;                      // FIFO-aware write arbitration (phase 5.2.4e) is not exercised here: with WARB = 3 the banks arbitrate round robin
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  logic t_valid = 0; wire t_ready; logic [3:0] t_op = 0; logic [3*AWD-1:0] t_base = 0; logic [LW-1:0] t_words = 0;
  logic [VW-1:0] cfg_vl = 1; logic [7:0] cfg_gap = 0;
  wire [NL-1:0] v_rq_valid; wire [NL*AWD-1:0] v_rq_addr; wire [NL*TGW-1:0] v_rq_tag;
  wire [NWL-1:0] w_valid; wire [NWL*AWD-1:0] w_addr; wire [NWL*WB*8-1:0] w_data; wire [NWL*MKW-1:0] w_mask; wire d_valid, busy; wire [31:0] chk;
  wire [TGW:0] rd_slots; wire rd_stall, s_desc, s_step;
  logic [NWL-1:0] x_valid = 0; logic [NWL*AWD-1:0] x_addr = 0; logic [NWL*WB*8-1:0] x_data = 0; logic [NWL*MKW-1:0] x_mask = 0;
  logic [NL-1:0] c_valid = 0; logic [NL*AWD-1:0] c_addr = 0;
  wire [2*NWL-1:0] wr_valid = {w_valid, x_valid}, wr_ready; wire [2*NWL*AWD-1:0] wr_addr = {w_addr, x_addr};
  wire [2*NWL*WB*8-1:0] wr_data = {w_data, x_data}; wire [2*NWL*MKW-1:0] wr_mask = {w_mask, x_mask};
  wire [2*NL-1:0] rq_valid = {v_rq_valid, c_valid}, rq_grant, rs_valid; wire [2*NL*AWD-1:0] rq_addr = {v_rq_addr, c_addr};
  wire [2*NL*TGW-1:0] rq_tag = {v_rq_tag, {(NL*TGW){1'b0}}}, rs_tag; wire [2*NL*WB*8-1:0] rs_data;
  wire [NB-1:0] b_rd, b_wr, b_conf, b_wwc;
  l0_vsyn #(.NB(NB), .WB(WB), .AWD(AWD), .NL(NL), .NWL(NWL), .RB(RB), .TGW(TGW), .DQ(2), .LW(LW)) u_vs (.clk(clk), .rst_n(rst_n), .cfg_vl(cfg_vl), .cfg_gap(cfg_gap),
    .t_valid(t_valid), .t_ready(t_ready), .t_op(t_op), .t_base(t_base), .t_words(t_words), .t_glg({3{4'(GLG)}}), .t_g0({3{8'(G0)}}), .t_crit(1'b0), .crit(),
    .rq_valid(v_rq_valid), .rq_addr(v_rq_addr), .rq_tag(v_rq_tag), .rq_grant(rq_grant[NL +: NL]), .rs_valid(rs_valid[NL +: NL]), .rs_tag(rs_tag[NL*TGW +: NL*TGW]), .rs_data(rs_data[NL*WB*8 +: NL*WB*8]),
    .w_valid(w_valid), .w_addr(w_addr), .w_data(w_data), .w_mask(w_mask), .w_grant(wr_ready[NWL +: NWL]), .d_valid(d_valid), .busy(busy), .chk(chk),
    .rd_slots(rd_slots), .rd_stall(rd_stall), .s_desc(s_desc), .s_step(s_step));
  l0_banked #(.NB(NB), .WB(WB), .DEPTH(DEPTH), .AWD(AWD), .RLAT(RLAT), .TP(TP), .MAP(0), .NRC(2), .NL(NL), .TGW(TGW), .MASKG(1), .RDW(0), .ARB(ARB), .ACC(ACC), .FIXED(FIXED),
              .NWC(2), .NWL(NWL), .WARB(WARB), .WFIX(WFIX), .RARB(RARB), .RBND(RBND)) u_l0 (.*);
  int top [NT], ts0 [NT], ts1 [NT], td [NT], tw [NT];
  logic [WB*8-1:0] sh [0:NB*DEPTH-1];
  logic [WB*8-1:0] rv [2][MAXW]; int rgot [2][MAXW], wgot [MAXW];
  logic [WB*8-1:0] pipe [2*NL][4]; bit pv [2*NL][4];
  int pushed = 0, cur_t = 0, errors = 0, cyc = 0, n_wr = 0, n_xw = 0, n_done = 0, n_rd = 0, n_xr = 0, n_ww = 0, n_desc = 0, n_step = 0, n_stall = 0, n_wwait = 0, n_rwait = 0, n_inplace = 0, n_busy = 0;
  int n_kind [6]; logic [31:0] xchk = 0;
  logic [31:0] rnd = 32'h0BAD_F00D;
  function automatic logic [31:0] nxt(input logic [31:0] x); nxt = {x[30:0], x[31] ^ x[21] ^ x[1] ^ x[0]}; endfunction
  function automatic int rn(input int m); rnd = nxt(nxt(nxt(nxt(nxt(rnd))))); return int'(rnd[30:8] % m); endfunction
  function automatic int phys(input int u); phys = (u >> GLG) * NB + G0 + (u & ((1 << GLG) - 1)); endfunction
  function automatic logic [WB*8-1:0] fillw(input int a, input bit fn);
    automatic logic [15:0] av = 16'(a) & 16'((1 << AWD) - 1);
    for (int b = 0; b < WB; b++) fillw[b*8 +: 8] = (av[7:0] ^ av[15:8]) + 8'(b) * 8'd29 + {8{fn}};
  endfunction
  function automatic logic [31:0] foldw(input logic [WB*8-1:0] w); foldw = 0; for (int m = 0; m < WB / 4; m++) foldw ^= w[m*32 +: 32]; endfunction
  int o_seed = 1, o_wrp = 6, o_rdp = 8, o_gap = 3, o_vl = 0, o_vgap = 0;
  bit done = 0; int drain = 0;
  always @(posedge clk) if (rst_n && !done) begin : main
    automatic logic [WB*8-1:0] merged [64]; automatic int wg [64], rg [64];
    automatic bit rd0 = top[cur_t % NT][0], rd1 = top[cur_t % NT][1], wrr = top[cur_t % NT][2], fn = top[cur_t % NT][3]; automatic int ns = int'(rd0) + int'(rd1);
    cyc++; n_busy += busy; n_desc += s_desc; n_step += s_step; n_stall += rd_stall;
    if (TP == 0 && (b_rd & b_wr) != 0) begin errors++; $display("ERROR: cycle %0d: a single-port bank read and wrote", cyc); end
    n_ww += (b_wwc != 0);
    for (int b = 0; b < NB; b++) begin wg[b] = -1; rg[b] = -1; end
    // reads granted in this cycle: the reference's word now; the client's reads are words of the operation in progress
    for (int l = 0; l < 2*NL; l++) begin
      if (rs_valid[l] != pv[l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: read lane %0d response valid", cyc, l); end
      else if (rs_valid[l] && rs_data[l*WB*8 +: WB*8] !== pipe[l][RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: read lane %0d data", cyc, l); end
      for (int st = RLAT - 1; st > 0; st--) begin pv[l][st] = pv[l][st-1]; pipe[l][st] = pipe[l][st-1]; end
      pv[l][0] = rq_grant[l];
      if (rq_grant[l]) begin
        automatic int a = int'(rq_addr[l*AWD +: AWD]), bk = a % NB;
        if (!rq_valid[l]) begin errors++; $display("ERROR: cycle %0d: read lane %0d granted without a request", cyc, l); end
        if (rg[bk] >= 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d took two reads", cyc, bk); end
        rg[bk] = l;
        pipe[l][0] = sh[a];
        if (l < NL) n_xr++;
        else begin
          automatic int hit = 0;
          n_rd++;
          if (cur_t >= pushed) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the client read without an operation", cyc); end
          else begin
            for (int i = 0; i < tw[cur_t]; i++) begin
              if (rd0 && phys(ts0[cur_t] + i) == a) begin rgot[0][i]++; rv[0][i] = sh[a]; hit++; if (i % int'(cfg_vl) != (l - NL)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: word %0d of a step on read lane %0d", cyc, i, l - NL); end end
              if (rd1 && phys(ts1[cur_t] + i) == a) begin rgot[1][i]++; rv[1][i] = sh[a]; hit++; end
            end
            if (hit != 1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the client read word %0d, which is %0d words of operation %0d", cyc, a, hit, cur_t); end
          end
        end
      end
      if (l >= NL && rq_valid[l] && !rq_grant[l]) n_rwait++;
    end
    for (int x = 0; x < 2*NWL; x++) begin
      if (wr_ready[x]) begin
        automatic int a = int'(wr_addr[x*AWD +: AWD]), bk = a % NB; automatic logic [WB*8-1:0] wm;
        if (!wr_valid[x]) begin errors++; $display("ERROR: cycle %0d: write lane %0d granted without a request", cyc, x); end
        if (wg[bk] >= 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d took two writes", cyc, bk); end
        wg[bk] = x;
        for (int m = 0; m < WB; m++) wm[m*8 +: 8] = {8{wr_mask[x*MKW + m]}};
        merged[bk] = (sh[a] & ~wm) | (wr_data[x*WB*8 +: WB*8] & wm);
        if (x < NWL) n_xw++;
        else begin                             // a word of the client: a destination word of the operation in progress, once, the function of what was read
          automatic int u = -1; automatic logic [WB*8-1:0] ex;
          n_wr++;
          if (cur_t >= pushed || !wrr) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the client wrote word %0d without an operation that writes", cyc, a); end
          else begin
            for (int i = 0; i < tw[cur_t]; i++) if (phys(td[cur_t] + i) == a) u = i;
            if (u < 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the client wrote word %0d, not a destination word of operation %0d", cyc, a, cur_t); end
            else begin
              wgot[u]++;
              if (wgot[u] != 1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d word %0d written %0d times", cyc, cur_t, u, wgot[u]); end
              if (u % int'(cfg_vl) != (x - NWL)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: word %0d of a step on write lane %0d", cyc, u, x - NWL); end
              if ((rd0 && rgot[0][u] != 1) || (rd1 && rgot[1][u] != 1)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d word %0d written before it was read", cyc, cur_t, u); end
              ex = (ns == 2) ? (rv[0][u] ^ rv[1][u]) : (ns == 1) ? (fn ? ~rv[rd1 ? 1 : 0][u] : rv[rd1 ? 1 : 0][u]) : fillw(td[cur_t] + u, fn);
              if (wr_data[x*WB*8 +: WB*8] !== ex || wr_mask[x*MKW +: MKW] !== '1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d word %0d data / mask", cyc, cur_t, u); end
            end
          end
        end
      end else if (x >= NWL && wr_valid[x]) n_wwait++;
    end
    for (int b = 0; b < NB; b++) if (wg[b] >= 0) sh[int'(wr_addr[wg[b]*AWD +: AWD])] = merged[b];
    if (d_valid) begin
      n_done++;
      if (cur_t >= pushed) begin errors++; $display("ERROR: cycle %0d: operation done without an operation", cyc); end
      else begin
        for (int i = 0; i < tw[cur_t]; i++) begin
          if ((rd0 && rgot[0][i] != 1) || (rd1 && rgot[1][i] != 1) || (!rd0 && rgot[0][i] != 0) || (!rd1 && rgot[1][i] != 0)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d done, word %0d read %0d / %0d times", cyc, cur_t, i, rgot[0][i], rgot[1][i]); end
          if (wgot[i] != int'(wrr)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d done, word %0d written %0d times", cyc, cur_t, i, wgot[i]); end
          if (wrr && sh[phys(td[cur_t] + i)] !== ((ns == 2) ? (rv[0][i] ^ rv[1][i]) : (ns == 1) ? (fn ? ~rv[rd1 ? 1 : 0][i] : rv[rd1 ? 1 : 0][i]) : fillw(td[cur_t] + i, fn))) begin
            errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d done, word %0d is not in the memory", cyc, cur_t, i); end
        end
        for (int i = 0; i < tw[cur_t]; i += int'(cfg_vl))          // the checksum, in step order: a beat per source stream
          for (int s = 0; s < 2; s++) if ((s == 0) ? rd0 : rd1) begin
            automatic logic [31:0] f = 0;
            for (int k = i; k < i + int'(cfg_vl) && k < tw[cur_t]; k++) f ^= foldw(rv[s][k]);
            xchk = {xchk[30:0], xchk[31]} ^ f;
          end
        if (chk !== xchk) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: operation %0d done, checksum %h, expected %h", cyc, cur_t, chk, xchk); end
        n_kind[(ns == 0) ? 5 : !wrr ? (2 + ns) : (ns == 2) ? 2 : int'(fn)]++;
      end
      cur_t++;
      for (int i = 0; i < MAXW; i++) begin rgot[0][i] = 0; rgot[1][i] = 0; wgot[i] = 0; end
    end
    // ---------------- stimulus
    t_valid <= 1'b0;
    if (pushed < NT && t_ready && !t_valid && rn(o_gap + 1) == 0) begin
      t_valid <= 1'b1; t_op <= 4'(top[pushed]); t_base <= {AWD'(td[pushed]), AWD'(ts1[pushed]), AWD'(ts0[pushed])}; t_words <= LW'(tw[pushed]); pushed++;
    end
    for (int l = 0; l < NWL; l++) if (!x_valid[l] || wr_ready[l]) begin        // the competitor writes only above the client's regions
      automatic int bk = rn(NB);
      if (WFIX != 0) bk = (bk / NWL) * NWL + (l % NB);
      x_valid[l] <= (rn(16) < o_wrp); x_addr[l*AWD +: AWD] <= AWD'((DEPTH/2 + rn(DEPTH/2)) * NB + (bk % NB));
      for (int m = 0; m < WB; m++) x_data[(l*WB + m)*8 +: 8] <= 8'(rn(256));
      x_mask[l*MKW +: MKW] <= MKW'(rn(1 << 12) | (rn(3) == 0 ? '1 : 0));
    end
    for (int l = 0; l < NL; l++) if (!c_valid[l] || rq_grant[l]) begin
      automatic int a = rn(NB * DEPTH);
      if (cur_t < pushed && rn(2) == 0) a = phys(td[cur_t] + rn(tw[cur_t]));
      if (FIXED != 0) a = (a / NB) * NB + ((a % NB) / NL) * NL + l;
      c_valid[l] <= (rn(16) < o_rdp); c_addr[l*AWD +: AWD] <= AWD'(a % (NB * DEPTH));
    end
    if (cur_t == NT && !busy) begin drain++; o_wrp = 0; o_rdp = 0; end
    if ((drain > 8 && x_valid == '0 && c_valid == '0) || cyc > 4000 * NT) begin done = 1; x_valid <= '0; c_valid <= '0; end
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
      automatic int m = 0, totr = 0, totw = 0;
      for (int b = 0; b < NB; b++) m += mis[b];
      for (int t = 0; t < NT; t++) begin totr += tw[t] * (int'(top[t][0]) + int'(top[t][1])); totw += tw[t] * int'(top[t][2]); end
      if (m != 0) begin errors++; $display("ERROR: %0d bank words differ from the reference", m); end
      if (n_done != NT || n_rd != totr || n_wr != totw || cur_t != NT) begin errors++; $display("ERROR: conservation: %0d operations of %0d done, %0d words read of %0d, %0d written of %0d", n_done, NT, n_rd, totr, n_wr, totw); end
      $display("CNT cycles %0d", cyc); $display("CNT operations %0d", n_done); $display("CNT words_read %0d", n_rd); $display("CNT words_written %0d", n_wr); $display("CNT competitor_words_written %0d", n_xw);
      $display("CNT competitor_words_read %0d", n_xr); $display("CNT write_write_conflict_cycles %0d", n_ww); $display("CNT descriptors %0d", n_desc); $display("CNT steps %0d", n_step); $display("CNT reader_stall_cycles %0d", n_stall);
      $display("CNT read_lane_wait_cycles %0d", n_rwait); $display("CNT write_lane_wait_cycles %0d", n_wwait); $display("CNT busy_cycles %0d", n_busy); $display("CNT in_place_operations %0d", n_inplace);
      $display("CNT moves %0d", n_kind[0]); $display("CNT unary %0d", n_kind[1]); $display("CNT binary %0d", n_kind[2]); $display("CNT reductions_1 %0d", n_kind[3]); $display("CNT reductions_2 %0d", n_kind[4]); $display("CNT fills %0d", n_kind[5]);
      $display("tb_vs: NB=%0d WB=%0d TP=%0d ARB=%0d ACC=%0d WARB=%0d RARB=%0d NL=%0d NWL=%0d FIXED=%0d WFIX=%0d GLG=%0d G0=%0d vl=%0d gap=%0d: %0d errors", NB, WB, TP, ARB, ACC, WARB, RARB, NL, NWL, FIXED, WFIX, GLG, G0, cfg_vl, cfg_gap, errors);
      $display("RESULT: %s", (errors == 0) ? "PASS" : "FAIL");
      $finish;
    end
  end
  initial begin
    automatic int cur = 0, lim = (DEPTH / 2) << GLG;
    automatic int al = ALIGN;
    void'($value$plusargs("seed=%d", o_seed)); void'($value$plusargs("wrp=%d", o_wrp)); void'($value$plusargs("rdp=%d", o_rdp)); void'($value$plusargs("gap=%d", o_gap));
    void'($value$plusargs("vl=%d", o_vl)); void'($value$plusargs("vgap=%d", o_vgap));
    if (o_vl == 0 || o_vl > NL || o_vl > NWL) o_vl = (NL < NWL) ? NL : NWL;
    if (FIXED != 0 || WFIX != 0) o_vl = (NL < NWL) ? NL : NWL;          // fixed wiring: a step is one word per lane
    cfg_vl = VW'(o_vl); cfg_gap = 8'(o_vgap);
    rnd = 32'h0BAD_F00D ^ (o_seed * 32'h9E37_79B9);
    for (int i = 0; i < NB * DEPTH; i++) begin rnd = nxt(nxt(nxt(rnd))); for (int m = 0; m < WB; m++) sh[i][m*8 +: 8] = 8'(rnd >> (m % 4) * 7) ^ 8'(i + m); end
    for (int t = 0; t < NT; t++) begin                     // three disjoint regions per operation; one in three operations that read and write works in place; sources may be results of earlier operations
      automatic int k = rn(8), w = 1 + rn(MAXW), a, b, c;
      automatic int span = ((w + al - 1) / al) * al;
      top[t] = (k == 0) ? 4'b0101 : (k == 1) ? 4'b1101 : (k == 2 || k == 3) ? 4'b0111 : (k == 4) ? 4'b0001 : (k == 5) ? 4'b0011 : (k == 6) ? (4'b0100 | (4'(rn(2)) << 3)) : 4'b1110;
      if (cur + 3 * span + 3 * al > lim) cur = 0;        // wrap: later operations work on what earlier ones produced
      a = cur; b = cur + span; c = cur + 2 * span; cur += 3 * span + al * rn(2);
      tw[t] = w; ts0[t] = a; ts1[t] = b; td[t] = c;
      if (top[t][2] && (top[t][0] || top[t][1]) && rn(3) == 0) begin td[t] = top[t][0] ? a : b; n_inplace++; end
    end
    for (int l = 0; l < 2*NL; l++) for (int s = 0; s < 4; s++) pv[l][s] = 0;
    for (int i = 0; i < MAXW; i++) begin rgot[0][i] = 0; rgot[1][i] = 0; wgot[i] = 0; end
    img = 1;
    repeat (4) @(posedge clk);
    rst_n <= 1'b1;
  end
endmodule
