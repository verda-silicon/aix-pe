// L0 reader of one feeder port (phase 5.2.3, docs/53): turns beat descriptors into word requests to the banked L0,
// collects the words (they come from different banks and may be granted in different cycles) and hands complete beats
// to the operand feeder (rtl/mx/mx_feed.v) in the order of the descriptors.
//   Descriptor: `d_nw` words (1 .. NL) with their word addresses, lane j = word j of the beat; the beat is the bytes
//   [d_shift, d_shift + d_nbytes) of those words put side by side; the rest of the bus is zero. `d_meta` travels with it.
//   RB assembly slots: a descriptor takes a slot until its beat has left, so up to RB beats are outstanding. A lane asks
//   for the word of the oldest slot that still needs one. A beat leaves when all its words are in (`o_valid`), in order.
//   Latency with every word granted at once: descriptor accepted in cycle t, requests in t + 1, words in t + 1 + RLAT,
//   beat offered in t + 2 + RLAT. Throughput: one beat per cycle if RB >= RLAT + 3.
module l0_reader #(parameter NL = 4, parameter WB = 8, parameter AWD = 8, parameter BUSB = 32, parameter RB = 6,
                   parameter TGW = 3, parameter MW = 16, parameter SHW = 4, parameter NBW = 7, parameter NWW = 3) (
  input  wire clk, input wire rst_n,
  input  wire d_valid, output wire d_ready, output wire d_ready_nxt,
  input  wire [NWW-1:0] d_nw, input wire [NL*AWD-1:0] d_addr, input wire [SHW-1:0] d_shift, input wire [NBW-1:0] d_nbytes, input wire [MW-1:0] d_meta,
  output reg  [NL-1:0] rq_valid, output reg [NL*AWD-1:0] rq_addr, output reg [NL*TGW-1:0] rq_tag, input wire [NL-1:0] rq_grant,
  input  wire [NL-1:0] rs_valid, input wire [NL*TGW-1:0] rs_tag, input wire [NL*WB*8-1:0] rs_data,
  output wire o_valid, input wire o_ready, output wire [BUSB*8-1:0] o_data, output wire [MW-1:0] o_meta,
  output wire [TGW:0] slots_used, output wire stall                  // stall: the oldest beat is waiting for words
);
  reg [RB-1:0] sv;
  reg [NL-1:0] need [0:RB-1], sent [0:RB-1], got [0:RB-1];
  reg [AWD-1:0] addr [0:RB*NL-1];
  reg [WB*8-1:0] data [0:RB*NL-1];
  reg [SHW-1:0] shf [0:RB-1]; reg [NBW-1:0] nby [0:RB-1]; reg [MW-1:0] meta [0:RB-1];
  reg [TGW-1:0] head, tail; reg [TGW:0] cnt;
  wire push = d_valid && d_ready;
  wire done = sv[head] && ((need[head] & ~got[head]) == {NL{1'b0}});
  wire pop = done && o_ready;
  assign d_ready = cnt < RB;
  assign d_ready_nxt = (cnt + (push ? 1 : 0) - (pop ? 1 : 0)) < RB;
  assign slots_used = cnt;
  assign o_valid = done;
  assign stall = sv[head] && !done;
  assign o_meta = meta[head];
  // lane j asks for the word of the oldest slot that still needs lane j
  integer j, s, si; reg f;
  always @* begin
    rq_valid = {NL{1'b0}}; rq_addr = {(NL*AWD){1'b0}}; rq_tag = {(NL*TGW){1'b0}};
    for (j = 0; j < NL; j = j + 1) begin
      f = 1'b0;
      for (s = 0; s < RB; s = s + 1) begin
        si = (head + s) % RB;
        if (!f && sv[si] && need[si][j] && !sent[si][j]) begin f = 1'b1; rq_valid[j] = 1'b1; rq_addr[j*AWD +: AWD] = addr[si*NL + j]; rq_tag[j*TGW +: TGW] = si; end
      end
    end
  end
  integer k, t;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    sv <= {RB{1'b0}}; head <= 0; tail <= 0; cnt <= 0;
    for (k = 0; k < RB; k = k + 1) begin need[k] <= {NL{1'b0}}; sent[k] <= {NL{1'b0}}; got[k] <= {NL{1'b0}}; end
  end else begin
    for (k = 0; k < NL; k = k + 1) begin
      if (rq_grant[k]) sent[rq_tag[k*TGW +: TGW]][k] <= 1'b1;
      if (rs_valid[k]) got[rs_tag[k*TGW +: TGW]][k] <= 1'b1;
    end
    if (pop) begin sv[head] <= 1'b0; head <= (head + 1) % RB; end
    if (push) begin
      sv[tail] <= 1'b1; sent[tail] <= {NL{1'b0}}; got[tail] <= {NL{1'b0}}; tail <= (tail + 1) % RB;
      for (k = 0; k < NL; k = k + 1) need[tail][k] <= (k < d_nw);
    end
    cnt <= cnt + (push ? 1 : 0) - (pop ? 1 : 0);
  end
  always @(posedge clk) begin
    for (t = 0; t < NL; t = t + 1) if (rs_valid[t]) data[rs_tag[t*TGW +: TGW]*NL + t] <= rs_data[t*WB*8 +: WB*8];
    if (push) begin
      shf[tail] <= d_shift; nby[tail] <= d_nbytes; meta[tail] <= d_meta;
      for (t = 0; t < NL; t = t + 1) addr[tail*NL + t] <= d_addr[t*AWD +: AWD];
    end
  end
  // the beat: the head slot's words side by side, shifted down by `shf` bytes, cut to `nby` bytes
  reg [NL*WB*8-1:0] cat; reg [NL*WB*8-1:0] sh; reg [BUSB*8-1:0] od; integer m;
  always @* begin
    for (m = 0; m < NL; m = m + 1) cat[m*WB*8 +: WB*8] = need[head][m] ? data[head*NL + m] : {(WB*8){1'b0}};
    sh = cat >> (shf[head] * 8);
    for (m = 0; m < BUSB; m = m + 1) od[m*8 +: 8] = (m < nby[head] && m < NL*WB) ? sh[m*8 +: 8] : 8'h00;
  end
  assign o_data = od;
endmodule
