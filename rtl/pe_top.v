// Minimum viable processing element (docs/46): the phase-4 blocks integrated and executing macro-instructions end to end.
//   REAL RTL    mx_engine (partitionable matrix engine), drain_fwd (drain FIFO / epilogue / forward select), sem_engine
//               (Pre / Post gating of every queue), four in-order instruction queues, the two matrix sequencers
//               (operand slice loading from L0, job start, completion on the last row reaching its sink, Posts),
//               FULL / SPLIT mode exclusion.
//   STUBS       L0 pads are behavioural memories (asynchronous read, no port limits, no ECC).
//               The DMA engines are NOT here: the LD and ST queues gate, issue and Post in RTL, but the data movement is
//               done by whoever drives ext_valid / ext_done and the dma_* / rd_* ports (the testbench).
//               The vector unit is NOT here: forwarded rows land in a row buffer (vbuf) that stands for its input.
//               The control processor is NOT here: instructions are pushed through push_*.
//               Shared-weight SPLIT jobs are not wired (shared_b1 = 0); no network, no L1.
// Instruction word (a provisional test encoding, not an ISA proposal), low to high:
//   3 Pre fields then 3 Post fields, each {valid, id[IDW], count[8]}; then a 48-bit payload
//   MMA queues: a_base[5:0] b_base[11:6] c_base[17:12] m[23:18] k[29:24] n[35:30] op[37:36] bf16[38] fwd[39] full[40]
//   LD / ST queues: tag[15:0] (returned on ext_tag)
// Queue index = priority in the semaphore engine: 0 MMA0, 1 MMA1, 2 LD, 3 ST.
module pe_top #(parameter R = 8, parameter C = 8, parameter KMAX = 16, parameter RW = 4, parameter CW = 4, parameter KW = 5,
                parameter N = 16, parameter IDW = 4, parameter AW = 6, parameter QD = 4, parameter QDW = 2,
                parameter F = 4, parameter FW = 3) (
  input  wire clk, input wire rst_n,
  input  wire [3:0] push_v, input wire [6*(IDW+9)+48-1:0] push_data, output wire [3:0] push_ready,
  output wire [1:0] ext_valid, output wire [31:0] ext_tag, input wire [1:0] ext_done,
  input  wire dma_we, input wire dma_pad, input wire [AW-1:0] dma_row, input wire [((KMAX > C) ? KMAX : C)*16-1:0] dma_data,
  input  wire rd_pad, input wire [AW-1:0] rd_row, output wire [C*32-1:0] rd_data,
  input  wire [1:0] sink_stall,                     // {vector-unit sink, L0 write}: backpressure injection
  output wire idle, output wire sem_ovf, output wire [1:0] mx_busy
);
  localparam LD = (KMAX > C) ? KMAX : C;
  localparam H  = R / 2;
  localparam SF = IDW + 9;                          // one semaphore field
  localparam IW = 6*SF + 48;
  // ---------------------------------------------------------------- L0 pads (behavioural stub)
  reg [KMAX*16-1:0] inp  [0:(1<<AW)-1];
  reg [C*16-1:0]    wgt  [0:(1<<AW)-1];
  reg [C*32-1:0]    acc  [0:(1<<AW)-1];
  reg [C*32-1:0]    vbuf [0:(1<<AW)-1];
  always @(posedge clk) if (dma_we) begin
    if (dma_pad) wgt[dma_row] <= dma_data[C*16-1:0]; else inp[dma_row] <= dma_data[KMAX*16-1:0];
  end
  assign rd_data = rd_pad ? vbuf[rd_row] : acc[rd_row];
  // ---------------------------------------------------------------- instruction queues
  wire [3:0] issue;
  wire [IW-1:0] head [0:3];
  wire [3:0] qne;
  genvar gq, gk;
  generate for (gq = 0; gq < 4; gq = gq + 1) begin : g_q
    reg [IW-1:0] qm [0:QD-1];
    reg [QDW:0] cnt; reg [QDW-1:0] rp, wp;
    assign head[gq] = qm[rp];
    assign qne[gq] = (cnt != 0);
    assign push_ready[gq] = (cnt != QD);
    always @(posedge clk) if (push_v[gq] && push_ready[gq]) qm[wp] <= push_data;
    always @(posedge clk or negedge rst_n) if (!rst_n) begin cnt <= 0; rp <= 0; wp <= 0; end else begin
      if (push_v[gq] && push_ready[gq]) wp <= wp + 1'b1;
      if (issue[gq]) rp <= rp + 1'b1;
      cnt <= cnt + ((push_v[gq] && push_ready[gq]) ? 1'b1 : 1'b0) - (issue[gq] ? 1'b1 : 1'b0);
    end
  end endgenerate
  // ---------------------------------------------------------------- sequencer state
  localparam S_IDLE = 3'd0, S_LDA = 3'd1, S_LDB = 3'd2, S_START = 3'd3, S_RUN = 3'd4, S_POST = 3'd5, S_WAIT = 3'd6;
  reg [2:0] st [0:3];
  reg [IW-1:0] ci [0:3];
  reg [5:0] lc [0:1];
  reg [1:0] pk [0:3];
  wire [3:0] sidle = {st[3] == S_IDLE, st[2] == S_IDLE, st[1] == S_IDLE, st[0] == S_IDLE};
  wire cur0_full  = ci[0][6*SF + 40];
  wire [3:0] hv = qne & sidle;
  // FULL / SPLIT exclusion: a FULL instruction owns both partitions' operand buffers and cells. It is a resource interlock
  // between the two matrix sequencers, applied AFTER issue (state S_WAIT) so that it never holds a queue head back: gating
  // the heads instead deadlocks when the FULL instruction's Pre depends, through the in-order ST queue, on a partition-1 job.
  // A FULL instruction starts when partition 1's sequencer is idle and not issuing; a partition-1 instruction starts
  // unless a FULL instruction is already past S_WAIT. No fairness guarantee: a continuous partition-1 stream can delay FULL.
  wire act0_full = cur0_full && (st[0] != S_IDLE) && (st[0] != S_WAIT);
  wire [1:0] go = {!act0_full, !cur0_full || (sidle[1] && !issue[1])};
  wire [11:0] pre_v; wire [12*IDW-1:0] pre_id; wire [12*8-1:0] pre_cnt;
  generate for (gq = 0; gq < 4; gq = gq + 1) begin : g_pre
    for (gk = 0; gk < 3; gk = gk + 1) begin : g_f
      assign pre_v[gq*3+gk] = head[gq][gk*SF + SF - 1];
      assign pre_id[(gq*3+gk)*IDW +: IDW] = head[gq][gk*SF + 8 +: IDW];
      assign pre_cnt[(gq*3+gk)*8 +: 8] = head[gq][gk*SF +: 8];
    end
  end endgenerate
  // ---------------------------------------------------------------- Posts (one field per cycle and queue)
  wire [3:0] post_v; wire [4*IDW-1:0] post_id; wire [4*8-1:0] post_cnt; wire post_ready;
  generate for (gq = 0; gq < 4; gq = gq + 1) begin : g_post
    wire [SF-1:0] pf = ci[gq][(3 + pk[gq])*SF +: SF];
    assign post_v[gq] = (st[gq] == S_POST) && pf[SF-1];
    assign post_id[gq*IDW +: IDW] = pf[8 +: IDW];
    assign post_cnt[gq*8 +: 8] = pf[7:0];
  end endgenerate
  sem_engine #(.N(N), .IDW(IDW), .W(16), .Q(4), .U(4), .P(8), .PW(4), .COMBINE(1), .BANKED(0), .PI(4)) u_sem (
    .clk(clk), .rst_n(rst_n), .hv(hv), .pre_v(pre_v), .pre_id(pre_id), .pre_cnt(pre_cnt), .issue(issue),
    .post_v(post_v), .post_id(post_id), .post_cnt(post_cnt), .post_ready(post_ready),
    .cp_we(1'b0), .cp_id({IDW{1'b0}}), .cp_data(16'd0), .rd_id({IDW{1'b0}}), .rd_data(), .ovf(sem_ovf), .fifo_level());
  // ---------------------------------------------------------------- payload fields of the instructions in execution
  wire [5:0] f_a [0:1], f_b [0:1], f_c [0:1], f_m [0:1], f_k [0:1], f_n [0:1];
  wire [1:0] f_op [0:1]; wire [1:0] f_bf, f_fwd;
  generate for (gq = 0; gq < 2; gq = gq + 1) begin : g_fld
    wire [47:0] pl = ci[gq][6*SF +: 48];
    assign f_a[gq] = pl[5:0];   assign f_b[gq] = pl[11:6];  assign f_c[gq] = pl[17:12];
    assign f_m[gq] = pl[23:18]; assign f_k[gq] = pl[29:24]; assign f_n[gq] = pl[35:30];
    assign f_op[gq] = pl[37:36]; assign f_bf[gq] = pl[38]; assign f_fwd[gq] = pl[39];
  end endgenerate
  // ---------------------------------------------------------------- operand slice loading (one load port, partition 0 first)
  wire [1:0] ld_req = {(st[1] == S_LDA) || (st[1] == S_LDB), (st[0] == S_LDA) || (st[0] == S_LDB)};
  wire       lg = !ld_req[0];                       // partition granted the load port
  wire       ld_valid = |ld_req;
  wire [5:0] l_a = lg ? f_a[1] : f_a[0], l_b = lg ? f_b[1] : f_b[0], l_k = lg ? f_k[1] : f_k[0], l_n = lg ? f_n[1] : f_n[0], l_c = lg ? lc[1] : lc[0];
  wire       ld_is_b = lg ? (st[1] == S_LDB) : (st[0] == S_LDB);
  wire [AW-1:0] ld_addr = (ld_is_b ? l_b : l_a) + l_c;
  wire [LD*16-1:0] ld_data = ld_is_b ? {{(LD*16-C*16+1){1'b0}}, wgt[ld_addr]} : {{(LD*16-KMAX*16+1){1'b0}}, inp[ld_addr]};
  wire [1:0] ld_sel = ld_is_b ? (lg ? 2'd2 : 2'd1) : 2'd0;
  wire [KW-1:0] ld_idx = ld_is_b ? l_c[KW-1:0] : ((lg ? H : 0) + l_c);
  wire [KW:0] ld_cnt = ld_is_b ? l_n[KW:0] : l_k[KW:0];
  // ---------------------------------------------------------------- matrix engine and drain
  wire mode_req = (st[0] == S_START) ? !cur0_full : 1'b1;
  wire [1:0] start = {(st[1] == S_START) && mode_req, st[0] == S_START};
  wire [1:0] mx_ready, mx_done, mx_ov, mx_or; wire mx_mode;
  wire [RW-1:0] mx_row; wire [C*32-1:0] mx_data; wire mx_last;
  mx_engine #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW)) u_mx (
    .clk(clk), .rst_n(rst_n), .ld_valid(ld_valid), .ld_sel(ld_sel), .ld_first(ld_is_b && (l_c == 0)), .ld_idx(ld_idx), .ld_cnt(ld_cnt),
    .ld_data(ld_data), .mode_req(mode_req), .start(start), .shared_b1(1'b0),
    .m0(f_m[0][RW:0]), .k0(f_k[0][KW:0]), .n0(f_n[0][CW:0]), .m1(f_m[1][RW:0]), .k1(f_k[1][KW:0]), .n1(f_n[1][CW:0]),
    .ready(mx_ready), .busy(mx_busy), .done(mx_done), .mode(mx_mode), .stall(2'b00),
    .out_valid(mx_ov), .out_ready(mx_or), .out_row(mx_row), .out_data(mx_data), .out_last(mx_last));
  wire l0_valid, gvu_valid, o_part, o_last; wire [RW-1:0] o_row; wire [C*32-1:0] o_data; wire [FW:0] f_level;
  wire l0_ready = !sink_stall[0], gvu_ready = !sink_stall[1];
  drain_fwd #(.C(C), .F(F), .FW(FW), .RW(RW)) u_fwd (
    .clk(clk), .rst_n(rst_n), .in_valid(mx_ov), .in_ready(mx_or), .in0_row(mx_row), .in1_row(mx_row), .in_last({mx_last, mx_last}),
    .in0_data(mx_data), .in1_data(mx_data), .cfg_op({f_op[1], f_op[0]}), .cfg_bf16(f_bf), .cfg_fwd(f_fwd),
    .l0_valid(l0_valid), .l0_ready(l0_ready), .gvu_valid(gvu_valid), .gvu_ready(gvu_ready),
    .out_part(o_part), .out_row(o_row), .out_last(o_last), .out_data(o_data), .level(f_level));
  wire sunk = (l0_valid && l0_ready) || (gvu_valid && gvu_ready);
  wire [AW-1:0] w_addr = (o_part ? f_c[1] : f_c[0]) + o_row;
  always @(posedge clk) begin
    if (l0_valid && l0_ready) acc[w_addr] <= o_data;
    if (gvu_valid && gvu_ready) vbuf[w_addr] <= o_data;
  end
  // ---------------------------------------------------------------- sequencers
  assign ext_valid = {st[3] == S_RUN, st[2] == S_RUN};
  assign ext_tag = {ci[3][6*SF +: 16], ci[2][6*SF +: 16]};
  integer p;
  always @(posedge clk or negedge rst_n) if (!rst_n) begin
    for (p = 0; p < 4; p = p + 1) begin st[p] <= S_IDLE; ci[p] <= {IW{1'b0}}; pk[p] <= 2'd0; end
    lc[0] <= 6'd0; lc[1] <= 6'd0;
  end else begin
    for (p = 0; p < 4; p = p + 1) begin
      if (issue[p]) begin ci[p] <= head[p]; pk[p] <= 2'd0; st[p] <= (p < 2) ? S_WAIT : S_RUN; end
      if (st[p] == S_POST && (!post_v[p] || post_ready)) begin
        if (pk[p] == 2'd2) st[p] <= S_IDLE;
        pk[p] <= pk[p] + 2'd1;
      end
    end
    for (p = 0; p < 2; p = p + 1) begin
      if (issue[p]) lc[p] <= 6'd0;
      if (st[p] == S_WAIT && go[p]) st[p] <= S_LDA;
      if (ld_valid && lg == p) begin
        if (st[p] == S_LDA) begin
          if (lc[p] + 6'd1 == f_m[p]) begin st[p] <= S_LDB; lc[p] <= 6'd0; end else lc[p] <= lc[p] + 6'd1;
        end else begin
          if (lc[p] + 6'd1 == f_k[p]) st[p] <= S_START; else lc[p] <= lc[p] + 6'd1;
        end
      end
      if (st[p] == S_START && start[p] && mx_ready[p]) st[p] <= S_RUN;
      if (st[p] == S_RUN && sunk && o_last && o_part == p) st[p] <= S_POST;      // complete when the last row has reached its sink
    end
    if (st[2] == S_RUN && ext_done[0]) st[2] <= S_POST;
    if (st[3] == S_RUN && ext_done[1]) st[3] <= S_POST;
  end
  assign idle = (&sidle) && (qne == 4'b0) && (f_level == 0) && !l0_valid && !gvu_valid;
endmodule
