// Accumulator drain, elastic buffering, epilogue and forwarding (docs/43).
//   Two partition result streams (ready / valid, one row of C binary32 values per beat) are merged by a round-robin
//   arbiter into an elastic FIFO of F rows; the epilogue stage applies the row's operation; the result goes either to the
//   L0 write port or to the vector unit's forwarding port, as selected per stream. Row order is preserved per partition.
//   Backpressure from either sink stops the epilogue output register, then the FIFO, then the input streams; nothing is
//   dropped or duplicated, and a stalled sink of one kind does not release rows bound for the other out of order.
// Epilogue operations implemented here are the ones that need no floating-point adder or multiplier: bypass, ReLU, negate,
// and conversion to BF16 (round to nearest even, NaN canonical). Bias / scale / exp2 lanes are the FP lanes synthesized
// separately (rtl_est/vec_lane.sv); they plug into the same stage and are NOT part of this module.
// DP = 1 (phase 5.2.4c, docs/56): both input streams can be taken in one cycle (two rows pushed) when the FIFO has room
// for two; with room for one the arbiter picks as before. For an engine with a converter bank per partition.
module drain_fwd #(parameter C = 8, parameter F = 4, parameter FW = 3, parameter RW = 4, parameter DP = 0) (
  input  wire clk, input wire rst_n,
  input  wire [1:0] in_valid, output wire [1:0] in_ready,
  input  wire [RW-1:0] in0_row, input wire [RW-1:0] in1_row, input wire [1:0] in_last,
  input  wire [C*32-1:0] in0_data, input wire [C*32-1:0] in1_data,
  input  wire [3:0] cfg_op,        // {op of stream 1 [1:0], op of stream 0 [1:0]}: 0 bypass, 1 ReLU, 2 negate
  input  wire [1:0] cfg_bf16,      // convert the stream's result to BF16 (in the low 16 bits of each element)
  input  wire [1:0] cfg_fwd,       // 1: forward the stream to the vector unit instead of writing L0
  output wire l0_valid, input wire l0_ready, output wire gvu_valid, input wire gvu_ready,
  output wire out_part, output wire [RW-1:0] out_row, output wire out_last, output wire [C*32-1:0] out_data,
  output wire [FW:0] level
);
  localparam EW = C*32 + RW + 2;                     // {part, last, row, data}
  // ---------------------------------------------------------------- arbiter into the FIFO
  reg rr;
  reg [EW-1:0] mem [0:F-1];
  reg [FW:0] cnt; reg [FW-1:0] rp, wp;
  wire full = (cnt == F);
  wire g = (in_valid == 2'b11) ? rr : in_valid[1];
  wire push = |in_valid && !full;
  wire push2 = (DP != 0) && (in_valid == 2'b11) && (cnt + 2 <= F);       // both rows of this cycle
  assign in_ready = push2 ? 2'b11 : {push && g, push && !g};
  wire [FW-1:0] wp1 = (wp == F-1) ? {FW{1'b0}} : wp + 1'b1;
  assign level = cnt;
  // ---------------------------------------------------------------- epilogue stage (one registered row)
  wire [EW-1:0] head = mem[rp];
  wire          h_part = head[EW-1];
  wire          h_last = head[EW-2];
  wire [RW-1:0] h_row  = head[C*32 +: RW];
  wire [1:0]    h_op   = h_part ? cfg_op[3:2] : cfg_op[1:0];
  wire          h_bf   = h_part ? cfg_bf16[1] : cfg_bf16[0];
  function [31:0] to_bf16; input [31:0] x; reg [16:0] r; begin
    if (x[30:23] == 8'hFF && x[22:0] != 23'd0) to_bf16 = 32'h00007FC0;
    else begin r = {1'b0, x[31:16]} + ((x[15] && (x[14:0] != 15'd0 || x[16])) ? 17'd1 : 17'd0); to_bf16 = {16'd0, r[15:0]}; end
  end endfunction
  reg [C*32-1:0] e_data; reg [31:0] v; integer j;
  always @* begin
    e_data = {(C*32){1'b0}};
    for (j = 0; j < C; j = j + 1) begin
      v = head[j*32 +: 32];
      case (h_op)
        2'd1: v = (v[31] && !(v[30:23] == 8'hFF && v[22:0] != 23'd0)) ? 32'd0 : v;     // ReLU: negative -> +0, NaN passes
        2'd2: v = {~v[31], v[30:0]};
        default: ;
      endcase
      e_data[j*32 +: 32] = h_bf ? to_bf16(v) : v;
    end
  end
  reg o_v; reg o_part, o_last, o_fwd; reg [RW-1:0] o_row; reg [C*32-1:0] o_data;
  wire o_take = o_v && (o_fwd ? gvu_ready : l0_ready);
  wire pop = (cnt != 0) && (!o_v || o_take);
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    rr <= 1'b0; cnt <= 0; rp <= 0; wp <= 0; o_v <= 1'b0; o_part <= 1'b0; o_last <= 1'b0; o_fwd <= 1'b0; o_row <= 0; o_data <= 0;
  end else begin
    if (push2) begin                           // the stream the arbiter would have picked goes first
      mem[wp]  <= g ? {1'b1, in_last[1], in1_row, in1_data} : {1'b0, in_last[0], in0_row, in0_data};
      mem[wp1] <= g ? {1'b0, in_last[0], in0_row, in0_data} : {1'b1, in_last[1], in1_row, in1_data};
      wp <= (wp1 == F-1) ? {FW{1'b0}} : wp1 + 1'b1;
    end else if (push) begin
      mem[wp] <= g ? {1'b1, in_last[1], in1_row, in1_data} : {1'b0, in_last[0], in0_row, in0_data};
      wp <= wp1; rr <= ~g;
    end
    if (pop) begin
      o_v <= 1'b1; o_part <= h_part; o_last <= h_last; o_row <= h_row; o_data <= e_data; o_fwd <= h_part ? cfg_fwd[1] : cfg_fwd[0];
      rp <= (rp == F-1) ? {FW{1'b0}} : rp + 1'b1;
    end else if (o_take) o_v <= 1'b0;
    cnt <= cnt + (push2 ? 2'd2 : push ? 2'd1 : 2'd0) - (pop ? 1'b1 : 1'b0);
  end
  assign l0_valid = o_v && !o_fwd;
  assign gvu_valid = o_v && o_fwd;
  assign out_part = o_part; assign out_row = o_row; assign out_last = o_last; assign out_data = o_data;
endmodule
