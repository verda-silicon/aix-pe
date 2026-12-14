// tb_l1: stand-alone protocol harness of the L1 memory subsystem in SystemVerilog (PE-1.4 closure, docs/38 section 10; plan section 12).
// The same top (sim/top/l1_unit_top.sv), the same stimulus files and the same driver rules as the C++ unit bench sim/cpp/l1_sim.cpp (the rules
// are described there), written a second time in another language. It writes the bench's EVENT LOG and the hash of the final memory image:
//   a <cycle> <port> <R|W> <op>     a request accepted          r <cycle> <port> <op> <code>     a request refused (port contract version 2)
//   d <cycle> <port> <op>           the last word of a read taken        k <cycle> <port> <op>     a write acknowledged
//   f <cycle> <port>                a flush of the port begins           L <hash>                  the final image (FNV-1a over all bytes)
// tools/l1_sv.py runs both benches on one stimulus and requires the two logs to be identical line for line. The C++ bench has, beside the log,
// a scoreboard with its own model of the memory; this harness has none: it is a second DRIVER and OBSERVER of the one RTL, not a second
// implementation of the hardware, and the comparison shows that the RTL's behaviour does not depend on which bench drives it.
// Supported stimulus: every line of the unit bench except X (resets of the L1) and the random part of the link patterns (thr = 0; widths and
// on / per periods are supported), and eager = 0. Build with the parameters of the hardware point (-G).
module tb_l1;
  timeunit 1ns; timeprecision 1ps;
  parameter NB = 4, DEPTH = 64, WB = 8, MASKG = 1, TP = 1, RLAT = 1, NP = 1, NI = 4, NO = 4, NLR = 4, NLW = 4, RQ = 4, WQ = 4, RB = 16, WF = 16, POL = 1, BND = 16, CV = 1, ORG = 0;
  localparam AW = (NB * DEPTH > 1) ? $clog2(NB * DEPTH) : 1, TGW = (RB > 1) ? $clog2(RB) : 1, IW = $clog2(NI + 1), OW = $clog2(NO + 1), LBW = $clog2(WB + 1), MKW = WB / MASKG, FPW = (WF > 1) ? $clog2(WF) : 1;
  localparam CAP = NB * DEPTH, NOPS = 8192, NFL = 256;
  logic clk = 0, rst_n = 0; bit clk_en = 1; always #1 if (clk_en) clk = ~clk;
  logic [NP*IW-1:0] cfg_iw = '0; logic [NP*OW-1:0] cfg_ew = '0; logic [NP*8-1:0] cfg_rmax = '1, cfg_wmax = '1; logic [NP*4-1:0] cfg_pri = '0;
  logic [NP-1:0] rq_valid = '0, wq_valid = '0, fl_req = '0; wire [NP-1:0] rq_ready, wq_ready, k_valid, st_illegal, fl_done, rq_err, wq_err, o_open;
  logic [NP*32-1:0] rq_addr = '0, wq_addr = '0; logic [NP*16-1:0] rq_words = '0, wq_words = '0; logic [NP*LBW-1:0] rq_last = '0, wq_last = '0; logic [NP*8-1:0] wq_id = '0; logic [NP*2-1:0] wq_epoch = '0;
  wire [NP*IW-1:0] ig_count; wire [NP*NI*WB*8-1:0] ig_data; logic [NP*IW-1:0] r_lim = '0; wire [NP*IW-1:0] ig_take;
  logic [NP*OW-1:0] eg_count = '0; logic [NP*NO*WB*8-1:0] eg_data = '0; wire [NP*OW-1:0] eg_take;
  wire [NP*8-1:0] k_id; wire [NP*2-1:0] k_epoch, p_epoch; wire [NP*3-1:0] rq_code, wq_code;
  logic [NP*(AW+1)-1:0] cfg_wlo = '0, cfg_whi = '0;
  logic bd_we = 0; logic [31:0] bd_addr = 0; logic [WB*8-1:0] bd_wdata = 0; wire [WB*8-1:0] bd_rdata;
  genvar gp;
  generate for (gp = 0; gp < NP; gp = gp + 1) begin : g_tk      // the consumer of a read stream takes what is offered, up to its limit of this cycle
    assign ig_take[gp*IW +: IW] = (ig_count[gp*IW +: IW] < r_lim[gp*IW +: IW]) ? ig_count[gp*IW +: IW] : r_lim[gp*IW +: IW];
  end endgenerate
  l1_unit_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(MASKG), .TP(TP), .RLAT(RLAT), .NP(NP), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(POL), .BND(BND), .CV(CV), .ORG(ORG)) dut (
    .clk(clk), .rst_n(rst_n), .cfg_iw(cfg_iw), .cfg_ew(cfg_ew), .cfg_rmax(cfg_rmax), .cfg_wmax(cfg_wmax), .cfg_pri(cfg_pri),
    .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last(rq_last), .ig_count(ig_count), .ig_data(ig_data), .ig_take(ig_take),
    .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_addr(wq_addr), .wq_words(wq_words), .wq_last(wq_last), .wq_id(wq_id), .wq_epoch(wq_epoch), .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take),
    .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .st_illegal(st_illegal), .o_rout(), .o_wout(), .o_rocc(), .o_rinfl(), .o_wfifo(), .o_rwwin(), .o_rwarb(), .o_rwlink(), .o_wwarb(), .es_fifo(), .es_nohdr(),
    .ob_rvalid(), .ob_rgrant(), .ob_wvalid(), .ob_wgrant(), .b_rd(), .b_wr(), .b_req(), .b_gnt(), .lm_viol(), .ct_viol(), .bd_we(bd_we), .bd_addr(bd_addr), .bd_wdata(bd_wdata), .bd_rdata(bd_rdata),
    .fl_req(fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .rq_err(rq_err), .rq_code(rq_code), .wq_err(wq_err), .wq_code(wq_code), .o_open(o_open));
  // ---------------------------------------------------------------- stimulus
  int nops = 0, o_idx [NOPS], o_port [NOPS], o_kind [NOPS], o_words [NOPS], o_last [NOPS], o_id [NOPS], o_ep [NOPS], o_nb [NOPS], o_gap [NOPS], o_ndep [NOPS], o_dep [NOPS][16], o_got [NOPS];
  longint o_addr [NOPS]; bit o_done [NOPS];
  int chan [8][$];                                    // per port and kind (2 * port + kind): the ops in file order
  int nxt [8], lastacc [8];
  int rdq [4][$], wkq [4][$], wtq [4][$], canc [4][$]; logic [WB*8-1:0] wpend [4][$]; int held [4], wfeed [4], off [4];
  int c_iw [4], c_ew [4], c_rmax [4], c_wmax [4], c_pr [4], c_pw [4], l_rw [4], l_ron [4], l_rper [4], l_ww [4], l_won [4], l_wper [4];
  longint wlo [4], whi [4], wraw [4];
  int nfl = 0, f_port [NFL], f_cfg [NFL]; longint f_at [NFL], f_hold [NFL], f_lo [NFL], f_hi [NFL];
  int fst [4]; longint fat [4], fhold [4];
  int byidx [int];
  int pr_ [4], pw_ [4];                               // the op offered on each channel in this cycle (-1: none)
  int ndone = 0, fi = 0, lg; longint cyc = 0, maxc = 200000; bit running = 0, armed = 0, fin = 0;      // armed: the inputs of a cycle have been set (the first rising edge after `running` has none)
  string stimfile, outfile;
  function automatic logic [7:0] ibyte(longint a, int b); return 8'(((a * 131 + b * 17 + 7) ^ (a >> 3)) & 255); endfunction
  function automatic logic [7:0] wbyte(longint op, longint w, int b); return 8'((((op + 1) * 151 + w * 31 + b * 13 + 5) ^ ((w >> 2) + (op >> 1))) & 255); endfunction
  task automatic load;
    int fd, code, p, n, tmp; string cmd; string k; longint a, b, cc, hh; int line;
    fd = $fopen(stimfile, "r");
    if (fd == 0) begin $display("cannot open %s", stimfile); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "Z") code = $fscanf(fd, "%d", maxc);
      else if (cmd == "C") begin code = $fscanf(fd, "%d", p); code = $fscanf(fd, "%d", c_iw[p]); code = $fscanf(fd, "%d", c_ew[p]); code = $fscanf(fd, "%d", c_rmax[p]); code = $fscanf(fd, "%d", c_wmax[p]); code = $fscanf(fd, "%d", c_pr[p]); code = $fscanf(fd, "%d", c_pw[p]); end
      else if (cmd == "B") begin code = $fscanf(fd, "%d", p); code = $fscanf(fd, "%d", l_rw[p]); code = $fscanf(fd, "%d", l_ron[p]); code = $fscanf(fd, "%d", l_rper[p]); code = $fscanf(fd, "%d", tmp); code = $fscanf(fd, "%d", tmp);
        code = $fscanf(fd, "%d", l_ww[p]); code = $fscanf(fd, "%d", l_won[p]); code = $fscanf(fd, "%d", l_wper[p]); code = $fscanf(fd, "%d", tmp); code = $fscanf(fd, "%d", tmp); code = $fscanf(fd, "%d", tmp); end
      else if (cmd == "W") begin code = $fscanf(fd, "%d", p); code = $fscanf(fd, "%d", a); code = $fscanf(fd, "%d", b); wlo[p] = a; wraw[p] = b; whi[p] = (b > CAP) ? CAP : b; end
      else if (cmd == "F" || cmd == "G") begin      // F: port, cycle, hold and optionally a new window (the rest of the line); G: port, cycle, window inputs
        f_cfg[nfl] = (cmd == "G"); f_lo[nfl] = -1; f_hi[nfl] = -1; f_hold[nfl] = 0;
        code = $fscanf(fd, "%d", f_port[nfl]); code = $fscanf(fd, "%d", f_at[nfl]);
        if (cmd == "G") begin code = $fscanf(fd, "%d", f_lo[nfl]); code = $fscanf(fd, "%d", f_hi[nfl]); end
        else begin string rest; code = $fscanf(fd, "%d", f_hold[nfl]); code = $fgets(rest, fd); code = $sscanf(rest, "%d %d", a, b); if (code == 2) begin f_lo[nfl] = a; f_hi[nfl] = b; end end
        nfl++;
      end
      else if (cmd == "O") begin
        n = nops; code = $fscanf(fd, "%d", o_idx[n]); code = $fscanf(fd, "%d", o_port[n]); code = $fscanf(fd, "%s", k); code = $fscanf(fd, "%d", o_addr[n]);
        code = $fscanf(fd, "%d", o_words[n]); code = $fscanf(fd, "%d", o_last[n]); code = $fscanf(fd, "%d", o_id[n]); code = $fscanf(fd, "%d", o_ep[n]); code = $fscanf(fd, "%d", o_nb[n]); code = $fscanf(fd, "%d", o_gap[n]);
        code = $fscanf(fd, "%d", tmp); code = $fscanf(fd, "%d", o_ndep[n]);
        o_kind[n] = (k == "W"); for (int i = 0; i < o_ndep[n]; i++) code = $fscanf(fd, "%d", o_dep[n][i]);
        o_got[n] = 0; o_done[n] = 0; byidx[o_idx[n]] = n; chan[o_port[n] * 2 + o_kind[n]].push_back(n); nops++;
      end
    end
    $fclose(fd);
    // the flushes in the order of their cycles (the C++ bench sorts them so; a stable insertion sort)
    for (int i = 1; i < nfl; i++) for (int j = i; j > 0 && f_at[j] < f_at[j-1]; j--) begin
      automatic int tp_ = f_port[j], tc_ = f_cfg[j]; automatic longint ta = f_at[j], th = f_hold[j], tl = f_lo[j], tu = f_hi[j];
      f_port[j] = f_port[j-1]; f_cfg[j] = f_cfg[j-1]; f_at[j] = f_at[j-1]; f_hold[j] = f_hold[j-1]; f_lo[j] = f_lo[j-1]; f_hi[j] = f_hi[j-1];
      f_port[j-1] = tp_; f_cfg[j-1] = tc_; f_at[j-1] = ta; f_hold[j-1] = th; f_lo[j-1] = tl; f_hi[j-1] = tu;
    end
  endtask
  function automatic bit complete(int oi); return o_done[oi]; endfunction
  task automatic fill(int p, int oi);
    logic [WB*8-1:0] w;
    for (int x = 0; x < o_words[oi]; x++) begin for (int b = 0; b < WB; b++) w[b*8 +: 8] = wbyte(o_idx[oi], x, b); wpend[p].push_back(w); end
  endtask
  // ---- the inputs of the cycle that begins (at the falling edge: stable around the rising edge at which the L1 samples them)
  always @(negedge clk) if (running && !fin) begin
    automatic bit el, av; automatic int oi, ch, n;
    while (CV == 2 && fi < nfl && f_at[fi] <= cyc) begin
      automatic int p = f_port[fi];
      if (f_cfg[fi]) begin cfg_wlo[p*(AW+1) +: AW+1] = (AW+1)'(f_lo[fi]); cfg_whi[p*(AW+1) +: AW+1] = (AW+1)'(f_hi[fi]); end
      else if (fst[p] == 0) begin
        if (f_lo[fi] >= 0) begin wlo[p] = f_lo[fi]; wraw[p] = f_hi[fi]; whi[p] = (wraw[p] > CAP) ? CAP : wraw[p]; end
        cfg_wlo[p*(AW+1) +: AW+1] = (AW+1)'(wlo[p]); cfg_whi[p*(AW+1) +: AW+1] = (AW+1)'(wraw[p]);
        fst[p] = 1; fat[p] = cyc; fhold[p] = f_hold[fi];
        foreach (rdq[p][i]) begin o_done[rdq[p][i]] = 1; ndone++; end
        canc[p] = wkq[p];                            // a cancelled write counts as complete only when the flush is done
        rdq[p].delete(); wkq[p].delete(); wtq[p].delete(); wpend[p].delete(); held[p] = 0; wfeed[p] = nxt[p*2+1];
        $fdisplay(lg, "f %0d %0d", cyc, p);
      end
      fi++;
    end
    for (int p = 0; p < NP; p++) begin
      pr_[p] = -1; pw_[p] = -1;
      if (fst[p] != 0) begin rq_valid[p] = 0; wq_valid[p] = 0; r_lim[p*IW +: IW] = '0; eg_count[p*OW +: OW] = '0; fl_req[p] = (fst[p] != 3); off[p] = 0; continue; end
      for (int k = 0; k < 2; k++) begin
        ch = p * 2 + k; oi = (nxt[ch] < chan[ch].size()) ? chan[ch][nxt[ch]] : -1; el = 0;
        if (oi >= 0) begin el = (cyc >= o_nb[oi]) && (cyc - lastacc[ch] >= o_gap[oi] + 1 || lastacc[ch] < 0); for (int d = 0; d < o_ndep[oi]; d++) if (!complete(byidx[o_dep[oi][d]])) el = 0; end
        if (k == 0) begin rq_valid[p] = el; if (el) begin rq_addr[p*32 +: 32] = 32'(o_addr[oi]); rq_words[p*16 +: 16] = 16'(o_words[oi]); rq_last[p*LBW +: LBW] = LBW'(o_last[oi]); pr_[p] = oi; end end
        else begin wq_valid[p] = el; if (el) begin wq_addr[p*32 +: 32] = 32'(o_addr[oi]); wq_words[p*16 +: 16] = 16'(o_words[oi]); wq_last[p*LBW +: LBW] = LBW'(o_last[oi]); wq_id[p*8 +: 8] = 8'(o_id[oi]);
            wq_epoch[p*2 +: 2] = (CV == 2) ? 2'(p_epoch[p*2 +: 2] + 2'(o_ep[oi])) : 2'(o_ep[oi]); pw_[p] = oi; end end
      end
      // the write stream: what the producer offers (never less than what it offered and was not taken)
      av = (l_wper[p] == 0) || (cyc % l_wper[p]) < l_won[p];
      n = av ? l_ww[p] : 0; if (n > NO) n = NO; if (n > wpend[p].size()) n = wpend[p].size(); if (n < held[p]) n = held[p];
      off[p] = n; eg_count[p*OW +: OW] = OW'(n);
      for (int i = 0; i < NO; i++) eg_data[(p*NO + i)*WB*8 +: WB*8] = (i < n) ? wpend[p][i] : '0;
      // the read stream: the consumer's limit of this cycle
      av = (l_rper[p] == 0) || (cyc % l_rper[p]) < l_ron[p];
      r_lim[p*IW +: IW] = IW'(av ? ((l_rw[p] > NI) ? NI : l_rw[p]) : 0);
    end
    armed = 1;
  end
  // ---- what happened in the cycle that ends (at the rising edge, from the values before it)
  always @(posedge clk) if (running && armed && !fin) begin
    automatic int n, oi, tk; automatic bit idle;
    // the words of the read streams that were taken (all ports first, as the C++ bench does)
    for (int p = 0; p < NP; p++) if (fst[p] == 0) begin
      n = int'(ig_take[p*IW +: IW]);
      for (int i = 0; i < n; i++) begin oi = rdq[p][0]; o_got[oi]++; if (o_got[oi] == o_words[oi]) begin o_done[oi] = 1; ndone++; $fdisplay(lg, "d %0d %0d %0d", cyc, p, o_idx[oi]); void'(rdq[p].pop_front()); end end
    end
    for (int p = 0; p < NP; p++) begin
      if (fst[p] != 0) begin
        if (fst[p] == 1) begin if (fl_done[p] || cyc - fat[p] > RLAT + 1) begin foreach (canc[p][i]) begin o_done[canc[p][i]] = 1; ndone++; end canc[p].delete(); fst[p] = 2; fat[p] = cyc; end end
        else if (fst[p] == 2) begin if (cyc - fat[p] >= fhold[p]) fst[p] = 3; end
        else if (!fl_done[p]) begin fst[p] = 0; lastacc[p*2] = -1000000; lastacc[p*2+1] = -1000000; end
        continue;
      end
      // refusals (port contract version 2), then acceptances
      if (CV == 2 && pr_[p] >= 0 && rq_ready[p] && rq_err[p]) begin oi = pr_[p]; o_done[oi] = 1; ndone++; lastacc[p*2] = int'(cyc); nxt[p*2]++; $fdisplay(lg, "r %0d %0d %0d %0d", cyc, p, o_idx[oi], rq_code[p*3 +: 3]); pr_[p] = -1; end
      if (CV == 2 && pw_[p] >= 0 && wq_ready[p] && wq_err[p]) begin oi = pw_[p]; o_done[oi] = 1; ndone++; lastacc[p*2+1] = int'(cyc); nxt[p*2+1]++; if (wfeed[p] < nxt[p*2+1]) wfeed[p] = nxt[p*2+1];
        $fdisplay(lg, "r %0d %0d %0d %0d", cyc, p, o_idx[oi], wq_code[p*3 +: 3]); pw_[p] = -1; end
      if (pr_[p] >= 0 && rq_ready[p]) begin oi = pr_[p]; lastacc[p*2] = int'(cyc); nxt[p*2]++; $fdisplay(lg, "a %0d %0d R %0d", cyc, p, o_idx[oi]);
        if (o_words[oi] == 0) begin o_done[oi] = 1; ndone++; end else rdq[p].push_back(oi); end
      if (pw_[p] >= 0 && wq_ready[p]) begin oi = pw_[p]; lastacc[p*2+1] = int'(cyc); nxt[p*2+1]++; $fdisplay(lg, "a %0d %0d W %0d", cyc, p, o_idx[oi]);
        wkq[p].push_back(oi); if (o_words[oi] != 0) wtq[p].push_back(oi);
        if (wfeed[p] < nxt[p*2+1]) begin fill(p, oi); wfeed[p]++; end end
      tk = int'(eg_take[p*OW +: OW]); if (tk > off[p]) tk = off[p];
      for (int i = 0; i < tk; i++) begin void'(wpend[p].pop_front()); if (wtq[p].size() != 0) begin oi = wtq[p][0]; o_got[oi]++; if (o_got[oi] == o_words[oi]) void'(wtq[p].pop_front()); end end
      held[p] = off[p] - tk;
      if (k_valid[p] && wkq[p].size() != 0) begin oi = wkq[p].pop_front(); o_done[oi] = 1; ndone++; $fdisplay(lg, "k %0d %0d %0d", cyc, p, o_idx[oi]); end
    end
    cyc++;
    idle = (ndone == nops);
    for (int p = 0; p < NP; p++) if (held[p] != 0 || wpend[p].size() != 0 || fst[p] != 0) idle = 0;
    if ((idle && fi >= nfl) || cyc >= maxc) fin = 1;
  end
  initial begin
    automatic longint unsigned h = 64'd1469598103934665603; automatic logic [WB*8-1:0] w; automatic int g;
    if (!$value$plusargs("stim=%s", stimfile) || !$value$plusargs("out=%s", outfile)) begin $display("+stim and +out are required"); $finish; end
    for (int p = 0; p < 4; p++) begin c_iw[p] = NI; c_ew[p] = NO; c_rmax[p] = 255; c_wmax[p] = 255; c_pr[p] = 0; c_pw[p] = 0; l_rw[p] = 4; l_ron[p] = 0; l_rper[p] = 0; l_ww[p] = 4; l_won[p] = 0; l_wper[p] = 0;
      wlo[p] = 0; whi[p] = CAP; wraw[p] = CAP; fst[p] = 0; held[p] = 0; wfeed[p] = 0; off[p] = 0; end
    for (int i = 0; i < 8; i++) begin nxt[i] = 0; lastacc[i] = -1000000; end
    load();
    if ($test$plusargs("dbg")) begin $display("nops %0d chan sizes %0d %0d first R %0d first W %0d kind0 %0d kind1 %0d", nops, chan[0].size(), chan[1].size(), chan[0].size() ? chan[0][0] : -1, chan[1].size() ? chan[1][0] : -1, o_kind[0], o_kind[1]); for (int i = 0; i < 6; i++) $display("op %0d idx %0d port %0d kind %0d addr %0d words %0d ndep %0d", i, o_idx[i], o_port[i], o_kind[i], o_addr[i], o_words[i], o_ndep[i]); end
    for (int p = 0; p < NP; p++) begin cfg_iw[p*IW +: IW] = IW'(c_iw[p]); cfg_ew[p*OW +: OW] = OW'(c_ew[p]); cfg_rmax[p*8 +: 8] = 8'(c_rmax[p]); cfg_wmax[p*8 +: 8] = 8'(c_wmax[p]);
      cfg_pri[p*2 +: 2] = 2'(c_pr[p]); cfg_pri[(NP + p)*2 +: 2] = 2'(c_pw[p]); cfg_wlo[p*(AW+1) +: AW+1] = (AW+1)'(wlo[p]); cfg_whi[p*(AW+1) +: AW+1] = (AW+1)'(wraw[p]); end
    lg = $fopen(outfile, "w");
    // the memory before the run, through the backdoor, while the reset is held
    @(negedge clk);
    for (longint a = 0; a < CAP; a++) begin for (int b = 0; b < WB; b++) w[b*8 +: 8] = ibyte(a, b); bd_we = 1; bd_addr = 32'(a); bd_wdata = w; @(negedge clk); end
    bd_we = 0; @(negedge clk); rst_n = 1;
    if (CV == 2) begin      // the handshake that opens every port
      fl_req = '1; repeat (3) @(negedge clk); fl_req = '0; g = 0; while (o_open != '1 && g < 20) begin @(negedge clk); g++; end
    end
    @(posedge clk); running = 1;                       // the first falling edge after this sets the inputs of cycle 0
    wait (fin);
    @(negedge clk); running = 0; rq_valid = '0; wq_valid = '0; eg_count = '0; r_lim = '0;
    repeat (4) @(negedge clk);
    clk_en = 0;
    for (longint a = 0; a < CAP; a++) begin bd_addr = 32'(a); #0.001; for (int b = 0; b < WB; b++) h = (h ^ 64'(bd_rdata[b*8 +: 8])) * 64'd1099511628211; end
    $fdisplay(lg, "L %016h", h);
    $fclose(lg);
    $display("tb_l1: %0d cycles, log %s", cyc, outfile);
    $finish;
  end
endmodule
