// Banked L0 with the extended read interconnect of PE-1.3 (docs/26_l0_read_arbitration.md). EXPERIMENTAL.
// A copy of rtl/memory/l0_banked.v (imported from aix-arch, not edited) with these differences, and no other:
//   - read / read arbitration per bank is an instance of rtl/memory/l0_rarb.v (policies R0 to R3, parameter RPOL; levels `rd_pri`);
//     the RARB variants of l0_banked are not here (R0 is its RARB = 0, R2 its RARB = 1; the two interconnects are compared cycle by cycle
//     on the historical workloads, tools/pe1_3.py step `rx`);
//   - one more read client after the NRC regular ones, with its own number of lanes NX (0: none): the DMA read-out engine. FIXED lane wiring
//     applies to the regular clients only;
//   - read latency RLAT of 1, 2 or 4 cycles (l0_bank registers one or two; further cycles are register stages behind the bank);
//   - the tag width is a parameter of this module alone (the reorder buffer of the read-out engine may need more bits than a reader).
// The write side (clients, lanes, WARB variants, l0_warb per bank), the bank types, ACC and the per-bank flags are the text of l0_banked.v.
// As there: no bank has more ports than its type; every word request names one bank and waits for that bank.
module l0_banked_rx #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter AWD = 8, parameter RLAT = 1,
                      parameter TP = 1, parameter MAP = 0, parameter NRC = 1, parameter NL = 4, parameter NX = 0, parameter TGW = 3,
                      parameter MASKG = 1, parameter RDW = 0, parameter ARB = 0, parameter ACC = 1, parameter FIXED = 0,
                      parameter NWC = 1, parameter NWL = 1, parameter WARB = 0, parameter WFIX = 0, parameter RPOL = 0, parameter RBND = 8, parameter WBND = 0,
                      parameter TL = NRC * NL + NX, parameter NCL = NRC + ((NX != 0) ? 1 : 0),
                      parameter BW_ = (NB > 1) ? $clog2(NB) : 1, parameter DW_ = (DEPTH > 1) ? $clog2(DEPTH) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [TL-1:0] rq_valid, input wire [TL*AWD-1:0] rq_addr, input wire [TL*TGW-1:0] rq_tag,
  output reg  [TL-1:0] rq_grant,
  output wire [TL-1:0] rs_valid, output wire [TL*TGW-1:0] rs_tag, output wire [TL*WB*8-1:0] rs_data,
  input  wire [NCL*2-1:0] rd_pri,           // RPOL = 3: the priority level of every read client (0 first)
  input  wire [NWC*NWL-1:0] wr_valid, input wire [NWC*NWL*AWD-1:0] wr_addr, input wire [NWC*NWL*WB*8-1:0] wr_data,
  input  wire [NWC*NWL*(WB/MASKG)-1:0] wr_mask, output reg [NWC*NWL-1:0] wr_ready,
  input  wire wr_urg,
  input  wire [NWC*2-1:0] wr_pri,
  output wire [NB*8-1:0] w_age,
  output reg  [NB-1:0] b_rd, output reg [NB-1:0] b_wr, output reg [NB-1:0] b_conf, output reg [NB-1:0] b_wwc,
  output reg  [NB*NCL-1:0] b_rreq,          // per bank: the read clients that ask for it; and the one granted (observation; nothing here feeds back)
  output reg  [NB*NCL-1:0] b_rgnt
);
  localparam MKW = WB / MASKG;
  generate if ((RLAT != 1 && RLAT != 2 && RLAT != 4) || NB < 1 || (NB & (NB - 1)) != 0 || TL < 1 || (1 << AWD) < NB * DEPTH) begin : g_illegal PE_ILLEGAL_PARAMETERS_l0_banked_rx u(); end endgenerate
  function [BW_-1:0] bank_of; input [AWD-1:0] w; begin bank_of = (MAP == 0) ? (w % NB) : (w / DEPTH); end endfunction
  function [DW_-1:0] idx_of;  input [AWD-1:0] w; begin idx_of  = (MAP == 0) ? (w / NB) : (w % DEPTH); end endfunction
  function integer cl_of; input integer x; begin cl_of = (x < NRC * NL) ? (x / NL) : NRC; end endfunction
  reg [NB-1:0] rrw;                         // per bank: write goes first next time (single-port banks, ARB = 2)
  reg [7:0] acc [0:NB-1];
  reg [DW_-1:0] b_ridx [0:NB-1];
  reg [NB-1:0] b_wsel;
  reg [7:0] wrr [0:NB-1], wrr_n [0:NB-1];
  reg [31:0] b_wx [0:NB-1];
  integer b, c, l, cc, x; reg hit, wwant, wother; reg [31:0] gx, wx;
  reg [NB-1:0] rrw_n;
  reg [NB*NWC-1:0] creq;
  wire [NB*NWC-1:0] csel;
  wire [NB*NCL-1:0] rsel;                   // per bank: the read client its arbiter selects
  integer qb, qc, ql, qx;
  always @* begin
    creq = {(NB*NWC){1'b0}};
    for (qb = 0; qb < NB; qb = qb + 1) for (qc = 0; qc < NWC; qc = qc + 1) for (ql = 0; ql < NWL; ql = ql + 1)
      if (wr_valid[qc*NWL + ql] && bank_of(wr_addr[(qc*NWL + ql)*AWD +: AWD]) == qb && (WFIX == 0 || (qb % NWL) == ql)) creq[qb*NWC + qc] = 1'b1;
    b_rreq = {(NB*NCL){1'b0}};
    for (qb = 0; qb < NB; qb = qb + 1) for (qx = 0; qx < TL; qx = qx + 1)
      if (rq_valid[qx] && bank_of(rq_addr[qx*AWD +: AWD]) == qb && (FIXED == 0 || qx >= NRC * NL || (qb % NL) == (qx % NL))) b_rreq[qb*NCL + cl_of(qx)] = 1'b1;
  end
  always @* begin
    rq_grant = {TL{1'b0}}; wr_ready = {(NWC*NWL){1'b0}}; b_rd = {NB{1'b0}}; b_wr = {NB{1'b0}}; b_conf = {NB{1'b0}}; b_wsel = {NB{1'b0}}; b_wwc = {NB{1'b0}};
    b_rgnt = {(NB*NCL){1'b0}};
    rrw_n = rrw;
    for (b = 0; b < NB; b = b + 1) begin
      b_ridx[b] = {DW_{1'b0}};
      // the read lane that would get this bank: the lowest lane of the client the arbiter selects
      hit = 1'b0; gx = 0;
      for (x = 0; x < TL; x = x + 1)
        if (!hit && rsel[b*NCL + cl_of(x)] && rq_valid[x] && bank_of(rq_addr[x*AWD +: AWD]) == b && (FIXED == 0 || x >= NRC * NL || (b % NL) == (x % NL))) begin hit = 1'b1; gx = x; end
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
      end
      if (b_rd[b]) b_rgnt[b*NCL + cl_of(gx)] = 1'b1;
      if (b_wr[b]) begin b_wx[b] = wx; wrr_n[b] = (wx / NWL + 1) % NWC; b_wwc[b] = wother; end
      // somebody asked for this bank and did not get it
      for (x = 0; x < TL; x = x + 1)
        if (rq_valid[x] && bank_of(rq_addr[x*AWD +: AWD]) == b && !rq_grant[x]) b_conf[b] = 1'b1;
      for (x = 0; x < NWC*NWL; x = x + 1)
        if (wr_valid[x] && bank_of(wr_addr[x*AWD +: AWD]) == b && !wr_ready[x]) b_conf[b] = 1'b1;
    end
  end
  integer bb;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    rrw <= {NB{1'b0}};
    for (bb = 0; bb < NB; bb = bb + 1) begin acc[bb] <= 8'd0; wrr[bb] <= 8'd0; end
  end else begin
    rrw <= rrw_n;
    for (bb = 0; bb < NB; bb = bb + 1) wrr[bb] <= wrr_n[bb];
    for (bb = 0; bb < NB; bb = bb + 1)
      if (acc[bb] != 0) acc[bb] <= acc[bb] - 8'd1;
      else if (b_rd[bb] || b_wr[bb]) acc[bb] <= ACC - 1;
  end
  genvar ga;
  generate
    for (ga = 0; ga < NB; ga = ga + 1) begin : g_rarb
      l0_rarb #(.NC(NCL), .POL(RPOL), .BND(RBND)) u (.clk(clk), .rst_n(rst_n), .req(b_rreq[ga*NCL +: NCL]), .pri(rd_pri), .fire(b_rd[ga]), .sel(rsel[ga*NCL +: NCL]));
    end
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
  // banks; behind a bank RLAT - 2 further register stages when RLAT is 4
  wire [WB*8-1:0] b_q [0:NB-1]; wire [WB*8-1:0] b_qx [0:NB-1];
  genvar gb, gx_;
  generate
    for (gb = 0; gb < NB; gb = gb + 1) begin : g_bank
      l0_bank #(.DEPTH(DEPTH), .AW(DW_), .WB(WB), .MASKG(MASKG), .RLAT((RLAT >= 2) ? 2 : 1), .TP(TP), .RDW(RDW)) u
        (.clk(clk), .re(b_rd[gb]), .raddr(b_ridx[gb]), .rdata(b_q[gb]), .we(b_wsel[gb]), .waddr(idx_of(wr_addr[b_wx[gb]*AWD +: AWD])),
         .wdata(wr_data[b_wx[gb]*WB*8 +: WB*8]), .wmask(wr_mask[b_wx[gb]*MKW +: MKW]));
      if (RLAT > 2) begin : g_x
        reg [WB*8-1:0] p [0:RLAT-3]; integer sx;
        always @(posedge clk) begin p[0] <= b_q[gb]; for (sx = 1; sx < RLAT - 2; sx = sx + 1) p[sx] <= p[sx-1]; end
        assign b_qx[gb] = p[RLAT-3];
      end else begin : g_nx assign b_qx[gb] = b_q[gb]; end
    end
    // a lane's response: its grant, tag and bank delayed by the read latency, then the bank's output
    for (gx_ = 0; gx_ < TL; gx_ = gx_ + 1) begin : g_lane
      reg [RLAT-1:0] v; reg [TGW-1:0] t [0:RLAT-1]; reg [BW_-1:0] k [0:RLAT-1]; integer sv_, st_;      // one loop variable per process
      always @(posedge clk or negedge rst_n) if (!rst_n) v <= {RLAT{1'b0}}; else begin v[0] <= rq_grant[gx_]; for (sv_ = 1; sv_ < RLAT; sv_ = sv_ + 1) v[sv_] <= v[sv_-1]; end
      always @(posedge clk) begin t[0] <= rq_tag[gx_*TGW +: TGW]; k[0] <= bank_of(rq_addr[gx_*AWD +: AWD]); for (st_ = 1; st_ < RLAT; st_ = st_ + 1) begin t[st_] <= t[st_-1]; k[st_] <= k[st_-1]; end end
      assign rs_valid[gx_] = v[RLAT-1];
      assign rs_tag[gx_*TGW +: TGW] = t[RLAT-1];
      assign rs_data[gx_*WB*8 +: WB*8] = b_qx[k[RLAT-1]];
    end
  endgenerate
endmodule
