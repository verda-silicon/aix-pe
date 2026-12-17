// PE-2 proof decomposition (docs/163): the CONTROL part of rtl/matrix/mx_cell.v, transcribed: the valid and first flags of the systolic pipeline.
// The pinned cell's text is:  if (!rst_n) ... v_q <= 1'b0; first_q <= 1'b0; ... else if (en) begin ... v_q <= v_in; first_q <= first_in; ...
// Every DATA output (operand registers, accumulator, special flags) is a FREE value in every cycle: an over-approximation of the cell.
// Check `cellctl_*` (formal/pe2_pd/cellctl_eq.sv) compares these two registers with the real cell's, at W = 48 and W = 56.
  reg v_r, f_r;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin v_r <= 1'b0; f_r <= 1'b0; end else if (en) begin v_r <= v_in; f_r <= first_in; end
  assign v_q = v_r; assign first_q = f_r;
  assign a_q = $anyseq; assign b_q = $anyseq; assign acc = $anyseq; assign f_nan = $anyseq; assign f_pinf = $anyseq; assign f_ninf = $anyseq;
