// Banked L0 (phase 5.2.3, docs/53): NB banks of DEPTH words of WB bytes, word addresses, per-bank arbitration.
// No bank has more ports than its type: a single-port bank takes one access per cycle, a 1R1W bank one read and one
// write. There is no memory-wide multiport behaviour: every word request names one bank and waits for that bank.
//
//   Address map (word address w): MAP = 0 interleaved: bank = w mod NB, index = w / NB (consecutive words lie in
//   consecutive banks); MAP = 1 blocked: bank = w / DEPTH, index = w mod DEPTH (a bank is one contiguous region).
//   Read clients: NRC clients with NL lanes each. A lane presents at most one word request per cycle (valid, address,
//   tag) and sees `rq_grant` in the same cycle; the word comes back on the same lane RLAT cycles after the grant with
//   its tag (`rs_*`). All banks have the same latency, so a lane's responses return in the order of its grants.
//   FIXED = 1: a lane is wired only to the banks with bank mod NL = lane (what a beat-aligned layout needs); a request
//   for another bank is never granted. FIXED = 0: every lane reaches every bank (a response multiplexer NB : 1 per lane).
//   Write clients (phase 5.2.4a, docs/54): NWC clients with NWL write lanes each. A write lane presents at most one word
//   per cycle (address, data, byte mask) and sees `wr_ready` (its grant) in the same cycle. The physical write width of
//   a client is NWL x WB bytes per cycle; a bank takes at most ONE write per cycle whatever its port type, so at most
//   min(NB, lanes that ask for different banks) words are written per cycle, and two lanes that name the same bank are
//   served in successive cycles (write / write contention exists with 1R1W banks as well).
//   WFIX = 1: a write lane is wired only to the banks with bank mod NWL = lane (a write multiplexer NWC : 1 per bank
//   instead of NWC x NWL : 1); a request for another bank is never granted.
//   Arbitration per bank: among the read lanes that ask for it, RARB = 0 a client pointer that alternates when several
//   clients ask (the order of the clients is reversed), 1 the lowest client first, 2 the highest client first (phase
//   5.2.4d, docs/57), 3 bounded priority (phase 5.2.4e, docs/58): the lowest client first, but when a higher client
//   has asked the bank and gone without for RBND cycles the order is reversed until it is served; then the lowest lane. Among the write lanes: WARB = 0 the lowest client first, 1 round robin over the clients
//   (the pointer moves past the client that was granted), 2 the highest client first, 3 FIFO-aware (phase 5.2.4e): the
//   lowest client first while `wr_urg` is high (the result path is filling), round robin otherwise, 4 priority levels
//   (phase 5.2.4e.1, docs/59): the client with the lowest level `wr_pri` first, and with WBND > 0 a client that has
//   asked the bank for WBND cycles before every level (rtl/l0/l0_warb.v, one per bank); within a client the lowest lane.
//   Single-port banks, read against write: ARB = 0 read first, 1 write first, 2 alternate.
//   ACC: a bank accepts one access every ACC cycles (ACC = 1: every cycle); sustainable throughput, not latency.
module l0_banked #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter AWD = 8, parameter RLAT = 1,
                   parameter TP = 1, parameter MAP = 0, parameter NRC = 1, parameter NL = 4, parameter TGW = 3,
                   parameter MASKG = 1, parameter RDW = 0, parameter ARB = 0, parameter ACC = 1, parameter FIXED = 0,
                   parameter NWC = 1, parameter NWL = 1, parameter WARB = 0, parameter WFIX = 0, parameter RARB = 0, parameter RBND = 8, parameter WBND = 0,
                   parameter BW_ = (NB > 1) ? $clog2(NB) : 1, parameter DW_ = (DEPTH > 1) ? $clog2(DEPTH) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [NRC*NL-1:0] rq_valid, input wire [NRC*NL*AWD-1:0] rq_addr, input wire [NRC*NL*TGW-1:0] rq_tag,
  output reg  [NRC*NL-1:0] rq_grant,
  output wire [NRC*NL-1:0] rs_valid, output wire [NRC*NL*TGW-1:0] rs_tag, output wire [NRC*NL*WB*8-1:0] rs_data,
  input  wire [NWC*NWL-1:0] wr_valid, input wire [NWC*NWL*AWD-1:0] wr_addr, input wire [NWC*NWL*WB*8-1:0] wr_data,
  input  wire [NWC*NWL*(WB/MASKG)-1:0] wr_mask, output reg [NWC*NWL-1:0] wr_ready,
  input  wire wr_urg,                       // WARB = 3: the first write client is urgent
  input  wire [NWC*2-1:0] wr_pri,           // WARB = 4: the priority level of every write client (0 first)
  output wire [NB*8-1:0] w_age,             // WARB = 4: per bank, the greatest age of a waiting write client
  // per bank, this cycle: a read was granted, a write was granted, a request for the bank was not granted,
  // a write lane lost the bank to another write lane
  output reg  [NB-1:0] b_rd, output reg [NB-1:0] b_wr, output reg [NB-1:0] b_conf, output reg [NB-1:0] b_wwc
);
  localparam MKW = WB / MASKG;
  function [BW_-1:0] bank_of; input [AWD-1:0] w; begin bank_of = (MAP == 0) ? (w % NB) : (w / DEPTH); end endfunction
  function [DW_-1:0] idx_of;  input [AWD-1:0] w; begin idx_of  = (MAP == 0) ? (w / NB) : (w % DEPTH); end endfunction
  reg [NB-1:0] rrc, rrw;                    // per bank: client served first next time; write goes first next time (ARB = 2)
  reg [7:0] acc [0:NB-1];                   // cycles until the bank accepts again
  reg [DW_-1:0] b_ridx [0:NB-1];
  reg [NB-1:0] b_wsel;
  reg [7:0] wrr [0:NB-1], wrr_n [0:NB-1];   // per bank: write client served first next time (WARB = 1)
  reg [31:0] b_wx [0:NB-1];                 // per bank: the write lane granted
  integer b, c, l, cc, x; reg hit, wwant, rwant, other, wother; reg [31:0] gx, wx;
  reg [NB-1:0] rrc_n, rrw_n;
  reg [NB*NWC-1:0] creq;                    // WARB = 4: per bank, the clients that ask for it
  wire [NB*NWC-1:0] csel;                   // and the client its arbiter selects
  integer qb, qc, ql;
  always @* begin
    creq = {(NB*NWC){1'b0}};
    for (qb = 0; qb < NB; qb = qb + 1) for (qc = 0; qc < NWC; qc = qc + 1) for (ql = 0; ql < NWL; ql = ql + 1)
      if (wr_valid[qc*NWL + ql] && bank_of(wr_addr[(qc*NWL + ql)*AWD +: AWD]) == qb && (WFIX == 0 || (qb % NWL) == ql)) creq[qb*NWC + qc] = 1'b1;
  end
  reg [7:0] rwt [0:NB-1], rwt_n [0:NB-1];   // RARB = 3: cycles a higher read client has asked this bank and gone without
  reg hiw;
  always @* begin
    rq_grant = {(NRC*NL){1'b0}}; wr_ready = {(NWC*NWL){1'b0}}; b_rd = {NB{1'b0}}; b_wr = {NB{1'b0}}; b_conf = {NB{1'b0}}; b_wsel = {NB{1'b0}}; b_wwc = {NB{1'b0}};
    rrc_n = rrc; rrw_n = rrw;
    for (b = 0; b < NB; b = b + 1) begin
      b_ridx[b] = {DW_{1'b0}};
      hit = 1'b0; gx = 0; other = 1'b0; rwant = 1'b0;
      for (cc = 0; cc < NRC; cc = cc + 1) begin
        c = (NRC > 1 && (RARB == 2 || (RARB == 0 && rrc[b]) || (RARB == 3 && rwt[b] >= RBND))) ? (NRC - 1 - cc) : cc;
        for (l = 0; l < NL; l = l + 1) begin
          x = c * NL + l;
          if (rq_valid[x] && bank_of(rq_addr[x*AWD +: AWD]) == b && (FIXED == 0 || (b % NL) == l)) begin
            rwant = 1'b1;
            if (!hit) begin hit = 1'b1; gx = x; end
            else if ((x / NL) != (gx / NL)) other = 1'b1;
          end
        end
      end
      // the write lane that would get this bank
      wwant = 1'b0; wx = 0; wother = 1'b0; b_wx[b] = 0; wrr_n[b] = wrr[b];
      for (cc = 0; cc < NWC; cc = cc + 1) begin
        c = (WARB == 1 || (WARB == 3 && !wr_urg)) ? ((wrr[b] + cc) % NWC) : (WARB == 2) ? (NWC - 1 - cc) : cc;
        if (WARB == 4 && !csel[b*NWC + c]) begin if (creq[b*NWC + c]) wother = 1'b1; end else
        for (l = 0; l < NWL; l = l + 1) begin
          x = c * NWL + l;
          if (wr_valid[x] && bank_of(wr_addr[x*AWD +: AWD]) == b && (WFIX == 0 || (b % NWL) == l)) begin
            if (!wwant) begin wwant = 1'b1; wx = x; end else wother = 1'b1;
          end
        end
      end
      if (acc[b] == 0) begin
        if (TP != 0) begin
          if (hit) begin rq_grant[gx] = 1'b1; b_rd[b] = 1'b1; b_ridx[b] = idx_of(rq_addr[gx*AWD +: AWD]); end
          if (wwant) begin wr_ready[wx] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; end
        end else if (hit && wwant) begin
          if (ARB == 1 || (ARB == 2 && rrw[b])) begin wr_ready[wx] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; hit = 1'b0; end
          else begin rq_grant[gx] = 1'b1; b_rd[b] = 1'b1; b_ridx[b] = idx_of(rq_addr[gx*AWD +: AWD]); end
          rrw_n[b] = ~rrw[b];
        end else if (hit) begin rq_grant[gx] = 1'b1; b_rd[b] = 1'b1; b_ridx[b] = idx_of(rq_addr[gx*AWD +: AWD]); end
        else if (wwant) begin wr_ready[wx] = 1'b1; b_wr[b] = 1'b1; b_wsel[b] = 1'b1; end
        if (b_rd[b] && other) rrc_n[b] = ~rrc[b];
      end
      if (b_wr[b]) begin b_wx[b] = wx; wrr_n[b] = (wx / NWL + 1) % NWC; b_wwc[b] = wother; end
      hiw = 1'b0;
      for (x = NL; x < NRC*NL; x = x + 1)
        if (rq_valid[x] && bank_of(rq_addr[x*AWD +: AWD]) == b && !rq_grant[x]) hiw = 1'b1;
      rwt_n[b] = (b_rd[b] && (gx / NL) != 0) ? 8'd0 : (hiw && rwt[b] != 8'hFF) ? rwt[b] + 8'd1 : rwt[b];
      // somebody asked for this bank and did not get it
      for (x = 0; x < NRC*NL; x = x + 1)
        if (rq_valid[x] && bank_of(rq_addr[x*AWD +: AWD]) == b && !rq_grant[x]) b_conf[b] = 1'b1;
      for (x = 0; x < NWC*NWL; x = x + 1)
        if (wr_valid[x] && bank_of(wr_addr[x*AWD +: AWD]) == b && !wr_ready[x]) b_conf[b] = 1'b1;
    end
  end
  integer bb;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    rrc <= {NB{1'b0}}; rrw <= {NB{1'b0}};
    for (bb = 0; bb < NB; bb = bb + 1) begin acc[bb] <= 8'd0; wrr[bb] <= 8'd0; rwt[bb] <= 8'd0; end
  end else begin
    rrc <= rrc_n; rrw <= rrw_n;
    for (bb = 0; bb < NB; bb = bb + 1) begin wrr[bb] <= wrr_n[bb]; rwt[bb] <= rwt_n[bb]; end
    for (bb = 0; bb < NB; bb = bb + 1)
      if (acc[bb] != 0) acc[bb] <= acc[bb] - 8'd1;
      else if (b_rd[bb] || b_wr[bb]) acc[bb] <= ACC - 1;
  end
  genvar ga;
  generate
    if (WARB == 4) begin : g_warb
      for (ga = 0; ga < NB; ga = ga + 1) begin : g_b
        wire [NWC*8-1:0] ag; reg [7:0] mx; integer m;
        l0_warb #(.NWC(NWC), .PW(2), .WBND(WBND), .AGW(8)) u (.clk(clk), .rst_n(rst_n), .req(creq[ga*NWC +: NWC]), .pri(wr_pri), .fire(b_wr[ga]), .sel(csel[ga*NWC +: NWC]), .age_o(ag));
        always @* begin mx = 8'd0; for (m = 0; m < NWC; m = m + 1) if (ag[m*8 +: 8] > mx) mx = ag[m*8 +: 8]; end
        assign w_age[ga*8 +: 8] = mx;
      end
    end else begin : g_nowarb
      assign csel = {(NB*NWC){1'b0}}; assign w_age = {(NB*8){1'b0}};
    end
  endgenerate
  // banks
  wire [WB*8-1:0] b_q [0:NB-1];
  genvar gb, gx_;
  generate
    for (gb = 0; gb < NB; gb = gb + 1) begin : g_bank
      l0_bank #(.DEPTH(DEPTH), .AW(DW_), .WB(WB), .MASKG(MASKG), .RLAT(RLAT), .TP(TP), .RDW(RDW)) u
        (.clk(clk), .re(b_rd[gb]), .raddr(b_ridx[gb]), .rdata(b_q[gb]), .we(b_wsel[gb]), .waddr(idx_of(wr_addr[b_wx[gb]*AWD +: AWD])),
         .wdata(wr_data[b_wx[gb]*WB*8 +: WB*8]), .wmask(wr_mask[b_wx[gb]*MKW +: MKW]));
    end
    // a lane's response: its grant, tag and bank delayed by the read latency, then the bank's output register
    for (gx_ = 0; gx_ < NRC*NL; gx_ = gx_ + 1) begin : g_lane
      reg v1, v2; reg [TGW-1:0] t1, t2; reg [BW_-1:0] k1, k2;
      always @(posedge clk or negedge rst_n) if (!rst_n) begin v1 <= 1'b0; v2 <= 1'b0; end else begin v1 <= rq_grant[gx_]; v2 <= v1; end
      always @(posedge clk) begin t1 <= rq_tag[gx_*TGW +: TGW]; k1 <= bank_of(rq_addr[gx_*AWD +: AWD]); t2 <= t1; k2 <= k1; end
      wire [BW_-1:0] kb = (RLAT <= 1) ? k1 : k2;
      assign rs_valid[gx_] = (RLAT <= 1) ? v1 : v2;
      assign rs_tag[gx_*TGW +: TGW] = (RLAT <= 1) ? t1 : t2;
      assign rs_data[gx_*WB*8 +: WB*8] = b_q[kb];
    end
  endgenerate
endmodule
