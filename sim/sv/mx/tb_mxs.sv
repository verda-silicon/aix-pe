// Phase 5.1 benchmark and regression bench for the matrix engine (docs/50). One harness for three configurations:
//   OVL = 0  rtl/mx/mx_engine.v   the phase-4 serialized baseline (operands loaded only while the partition is idle)
//   OVL = 1  rtl/mx/mx_stream.v   NC = 1: compute - drain overlap, one operand context
//   OVL = 2  rtl/mx/mx_stream.v   NC = 2: load - compute - drain overlap (operand prefetch into the other context)
// The engine's result streams go through the phase-4 drain_fwd (elastic FIFO + epilogue register, bypass) to a sink.
//
// A workload file (tb/p51.py) holds operand blocks, tile jobs in segments (FULL or SPLIT) and the expected rows from the
// bit-accurate model. A small sequencer per partition stands for the PE: it keeps track of which operand block is in
// which buffer context, loads what is missing through the single load port (one slice per cycle, optional gap), and
// starts the tile. Everything is checked: every row at the engine output and again at the sink (value, tile tag, row
// order, last flag), accumulator row ownership, rows drained only when final, loads never into a context in use,
// exactly m*k*n useful products per tile.
//
// Profiling is done here, by observation; nothing is added to the RTL. Output (plusarg +out=<prefix>):
//   <prefix>.ev   events: cycle,event,tile,part,mode,buf,res,reason,arg   (state changes of the per-partition primary
//                 class are events too, so the stall classification of every cycle can be rebuilt from this file)
//   <prefix>.cyc  one line per cycle (+cyc=1)
//   stdout        "CNT name value" aggregate counters, "RESULT: PASS|FAIL"
// Phase 5.2.1 (docs/51) adds, with +prof=1 and without changing any of the above:
//   <prefix>.txn  one line per accepted operand slice (transaction id, cycle, partition, tile, operand, payload and
//                 interface bytes, the cycle the slice was first requested, cycles it waited for the port)
//   <prefix>.cx   one line per cycle: load port, per-partition requests, operand contexts, array enables and ownership
//                 conflicts, useful products per tile, drain / FIFO / sink handshakes, and the refined primary class
//   stdout        further "CNT" counters (cls2_*, req_*, txn_*, ...)
// Phase 5.2.2 (docs/52): the load port is the operand feeder rtl/mx/mx_feed.v (parameters NP, BW, PF, BWR, TOPO, DENSE;
// the defaults are the phase-5.1 slice port and give the same cycles). The sequencer sends beats over valid / ready
// ports: an A row in ceil(K / BW) beats, up to PF B rows per beat. Plusargs: +ldord (0 A then B, 1 B then A, 2 both as
// soon as their context is free), +ldskip (do not hold a port with a B beat the feeder cannot take yet), +ldpol=3
// (oldest request first), +srcmb / +srclat / +srcp (operand source: payload bytes per cycle x 1000, start-up latency
// per block, probability of a valid cycle in 1/16), +uncon (with -DUNCON: whole blocks written into the buffers in one
// cycle through the hierarchy, the reference without a feeder). +prof=2 adds columns to .txn and .cx.
// A cycle is identified by the number of rising clock edges since the end of reset; an event at cycle c happened in the
// clock cycle that ended at edge c.
module tb_mxs;
  timeunit 1ns; timeprecision 1ps;
  parameter R = 8, C = 8, KMAX = 16, RW = 4, CW = 4, KW = 5;
  parameter OVL = 0;
  parameter F = 4, FW = 3;                 // drain_fwd FIFO rows
  parameter TW = 10;
  parameter NOP = 300, NJ = 300;           // operand blocks per kind, jobs
  // operand feeder (phase 5.2.2, rtl/mx/mx_feed.v); the defaults are the phase-5.1 slice port
  parameter NP = 1;                        // physical load ports
  parameter BW = 0;                        // 16-bit elements per beat (0: max(KMAX, C), every A row is one beat)
  parameter PF = 1;                        // B rows per beat, at most
  parameter BWR = 1;                       // B rows written per cycle into a buffer
  parameter TOPO = 0;                      // 0 one shared port, 1 an A port and a B port, 2 one port per partition
  parameter DENSE = 0;                     // B rows packed without padding
  localparam LD = (KMAX > C) ? KMAX : C;
  localparam H = R / 2;
  localparam NCX = (OVL == 2) ? 2 : 1;     // operand contexts the sequencer may use
  localparam BWE = (BW == 0) ? LD : BW;
  localparam AWE = (BWE < KMAX) ? BWE : KMAX;
  localparam SWW = (KMAX / AWE > 1) ? $clog2(KMAX / AWE) : 1;
  localparam PWW = $clog2(PF + 1);
  localparam NAWW = (TOPO == 2) ? 2 : 1;
  localparam NU = (TOPO == 2) ? 2 : 1;
  // banked L0 (phase 5.2.3): L0NB = 0 keeps the ideal source of phase 5.2.2
  parameter L0NB = 0, L0WB = 8, L0DEPTH = 64, L0RLAT = 1, L0TP = 1, L0MAP = 0, L0RB = 6, L0ARB = 0, L0ACC = 1, L0FIX = 0, L0MASKG = 1, L0RDW = 0;
  parameter WBK = 0;                       // 1: the result rows are written into L0 by rtl/l0/l0_wback.v (phase 5.2.4a); 0: an ideal sink takes them
  parameter NCB = 1, CARB = 0;             // converter banks and shared-bank arbitration of the engine (phase 5.2.4c); two banks use the result FIFO's dual push
  parameter DMA = 0;                       // 1: the operand blocks are brought into L0 by rtl/l0/l0_dma.v, executing a transfer schedule (phase 5.2.4b); needs WBK
  parameter NDO = 512, NDW = 32768;        // transfers and words of a DMA schedule
  parameter GVU = 0;                       // 1: the synthetic vector-unit memory client rtl/l0/l0_vsyn.v reads and writes L0, executing an operation list (phase 5.2.4d); needs WBK
  parameter L0RARB = 0;                    // read / read arbitration of the banks: 0 alternate, 1 the feeder's readers first, 2 the vector-unit client first, 3 the feeder first with a bound (L0RBND cycles) on the client's wait
  parameter L0RBND = 8;
  parameter INGQ = 0, INGNI = 16;          // DMA ingress buffer rtl/l0/l0_ingress.v of INGQ words between the refill link and the DMA (phase 5.2.4e.1); 0: the abstract link of phase 5.2.4b / e (credit, no buffer RTL); INGNI: words of its input port
  parameter L0WBND = 0;                    // L0WARB = 4 (priority levels, phase 5.2.4e.1): the bound on a write client's wait, 0 = none
  parameter NGO = 1024, NGW = 4096;        // operations of a vector-unit list, words of an operation at most
  parameter L0WL = 1, L0WARB = 0, L0WFIX = 0;      // write lanes per client without writeback, write / write arbitration, fixed write-lane wiring
  parameter NSE = 16384;                   // schedule entries (beats of all operand blocks)
  localparam L0NBE = (L0NB == 0) ? 1 : L0NB;
  localparam BUSB = BWE * 2;
  localparam L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1);
  localparam L0AWD = (L0NBE * L0DEPTH > 1) ? $clog2(L0NBE * L0DEPTH) : 1;
  localparam L0TGW = (L0RB > 1) ? $clog2(L0RB) : 1;
  localparam L0NWW = $clog2(L0NL + 1), L0SHW = (L0WB > 1) ? $clog2(L0WB) : 1, L0NBW = $clog2(BUSB + 1);
  localparam MW = 4 + KW + SWW + (KW + 1) + PWW + 3;      // beat header carried through the reader: kind, buf, ctx, first, idx, seg, cnt, rows, partition, stream
  // ---------------------------------------------------------------- DUT
  logic clk = 0, rst_n = 0;
  always #1 clk = ~clk;
  // the load ports: driven by the sequencer (ideal source) or, with L0NB != 0, by the L0 readers
  logic [NP-1:0] s_ld_valid = 0, s_ld_kind = 0, s_ld_buf = 0, s_ld_ctx = 0, s_ld_first = 0;
  logic [NP*KW-1:0] s_ld_idx = 0; logic [NP*SWW-1:0] s_ld_seg = 0; logic [NP*(KW+1)-1:0] s_ld_cnt = 0; logic [NP*PWW-1:0] s_ld_rows = 0;
  logic [NP*BWE*16-1:0] s_ld_data = 0;
  wire [NP-1:0] ld_valid, ld_kind, ld_buf, ld_ctx, ld_first;
  wire [NP*KW-1:0] ld_idx; wire [NP*SWW-1:0] ld_seg; wire [NP*(KW+1)-1:0] ld_cnt; wire [NP*PWW-1:0] ld_rows;
  wire [NP*BWE*16-1:0] ld_data;
  // banked L0 between the sequencer and the feeder (phase 5.2.3, rtl/l0): beat descriptors in, beats out
  logic [NP-1:0] d_valid = 0; logic [NP*L0NWW-1:0] d_nw = 0; logic [NP*L0NL*L0AWD-1:0] d_addr = 0; logic [NP*L0SHW-1:0] d_shift = 0;
  logic [NP*L0NBW-1:0] d_nbytes = 0; logic [NP*MW-1:0] d_meta = 0;
  wire [NP-1:0] d_ready, d_rdy_nxt, rd_stall; wire [NP*(L0TGW+1)-1:0] rd_slots; wire [NP*MW-1:0] o_meta;
  wire [NP*L0NL-1:0] rq_valid, rq_grant, rs_valid; wire [L0NBE-1:0] b_rd, b_wr, b_conf;
  // write clients of L0: with WBK the result writer (client 0) and the background writer (client 1), otherwise the background writer alone
  localparam L0NWL = (WBK != 0) ? ((C*4 + L0WB - 1) / L0WB) : L0WL, L0NWC = ((WBK != 0) ? 2 : 1) + ((DMA != 0) ? 1 : 0) + ((GVU != 0) ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG, BGX = (L0NWC - 1) * L0NWL;
  localparam DMX = L0NWL, DCW = $clog2(L0NWL + 1);        // write clients in priority order: result writer, DMA, vector-unit client, background writer
  localparam GVX = L0NWL * ((DMA != 0) ? 2 : 1), L0NRC = NP + ((GVU != 0) ? 1 : 0), GVW = $clog2(((L0NL > L0NWL) ? L0NL : L0NWL) + 1);      // read clients: the feeder's readers, then the vector-unit client
  wire [NP*L0NL*L0AWD-1:0] mq_addr;
  wire [L0NL-1:0] gq_valid, gq_grant, gs_valid; wire [L0NL*L0AWD-1:0] gq_addr; wire [L0NL*L0WB*8-1:0] gs_data;
  wire [L0NWL-1:0] gv_valid; wire [L0NWL*L0AWD-1:0] gv_addr; wire [L0NWL*L0WB*8-1:0] gv_data; wire [L0NWL*L0MKW-1:0] gv_mask;
  logic gt_valid = 0; logic [3:0] gt_op = 0; logic [3*L0AWD-1:0] gt_base = 0; logic [15:0] gt_words = 0; logic [11:0] gt_glg = 0; logic [23:0] gt_g0 = 0; wire gt_ready, gv_done, gv_busy, gv_stall, gv_sdesc, gv_sstep;
  longint dq_max = 0, dq_sum = 0;
  // priority-level write arbitration (L0WARB = 4): levels of the result writer, the DMA, a critical and an independent vector-unit operation (+prw, +pdm, +pgc, +pgi); the background writer is last
  int o_prw = 0, o_pdm = 1, o_pgc = 2, o_pgi = 2; logic [L0NWC*2-1:0] wr_pri; wire [L0NBE*8-1:0] w_age; wire gv_crit; logic gt_crit = 0; int go_crit [NGO];
  always_comb begin
    wr_pri = '1;
    if (WBK != 0) wr_pri[1:0] = 2'(o_prw);
    if (WBK != 0 && DMA != 0) wr_pri[3:2] = 2'(o_pdm);
    if (GVU != 0) wr_pri[(GVX / L0NWL)*2 +: 2] = gv_crit ? 2'(o_pgc) : 2'(o_pgi);
  end
  int bw_age [64][4]; longint n_ww_hist [4][9], n_ww_sum [4]; int ww_max [4]; int n_crit_ops = 0;
  // the physical refill link and the ingress buffer (INGQ != 0): +lkmode 1 steady ready / valid, 2 available o_lkon of every o_lkper cycles, 3 bursty production into an upstream queue with credits;
  // +lkpw physical width in words per cycle; +lkburst words produced per cycle of a burst (mode 3); +lkuq upstream queue in words; +lkcl credit return latency; +lkover: the sender offers more than the width (a misbehaving sender)
  localparam IGW = $clog2(INGNI + 1), IGC = (INGQ > 0) ? $clog2(INGQ + 1) : 1;
  int o_lkmode = 1, o_lkpw = 4, o_lkper = 64, o_lkon = 16, o_lkburst = 4, o_lkuq = 64, o_lkcl = 0, o_lkover = 0;
  logic [IGW-1:0] ig_count = 0; logic [INGNI*L0WB*8-1:0] ig_data = 0; wire [IGW-1:0] ig_take; wire [IGC-1:0] ig_free, ig_level; wire [DCW-1:0] ig_ocount; wire [L0NWL*L0WB*8-1:0] ig_odata;
  wire [DCW-1:0] dq_count; wire [L0NWL*L0WB*8-1:0] dq_data;
  int lk_sent = 0, lk_prod = 0, lk_uq = 0, lk_cred = 0, lk_uq_max = 0; int lk_ret [0:63];
  longint n_lk_off = 0, n_lk_acc = 0, n_lk_full = 0, n_lk_empty = 0, n_lk_bp = 0, n_lk_cstarve = 0, n_lk_pstall = 0, n_lk_lvl = 0, n_lk_starve = 0, n_lk_hist [6]; int lk_lvl_max = 0;
  int o_wurg = (F + 1) / 2, o_dmaper = 0, o_dmaon = 1;      // FIFO-aware write arbitration: the result writer is first from this many rows in the result FIFO on; a bursty DMA link: credit only in the first o_dmaon of every o_dmaper cycles, at the same average rate
  wire wr_urg;
  wire [31:0] gv_chk; wire [L0TGW:0] gv_slots; logic [GVW-1:0] gcfg_vl = 1; logic [7:0] gcfg_gap = 0;
  localparam RSW = 8, RNBW = $clog2(C*4 + 1);
  logic [L0NWL-1:0] bg_valid = 0; logic [L0NWL*L0AWD-1:0] bg_addr = 0; logic [L0NWL*L0WB*8-1:0] bg_data = 0; logic [L0NWL*L0MKW-1:0] bg_mask = 0;
  wire [L0NWL-1:0] rw_valid; wire [L0NWL*L0AWD-1:0] rw_addr; wire [L0NWL*L0WB*8-1:0] rw_data; wire [L0NWL*L0MKW-1:0] rw_mask;
  wire [L0NWX-1:0] wr_valid, wr_ready; wire [L0NWX*L0AWD-1:0] wr_addr; wire [L0NWX*L0WB*8-1:0] wr_data; wire [L0NWX*L0MKW-1:0] wr_mask; wire [L0NBE-1:0] b_wwc;
  logic [1:0] wd_valid = 0; logic [2*L0AWD-1:0] wd_base = 0; logic [2*RSW-1:0] wd_stride = 0; logic [2*RNBW-1:0] wd_nbytes = 0; wire [1:0] wd_ready;
  wire wk_ready, wk_cvalid, wk_cpart, wk_rc, wk_busy; logic [1:0] cfg_bf = 0;
  wire [L0NWL-1:0] dm_valid; wire [L0NWL*L0AWD-1:0] dm_addr; wire [L0NWL*L0WB*8-1:0] dm_data; wire [L0NWL*L0MKW-1:0] dm_mask;
  logic dt_valid = 0; logic [L0AWD-1:0] dt_base = 0; logic [15:0] dt_words = 0; logic [3:0] dt_glg = 0; logic [7:0] dt_g0 = 0; wire dt_ready;
  logic [DCW-1:0] ds_count = 0; logic [L0NWL*L0WB*8-1:0] ds_data = 0; wire [DCW-1:0] ds_take; wire dm_done, dm_busy;
  logic [L0WB*8-1:0] l0img [0:L0NBE*L0DEPTH-1];          // the L0 contents the bench expects (preload image, then every accepted write)
  bit img_loaded = 0, check_go = 0; int l0_err [0:L0NBE-1];
  wire [NP-1:0] ld_ready; wire [NU-1:0] b_pend, b_rdy_nxt;
  wire [NAWW-1:0] wa_valid, wa_ctx, wa_first; wire [NAWW*RW-1:0] wa_row; wire [NAWW*SWW-1:0] wa_seg; wire [NAWW*(KW+1)-1:0] wa_cnt; wire [NAWW*AWE*16-1:0] wa_data;
  wire [2*BWR-1:0] wb_valid, wb_ctx, wb_first; wire [2*BWR*KW-1:0] wb_k; wire [2*BWR*C*16-1:0] wb_data;
  logic mode_req = 0; logic [1:0] start = 0; logic shared_b1 = 0;
  logic [RW:0] m0 = 0, m1 = 0; logic [KW:0] k0 = 0, k1 = 0; logic [CW:0] n0 = 0, n1 = 0;
  logic [1:0] a_ctx = 0, b_ctx = 0; logic [TW-1:0] tag0 = 0, tag1 = 0;
  wire [1:0] ready, busy, done, out_valid, out_ready; wire mode; logic [1:0] stall = 0;
  wire [RW-1:0] out_row; wire [C*32-1:0] out_data; wire out_last; wire [TW-1:0] out_tag; wire [3:0] a_use, b_use;
  wire [RW-1:0] out1_row; wire [C*32-1:0] out1_data; wire out1_last; wire [TW-1:0] out1_tag;
  wire p_v [0:R-1][0:C-1]; wire [R-1:0] p_f; wire [1:0] p_en, p_want, p_pend; wire [R-1:0] p_own; wire p_sh1; wire [1:0] p_conf, p_launch;
  genvar gi, gj;
  generate
`ifdef MXS
    if (OVL != 0) begin : g_dut
      mx_feed #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NP(NP), .BW(BWE), .PF(PF), .BWR(BWR), .TOPO(TOPO), .DENSE(DENSE), .AW(AWE), .SW(SWW),
                .PW(PWW), .NAW(NAWW), .NU(NU)) feed (.*);
      mx_stream #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NC(NCX), .TW(TW), .AW(AWE), .NAW(NAWW), .NBW(BWR), .SW(SWW), .NCB(NCB), .CARB(CARB)) dut (.*);
      assign p_en = dut.en; assign p_want = dut.want; assign p_pend = dut.pv; assign p_own = dut.own; assign p_sh1 = 1'b0;
      assign p_conf = dut.conflict; assign p_launch = dut.launch;
      for (gi = 0; gi < R; gi = gi + 1) begin : g_r
        assign p_f[gi] = dut.f_h[gi][0];
        for (gj = 0; gj < C; gj = gj + 1) begin : g_c assign p_v[gi][gj] = dut.v_h[gi][gj]; end
      end
    end
`else
    if (OVL == 0) begin : g_dut
      mx_engine #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW)) dut (.clk(clk), .rst_n(rst_n), .ld_valid(ld_valid[0]),
        .ld_sel(ld_kind[0] ? (ld_buf[0] ? 2'd2 : 2'd1) : 2'd0), .ld_first(ld_first[0] && ld_kind[0]), .ld_idx(ld_idx[KW-1:0]), .ld_cnt(ld_cnt[KW:0]), .ld_data(ld_data[LD*16-1:0]), .mode_req(mode_req), .start(start), .shared_b1(shared_b1),
        .m0(m0), .k0(k0), .n0(n0), .m1(m1), .k1(k1), .n1(n1), .ready(ready), .busy(busy), .done(done), .mode(mode), .stall(stall),
        .out_valid(out_valid), .out_ready(out_ready), .out_row(out_row), .out_data(out_data), .out_last(out_last));
      assign out_tag = '0; assign a_use = '0; assign b_use = '0; assign out1_row = out_row; assign out1_data = out_data; assign out1_last = out_last; assign out1_tag = '0;
      assign ld_ready = '1; assign b_pend = '0; assign b_rdy_nxt = '1; assign wa_valid = '0; assign wb_valid = '0;      // the baseline engine has the slice port itself
      assign p_en = dut.en; assign p_want = dut.want; assign p_pend = 2'b00; assign p_own = '0; assign p_sh1 = dut.sh1;
      assign p_conf = 2'b00; assign p_launch = 2'b00;
      for (gi = 0; gi < R; gi = gi + 1) begin : g_r
        assign p_f[gi] = dut.f_h[gi][0];
        for (gj = 0; gj < C; gj = gj + 1) begin : g_c assign p_v[gi][gj] = dut.v_h[gi][gj]; end
      end
    end
`endif
  endgenerate
  generate
    if (L0NB != 0) begin : g_l0
      wire [NP*L0NL*L0AWD-1:0] rq_addr; wire [NP*L0NL*L0TGW-1:0] rq_tag, rs_tag; wire [NP*L0NL*L0WB*8-1:0] rs_data;
      wire [L0NRC*L0NL-1:0] xq_valid, xq_grant, xs_valid; wire [L0NRC*L0NL*L0AWD-1:0] xq_addr; wire [L0NRC*L0NL*L0TGW-1:0] xq_tag, xs_tag; wire [L0NRC*L0NL*L0WB*8-1:0] xs_data;
      l0_banked #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .RLAT(L0RLAT), .TP(L0TP), .MAP(L0MAP), .NRC(L0NRC), .NL(L0NL), .TGW(L0TGW), .MASKG(L0MASKG), .RDW(L0RDW),
                  .ARB(L0ARB), .ACC(L0ACC), .FIXED(L0FIX), .NWC(L0NWC), .NWL(L0NWL), .WARB(L0WARB), .WFIX(L0WFIX), .RARB(L0RARB), .RBND(L0RBND), .WBND(L0WBND)) u_l0 (.clk(clk), .rst_n(rst_n), .wr_urg(wr_urg), .wr_pri(wr_pri), .w_age(w_age),
        .rq_valid(xq_valid), .rq_addr(xq_addr), .rq_tag(xq_tag), .rq_grant(xq_grant), .rs_valid(xs_valid), .rs_tag(xs_tag), .rs_data(xs_data),
        .wr_valid(wr_valid), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .wr_ready(wr_ready), .b_rd(b_rd), .b_wr(b_wr), .b_conf(b_conf), .b_wwc(b_wwc));
      assign mq_addr = rq_addr; assign rq_grant = xq_grant[NP*L0NL-1:0]; assign rs_valid = xs_valid[NP*L0NL-1:0]; assign rs_tag = xs_tag[NP*L0NL*L0TGW-1:0]; assign rs_data = xs_data[NP*L0NL*L0WB*8-1:0];
      if (GVU != 0) begin : g_gv                // the synthetic vector-unit client: the last read client; its write lanes are a write client of their own
        wire [L0NL*L0TGW-1:0] gq_tag;
        l0_vsyn #(.NB(L0NB), .WB(L0WB), .AWD(L0AWD), .NL(L0NL), .NWL(L0NWL), .RB(L0RB), .TGW(L0TGW), .DQ(2), .LW(16), .MASKG(L0MASKG)) u_gv (.clk(clk), .rst_n(rst_n), .cfg_vl(gcfg_vl), .cfg_gap(gcfg_gap),
          .t_valid(gt_valid), .t_ready(gt_ready), .t_op(gt_op), .t_base(gt_base), .t_words(gt_words), .t_glg(gt_glg), .t_g0(gt_g0), .t_crit(gt_crit), .crit(gv_crit),
          .rq_valid(gq_valid), .rq_addr(gq_addr), .rq_tag(gq_tag), .rq_grant(gq_grant), .rs_valid(gs_valid), .rs_tag(xs_tag[NP*L0NL*L0TGW +: L0NL*L0TGW]), .rs_data(gs_data),
          .w_valid(gv_valid), .w_addr(gv_addr), .w_data(gv_data), .w_mask(gv_mask), .w_grant(wr_ready[GVX +: L0NWL]), .d_valid(gv_done), .busy(gv_busy), .chk(gv_chk),
          .rd_slots(gv_slots), .rd_stall(gv_stall), .s_desc(gv_sdesc), .s_step(gv_sstep));
        assign xq_valid = {gq_valid, rq_valid}; assign xq_addr = {gq_addr, rq_addr}; assign xq_tag = {gq_tag, rq_tag};
        assign gq_grant = xq_grant[NP*L0NL +: L0NL]; assign gs_valid = xs_valid[NP*L0NL +: L0NL]; assign gs_data = xs_data[NP*L0NL*L0WB*8 +: L0NL*L0WB*8];
      end else begin : g_nogv
        assign xq_valid = rq_valid; assign xq_addr = rq_addr; assign xq_tag = rq_tag;
        assign gq_valid = '0; assign gq_addr = '0; assign gq_grant = '0; assign gs_valid = '0; assign gs_data = '0; assign gv_valid = '0; assign gv_addr = '0; assign gv_data = '0; assign gv_mask = '0;
        assign gt_ready = 1'b1; assign gv_done = 1'b0; assign gv_busy = 1'b0; assign gv_stall = 1'b0; assign gv_sdesc = 1'b0; assign gv_sstep = 1'b0; assign gv_chk = '0; assign gv_slots = '0; assign gv_crit = 1'b0;
      end
      for (gi = 0; gi < NP; gi = gi + 1) begin : g_rd
        wire [MW-1:0] om;
        l0_reader #(.NL(L0NL), .WB(L0WB), .AWD(L0AWD), .BUSB(BUSB), .RB(L0RB), .TGW(L0TGW), .MW(MW), .SHW(L0SHW), .NBW(L0NBW), .NWW(L0NWW)) u_rd (.clk(clk), .rst_n(rst_n),
          .d_valid(d_valid[gi]), .d_ready(d_ready[gi]), .d_ready_nxt(d_rdy_nxt[gi]), .d_nw(d_nw[gi*L0NWW +: L0NWW]), .d_addr(d_addr[gi*L0NL*L0AWD +: L0NL*L0AWD]), .d_shift(d_shift[gi*L0SHW +: L0SHW]),
          .d_nbytes(d_nbytes[gi*L0NBW +: L0NBW]), .d_meta(d_meta[gi*MW +: MW]),
          .rq_valid(rq_valid[gi*L0NL +: L0NL]), .rq_addr(rq_addr[gi*L0NL*L0AWD +: L0NL*L0AWD]), .rq_tag(rq_tag[gi*L0NL*L0TGW +: L0NL*L0TGW]), .rq_grant(rq_grant[gi*L0NL +: L0NL]),
          .rs_valid(rs_valid[gi*L0NL +: L0NL]), .rs_tag(rs_tag[gi*L0NL*L0TGW +: L0NL*L0TGW]), .rs_data(rs_data[gi*L0NL*L0WB*8 +: L0NL*L0WB*8]),
          .o_valid(ld_valid[gi]), .o_ready(ld_ready[gi]), .o_data(ld_data[gi*BWE*16 +: BWE*16]), .o_meta(om), .slots_used(rd_slots[gi*(L0TGW+1) +: (L0TGW+1)]), .stall(rd_stall[gi]));
        assign o_meta[gi*MW +: MW] = om;
        assign ld_kind[gi] = om[0]; assign ld_buf[gi] = om[1]; assign ld_ctx[gi] = om[2]; assign ld_first[gi] = om[3];
        assign ld_idx[gi*KW +: KW] = om[4 +: KW]; assign ld_seg[gi*SWW +: SWW] = om[4+KW +: SWW]; assign ld_cnt[gi*(KW+1) +: (KW+1)] = om[4+KW+SWW +: (KW+1)];
        assign ld_rows[gi*PWW +: PWW] = om[4+KW+SWW+KW+1 +: PWW];
      end
      for (gi = 0; gi < L0NB; gi = gi + 1) begin : g_img            // preload and final comparison of bank gi with the image
        initial begin
          wait (img_loaded);
          for (int x = 0; x < L0DEPTH; x++) u_l0.g_bank[gi].u.mem[x] = l0img[(L0MAP == 0) ? (x * L0NB + gi) : (gi * L0DEPTH + x)];
        end
        always @(posedge check_go) begin
          l0_err[gi] = 0;
          for (int x = 0; x < L0DEPTH; x++) if (u_l0.g_bank[gi].u.mem[x] !== l0img[(L0MAP == 0) ? (x * L0NB + gi) : (gi * L0DEPTH + x)]) l0_err[gi]++;
        end
      end
    end else begin : g_src
      assign ld_valid = s_ld_valid; assign ld_kind = s_ld_kind; assign ld_buf = s_ld_buf; assign ld_ctx = s_ld_ctx; assign ld_first = s_ld_first;
      assign ld_idx = s_ld_idx; assign ld_seg = s_ld_seg; assign ld_cnt = s_ld_cnt; assign ld_rows = s_ld_rows; assign ld_data = s_ld_data;
      assign d_ready = '1; assign d_rdy_nxt = '1; assign rd_stall = '0; assign rd_slots = '0; assign o_meta = '0; assign rq_valid = '0; assign rq_grant = '0; assign rs_valid = '0;
      assign b_rd = '0; assign b_wr = '0; assign b_conf = '0; assign wr_ready = '0; assign b_wwc = '0; assign mq_addr = '0;
      assign gq_valid = '0; assign gq_addr = '0; assign gq_grant = '0; assign gs_valid = '0; assign gs_data = '0; assign gv_valid = '0; assign gv_addr = '0; assign gv_data = '0; assign gv_mask = '0;
      assign gt_ready = 1'b1; assign gv_done = 1'b0; assign gv_busy = 1'b0; assign gv_stall = 1'b0; assign gv_sdesc = 1'b0; assign gv_sstep = 1'b0; assign gv_chk = '0; assign gv_slots = '0; assign gv_crit = 1'b0; assign w_age = '0;
    end
    if (WBK != 0) begin : g_wb
      l0_wback #(.C(C), .NB(L0NB), .WB(L0WB), .AWD(L0AWD), .MASKG(L0MASKG), .DQ(4), .SW(RSW)) u_wb (.clk(clk), .rst_n(rst_n), .cfg_bf16(cfg_bf), .cfg_glg(4'(o_resglg)), .cfg_g0(8'(o_resg0)),
        .t_valid(wd_valid), .t_ready(wd_ready), .t_base(wd_base), .t_stride(wd_stride), .t_nbytes(wd_nbytes),
        .r_valid(l0_valid), .r_ready(wk_ready), .r_part(o_part), .r_last(o_last), .r_data(o_data),
        .w_valid(rw_valid), .w_addr(rw_addr), .w_data(rw_data), .w_mask(rw_mask), .w_grant(wr_ready[L0NWL-1:0]),
        .c_valid(wk_cvalid), .c_part(wk_cpart), .rc_valid(wk_rc), .busy(wk_busy));
      if (DMA != 0) begin : g_dma
        l0_dma #(.NB(L0NB), .WB(L0WB), .AWD(L0AWD), .NWL(L0NWL), .DQ(2), .LW(16), .MASKG(L0MASKG)) u_dma (.clk(clk), .rst_n(rst_n),
          .t_valid(dt_valid), .t_ready(dt_ready), .t_base(dt_base), .t_words(dt_words), .t_glg(dt_glg), .t_g0(dt_g0), .s_count(dq_count), .s_data(dq_data), .s_take(ds_take),
          .w_valid(dm_valid), .w_addr(dm_addr), .w_data(dm_data), .w_mask(dm_mask), .w_grant(wr_ready[DMX +: L0NWL]), .d_valid(dm_done), .busy(dm_busy));
        if (GVU != 0) begin : g_w assign wr_valid = {bg_valid, gv_valid, dm_valid, rw_valid}; assign wr_addr = {bg_addr, gv_addr, dm_addr, rw_addr}; assign wr_data = {bg_data, gv_data, dm_data, rw_data}; assign wr_mask = {bg_mask, gv_mask, dm_mask, rw_mask}; end
        else begin : g_w assign wr_valid = {bg_valid, dm_valid, rw_valid}; assign wr_addr = {bg_addr, dm_addr, rw_addr}; assign wr_data = {bg_data, dm_data, rw_data}; assign wr_mask = {bg_mask, dm_mask, rw_mask}; end
      end else begin : g_nodma
        if (GVU != 0) begin : g_w assign wr_valid = {bg_valid, gv_valid, rw_valid}; assign wr_addr = {bg_addr, gv_addr, rw_addr}; assign wr_data = {bg_data, gv_data, rw_data}; assign wr_mask = {bg_mask, gv_mask, rw_mask}; end
        else begin : g_w assign wr_valid = {bg_valid, rw_valid}; assign wr_addr = {bg_addr, rw_addr}; assign wr_data = {bg_data, rw_data}; assign wr_mask = {bg_mask, rw_mask}; end
        assign dm_valid = '0; assign dm_addr = '0; assign dm_data = '0; assign dm_mask = '0; assign dt_ready = 1'b1; assign ds_take = '0; assign dm_done = 1'b0; assign dm_busy = 1'b0;
      end
    end else begin : g_nowb
      assign dm_valid = '0; assign dm_addr = '0; assign dm_data = '0; assign dm_mask = '0; assign dt_ready = 1'b1; assign ds_take = '0; assign dm_done = 1'b0; assign dm_busy = 1'b0;
      assign wr_valid = bg_valid; assign wr_addr = bg_addr; assign wr_data = bg_data; assign wr_mask = bg_mask;
      assign rw_valid = '0; assign rw_addr = '0; assign rw_data = '0; assign rw_mask = '0;
      assign wd_ready = 2'b11; assign wk_ready = 1'b1; assign wk_cvalid = 1'b0; assign wk_cpart = 1'b0; assign wk_rc = 1'b0; assign wk_busy = 1'b0;
    end
  endgenerate
  logic sink_ready = 1;
  assign wr_urg = (WBK != 0) && (int'(f_level) >= o_wurg);
  generate
    if (INGQ != 0 && DMA != 0) begin : g_ing
      l0_ingress #(.WB(L0WB), .QW(INGQ), .NI(INGNI), .NO(L0NWL)) u_ing (.clk(clk), .rst_n(rst_n), .cfg_pw(IGW'(o_lkpw)), .i_count(ig_count), .i_data(ig_data), .i_take(ig_take), .free(ig_free),
        .o_count(ig_ocount), .o_data(ig_odata), .o_take(ds_take), .level(ig_level));
      assign dq_count = (int'(ig_ocount) < o_dmalanes) ? ig_ocount : DCW'(o_dmalanes); assign dq_data = ig_odata;
    end else begin : g_noing
      assign dq_count = ds_count; assign dq_data = ds_data; assign ig_take = '0; assign ig_free = '0; assign ig_level = '0; assign ig_ocount = '0; assign ig_odata = '0;
    end
  endgenerate
  wire l0_rdy = (WBK != 0) ? wk_ready : sink_ready;              // what takes a result row: the result writer or the sink
  wire dn_rdy = (WBK != 0) ? (!l0_valid || wk_ready) : sink_ready;
  wire l0_valid, gvu_valid, o_part, o_last; wire [RW-1:0] o_row; wire [C*32-1:0] o_data; wire [FW:0] f_level;
  drain_fwd #(.C(C), .F(F), .FW(FW), .RW(RW), .DP((NCB == 2) ? 1 : 0)) u_fwd (.clk(clk), .rst_n(rst_n), .in_valid(out_valid), .in_ready(out_ready),
    .in0_row(out_row), .in1_row(out1_row), .in_last({out1_last, out_last}), .in0_data(out_data), .in1_data(out1_data),
    .cfg_op(4'b0), .cfg_bf16(cfg_bf), .cfg_fwd(2'b0), .l0_valid(l0_valid), .l0_ready(l0_rdy), .gvu_valid(gvu_valid), .gvu_ready(1'b1),
    .out_part(o_part), .out_row(o_row), .out_last(o_last), .out_data(o_data), .level(f_level));
  // ---------------------------------------------------------------- workload
  logic [15:0] opA [0:NOP-1][0:R-1][0:KMAX-1];
  logic [15:0] opB [0:NOP-1][0:KMAX-1][0:C-1];
  logic [31:0] expv [0:NJ-1][0:R-1][0:C-1];
  int j_seg [NJ], j_part [NJ], j_full [NJ], j_sh [NJ], j_m [NJ], j_k [NJ], j_n [NJ], j_a [NJ], j_b [NJ], j_arr [NJ];
  int nj = 0;
  int pl [2][NJ]; int pc [2];
  // ---------------------------------------------------------------- run options
  string vecfile, outpfx;
  int o_ldgap = 0, o_sinkmode = 0, o_sinkn = 2, o_sinkp = 12, o_seed = 1, o_stall = 0, o_cyc = 0, o_rst = 0, o_maxcyc = 20_000_000, o_ldpol = 2;
  int o_ldord = 0, o_ldskip = 0, o_srcmb = 0, o_srclat = 0, o_srcp = 16, o_uncon = 0;
  // background writer of L0: bytes per cycle x 1000, 0 sequential / 1 irregular addresses, words per burst, first bank and number of banks it writes, first index and index span of its region
  int o_wrmb = 0, o_wrmode = 0, o_wrburst = 1, o_wrboff = 0, o_wrgroup = 0, o_wrbase = 0, o_wrspan = 1, o_wrmask = 0;
  // DMA schedule (+dmafile): transfers in order; a transfer may start when the tile `pre` has been accepted (-1: at once); `init`: the block is in L0 at the start
  int o_dmamb = 0, o_dmalanes = 1, o_dmacap = 0; string dmafile; int fdx;
  int do_kind [NDO], do_blk [NDO], do_slot [NDO], do_base [NDO], do_words [NDO], do_pre [NDO], do_glg [NDO], do_g0 [NDO], do_init [NDO], do_off [NDO], do_pay [NDO], do_rem [NDO], do_elig [NDO], do_push [NDO], do_first [NDO], do_wait [NDO], do_lim [NDO];
  int ndo = 0, dpush = 0, dcur = 0, dsp = 0, dend = 0, dwtot = 0; longint dcredit = 0; bit dt_prev = 0;
  logic [L0WB*8-1:0] ddw [0:NDW-1]; logic [L0WB*8-1:0] dexp [int];
  bit resA [NOP], resB [NOP], acc_t [NJ]; int slot_kind [256], slot_blk [256];
  longint n_dm_words = 0, n_dm_wait = 0, n_dm_lim = 0, n_dm_noreg = 0, n_dm_busy = 0, n_dm_pay = 0, n_dm_ops = 0, n_wdma [2], res_bytes = 0, res_sum = 0, res_max = 0, res_init = 0, n_dm_take = 0;
  // vector-unit operation list (+gvufile): operations in order; an operation may start when tile `pre` is complete (-1: at once) and not before cycle `at`; `loop`: the list repeats while tiles are outstanding
  int o_gvuvl = 1, o_gvugap = 0; string gvufile; int fgx;
  int go_op [NGO], go_s0 [NGO], go_s1 [NGO], go_d [NGO], go_words [NGO], go_glg [NGO][3], go_g0 [NGO][3], go_pre [NGO], go_at [NGO], go_elig [NGO], go_push [NGO], go_first [NGO], go_rw [NGO], go_ww [NGO];
  int ngo = 0, gpush = 0, gcur = 0, g_loop = 0; bit gt_prev = 0, g_open = 0; int gv_need [NJ];
  int gs_idx [2][int], gd_idx [int]; logic [L0WB*8-1:0] g_rv [2][NGW]; int g_rgot [2][NGW], g_wgot [NGW]; logic [31:0] g_xchk = 0;
  logic [L0WB*8-1:0] g_pipe [16][4]; bit g_pv [16][4];
  longint n_gv_rd = 0, n_gv_wr = 0, n_gv_rwait = 0, n_gv_wwait = 0, n_gv_busy = 0, n_gv_ops = 0, n_gv_desc = 0, n_gv_step = 0, n_gv_stall = 0, n_gv_slots = 0, n_gv_lat = 0, n_gv_back = 0, n_gv_brd [64], n_gv_bwr [64], n_rdrd = 0, n_wgv [2];
  int gv_lat_max = 0, gv_last = 0, n_hazard = 0;
  int o_cvpol = 0, o_cvgap = 0; int cv_l [2], cv_t [2], cv_m [2], cv_pend [2], cv_nt [2], cv_nm [2]; int cv_debt = 0; int cv_iv [2]; longint n_cvw [2];      // contention-aware issue of SPLIT tiles: predicted launch and drain windows per partition
  int o_resglg = 0, o_resg0 = 0;            // the result space of the result writer: log2 of its banks, its first bank
  int o_wrlanes = 1, o_resbf = 0;           // words per cycle of the background writer (at most the lanes of a write client); results converted to BF16
  string schedfile, imgfile, resfile;
  int rs_base [NJ], rs_stride [NJ], rs_nb [NJ]; int depA [NOP], depB [NOP];      // result destination per tile; the tile that produces an operand block (-1: none)
  int wrow_tg = -1, wrow_idx = 0, wrow_p = 0, wrow_cyc = 0, wrow_wait = 0, wrow_base = 0, wrow_nb = 0, wrow_id = 0; int wrow_got [64]; logic [L0NWL*L0WB*8-1:0] wrow_bytes = '0;
  int bgv [64], bg_n [64], bg_cyc [64], bg_wait [64]; int fwx; int wtx_id = 0;
  longint n_wk_rows = 0, n_wk_words = 0, n_wk_pay = 0, n_wk_wait = 0, n_wk_busy = 0, n_wk_blk = 0, n_wk_hold = 0, n_wk_exp = 0, n_bg_pay = 0, n_wdep [2]; longint n_bank_ww [64]; int wk_wait_max = 0;
  int sch_nw [NSE], sch_shift [NSE], sch_nb [NSE], sch_addr [NSE][L0NL]; int sbaseA [NOP], sbaseB [NOP]; int nse = 0;
  // beats on their way through a reader, per port (descriptor issued, beat not yet handed to the feeder)
  int bq [2][64][16]; int bq_w [2], bq_r [2];
  int sout [2][3];                           // per stream: descriptors issued whose beat has not arrived
  longint wcredit = 0; int wr_n = 0, wr_left = 0; logic [31:0] wrnd = 32'hC0FF_EE11;
  longint n_bank_rd [64], n_bank_wr [64], n_bank_conf [64], n_rd_stall [2], n_rd_slots [2], n_desc [2], n_wr_words = 0, n_wr_wait = 0, n_wl0 [2];
  int rd_slots_max [2];
  logic [31:0] rnd = 32'h1234_5678;
  function automatic logic [31:0] nxt(input logic [31:0] x); nxt = {x[30:0], x[31] ^ x[21] ^ x[1] ^ x[0]}; endfunction
  // ---------------------------------------------------------------- sequencer state
  localparam D_NEXT = 0, D_LOAD = 2, D_ISSUE = 6, D_DONE = 7;
  localparam A_NONE = 0, A_NOJOB = 1, A_WAITSEG = 2, A_ARR = 3, A_WAITCTX = 4, A_LOAD = 5, A_PORT = 6, A_GAP = 7, A_ISSUE = 8, A_SRC = 9, A_RDY = 10, A_LAND = 11, A_L0 = 12, A_DEP = 13, A_DMA = 14, A_CVW = 15;
  localparam S_OFF = 0, S_LOAD = 2, S_DONE = 3;
  int dstate [2], dj [2], dpos [2], darr [2], dac [2], dbc [2], dact [2], dbbuf [2];
  bit dlda [2], dldb [2], dissued [2];                    // this job loaded its A / B block (otherwise reused)
  bit pla [2], plb [2], astart [2];          // the A / B block of the tile has its context (found or claimed); the A load has begun
  // operand streams of the tile being loaded: 0 A, 1 the A rows of the lower half over the second partition-local port (FULL mode, TOPO 2), 2 B
  int sst [2][3], scur [2][3], send [2][3], sseg [2][3], splc [2][3];
  int rqf [2][3], wport [2][3], wgap [2][3], wsrc [2][3], wrdy [2][3];     // the pending beat of a stream: first request, cycles waited per reason
  int bland [2];                             // cycles until the staged rows of this tile's B block are all in the buffer
  int plc [2][2], plk [2][2];                // [buffer][ctx]: the same countdown for the block (the other partition may wait for it), and the block
  int outst [2][2];                          // [buffer][ctx]: B rows accepted on a port and not yet written into the buffer (checker)
  int po [2], gapc [2], hold_p [2], hold_s [2];           // per port: partition with a beat in the cycle being scheduled, gap counter, stream holding valid against ready
  bit src_v [2]; longint credit = 0;         // operand source: valid this cycle (per port), rate limiter in 1/1000 byte
  int seg_cur = 0;
  int clA [2][2];                            // [half][ctx]: claimed by partition + 1 (0: free)
  int clB [2][2];                            // [buffer][ctx]: mask of claiming partitions
  int cA [2][2], cAfull [2], cB [2][2], ldB [2][2];     // operand block held (-1: none); block being loaded into a B context
  bit grA [2][2], grB [2][2];                // one-cycle grace after a start was accepted (the engine's use bit rises one cycle later)
  bit ldrr = 0; int ldown = -1; int ldlast = 1;           // ldown: partition in the middle of a tile's load; ldlast: last partition that loaded a tile
  // what the sequencer put on the ports for the cycle being scheduled (read by the profiler one edge later)
  bit cyc_L [2]; int cyc_accb [2][3], cyc_txn [2][3]; int cyc_phys = 0;
  bit q_v [2], q_hold [2]; int q_part [2], q_kind [2], q_bytes [2], q_tile [2], q_ctx [2], q_rows [2];
  // ---------------------------------------------------------------- checker / profiler state
  int cyc = 0, errors = 0;
  int af [2][4*NJ]; int af_w [2], af_r [2];  // accepted jobs per partition, in order
  int rows_out [NJ], rows_wb [NJ]; bit complete [NJ]; int ncomplete = 0, ndone = 0;
  int sq_tag [2][256], sq_row [2][256]; int sq_w [2], sq_r [2];
  int dq [2][4*NJ]; int dq_w [2], dq_r [2];
  int sh_tag [R][C]; int rowtag [R]; int rowptr [R][2]; int rowmacs [R]; bit rows_live [R];
  longint t_macs [NJ]; int t_col0 [NJ];
  int cls [2]; int cls_prev [2];
  longint n_cls [2][14]; longint n_flag [16];
  longint n_L = 0, n_C = 0, n_D = 0, n_W = 0, n_LC = 0, n_CD = 0, n_LCD = 0, n_LD = 0; longint n_Cp [2], n_Dp [2], n_CDp [2], n_Lp [2], n_LCp [2], n_LCDp [2], n_CDx [2], n_LCDx [2];
  longint macs_tot [2]; int mac_max = 0; longint fifo_sum = 0; int fifo_max = 0; longint acc_sum [2]; int acc_max [2]; longint op_sum = 0; int op_max = 0;
  longint by_ld = 0, by_reuse = 0, by_acc = 0, by_res = 0; int by_ld_peak = 0, by_res_peak = 0;
  int first_cyc = -1, last_cyc = 0; int nresets = 0;
  int fev, fcy; string cxh = "";
  // ---------------------------------------------------------------- phase 5.2.1 profiling (+prof=1)
  int o_prof = 0; int ftx, fcx; int txn_id = 0;
  int rq_kind [2], rq_bytes [2];             // this cycle's request (0 none, 1 A, 2 B)
  int cls2 [2]; longint n_cls2 [2][19];
  longint n_beats [2], n_pphys [2], n_ppay [2], n_phold [2], n_awr = 0, n_brow = 0, n_stage [2], n_wsrc [2], n_wrdy [2], n_wland [2];
  longint n_reqc [2][3], n_reqb [2][3], n_accb [2][3], n_txn [2][3], n_wport [2], n_wgap [2], n_frz_conf [2], n_frz [2], n_starve [2];
  longint n_ffull = 0, n_fempty = 0, n_ov = 0, n_ovr = 0, n_wbv = 0, n_sinkr = 0, n_ctxfull = 0, n_ctxempty = 0;
  int mt_id [16], mt_ct [16], mt_pt [16], mt_n; int rdy_rows [2];
  string CLS2 [19] = '{"COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_MEMORY_PORT", "WAIT_ACC_CONTEXT", "WAIT_ACC_ROW", "WAIT_RESULT_FIFO",
                       "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT", "MODE_TRANSITION", "DEPENDENCY", "INJECTED_STALL", "OTHER", "WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE", "WAIT_L0_RESPONSE", "WAIT_DMA"};
  function automatic int refine(input int c, input int p);
    case (c)
      4: refine = (dact[p] == A_GAP) ? 5 : (dact[p] == A_SRC) ? 15 : (dact[p] == A_RDY || dact[p] == A_LAND) ? 16 : (dact[p] == A_L0) ? 17 : (dact[p] == A_DMA) ? 18 : 4;
      5: refine = (OVL != 0 && p_conf[p]) ? 7 : 6;
      6: refine = 8;   7: refine = 9;   8: refine = 10;  9: refine = 11;
      10: refine = 5;  11: refine = 12; 12: refine = 13; 13: refine = 14;
      default: refine = c;
    endcase
  endfunction
  string CLS [14] = '{"COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_ACC_CONTEXT", "WAIT_OUTPUT_BUFFER", "DOWNSTREAM_BACKPRESSURE",
                      "PARTITION_CONFLICT", "MODE_SWITCH", "MEMORY_PORT", "DEPENDENCY", "INJECTED_STALL", "OTHER"};
  string FLG [13] = '{"load_port_busy", "out_fifo_full", "sink_not_ready", "ext_stall_p0", "ext_stall_p1", "converter_contention", "frozen_p0", "frozen_p1",
                      "staged_p0", "staged_p1", "no_operand_ctx_p0", "no_operand_ctx_p1", "load_throttled"};

  function automatic void ev(input string name, input int tile, input int part, input string buffer, input int res, input string reason, input longint arg);
    $fdisplay(fev, "%0d,%s,%0d,%0d,%s,%s,%0d,%s,%0d", cyc, name, tile, part, (tile >= 0) ? (j_full[tile] ? "FULL" : "SPLIT") : "", buffer, res, reason, arg);
  endfunction
  function automatic void evd(input string name, input int tile, input int part, input string buffer, input int res);
    $fdisplay(fev, "%0d,%s,%0d,%0d,%s,%s,%0d,,0", cyc + 1, name, tile, part, j_full[tile] ? "FULL" : "SPLIT", buffer, res);
  endfunction
  function automatic bit bbusy_half(input int h); bbusy_half = mode ? busy[h] : busy[0]; endfunction
  function automatic bit useA(input int h, input int c);
    if (c >= NCX) return 1;
    if (OVL == 0) return bbusy_half(h) || grA[h][c];
    return a_use[2*h + c] || grA[h][c];
  endfunction
  function automatic bit useB(input int b, input int c);
    if (c >= NCX) return 1;
    if (OVL == 0) return ((b == 0) ? (busy[0] || (busy[1] && p_sh1)) : (busy[1] && !p_sh1)) || grB[b][c];
    return b_use[2*b + c] || grB[b][c];
  endfunction
  function automatic int blocker(input int p);
    if (p_want[p]) begin
      if (out_valid[p] && out_ready[p]) return 5;
      if (out_valid[p]) return dn_rdy ? 6 : 7;
      return 8;
    end
    return 5;
  endfunction

  task automatic load_vec;
    int fd, code, id, mm, kk, nn, tg, rw; string cmd; logic [15:0] dv; logic [31:0] yv;
    fd = $fopen(vecfile, "r");
    if (fd == 0) begin $display("cannot open %s", vecfile); $finish; end
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "A") begin
        code = $fscanf(fd, "%d %d %d", id, mm, kk);
        for (int i = 0; i < mm; i++) for (int k = 0; k < kk; k++) begin code = $fscanf(fd, "%h", dv); opA[id][i][k] = dv; end
      end else if (cmd == "B") begin
        code = $fscanf(fd, "%d %d %d", id, kk, nn);
        for (int k = 0; k < kk; k++) for (int j = 0; j < nn; j++) begin code = $fscanf(fd, "%h", dv); opB[id][k][j] = dv; end
      end else if (cmd == "J") begin
        code = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d", tg, j_seg[nj], j_part[nj], j_full[nj], j_sh[nj], j_m[nj], j_k[nj], j_n[nj], j_a[nj], j_b[nj], j_arr[nj]);
        if (tg != nj) begin $display("ERROR: job tags must be consecutive"); errors++; end
        pl[j_part[nj]][pc[j_part[nj]]] = nj; pc[j_part[nj]]++; nj++;
      end else if (cmd == "E") begin
        code = $fscanf(fd, "%d %d", tg, rw);
        for (int j = 0; j < j_n[tg]; j++) begin code = $fscanf(fd, "%h", yv); expv[tg][rw][j] = yv; end
      end
    end
    $fclose(fd);
  endtask

  task automatic load_l0;
    int fd, code, blk, beat, nw, sh, nb, ad; string cmd, kind; logic [L0WB*8-1:0] wv;
    if (OVL == 0 || o_uncon != 0 || PF != BWR) begin $display("ERROR: the banked L0 needs the streaming engine and a feeder without staging"); $display("RESULT: FAIL"); $finish; end
    for (int i = 0; i < NOP; i++) begin sbaseA[i] = -1; sbaseB[i] = -1; end
    for (int i = 0; i < L0NB * L0DEPTH; i++) l0img[i] = '0;
    if (!$value$plusargs("sched=%s", schedfile) || !$value$plusargs("l0img=%s", imgfile)) begin $display("ERROR: +sched and +l0img are required"); $display("RESULT: FAIL"); $finish; end
    fd = $fopen(schedfile, "r");
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      code = $fscanf(fd, "%s %d %d %d %d %d", kind, blk, beat, nw, sh, nb);
      if (beat == 0) begin if (kind == "A") sbaseA[blk] = nse; else sbaseB[blk] = nse; end
      sch_nw[nse] = nw; sch_shift[nse] = sh; sch_nb[nse] = nb;
      for (int w = 0; w < nw; w++) begin code = $fscanf(fd, "%d", ad); if (w < L0NL) sch_addr[nse][w] = ad; end
      if (nw > L0NL) begin $display("ERROR: schedule beat with %0d words, the reader has %0d lanes", nw, L0NL); errors++; end
      nse++;
    end
    $fclose(fd);
    fd = $fopen(imgfile, "r");
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      code = $fscanf(fd, "%d %h", ad, wv);
      l0img[ad] = wv;
    end
    $fclose(fd);
    if (WBK != 0) begin                        // where every tile's result rows go, and which operand blocks are another tile's result
      if (!$value$plusargs("resmap=%s", resfile)) begin $display("ERROR: +resmap is required with result writeback"); $display("RESULT: FAIL"); $finish; end
      for (int t = 0; t < NJ; t++) rs_nb[t] = 0;
      fd = $fopen(resfile, "r");
      while (!$feof(fd)) begin
        code = $fscanf(fd, "%s", cmd);
        if (code != 1) break;
        if (cmd == "R") begin code = $fscanf(fd, "%d %d %d %d", blk, ad, sh, nb); rs_base[blk] = ad; rs_stride[blk] = sh; rs_nb[blk] = nb; end
        else begin code = $fscanf(fd, "%s %d %d", kind, blk, ad); if (kind == "A") depA[blk] = ad; else depB[blk] = ad; end
      end
      $fclose(fd);
      for (int t = 0; t < nj; t++) if (rs_nb[t] != ((o_resbf != 0) ? 2 : 4) * j_n[t] || rs_stride[t] < (rs_nb[t] + L0WB - 1) / L0WB) begin
        errors++; if (errors < 20) $display("ERROR: tile %0d: result destination of %0d bytes per row, stride %0d words", t, rs_nb[t], rs_stride[t]);
      end
    end
    img_loaded = 1;
  endtask
  function automatic logic [31:0] tb_bf16(input logic [31:0] x);      // as the result path's conversion: round to nearest even, canonical NaN
    logic [16:0] r;
    if (x[30:23] == 8'hFF && x[22:0] != 23'd0) return 32'h0000_7FC0;
    r = {1'b0, x[31:16]} + ((x[15] && (x[14:0] != 15'd0 || x[16])) ? 17'd1 : 17'd0);
    return {16'd0, r[15:0]};
  endfunction
  function automatic int gphys(input int u, input int g, input int o); gphys = (u >> g) * L0NB + o + (u & ((1 << g) - 1)); endfunction
  task automatic load_dma;
    int fd, code, id; string cmd; logic [L0WB*8-1:0] wv;
    if (!$value$plusargs("dmafile=%s", dmafile)) begin $display("ERROR: +dmafile is required with DMA"); $display("RESULT: FAIL"); $finish; end
    for (int i = 0; i < 256; i++) begin slot_kind[i] = -1; slot_blk[i] = -1; end
    fd = $fopen(dmafile, "r");
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "O") begin
        code = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d", id, do_kind[ndo], do_blk[ndo], do_slot[ndo], do_base[ndo], do_words[ndo], do_pre[ndo], do_glg[ndo], do_g0[ndo], do_init[ndo], do_pay[ndo]);
        do_off[ndo] = dwtot; do_elig[ndo] = -1; do_push[ndo] = -1; do_first[ndo] = -1; do_wait[ndo] = 0; do_lim[ndo] = 0; do_rem[ndo] = 0;
        if (do_init[ndo] != 0) begin                 // in L0 at the start (the image has it)
          if (do_kind[ndo] == 0) resA[do_blk[ndo]] = 1; else resB[do_blk[ndo]] = 1;
          slot_kind[do_slot[ndo]] = do_kind[ndo]; slot_blk[do_slot[ndo]] = do_blk[ndo]; res_bytes += do_words[ndo] * L0WB; res_init += do_words[ndo] * L0WB;
        end
        ndo++;
      end else begin code = $fscanf(fd, "%h", wv); ddw[dwtot] = wv; dwtot++; end
    end
    $fclose(fd);
    while (dpush < ndo && do_init[dpush] != 0) dpush++;
    dcur = dpush;
  endtask
  function automatic int wmaxage;                 // the longest current wait of a write client at a bank
    wmaxage = 0;
    for (int b = 0; b < L0NB; b++) for (int c = 0; c < L0NWC; c++) if (bw_age[b][c] > wmaxage) wmaxage = bw_age[b][c];
  endfunction
  task automatic load_gvu;
    int fd, code, id; string cmd;
    if (!$value$plusargs("gvufile=%s", gvufile)) begin $display("ERROR: +gvufile is required with the vector-unit client"); $display("RESULT: FAIL"); $finish; end
    fd = $fopen(gvufile, "r");
    while (!$feof(fd)) begin
      code = $fscanf(fd, "%s", cmd);
      if (code != 1) break;
      if (cmd == "G") begin
go_crit[ngo] = 0;
        code = $fscanf(fd, "%d %d %d %d %d %d %d %d %d %d %d %d %d %d %d", id, go_op[ngo], go_s0[ngo], go_s1[ngo], go_d[ngo], go_words[ngo], go_glg[ngo][0], go_glg[ngo][1], go_glg[ngo][2], go_g0[ngo][0], go_g0[ngo][1], go_g0[ngo][2], go_pre[ngo], go_at[ngo], go_crit[ngo]);
        if (go_words[ngo] > NGW || go_words[ngo] < 1) begin $display("ERROR: vector-unit operation %0d has %0d words", ngo, go_words[ngo]); $display("RESULT: FAIL"); $finish; end
        ngo++;
      end else if (cmd == "D") begin automatic int x; code = $fscanf(fd, "%d %d", id, x); gv_need[id] = x; end
      else if (cmd == "L") code = $fscanf(fd, "%d", g_loop);
    end
    $fclose(fd);
  endtask
  function automatic logic [L0WB*8-1:0] g_fill(input int a, input bit fn);
    automatic logic [15:0] av = 16'(a) & 16'((1 << L0AWD) - 1);
    for (int b = 0; b < L0WB; b++) g_fill[b*8 +: 8] = (av[7:0] ^ av[15:8]) + 8'(b) * 8'd29 + {8{fn}};
  endfunction
  function automatic logic [31:0] g_fold(input logic [L0WB*8-1:0] w); g_fold = 0; for (int m = 0; m < L0WB / 4; m++) g_fold ^= w[m*32 +: 32]; endfunction
  function automatic logic [L0WB*8-1:0] g_exp(input int o, input int i);      // what the operation writes into its word i: the function of the values that were read
    automatic bit r0 = go_op[o][0], r1 = go_op[o][1], fn = go_op[o][3];
    return (r0 && r1) ? (g_rv[0][i] ^ g_rv[1][i]) : (r0 || r1) ? (fn ? ~g_rv[r1 ? 1 : 0][i] : g_rv[r1 ? 1 : 0][i]) : g_fill(go_d[o] + i, fn);
  endfunction
  task automatic gv_begin(input int o);      // operation o becomes the one in progress: the words it may read and write
    gs_idx[0].delete(); gs_idx[1].delete(); gd_idx.delete();
    for (int i = 0; i < go_words[o]; i++) begin
      if (go_op[o][0]) gs_idx[0][gphys(go_s0[o] + i, go_glg[o][0], go_g0[o][0])] = i;
      if (go_op[o][1]) gs_idx[1][gphys(go_s1[o] + i, go_glg[o][1], go_g0[o][1])] = i;
      if (go_op[o][2]) gd_idx[gphys(go_d[o] + i, go_glg[o][2], go_g0[o][2])] = i;
      g_rgot[0][i] = 0; g_rgot[1][i] = 0; g_wgot[i] = 0;
    end
    g_open = 1; go_first[o] = -1; go_rw[o] = 0; go_ww[o] = 0;
  endtask
  function automatic bit opnd_ok(input int p, input int j);       // the tile's operand blocks are in L0 or already in an operand context
    automatic int a = j_a[j], b = j_b[j], bb = (p == 1 && !j_sh[j]) ? 1 : 0;
    automatic bit ia = j_full[j] ? (cAfull[0] == a || cAfull[1] == a) : (cA[p][0] == a || cA[p][1] == a);
    automatic bit ib = (cB[bb][0] == b || cB[bb][1] == b || ldB[bb][0] == b || ldB[bb][1] == b);
    return (resA[a] || ia) && (resB[b] || ib);
  endfunction
  function automatic int rphys(input int u); rphys = (u >> o_resglg) * L0NB + o_resg0 + (u & ((1 << o_resglg) - 1)); endfunction      // logical word of the result space -> word address
  function automatic logic [31:0] resv(input int tg, input int rw, input int j); resv = (o_resbf != 0) ? tb_bf16(expv[tg][rw][j]) : expv[tg][rw][j]; endfunction
  task automatic tile_complete(input int tg, input int p);
    if (complete[tg]) begin errors++; $display("ERROR: tile %0d completed twice", tg); end
    complete[tg] = 1; ncomplete++; last_cyc = cyc;
    if (t_macs[tg] != longint'(j_m[tg]) * j_k[tg] * j_n[tg]) begin errors++; $display("ERROR: tile %0d: %0d useful products, expected %0d", tg, t_macs[tg], j_m[tg] * j_k[tg] * j_n[tg]); end
    ev("complete", tg, p, "", 0, "", t_macs[tg]);
  endtask

  task automatic seq_init;
    for (int p = 0; p < 2; p++) begin
      dstate[p] = D_NEXT; dact[p] = A_NONE; darr[p] = -1; dissued[p] = 0;
      dpos[p] = 0;
      while (dpos[p] < pc[p] && complete[pl[p][dpos[p]]]) dpos[p]++;
      af_r[p] = af_w[p]; sq_r[p] = sq_w[p]; dq_r[p] = dq_w[p];
      for (int c = 0; c < 2; c++) begin
        clA[p][c] = 0; clB[p][c] = 0; cA[p][c] = -1; cB[p][c] = -1; ldB[p][c] = -1; grA[p][c] = 0; grB[p][c] = 0; plc[p][c] = 0; plk[p][c] = -1; outst[p][c] = 0;
      end
      cAfull[p] = -1; cls_prev[p] = -1;
      pla[p] = 0; plb[p] = 0; astart[p] = 0; bland[p] = 0;
      for (int t = 0; t < 3; t++) begin sst[p][t] = S_OFF; scur[p][t] = 0; send[p][t] = 0; sseg[p][t] = 0; splc[p][t] = 0; rqf[p][t] = -1; wport[p][t] = 0; wgap[p][t] = 0; wsrc[p][t] = 0; wrdy[p][t] = 0; end
      po[p] = -1; gapc[p] = 0; hold_p[p] = -1; hold_s[p] = 0; src_v[p] = 1; q_v[p] = 0; q_hold[p] = 0; cyc_L[p] = 0;
      for (int k = 0; k < 3; k++) begin cyc_accb[p][k] = 0; cyc_txn[p][k] = 0; sout[p][k] = 0; end
      bq_w[p] = 0; bq_r[p] = 0;
    end
    seg_cur = 1 << 30;
    for (int p = 0; p < 2; p++) if (dpos[p] < pc[p] && j_seg[pl[p][dpos[p]]] < seg_cur) seg_cur = j_seg[pl[p][dpos[p]]];
    for (int i = 0; i < R; i++) begin
      rows_live[i] = 0; rowmacs[i] = 0; rowtag[i] = -1; rowptr[i][0] = af_w[0]; rowptr[i][1] = af_w[1];
      for (int j = 0; j < C; j++) sh_tag[i][j] = -1;
    end
    for (int t = 0; t < nj; t++) if (!complete[t]) begin rows_out[t] = 0; rows_wb[t] = 0; t_macs[t] = 0; t_col0[t] = 0; end
    ldown = -1; ldlast = 1; credit = 0; cyc_phys = 0;
    for (int p = 0; p < 2; p++) begin rq_kind[p] = 0; rq_bytes[p] = 0; end
  endtask

  // ---------------------------------------------------------------- operand delivery (the sequencer's side of the feeder)
  function automatic int port_of(input int p, input int t, input int j);       // the port that carries stream t of partition p
    if (TOPO == 1) return (t == 2) ? 1 : 0;
    if (TOPO == 2) return (t == 2) ? dbbuf[p] : (t == 1) ? 1 : (j_full[j] ? 0 : p);
    return 0;
  endfunction
  function automatic int brows(input int j);                                   // B rows per beat for this tile
    int r;
    r = BWE / ((DENSE != 0) ? j_n[j] : C);
    if (r > PF) r = PF;
    if (r > BWR) r -= r % BWR;
    return r;
  endfunction
  function automatic int rank(input int a);   // which stream's condition is reported as the partition's activity of the cycle
    case (a) A_LOAD: return 6; A_PORT: return 5; A_GAP: return 4; A_SRC: return 3; A_RDY: return 2; default: return 0; endcase
  endfunction
  function automatic int oldest(input int p);
    int o; o = 1 << 30;
    for (int t = 0; t < 3; t++) if (dstate[p] == D_LOAD && sst[p][t] == S_LOAD && rqf[p][t] >= 0 && rqf[p][t] < o) o = rqf[p][t];
    return o;
  endfunction
`ifdef UNCON
  function automatic logic [18:0] prep_tb(input logic [15:0] x);                // as `prep` in the engine
    logic [7:0] e; logic [6:0] fr; logic nan, inf;
    e = x[14:7]; fr = x[6:0];
    nan = (e == 8'hFF) && (fr != 7'd0); inf = (e == 8'hFF) && (fr == 7'd0);
    return (nan || inf) ? {x[15], 8'd0, 8'd1, nan, inf} : {x[15], (e != 8'd0), fr, (e == 8'd0) ? 8'd1 : e, 2'b00};
  endfunction
  // the reference without a feeder: a whole block appears in the buffer in one cycle (not implementable; it removes operand delivery from the schedule)
  task automatic backdoor(input int p, input int t, input int j);
    logic [18:0] v; logic [7:0] mx; int prow;
    if (t != 2) begin
      for (int i = scur[p][t]; i < send[p][t]; i++) begin
        prow = ((!j_full[j] && p == 1) ? H : 0) + i; mx = 8'd1;
        for (int k = 0; k < KMAX; k++) begin
          v = prep_tb((k < j_k[j]) ? opA[j_a[j]][i][k] : 16'h0);
          g_dut.dut.bufA[(dac[p]*R + prow)*KMAX + k] <= v;
          if (k < j_k[j] && v[9:2] > mx) mx = v[9:2];
        end
        g_dut.dut.ea_max[dac[p]*R + prow] <= mx;
      end
    end else begin
      for (int c = 0; c < C; c++) begin
        mx = 8'd1;
        for (int k = 0; k < j_k[j]; k++) begin
          v = prep_tb((c < j_n[j]) ? opB[j_b[j]][k][c] : 16'h0);
          if (dbbuf[p] == 0) g_dut.dut.bufB0[(dbc[p]*KMAX + k)*C + c] <= v; else g_dut.dut.bufB1[(dbc[p]*KMAX + k)*C + c] <= v;
          if (v[9:2] > mx) mx = v[9:2];
        end
        if (dbbuf[p] == 0) g_dut.dut.eb_max0[dbc[p]*C + c] <= mx; else g_dut.dut.eb_max1[dbc[p]*C + c] <= mx;
      end
    end
  endtask
`endif
  // the beat on port q: an A segment (cnt elements of the row scur, segment sseg) or `rows` B rows from k = scur
  task automatic drive(input int p, input int t, input int q, input int rows, input int cnt);
    int j, slot;
    j = dj[p];
    s_ld_valid[q] <= 1'b1; s_ld_data[q*BWE*16 +: BWE*16] <= '0; s_ld_rows[q*PWW +: PWW] <= PWW'(rows); s_ld_cnt[q*(KW+1) +: (KW+1)] <= (KW+1)'(cnt);
    if (t != 2) begin
      s_ld_kind[q] <= 1'b0; s_ld_buf[q] <= 1'b0; s_ld_ctx[q] <= dac[p][0]; s_ld_first[q] <= (sseg[p][t] == 0);
      s_ld_idx[q*KW +: KW] <= KW'(((!j_full[j] && p == 1) ? H : 0) + scur[p][t]); s_ld_seg[q*SWW +: SWW] <= SWW'(sseg[p][t]);
      for (int e = 0; e < cnt; e++) s_ld_data[(q*BWE + e)*16 +: 16] <= opA[j_a[j]][scur[p][t]][sseg[p][t]*AWE + e];
    end else begin
      slot = (DENSE != 0) ? j_n[j] : C;
      s_ld_kind[q] <= 1'b1; s_ld_buf[q] <= (dbbuf[p] != 0); s_ld_ctx[q] <= dbc[p][0]; s_ld_first[q] <= (scur[p][t] == 0);
      s_ld_idx[q*KW +: KW] <= KW'(scur[p][t]); s_ld_seg[q*SWW +: SWW] <= '0;
      for (int r = 0; r < rows; r++) for (int jj = 0; jj < j_n[j]; jj++) s_ld_data[(q*BWE + r*slot + jj)*16 +: 16] <= opB[j_b[j]][scur[p][t] + r][jj];
    end
  endtask
  // put the next beat of stream t of partition p on its port if the port, the operand source and the feeder allow it; st = the partition's activity so far
  task automatic serve(input int p, input int t, inout int st);
    int j, q, bb, nb, rows, cnt, land; bit isb;
    if (sst[p][t] != S_LOAD) return;
    j = dj[p]; isb = (t == 2); q = port_of(p, t, j); bb = dbbuf[p];
    if (isb) begin rows = (o_uncon != 0) ? (j_k[j] - scur[p][t]) : ((brows(j) < j_k[j] - scur[p][t]) ? brows(j) : (j_k[j] - scur[p][t])); cnt = j_n[j]; nb = 2 * cnt * rows; end
    else if (o_uncon != 0) begin rows = send[p][t] - scur[p][t]; cnt = j_k[j]; nb = 2 * cnt * rows; end
    else begin rows = 1; cnt = j_k[j] - sseg[p][t] * AWE; if (cnt > AWE) cnt = AWE; nb = 2 * cnt; end
    if (L0NB != 0) begin                         // the beat is requested from L0: a descriptor to the port's reader, the data arrives later
      int e, x;
      if (po[q] == p) return;
      if (rq_kind[p] == 0) begin rq_kind[p] = isb ? 2 : 1; rq_bytes[p] = nb; end
      if (rqf[p][t] < 0) rqf[p][t] = cyc + 1;
      if (po[q] >= 0) begin wport[p][t]++; if (rank(A_PORT) > rank(st)) st = A_PORT; return; end
      if (gapc[q] != 0) begin wgap[p][t]++; if (rank(A_GAP) > rank(st)) st = A_GAP; return; end
      if (!d_rdy_nxt[q]) begin wsrc[p][t]++; if (rank(A_SRC) > rank(st)) st = A_SRC; return; end       // every assembly slot of the reader is taken
      po[q] = p; gapc[q] = o_ldgap + 1;
      if (DMA != 0 && !(isb ? resB[j_b[j]] : resA[j_a[j]])) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: tile %0d reads operand block %s%0d, which is not in L0", cyc, j, isb ? "B" : "A", isb ? j_b[j] : j_a[j]); end
      e = isb ? (sbaseB[j_b[j]] + scur[p][t] / brows(j)) : (sbaseA[j_a[j]] + scur[p][t] * ((j_k[j] + AWE - 1) / AWE) + sseg[p][t]);
      if ((isb ? sbaseB[j_b[j]] : sbaseA[j_a[j]]) < 0 || sch_nb[e] != (isb ? 2 * C * rows : nb)) begin
        errors++; if (errors < 20) $display("ERROR: cycle %0d: the schedule has no matching beat for tile %0d operand %s (entry %0d: %0d bytes, expected %0d)", cyc, j, isb ? "B" : "A", e, sch_nb[e], isb ? 2 * C * rows : nb);
      end
      d_valid[q] <= 1'b1; d_nw[q*L0NWW +: L0NWW] <= L0NWW'(sch_nw[e]); d_shift[q*L0SHW +: L0SHW] <= L0SHW'(sch_shift[e]); d_nbytes[q*L0NBW +: L0NBW] <= L0NBW'(sch_nb[e]);
      for (int w = 0; w < L0NL; w++) d_addr[(q*L0NL + w)*L0AWD +: L0AWD] <= L0AWD'(sch_addr[e][w]);
      d_meta[q*MW +: MW] <= MW'({2'(t), 1'(p), PWW'(rows), (KW+1)'(cnt), SWW'(isb ? 0 : sseg[p][t]), KW'(isb ? scur[p][t] : (((!j_full[j] && p == 1) ? H : 0) + scur[p][t])),
                                 1'(isb ? (scur[p][t] == 0) : (sseg[p][t] == 0)), 1'(isb ? dbc[p][0] : dac[p][0]), 1'(isb && bb != 0), 1'(isb)});
      x = bq_w[q] % 64;
      bq[q][x] = '{p, t, j, int'(isb), isb ? j_b[j] : j_a[j], isb ? dbc[p] : dac[p], scur[p][t], nb, rows, isb ? 0 : sseg[p][t], rqf[p][t], wport[p][t], wgap[p][t], wsrc[p][t], cyc + 1, sch_nw[e]};
      bq_w[q]++; sout[p][t]++; n_desc[q]++;
    end else if (o_uncon == 0) begin
      if (po[q] == p) return;                    // this partition's own beat of this cycle is already on the port
      if (rq_kind[p] == 0) begin rq_kind[p] = isb ? 2 : 1; rq_bytes[p] = nb; end
      if (rqf[p][t] < 0) rqf[p][t] = cyc + 1;
      if (po[q] >= 0 || (hold_p[q] >= 0 && !(hold_p[q] == p && hold_s[q] == t))) begin wport[p][t]++; if (rank(A_PORT) > rank(st)) st = A_PORT; return; end
      if (gapc[q] != 0) begin wgap[p][t]++; if (rank(A_GAP) > rank(st)) st = A_GAP; return; end
      if ((o_srcmb != 0 && credit < 0) || !src_v[q] || cyc + 1 < splc[p][t] + o_srclat) begin wsrc[p][t]++; if (rank(A_SRC) > rank(st)) st = A_SRC; return; end
      if (isb && !b_rdy_nxt[(TOPO == 2) ? bb : 0]) begin                       // rows of an earlier beat are still staged
        wrdy[p][t]++; if (rank(A_RDY) > rank(st)) st = A_RDY;
        if (o_ldskip == 0) begin po[q] = p; hold_p[q] = p; hold_s[q] = t; q_hold[q] = 1; drive(p, t, q, rows, cnt); end      // valid is held until the feeder is ready
        return;
      end
      po[q] = p; gapc[q] = o_ldgap + 1; hold_p[q] = -1;
      if (o_srcmb != 0) credit -= 1000 * nb;
      q_v[q] = 1; q_part[q] = p; q_kind[q] = isb ? 2 : 1; q_bytes[q] = nb; q_tile[q] = j; q_ctx[q] = isb ? dbc[p] : dac[p]; q_rows[q] = rows; cyc_phys += 2 * BWE;
    end else if (rqf[p][t] < 0) rqf[p][t] = cyc + 1;
    if (rank(A_LOAD) > rank(st)) st = A_LOAD;
    ldown = p;
    if (L0NB == 0) begin cyc_L[p] = 1; cyc_accb[p][isb ? 2 : 1] += nb; cyc_txn[p][isb ? 2 : 1]++; end
    if (o_prof != 0 && L0NB == 0) begin     // id,cycle,partition,tile,operand,buffer,block,ctx,index,elements,payload_bytes,interface_bytes,slice_capacity_bytes,first_request_cycle,wait_cycles,wait_port_cycles,wait_gap_cycles
      $fwrite(ftx, "%0d,%0d,%0d,%0d,%s,%s%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", txn_id, cyc + 1, p, j, isb ? "B" : "A",
              isb ? "B" : "A", isb ? ((bb == 0) ? "0" : "1") : "", isb ? j_b[j] : j_a[j], isb ? dbc[p] : dac[p], scur[p][t], nb / 2, nb, 2 * BWE,
              2 * (isb ? C : KMAX), rqf[p][t], cyc + 1 - rqf[p][t], wport[p][t], wgap[p][t]);
      // + port,rows,segment,physical_bytes,beat_capacity_bytes,wait_source_cycles,wait_feeder_cycles
      if (o_prof == 2) $fwrite(ftx, ",%0d,%0d,%0d,%0d,%0d,%0d,%0d", (o_uncon != 0) ? -1 : q, rows, isb ? 0 : sseg[p][t], (o_uncon != 0) ? nb : 2 * BWE,
                               (o_uncon != 0) ? nb : (isb ? 2 * ((DENSE != 0) ? j_n[j] : C) * brows(j) : 2 * AWE), wsrc[p][t], wrdy[p][t]);
      $fwrite(ftx, "\n");
    end
    if (L0NB == 0) txn_id++;
    by_ld += nb; if (nb > by_ld_peak) by_ld_peak = nb;
    if (L0NB != 0) begin end
    else if (o_uncon == 0) drive(p, t, q, rows, cnt);
`ifdef UNCON
    else backdoor(p, t, j);
`endif
    if (!isb) begin
      if (!astart[p]) begin evd("load_start", j, p, "A", dac[p]); astart[p] = 1; end
      if (o_uncon != 0) scur[p][t] = send[p][t];
      else begin sseg[p][t]++; if (sseg[p][t] * AWE >= j_k[j]) begin sseg[p][t] = 0; scur[p][t]++; end end
      if (scur[p][t] == send[p][t]) begin
        sst[p][t] = S_DONE;
        if (L0NB == 0 && sst[p][0] == S_DONE && sst[p][1] == S_DONE) begin
          evd("load_end", j, p, "A", dac[p]);
          if (j_full[j]) cAfull[dac[p]] = j_a[j]; else cA[p][dac[p]] = j_a[j];
        end
      end
    end else begin
      if (scur[p][t] == 0) evd("load_start", j, p, (bb == 0) ? "B0" : "B1", dbc[p]);
      scur[p][t] += rows;
      if (o_uncon == 0 && L0NB == 0) outst[bb][dbc[p]] += rows;
      if (scur[p][t] == j_k[j]) begin
        sst[p][t] = S_DONE;
        if (L0NB == 0) begin
          evd("load_end", j, p, (bb == 0) ? "B0" : "B1", dbc[p]);
          land = (o_uncon != 0) ? 0 : ((rows + BWR - 1) / BWR - 1);                // cycles the last rows spend in the staging register
          if (land == 0) begin cB[bb][dbc[p]] = j_b[j]; ldB[bb][dbc[p]] = -1; end
          else begin plc[bb][dbc[p]] = land; plk[bb][dbc[p]] = j_b[j]; bland[p] = land; end
        end
      end
    end
    rqf[p][t] = -1; wport[p][t] = 0; wgap[p][t] = 0; wsrc[p][t] = 0; wrdy[p][t] = 0;
  endtask
  // find the tile's A block in a context or claim a free context for it (ok = 0: none free)
  task automatic place_a(input int p, input int j, output bit ok);
    int c, found; bit full;
    full = j_full[j] != 0; found = -1; ok = 1;
    for (c = 0; c < NCX; c++) if (full ? (cAfull[c] == j_a[j]) : (cA[p][c] == j_a[j])) found = c;
    if (found >= 0) begin
      dac[p] = found;
      if (full) begin clA[0][found] = p + 1; clA[1][found] = p + 1; end else clA[p][found] = p + 1;
      sst[p][0] = S_DONE; sst[p][1] = S_DONE;
      return;
    end
    for (c = NCX - 1; c >= 0; c--)
      if (full ? (clA[0][c] == 0 && clA[1][c] == 0 && !useA(0, c) && !useA(1, c)) : (clA[p][c] == 0 && !useA(p, c))) found = c;
    if (found < 0) begin ok = 0; return; end
    dac[p] = found; dlda[p] = 1;
    if (full) begin clA[0][found] = p + 1; clA[1][found] = p + 1; cA[0][found] = -1; cA[1][found] = -1; end
    else begin clA[p][found] = p + 1; cA[p][found] = -1; end
    cAfull[found] = -1;
    sst[p][0] = S_LOAD; scur[p][0] = 0; send[p][0] = j_m[j]; sseg[p][0] = 0; splc[p][0] = cyc + 1; sst[p][1] = S_DONE;
    if (TOPO == 2 && full && j_m[j] > H && o_uncon == 0) begin        // the lower half's rows go over the second partition-local port
      send[p][0] = H; sst[p][1] = S_LOAD; scur[p][1] = H; send[p][1] = j_m[j]; sseg[p][1] = 0; splc[p][1] = cyc + 1;
    end
  endtask
  task automatic place_b(input int p, input int j, output bit ok);
    int c, found, bb;
    bb = (p == 1 && !j_sh[j]) ? 1 : 0; dbbuf[p] = bb; found = -1; ok = 1;
    for (c = 0; c < NCX; c++) if (cB[bb][c] == j_b[j]) found = c;
    if (found >= 0) begin dbc[p] = found; clB[bb][found] |= (1 << p); sst[p][2] = S_DONE; return; end
    for (c = 0; c < NCX; c++) if (ldB[bb][c] == j_b[j]) found = c;      // the other partition is loading this block: wait for it
    if (found >= 0) begin ok = 0; return; end
    for (c = NCX - 1; c >= 0; c--) if (clB[bb][c] == 0 && !useB(bb, c)) found = c;
    if (found < 0) begin ok = 0; return; end
    dbc[p] = found; dldb[p] = 1; clB[bb][found] = (1 << p); cB[bb][found] = -1; ldB[bb][found] = j_b[j];
    sst[p][2] = S_LOAD; scur[p][2] = 0; send[p][2] = j_k[j]; sseg[p][2] = 0; splc[p][2] = cyc + 1;
  endtask

  // one sequencer step for partition p; again = 1 if it should be called again in this cycle
  task automatic seq_step(input int p, output bit again);
    int j, bb, st; bit isb, ok;
    again = 0;
    if (dstate[p] == D_DONE) begin dact[p] = A_NOJOB; return; end
    j = dj[p];
    case (dstate[p])
      D_NEXT: begin
        if (dpos[p] == pc[p]) begin dstate[p] = D_DONE; dact[p] = A_NOJOB; return; end
        j = pl[p][dpos[p]];
        if (j_seg[j] != seg_cur) begin dact[p] = A_WAITSEG; return; end
        if ((depA[j_a[j]] >= 0 && !complete[depA[j_a[j]]]) || (depB[j_b[j]] >= 0 && !complete[depB[j_b[j]]])) begin dact[p] = A_DEP; return; end      // an operand is a result not yet committed
        if (GVU != 0 && gv_need[j] >= 0 && gcur <= gv_need[j]) begin dact[p] = A_DEP; n_wgv[p]++; return; end      // an operand is the result of a vector-unit operation that is not done
        if (DMA != 0 && !opnd_ok(p, j)) begin dact[p] = A_DMA; return; end           // an operand block is not in L0 yet
        dj[p] = j; dlda[p] = 0; dldb[p] = 0;
        if (darr[p] < 0) darr[p] = j_arr[j];
        if (darr[p] > 0) begin darr[p]--; dact[p] = A_ARR; return; end
        darr[p] = -1; dstate[p] = D_LOAD; pla[p] = 0; plb[p] = 0; astart[p] = 0; bland[p] = 0;
        for (int t = 0; t < 3; t++) begin sst[p][t] = S_OFF; rqf[p][t] = -1; wport[p][t] = 0; wgap[p][t] = 0; wsrc[p][t] = 0; wrdy[p][t] = 0; end
        begin again = 1; return; end
      end
      D_LOAD: begin                             // contexts for the A and the B block, then their beats; +ldord: one operand after the other, or both at once
        st = -1;
        if (o_ldord == 2) begin
          if (!pla[p]) begin place_a(p, j, ok); pla[p] = ok; end
          if (!plb[p]) begin place_b(p, j, ok); plb[p] = ok; end
          if (!pla[p] || !plb[p]) st = A_WAITCTX;
          serve(p, 2, st); serve(p, 0, st); serve(p, 1, st);
        end else begin
          for (int ph = 0; ph < 2; ph++) begin
            isb = (ph == 0) ? (o_ldord == 1) : (o_ldord != 1);
            if (isb) begin
              if (!plb[p]) begin place_b(p, j, ok); plb[p] = ok; if (!ok) begin dact[p] = A_WAITCTX; return; end end
              serve(p, 2, st);
              if (sst[p][2] != S_DONE) break;
            end else begin
              if (!pla[p]) begin place_a(p, j, ok); pla[p] = ok; if (!ok) begin dact[p] = A_WAITCTX; return; end end
              serve(p, 0, st); serve(p, 1, st);
              if (sst[p][0] != S_DONE || sst[p][1] != S_DONE) break;
            end
          end
        end
        if (st >= 0) dact[p] = st;
        if (pla[p] && plb[p] && sst[p][0] == S_DONE && sst[p][1] == S_DONE && sst[p][2] == S_DONE) begin
          if (bland[p] > 0) begin if (st < 0) dact[p] = A_LAND; return; end      // the staged rows are not in the buffer yet
          if (L0NB != 0 && sout[p][0] + sout[p][1] + sout[p][2] != 0) begin if (st < 0) dact[p] = A_L0; return; end      // beats are still on their way through L0
          dstate[p] = D_ISSUE; again = 1;
        end
        return;
      end
      D_ISSUE: begin
        if (dissued[p] && start[p] && ready[p]) begin         // accepted in the cycle that just ended
          start[p] <= 1'b0; dissued[p] = 0;
          ev("accept", j, p, "", 0, "", 0);
          if (!dlda[p]) by_reuse += 2 * j_m[j] * j_k[j];
          if (!dldb[p]) by_reuse += 2 * j_k[j] * j_n[j];
          af[p][af_w[p]] = j; af_w[p]++; acc_t[j] = 1;
          if (WBK != 0) begin                       // the tile's result destination, queued in the result writer in the order the partition's tiles drain
            if (!wd_ready[p]) begin errors++; $display("ERROR: cycle %0d: the result writer has no room for the destination of tile %0d", cyc, j); end
            wd_valid[p] <= 1'b1; wd_base[p*L0AWD +: L0AWD] <= L0AWD'(rs_base[j]); wd_stride[p*RSW +: RSW] <= RSW'(rs_stride[j]); wd_nbytes[p*RNBW +: RNBW] <= RNBW'(rs_nb[j]);
          end
          bb = dbbuf[p];
          if (OVL != 0 && outst[bb][dbc[p]] != 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: tile %0d accepted while %0d rows of its B block are not in the buffer", cyc, j, outst[bb][dbc[p]]); end
          if (j_full[j]) begin clA[0][dac[p]] = 0; clA[1][dac[p]] = 0; grA[0][dac[p]] = 1; grA[1][dac[p]] = 1; end
          else begin clA[p][dac[p]] = 0; grA[p][dac[p]] = 1; end
          clB[bb][dbc[p]] &= ~(1 << p); grB[bb][dbc[p]] = 1;
          dpos[p]++; dstate[p] = D_NEXT; begin again = 1; return; end
        end
        if (!dissued[p] && o_cvpol != 0 && !j_full[j]) begin        // contention-aware issue: partition 1 holds a tile back while its predicted drain window would overlap one of partition 0's
          automatic int lc, lo, hi, base; automatic bit ov = 0;      // (partition 0's windows repeat one interval after its last observed launch; partition 0 never yields)
          base = (cv_l[p] >= 0) ? cv_l[p] + cv_t[p] * (1 + cv_pend[p]) : 0;
          lc = (cyc + 2 > base) ? cyc + 2 : base;
          lo = lc + j_k[j] + j_n[j]; hi = lo + j_m[j] - 1 + o_cvgap;      // the first row is final k + n cycles after the launch
          if (p == 1 && cv_l[0] >= 0) for (int i = 1; i <= 4; i++) if (cv_l[0] + cv_t[0] * i + cv_m[0] + o_cvgap >= lo && cv_l[0] + cv_t[0] * i + 1 <= hi) ov = 1;
          if (o_cvpol == 2) begin                   // feedback: partition 1 starts its next tile later by the cycles in which both partitions wanted the converter
            ov = 0;
            if (p == 1 && cv_debt > 0 && cv_l[1] >= 0) begin
              if (cyc < cv_l[1] + ((cv_iv[1] > cv_t[1]) ? cv_iv[1] : cv_t[1]) * (1 + cv_pend[1]) + cv_debt + o_cvgap - 2) ov = 1; else cv_debt = 0;      // later than its last interval by the debt
            end
          end
          if (ov) begin dact[p] = A_CVW; return; end
          cv_nt[p] = j_k[j] + j_n[j] - 1; cv_nm[p] = j_m[j]; cv_pend[p] = 1;
        end
        if (ldown == p) begin ldown = -1; ldlast = p; end          // this tile's load is complete
        start[p] <= 1'b1; dissued[p] = 1; mode_req <= (j_full[j] == 0);
        if (p == 0) begin m0 <= (RW+1)'(j_m[j]); k0 <= (KW+1)'(j_k[j]); n0 <= (CW+1)'(j_n[j]); a_ctx[0] <= dac[p][0]; b_ctx[0] <= dbc[p][0]; tag0 <= TW'(j); end
        else begin m1 <= (RW+1)'(j_m[j]); k1 <= (KW+1)'(j_k[j]); n1 <= (CW+1)'(j_n[j]); a_ctx[1] <= dac[p][0]; b_ctx[1] <= dbc[p][0]; tag1 <= TW'(j); shared_b1 <= (j_sh[j] != 0); end
        dact[p] = A_ISSUE; return;
      end
      default: return;
    endcase
  endtask

  // ---------------------------------------------------------------- the clocked bench
  bit running = 0; int rst_hold = 0;
  bit fired [2]; int ftag [2];
  int macs_now [2]; bit wave [2]; int nflag; int occ; int accocc [2];
  always @(posedge clk) begin : bench
    automatic bit again; automatic int guard; automatic int p0; automatic int o0, o1; automatic string cxs;
    automatic int part, lrow, tg, t0, idx, fire_p, ldp, fire_tag; automatic bit xcomp; automatic bit e, isfirst; automatic bit L, Cc, D, Wb;
    if (running) begin
      cyc++;
      // ---------------- 1. what happened in the cycle that just ended: outputs
      if (OVL != 0) for (int i = 0; i < R; i++) if (p_own[i] != rows_live[i]) begin
        errors++; if (errors < 20) $display("ERROR: cycle %0d: ownership bit of row %0d is %0d, the bench's view is %0d", cyc, i, p_own[i], rows_live[i]);
      end
      fire_p = -1; fire_tag = -1; xcomp = 0;
      if (NCB != 2 && &out_valid) begin errors++; $display("ERROR: two streams valid on the shared bus"); end
      fired[0] = 0; fired[1] = 0; ftag[0] = -1; ftag[1] = -1;
      for (int p = 0; p < 2; p++) if (out_valid[p] && out_ready[p]) begin
        automatic logic [RW-1:0] out_row = (p == 1 && NCB == 2) ? tb_mxs.out1_row : tb_mxs.out_row;      // partition 1's own bus with two converter banks
        automatic logic [C*32-1:0] out_data = (p == 1 && NCB == 2) ? tb_mxs.out1_data : tb_mxs.out_data;
        automatic logic out_last = (p == 1 && NCB == 2) ? tb_mxs.out1_last : tb_mxs.out_last;
        automatic logic [TW-1:0] out_tag = (p == 1 && NCB == 2) ? tb_mxs.out1_tag : tb_mxs.out_tag;
        fire_p = p; fired[p] = 1;
        if (af_r[p] == af_w[p]) begin errors++; $display("ERROR: cycle %0d: partition %0d row without a job", cyc, p); end
        else begin
          tg = af[p][af_r[p]]; fire_tag = tg; ftag[p] = tg;
          if (OVL != 0 && int'(out_tag) != tg) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: tile tag %0d, expected %0d", cyc, out_tag, tg); end
          if (int'(out_row) != rows_out[tg]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: tile %0d row order: got %0d expected %0d", cyc, tg, out_row, rows_out[tg]); end
          for (int j = 0; j < C; j++) if (out_data[j*32 +: 32] !== ((j < j_n[tg]) ? expv[tg][out_row][j] : 32'b0)) begin
            errors++;
            if (errors < 20) $display("ERROR: cycle %0d: tile %0d row %0d col %0d: got %08x expected %08x", cyc, tg, out_row, j, out_data[j*32 +: 32], expv[tg][out_row][j]);
          end
          if (out_last != (rows_out[tg] + 1 == j_m[tg])) begin errors++; $display("ERROR: cycle %0d: out_last of tile %0d", cyc, tg); end
          // the physical row must be final and owned by this tile
          idx = ((!j_full[tg] && p == 1) ? H : 0) + rows_out[tg];
          if (rowmacs[idx] != j_k[tg] * j_n[tg] || rowtag[idx] != tg) begin
            errors++; if (errors < 20) $display("ERROR: cycle %0d: tile %0d row %0d drained before it is final (%0d of %0d products, row holds tile %0d)", cyc, tg, rows_out[tg], rowmacs[idx], j_k[tg] * j_n[tg], rowtag[idx]);
          end
          rows_live[idx] = 0;
          ev("drain_row", tg, p, "", rows_out[tg], "", 0);
          by_acc += 6 * j_n[tg];
          sq_tag[p][sq_w[p] % 256] = tg; sq_row[p][sq_w[p] % 256] = rows_out[tg]; sq_w[p]++;
          rows_out[tg]++;
          if (rows_out[tg] == j_m[tg]) begin af_r[p]++; dq[p][dq_w[p]] = tg; dq_w[p]++; end
        end
      end
      for (int p = 0; p < 2; p++) if (done[p]) begin
        if (dq_r[p] == dq_w[p]) begin errors++; $display("ERROR: cycle %0d: done[%0d] without a drained tile", cyc, p); end
        else begin ev("done", dq[p][dq_r[p]], p, "", 0, "", 0); dq_r[p]++; ndone++; end
      end
      if (WBK != 0) begin : wbk_obs               // the result writer in the cycle that just ended: granted words against the row it holds, row and tile commit
        for (int l = 0; l < L0NWL; l++) begin
          if (rw_valid[l] && wr_ready[l]) begin
            n_wk_words++; wrow_got[l]++;
            if (wrow_tg < 0 || int'(rw_addr[l*L0AWD +: L0AWD]) != rphys(wrow_base + l)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result word written at %0d, expected %0d", cyc, rw_addr[l*L0AWD +: L0AWD], rphys(wrow_base + l)); end
            for (int m = 0; m < L0WB; m++) begin
              automatic bit me = ((l*L0WB + (m / L0MASKG) * L0MASKG) < wrow_nb);
              if (rw_mask[l*L0MKW + m / L0MASKG] != me) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result write mask, lane %0d byte %0d", cyc, l, m); end
              else if (me && rw_data[(l*L0WB + m)*8 +: 8] !== wrow_bytes[(l*L0WB + m)*8 +: 8]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result write data, tile %0d row %0d lane %0d byte %0d", cyc, wrow_tg, wrow_idx, l, m); end
              n_wk_pay += (l*L0WB + m < wrow_nb);
            end
          end
          if (rw_valid[l] && !wr_ready[l]) begin n_wk_wait++; wrow_wait++; end
        end
        n_wk_busy += wk_busy; n_wk_blk += (wk_busy && !wk_rc); n_wk_hold += (l0_valid && !wk_ready);
        if (wk_rc) begin
          for (int l = 0; l < L0NWL; l++) if (wrow_got[l] != int'(l*L0WB < wrow_nb)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: result row committed with word %0d written %0d times", cyc, l, wrow_got[l]); end
          n_wk_rows++; if (wrow_wait > wk_wait_max) wk_wait_max = wrow_wait;
          if (o_prof >= 4) $fdisplay(fwx, "%0d,result,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", wtx_id, wrow_tg, wrow_p, wrow_idx, wrow_cyc, cyc, (wrow_nb + L0WB - 1) / L0WB, wrow_nb, ((wrow_nb + L0WB - 1) / L0WB) * L0WB, wrow_wait, rphys(wrow_base));
          wtx_id++;
          if (wk_cvalid != (wrow_idx + 1 == j_m[wrow_tg]) || (wk_cvalid && int'(wk_cpart) != wrow_p)) begin errors++; $display("ERROR: cycle %0d: commit pulse of tile %0d row %0d", cyc, wrow_tg, wrow_idx); end
          if (wk_cvalid) tile_complete(wrow_tg, wrow_p);
          wrow_tg = -1;
        end else if (wk_cvalid) begin errors++; $display("ERROR: cycle %0d: tile commit without a row commit", cyc); end
      end
      Wb = l0_valid && l0_rdy;
      if (Wb) begin
        automatic int p = int'(o_part);
        if (sq_r[p] == sq_w[p]) begin errors++; $display("ERROR: cycle %0d: sink row without a drained row", cyc); end
        else begin
          tg = sq_tag[p][sq_r[p] % 256]; idx = sq_row[p][sq_r[p] % 256]; sq_r[p]++;
          if (int'(o_row) != idx || o_last != (idx + 1 == j_m[tg])) begin errors++; $display("ERROR: cycle %0d: sink row order / last, tile %0d", cyc, tg); end
          for (int j = 0; j < j_n[tg]; j++) if (o_data[j*32 +: 32] !== resv(tg, idx, j)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: sink data tile %0d row %0d col %0d", cyc, tg, idx, j); end
          ev("wb_row", tg, p, "", idx, "", 0);
          by_res += 4 * j_n[tg]; if (4 * j_n[tg] > by_res_peak) by_res_peak = 4 * j_n[tg];
          rows_wb[tg]++;
          if (WBK != 0) begin                       // the row enters the result writer: what it must write, and the image the banks must hold afterwards
            if (wrow_tg >= 0) begin errors++; $display("ERROR: cycle %0d: the result writer took a row while it held one", cyc); end
            wrow_tg = tg; wrow_idx = idx; wrow_p = p; wrow_cyc = cyc; wrow_wait = 0; wrow_base = rs_base[tg] + idx * rs_stride[tg]; wrow_nb = rs_nb[tg]; wrow_bytes = '0;
            for (int l = 0; l < L0NWL; l++) wrow_got[l] = 0;
            for (int j = 0; j < j_n[tg]; j++) begin
              automatic logic [31:0] rv = resv(tg, idx, j);
              if (o_resbf != 0) wrow_bytes[j*16 +: 16] = rv[15:0]; else wrow_bytes[j*32 +: 32] = rv;
            end
            for (int m = 0; m < L0NWL * L0WB; m++) if ((m / L0MASKG) * L0MASKG < wrow_nb) l0img[rphys(wrow_base + m / L0WB)][(m % L0WB)*8 +: 8] = wrow_bytes[m*8 +: 8];
            n_wk_exp += (wrow_nb + L0WB - 1) / L0WB;
          end else if (rows_wb[tg] == j_m[tg]) tile_complete(tg, p);
        end
      end
      if (gvu_valid) begin errors++; $display("ERROR: row on the forwarding port"); end
      // ---------------- 2. products executed in the cycle that just ended
      macs_now[0] = 0; macs_now[1] = 0; wave[0] = 0; wave[1] = 0; mt_n = 0;
      for (int i = 0; i < R; i++) begin
        part = (mode && i >= H) ? 1 : 0; lrow = part ? (i - H) : i; e = p_en[(i >= H) ? 1 : 0];
        t0 = rowtag[i]; isfirst = p_v[i][0] && p_f[i];
        if (isfirst) begin
          idx = rowptr[i][part];
          while (idx < af_w[part] && j_m[af[part][idx]] <= lrow) idx++;
          if (idx >= af_w[part]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: first product in row %0d without an accepted tile", cyc, i); t0 = -1; end
          else t0 = af[part][idx];
        end
        if (isfirst && e) begin
          rowptr[i][part] = idx + 1;
          if (rows_live[i]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: accumulator row %0d overwritten by tile %0d before tile %0d was drained", cyc, i, t0, rowtag[i]); end
          rows_live[i] = 1; rowmacs[i] = 0; rowtag[i] = t0;
          if (lrow == 0 && t0 >= 0) ev("inject_first", t0, part, "", 0, "", 0);
        end
        for (int j = 0; j < C; j++) if (p_v[i][j]) begin
          tg = (j == 0) ? t0 : sh_tag[i][j];
          if (tg >= 0 && j < j_n[tg]) begin
            wave[part] = 1;
            if (e) begin
              macs_now[part]++;
              if (o_prof != 0) begin
                automatic int q = 0;
                while (q < mt_n && mt_id[q] != tg) q++;
                if (q == mt_n && mt_n < 16) begin mt_id[q] = tg; mt_ct[q] = 0; mt_pt[q] = part; mt_n++; end
                if (q < 16) mt_ct[q]++;
              end
              if (fired[part] && tg != ftag[part]) xcomp = 1;      // another tile of the partition computes while this row is drained
              if (t_macs[tg] == 0) ev("mac_first", tg, part, "", 0, "", 0);
              t_macs[tg]++;
              if (rowtag[i] == tg) rowmacs[i]++;
              if (j == 0) begin t_col0[tg]++; if (t_col0[tg] == j_m[tg] * j_k[tg]) ev("inject_last", tg, part, "", 0, "", 0); end
              if (t_macs[tg] == longint'(j_m[tg]) * j_k[tg] * j_n[tg]) ev("mac_last", tg, part, "", 0, "", t_macs[tg]);
            end
          end
        end
        if (e) begin
          for (int j = C - 1; j >= 2; j--) sh_tag[i][j] = p_v[i][j-1] ? sh_tag[i][j-1] : -1;
          if (C > 1) sh_tag[i][1] = p_v[i][0] ? t0 : -1;
        end
      end
      // ---------------- 3. classification of the cycle
      L = cyc_L[0] || cyc_L[1]; Cc = (macs_now[0] + macs_now[1]) > 0; D = fire_p >= 0; ldp = cyc_L[0] ? 0 : 1;
      if (L0NB != 0) begin : l0_obs            // beats handed to the feeder in the cycle that just ended, the L0 banks, the reader, the writer
        for (int q = 0; q < NP; q++) if (ld_valid[q] && ld_ready[q]) begin
          automatic int x = bq_r[q] % 64; automatic int dp = bq[q][x][0], dt = bq[q][x][1], dj_ = bq[q][x][2], disb = bq[q][x][3], dbb;
          if (bq_r[q] == bq_w[q]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: port %0d delivered a beat nobody asked for", cyc, q); end
          if (int'(o_meta[q*MW + 4+KW+SWW+KW+1+PWW]) != dp || int'(o_meta[q*MW + 4+KW+SWW+KW+1+PWW+1 +: 2]) != dt || int'(ld_kind[q]) != disb) begin
            errors++; if (errors < 20) $display("ERROR: cycle %0d: port %0d delivered beats out of order", cyc, q);
          end
          bq_r[q]++; sout[dp][dt]--;
          cyc_L[dp] = 1; cyc_accb[dp][disb ? 2 : 1] += bq[q][x][7]; cyc_txn[dp][disb ? 2 : 1]++;
          q_v[q] = 1; q_part[q] = dp; q_kind[q] = disb ? 2 : 1; q_bytes[q] = bq[q][x][7]; q_tile[q] = dj_; q_ctx[q] = bq[q][x][5]; q_rows[q] = bq[q][x][8]; cyc_phys += 2 * BWE;
          dbb = dbbuf[dp];
          if (disb) outst[dbb][bq[q][x][5]] += bq[q][x][8];
          if (o_prof != 0) begin
            $fwrite(ftx, "%0d,%0d,%0d,%0d,%s,%s%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", txn_id, cyc, dp, dj_, disb ? "B" : "A", disb ? "B" : "A", disb ? ((dbb == 0) ? "0" : "1") : "", bq[q][x][4], bq[q][x][5], bq[q][x][6],
                    bq[q][x][7] / 2, bq[q][x][7], 2 * BWE, 2 * (disb ? C : KMAX), bq[q][x][10], cyc - bq[q][x][10], bq[q][x][11], bq[q][x][12]);
            if (o_prof >= 2) $fwrite(ftx, ",%0d,%0d,%0d,%0d,%0d,%0d,%0d", q, bq[q][x][8], bq[q][x][9], 2 * BWE, disb ? 2 * C * brows(dj_) : 2 * AWE, bq[q][x][13], 0);
            if (o_prof >= 3) $fwrite(ftx, ",%0d,%0d,%0d", bq[q][x][14], cyc - bq[q][x][14], bq[q][x][15]);      // descriptor cycle, cycles through L0, words read
            $fwrite(ftx, "\n");
          end
          txn_id++;
          if (sout[dp][dt] == 0 && sst[dp][dt] == S_DONE) begin                   // the block is complete in its context
            if (!disb) begin
              if (sst[dp][0] == S_DONE && sst[dp][1] == S_DONE && sout[dp][0] + sout[dp][1] == 0) begin
                ev("load_end", dj_, dp, "A", dac[dp], "", 0);
                if (j_full[dj_]) cAfull[dac[dp]] = j_a[dj_]; else cA[dp][dac[dp]] = j_a[dj_];
              end
            end else begin ev("load_end", dj_, dp, (dbb == 0) ? "B0" : "B1", dbc[dp], "", 0); cB[dbb][dbc[dp]] = j_b[dj_]; ldB[dbb][dbc[dp]] = -1; end
          end
        end
        for (int b = 0; b < L0NB; b++) begin n_bank_rd[b] += b_rd[b]; n_bank_wr[b] += b_wr[b]; n_bank_conf[b] += b_conf[b]; end
        for (int q = 0; q < NP; q++) begin
          n_rd_stall[q] += rd_stall[q]; n_rd_slots[q] += int'(rd_slots[q*(L0TGW+1) +: (L0TGW+1)]);
          if (int'(rd_slots[q*(L0TGW+1) +: (L0TGW+1)]) > rd_slots_max[q]) rd_slots_max[q] = int'(rd_slots[q*(L0TGW+1) +: (L0TGW+1)]);
        end
        for (int p = 0; p < 2; p++) n_wl0[p] += (dact[p] == A_L0);
        for (int l = 0; l < L0NWL; l++) begin
          if (bg_valid[l] && wr_ready[BGX + l]) begin        // an accepted write of the background writer: the image follows it
            for (int m = 0; m < L0WB; m++) if (bg_mask[l*L0MKW + m / L0MASKG]) begin l0img[bg_addr[l*L0AWD +: L0AWD]][m*8 +: 8] = bg_data[(l*L0WB + m)*8 +: 8]; n_bg_pay++; end
            n_wr_words++;
            if (o_prof >= 4) $fdisplay(fwx, "%0d,background,-1,-1,%0d,%0d,%0d,1,%0d,%0d,%0d,%0d", wtx_id, bg_n[l], bg_cyc[l], cyc, L0WB, L0WB, bg_wait[l], bg_addr[l*L0AWD +: L0AWD]);
            wtx_id++;
          end
          if (bg_valid[l] && !wr_ready[BGX + l]) begin n_wr_wait++; bg_wait[l]++; end
        end
        if (DMA != 0) begin : dma_obs             // the DMA in the cycle that just ended: words granted against the transfers' words, source handshake, transfer done
          automatic int tk = int'(ds_take);
          for (int l = 0; l < L0NWL; l++) begin
            if (dm_valid[l] && wr_ready[DMX + l]) begin
              automatic int a = int'(dm_addr[l*L0AWD +: L0AWD]);
              n_dm_words++;
              if (!dexp.exists(a)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the DMA wrote word %0d, which no transfer in progress has (or wrote it twice)", cyc, a); end
              else begin
                if (dm_data[l*L0WB*8 +: L0WB*8] !== dexp[a]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: DMA data at word %0d", cyc, a); end
                dexp.delete(a);
              end
              if (dcur < ndo) do_rem[dcur]--;
            end
            if (dm_valid[l] && !wr_ready[DMX + l]) begin n_dm_wait++; if (dcur < ndo) do_wait[dcur]++; end
          end
          if (tk > int'(dq_count)) begin errors++; $display("ERROR: cycle %0d: the DMA took more words than offered", cyc); end
          if (INGQ != 0) begin : ing_obs            // the physical interface and the ingress buffer in the cycle that just ended
            automatic int a = int'(ig_take), lv = int'(ig_level);
            if (a > int'(ig_count) || a > o_lkpw) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the ingress buffer accepted %0d words; offered %0d, physical width %0d", cyc, a, ig_count, o_lkpw); end
            if (lv > INGQ || a > INGQ - lv) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the ingress buffer holds %0d of %0d words and accepted %0d", cyc, lv, INGQ, a); end
            if (o_lkmode == 3 && o_lkover == 0 && a != int'(ig_count)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: a word sent on a credit was not accepted", cyc); end
            if (ncomplete < nj || cyc <= last_cyc) begin      // occupancy statistics over the matrix run (to the last commit)
              n_lk_off += int'(ig_count); n_lk_acc += a; n_lk_full += (lv == INGQ); n_lk_empty += (lv == 0); n_lk_bp += (int'(ig_count) > a); n_lk_lvl += lv; if (lv > lk_lvl_max) lk_lvl_max = lv;
              n_lk_hist[(lv == 0) ? 0 : (lv == INGQ) ? 5 : (4 * lv <= INGQ) ? 1 : (2 * lv <= INGQ) ? 2 : (4 * lv <= 3 * INGQ) ? 3 : 4]++;
              if (dm_busy && lv == 0) n_lk_starve++;
            end
            lk_sent += a;
            if (o_lkmode == 3) begin lk_uq -= a; lk_cred -= a; end
          end
          if (tk > 0 && dcur < ndo && do_first[dcur] < 0) do_first[dcur] = cyc;
          dsp += tk; dcredit -= longint'(1000) * L0WB * tk; n_dm_take += tk;
          n_dm_busy += dm_busy;
          if (dm_done) begin
            if (dcur >= ndo || do_rem[dcur] != 0) begin errors++; $display("ERROR: cycle %0d: DMA transfer done with %0d words not written", cyc, (dcur < ndo) ? do_rem[dcur] : -1); end
            else begin
              if (do_kind[dcur] == 0) resA[do_blk[dcur]] = 1; else resB[do_blk[dcur]] = 1;
              res_bytes += do_words[dcur] * L0WB; n_dm_ops++; n_dm_pay += do_pay[dcur];
              ev("dma_end", -1, 0, (do_kind[dcur] == 0) ? "A" : "B", do_blk[dcur], "", do_words[dcur] * L0WB);
              if (o_prof >= 5) $fdisplay(fdx, "%0d,%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", dcur, (do_kind[dcur] == 0) ? "A" : "B", do_blk[dcur], do_slot[dcur], do_words[dcur], do_pay[dcur], do_words[dcur] * L0WB,
                                         do_pre[dcur], do_elig[dcur], do_push[dcur], do_first[dcur], cyc, do_wait[dcur], do_lim[dcur]);
            end
            dcur++;
            while (dcur < ndo && do_init[dcur] != 0) dcur++;
          end
          for (int p = 0; p < 2; p++) n_wdma[p] += (dact[p] == A_DMA);
          res_sum += res_bytes; if (res_bytes > res_max) res_max = res_bytes;
        end
        if (L0NB != 0) begin : ww_wait               // every write client's wait at every bank; no grant without a request; the arbiter's ages (L0WARB = 4)
          for (int x = 0; x < L0NWX; x++) if (wr_ready[x] && !wr_valid[x]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: write lane %0d granted without a request", cyc, x); end
          for (int b = 0; b < L0NB; b++) begin
            automatic int mx = 0;
            for (int c = 0; c < L0NWC; c++) if (bw_age[b][c] > mx) mx = bw_age[b][c];
            if (L0WARB == 4 && int'(w_age[b*8 +: 8]) != ((mx > 255) ? 255 : mx)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: bank %0d: the write arbiter's oldest age is %0d, the requests say %0d", cyc, b, w_age[b*8 +: 8], mx); end
            for (int c = 0; c < L0NWC; c++) begin
              automatic bit rq = 0, gr = 0;
              for (int l = 0; l < L0NWL; l++) begin
                automatic int x = c * L0NWL + l; automatic int a = int'(wr_addr[x*L0AWD +: L0AWD]);
                if (wr_valid[x] && (((L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH)) == b) && (L0WFIX == 0 || (b % L0NWL) == l)) begin rq = 1; if (wr_ready[x]) gr = 1; end
              end
              if (gr) begin
                automatic int a = bw_age[b][c], k = (a <= 0) ? 0 : (a <= 1) ? 1 : (a <= 2) ? 2 : (a <= 4) ? 3 : (a <= 8) ? 4 : (a <= 16) ? 5 : (a <= 32) ? 6 : (a <= 64) ? 7 : 8;
                n_ww_hist[c][k]++; n_ww_sum[c] += a; if (a > ww_max[c]) ww_max[c] = a;
                bw_age[b][c] = 0;
              end else if (rq) begin if (bw_age[b][c] < 255) bw_age[b][c]++; end
              else bw_age[b][c] = 0;
            end
          end
        end
        if (L0NB != 0) begin : rw_hazard            // no word is read and written in the same cycle, whoever the clients are
          for (int x = 0; x < L0NWX; x++) if (wr_valid[x] && wr_ready[x]) begin
            for (int l = 0; l < NP*L0NL; l++) if (rq_valid[l] && rq_grant[l] && mq_addr[l*L0AWD +: L0AWD] == wr_addr[x*L0AWD +: L0AWD]) begin
              errors++; n_hazard++; if (errors < 20) $display("ERROR: cycle %0d: word %0d is read by the feeder and written in the same cycle", cyc, wr_addr[x*L0AWD +: L0AWD]); end
            for (int l = 0; l < L0NL; l++) if (gq_valid[l] && gq_grant[l] && gq_addr[l*L0AWD +: L0AWD] == wr_addr[x*L0AWD +: L0AWD]) begin
              errors++; n_hazard++; if (errors < 20) $display("ERROR: cycle %0d: word %0d is read by the vector-unit client and written in the same cycle", cyc, wr_addr[x*L0AWD +: L0AWD]); end
          end
        end
        if (GVU != 0) begin : gvu_obs               // the vector-unit client in the cycle that just ended
          automatic int o = gcur % ((ngo > 0) ? ngo : 1);
          n_gv_busy += gv_busy; n_gv_desc += gv_sdesc; n_gv_step += gv_sstep; n_gv_stall += gv_stall; n_gv_slots += int'(gv_slots);
          n_gv_back += gpush - gcur;               // operations handed over and not done
          for (int l = 0; l < L0NL; l++) begin
            if (gs_valid[l] != g_pv[l][L0RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit read lane %0d response valid", cyc, l); end
            else if (gs_valid[l] && gs_data[l*L0WB*8 +: L0WB*8] !== g_pipe[l][L0RLAT-1]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit read lane %0d data", cyc, l); end
            for (int st = L0RLAT - 1; st > 0; st--) begin g_pv[l][st] = g_pv[l][st-1]; g_pipe[l][st] = g_pipe[l][st-1]; end
            g_pv[l][0] = gq_grant[l];
            if (gq_grant[l]) begin
              automatic int a = int'(gq_addr[l*L0AWD +: L0AWD]), hit = 0, bk = (L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH);
              n_gv_rd++; n_gv_brd[bk]++;
              g_pipe[l][0] = l0img[a];
              if (!g_open) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the vector-unit client read word %0d without an operation", cyc, a); end
              else begin
                if (go_first[o] < 0) go_first[o] = cyc;
                for (int s2 = 0; s2 < 2; s2++) if (gs_idx[s2].exists(a) && g_rgot[s2][gs_idx[s2][a]] == 0 && hit == 0) begin g_rgot[s2][gs_idx[s2][a]] = 1; g_rv[s2][gs_idx[s2][a]] = l0img[a]; hit = 1; end
                if (hit != 1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the vector-unit client read word %0d, not a source word of operation %0d (or read it twice)", cyc, a, gcur); end
              end
            end
            if (gq_valid[l] && !gq_grant[l]) begin n_gv_rwait++; if (g_open) go_rw[o]++; end
          end
          for (int x = 0; x < L0NWX; x++) if (wr_valid[x] && wr_ready[x] && !(x >= GVX && x < GVX + L0NWL) && g_open) begin      // nobody else writes a word of the operation in progress
            automatic int a = int'(wr_addr[x*L0AWD +: L0AWD]);
            if (gs_idx[0].exists(a) || gs_idx[1].exists(a) || gd_idx.exists(a)) begin errors++; n_hazard++; if (errors < 20) $display("ERROR: cycle %0d: word %0d of vector-unit operation %0d was written by another client", cyc, a, gcur); end
          end
          for (int l = 0; l < L0NWL; l++) begin
            if (gv_valid[l] && wr_ready[GVX + l]) begin
              automatic int a = int'(gv_addr[l*L0AWD +: L0AWD]), bk = (L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH);
              n_gv_wr++; n_gv_bwr[bk]++;
              if (!g_open || !gd_idx.exists(a)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the vector-unit client wrote word %0d, not a destination word of the operation in progress", cyc, a); end
              else begin
                automatic int u = gd_idx[a];
                if (go_first[o] < 0) go_first[o] = cyc;
                g_wgot[u]++;
                if (g_wgot[u] != 1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit operation %0d word %0d written %0d times", cyc, gcur, u, g_wgot[u]); end
                if ((go_op[o][0] && g_rgot[0][u] != 1) || (go_op[o][1] && g_rgot[1][u] != 1)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit operation %0d word %0d written before it was read", cyc, gcur, u); end
                if (gv_data[l*L0WB*8 +: L0WB*8] !== g_exp(o, u) || gv_mask[l*L0MKW +: L0MKW] !== '1) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit operation %0d word %0d data", cyc, gcur, u); end
              end
              l0img[a] = gv_data[l*L0WB*8 +: L0WB*8];
            end
            if (gv_valid[l] && !wr_ready[GVX + l]) begin n_gv_wwait++; if (g_open) go_ww[o]++; end
          end
          if (gt_valid && !gt_ready) begin errors++; $display("ERROR: cycle %0d: vector-unit descriptor driven into a full queue", cyc); end
          if (gv_crit && (!g_open || go_crit[o] == 0)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: the vector-unit client signals a critical operation and none is in progress", cyc); end
          if ((|(gv_valid & wr_ready[GVX +: L0NWL])) && g_open && (gv_crit != 1'(go_crit[o]))) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: a word of vector-unit operation %0d is written with criticality %0d, its descriptor says %0d", cyc, gcur, gv_crit, go_crit[o]); end
          if (gv_done) begin
            if (!g_open) begin errors++; $display("ERROR: cycle %0d: vector-unit operation done without an operation", cyc); end
            else begin
              automatic int nr = 0, nw = 0, vl = int'(gcfg_vl);
              for (int i = 0; i < go_words[o]; i++) begin
                if ((go_op[o][0] && g_rgot[0][i] != 1) || (go_op[o][1] && g_rgot[1][i] != 1) || (go_op[o][2] && g_wgot[i] != 1)) begin
                  errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit operation %0d done, word %0d read %0d / %0d times, written %0d times", cyc, gcur, i, g_rgot[0][i], g_rgot[1][i], g_wgot[i]); end
                if (go_op[o][2] && l0img[gphys(go_d[o] + i, go_glg[o][2], go_g0[o][2])] !== g_exp(o, i)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit operation %0d done, word %0d is not in L0", cyc, gcur, i); end
              end
              for (int i = 0; i < go_words[o]; i += vl) for (int s2 = 0; s2 < 2; s2++) if (go_op[o][s2]) begin
                automatic logic [31:0] f = 0;
                for (int k = i; k < i + vl && k < go_words[o]; k++) f ^= g_fold(g_rv[s2][k]);
                g_xchk = {g_xchk[30:0], g_xchk[31]} ^ f;
              end
              if (gv_chk !== g_xchk) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: vector-unit operation %0d done, checksum %h, expected %h", cyc, gcur, gv_chk, g_xchk); end
              nr = go_words[o] * (int'(go_op[o][0]) + int'(go_op[o][1])); nw = go_words[o] * int'(go_op[o][2]);
              n_gv_ops++; n_gv_lat += cyc - go_elig[o]; if (cyc - go_elig[o] > gv_lat_max) gv_lat_max = cyc - go_elig[o]; gv_last = cyc;
              ev("gvu_end", go_pre[o], 0, "", gcur, "", go_words[o] * L0WB);
              if (o_prof >= 6) $fdisplay(fgx, "%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", gcur, o, go_op[o], go_words[o], nr, nw, go_pre[o], go_at[o], go_elig[o], go_push[o], go_first[o], cyc, go_rw[o], go_ww[o]);
            end
            gcur++; g_open = 0; go_elig[o] = -1;
            if (gcur < gpush) gv_begin(gcur % ngo);
          end
        end
        for (int b = 0; b < L0NB; b++) n_bank_ww[b] += b_wwc[b];
        for (int p = 0; p < 2; p++) begin n_wdep[p] += (dact[p] == A_DEP); n_cvw[p] += (dact[p] == A_CVW); end
        if (o_cvpol == 2 && (&p_want)) cv_debt++;
        if (o_cvpol != 0) for (int p = 0; p < 2; p++) if (p_launch[p] && cv_pend[p] != 0) begin cv_iv[p] = (cv_l[p] >= 0) ? cyc - cv_l[p] : 0; cv_l[p] = cyc; cv_t[p] = cv_nt[p]; cv_m[p] = cv_nm[p]; cv_pend[p] = 0; end      // the launch the sequencer observes
      end
      // operand buffer writes of the cycle: never into a context a tile still reads; a B row only into its bank; the port handshake is what the sequencer expected
      if (OVL != 0) begin
        for (int w = 0; w < NAWW; w++) if (wa_valid[w]) begin
          automatic int prow = (NAWW == 2) ? (w * H + (int'(wa_row[w*RW +: RW]) % H)) : int'(wa_row[w*RW +: RW]);
          n_awr++;
          if (a_use[2*(prow >= H) + wa_ctx[w]]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: A slice written into a context in use", cyc); end
        end
        for (int w = 0; w < 2*BWR; w++) if (wb_valid[w]) begin
          n_brow++; outst[w / BWR][wb_ctx[w]]--;
          if (b_use[2*(w / BWR) + wb_ctx[w]]) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: B slice written into a context in use", cyc); end
          if (int'(wb_k[w*KW +: KW]) % BWR != w % BWR) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: B row %0d written through bank port %0d", cyc, wb_k[w*KW +: KW], w % BWR); end
          if (outst[w / BWR][wb_ctx[w]] < 0) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: B row written that no accepted beat carried", cyc); end
        end
        for (int q = 0; q < NP; q++) if (L0NB == 0) begin
          if (ld_valid[q] != (q_v[q] || q_hold[q]) || (ld_valid[q] && ld_ready[q] != q_v[q])) begin
            errors++; if (errors < 20) $display("ERROR: cycle %0d: port %0d handshake: valid %0d ready %0d, the sequencer expected %0s", cyc, q, ld_valid[q], ld_ready[q], q_v[q] ? "a transfer" : q_hold[q] ? "a held beat" : "no beat");
          end
        end
      end
      for (int p = 0; p < 2; p++) begin
        if (p == 1 && !mode && busy[0]) cls[p] = 3;
        else if (macs_now[p] > 0) cls[p] = 0;
        else if (wave[p]) cls[p] = stall[p] ? 12 : blocker(p);
        else if (p_pend[p]) cls[p] = blocker(p);
        else case (dact[p])
          A_ISSUE:   cls[p] = (mode_req != mode) ? 9 : blocker(p);
          A_WAITCTX: cls[p] = (OVL == 0) ? blocker(p) : 4;
          A_LOAD, A_GAP, A_SRC, A_RDY, A_LAND, A_L0, A_DMA: cls[p] = 4;
          A_PORT:    cls[p] = 10;
          A_ARR, A_DEP: cls[p] = 11;
          A_CVW:     cls[p] = 8;
          A_WAITSEG: cls[p] = 9;
          A_NOJOB:   cls[p] = (busy[p] || sq_r[p] != sq_w[p]) ? 2 : 1;
          A_NONE:    cls[p] = 1;
          default:   cls[p] = 13;
        endcase
        n_cls[p][cls[p]]++;
        if (cls[p] != cls_prev[p]) begin ev("state", -1, p, "", 0, CLS[cls[p]], 0); cls_prev[p] = cls[p]; end
        accocc[p] = 0;
      end
      for (int i = 0; i < R; i++) accocc[(mode && i >= H) ? 1 : 0] += int'(rows_live[i]);
      occ = 0;
      for (int h = 0; h < 2; h++) for (int c = 0; c < NCX; c++) begin occ += int'(clA[h][c] != 0 || useA(h, c)); occ += int'(clB[h][c] != 0 || useB(h, c)); end
      nflag = {19'b0, (gapc[0] != 0 || gapc[1] != 0) && !L, dact[1] == A_WAITCTX, dact[0] == A_WAITCTX, p_pend[1], p_pend[0], wave[1] && !p_en[1], wave[0] && !p_en[0],
               &p_want, stall[1], stall[0], !dn_rdy, int'(f_level) == F, L};
      for (int b = 0; b < 13; b++) if (nflag[b]) n_flag[b]++;
      n_L += L; n_C += Cc; n_D += D; n_W += Wb; n_LC += (L && Cc); n_CD += (Cc && D); n_LCD += (L && Cc && D); n_LD += (L && D);
      for (int p = 0; p < 2; p++) begin
        automatic bit Lp = cyc_L[p], Cp = macs_now[p] > 0, Dp = fired[p];
        n_Cp[p] += Cp; n_Dp[p] += Dp; n_CDp[p] += (Cp && Dp); n_Lp[p] += Lp; n_LCp[p] += (Lp && Cp); n_LCDp[p] += (Lp && Cp && Dp);
        n_CDx[p] += (Dp && xcomp); n_LCDx[p] += (Lp && Dp && xcomp);
        macs_tot[p] += macs_now[p]; acc_sum[p] += accocc[p]; if (accocc[p] > acc_max[p]) acc_max[p] = accocc[p];
      end
      if (macs_now[0] + macs_now[1] > mac_max) mac_max = macs_now[0] + macs_now[1];
      fifo_sum += int'(f_level); if (int'(f_level) > fifo_max) fifo_max = int'(f_level);
      op_sum += occ; if (occ > op_max) op_max = occ;
      if (o_prof != 0) begin : prof
        automatic string mts = ""; automatic int aocc = 0, bocc = 0;
        rdy_rows[0] = 0; rdy_rows[1] = 0;
        for (int i = 0; i < R; i++) if (rows_live[i] && rowtag[i] >= 0 && rowmacs[i] == j_k[rowtag[i]] * j_n[rowtag[i]]) rdy_rows[(mode && i >= H) ? 1 : 0]++;
        for (int q = 0; q < mt_n; q++) mts = {mts, (q != 0) ? ";" : "", $sformatf("%0d:%0d", mt_id[q], mt_ct[q])};
        for (int h = 0; h < 2; h++) for (int c = 0; c < NCX; c++) begin aocc += int'(clA[h][c] != 0 || useA(h, c)); bocc += int'(clB[h][c] != 0 || useB(h, c)); end
        for (int p = 0; p < 2; p++) begin
          cls2[p] = refine(cls[p], p); n_cls2[p][cls2[p]]++;
          if (rq_kind[p] != 0) begin n_reqc[p][rq_kind[p]]++; n_reqb[p][rq_kind[p]] += rq_bytes[p]; end
          if (dact[p] == A_PORT) n_wport[p]++;
          if (dact[p] == A_GAP) n_wgap[p]++;
          if (wave[p] && !p_en[p]) n_frz[p]++;
          if (wave[p] && p_conf[p]) n_frz_conf[p]++;
          if (cls2[p] == 4 || cls2[p] == 5 || cls2[p] >= 15) n_starve[p]++;
        end
        for (int p = 0; p < 2; p++) begin
          for (int k = 1; k < 3; k++) begin n_accb[p][k] += cyc_accb[p][k]; n_txn[p][k] += cyc_txn[p][k]; end
          n_wsrc[p] += (dact[p] == A_SRC); n_wrdy[p] += (dact[p] == A_RDY); n_wland[p] += (dact[p] == A_LAND);
        end
        for (int q = 0; q < NP; q++) begin n_beats[q] += q_v[q]; n_pphys[q] += q_v[q] ? 2 * BWE : 0; n_ppay[q] += q_v[q] ? q_bytes[q] : 0; n_phold[q] += q_hold[q]; end
        for (int u = 0; u < NU; u++) n_stage[u] += b_pend[u];
        n_ffull += (int'(f_level) == F); n_fempty += (int'(f_level) == 0); n_ov += |out_valid; n_ovr += |(out_valid & out_ready); n_wbv += l0_valid; n_sinkr += dn_rdy;
        n_ctxfull += (dact[0] == A_WAITCTX || dact[1] == A_WAITCTX); n_ctxempty += (aocc + bocc == 0);
        cxs = $sformatf("%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",
                  cyc, L, q_v[0] ? q_part[0] : -1, q_v[0] ? q_kind[0] : 0, q_v[0] ? q_ctx[0] : -1, q_v[0] ? q_tile[0] : -1, q_v[0] ? q_bytes[0] : 0, rq_kind[0], rq_bytes[0], rq_kind[1], rq_bytes[1],
                  gapc[0] == 0, dact[0], dact[1], aocc, bocc, a_use, b_use, p_pend, busy, p_en, stall, p_conf, macs_now[0], macs_now[1], mts,
                  accocc[0], accocc[1], rdy_rows[0], rdy_rows[1], p_want, out_valid, out_ready, fire_p, f_level, int'(f_level) == F, int'(f_level) == 0,
                  l0_valid, dn_rdy, Wb, ncomplete, cls2[0], cls2[1], p_launch);
        if (o_prof >= 2) begin     // + per-port occupancy, physical and useful bytes, buffer writes, staging, operand source, converter contention
          automatic int na = 0, nbr = 0, pay = 0;
          for (int w = 0; w < NAWW; w++) na += int'(wa_valid[w]);
          for (int w = 0; w < 2*BWR; w++) nbr += int'(wb_valid[w]);
          for (int p = 0; p < 2; p++) for (int k = 1; k < 3; k++) pay += cyc_accb[p][k];
          cxs = {cxs, $sformatf(",%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", q_hold[0], (NP > 1) && q_v[1], (NP > 1 && q_v[1]) ? q_part[1] : -1, (NP > 1 && q_v[1]) ? q_kind[1] : 0,
                                (NP > 1 && q_v[1]) ? q_bytes[1] : 0, (NP > 1) && q_hold[1], cyc_phys, pay, na, nbr, b_pend, (o_srcmb != 0 && credit < 0), &p_want,
                                cyc_accb[0][1] + cyc_accb[0][2], cyc_accb[1][1] + cyc_accb[1][2])};
        end
        if (o_prof >= 3)           // + L0: banks read / written / with a request not granted (bit per bank), reader slots and stalls, descriptors, writer
          cxs = {cxs, $sformatf(",%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", b_rd, b_wr, b_conf, rq_valid, rq_grant, rs_valid, int'(rd_slots[0 +: (L0TGW+1)]), (NP > 1) ? int'(rd_slots[(NP-1)*(L0TGW+1) +: (L0TGW+1)]) : 0,
                                rd_stall, d_valid, {|bg_valid, |wr_ready[L0NWX-1:BGX]})};
        if (o_prof >= 4)           // + write side: lanes of the result writer and of the background writer (valid, granted), write / write conflicts per bank, the writer's row register, row and tile commit, dependency waits
          cxs = {cxs, $sformatf(",%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", rw_valid, wr_ready[L0NWL-1:0] & rw_valid, bg_valid, wr_ready[L0NWX-1:BGX] & bg_valid, b_wwc, wk_busy, l0_valid && !wk_ready, wk_rc, wk_cvalid,
                                {dact[1] == A_DEP, dact[0] == A_DEP})};
        if (o_prof >= 5)           // + DMA: lanes valid and granted, words offered and taken, the link has no word to offer, transfer in progress, no region free, bytes of operand blocks resident in L0, partitions waiting for a block
          cxs = {cxs, $sformatf(",%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", dm_valid, wr_ready[DMX +: L0NWL] & dm_valid, ds_count, ds_take, (dend - dsp > 0) && (int'(ds_count) < o_dmalanes) && (int'(ds_count) < dend - dsp), dm_busy,
                                (dpush < ndo) && !dm_busy && !dt_valid, res_bytes, {dact[1] == A_DMA, dact[0] == A_DMA})};
        if (o_prof >= 6)           // + vector-unit client: read lanes valid and granted, write lanes valid and granted, busy, reader slots and stall, descriptor, step, operation done, operations handed over and not done
          cxs = {cxs, $sformatf(",%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", gq_valid, gq_grant, gv_valid, wr_ready[GVX +: L0NWL] & gv_valid, gv_busy, int'(gv_slots), gv_stall, gv_sdesc, gv_sstep, gv_done, gpush - gcur, gv_crit, wmaxage(), int'(ig_count), int'(ig_take), int'(ig_level), lk_uq, lk_cred)};
        $fdisplay(fcx, "%s", cxs);
      end
      if (o_cyc != 0) $fdisplay(fcy, "%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", cyc, cls[0], cls[1], macs_now[0], macs_now[1], L ? ldp : -1, fire_p, Wb,
                                f_level, accocc[0], accocc[1], occ, p_en[0], p_en[1], nflag);
      // ---------------- 4. the sequencer drives the next cycle
      s_ld_valid <= '0; d_valid <= '0; wd_valid <= '0; rq_kind[0] = 0; rq_kind[1] = 0; rq_bytes[0] = 0; rq_bytes[1] = 0; cyc_phys = 0;
      for (int h = 0; h < 2; h++) for (int c = 0; c < 2; c++) begin grA[h][c] = 0; grB[h][c] = 0; end
      for (int q = 0; q < 2; q++) begin
        po[q] = -1; q_v[q] = 0; q_hold[q] = 0; cyc_L[q] = 0;
        for (int k = 0; k < 3; k++) begin cyc_accb[q][k] = 0; cyc_txn[q][k] = 0; end
        if (gapc[q] > 0) gapc[q]--;
        if (bland[q] > 0) bland[q]--;
        src_v[q] = (o_srcp >= 16) || (int'(rnd[(12 + 4*q) +: 4]) < o_srcp);
        for (int c = 0; c < 2; c++) if (plc[q][c] > 0) begin plc[q][c]--; if (plc[q][c] == 0) begin cB[q][c] = plk[q][c]; ldB[q][c] = -1; end end      // the staged rows have landed
      end
      if (o_srcmb != 0) begin credit += o_srcmb; if (credit > 0) credit = 0; end
      if (L0NB != 0 && o_wrmb != 0) begin : bg_writer        // background writer: up to +wrlanes words per cycle, into its own region of L0
        automatic int g = (o_wrgroup != 0) ? o_wrgroup : L0NB; automatic int bank, idx, n, outst, ln; automatic logic [31:0] wt;
        wcredit += o_wrmb;
        for (int l = 0; l < L0NWL; l++) if (bg_valid[l] && wr_ready[BGX + l]) begin bg_valid[l] <= 1'b0; bgv[l] = 0; if (wr_left > 0) wr_left--; end
        if (wr_left == 0 && wcredit >= longint'(1000) * L0WB * o_wrburst) begin wr_left = o_wrburst; wcredit -= longint'(1000) * L0WB * o_wrburst; end
        outst = 0;
        for (int l = 0; l < L0NWL; l++) outst += bgv[l];
        for (int it = 0; it < o_wrlanes; it++) begin
          if (wr_left - outst <= 0) break;
          wt = nxt(nxt(wrnd));
          n = (o_wrmode == 0) ? wr_n : int'(wt[23:4]);
          bank = o_wrboff + (n % g); idx = o_wrbase + ((n / g) % o_wrspan);
          ln = -1;
          if (L0WFIX != 0) ln = bank % L0NWL;
          else for (int l = o_wrlanes - 1; l >= 0; l--) if (!bgv[l]) ln = l;
          if (ln < 0 || bgv[ln] != 0) break;
          wrnd = wt;
          bg_valid[ln] <= 1'b1; bgv[ln] = 1; outst++; bg_n[ln] = wr_n; bg_cyc[ln] = cyc + 1; bg_wait[ln] = 0;
          bg_addr[ln*L0AWD +: L0AWD] <= L0AWD'((L0MAP == 0) ? (idx * L0NB + bank) : (bank * L0DEPTH + idx));
          for (int m = 0; m < L0WB; m++) bg_data[(ln*L0WB + m)*8 +: 8] <= 8'(wrnd >> (m % 4) * 5) ^ 8'(m * 37 + wr_n);
          bg_mask[ln*L0MKW +: L0MKW] <= (o_wrmask != 0) ? L0MKW'(wrnd[15:0] | 16'h1) : '1;
          wr_n++;
        end
      end
      if (DMA != 0) begin : dma_drive             // the DMA sequencer: hand over the next transfer when its region is free, feed the source stream at the link rate
        automatic int c, avail; automatic bit elig;
        if (o_dmaper == 0) dcredit += o_dmamb; else if ((cyc % o_dmaper) < o_dmaon) dcredit += longint'(o_dmamb) * o_dmaper / o_dmaon;
        if (dcredit > longint'(1000) * o_dmacap) dcredit = longint'(1000) * o_dmacap;
        if (ncomplete < nj || cyc <= last_cyc) begin if (dcredit > dq_max) dq_max = dcredit; dq_sum += dcredit; end      // what the link has ready: the occupancy of the ingress buffer, in 1/1000 byte
        if (dt_valid && !dt_ready) begin errors++; $display("ERROR: cycle %0d: DMA descriptor driven into a full queue", cyc); end
        dt_prev = dt_valid; dt_valid <= 1'b0;
        elig = (dpush < ndo) && (do_pre[dpush] < 0 || acc_t[do_pre[dpush]]);
        if (elig && do_elig[dpush] < 0) do_elig[dpush] = cyc;
        if (dpush < ndo && !elig && !dm_busy) n_dm_noreg++;
        if (elig && dt_ready && !dt_prev) begin
          automatic int o = dpush, sk = slot_kind[do_slot[o]], sb = slot_blk[do_slot[o]];
          if (sb >= 0) begin                        // the region's block leaves L0: nobody may be reading it
            for (int p = 0; p < 2; p++) if (dstate[p] == D_LOAD && ((sk == 0 && dlda[p] && j_a[dj[p]] == sb && (sst[p][0] != S_DONE || sst[p][1] != S_DONE || sout[p][0] + sout[p][1] != 0)) ||
                                                                  (sk == 1 && dldb[p] && j_b[dj[p]] == sb && (sst[p][2] != S_DONE || sout[p][2] != 0)))) begin
              errors++; if (errors < 20) $display("ERROR: cycle %0d: DMA transfer %0d overwrites operand block %s%0d while tile %0d is reading it", cyc, o, (sk == 0) ? "A" : "B", sb, dj[p]);
            end
            if (sk == 0) resA[sb] = 0; else resB[sb] = 0;
            res_bytes -= do_words[o] * L0WB;
          end
          slot_kind[do_slot[o]] = do_kind[o]; slot_blk[do_slot[o]] = do_blk[o];
          dt_valid <= 1'b1; dt_base <= L0AWD'(do_base[o]); dt_words <= 16'(do_words[o]); dt_glg <= 4'(do_glg[o]); dt_g0 <= 8'(do_g0[o]);
          for (int i = 0; i < do_words[o]; i++) begin
            automatic int a = gphys(do_base[o] + i, do_glg[o], do_g0[o]);
            if (dexp.exists(a)) begin errors++; if (errors < 20) $display("ERROR: cycle %0d: DMA transfer %0d overlaps a transfer in progress at word %0d", cyc, o, a); end
            dexp[a] = ddw[do_off[o] + i]; l0img[a] = ddw[do_off[o] + i];
          end
          do_rem[o] = do_words[o]; do_push[o] = cyc + 1; dend = do_off[o] + do_words[o];
          ev("dma_start", -1, 0, (do_kind[o] == 0) ? "A" : "B", do_blk[o], "", do_words[o] * L0WB);
          dpush++;
          while (dpush < ndo && do_init[dpush] != 0) dpush++;
        end
        if (INGQ != 0) begin : lk_drive            // the sender's side of the physical interface in the next cycle
          automatic int rem = dwtot - lk_sent, off = 0;
          automatic bit on = (o_lkper == 0) || ((cyc % o_lkper) < o_lkon);
          if (o_lkmode == 3) begin
            automatic int p;
            lk_ret[0] = int'(ds_take);              // words the DMA took leave the buffer: their credits come back after the return latency
            lk_cred += lk_ret[o_lkcl];
            for (int i = 63; i > 0; i--) lk_ret[i] = lk_ret[i-1];
            p = on ? o_lkburst : 0;
            if (p > dwtot - lk_prod) p = dwtot - lk_prod;
            if (p > o_lkuq - lk_uq) begin n_lk_pstall++; p = o_lkuq - lk_uq; end
            lk_uq += p; lk_prod += p; if (lk_uq > lk_uq_max) lk_uq_max = lk_uq;
            off = (lk_uq < o_lkpw) ? lk_uq : o_lkpw;
            if (off > lk_cred) begin n_lk_cstarve++; off = lk_cred; end
          end else begin
            off = (o_lkmode == 2 && !on) ? 0 : ((rem < o_lkpw) ? rem : o_lkpw);
          end
          if (o_lkover != 0 && rem > off) off = (rem < INGNI) ? rem : INGNI;
          ig_count <= IGW'(off);
          for (int i = 0; i < INGNI; i++) ig_data[i*L0WB*8 +: L0WB*8] <= (lk_sent + i < NDW) ? ddw[lk_sent + i] : '0;
        end
        avail = dend - dsp;
        c = (avail < o_dmalanes) ? avail : o_dmalanes;
        if (longint'(c) * 1000 * L0WB > dcredit) begin
          if (dcur < ndo && do_push[dcur] >= 0) begin n_dm_lim++; do_lim[dcur]++; end
          c = int'(dcredit / (longint'(1000) * L0WB)); if (c < 0) c = 0;
        end
        ds_count <= DCW'(c);
        for (int i = 0; i < L0NWL; i++) ds_data[i*L0WB*8 +: L0WB*8] <= (dsp + i < NDW) ? ddw[dsp + i] : '0;
      end
      if (GVU != 0) begin : gvu_drive             // the vector-unit sequencer: hand over the next operation when its precondition holds
        automatic int o = gpush % ((ngo > 0) ? ngo : 1); automatic bit more, elig;
        more = (g_loop != 0) ? (ncomplete < nj) : (gpush < ngo);
        elig = more && (go_pre[o] < 0 || complete[go_pre[o]]) && (cyc >= go_at[o]);
        if (elig && go_elig[o] < 0) go_elig[o] = cyc;
        gt_prev = gt_valid; gt_valid <= 1'b0;
        if (elig && gt_ready && !gt_prev && (gpush - gcur) < 2) begin
          gt_crit <= 1'(go_crit[o]); n_crit_ops += go_crit[o];
          gt_valid <= 1'b1; gt_op <= 4'(go_op[o]); gt_base <= {L0AWD'(go_d[o]), L0AWD'(go_s1[o]), L0AWD'(go_s0[o])}; gt_words <= 16'(go_words[o]);
          gt_glg <= {4'(go_glg[o][2]), 4'(go_glg[o][1]), 4'(go_glg[o][0])}; gt_g0 <= {8'(go_g0[o][2]), 8'(go_g0[o][1]), 8'(go_g0[o][0])};
          go_push[o] = cyc + 1;
          ev("gvu_start", go_pre[o], 0, "", gpush, "", go_words[o] * L0WB);
          if (gcur == gpush) gv_begin(o);
          gpush++;
        end
      end
      begin : seg_adv
        automatic bit adv = 1; automatic int nxt_seg = 1 << 30;
        for (int p = 0; p < 2; p++) begin
          if (!(dstate[p] == D_NEXT || dstate[p] == D_DONE)) adv = 0;
          else if (dpos[p] < pc[p]) begin
            if (j_seg[pl[p][dpos[p]]] <= seg_cur) adv = 0;          // a tile of the current segment is still to be issued
            if (j_seg[pl[p][dpos[p]]] < nxt_seg) nxt_seg = j_seg[pl[p][dpos[p]]];
          end
        end
        if (adv && nxt_seg != (1 << 30)) seg_cur = nxt_seg;
      end
      // load port: 0 round robin per slice, 1 partition 0 first (as the phase-4 PE), 2 round robin per tile (a tile's slices are not interleaved with the other partition's)
      o0 = oldest(0); o1 = oldest(1);       // 3: the partition whose pending beat has waited longest
      p0 = (o_ldpol == 0) ? (ldrr ? 1 : 0) : (o_ldpol == 1) ? 0 : (o_ldpol == 3 && o0 != o1) ? ((o0 < o1) ? 0 : 1) : (ldown >= 0) ? ldown : (1 - ldlast);
      for (int s = 0; s < 2; s++) begin
        automatic int p = s ? (1 - p0) : p0;
        guard = 0; again = 1;
        while (again && guard < 8) begin seq_step(p, again); guard++; end
      end
      if (cyc_L[0] || cyc_L[1]) ldrr = ~ldrr;
      // sink and stall patterns for the next cycle
      rnd = nxt(nxt(nxt(rnd)));
      case (o_sinkmode)
        1: sink_ready <= (int'(rnd[7:4]) < o_sinkp);
        2: sink_ready <= ((cyc % o_sinkn) == 0);
        default: sink_ready <= 1'b1;
      endcase
      stall <= (o_stall != 0) ? {rnd[9] & rnd[13], rnd[17] & rnd[21]} : 2'b00;
      if (cyc > o_maxcyc) begin $display("ERROR: timeout at cycle %0d (%0d of %0d tiles complete)", cyc, ncomplete, nj); errors++; running = 0; fin_req = 1; end
      else if (ncomplete == nj && busy == 2'b00 && int'(f_level) == 0 && !l0_valid && !wk_busy && (GVU == 0 || (!gv_busy && !gt_valid && gcur == gpush && (g_loop != 0 || gpush == ngo)))) begin running = 0; fin_req = 1; end
      else if (o_rst != 0 && cyc == o_rst) begin running = 0; rst_n <= 1'b0; rst_hold = 3; start <= 2'b00; s_ld_valid <= '0; ev("reset", -1, 0, "", 0, "", 0); nresets++; end
    end else if (rst_hold > 0) begin
      rst_hold--;
      if (rst_hold == 0) begin rst_n <= 1'b1; seq_init(); running = 1; end
    end
  end

  // The end of a run is handled half a cycle later, in its own process: the bank contents are compared after the writes of
  // the last edge have landed. (No delay may be put into the clocked bench block itself: with a timing control in it the
  // simulator drops one of two non-blocking assignments made by the same statement in one time step, e.g. both `start` bits.)
  bit fin_req = 0; int fin_st = 0;
  always @(negedge clk) if (fin_req) begin
    if (fin_st == 0) begin check_go = 1; fin_st = 1; end
    else finish_run();
  end
  int l0_mis = 0;
  task automatic finish_run;
    if (L0NB != 0) begin                      // every bank word against the image (preload + accepted writes)
      for (int b = 0; b < L0NB; b++) l0_mis += l0_err[b];
      if (l0_mis != 0) begin errors++; $display("ERROR: %0d L0 words differ from the expected contents", l0_mis); end
      for (int q = 0; q < NP; q++) if (bq_r[q] != bq_w[q]) begin errors++; $display("ERROR: port %0d: %0d descriptors without a beat", q, bq_w[q] - bq_r[q]); end
      if (DMA != 0 && INGQ != 0 && (lk_sent != dwtot || int'(ig_level) != 0)) begin errors++; $display("ERROR: link: %0d of %0d words accepted, %0d left in the ingress buffer", lk_sent, dwtot, ig_level); end
      if (DMA != 0 && (dcur != ndo || dexp.size() != 0 || dm_busy)) begin errors++; $display("ERROR: DMA: %0d of %0d transfers done, %0d words not written", dcur, ndo, dexp.size()); end
      if (GVU != 0 && (gcur != gpush || g_open || gv_busy || (g_loop == 0 && gcur != ngo))) begin errors++; $display("ERROR: vector-unit client: %0d of %0d operations done (%0d handed over)", gcur, ngo, gpush); end
      if (WBK != 0 && (n_wk_words != n_wk_exp || wrow_tg >= 0)) begin errors++; $display("ERROR: result writer: %0d words written, %0d expected; a row left: %0d", n_wk_words, n_wk_exp, wrow_tg >= 0); end
    end
    if (ndone != ncomplete + 0 && nresets == 0) begin errors++; $display("ERROR: %0d done pulses for %0d tiles", ndone, ncomplete); end
    for (int t = 0; t < nj; t++) if (!complete[t] || rows_wb[t] != j_m[t]) begin errors++; if (errors < 20) $display("ERROR: tile %0d incomplete (%0d rows)", t, rows_wb[t]); end
    $display("CNT cycles %0d", last_cyc);
    $display("CNT tiles %0d", ncomplete);
    $display("CNT resets %0d", nresets);
    for (int p = 0; p < 2; p++) begin
      for (int c = 0; c < 14; c++) $display("CNT cls_p%0d_%s %0d", p, CLS[c], n_cls[p][c]);
      $display("CNT macs_p%0d %0d", p, macs_tot[p]);
      $display("CNT compute_cycles_p%0d %0d", p, n_Cp[p]);
      $display("CNT drain_cycles_p%0d %0d", p, n_Dp[p]);
      $display("CNT compute_drain_cycles_p%0d %0d", p, n_CDp[p]);
      $display("CNT load_cycles_p%0d %0d", p, n_Lp[p]);
      $display("CNT load_compute_cycles_p%0d %0d", p, n_LCp[p]);
      $display("CNT load_compute_drain_cycles_p%0d %0d", p, n_LCDp[p]);
      $display("CNT next_tile_compute_drain_cycles_p%0d %0d", p, n_CDx[p]);
      $display("CNT next_tile_load_compute_drain_cycles_p%0d %0d", p, n_LCDx[p]);
      $display("CNT acc_rows_sum_p%0d %0d", p, acc_sum[p]);
      $display("CNT acc_rows_max_p%0d %0d", p, acc_max[p]);
    end
    for (int b = 0; b < 13; b++) $display("CNT flag_%s %0d", FLG[b], n_flag[b]);
    $display("CNT load_cycles %0d", n_L);
    $display("CNT compute_cycles %0d", n_C);
    $display("CNT drain_cycles %0d", n_D);
    $display("CNT writeback_cycles %0d", n_W);
    $display("CNT load_compute_cycles %0d", n_LC);
    $display("CNT compute_drain_cycles %0d", n_CD);
    $display("CNT load_drain_cycles %0d", n_LD);
    $display("CNT load_compute_drain_cycles %0d", n_LCD);
    $display("CNT mac_cells_max %0d", mac_max);
    $display("CNT fifo_level_sum %0d", fifo_sum);
    $display("CNT fifo_level_max %0d", fifo_max);
    $display("CNT operand_ctx_sum %0d", op_sum);
    $display("CNT operand_ctx_max %0d", op_max);
    $display("CNT bytes_loaded %0d", by_ld);
    $display("CNT bytes_reused %0d", by_reuse);
    $display("CNT bytes_acc_drained %0d", by_acc);
    $display("CNT bytes_result %0d", by_res);
    $display("CNT bytes_load_peak %0d", by_ld_peak);
    $display("CNT bytes_result_peak %0d", by_res_peak);
    $display("CNT sim_cycles %0d", cyc);
    if (o_prof != 0) begin
      for (int p = 0; p < 2; p++) begin
        for (int c = 0; c < ((o_prof >= 5) ? 19 : (o_prof >= 3) ? 18 : (o_prof == 2) ? 17 : 15); c++) $display("CNT cls2_p%0d_%s %0d", p, CLS2[c], n_cls2[p][c]);
        for (int k = 1; k < 3; k++) begin
          $display("CNT req_cycles_p%0d_%s %0d", p, (k == 1) ? "A" : "B", n_reqc[p][k]);
          $display("CNT req_bytes_p%0d_%s %0d", p, (k == 1) ? "A" : "B", n_reqb[p][k]);
          $display("CNT acc_bytes_p%0d_%s %0d", p, (k == 1) ? "A" : "B", n_accb[p][k]);
          $display("CNT txn_p%0d_%s %0d", p, (k == 1) ? "A" : "B", n_txn[p][k]);
        end
        $display("CNT wait_port_cycles_p%0d %0d", p, n_wport[p]);
        $display("CNT wait_gap_cycles_p%0d %0d", p, n_wgap[p]);
        $display("CNT frozen_cycles_p%0d %0d", p, n_frz[p]);
        $display("CNT frozen_row_conflict_cycles_p%0d %0d", p, n_frz_conf[p]);
        $display("CNT operand_starved_cycles_p%0d %0d", p, n_starve[p]);
      end
      $display("CNT fifo_full_cycles %0d", n_ffull);
      $display("CNT fifo_empty_cycles %0d", n_fempty);
      $display("CNT drain_valid_cycles %0d", n_ov);
      $display("CNT drain_fire_cycles %0d", n_ovr);
      $display("CNT writeback_valid_cycles %0d", n_wbv);
      $display("CNT sink_ready_cycles %0d", n_sinkr);
      $display("CNT operand_ctx_wait_cycles %0d", n_ctxfull);
      $display("CNT operand_ctx_empty_cycles %0d", n_ctxempty);
      $display("CNT transactions %0d", txn_id);
      if (o_prof >= 2) begin
        for (int q = 0; q < 2; q++) begin
          $display("CNT port%0d_beats %0d", q, n_beats[q]);
          $display("CNT port%0d_physical_bytes %0d", q, n_pphys[q]);
          $display("CNT port%0d_payload_bytes %0d", q, n_ppay[q]);
          $display("CNT port%0d_hold_cycles %0d", q, n_phold[q]);
          $display("CNT staging%0d_busy_cycles %0d", q, n_stage[q]);
          $display("CNT wait_source_cycles_p%0d %0d", q, n_wsrc[q]);
          $display("CNT wait_feeder_cycles_p%0d %0d", q, n_wrdy[q]);
          $display("CNT wait_landing_cycles_p%0d %0d", q, n_wland[q]);
        end
        if (o_prof >= 3) begin
          for (int b = 0; b < L0NBE; b++) begin
            $display("CNT l0_bank%0d_reads %0d", b, n_bank_rd[b]); $display("CNT l0_bank%0d_writes %0d", b, n_bank_wr[b]); $display("CNT l0_bank%0d_conflict_cycles %0d", b, n_bank_conf[b]);
          end
          for (int q = 0; q < 2; q++) begin
            $display("CNT l0_reader%0d_stall_cycles %0d", q, n_rd_stall[q]); $display("CNT l0_reader%0d_slots_sum %0d", q, n_rd_slots[q]); $display("CNT l0_reader%0d_slots_max %0d", q, rd_slots_max[q]);
            $display("CNT l0_reader%0d_descriptors %0d", q, n_desc[q]); $display("CNT wait_l0_cycles_p%0d %0d", q, n_wl0[q]);
          end
          $display("CNT l0_write_words %0d", n_wr_words); $display("CNT l0_write_wait_cycles %0d", n_wr_wait); $display("CNT l0_write_bytes %0d", n_wr_words * L0WB);
          $display("CNT l0_image_mismatches %0d", l0_mis);
          for (int c = 0; c < L0NWC; c++) begin
            $display("CNT wwait_c%0d_max %0d", c, ww_max[c]); $display("CNT wwait_c%0d_sum %0d", c, n_ww_sum[c]);
            for (int k = 0; k < 9; k++) $display("CNT wwait_c%0d_h%0d %0d", c, k, n_ww_hist[c][k]);
          end
          if (o_prof >= 4) begin
            $display("CNT wbk_rows %0d", n_wk_rows); $display("CNT wbk_words %0d", n_wk_words); $display("CNT wbk_payload_bytes %0d", n_wk_pay); $display("CNT wbk_physical_bytes %0d", n_wk_words * L0WB);
            $display("CNT wbk_lane_wait_cycles %0d", n_wk_wait); $display("CNT wbk_busy_cycles %0d", n_wk_busy); $display("CNT wbk_blocked_cycles %0d", n_wk_blk); $display("CNT wbk_result_path_hold_cycles %0d", n_wk_hold);
            $display("CNT wbk_row_wait_max %0d", wk_wait_max); $display("CNT wbk_lanes %0d", (WBK != 0) ? L0NWL : 0); $display("CNT bg_payload_bytes %0d", n_bg_pay); $display("CNT write_transactions %0d", wtx_id);
            for (int b = 0; b < L0NBE; b++) $display("CNT l0_bank%0d_ww_conflict_cycles %0d", b, n_bank_ww[b]);
            for (int p = 0; p < 2; p++) $display("CNT wait_dependency_cycles_p%0d %0d", p, n_wdep[p]);
            for (int p = 0; p < 2; p++) $display("CNT wait_converter_slot_cycles_p%0d %0d", p, n_cvw[p]);
          end
          if (o_prof >= 5) begin
            $display("CNT dma_transfers %0d", n_dm_ops); $display("CNT dma_words %0d", n_dm_words); $display("CNT dma_physical_bytes %0d", n_dm_words * L0WB); $display("CNT dma_payload_bytes %0d", n_dm_pay);
            $display("CNT dma_lane_wait_cycles %0d", n_dm_wait); $display("CNT dma_link_limited_cycles %0d", n_dm_lim); $display("CNT dma_no_region_cycles %0d", n_dm_noreg); $display("CNT dma_busy_cycles %0d", n_dm_busy);
            $display("CNT dma_words_taken %0d", n_dm_take); $display("CNT dma_scheduled_transfers %0d", ndo); $display("CNT dma_initial_resident_bytes %0d", res_init);
            $display("CNT resident_bytes_sum %0d", res_sum); $display("CNT resident_bytes_max %0d", res_max);
            for (int p = 0; p < 2; p++) $display("CNT wait_dma_cycles_p%0d %0d", p, n_wdma[p]);
            $display("CNT dma_ingress_millibytes_max %0d", dq_max); $display("CNT dma_ingress_millibytes_sum %0d", dq_sum);
            $display("CNT link_words_offered %0d", n_lk_off); $display("CNT link_words_accepted %0d", n_lk_acc); $display("CNT ingress_full_cycles %0d", n_lk_full); $display("CNT ingress_empty_cycles %0d", n_lk_empty);
            $display("CNT link_backpressure_cycles %0d", n_lk_bp); $display("CNT link_credit_starved_cycles %0d", n_lk_cstarve); $display("CNT upstream_production_stalled_cycles %0d", n_lk_pstall); $display("CNT ingress_level_sum %0d", n_lk_lvl);
            $display("CNT ingress_level_max %0d", lk_lvl_max); $display("CNT upstream_queue_max %0d", lk_uq_max); $display("CNT dma_busy_ingress_empty_cycles %0d", n_lk_starve); $display("CNT link_words_sent %0d", lk_sent);
            for (int k = 0; k < 6; k++) $display("CNT ingress_level_h%0d %0d", k, n_lk_hist[k]);
          end
        end
        if (o_prof >= 6) begin
          $display("CNT gvu_operations %0d", n_gv_ops); $display("CNT gvu_words_read %0d", n_gv_rd); $display("CNT gvu_words_written %0d", n_gv_wr); $display("CNT gvu_read_bytes %0d", n_gv_rd * L0WB); $display("CNT gvu_write_bytes %0d", n_gv_wr * L0WB);
          $display("CNT gvu_read_lane_wait_cycles %0d", n_gv_rwait); $display("CNT gvu_write_lane_wait_cycles %0d", n_gv_wwait); $display("CNT gvu_busy_cycles %0d", n_gv_busy); $display("CNT gvu_descriptors %0d", n_gv_desc);
          $display("CNT gvu_steps %0d", n_gv_step); $display("CNT gvu_reader_stall_cycles %0d", n_gv_stall); $display("CNT gvu_reader_slots_sum %0d", n_gv_slots); $display("CNT gvu_latency_sum %0d", n_gv_lat); $display("CNT gvu_latency_max %0d", gv_lat_max);
          $display("CNT gvu_last_done_cycle %0d", gv_last); $display("CNT gvu_listed_operations %0d", ngo); $display("CNT gvu_backlog_sum %0d", n_gv_back); $display("CNT same_cycle_read_write_hazards %0d", n_hazard);
          for (int b = 0; b < L0NBE; b++) begin $display("CNT gvu_bank%0d_reads %0d", b, n_gv_brd[b]); $display("CNT gvu_bank%0d_writes %0d", b, n_gv_bwr[b]); end
          for (int p = 0; p < 2; p++) $display("CNT wait_gvu_cycles_p%0d %0d", p, n_wgv[p]);
          $display("CNT gvu_critical_operations %0d", n_crit_ops);
        end
        $display("CNT a_buffer_writes %0d", n_awr);
        $display("CNT b_buffer_rows_written %0d", n_brow);
      end
      $fclose(ftx); $fclose(fcx); if (o_prof >= 4) $fclose(fwx); if (o_prof >= 5) $fclose(fdx); if (o_prof >= 6) $fclose(fgx);
    end
    $display("tb_mxs: OVL=%0d R=%0d C=%0d KMAX=%0d: %0d tiles, %0d cycles, %0d errors", OVL, R, C, KMAX, ncomplete, last_cyc, errors);
    $display("RESULT: %s", (errors == 0 && ncomplete == nj && nj > 0) ? "PASS" : "FAIL");
    $fclose(fev); if (o_cyc != 0) $fclose(fcy);
    $finish;
  endtask

  initial begin
    if (!$value$plusargs("vec=%s", vecfile)) vecfile = "tb/mx/p51_vec.txt";
    if (!$value$plusargs("out=%s", outpfx)) outpfx = "tb/mx/p51_out";
    void'($value$plusargs("ldgap=%d", o_ldgap)); void'($value$plusargs("sinkmode=%d", o_sinkmode)); void'($value$plusargs("sinkn=%d", o_sinkn));
    void'($value$plusargs("sinkp=%d", o_sinkp)); void'($value$plusargs("seed=%d", o_seed)); void'($value$plusargs("stall=%d", o_stall));
    void'($value$plusargs("cyc=%d", o_cyc)); void'($value$plusargs("rst=%d", o_rst)); void'($value$plusargs("maxcyc=%d", o_maxcyc)); void'($value$plusargs("ldpol=%d", o_ldpol));
    void'($value$plusargs("prof=%d", o_prof));
    void'($value$plusargs("ldord=%d", o_ldord)); void'($value$plusargs("ldskip=%d", o_ldskip)); void'($value$plusargs("srcmb=%d", o_srcmb));
    void'($value$plusargs("wrmb=%d", o_wrmb)); void'($value$plusargs("wrmode=%d", o_wrmode)); void'($value$plusargs("wrburst=%d", o_wrburst)); void'($value$plusargs("wrboff=%d", o_wrboff));
    void'($value$plusargs("wrgroup=%d", o_wrgroup)); void'($value$plusargs("wrbase=%d", o_wrbase)); void'($value$plusargs("wrspan=%d", o_wrspan)); void'($value$plusargs("wrmask=%d", o_wrmask));
    o_resglg = $clog2(L0NBE); void'($value$plusargs("resglg=%d", o_resglg)); void'($value$plusargs("resg0=%d", o_resg0));
    void'($value$plusargs("dmamb=%d", o_dmamb)); void'($value$plusargs("dmalanes=%d", o_dmalanes)); o_dmacap = L0NWL * L0WB; void'($value$plusargs("dmacap=%d", o_dmacap));
    for (int i = 0; i < NOP; i++) begin resA[i] = 0; resB[i] = 0; end
    for (int t = 0; t < NJ; t++) acc_t[t] = 0;
    if (DMA != 0 && (WBK == 0 || o_dmalanes > L0NWL || o_dmalanes < 1)) begin $display("ERROR: unsupported DMA configuration"); $display("RESULT: FAIL"); $finish; end
    void'($value$plusargs("lkmode=%d", o_lkmode)); void'($value$plusargs("lkpw=%d", o_lkpw)); void'($value$plusargs("lkper=%d", o_lkper)); void'($value$plusargs("lkon=%d", o_lkon)); void'($value$plusargs("lkburst=%d", o_lkburst));
    void'($value$plusargs("lkuq=%d", o_lkuq)); void'($value$plusargs("lkcl=%d", o_lkcl)); void'($value$plusargs("lkover=%d", o_lkover)); lk_cred = INGQ;
    for (int i = 0; i < 64; i++) lk_ret[i] = 0;
    if (INGQ != 0 && (o_lkpw < 1 || o_lkpw > INGNI || o_lkcl > 62 || INGQ < L0NWL)) begin $display("ERROR: unsupported link configuration"); $display("RESULT: FAIL"); $finish; end
    void'($value$plusargs("prw=%d", o_prw)); void'($value$plusargs("pdm=%d", o_pdm)); void'($value$plusargs("pgc=%d", o_pgc)); void'($value$plusargs("pgi=%d", o_pgi));
    void'($value$plusargs("wurg=%d", o_wurg)); void'($value$plusargs("dmaper=%d", o_dmaper)); void'($value$plusargs("dmaon=%d", o_dmaon));
    void'($value$plusargs("gvuvl=%d", o_gvuvl)); void'($value$plusargs("gvugap=%d", o_gvugap)); gcfg_vl = GVW'(o_gvuvl); gcfg_gap = 8'(o_gvugap);
    for (int t = 0; t < NJ; t++) gv_need[t] = -1;
    for (int i = 0; i < NGO; i++) go_elig[i] = -1;
    for (int l = 0; l < 16; l++) for (int st = 0; st < 4; st++) g_pv[l][st] = 0;
    if (GVU != 0 && (WBK == 0 || o_gvuvl < 1 || o_gvuvl > L0NL || o_gvuvl > L0NWL || o_rst != 0)) begin $display("ERROR: unsupported vector-unit client configuration"); $display("RESULT: FAIL"); $finish; end
    void'($value$plusargs("cvpol=%d", o_cvpol)); void'($value$plusargs("cvgap=%d", o_cvgap));
    for (int p = 0; p < 2; p++) begin cv_l[p] = -1; cv_t[p] = 0; cv_m[p] = 0; cv_pend[p] = 0; cv_nt[p] = 0; cv_nm[p] = 0; cv_iv[p] = 0; end
    void'($value$plusargs("wrlanes=%d", o_wrlanes)); void'($value$plusargs("resbf=%d", o_resbf)); cfg_bf = {2{o_resbf != 0}};
    for (int i = 0; i < NOP; i++) begin depA[i] = -1; depB[i] = -1; end
    for (int l = 0; l < 64; l++) begin bgv[l] = 0; wrow_got[l] = 0; end
    if (o_wrlanes > L0NWL || (WBK != 0 && (L0NB == 0 || o_rst != 0 || o_sinkmode != 0))) begin $display("ERROR: unsupported write configuration"); $display("RESULT: FAIL"); $finish; end
    void'($value$plusargs("srclat=%d", o_srclat)); void'($value$plusargs("srcp=%d", o_srcp)); void'($value$plusargs("uncon=%d", o_uncon));
    if (BWE < C || (BWE / C < BWR) || (KMAX % AWE) != 0 || (BWR > PF) || NP != ((TOPO == 0) ? 1 : 2) || (OVL == 0 && (NP != 1 || BWE != LD || PF != 1))) begin
      $display("ERROR: unsupported feeder configuration NP=%0d BW=%0d PF=%0d BWR=%0d TOPO=%0d", NP, BWE, PF, BWR, TOPO); $display("RESULT: FAIL"); $finish;
    end
`ifndef UNCON
    if (o_uncon != 0) begin $display("ERROR: +uncon needs a bench built with -DUNCON"); $display("RESULT: FAIL"); $finish; end
`endif
`ifdef WAVES
    begin string wf; if ($value$plusargs("wave=%s", wf)) begin $dumpfile(wf); $dumpvars(0, tb_mxs); end end
`endif
    rnd = 32'h9E37_79B9 ^ o_seed;
    for (int t = 0; t < NJ; t++) complete[t] = 0;
    load_vec();
    if (L0NB != 0) load_l0();
    if (GVU != 0) load_gvu();
    if (DMA != 0) begin
      load_dma();
      for (int i = 0; i < NOP; i++) begin if (depA[i] >= 0) resA[i] = 1; if (depB[i] >= 0) resB[i] = 1; end      // a chained block is in L0 when its producer has committed (the dependency wait)
    end
    fev = $fopen({outpfx, ".ev"}, "w");
    $fdisplay(fev, "cycle,event,tile,part,mode,buf,res,reason,arg");
    if (o_cyc != 0) begin
      fcy = $fopen({outpfx, ".cyc"}, "w");
      $fdisplay(fcy, "cycle,cls0,cls1,mac0,mac1,load_part,drain_part,writeback,fifo,acc_rows0,acc_rows1,operand_ctx,en0,en1,flags");
    end
    if (o_prof != 0) begin
      ftx = $fopen({outpfx, ".txn"}, "w");
      $fwrite(ftx, "txn_id,cycle,partition_id,tile_id,operand,buffer_id,block_id,ctx,index,elements,payload_bytes,interface_bytes,slice_capacity_bytes,first_request_cycle,wait_cycles,wait_port_cycles,wait_gap_cycles");
      if (o_prof >= 2) $fwrite(ftx, ",port_id,rows,segment,physical_bytes,beat_capacity_bytes,wait_source_cycles,wait_feeder_cycles");
      if (o_prof >= 3) $fwrite(ftx, ",descriptor_cycle,l0_cycles,l0_words");
      $fwrite(ftx, "\n");
      fcx = $fopen({outpfx, ".cx"}, "w");
      $fwrite(fcx, "cycle,port_valid,port_part,port_kind,port_ctx,port_tile,port_bytes,req0_kind,req0_bytes,req1_kind,req1_bytes,port_ready,seq0,seq1,a_ctx_occ,b_ctx_occ,a_use,b_use,staged,busy,en,stall_in,row_conflict,mac0,mac1,mac_tiles,acc_rows0,acc_rows1,ready_rows0,ready_rows1,drain_want,drain_valid,drain_ready,drain_part,fifo,fifo_full,fifo_empty,wb_valid,sink_ready,wb_fire,tiles_complete,pstate0,pstate1,launch");
      if (o_prof >= 3) cxh = ",l0_bank_read,l0_bank_write,l0_bank_conflict,l0_lane_request,l0_lane_grant,l0_lane_response,l0_slots0,l0_slots1,l0_reader_stall,l0_descriptor,l0_write_valid_ready";
      if (o_prof >= 2) $fwrite(fcx, ",port0_hold,port1_valid,port1_part,port1_kind,port1_bytes,port1_hold,physical_bytes,payload_bytes,a_buffer_writes,b_buffer_rows,staging_busy,source_limited,converter_contention,accepted_bytes0,accepted_bytes1");
      if (o_prof >= 4) begin
        cxh = {cxh, ",wb_lane_valid,wb_lane_grant,bg_lane_valid,bg_lane_grant,l0_bank_write_write_conflict,wb_row_held,wb_result_path_hold,wb_row_commit,wb_tile_commit,dependency_wait"};
        fwx = $fopen({outpfx, ".wtx"}, "w");
        $fdisplay(fwx, "id,client,tile_id,partition_id,row,first_request_cycle,commit_cycle,words,payload_bytes,physical_bytes,wait_lane_cycles,word_address");
      end
      if (o_prof >= 5) begin
        cxh = {cxh, ",dma_lane_valid,dma_lane_grant,dma_words_offered,dma_words_taken,dma_link_limited,dma_busy,dma_no_region,resident_bytes,dma_wait"};
        fdx = $fopen({outpfx, ".dtx"}, "w");
        $fdisplay(fdx, "id,operand,block_id,slot,words,payload_bytes,physical_bytes,after_tile,eligible_cycle,descriptor_cycle,first_word_cycle,done_cycle,wait_lane_cycles,link_limited_cycles");
      end
      if (o_prof >= 6) begin
        cxh = {cxh, ",gvu_read_valid,gvu_read_grant,gvu_write_valid,gvu_write_grant,gvu_busy,gvu_reader_slots,gvu_reader_stall,gvu_descriptor,gvu_step,gvu_done,gvu_outstanding,gvu_critical,write_wait_age_max,link_words_offered,link_words_accepted,ingress_level_words,upstream_queue_words,link_credits"};
        fgx = $fopen({outpfx, ".gtx"}, "w");
        $fdisplay(fgx, "id,list_index,op,words,words_read,words_written,after_tile,not_before_cycle,eligible_cycle,descriptor_cycle,first_grant_cycle,done_cycle,read_wait_lane_cycles,write_wait_lane_cycles");
      end
      $fwrite(fcx, "%s\n", cxh);
    end
    repeat (4) @(posedge clk);
    rst_n <= 1'b1;
    @(posedge clk);
    seq_init();
    running = 1;
  end
endmodule
