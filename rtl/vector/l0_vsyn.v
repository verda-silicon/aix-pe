// Synthetic vector-unit memory client of the banked L0 (phase 5.2.4d, docs/57): one read client and one write client
// of rtl/l0/l0_banked.v that produce the memory traffic of a vector unit working on L0 tiles. It is NOT the vector
// unit: there is no instruction set, no lane datapath and no staging register; what it computes is a bytewise
// function chosen so that every word it writes can be checked against the words it read.
//   An operation descriptor names up to two source streams and a destination stream of `t_words` LOGICAL words each
//   (first word and the bank group of the stream's address space as in rtl/l0/l0_dma.v: 2^glg consecutive banks from
//   bank g0; glg = log2(banks), g0 = 0 is the identity) and what to do, t_op = {fn, wr, rd1, rd0}:
//     rd0          wr    d[i] = s0[i]            (fn = 0: a move)   or ~s0[i] (fn = 1: a unary elementwise operation)
//     rd0, rd1     wr    d[i] = s0[i] ^ s1[i]    (a binary elementwise operation)
//     rd0 [, rd1]        nothing written; the words are folded into `chk` (a reduction)
//                  wr    d[i] = a pattern of its address (a fill / the result of an operation on staging registers)
//   The operation proceeds in steps of up to cfg_vl words (the vector length in L0 words: with 64-byte words 1, 2 and
//   4 are 16, 32 and 64 FP32 lanes). Per step and source stream one beat descriptor goes to an L0 reader
//   (rtl/l0/l0_reader.v: RB beats outstanding, word j of the step on read lane j), so a step of a binary operation
//   takes two descriptor cycles. When the step's last beat is at the reader's output and the write lanes are free (or
//   granted in this cycle) the step's words go into the write lane registers, word j on write lane j, and are requested
//   until granted. cfg_gap idle cycles follow every step's last descriptor (rate limiting).
//   Unobstructed, a unary operation reads and writes cfg_vl words per cycle: descriptor in cycle t, requests in t + 1,
//   words in t + 1 + RLAT, the beat in t + 2 + RLAT, the write in t + 3 + RLAT.
//   `d_valid` pulses in the cycle in which the operation's last word is granted (or its last beat consumed): from the
//   next cycle on a read returns the result. Operations are executed in the order of their descriptors, one at a time.
// With fixed lane wiring in the memory (FIXED / WFIX) a stream must start at a word whose bank is lane 0's and cfg_vl
// must be the number of lanes (a step is one word per lane). cfg_vl is at most min(NL, NWL).
// The client does not know what a region holds: that it never reads a word that is being written and never writes a
// word somebody still has to read is the schedule's obligation.
module l0_vsyn #(parameter NB = 4, parameter WB = 8, parameter AWD = 8, parameter NL = 4, parameter NWL = 4, parameter RB = 6,
                 parameter TGW = 3, parameter DQ = 2, parameter LW = 16, parameter MASKG = 1, parameter MKW = WB / MASKG,
                 parameter VW = $clog2(((NL > NWL) ? NL : NWL) + 1), parameter DQW = (DQ > 1) ? $clog2(DQ) : 1) (
  input  wire clk, input wire rst_n,
  input  wire [VW-1:0] cfg_vl, input wire [7:0] cfg_gap,
  input  wire t_valid, output wire t_ready, input wire [3:0] t_op, input wire [3*AWD-1:0] t_base, input wire [LW-1:0] t_words,
  input  wire [11:0] t_glg, input wire [23:0] t_g0,
  input  wire t_crit,                       // the operation is dependency-critical (phase 5.2.4e.1): somebody waits for it. A hint for the write arbitration; it changes nothing the operation does
  output wire [NL-1:0] rq_valid, output wire [NL*AWD-1:0] rq_addr, output wire [NL*TGW-1:0] rq_tag, input wire [NL-1:0] rq_grant,
  input  wire [NL-1:0] rs_valid, input wire [NL*TGW-1:0] rs_tag, input wire [NL*WB*8-1:0] rs_data,
  output wire [NWL-1:0] w_valid, output wire [NWL*AWD-1:0] w_addr, output wire [NWL*WB*8-1:0] w_data,
  output wire [NWL*MKW-1:0] w_mask, input wire [NWL-1:0] w_grant,
  output wire d_valid, output wire busy, output wire crit, output reg [31:0] chk,
  output wire [TGW:0] rd_slots, output wire rd_stall, output wire s_desc, output wire s_step
);
  localparam BUSB = NL * WB, NWW = $clog2(NL + 1), SHW = (WB > 1) ? $clog2(WB) : 1, NBW = $clog2(BUSB + 1), MW = 1 + NWW;
  // operation queue
  reg [3:0] qop [0:DQ-1]; reg [3*AWD-1:0] qb [0:DQ-1]; reg [LW-1:0] qn [0:DQ-1]; reg [11:0] qg [0:DQ-1]; reg [23:0] qo [0:DQ-1];
  reg [DQ-1:0] qcr; reg crit_r;
  reg [DQW:0] qc; reg [DQW-1:0] qr, qw;
  assign t_ready = (qc != DQ);
  // the operation in progress
  reg act; reg [3:0] op; reg [AWD-1:0] a0, a1, ad; reg [11:0] glg; reg [23:0] g0;
  reg [LW-1:0] rleft, cleft, wleft; reg ph; reg [7:0] gapc;
  wire rd = op[0] | op[1], two = op[0] & op[1], wr = op[2], fn = op[3];
  function [AWD-1:0] phys; input [AWD-1:0] u; input [3:0] g; input [7:0] o;
    begin phys = ((u >> g) * NB) + o + (u & ~({AWD{1'b1}} << g)); end endfunction
  function [LW-1:0] vmin; input [LW-1:0] x; begin vmin = (x < {{(LW-VW){1'b0}}, cfg_vl}) ? x : {{(LW-VW){1'b0}}, cfg_vl}; end endfunction
  // ---------------------------------------------------------------- read side: beat descriptors into an L0 reader
  wire src1 = two ? ph : op[1];
  wire [LW-1:0] nwr = vmin(rleft);
  wire dsc_v = act && rd && (rleft != 0) && (gapc == 8'd0);
  wire dsc_ready, dsc_rdy_nxt;
  wire dsc = dsc_v && dsc_ready;
  wire dsc_last = !two || ph;
  reg [NL*AWD-1:0] dsc_addr; integer j;
  always @* begin
    dsc_addr = {(NL*AWD){1'b0}};
    for (j = 0; j < NL; j = j + 1)
      dsc_addr[j*AWD +: AWD] = src1 ? phys(a1 + j[AWD-1:0], glg[7:4], g0[15:8]) : phys(a0 + j[AWD-1:0], glg[3:0], g0[7:0]);
  end
  wire o_valid, o_ready; wire [BUSB*8-1:0] o_data; wire [MW-1:0] o_meta;
  wire [NBW-1:0] dsc_nb = nwr[NWW-1:0] * WB;
  l0_reader #(.NL(NL), .WB(WB), .AWD(AWD), .BUSB(BUSB), .RB(RB), .TGW(TGW), .MW(MW), .SHW(SHW), .NBW(NBW), .NWW(NWW)) u_rd (.clk(clk), .rst_n(rst_n),
    .d_valid(dsc_v), .d_ready(dsc_ready), .d_ready_nxt(dsc_rdy_nxt), .d_nw(nwr[NWW-1:0]), .d_addr(dsc_addr), .d_shift({SHW{1'b0}}), .d_nbytes(dsc_nb), .d_meta({nwr[NWW-1:0], dsc_last}),
    .rq_valid(rq_valid), .rq_addr(rq_addr), .rq_tag(rq_tag), .rq_grant(rq_grant), .rs_valid(rs_valid), .rs_tag(rs_tag), .rs_data(rs_data),
    .o_valid(o_valid), .o_ready(o_ready), .o_data(o_data), .o_meta(o_meta), .slots_used(rd_slots), .stall(rd_stall));
  wire o_last = o_meta[0]; wire [NWW-1:0] o_nw = o_meta[MW-1:1];
  // ---------------------------------------------------------------- write side: the step's words in lane registers
  reg [NWL-1:0] lv; reg [AWD-1:0] la [0:NWL-1]; reg [WB*8-1:0] ld [0:NWL-1];
  wire wfree = ((lv & ~w_grant) == {NWL{1'b0}});
  assign o_ready = !o_last || !wr || wfree;
  wire take = o_valid && o_ready;
  wire step_rw = take && o_last && wr;                                     // a step's words computed from what was read
  wire [LW-1:0] nwf = vmin(wleft);
  wire step_f = act && !rd && wr && (wleft != 0) && (gapc == 8'd0) && wfree;   // a step of a fill
  wire [LW-1:0] nws = step_f ? nwf : {{(LW-NWW){1'b0}}, o_nw};
  reg [BUSB*8-1:0] hold;
  wire [BUSB*8-1:0] val = two ? (hold ^ o_data) : (fn ? ~o_data : o_data);
  // checksum of everything read: rotate, then fold the beat in 32-bit pieces
  reg [31:0] fold; integer m;
  always @* begin
    fold = 32'd0;
    for (m = 0; m < BUSB / 4; m = m + 1) fold = fold ^ o_data[m*32 +: 32];
  end
  wire done_now = act && (!rd || cleft == 0) && (!wr || wleft == 0) && wfree;
  wire start = (!act || done_now) && (qc != 0);
  assign d_valid = done_now;
  assign busy = act || (qc != 0);
  assign crit = act && crit_r;             // valid exactly while the critical operation is in progress
  assign s_desc = dsc; assign s_step = step_rw || step_f || (take && o_last && !wr);
  integer i, i2, b; reg [15:0] av;       // i: the reset block's loop, i2 and b: the data registers' loops
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    qc <= 0; qr <= 0; qw <= 0; act <= 1'b0; op <= 4'd0; a0 <= {AWD{1'b0}}; a1 <= {AWD{1'b0}}; ad <= {AWD{1'b0}}; glg <= 12'd0; g0 <= 24'd0;
    rleft <= {LW{1'b0}}; cleft <= {LW{1'b0}}; wleft <= {LW{1'b0}}; ph <= 1'b0; gapc <= 8'd0; lv <= {NWL{1'b0}}; chk <= 32'd0; qcr <= {DQ{1'b0}}; crit_r <= 1'b0;
  end else begin
    if (t_valid && t_ready) begin
      qop[qw] <= t_op; qb[qw] <= t_base; qn[qw] <= t_words; qg[qw] <= t_glg; qo[qw] <= t_g0; qcr[qw] <= t_crit;
      qw <= (qw == DQ-1) ? {DQW{1'b0}} : qw + 1'b1;
    end
    qc <= qc + ((t_valid && t_ready) ? 1'b1 : 1'b0) - (start ? 1'b1 : 1'b0);
    if (gapc != 8'd0) gapc <= gapc - 8'd1;
    if (start) begin
      act <= 1'b1; op <= qop[qr]; a0 <= qb[qr][0 +: AWD]; a1 <= qb[qr][AWD +: AWD]; ad <= qb[qr][2*AWD +: AWD]; glg <= qg[qr]; g0 <= qo[qr];
      rleft <= qn[qr]; cleft <= qn[qr]; wleft <= qn[qr]; ph <= 1'b0; gapc <= 8'd0; crit_r <= qcr[qr];
      qr <= (qr == DQ-1) ? {DQW{1'b0}} : qr + 1'b1;
    end else if (done_now) act <= 1'b0;
    else if (act) begin
      if (dsc) begin
        if (two && !ph) ph <= 1'b1;
        else begin ph <= 1'b0; a0 <= a0 + nwr[AWD-1:0]; a1 <= a1 + nwr[AWD-1:0]; rleft <= rleft - nwr; gapc <= cfg_gap; end
      end
      if (take && o_last) cleft <= cleft - {{(LW-NWW){1'b0}}, o_nw};
      if (step_rw || step_f) begin ad <= ad + nws[AWD-1:0]; wleft <= wleft - nws; end
      if (step_f) gapc <= cfg_gap;
    end
    if (take) chk <= {chk[30:0], chk[31]} ^ fold;
    for (i = 0; i < NWL; i = i + 1) begin
      if ((step_rw || step_f) && i < nws) lv[i] <= 1'b1;
      else if (w_grant[i]) lv[i] <= 1'b0;
    end
  end
  always @(posedge clk) begin
    if (take && !o_last) hold <= o_data;
    for (i2 = 0; i2 < NWL; i2 = i2 + 1) if ((step_rw || step_f) && i2 < nws) begin
      la[i2] <= phys(ad + i2[AWD-1:0], glg[11:8], g0[23:16]);
      if (step_f) begin
        av = 16'd0; av[AWD-1:0] = ad + i2[AWD-1:0];
        for (b = 0; b < WB; b = b + 1) ld[i2][b*8 +: 8] <= (av[7:0] ^ av[15:8]) + b[7:0] * 8'd29 + {8{fn}};
      end else ld[i2] <= (i2 < NL) ? val[i2*WB*8 +: WB*8] : {(WB*8){1'b0}};
    end
  end
  genvar gl;
  generate
    for (gl = 0; gl < NWL; gl = gl + 1) begin : g_lane
      assign w_valid[gl] = lv[gl];
      assign w_addr[gl*AWD +: AWD] = la[gl];
      assign w_data[gl*WB*8 +: WB*8] = ld[gl];
      assign w_mask[gl*MKW +: MKW] = {MKW{1'b1}};
    end
  endgenerate
endmodule
