// Bank interconnect of the L1 memory subsystem (PE-1.4, docs/30). EXPERIMENTAL: nothing here is a selected organisation.
//   NB banks (a power of two) of DEPTH words (a power of two) of WB bytes; word address w: bank = w mod NB, row = w / NB (interleaved).
//   NP ports. Port p has NLR read lanes and NLW write lanes. A lane holds one word request until it is granted; a request names one
//   bank and waits for that bank. The memory never back-pressures a response: a read lane's data returns RLAT cycles after its grant,
//   with the tag given at the grant.
//   Clients of a bank's arbiter: the read channel of port p is client p, the write channel of port p is client NP + p.
//     TP = 1 (1R1W banks): one arbiter over the NP read clients, one over the NP write clients; a bank reads and writes in one cycle.
//     TP = 0 (1RW banks):  one arbiter over the 2 NP clients; a bank makes one access per cycle.
//   The arbiter is rtl/memory/l0_rarb.v (PE-1.3), instantiated unchanged: POL 0 R0, 1 R1 round robin, 2 R2 static order, 3 R3 levels
//   `cfg_pri` (two bits per client, 0 first) with the wait bound BND. With one client there is no arbiter.
//   POL 4 R4 (PE-1.4 closure, experimental): rtl/l1/l1_arb4.v, an urgent bit (level 0) and round robin, no ages.
//   Inside the selected client: a read is served on the lowest lane that asks for the bank; a write on the first lane in cyclic order
//   from `wr_first` (the channel's oldest word), so that two words of one channel for one address are written in stream order.
module l1_xbar #(parameter NB = 4, parameter WB = 8, parameter DEPTH = 64, parameter MASKG = 1, parameter TP = 1, parameter RLAT = 1,
                 parameter NP = 1, parameter NLR = 4, parameter NLW = 4, parameter TGW = 4, parameter POL = 1, parameter BND = 16,
                 parameter AW = (NB * DEPTH > 1) ? $clog2(NB * DEPTH) : 1, parameter TR = NP * NLR, parameter TW = NP * NLW, parameter MKW = WB / MASKG,
                 parameter BWD = (NB > 1) ? $clog2(NB) : 1, parameter DW = (DEPTH > 1) ? $clog2(DEPTH) : 1, parameter FWW = (NLW > 1) ? $clog2(NLW) : 1,
                 parameter NCA = 2 * NP) (
  input  wire clk, input wire rst_n,
  input  wire [TR-1:0] rq_valid, input wire [TR*AW-1:0] rq_addr, input wire [TR*TGW-1:0] rq_tag, output reg [TR-1:0] rq_grant,
  output wire [TR-1:0] rs_valid, output wire [TR*TGW-1:0] rs_tag, output wire [TR*WB*8-1:0] rs_data,
  input  wire [TW-1:0] wr_valid, input wire [TW*AW-1:0] wr_addr, input wire [TW*WB*8-1:0] wr_data, input wire [TW*MKW-1:0] wr_mask,
  input  wire [NP*FWW-1:0] wr_first, output reg [TW-1:0] wr_grant,
  input  wire [NCA*2-1:0] cfg_pri,
  // observation (nothing here feeds back): per bank, a read / a write in this cycle; the clients that ask for it and the one granted
  output wire [NB-1:0] b_rd, output wire [NB-1:0] b_wr, output wire [NB*NCA-1:0] b_req, output wire [NB*NCA-1:0] b_gnt
);
  generate
    if (NB < 1 || (NB & (NB - 1)) != 0 || DEPTH < 1 || (DEPTH & (DEPTH - 1)) != 0 || (TP != 0 && TP != 1) || (RLAT != 1 && RLAT != 2) || NP < 1 || NLR < 1 || NLW < 1
        || (NLW & (NLW - 1)) != 0 || (WB % MASKG) != 0 || POL < 0 || POL > 4) begin : g_illegal PE_ILLEGAL_PARAMETERS_l1_xbar u(); end
  endgenerate
  wire [NB*TR-1:0] rg_all; wire [NB*TW-1:0] wg_all;            // per bank: the read lane and the write lane granted (one hot or none)
  wire [NB*WB*8-1:0] bq_all;
  integer ib, ix;
  always @* begin
    rq_grant = {TR{1'b0}}; wr_grant = {TW{1'b0}};
    for (ib = 0; ib < NB; ib = ib + 1) begin
      for (ix = 0; ix < TR; ix = ix + 1) if (rg_all[ib*TR + ix]) rq_grant[ix] = 1'b1;
      for (ix = 0; ix < TW; ix = ix + 1) if (wg_all[ib*TW + ix]) wr_grant[ix] = 1'b1;
    end
  end
  genvar gb, gp, gx;
  generate
    for (gb = 0; gb < NB; gb = gb + 1) begin : g_bank
      wire [TR-1:0] rhit; wire [TW-1:0] whit; wire [NP-1:0] rreq, wreq, rsel, wsel;
      for (gx = 0; gx < TR; gx = gx + 1) begin : g_rh
        if (NB > 1) begin : g_m assign rhit[gx] = rq_valid[gx] && (rq_addr[gx*AW +: BWD] == gb); end else begin : g_1 assign rhit[gx] = rq_valid[gx]; end
      end
      for (gx = 0; gx < TW; gx = gx + 1) begin : g_wh
        if (NB > 1) begin : g_m assign whit[gx] = wr_valid[gx] && (wr_addr[gx*AW +: BWD] == gb); end else begin : g_1 assign whit[gx] = wr_valid[gx]; end
      end
      for (gp = 0; gp < NP; gp = gp + 1) begin : g_rq assign rreq[gp] = |rhit[gp*NLR +: NLR]; assign wreq[gp] = |whit[gp*NLW +: NLW]; end
      // ---- the client that gets the bank
      if (TP != 0) begin : g_tp
        if (NP > 1) begin : g_arb
          if (POL == 4) begin : g_r4      // R4, urgent bit and round robin (rtl/l1/l1_arb4.v; PE-1.4 closure, experimental)
            l1_arb4 #(.NC(NP)) u_r (.clk(clk), .rst_n(rst_n), .req(rreq), .pri(cfg_pri[0 +: NP*2]), .fire(|rreq), .sel(rsel));
            l1_arb4 #(.NC(NP)) u_w (.clk(clk), .rst_n(rst_n), .req(wreq), .pri(cfg_pri[NP*2 +: NP*2]), .fire(|wreq), .sel(wsel));
          end else begin : g_r03
          l0_rarb #(.NC(NP), .POL(POL), .BND(BND)) u_r (.clk(clk), .rst_n(rst_n), .req(rreq), .pri(cfg_pri[0 +: NP*2]), .fire(|rreq), .sel(rsel));
          l0_rarb #(.NC(NP), .POL(POL), .BND(BND)) u_w (.clk(clk), .rst_n(rst_n), .req(wreq), .pri(cfg_pri[NP*2 +: NP*2]), .fire(|wreq), .sel(wsel));
          end
        end else begin : g_one assign rsel = rreq; assign wsel = wreq; end
      end else begin : g_sp
        if (POL == 4) begin : g_r4
          l1_arb4 #(.NC(NCA)) u_a (.clk(clk), .rst_n(rst_n), .req({wreq, rreq}), .pri(cfg_pri), .sel({wsel, rsel}), .fire(|{wreq, rreq}));
        end else begin : g_r03
        l0_rarb #(.NC(NCA), .POL(POL), .BND(BND)) u_a (.clk(clk), .rst_n(rst_n), .req({wreq, rreq}), .pri(cfg_pri), .fire(|{wreq, rreq}), .sel({wsel, rsel}));
        end
      end
      // ---- the lane of that client
      for (gp = 0; gp < NP; gp = gp + 1) begin : g_ln
        wire [NLR-1:0] rh = rhit[gp*NLR +: NLR];
        assign rg_all[gb*TR + gp*NLR +: NLR] = rsel[gp] ? (rh & (~rh + 1'b1)) : {NLR{1'b0}};
        wire [NLW-1:0] wh = whit[gp*NLW +: NLW];
        reg [NLW-1:0] wm_; integer l;
        always @* for (l = 0; l < NLW; l = l + 1) wm_[l] = (NLW == 1) ? 1'b1 : (l >= wr_first[gp*FWW +: FWW]);
        wire [NLW-1:0] wf = wh & wm_;
        assign wg_all[gb*TW + gp*NLW +: NLW] = !wsel[gp] ? {NLW{1'b0}} : (|wf) ? (wf & (~wf + 1'b1)) : (wh & (~wh + 1'b1));
      end
      wire [TR-1:0] rg = rg_all[gb*TR +: TR]; wire [TW-1:0] wg = wg_all[gb*TW +: TW];
      assign b_rd[gb] = |rg; assign b_wr[gb] = |wg;
      assign b_req[gb*NCA +: NCA] = {wreq, rreq};
      for (gp = 0; gp < NP; gp = gp + 1) begin : g_ob assign b_gnt[gb*NCA + gp] = |rg[gp*NLR +: NLR]; assign b_gnt[gb*NCA + NP + gp] = |wg[gp*NLW +: NLW]; end
      // ---- the bank's ports: AND-OR multiplexers over the one-hot grants
      reg [DW-1:0] ra, wa; reg [WB*8-1:0] wd; reg [MKW-1:0] wk; integer m;
      always @* begin
        ra = {DW{1'b0}}; wa = {DW{1'b0}}; wd = {(WB*8){1'b0}}; wk = {MKW{1'b0}};
        for (m = 0; m < TR; m = m + 1) if (rg[m]) ra = ra | ((DEPTH > 1) ? rq_addr[m*AW + ((NB > 1) ? BWD : 0) +: DW] : 1'b0);
        for (m = 0; m < TW; m = m + 1) if (wg[m]) begin
          wa = wa | ((DEPTH > 1) ? wr_addr[m*AW + ((NB > 1) ? BWD : 0) +: DW] : 1'b0);
          wd = wd | wr_data[m*WB*8 +: WB*8]; wk = wk | wr_mask[m*MKW +: MKW];
        end
      end
      l1_bank #(.DEPTH(DEPTH), .AW(DW), .WB(WB), .MASKG(MASKG), .RLAT(RLAT), .TP(TP)) u
        (.clk(clk), .re(b_rd[gb]), .raddr(ra), .rdata(bq_all[gb*WB*8 +: WB*8]), .we(b_wr[gb]), .waddr(wa), .wdata(wd), .wmask(wk));
    end
    // a lane's response: its grant, tag and bank delayed by the read latency, then the bank's output
    for (gx = 0; gx < TR; gx = gx + 1) begin : g_lane
      reg [RLAT-1:0] v; reg [RLAT*TGW-1:0] t; reg [RLAT*BWD-1:0] k;
      wire [BWD-1:0] bk = (NB > 1) ? rq_addr[gx*AW +: BWD] : 1'b0;
      if (RLAT == 1) begin : g_l1
        always @(posedge clk or negedge rst_n) if (!rst_n) v <= 1'b0; else v <= rq_grant[gx];
        always @(posedge clk) begin t <= rq_tag[gx*TGW +: TGW]; k <= bk; end
      end else begin : g_l2
        always @(posedge clk or negedge rst_n) if (!rst_n) v <= {RLAT{1'b0}}; else v <= {v[RLAT-2:0], rq_grant[gx]};
        always @(posedge clk) begin t <= {t[(RLAT-1)*TGW-1:0], rq_tag[gx*TGW +: TGW]}; k <= {k[(RLAT-1)*BWD-1:0], bk}; end
      end
      assign rs_valid[gx] = v[RLAT-1];
      assign rs_tag[gx*TGW +: TGW] = t[(RLAT-1)*TGW +: TGW];
      assign rs_data[gx*WB*8 +: WB*8] = bq_all[k[(RLAT-1)*BWD +: BWD]*WB*8 +: WB*8];
    end
  endgenerate
endmodule
