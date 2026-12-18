// PE-2 Stage 3 VERIFICATION CODE (docs/227, group S-B): auto-reference driver, included in a generated copy of ENG-R that keeps the pinned bench's port list.
// For every job the bench presents it writes one reference per row and per column EQUAL to the engine's current block maximum, commits, and then lets the
// start through with `uref`. A job that changes the mode is let through without references (a reference-using job cannot change the mode: docs/226 3.2).
// The bench's `start` / `ready` are gated: the bench sees `ready` only in the cycle in which the engine can accept. One partition is served at a time.
  localparam AR_IDLE = 3'd0, AR_ROW = 3'd1, AR_COL = 3'd2, AR_COMMIT = 3'd3, AR_GO = 3'd4;
  reg [2:0] ar_st; reg ar_p; reg ar_u; reg [((RW > CW) ? RW : CW):0] ar_i;
  wire [RW:0] ar_m = ar_p ? m1 : m0; wire [CW:0] ar_n = ar_p ? n1 : n0;
  wire [1:0] ar_elig = {start[1] && ready_i[1] && cst[3:2] == CF_EMPTY, start[0] && ready_i[0] && cst[1:0] == CF_EMPTY};
  wire [7:0] ar_rowmax = ea_max[(ar_p ? a_ctx[1] : a_ctx[0])*R + (ar_p ? (H + ar_i) : ar_i)];
  wire [7:0] ar_colmax = (ar_p && !shared_b1) ? eb_max1[b_ctx[1]*C + ar_i] : eb_max0[(ar_p ? b_ctx[1] : b_ctx[0])*C + ar_i];
  assign abort = 2'b00;
  assign cf_op = (ar_st == AR_ROW || ar_st == AR_COL) ? 2'd1 : (ar_st == AR_COMMIT) ? 2'd2 : 2'd0;
  assign cf_part = ar_p; assign cf_axis = (ar_st == AR_COL); assign cf_idx = ar_i; assign cf_val = (ar_st == AR_COL) ? ar_colmax : ar_rowmax; assign cf_m = ar_m; assign cf_n = ar_n;
  wire [1:0] ar_gate = (ar_st == AR_GO) ? (ar_p ? 2'b10 : 2'b01) : 2'b00;
  assign uref = (ar_u ? ar_gate : 2'b00);
  assign start_i = start & ar_gate;
  assign ready = ready_i & ar_gate;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin ar_st <= AR_IDLE; ar_p <= 1'b0; ar_u <= 1'b0; ar_i <= 0; end
  else case (ar_st)
    AR_IDLE: if (|ar_elig) begin
      ar_p <= !ar_elig[0]; ar_i <= 0;
      if (mode_req != mode) begin ar_u <= 1'b0; ar_st <= AR_GO; end else begin ar_u <= 1'b1; ar_st <= AR_ROW; end
    end
    AR_ROW: if (ar_i + 1'b1 == ar_m) begin ar_i <= 0; ar_st <= AR_COL; end else ar_i <= ar_i + 1'b1;
    AR_COL: if (ar_i + 1'b1 == ar_n) begin ar_i <= 0; ar_st <= AR_COMMIT; end else ar_i <= ar_i + 1'b1;
    AR_COMMIT: ar_st <= AR_GO;
    AR_GO: if (acc[ar_p]) ar_st <= AR_IDLE;
    default: ar_st <= AR_IDLE;
  endcase
