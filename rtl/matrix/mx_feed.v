// Operand feeder of the streaming matrix engine (phase 5.2.2, docs/52): turns beats on physical load ports into writes
// of the engine's operand buffers (rtl/mx/mx_stream.v, ports wa_* / wb_*). It is the only place that knows the bus
// width, the B packing, the port topology and how many B rows a buffer can take per cycle; the engine's compute, drain
// and ownership logic do not depend on any of it.
//
//   Physical port: valid / ready, BW 16-bit elements of data per beat (2 * BW bytes).
//     A beat (kind 0): one segment of one A row. A row of K elements takes ceil(K / AW) beats, AW = min(BW, KMAX).
//                      `idx` = physical row, `seg` = segment, `cnt` = valid elements in the beat, `first` = segment 0.
//     B beat (kind 1): `rows` consecutive B rows (k = idx, idx + 1, ...), each `cnt` (= N) valid columns, at most PF.
//                      Row i sits at element i * C of the beat (DENSE = 0, fixed slot of C elements) or at element
//                      i * cnt (DENSE = 1, no padding between rows; costs a variable shift per row).
//                      `first` = the beat holds row 0 of the block. `idx` must be a multiple of BWR.
//   Buffer write bandwidth: BWR B rows per cycle per buffer (the buffer is banked by k mod BWR; bank q takes the row
//     with k mod BWR = q). If PF > BWR a beat cannot be written in one cycle: the first BWR rows are written in the
//     cycle the beat is accepted, the others wait in a staging register (PF - BWR rows of C elements) and follow at
//     BWR rows per cycle. While rows are staged the unit does not accept another B beat (ready low); A beats are not
//     affected, an A row has its own write path.
//   Topology (TOPO):
//     0  one shared port: A and B beats of both partitions (NP = 1)
//     1  separate A and B feeders shared by the partitions: port 0 carries A beats, port 1 B beats (NP = 2)
//     2  partition-local feeders: port h carries the A rows of half h of the array and the B rows of buffer B<h>
//        (NP = 2); in FULL mode port 1 can still deliver the A rows of the lower half
//
// With NP = 1, BW = max(KMAX, C), PF = BWR = 1, TOPO = 0 a beat is exactly the phase-5.1 operand slice and the module
// is wires (no register, ready constant 1).
module mx_feed #(parameter R = 8, parameter C = 8, parameter KMAX = 16, parameter RW = 4, parameter CW = 4, parameter KW = 5,
                 parameter NP = 1,          // physical load ports
                 parameter BW = 16,         // 16-bit elements per beat on every port (BW >= C)
                 parameter PF = 1,          // B rows per beat, at most
                 parameter BWR = 1,         // B rows written per cycle into a buffer (power of two, <= PF)
                 parameter TOPO = 0,
                 parameter DENSE = 0,
                 parameter AW = (BW < KMAX) ? BW : KMAX,           // derived; pass the same values to mx_stream (AW, SW, NAW, NBW = BWR)
                 parameter SW = 1,          // max(1, log2(KMAX / AW))
                 parameter PW = 1,          // bits of the row count of a B beat: log2(PF + 1), at least 1
                 parameter NAW = (TOPO == 2) ? 2 : 1,
                 parameter NU = (TOPO == 2) ? 2 : 1) (             // B staging units
  input  wire clk, input wire rst_n,
  // physical load ports
  input  wire [NP-1:0] ld_valid, output wire [NP-1:0] ld_ready,
  input  wire [NP-1:0] ld_kind, input wire [NP-1:0] ld_buf,   // kind: 0 A, 1 B; buf: B buffer (ignored when TOPO = 2)
  input  wire [NP-1:0] ld_ctx, input wire [NP-1:0] ld_first,
  input  wire [NP*KW-1:0] ld_idx, input wire [NP*SW-1:0] ld_seg, input wire [NP*(KW+1)-1:0] ld_cnt, input wire [NP*PW-1:0] ld_rows,
  input  wire [NP*BW*16-1:0] ld_data,
  // operand buffer write ports of the engine
  output wire [NAW-1:0] wa_valid, output wire [NAW-1:0] wa_ctx, output wire [NAW-1:0] wa_first,
  output wire [NAW*RW-1:0] wa_row, output wire [NAW*SW-1:0] wa_seg, output wire [NAW*(KW+1)-1:0] wa_cnt, output wire [NAW*AW*16-1:0] wa_data,
  output wire [2*BWR-1:0] wb_valid, output wire [2*BWR-1:0] wb_ctx, output wire [2*BWR-1:0] wb_first,
  output wire [2*BWR*KW-1:0] wb_k, output wire [2*BWR*C*16-1:0] wb_data,
  // staging state per unit: rows are still staged (the block is not completely in the buffer yet); the unit will accept a B beat in the next cycle
  output wire [NU-1:0] b_pend, output wire [NU-1:0] b_rdy_nxt
);
  wire [NU-1:0] b_ready;
  wire [NU*BWR-1:0] u_valid, u_first; wire [NU-1:0] u_ctx, u_buf;
  wire [NU*BWR*KW-1:0] u_k; wire [NU*BWR*C*16-1:0] u_data;
  genvar gp, gu, gq, gb;
  generate
    // ------------------------------------------------------------ A: a beat is one write
    for (gp = 0; gp < NAW; gp = gp + 1) begin : g_a
      localparam PA = (TOPO == 2) ? gp : 0;
      assign wa_valid[gp] = ld_valid[PA] && !ld_kind[PA];
      assign wa_ctx[gp] = ld_ctx[PA]; assign wa_first[gp] = ld_first[PA];
      assign wa_row[gp*RW +: RW] = ld_idx[PA*KW +: RW];
      assign wa_seg[gp*SW +: SW] = ld_seg[PA*SW +: SW];
      assign wa_cnt[gp*(KW+1) +: (KW+1)] = ld_cnt[PA*(KW+1) +: (KW+1)];
      assign wa_data[gp*AW*16 +: AW*16] = ld_data[PA*BW*16 +: AW*16];
    end
    // ------------------------------------------------------------ B: unpack, write BWR rows per cycle, stage the others
    for (gu = 0; gu < NU; gu = gu + 1) begin : g_unit
      localparam PB = (TOPO == 0) ? 0 : (TOPO == 1) ? 1 : gu;      // the port that carries this unit's beats
      wire          bv   = ld_valid[PB] && ld_kind[PB];
      wire [PW-1:0] rows = ld_rows[PB*PW +: PW];
      wire [KW-1:0] k0   = ld_idx[PB*KW +: KW];
      wire [KW:0]   ncol = ld_cnt[PB*(KW+1) +: (KW+1)];
      reg [PF*C*16-1:0] un;                                         // the beat as PF rows of C elements
      integer i, j;
      always @* begin
        un = {(PF*C*16){1'b0}};
        for (i = 0; i < PF; i = i + 1) for (j = 0; j < C; j = j + 1) begin
          if (DENSE != 0) begin
            if (j < ncol && (i * ncol + j) < BW) un[(i*C + j)*16 +: 16] = ld_data[(PB*BW + i * ncol + j)*16 +: 16];
          end else if (i*C + j < BW) un[(i*C + j)*16 +: 16] = ld_data[(PB*BW + i*C + j)*16 +: 16];
        end
      end
      if (PF > BWR) begin : g_stage
        reg [PW-1:0] st_rem; reg [KW-1:0] st_k; reg st_buf, st_ctx; reg [(PF-BWR)*C*16-1:0] st_data;
        wire busy = st_rem != 0;
        wire acc = bv && !busy;
        wire [PW-1:0] nrow = busy ? ((st_rem > BWR) ? BWR : st_rem) : (acc ? ((rows > BWR) ? BWR : rows) : {PW{1'b0}});
        always @(posedge clk or negedge rst_n) if (!rst_n) st_rem <= {PW{1'b0}};
          else if (busy) st_rem <= (st_rem > BWR) ? st_rem - BWR : {PW{1'b0}};
          else if (acc && rows > BWR) st_rem <= rows - BWR;
        always @(posedge clk) begin
          if (busy) begin st_k <= st_k + BWR; st_data <= st_data >> (BWR*C*16); end
          else if (acc) begin st_k <= k0 + BWR; st_data <= un[PF*C*16-1 : BWR*C*16]; st_buf <= ld_buf[PB]; st_ctx <= ld_ctx[PB]; end
        end
        assign b_ready[gu] = !busy;
        assign b_pend[gu] = busy;
        assign b_rdy_nxt[gu] = busy ? (st_rem <= BWR) : !(acc && rows > BWR);
        assign u_ctx[gu] = busy ? st_ctx : ld_ctx[PB];
        assign u_buf[gu] = busy ? st_buf : ld_buf[PB];
        for (gq = 0; gq < BWR; gq = gq + 1) begin : g_row
          assign u_valid[gu*BWR + gq] = gq < nrow;
          assign u_first[gu*BWR + gq] = !busy && ld_first[PB] && (gq == 0);
          assign u_k[(gu*BWR + gq)*KW +: KW] = (busy ? st_k : k0) + gq;
          assign u_data[(gu*BWR + gq)*C*16 +: C*16] = busy ? st_data[gq*C*16 +: C*16] : un[gq*C*16 +: C*16];
        end
      end else begin : g_direct
        assign b_ready[gu] = 1'b1; assign b_pend[gu] = 1'b0; assign b_rdy_nxt[gu] = 1'b1;
        assign u_ctx[gu] = ld_ctx[PB]; assign u_buf[gu] = ld_buf[PB];
        for (gq = 0; gq < BWR; gq = gq + 1) begin : g_row
          assign u_valid[gu*BWR + gq] = bv && (gq < rows);
          assign u_first[gu*BWR + gq] = ld_first[PB] && (gq == 0);
          assign u_k[(gu*BWR + gq)*KW +: KW] = k0 + gq;
          assign u_data[(gu*BWR + gq)*C*16 +: C*16] = un[gq*C*16 +: C*16];
        end
      end
    end
    // a unit shared by the two B buffers (TOPO 0 / 1) steers by `buf`; a partition-local unit owns buffer B<unit>
    for (gb = 0; gb < 2; gb = gb + 1) begin : g_buf
      localparam SU = (NU == 2) ? gb : 0;
      for (gq = 0; gq < BWR; gq = gq + 1) begin : g_bank
        assign wb_valid[gb*BWR + gq] = u_valid[SU*BWR + gq] && ((NU == 2) || (u_buf[SU] == gb));
        assign wb_ctx[gb*BWR + gq] = u_ctx[SU];
        assign wb_first[gb*BWR + gq] = u_first[SU*BWR + gq];
        assign wb_k[(gb*BWR + gq)*KW +: KW] = u_k[(SU*BWR + gq)*KW +: KW];
        assign wb_data[(gb*BWR + gq)*C*16 +: C*16] = u_data[(SU*BWR + gq)*C*16 +: C*16];
      end
    end
    for (gp = 0; gp < NP; gp = gp + 1) begin : g_rdy
      if (TOPO == 1) begin : g_ab assign ld_ready[gp] = (gp == 0) ? 1'b1 : b_ready[0]; end
      else begin : g_any assign ld_ready[gp] = ld_kind[gp] ? b_ready[(NU == 2) ? gp : 0] : 1'b1; end
    end
  endgenerate
endmodule
