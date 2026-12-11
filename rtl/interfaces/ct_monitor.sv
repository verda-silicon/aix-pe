// Count / take contract monitor for a multi-word link (docs/15, rule CT): the DMA physical link into the ingress buffer and the source
// stream of the DMA. SIMULATION AND FORMAL ONLY.
// The producer offers `count` words (word 0 first); the consumer takes `take` of them in the same cycle, in order.
//   CT1  take <= count                      (nothing is taken that was not offered)
//   CT2  take <= width                      (never more than the physical width of the link in a cycle)
//   CT3  take <= room                       (never more than the consumer has room for)
//   CT4  a word offered and not taken is offered again in the next cycle, first and unchanged: word i of this cycle = word take + i of the last
//        one, for the words that were left over (the producer may add words behind them, never reorder, drop or change them).
// CT4 is a rule for the PRODUCER, CT1 to CT3 for the CONSUMER.
module ct_monitor #(parameter NW = 4, parameter WB = 8, parameter CW = 3, parameter RW = 5, parameter CHECK_ROOM = 1) (
  input wire clk, input wire rst_n,
  input wire [CW-1:0] count, input wire [CW-1:0] take, input wire [NW*WB*8-1:0] data, input wire [CW-1:0] width, input wire [RW-1:0] room,
  output reg [15:0] viol_consumer, output reg [15:0] viol_producer, output reg [31:0] words
);
  reg [CW-1:0] pc, pt; reg [NW*WB*8-1:0] pd; reg init;
  wire [CW-1:0] left = pc - pt;
  wire c_bad = (take > count) || (take > width) || ((CHECK_ROOM != 0) && ({{(RW){1'b0}}, take} > {{(CW){1'b0}}, room}));
  reg p_bad; integer i;
  always @* begin
    p_bad = 1'b0;
    if (init && pc > pt) begin
      if (count < left) p_bad = 1'b1;
      for (i = 0; i < NW; i = i + 1) if (i < left && (i + pt) < NW && data[i*WB*8 +: WB*8] != pd[(i + pt)*WB*8 +: WB*8]) p_bad = 1'b1;
    end
  end
`ifdef FORMAL
  initial init = 1'b0;
  always @(posedge clk) begin
    if (!rst_n) init <= 1'b0; else begin init <= 1'b1; pc <= count; pt <= take; pd <= data; end
    if (rst_n) begin assert (!c_bad); assume (!p_bad); end
  end
  always @* begin viol_consumer = 16'd0; viol_producer = 16'd0; words = 32'd0; end
`else
  always @(posedge clk or negedge rst_n) if (!rst_n) begin init <= 1'b0; pc <= {CW{1'b0}}; pt <= {CW{1'b0}}; pd <= {(NW*WB*8){1'b0}}; viol_consumer <= 16'd0; viol_producer <= 16'd0; words <= 32'd0; end
  else begin
    init <= 1'b1; pc <= count; pt <= take; pd <= data;
    if (c_bad && viol_consumer != 16'hFFFF) viol_consumer <= viol_consumer + 16'd1;
    if (p_bad && viol_producer != 16'hFFFF) viol_producer <= viol_producer + 16'd1;
    words <= words + {{(32-CW){1'b0}}, take};
  end
`endif
endmodule
