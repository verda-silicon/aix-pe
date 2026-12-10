// DMA ingress buffer of a PE (phase 5.2.4e.1, docs/59): a word FIFO between the physical refill interface and the DMA
// client rtl/l0/l0_dma.v.
//   Input side (the physical interface): the sender offers `i_count` words in a cycle (ready / valid per word, in
//   order); the buffer accepts `i_take` = min(i_count, cfg_pw, free words) of them in that cycle. cfg_pw is the
//   physical width of the interface in words per cycle: no more is ever accepted, whatever is offered. A word that is
//   not accepted stays with the sender (nothing is dropped). `free` is what a credit-based sender needs.
//   Output side: the first min(level, NO) words are presented; the DMA takes `o_take` of them in the same cycle.
//   A word accepted in cycle t is visible to the DMA in cycle t + 1 (no bypass); a full buffer accepts nothing in the
//   cycle in which the DMA takes words (free is computed before the take).
//   Storage: QW words of WB bytes; in an implementation a small memory for more than a few hundred bytes.
module l0_ingress #(parameter WB = 8, parameter QW = 16, parameter NI = 4, parameter NO = 4,
                    parameter AW = (QW > 1) ? $clog2(QW) : 1, parameter CW = $clog2(QW + 1), parameter IW = $clog2(NI + 1), parameter OW = $clog2(NO + 1)) (
  input  wire clk, input wire rst_n,
  input  wire [IW-1:0] cfg_pw,
  input  wire [IW-1:0] i_count, input wire [NI*WB*8-1:0] i_data, output wire [IW-1:0] i_take, output wire [CW-1:0] free,
  output wire [OW-1:0] o_count, output wire [NO*WB*8-1:0] o_data, input wire [OW-1:0] o_take, output wire [CW-1:0] level
);
  reg [WB*8-1:0] mem [0:QW-1];
  reg [AW-1:0] rp, wp; reg [CW-1:0] cnt;
  assign level = cnt;
  assign free = QW - cnt;
  wire [IW-1:0] lim = (i_count < cfg_pw) ? i_count : cfg_pw;
  assign i_take = ({{(CW){1'b0}}, lim} < {{(IW){1'b0}}, free}) ? lim : free[IW-1:0];
  assign o_count = (cnt < NO) ? cnt[OW-1:0] : NO;
  function [AW-1:0] wrap; input [AW:0] x; begin wrap = (x >= QW) ? (x - QW) : x[AW-1:0]; end endfunction
  genvar go;
  generate
    for (go = 0; go < NO; go = go + 1) begin : g_out assign o_data[go*WB*8 +: WB*8] = mem[wrap({1'b0, rp} + go)]; end
  endgenerate
  integer k;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin rp <= {AW{1'b0}}; wp <= {AW{1'b0}}; cnt <= {CW{1'b0}}; end
  else begin
    wp <= wrap({1'b0, wp} + i_take); rp <= wrap({1'b0, rp} + o_take);
    cnt <= cnt + i_take - o_take;
  end
  always @(posedge clk) for (k = 0; k < NI; k = k + 1) if (k < i_take) mem[wrap({1'b0, wp} + k)] <= i_data[k*WB*8 +: WB*8];
endmodule
