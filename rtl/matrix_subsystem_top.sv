// Matrix / L0 subsystem of the AIX v2 processing element (PE-0, docs/02_pe_architecture.md).
//
// NEW IN THIS REPOSITORY. In aix-arch the modules below were wired together only inside the bench tb/mx/tb_mxs.sv (here
// sim/sv/mx/tb_mxs.sv, unchanged). This file is that wiring and nothing else, as a synthesizable module, so that the
// same hardware can be driven by the C++ harness (sim/cpp) and synthesized as one block. It contains no logic of its own
// beyond what the bench had in continuous assignments: the concatenation of the write clients, the two-bit priority
// levels of the write arbiter, the urgency threshold of the result FIFO and the lane limit of the ingress buffer's output.
//
//   feeder's L0 readers (NP) --> mx_feed --> mx_stream --> drain_fwd (result FIFO) --> l0_wback --+
//            ^                                                                                    |
//            +---------------------------- l0_banked (NB banks, 1R1W) <-----------------------------+
//                                              ^   ^        ^
//                  l0_ingress --> l0_dma ------+   |        +---- external write client (lowest priority)
//                  (l0_ingress_sel: the organisation INGORG; 0 = l0_ingress itself)
//                                         l0_vsyn (synthetic vector-unit traffic; read client and write client)
//
// Configuration covered: the streaming engine (mx_stream; NC operand contexts), a banked L0 (NB >= 1) and the result
// writer are always present; the DMA (DMA), the ingress buffer (INGQ, needs DMA) and the synthetic vector client (GVU)
// are optional. The phase-4 engine (mx_engine), the ideal operand source and the ideal result sink of the bench are not
// reachable from this module; the SV bench remains the reference for those.
//
// What is NOT in here (see docs/11_known_limitations.md): the sequencer that owns the operand contexts and issues tiles,
// the DMA scheduler, the refill link, L1, the vector unit, a programmable epilogue, the command processor. Their place is
// taken by the ports of this module, which the C++ harness drives.
//
// Parameter names follow the bench (tb_mxs) so that one configuration builds both.
module matrix_subsystem_top #(
  parameter R = 8, parameter C = 8, parameter KMAX = 16, parameter RW = 4, parameter CW = 4, parameter KW = 5,
  parameter NC = 2,                        // operand contexts of the engine
  parameter F = 4, parameter FW = 3,       // result FIFO rows
  parameter TW = 10,
  parameter NP = 1, parameter BW = 0, parameter PF = 1, parameter BWR = 1, parameter TOPO = 0, parameter DENSE = 0,      // operand feeder (BW = 0: max(KMAX, C))
  parameter L0NB = 4, parameter L0WB = 8, parameter L0DEPTH = 64, parameter L0RLAT = 1, parameter L0TP = 1, parameter L0MAP = 0, parameter L0RB = 6,
  parameter L0ARB = 0, parameter L0ACC = 1, parameter L0FIX = 0, parameter L0MASKG = 1, parameter L0RDW = 0,
  parameter NCB = 1, parameter CARB = 0,   // converter banks and their arbitration
  parameter DMA = 0, parameter GVU = 0,
  parameter L0RARB = 0, parameter L0RBND = 8,
  parameter INGQ = 0, parameter INGNI = 16,
  parameter INGORG = 0,                    // organisation of the DMA ingress buffer (PE-1.2 candidates, rtl/dma/l0_ingress_sel.v): 0 A generalized FIFO (the reference), 1 B, 2 C, 3 D, 4 E
  parameter L0WBND = 0, parameter L0WARB = 0, parameter L0WFIX = 0,
  // PE-1.3 (docs/25, docs/26); every default is the subsystem as it was: no read-out engine, the imported interconnect l0_banked
  parameter L0RX = 0,                      // 1: the extended read interconnect rtl/memory/l0_banked_rx.v with the read policy L0RPOL (0 R0, 1 R1, 2 R2, 3 R3; bound L0RBND)
  parameter L0RPOL = 0,
  parameter DMAO = 0,                      // 1: the DMA read-out engine rtl/dma/l0_dma_out.v (needs L0RX = 1): one more read client, after the vector client
  parameter DOISS = 0, parameter DONL = 4, parameter DORW = 16, parameter DOEGQ = 0, parameter DONO = 4,      // issue organisation (0 ordered, 1 tagged), read lanes, response store words, egress FIFO words, egress port words
  parameter DMADQ = 2, parameter DODQ = 2, parameter DOCQ = 4,                                                 // descriptor queues of the two engines; read-out descriptors started and not complete
  // PE-1.4 (docs/30); the default is the subsystem as it was: no L1 RTL, the two DMA links are the ports of this module
  parameter L1 = 0,                        // 1: the L1 memory subsystem rtl/l1/l1_top.v; its port 0 is wired to the two DMA links (needs the DMA with its ingress buffer)
  parameter L1NB = 8, parameter L1DEPTH = 512, parameter L1MASKG = 1, parameter L1TP = 1, parameter L1RLAT = 1,      // banks, words per bank (of L0WB bytes), bytes per mask bit, 1RW (0) or 1R1W (1), read latency
  parameter L1NP = 1,                      // ports of the L1 (port 0: this PE; the others leave this module as xs_*)
  parameter L1NLR = 4, parameter L1NLW = 4, parameter L1RQ = 4, parameter L1WQ = 4, parameter L1RB = 16, parameter L1WF = 16,      // per channel: lanes, outstanding requests, reorder store, receive FIFO
  parameter L1POL = 1, parameter L1BND = 16,                                                                           // bank arbitration over the channels (as L0RPOL), its bound
  // PE-1.4 closure (docs/39); the defaults are the subsystem as it was at the tag pe1_4-initial
  parameter L1CV = 1,                      // port contract of the L1: 1 version 1 (docs/31); 2 version 2: refusal of illegal requests, a window, a flush handshake and an epoch per port; the L1 has its own reset l1_rst_n
  parameter DMAC = 0,                      // DMA contract: 0 versions 1 / 2 (the harness issues the L1 read request; rtl/dma/l0_dma.v writes); 1 version 3: rtl/dma/l0_dma_in.v issues the read request and writes under a byte mask,
                                           // rtl/dma/l0_dma_out_guard.v validates read-out descriptors, rtl/dma/dma_link.v does the flush handshake of port 0 (needs L1 = 1, L1CV = 2, DMAO = 1)
  parameter L1ORG = 0,                     // organisation of the L1 channels' stores (docs/43; experimental): bit 0 lane-banked read store (rtl/l1/l1_rd_lb.v), bit 1 lane-local write stores (rtl/l1/l1_wr_ll.v, needs L1CV = 2); 0 the reference
  parameter DIDQ = 4, parameter DIOQ = 1,  // version 3, DMA-IN: descriptors accepted and not reported; issued to the L1 and not written completely (1: one descriptor at a time; more: pipelined request generation)
  // PE-1.5d (docs/60, docs/61; EXPERIMENTAL, nothing selected; all zero: the subsystem of the tag pe1_4-closure). They need L1 = 1 and L1CV = 2.
  parameter L1CFGV = 0,                    // 1: validated configuration (mechanism M1, rtl/l1/l1_cfg.v): a window reaches a port only as a valid update (cfg_l1v); no clipping; no opening without one
  parameter L1OWN = 0,                     // 1: region ownership (rtl/l1/l1_own.v, rtl/l1/l1_front.v): tokens on every request, region control channels, DENIED; needs DMAC = 1; the read-out
                                           // engine and its guard are then the variants B (rtl/dma/l0_dma_out_b.v, rtl/dma/l0_dma_out_guard_b.v)
  parameter L1OWNR = 8, parameter L1OWNGW = 4,      // entries of the region table; generation width
  parameter L1OWNPR = 0, parameter L1OWNRC = 0, parameter L1OWNRB = 0,     // PE-1.5d.1 (docs/60 section 18.2): registered permission check; registered control operations (both 0: the combinational reference)
  // PE-1.5 stage e (docs/72, docs/73; EXPERIMENTAL): SYSA = 1 puts the system-side agent rtl/sys/sys_agent.v on L1 port 1 (needs L1NP = 2, L1OWN = 1): the xs_* request pins
  // of port 1 are then not used and the sa_* pins are its software side and its external side.
  parameter SYSA = 0, parameter SAOPQ = 4, parameter SARSQ = 4, parameter SAFW = 2, parameter SAFR = 2, parameter SACR = 4, parameter SACRM = 1, parameter SARSRR = 0,
  parameter DOBYP = 0,                     // variant B engine: 1 a descriptor authorized while the read stage is free starts in that cycle
  // derived (do not override)
  parameter LD = (KMAX > C) ? KMAX : C,
  parameter BWE = (BW == 0) ? LD : BW,
  parameter AWE = (BWE < KMAX) ? BWE : KMAX,
  parameter SWW = (KMAX / AWE > 1) ? $clog2(KMAX / AWE) : 1,
  parameter PWW = $clog2(PF + 1),
  parameter NAWW = (TOPO == 2) ? 2 : 1,
  parameter NU = (TOPO == 2) ? 2 : 1,
  parameter BUSB = BWE * 2,
  parameter L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1),
  parameter L0AWD = (L0NB * L0DEPTH > 1) ? $clog2(L0NB * L0DEPTH) : 1,
  parameter L0TGW = (L0RB > 1) ? $clog2(L0RB) : 1,
  parameter L0NWW = $clog2(L0NL + 1), parameter L0SHW = (L0WB > 1) ? $clog2(L0WB) : 1, parameter L0NBW = $clog2(BUSB + 1),
  parameter MW = 4 + KW + SWW + (KW + 1) + PWW + 3,
  parameter L0NWL = (C*4 + L0WB - 1) / L0WB,
  parameter L0NWC = 2 + ((DMA != 0) ? 1 : 0) + ((GVU != 0) ? 1 : 0),
  parameter L0NWX = L0NWC * L0NWL, parameter L0MKW = L0WB / L0MASKG,
  parameter DCW = $clog2(L0NWL + 1),
  parameter L0NRC = NP + ((GVU != 0) ? 1 : 0),
  parameter GVW = $clog2(((L0NL > L0NWL) ? L0NL : L0NWL) + 1),
  parameter IGW = $clog2(INGNI + 1), parameter IGC = (INGQ > 0) ? $clog2(INGQ + 1) : 1,
  parameter RSW = 8, parameter RNBW = $clog2(C*4 + 1),
  parameter DOTG = (DORW > 1) ? $clog2(DORW) : 1, parameter L0TGX = (DMAO != 0 && DOTG > L0TGW) ? DOTG : L0TGW,
  parameter L0NX = (DMAO != 0) ? DONL : 0, parameter L0NCL = L0NRC + ((DMAO != 0) ? 1 : 0), parameter L0TL = L0NRC * L0NL + L0NX,
  parameter DOLB = $clog2(L0WB + 1), parameter DOOW = $clog2(DONO + 1), parameter DOSC = $clog2(DORW + 1),
  parameter L1XP = (L1NP > 1) ? L1NP - 1 : 1, parameter L1BWD = (L1NB > 1) ? $clog2(L1NB) : 1, parameter L1DW = (L1DEPTH > 1) ? $clog2(L1DEPTH) : 1,
  parameter L1AWX = (L1NB * L1DEPTH > 1) ? $clog2(L1NB * L1DEPTH) : 1,
  parameter OWRW = (L1OWNR > 1) ? $clog2(L1OWNR) : 1, parameter OWTK = OWRW + L1OWNGW, parameter OWPW = (L1NP > 1) ? $clog2(L1NP) : 1
) (
  input  wire clk, input wire rst_n,
  // ---- operand beats: one descriptor per beat to the reader of a load port; the beat reaches the feeder some cycles later
  input  wire [NP-1:0] d_valid, input wire [NP*L0NWW-1:0] d_nw, input wire [NP*L0NL*L0AWD-1:0] d_addr, input wire [NP*L0SHW-1:0] d_shift,
  input  wire [NP*L0NBW-1:0] d_nbytes, input wire [NP*MW-1:0] d_meta,
  output wire [NP-1:0] d_ready, output wire [NP-1:0] d_rdy_nxt,
  // ---- tile issue (mx_stream)
  input  wire mode_req, input wire [1:0] start, input wire shared_b1,
  input  wire [RW:0] m0, input wire [RW:0] m1, input wire [KW:0] k0, input wire [KW:0] k1, input wire [CW:0] n0, input wire [CW:0] n1,
  input  wire [1:0] a_ctx, input wire [1:0] b_ctx, input wire [TW-1:0] tag0, input wire [TW-1:0] tag1, input wire [1:0] stall,
  output wire [1:0] ready, output wire [1:0] busy, output wire [1:0] done, output wire mode, output wire [3:0] a_use, output wire [3:0] b_use,
  // ---- result destination per tile (l0_wback) and result format
  input  wire [1:0] wd_valid, input wire [2*L0AWD-1:0] wd_base, input wire [2*RSW-1:0] wd_stride, input wire [2*RNBW-1:0] wd_nbytes, output wire [1:0] wd_ready,
  input  wire [1:0] cfg_bf, input wire [3:0] cfg_resglg, input wire [7:0] cfg_resg0,
  // ---- write arbitration: priority levels of the result writer, the DMA, a critical and an independent vector operation; FIFO urgency threshold
  input  wire [1:0] cfg_prw, input wire [1:0] cfg_pdm, input wire [1:0] cfg_pgc, input wire [1:0] cfg_pgi, input wire [FW:0] cfg_wurg,
  // ---- DMA: transfer descriptors; the source stream, either direct (INGQ = 0: ds_*) or through the ingress buffer (ig_*)
  input  wire dt_valid, input wire [L0AWD-1:0] dt_base, input wire [15:0] dt_words, input wire [3:0] dt_glg, input wire [7:0] dt_g0, output wire dt_ready,
  input  wire [DCW-1:0] ds_count, input wire [L0NWL*L0WB*8-1:0] ds_data, output wire [DCW-1:0] ds_take,
  input  wire [IGW-1:0] ig_count, input wire [INGNI*L0WB*8-1:0] ig_data, input wire [IGW-1:0] cfg_pw, input wire [DCW-1:0] cfg_dmalanes,
  output wire [IGW-1:0] ig_take, output wire [IGC-1:0] ig_free, output wire [IGC-1:0] ig_level,
  output wire dm_done, output wire dm_busy, output wire [DCW-1:0] dq_count,
  // ---- PE-1.3: read arbitration levels (R3) of the matrix readers, a critical and an independent vector operation, the DMA read-out; the epoch of the L1 link
  input  wire [1:0] cfg_rpm, input wire [1:0] cfg_rpgc, input wire [1:0] cfg_rpgi, input wire [1:0] cfg_rpd, input wire [1:0] cfg_epoch,
  // ---- PE-1.3: DMA read-out (DMAO): descriptors, the L1 write request, the egress stream, the commit acknowledgment, completion
  input  wire ot_valid, input wire [L0AWD-1:0] ot_base, input wire [15:0] ot_words, input wire [DOLB-1:0] ot_last, input wire [3:0] ot_glg, input wire [7:0] ot_g0,
  input  wire [31:0] ot_l1, input wire [7:0] ot_id, output wire ot_ready, output wire ot_err,
  output wire oh_valid, input wire oh_ready, output wire [31:0] oh_addr, output wire [15:0] oh_words, output wire [DOLB-1:0] oh_last, output wire [7:0] oh_id, output wire [1:0] oh_epoch,
  output wire [DOOW-1:0] eg_count, output wire [DONO*L0WB*8-1:0] eg_data, input wire [DOOW-1:0] eg_take,
  input  wire ok_valid, input wire [7:0] ok_id, input wire [1:0] ok_epoch,
  output wire od_done, output wire [7:0] od_id, output wire osr_valid, output wire [7:0] osr_id, output wire do_busy,
  output wire [DOSC-1:0] do_occ, output wire [DOSC-1:0] do_resv, output wire do_cwait, output wire do_drop, output wire do_kerr, output wire [DOSC+7:0] do_eglevel,
  output wire [DONL-1:0] oq_valid, output wire [DONL-1:0] oq_grant, output wire [DONL-1:0] os_valid, output wire [DONL*L0AWD-1:0] oq_addr,
  output wire [L0NB*L0NCL-1:0] b_rreq, output wire [L0NB*L0NCL-1:0] b_rgnt,
  // ---- synthetic vector-unit client: operation descriptors
  input  wire gt_valid, input wire [3:0] gt_op, input wire [3*L0AWD-1:0] gt_base, input wire [15:0] gt_words, input wire [11:0] gt_glg, input wire [23:0] gt_g0, input wire gt_crit,
  input  wire [GVW-1:0] gcfg_vl, input wire [7:0] gcfg_gap,
  output wire gt_ready, output wire gv_done, output wire gv_busy, output wire gv_stall, output wire gv_sdesc, output wire gv_sstep, output wire gv_crit,
  output wire [31:0] gv_chk, output wire [L0TGW:0] gv_slots,
  // ---- external write client of L0 (the lowest priority; the bench's background writer)
  input  wire [L0NWL-1:0] bg_valid, input wire [L0NWL*L0AWD-1:0] bg_addr, input wire [L0NWL*L0WB*8-1:0] bg_data, input wire [L0NWL*L0MKW-1:0] bg_mask,
  // ---- observation: handshakes and data of the internal interfaces (outputs only; nothing here feeds back)
  output wire [NP-1:0] ld_valid, output wire [NP-1:0] ld_ready, output wire [NP-1:0] ld_kind, output wire [NP*MW-1:0] o_meta,
  output wire [NP-1:0] rd_stall, output wire [NP*(L0TGW+1)-1:0] rd_slots,
  output wire [NP*L0NL-1:0] rq_valid, output wire [NP*L0NL-1:0] rq_grant, output wire [NP*L0NL-1:0] rs_valid, output wire [NP*L0NL*L0AWD-1:0] mq_addr,
  output wire [L0NB-1:0] b_rd, output wire [L0NB-1:0] b_wr, output wire [L0NB-1:0] b_conf, output wire [L0NB-1:0] b_wwc, output wire [L0NB*8-1:0] w_age,
  output wire [L0NWX-1:0] wr_valid, output wire [L0NWX-1:0] wr_ready, output wire [L0NWX*L0AWD-1:0] wr_addr, output wire [L0NWX*L0WB*8-1:0] wr_data, output wire [L0NWX*L0MKW-1:0] wr_mask,
  output wire [L0NL-1:0] gq_valid, output wire [L0NL-1:0] gq_grant, output wire [L0NL-1:0] gs_valid, output wire [L0NL*L0AWD-1:0] gq_addr, output wire [L0NL*L0WB*8-1:0] gs_data,
  output wire [NAWW-1:0] wa_valid, output wire [NAWW-1:0] wa_ctx, output wire [NAWW*RW-1:0] wa_row,
  output wire [2*BWR-1:0] wb_valid, output wire [2*BWR-1:0] wb_ctx, output wire [2*BWR*KW-1:0] wb_k, output wire [NU-1:0] b_pend, output wire [NU-1:0] b_rdy_nxt,
  output wire [1:0] out_valid, output wire [1:0] out_ready, output wire [RW-1:0] out_row, output wire [C*32-1:0] out_data, output wire out_last, output wire [TW-1:0] out_tag,
  output wire [RW-1:0] out1_row, output wire [C*32-1:0] out1_data, output wire out1_last, output wire [TW-1:0] out1_tag,
  output wire l0_valid, output wire gvu_valid, output wire o_part, output wire o_last, output wire [RW-1:0] o_row, output wire [C*32-1:0] o_data, output wire [FW:0] f_level,
  output wire wk_ready, output wire wk_cvalid, output wire wk_cpart, output wire wk_rc, output wire wk_busy
  // ---- PE-1.4 (docs/30, docs/31): the L1 memory subsystem (L1 = 1; without it these inputs are ignored and the outputs are zero). The read request of the
  // scheduler to port 0 (the PE's port); runtime limits and arbitration levels of every L1 port; the ports 1 .. L1NP - 1 as they are (the same
  // port as port 0; nothing is assumed about what drives them); the sticky illegal-request flag of every port
  , input wire l1q_valid, output wire l1q_ready, input wire [31:0] l1q_addr, input wire [15:0] l1q_words, input wire [DOLB-1:0] l1q_last
  , input wire [L1NP*IGW-1:0] cfg_l1iw, input wire [L1NP*DOOW-1:0] cfg_l1ew, input wire [L1NP*8-1:0] cfg_l1rmax, input wire [L1NP*8-1:0] cfg_l1wmax, input wire [L1NP*4-1:0] cfg_l1pri
  , input wire [L1XP-1:0] xs_rq_valid, output wire [L1XP-1:0] xs_rq_ready, input wire [L1XP*32-1:0] xs_rq_addr, input wire [L1XP*16-1:0] xs_rq_words, input wire [L1XP*DOLB-1:0] xs_rq_last
  , output wire [L1XP*IGW-1:0] xs_ig_count, output wire [L1XP*INGNI*L0WB*8-1:0] xs_ig_data, input wire [L1XP*IGW-1:0] xs_ig_take
  , input wire [L1XP-1:0] xs_wq_valid, output wire [L1XP-1:0] xs_wq_ready, input wire [L1XP*32-1:0] xs_wq_addr, input wire [L1XP*16-1:0] xs_wq_words, input wire [L1XP*DOLB-1:0] xs_wq_last
  , input wire [L1XP*8-1:0] xs_wq_id, input wire [L1XP*2-1:0] xs_wq_epoch
  , input wire [L1XP*DOOW-1:0] xs_eg_count, input wire [L1XP*DONO*L0WB*8-1:0] xs_eg_data, output wire [L1XP*DOOW-1:0] xs_eg_take
  , output wire [L1XP-1:0] xs_k_valid, output wire [L1XP*8-1:0] xs_k_id, output wire [L1XP*2-1:0] xs_k_epoch
  , output wire [L1NP-1:0] l1_illegal
  // ---- PE-1.4 closure (docs/39). With L1CV = 1 and DMAC = 0 these inputs are ignored and the outputs are zero.
  //   l1_rst_n: the reset of the L1 (L1CV = 2), apart from the PE's rst_n. cfg_l1wlo / cfg_l1whi: the window of every L1 port in word addresses, latched when the port opens.
  //   it_*: the direction-0 descriptor of contract version 3, whole (L0 region, L1 source address, valid bytes of the last word, identifier), with refusal; ic_*: its outcome.
  //   ot_code: the refusal code of a read-out descriptor (ot_err); oc_*: the outcome of a read-out descriptor. Status: 0 OK, 1 ABORTED, 2 REFUSED-LATE.
  //   lk_*: the link of port 0: up, an abort in this cycle, sticky link error, aborts so far. xs_fl_* and the refusals of the ports 1 .. L1NP - 1; l1_open: every port's state.
  , input wire l1_rst_n, input wire [L1NP*(L1AWX+1)-1:0] cfg_l1wlo, input wire [L1NP*(L1AWX+1)-1:0] cfg_l1whi
  , input wire it_valid, output wire it_ready, output wire it_err, output wire [2:0] it_code, input wire [L0AWD-1:0] it_base, input wire [15:0] it_words, input wire [DOLB-1:0] it_last,
    input wire [3:0] it_glg, input wire [7:0] it_g0, input wire [31:0] it_l1, input wire [7:0] it_id
  , output wire ic_valid, input wire ic_ready, output wire [7:0] ic_id, output wire [1:0] ic_status
  , output wire [2:0] ot_code, output wire oc_valid, input wire oc_ready, output wire [7:0] oc_id, output wire [1:0] oc_status
  , output wire lk_up, output wire lk_abort, output wire lk_error, output wire [7:0] lk_aborts
  , input wire [L1XP-1:0] xs_fl_req, output wire [L1XP-1:0] xs_fl_done, output wire [L1XP*2-1:0] xs_epoch, output wire [L1XP-1:0] xs_rq_err, output wire [L1XP*3-1:0] xs_rq_code,
    output wire [L1XP-1:0] xs_wq_err, output wire [L1XP*3-1:0] xs_wq_code, output wire [L1NP-1:0] l1_open
  // ---- PE-1.5d (docs/60). With L1CFGV = 0 and L1OWN = 0 these inputs are ignored and the outputs are zero.
  //   cfg_l1v: a configuration update of a port (cfg_l1wlo, cfg_l1whi, cfg_l1m: the managing right), answered in the same cycle by cfg_l1ok or cfg_l1err.
  //   it_tok, ot_tok: the token of a descriptor (entry in the low bits, generation above); ot_seal: seal the region at this descriptor's completion; oc_sealed.
  //   Outcome status 3: DENIED. xs_*_tok: the tokens of the requests of the ports 1 .. L1NP - 1; xs_*_code4: their refusal codes in 4 bits (8 OWNER, 9 STATE, 10 TOKEN,
  //   11 BOUNDS; xs_*_err covers them). xs_rc_*: the region control channels of those ports (op: 0 ACQUIRE, 1 SEAL, 2 RELEASE, 3 QUERY). Port 0's control channel
  //   carries only the seal by completion of the read-out guard. own_*: observation of the table; own_ovf, og_mismatch: sticky faults (never set); do_await: observation.
  , input wire [L1NP-1:0] cfg_l1v, input wire [L1NP-1:0] cfg_l1m, output wire [L1NP-1:0] cfg_l1ok, output wire [L1NP-1:0] cfg_l1err
  , input wire [OWTK-1:0] it_tok, input wire [OWTK-1:0] ot_tok, input wire ot_seal, output wire oc_sealed
  , input wire [L1XP*OWTK-1:0] xs_rq_tok, input wire [L1XP*OWTK-1:0] xs_wq_tok, output wire [L1XP*4-1:0] xs_rq_code4, output wire [L1XP*4-1:0] xs_wq_code4
  , input wire [L1XP-1:0] xs_rc_valid, output wire [L1XP-1:0] xs_rc_ready, input wire [L1XP*2-1:0] xs_rc_op, input wire [L1XP*OWRW-1:0] xs_rc_ent, input wire [L1XP*(L1AWX+1)-1:0] xs_rc_lo,
    input wire [L1XP*(L1AWX+1)-1:0] xs_rc_hi, input wire [L1XP*OWPW-1:0] xs_rc_wr, input wire [L1XP*L1NP-1:0] xs_rc_rdm, input wire [L1XP*L1OWNGW-1:0] xs_rc_gen
  // ---- PE-1.5 stage e: the system-side agent (SYSA = 1; zero and ignored otherwise). sa_o_*: operations; sa_r_*: responses; sa_x_*: the external request channel;
  //   sa_xi_*: the external data stream in (count / take); sa_xo_*: the external data stream out; observation: credits held, operations in flight, waits
  , input wire sa_o_valid, output wire sa_o_ready, input wire [2:0] sa_o_kind, input wire [31:0] sa_o_addr, input wire [15:0] sa_o_words, input wire [OWTK-1:0] sa_o_tok, input wire [7:0] sa_o_tag,
    input wire [L1AWX:0] sa_o_lo, input wire [L1AWX:0] sa_o_hi, input wire [OWPW-1:0] sa_o_wr, input wire [L1NP-1:0] sa_o_rdm
  , output wire sa_r_valid, input wire sa_r_ready, output wire [7:0] sa_r_tag, output wire [1:0] sa_r_status, output wire [3:0] sa_r_code, output wire [1:0] sa_r_state, output wire [L1OWNGW-1:0] sa_r_gen
  , output wire sa_x_valid, input wire sa_x_ready, output wire sa_x_dir, output wire [15:0] sa_x_words, output wire [7:0] sa_x_tag, output wire sa_x_flush
  , input wire [DOOW-1:0] sa_xi_count, input wire [DONO*L0WB*8-1:0] sa_xi_data, output wire [DOOW-1:0] sa_xi_take
  , output wire [IGW-1:0] sa_xo_count, output wire [INGNI*L0WB*8-1:0] sa_xo_data, input wire [IGW-1:0] sa_xo_take
  , output wire [7:0] sa_obs      // {wait for a response place, wait for a credit, drains in flight [1:0], refills in flight [1:0], (credits held by drains != 0), (by refills != 0)}
  , output wire [L1XP-1:0] xs_rc_rvalid      // the answer of a control operation of the ports 1 .. (with L1OWNRC = 0: its acceptance)
  , output wire [L1XP-1:0] xs_rc_err, output wire [L1XP*4-1:0] xs_rc_code, output wire [L1XP*2-1:0] xs_rc_state, output wire [L1XP*L1OWNGW-1:0] xs_rc_gout
  , output wire [L1OWNR*2-1:0] own_state, output wire [L1OWNR*L1OWNGW-1:0] own_gen, output wire [OWRW:0] own_used, output wire own_ovf, output wire og_mismatch, output wire do_await
`ifdef PE_PROTOCOL_MONITORS
  // ---- simulation-only contract monitors (rtl/interfaces/, docs/15): violations and transfers per channel; index list in sim/include/protocol_monitor.hpp
  , output wire [16*18-1:0] pm_viol, output wire [32*18-1:0] pm_cnt
  , output wire [16*6-1:0] pm2_viol, output wire [32*6-1:0] pm2_cnt      // PE-1.3 channels (index list at the monitors below)
  , output wire [16*8-1:0] pm3_viol                                      // PE-1.4: the L1 link monitor on port 0 (rtl/interfaces/l1_link_monitor.sv, checks 0 to 7); zero without the L1 RTL
`endif
`ifdef PE_L1_MODEL
  // ---- simulation only: the BEHAVIOURAL L1 model sim/models/l1_model.sv on the two DMA links (docs/25). With l1_on = 0 the links are the ports above, as without
  // this block; with l1_on = 1 the model drives the ingress link, takes the egress stream and the L1 write requests and gives the commit acknowledgments.
  , input wire l1_on, input wire [7:0] l1_rlat, input wire [7:0] l1_wlat, input wire [7:0] l1_klat, input wire [7:0] l1_clat, input wire [IGW-1:0] l1_iw, input wire [DOOW-1:0] l1_ew, input wire [3:0] l1_cw,
  input wire l1_shared, input wire [3:0] l1_sw, input wire [7:0] l1_rmax, input wire [7:0] l1_wmax, input wire [15:0] l1_wfifo, input wire l1_credit, input wire [15:0] l1_cred,
  input wire [15:0] l1_ion, input wire [15:0] l1_iper, input wire [7:0] l1_ithr, input wire [31:0] l1_iseed, input wire [15:0] l1_eon, input wire [15:0] l1_eper, input wire [7:0] l1_ethr, input wire [31:0] l1_eseed,
  input wire [31:0] l1_estall_at, input wire [31:0] l1_estall_len, input wire l1_flush,
  input wire l1_rq_valid, output wire l1_rq_ready, input wire [31:0] l1_rq_addr, input wire [15:0] l1_rq_words, input wire [DOLB-1:0] l1_rq_last,
  input wire l1_bd_we, input wire [31:0] l1_bd_addr, input wire [L0WB*8-1:0] l1_bd_wdata, output wire [7:0] l1_bd_rdata,
  output wire [IGW-1:0] l1_ig_count, output wire [DOOW-1:0] l1_eg_take, output wire l1_oh_ready, output wire l1_k_valid, output wire [7:0] l1_k_id, output wire [1:0] l1_k_epoch,
  output wire [3:0] l1_cm_count, output wire [4*32-1:0] l1_cm_addr, output wire [4*8-1:0] l1_cm_bytes,
  output wire l1_es_unavail, output wire l1_es_fifo, output wire l1_es_nohdr, output wire l1_is_unavail, output wire l1_is_credit, output wire [15:0] l1_wfifo_o, output wire [7:0] l1_wout, output wire [7:0] l1_rout
  // PE-1.4, simulation only: statistics of the L1 RTL (16 counters of 32 bits per port, then bank reads and bank writes; list at the counters below), and the
  // BEHAVIOURAL traffic source sim/models/l1_sys_traffic.sv on L1 port 1 (a proxy; with l1s_en = 0 port 1 is the xs_* ports)
  , output wire [L1NP*16*32+64-1:0] l1x_cnt
  , output wire [L1NP*2*32-1:0] l1x_chan      // PE-1.5 stage f, simulation only: per port the longest wait of its read channel and of its write channel AT ONE BANK'S ARBITER (the level at which the arbiters' bounds are stated)
  , output wire [L1NP*4*32-1:0] l1x_lane      // PE-1.5 stage f, simulation only: per port the longest wait of one read lane, of one write lane, the cycles a lane of the port asks, its lane grants
  , input wire l1s_en, input wire [15:0] l1s_rlen, input wire [15:0] l1s_wlen, input wire [15:0] l1s_gap, input wire [31:0] l1s_base, input wire [31:0] l1s_span, input wire [3:0] l1s_w
  , output wire [31:0] l1s_errors, output wire [31:0] l1s_reads, output wire [31:0] l1s_writes, output wire [31:0] l1s_wread, output wire [31:0] l1s_wwritten
`endif
`ifdef PE_SIM_PROBES
  // ---- simulation-only probes of engine state (hierarchical references; not part of the hardware interface) and a backdoor to the bank contents
  , output wire [1:0] p_en, output wire [1:0] p_want, output wire [1:0] p_pend, output wire [R-1:0] p_own, output wire [1:0] p_conf, output wire [1:0] p_launch,
  output wire [R*C-1:0] p_v, output wire [R-1:0] p_f,
  input  wire bd_we, input wire [L0AWD-1:0] bd_addr, input wire [L0WB*8-1:0] bd_wdata, output wire [L0WB*8-1:0] bd_rdata
`endif
);
  // ---------------------------------------------------------------- the two DMA links as the hardware sees them (the ports; in simulation the L1 model when l1_on)
  wire [IGW-1:0] ig_count_e; wire [INGNI*L0WB*8-1:0] ig_data_e; wire [DOOW-1:0] eg_take_e; wire oh_ready_e, ok_valid_e; wire [7:0] ok_id_e; wire [1:0] ok_epoch_e;
  // ---- PE-1.4: the L1 memory subsystem. Port 0: the read request of the scheduler, the ingress link, the L1 write request of the read-out engine, the egress
  // link, the acknowledgment. Ports 1 and above: xs_*.
  wire [IGW-1:0] r_ig_count; wire [INGNI*L0WB*8-1:0] r_ig_data; wire [DOOW-1:0] r_eg_take; wire r_oh_ready, r_k_valid, r_rq_ready; wire [7:0] r_k_id; wire [1:0] r_k_epoch;
  wire r_rq_valid; wire [31:0] r_rq_addr; wire [15:0] r_rq_words; wire [DOLB-1:0] r_rq_last;
  // ---- PE-1.4 closure: the PE's side of port 0 under contract version 3 (DMAC = 1); zero otherwise
  wire di_rq_valid, di_lk_err, pe_fl_req, lk_lrst_n; wire [31:0] di_rq_addr; wire [15:0] di_rq_words; wire [DOLB-1:0] di_rq_last;
  wire p0_rq_ready, p0_rq_err, p0_wq_err, p0_fl_done; wire [1:0] p0_epoch;      // from port 0 of the L1
  // ---- PE-1.5d: port 0's refusals for ownership, its active window (what the PE's controllers validate against), its tokens and its region control channel
  wire p0_rq_den, p0_wq_den; wire [L1AWX:0] p0_alo, p0_ahi; wire [OWTK-1:0] di_rq_tok, oh_tok; wire og_rc_valid, og_rc_ready, og_rc_err, og_rc_rvalid; wire [OWRW-1:0] og_rc_ent; wire [L1OWNGW-1:0] og_rc_gen;
  wire [L1XP-1:0] s_fl_req; wire [L1XP*2-1:0] s_epoch_o;                         // ports 1 and above: the flush request as driven; the ports' epochs
  wire l1r_n = (L1CV == 2) ? l1_rst_n : rst_n;                                  // the L1's reset
  wire dl_rst_n = (DMAC != 0) ? lk_lrst_n : rst_n;                              // reset of the read-out engine and of the ingress buffer: with version 3 also low in the cycle after a link abort
  wire mon_rst_n = dl_rst_n;                                                    // simulation monitors of the DMA paths: reset with them (the same as rst_n without version 3)
  wire [1:0] oh_epoch_cfg = (DMAC != 0) ? p0_epoch : cfg_epoch;                 // the epoch of the read-out engine: the port's own under version 3 (clause EP-3)
  wire [L1XP-1:0] s_rq_valid, s_wq_valid; wire [L1XP*32-1:0] s_rq_addr, s_wq_addr; wire [L1XP*16-1:0] s_rq_words, s_wq_words; wire [L1XP*DOLB-1:0] s_rq_last, s_wq_last; wire [L1XP*8-1:0] s_wq_id; wire [L1XP*2-1:0] s_wq_epoch;
  wire [L1XP*IGW-1:0] s_ig_take; wire [L1XP*DOOW-1:0] s_eg_count; wire [L1XP*DONO*L0WB*8-1:0] s_eg_data;
  generate
    if (L1 != 0) begin : g_l1
      if (DMA == 0 || INGQ == 0) begin : g_illegal PE_ILLEGAL_PARAMETERS_L1_needs_the_DMA_with_its_ingress_buffer u(); end
      localparam TGW1 = (L1RB > 1) ? $clog2(L1RB) : 1; localparam FPW1 = (L1WF > 1) ? $clog2(L1WF) : 1; localparam AW1 = (L1NB * L1DEPTH > 1) ? $clog2(L1NB * L1DEPTH) : 1;
      wire [L1NP-1:0] a_rq_valid, a_rq_ready, a_wq_valid, a_wq_ready, a_k_valid; wire [L1NP*32-1:0] a_rq_addr, a_wq_addr; wire [L1NP*16-1:0] a_rq_words, a_wq_words; wire [L1NP*DOLB-1:0] a_rq_last, a_wq_last;
      wire [L1NP*8-1:0] a_wq_id, a_k_id; wire [L1NP*2-1:0] a_wq_epoch, a_k_epoch; wire [L1NP*IGW-1:0] a_ig_count, a_ig_take; wire [L1NP*INGNI*L0WB*8-1:0] a_ig_data;
      wire [L1NP*DOOW-1:0] a_eg_count, a_eg_take; wire [L1NP*DONO*L0WB*8-1:0] a_eg_data;
      wire [L1NP*8-1:0] o_rout, o_wout; wire [L1NP*(TGW1+1)-1:0] o_rocc, o_rinfl; wire [L1NP*(FPW1+1)-1:0] o_wfifo; wire [L1NP-1:0] o_rwwin, o_rwarb, o_rwlink, o_wwarb, es_fifo, es_nohdr;
      wire [L1NP*L1NLR-1:0] ob_rvalid, ob_rgrant; wire [L1NP*L1NLW-1:0] ob_wvalid, ob_wgrant; wire [L1NP*L1NLW*AW1-1:0] ob_waddr; wire [L1NP*L1NLW*(L0WB/L1MASKG)-1:0] ob_wmask;
      wire [L1NB-1:0] lb_rd, lb_wr; wire [L1NB*2*L1NP-1:0] lb_req, lb_gnt;
      if (DMAC != 0 && (L1CV != 2 || DMAO == 0)) begin : g_illegal_c PE_ILLEGAL_PARAMETERS_DMAC_needs_L1CV_2_and_DMAO u(); end
      wire [L1NP-1:0] a_fl_req, a_fl_done, a_rq_err, a_wq_err; wire [L1NP*2-1:0] a_epoch; wire [L1NP*3-1:0] a_rq_code, a_wq_code;
      // PE-1.5d: between the clients (a_*) and the L1 (f_*: what its guards get; g_*: what they answer) the front rtl/l1/l1_front.v, if configured
      wire [L1NP-1:0] f_rq_valid, f_wq_valid, f_fl_req, g_rq_err, g_wq_err; wire [L1NP*3-1:0] g_rq_code, g_wq_code; wire [L1NP*(L1AWX+1)-1:0] f_wlo, f_whi, f_alo, f_ahi;
      wire [L1NP-1:0] c_rq_ready, c_wq_ready, a_rc_rvalid; wire [L1NP*32-1:0] g_rq_addr, g_wq_addr; wire [L1NP*16-1:0] g_rq_words, g_wq_words;      // the clients' ready (the front's when it is there) and the answers of the control channel
      wire [L1NP*4-1:0] a_rq_code4, a_wq_code4, a_rc_code; wire [L1NP*OWTK-1:0] a_rq_tok, a_wq_tok; wire [L1NP-1:0] a_rc_valid, a_rc_ready, a_rc_err; wire [L1NP*2-1:0] a_rc_op, a_rc_state;
      wire [L1NP*OWRW-1:0] a_rc_ent; wire [L1NP*(L1AWX+1)-1:0] a_rc_lo, a_rc_hi; wire [L1NP*OWPW-1:0] a_rc_wr; wire [L1NP*L1NP-1:0] a_rc_rdm; wire [L1NP*L1OWNGW-1:0] a_rc_gen, a_rc_gout;
      assign a_rq_tok[0 +: OWTK] = di_rq_tok; assign a_wq_tok[0 +: OWTK] = oh_tok;
      assign a_rc_valid[0] = og_rc_valid; assign a_rc_op[1:0] = 2'd1; assign a_rc_ent[0 +: OWRW] = og_rc_ent; assign a_rc_lo[0 +: L1AWX+1] = '0; assign a_rc_hi[0 +: L1AWX+1] = '0; assign a_rc_wr[0 +: OWPW] = '0;
      assign a_rc_rdm[0 +: L1NP] = '0; assign a_rc_gen[0 +: L1OWNGW] = og_rc_gen; assign og_rc_ready = a_rc_ready[0]; assign og_rc_err = a_rc_err[0]; assign og_rc_rvalid = a_rc_rvalid[0];
      assign p0_rq_den = a_rq_err[0] && a_rq_code4[3]; assign p0_wq_den = a_wq_err[0] && a_wq_code4[3]; assign p0_alo = f_alo[L1AWX:0]; assign p0_ahi = f_ahi[L1AWX:0];
      // ---- PE-1.5 stage e: the system-side agent on port 1
      wire [L1NP-1:0] fc_v, fc_m; wire [L1NP*(L1AWX+1)-1:0] fc_lo, fc_hi;      // the configuration updates as the front gets them
      wire sg_rq_valid, sg_wq_valid, sg_rc_valid, sg_cfg_valid, sg_cfg_m, sg_fl_req; wire [31:0] sg_rq_addr, sg_wq_addr; wire [15:0] sg_rq_words, sg_wq_words; wire [OWTK-1:0] sg_rq_tok, sg_wq_tok; wire [7:0] sg_wq_id;
      wire [1:0] sg_wq_epoch, sg_rc_op; wire [IGW-1:0] sg_ig_take; wire [DOOW-1:0] sg_eg_count; wire [DONO*L0WB*8-1:0] sg_eg_data; wire [OWRW-1:0] sg_rc_ent; wire [L1AWX:0] sg_rc_lo, sg_rc_hi, sg_cfg_lo, sg_cfg_hi;
      wire [OWPW-1:0] sg_rc_wr; wire [L1NP-1:0] sg_rc_rdm; wire [L1OWNGW-1:0] sg_rc_gen;
      if (SYSA != 0) begin : g_sysa
        if (L1NP != 2 || L1OWN == 0) begin : g_illegal_s PE_ILLEGAL_PARAMETERS_SYSA_needs_L1NP_2_and_L1OWN u(); end
        wire [$clog2(SACR+1)-1:0] ob_crw, ob_crr; wire [((SAFW > 1) ? $clog2(SAFW) : 1):0] ob_fw; wire [((SAFR > 1) ? $clog2(SAFR) : 1):0] ob_fr; wire ob_wc, ob_wr;
        sys_agent #(.WB(L0WB), .NI(INGNI), .NO(DONO), .OPQ(SAOPQ), .RSQ(SARSQ), .FW(SAFW), .FR(SAFR), .CR(SACR), .CRM(SACRM), .RSRR(SARSRR), .TKW(OWTK), .RW(OWRW), .GW(L1OWNGW), .AW1(L1AWX + 1), .PW(OWPW), .NP(L1NP), .TGW(8)) u_sa (.clk(clk), .rst_n(rst_n),
          .o_valid(sa_o_valid), .o_ready(sa_o_ready), .o_kind(sa_o_kind), .o_addr(sa_o_addr), .o_words(sa_o_words), .o_tok(sa_o_tok), .o_tag(sa_o_tag), .o_lo(sa_o_lo), .o_hi(sa_o_hi), .o_wr(sa_o_wr), .o_rdm(sa_o_rdm),
          .r_valid(sa_r_valid), .r_ready(sa_r_ready), .r_tag(sa_r_tag), .r_status(sa_r_status), .r_code(sa_r_code), .r_state(sa_r_state), .r_gen(sa_r_gen),
          .rq_valid(sg_rq_valid), .rq_ready(c_rq_ready[1]), .rq_err(a_rq_err[1]), .rq_code(a_rq_code4[4 +: 4]), .rq_addr(sg_rq_addr), .rq_words(sg_rq_words), .rq_tok(sg_rq_tok),
          .ig_count(a_ig_count[IGW +: IGW]), .ig_data(a_ig_data[INGNI*L0WB*8 +: INGNI*L0WB*8]), .ig_take(sg_ig_take),
          .wq_valid(sg_wq_valid), .wq_ready(c_wq_ready[1]), .wq_err(a_wq_err[1]), .wq_code(a_wq_code4[4 +: 4]), .wq_addr(sg_wq_addr), .wq_words(sg_wq_words), .wq_tok(sg_wq_tok), .wq_id(sg_wq_id), .wq_epoch(sg_wq_epoch), .p_epoch(a_epoch[2 +: 2]),
          .eg_count(sg_eg_count), .eg_data(sg_eg_data), .eg_take(a_eg_take[DOOW +: DOOW]), .k_valid(a_k_valid[1]),
          .rc_valid(sg_rc_valid), .rc_ready(a_rc_ready[1]), .rc_rvalid(a_rc_rvalid[1]), .rc_err(a_rc_err[1]), .rc_code(a_rc_code[4 +: 4]), .rc_state(a_rc_state[2 +: 2]), .rc_gout(a_rc_gout[L1OWNGW +: L1OWNGW]),
          .rc_op(sg_rc_op), .rc_ent(sg_rc_ent), .rc_lo(sg_rc_lo), .rc_hi(sg_rc_hi), .rc_wr(sg_rc_wr), .rc_rdm(sg_rc_rdm), .rc_gen(sg_rc_gen),
          .cfg_valid(sg_cfg_valid), .cfg_wlo(sg_cfg_lo), .cfg_whi(sg_cfg_hi), .cfg_manage(sg_cfg_m), .cfg_ok(cfg_l1ok[1]), .cfg_err(cfg_l1err[1]), .fl_req(sg_fl_req), .fl_done(a_fl_done[1]), .p_open(l1_open[1]),
          .x_valid(sa_x_valid), .x_ready(sa_x_ready), .x_dir(sa_x_dir), .x_words(sa_x_words), .x_tag(sa_x_tag), .x_flush(sa_x_flush), .xi_count(sa_xi_count), .xi_data(sa_xi_data), .xi_take(sa_xi_take),
          .xo_count(sa_xo_count), .xo_data(sa_xo_data), .xo_take(sa_xo_take), .o_crw(ob_crw), .o_crr(ob_crr), .o_fw(ob_fw), .o_fr(ob_fr), .o_wcred(ob_wc), .o_wresp(ob_wr));
        assign sa_obs = {ob_wr, ob_wc, 2'(ob_fr), 2'(ob_fw), (ob_crr != 0), (ob_crw != 0)};
        assign fc_v = {sg_cfg_valid, cfg_l1v[0]}; assign fc_m = {sg_cfg_m, cfg_l1m[0]}; assign fc_lo = {sg_cfg_lo, cfg_l1wlo[L1AWX:0]}; assign fc_hi = {sg_cfg_hi, cfg_l1whi[L1AWX:0]};
      end else begin : g_nosysa
        assign sa_o_ready = 1'b0; assign sa_r_valid = 1'b0; assign sa_r_tag = '0; assign sa_r_status = '0; assign sa_r_code = '0; assign sa_r_state = '0; assign sa_r_gen = '0; assign sa_x_valid = 1'b0; assign sa_x_dir = 1'b0;
        assign sa_x_words = '0; assign sa_x_tag = '0; assign sa_x_flush = 1'b0; assign sa_xi_take = '0; assign sa_xo_count = '0; assign sa_xo_data = '0; assign sa_obs = '0;
        assign fc_v = cfg_l1v; assign fc_m = cfg_l1m; assign fc_lo = cfg_l1wlo; assign fc_hi = cfg_l1whi;
        assign sg_rq_valid = 1'b0; assign sg_wq_valid = 1'b0; assign sg_rc_valid = 1'b0; assign sg_fl_req = 1'b0; assign sg_rq_addr = '0; assign sg_wq_addr = '0; assign sg_rq_words = '0; assign sg_wq_words = '0; assign sg_rq_tok = '0; assign sg_wq_tok = '0;
        assign sg_wq_id = '0; assign sg_wq_epoch = '0; assign sg_rc_op = '0; assign sg_ig_take = '0; assign sg_eg_count = '0; assign sg_eg_data = '0; assign sg_rc_ent = '0; assign sg_rc_lo = '0; assign sg_rc_hi = '0; assign sg_rc_wr = '0; assign sg_rc_rdm = '0; assign sg_rc_gen = '0;
      end
      if (L1OWN != 0 || L1CFGV != 0) begin : g_front
        if (L1CV != 2 || (L1OWN != 0 && DMAC == 0)) begin : g_illegal_o PE_ILLEGAL_PARAMETERS_L1OWN_L1CFGV_need_L1CV_2_and_L1OWN_needs_DMAC u(); end
        l1_front #(.NP(L1NP), .WB(L0WB), .AW(L1AWX), .CAPW(L1NB * L1DEPTH), .RQ(L1RQ), .WQ(L1WQ), .NI(INGNI), .CFGV(L1CFGV), .OWN(L1OWN), .R(L1OWNR), .GW(L1OWNGW), .PR(L1OWNPR), .RC(L1OWNRC), .RB(L1OWNRB)) u_f (.g_rq_addr(g_rq_addr), .g_rq_words(g_rq_words), .g_wq_addr(g_wq_addr), .g_wq_words(g_wq_words), .rq_ready(c_rq_ready), .wq_ready(c_wq_ready), .rc_rvalid(a_rc_rvalid),.clk(clk), .rst_n(l1r_n),
          .cfg_valid(fc_v), .cfg_wlo(fc_lo), .cfg_whi(fc_hi), .cfg_manage(fc_m), .cfg_ok(cfg_l1ok), .cfg_err(cfg_l1err), .fl_req(a_fl_req), .i_fl_req(f_fl_req), .i_cfg_wlo(f_wlo), .i_cfg_whi(f_whi),
          .a_wlo(f_alo), .a_whi(f_ahi), .rq_valid(a_rq_valid), .rq_addr(a_rq_addr), .rq_words(a_rq_words), .rq_tok(a_rq_tok), .rq_err(a_rq_err), .rq_code(a_rq_code4),
          .wq_valid(a_wq_valid), .wq_addr(a_wq_addr), .wq_words(a_wq_words), .wq_tok(a_wq_tok), .wq_err(a_wq_err), .wq_code(a_wq_code4),
          .i_rq_valid(f_rq_valid), .i_rq_ready(a_rq_ready), .i_rq_err(g_rq_err), .i_rq_code(g_rq_code), .i_wq_valid(f_wq_valid), .i_wq_ready(a_wq_ready), .i_wq_err(g_wq_err), .i_wq_code(g_wq_code),
          .o_open(l1_open), .fl_done(a_fl_done), .k_valid(a_k_valid), .ig_count(a_ig_count), .ig_take(a_ig_take),
          .rc_valid(a_rc_valid), .rc_ready(a_rc_ready), .rc_op(a_rc_op), .rc_ent(a_rc_ent), .rc_lo(a_rc_lo), .rc_hi(a_rc_hi), .rc_wr(a_rc_wr), .rc_rdm(a_rc_rdm), .rc_gen(a_rc_gen),
          .rc_err(a_rc_err), .rc_code(a_rc_code), .rc_state(a_rc_state), .rc_gout(a_rc_gout), .o_state(own_state), .o_gen(own_gen), .o_used(own_used), .st_ovf(own_ovf)); 
        assign a_rq_code = g_rq_code; assign a_wq_code = g_wq_code;
      end else begin : g_nofront
        assign g_rq_addr = a_rq_addr; assign g_rq_words = a_rq_words; assign g_wq_addr = a_wq_addr; assign g_wq_words = a_wq_words;
        assign f_rq_valid = a_rq_valid; assign f_wq_valid = a_wq_valid; assign f_fl_req = a_fl_req; assign f_wlo = cfg_l1wlo; assign f_whi = cfg_l1whi; assign f_alo = cfg_l1wlo; assign f_ahi = cfg_l1whi;
        assign a_rq_err = g_rq_err; assign a_wq_err = g_wq_err; assign a_rq_code = g_rq_code; assign a_wq_code = g_wq_code;
        assign c_rq_ready = a_rq_ready; assign c_wq_ready = a_wq_ready; assign a_rc_rvalid = '0;
        assign a_rq_code4 = '0; assign a_wq_code4 = '0; assign a_rc_ready = '0; assign a_rc_err = '0; assign a_rc_code = '0; assign a_rc_state = '0; assign a_rc_gout = '0;
        assign cfg_l1ok = '0; assign cfg_l1err = '0; assign own_state = '0; assign own_gen = '0; assign own_used = '0; assign own_ovf = 1'b0;
      end
      assign a_fl_req[0] = pe_fl_req; assign p0_rq_ready = c_rq_ready[0]; assign p0_rq_err = a_rq_err[0]; assign p0_wq_err = a_wq_err[0]; assign p0_fl_done = a_fl_done[0]; assign p0_epoch = a_epoch[1:0];
      // port 0's read request: the DMA-IN controller under contract version 3; otherwise the harness's (r_rq_*)
      assign a_rq_valid[0] = (DMAC != 0) ? di_rq_valid : r_rq_valid; assign a_rq_addr[0 +: 32] = (DMAC != 0) ? di_rq_addr : r_rq_addr; assign a_rq_words[0 +: 16] = (DMAC != 0) ? di_rq_words : r_rq_words;
      assign a_rq_last[0 +: DOLB] = (DMAC != 0) ? di_rq_last : r_rq_last; assign a_ig_take[0 +: IGW] = ig_take;
      assign a_wq_valid[0] = oh_valid; assign a_wq_addr[0 +: 32] = oh_addr; assign a_wq_words[0 +: 16] = oh_words; assign a_wq_last[0 +: DOLB] = oh_last; assign a_wq_id[0 +: 8] = oh_id; assign a_wq_epoch[0 +: 2] = oh_epoch;
      assign a_eg_count[0 +: DOOW] = eg_count; assign a_eg_data[0 +: DONO*L0WB*8] = eg_data;
      assign r_rq_ready = c_rq_ready[0]; assign r_ig_count = a_ig_count[0 +: IGW]; assign r_ig_data = a_ig_data[0 +: INGNI*L0WB*8]; assign r_oh_ready = c_wq_ready[0]; assign r_eg_take = a_eg_take[0 +: DOOW];
      assign r_k_valid = a_k_valid[0]; assign r_k_id = a_k_id[0 +: 8]; assign r_k_epoch = a_k_epoch[0 +: 2];
      if (L1NP > 1) begin : g_xs
        assign a_rq_valid[L1NP-1:1] = (SYSA != 0) ? L1XP'(sg_rq_valid) : s_rq_valid; assign a_rq_addr[L1NP*32-1:32] = (SYSA != 0) ? (L1XP*32)'(sg_rq_addr) : s_rq_addr; assign a_rq_words[L1NP*16-1:16] = (SYSA != 0) ? (L1XP*16)'(sg_rq_words) : s_rq_words; assign a_rq_last[L1NP*DOLB-1:DOLB] = (SYSA != 0) ? '0 : s_rq_last; assign a_ig_take[L1NP*IGW-1:IGW] = (SYSA != 0) ? (L1XP*IGW)'(sg_ig_take) : s_ig_take;
        assign a_wq_valid[L1NP-1:1] = (SYSA != 0) ? L1XP'(sg_wq_valid) : s_wq_valid; assign a_wq_addr[L1NP*32-1:32] = (SYSA != 0) ? (L1XP*32)'(sg_wq_addr) : s_wq_addr; assign a_wq_words[L1NP*16-1:16] = (SYSA != 0) ? (L1XP*16)'(sg_wq_words) : s_wq_words; assign a_wq_last[L1NP*DOLB-1:DOLB] = (SYSA != 0) ? '0 : s_wq_last; assign a_wq_id[L1NP*8-1:8] = (SYSA != 0) ? (L1XP*8)'(sg_wq_id) : s_wq_id;
        assign a_wq_epoch[L1NP*2-1:2] = (SYSA != 0) ? (L1XP*2)'(sg_wq_epoch) : s_wq_epoch; assign a_eg_count[L1NP*DOOW-1:DOOW] = (SYSA != 0) ? (L1XP*DOOW)'(sg_eg_count) : s_eg_count; assign a_eg_data[L1NP*DONO*L0WB*8-1:DONO*L0WB*8] = (SYSA != 0) ? (L1XP*DONO*L0WB*8)'(sg_eg_data) : s_eg_data;
        assign xs_rq_ready = c_rq_ready[L1NP-1:1]; assign xs_ig_count = a_ig_count[L1NP*IGW-1:IGW]; assign xs_ig_data = a_ig_data[L1NP*INGNI*L0WB*8-1:INGNI*L0WB*8]; assign xs_wq_ready = c_wq_ready[L1NP-1:1];
        assign xs_eg_take = a_eg_take[L1NP*DOOW-1:DOOW]; assign xs_k_valid = a_k_valid[L1NP-1:1]; assign xs_k_id = a_k_id[L1NP*8-1:8]; assign xs_k_epoch = a_k_epoch[L1NP*2-1:2];
        assign a_fl_req[L1NP-1:1] = (SYSA != 0) ? L1XP'(sg_fl_req) : s_fl_req; assign xs_fl_done = a_fl_done[L1NP-1:1]; assign xs_epoch = a_epoch[L1NP*2-1:2]; assign s_epoch_o = a_epoch[L1NP*2-1:2];
        assign xs_rq_err = a_rq_err[L1NP-1:1]; assign xs_rq_code = a_rq_code[L1NP*3-1:3]; assign xs_wq_err = a_wq_err[L1NP-1:1]; assign xs_wq_code = a_wq_code[L1NP*3-1:3];
        assign a_rq_tok[L1NP*OWTK-1:OWTK] = (SYSA != 0) ? (L1XP*OWTK)'(sg_rq_tok) : xs_rq_tok; assign a_wq_tok[L1NP*OWTK-1:OWTK] = (SYSA != 0) ? (L1XP*OWTK)'(sg_wq_tok) : xs_wq_tok; assign xs_rq_code4 = a_rq_code4[L1NP*4-1:4]; assign xs_wq_code4 = a_wq_code4[L1NP*4-1:4];
        assign a_rc_valid[L1NP-1:1] = (SYSA != 0) ? L1XP'(sg_rc_valid) : xs_rc_valid; assign a_rc_op[L1NP*2-1:2] = (SYSA != 0) ? (L1XP*2)'(sg_rc_op) : xs_rc_op; assign a_rc_ent[L1NP*OWRW-1:OWRW] = (SYSA != 0) ? (L1XP*OWRW)'(sg_rc_ent) : xs_rc_ent; assign a_rc_lo[L1NP*(L1AWX+1)-1:L1AWX+1] = (SYSA != 0) ? (L1XP*(L1AWX+1))'(sg_rc_lo) : xs_rc_lo;
        assign a_rc_hi[L1NP*(L1AWX+1)-1:L1AWX+1] = (SYSA != 0) ? (L1XP*(L1AWX+1))'(sg_rc_hi) : xs_rc_hi; assign a_rc_wr[L1NP*OWPW-1:OWPW] = (SYSA != 0) ? (L1XP*OWPW)'(sg_rc_wr) : xs_rc_wr; assign a_rc_rdm[L1NP*L1NP-1:L1NP] = (SYSA != 0) ? (L1XP*L1NP)'(sg_rc_rdm) : xs_rc_rdm; assign a_rc_gen[L1NP*L1OWNGW-1:L1OWNGW] = (SYSA != 0) ? (L1XP*L1OWNGW)'(sg_rc_gen) : xs_rc_gen;
        assign xs_rc_ready = a_rc_ready[L1NP-1:1]; assign xs_rc_rvalid = a_rc_rvalid[L1NP-1:1]; assign xs_rc_err = a_rc_err[L1NP-1:1]; assign xs_rc_code = a_rc_code[L1NP*4-1:4]; assign xs_rc_state = a_rc_state[L1NP*2-1:2]; assign xs_rc_gout = a_rc_gout[L1NP*L1OWNGW-1:L1OWNGW];
      end else begin : g_noxs
        assign xs_rq_code4 = '0; assign xs_wq_code4 = '0; assign xs_rc_ready = '0; assign xs_rc_rvalid = '0; assign xs_rc_err = '0; assign xs_rc_code = '0; assign xs_rc_state = '0; assign xs_rc_gout = '0;
        assign xs_rq_ready = '0; assign xs_ig_count = '0; assign xs_ig_data = '0; assign xs_wq_ready = '0; assign xs_eg_take = '0; assign xs_k_valid = '0; assign xs_k_id = '0; assign xs_k_epoch = '0;
        assign xs_fl_done = '0; assign xs_epoch = '0; assign s_epoch_o = '0; assign xs_rq_err = '0; assign xs_rq_code = '0; assign xs_wq_err = '0; assign xs_wq_code = '0;
      end
      l1_top #(.NB(L1NB), .DEPTH(L1DEPTH), .WB(L0WB), .MASKG(L1MASKG), .TP(L1TP), .RLAT(L1RLAT), .NP(L1NP), .NI(INGNI), .NO(DONO), .NLR(L1NLR), .NLW(L1NLW), .RQ(L1RQ), .WQ(L1WQ), .RB(L1RB), .WF(L1WF), .POL(L1POL), .BND(L1BND), .CV(L1CV), .ORG(L1ORG)) u_l1
        (.clk(clk), .rst_n(l1r_n), .fl_req(f_fl_req), .fl_done(a_fl_done), .p_epoch(a_epoch), .cfg_wlo(f_wlo), .cfg_whi(f_whi), .rq_err(g_rq_err), .rq_code(g_rq_code), .wq_err(g_wq_err), .wq_code(g_wq_code), .o_open(l1_open),
         .cfg_iw(cfg_l1iw), .cfg_ew(cfg_l1ew), .cfg_rmax(cfg_l1rmax), .cfg_wmax(cfg_l1wmax), .cfg_pri(cfg_l1pri),
         .rq_valid(f_rq_valid), .rq_ready(a_rq_ready), .rq_addr(g_rq_addr), .rq_words(g_rq_words), .rq_last(a_rq_last), .ig_count(a_ig_count), .ig_data(a_ig_data), .ig_take(a_ig_take),
         .wq_valid(f_wq_valid), .wq_ready(a_wq_ready), .wq_addr(g_wq_addr), .wq_words(g_wq_words), .wq_last(a_wq_last), .wq_id(a_wq_id), .wq_epoch(a_wq_epoch),
         .eg_count(a_eg_count), .eg_data(a_eg_data), .eg_take(a_eg_take), .k_valid(a_k_valid), .k_id(a_k_id), .k_epoch(a_k_epoch), .st_illegal(l1_illegal),
         .o_rout(o_rout), .o_wout(o_wout), .o_rocc(o_rocc), .o_rinfl(o_rinfl), .o_wfifo(o_wfifo), .o_rwwin(o_rwwin), .o_rwarb(o_rwarb), .o_rwlink(o_rwlink), .o_wwarb(o_wwarb), .es_fifo(es_fifo), .es_nohdr(es_nohdr),
         .ob_rvalid(ob_rvalid), .ob_rgrant(ob_rgrant), .ob_wvalid(ob_wvalid), .ob_wgrant(ob_wgrant), .ob_waddr(ob_waddr), .ob_wmask(ob_wmask), .b_rd(lb_rd), .b_wr(lb_wr), .b_req(lb_req), .b_gnt(lb_gnt));
    end else begin : g_nol1
      assign p0_rq_ready = 1'b0; assign p0_rq_err = 1'b0; assign p0_wq_err = 1'b0; assign p0_fl_done = 1'b0; assign p0_epoch = 2'd0; assign l1_open = '0; assign xs_fl_done = '0; assign xs_epoch = '0; assign s_epoch_o = '0;
      assign xs_rq_err = '0; assign xs_rq_code = '0; assign xs_wq_err = '0; assign xs_wq_code = '0;
      assign p0_rq_den = 1'b0; assign p0_wq_den = 1'b0; assign p0_alo = cfg_l1wlo[L1AWX:0]; assign p0_ahi = cfg_l1whi[L1AWX:0]; assign og_rc_ready = 1'b0; assign og_rc_err = 1'b0; assign og_rc_rvalid = 1'b0;
      assign xs_rq_code4 = '0; assign xs_wq_code4 = '0; assign xs_rc_ready = '0; assign xs_rc_rvalid = '0; assign xs_rc_err = '0; assign xs_rc_code = '0; assign xs_rc_state = '0; assign xs_rc_gout = '0;
      assign cfg_l1ok = '0; assign cfg_l1err = '0; assign own_state = '0; assign own_gen = '0; assign own_used = '0; assign own_ovf = 1'b0;
      assign sa_o_ready = 1'b0; assign sa_r_valid = 1'b0; assign sa_r_tag = '0; assign sa_r_status = '0; assign sa_r_code = '0; assign sa_r_state = '0; assign sa_r_gen = '0; assign sa_x_valid = 1'b0; assign sa_x_dir = 1'b0;
      assign sa_x_words = '0; assign sa_x_tag = '0; assign sa_x_flush = 1'b0; assign sa_xi_take = '0; assign sa_xo_count = '0; assign sa_xo_data = '0; assign sa_obs = '0;
      assign r_ig_count = '0; assign r_ig_data = '0; assign r_eg_take = '0; assign r_oh_ready = 1'b0; assign r_k_valid = 1'b0; assign r_rq_ready = 1'b0; assign r_k_id = '0; assign r_k_epoch = '0; assign l1_illegal = '0;
      assign xs_rq_ready = '0; assign xs_ig_count = '0; assign xs_ig_data = '0; assign xs_wq_ready = '0; assign xs_eg_take = '0; assign xs_k_valid = '0; assign xs_k_id = '0; assign xs_k_epoch = '0;
    end
  endgenerate
  assign l1q_ready = r_rq_ready;
`ifdef PE_L1_MODEL
  wire [IGW-1:0] m_ig_count; wire [INGNI*L0WB*8-1:0] m_ig_data; wire [DOOW-1:0] m_eg_take; wire m_oh_ready, m_k_valid; wire [7:0] m_k_id; wire [1:0] m_k_epoch;
  assign r_rq_valid = l1_rq_valid && l1_on; assign r_rq_addr = l1_rq_addr; assign r_rq_words = l1_rq_words; assign r_rq_last = l1_rq_last;
  generate
    if (L1 == 0) begin : g_l1m
      l1_model #(.WB(L0WB), .NI(INGNI), .NO(DONO), .AW(24), .DCW(DCW)) u_l1 (.clk(clk), .rst_n(rst_n), .cfg_rlat(l1_rlat), .cfg_wlat(l1_wlat), .cfg_klat(l1_klat), .cfg_clat(l1_clat), .cfg_iw(l1_iw), .cfg_ew(l1_ew), .cfg_cw(l1_cw),
        .cfg_shared(l1_shared), .cfg_sw(l1_sw), .cfg_rmax(l1_rmax), .cfg_wmax(l1_wmax), .cfg_wfifo(l1_wfifo), .cfg_credit(l1_credit), .cfg_cred(l1_cred), .cfg_ion(l1_ion), .cfg_iper(l1_iper), .cfg_ithr(l1_ithr), .cfg_iseed(l1_iseed),
        .cfg_eon(l1_eon), .cfg_eper(l1_eper), .cfg_ethr(l1_ethr), .cfg_eseed(l1_eseed), .cfg_estall_at(l1_estall_at), .cfg_estall_len(l1_estall_len), .cfg_flush(l1_flush),
        .rq_valid(l1_rq_valid && l1_on), .rq_ready(l1_rq_ready), .rq_addr(l1_rq_addr), .rq_words(l1_rq_words), .rq_last(l1_rq_last),
        .ig_count(m_ig_count), .ig_data(m_ig_data), .ig_take(l1_on ? ig_take : {IGW{1'b0}}), .ds_take(l1_on ? ds_take : {DCW{1'b0}}),
        .wq_valid(oh_valid && l1_on), .wq_ready(m_oh_ready), .wq_addr(oh_addr), .wq_words(oh_words), .wq_last(oh_last), .wq_id(oh_id), .wq_epoch(oh_epoch),
        .eg_count(l1_on ? eg_count : {DOOW{1'b0}}), .eg_data(eg_data), .eg_take(m_eg_take), .k_valid(m_k_valid), .k_id(m_k_id), .k_epoch(m_k_epoch),
        .bd_we(l1_bd_we), .bd_addr(l1_bd_addr), .bd_wdata(l1_bd_wdata), .bd_rdata(l1_bd_rdata), .cm_count(l1_cm_count), .cm_addr(l1_cm_addr), .cm_bytes(l1_cm_bytes),
        .es_unavail(l1_es_unavail), .es_fifo(l1_es_fifo), .es_nohdr(l1_es_nohdr), .is_unavail(l1_is_unavail), .is_credit(l1_is_credit), .o_wfifo(l1_wfifo_o), .o_wout(l1_wout), .o_rout(l1_rout));
      assign s_fl_req = xs_fl_req;
      assign l1x_cnt = '0; assign l1x_lane = '0; assign l1x_chan = '0; assign l1s_errors = 32'd0; assign l1s_reads = 32'd0; assign l1s_writes = 32'd0; assign l1s_wread = 32'd0; assign l1s_wwritten = 32'd0;
      assign s_rq_valid = xs_rq_valid; assign s_rq_addr = xs_rq_addr; assign s_rq_words = xs_rq_words; assign s_rq_last = xs_rq_last; assign s_ig_take = xs_ig_take; assign s_wq_valid = xs_wq_valid; assign s_wq_addr = xs_wq_addr;
      assign s_wq_words = xs_wq_words; assign s_wq_last = xs_wq_last; assign s_wq_id = xs_wq_id; assign s_wq_epoch = xs_wq_epoch; assign s_eg_count = xs_eg_count; assign s_eg_data = xs_eg_data;
    end else begin : g_l1r
      // The RTL L1 in the place of the behavioural model: the same simulation ports. Backdoor (byte address; a write stores one L0 word at a word-aligned address),
      // the commit observation (words written to the banks for port 0 at the edge before), the wait flags; the model's latency and availability inputs have no meaning here.
      // As everywhere in this file: wiring only (the backdoor is the one clocked statement, as for L0 below).
      assign m_ig_count = r_ig_count; assign m_ig_data = r_ig_data; assign m_eg_take = r_eg_take; assign m_oh_ready = r_oh_ready; assign m_k_valid = r_k_valid; assign m_k_id = r_k_id; assign m_k_epoch = r_k_epoch;
      assign l1_rq_ready = r_rq_ready;
      wire [31:0] bdw = l1_bd_addr >> $clog2(L0WB);
      wire [L0WB*8-1:0] bdq [0:L1NB-1]; genvar gl;
      for (gl = 0; gl < L1NB; gl = gl + 1) begin : g_bd
        wire hit = (L1NB == 1) || (bdw[L1BWD-1:0] == gl);
        wire [31:0] ix = (L1NB == 1) ? bdw : (bdw >> L1BWD);
        always @(posedge clk) if (l1_bd_we && hit) g_l1.u_l1.u_x.g_bank[gl].u.mem[ix[L1DW-1:0]] <= l1_bd_wdata;
        assign bdq[gl] = g_l1.u_l1.u_x.g_bank[gl].u.mem[ix[L1DW-1:0]];
      end
      wire [L0WB*8-1:0] bdword = bdq[(L1NB == 1) ? 0 : bdw[L1BWD-1:0]];
      assign l1_bd_rdata = (L0WB == 1) ? bdword[7:0] : bdword[l1_bd_addr[((L0WB > 1) ? $clog2(L0WB) : 1)-1:0]*8 +: 8];
      // PE-1.5 stage f (XF6), simulation only: waiting at the bank arbiters, lane by lane (a lane asks while its valid is up and is served by a grant)
      for (genvar gq = 0; gq < L1NP; gq++) begin : g_lw
        reg [31:0] mr, mw, ac, gc; reg [15:0] wr_c [0:L1NLR-1]; reg [15:0] ww_c [0:L1NLW-1]; integer li;
        wire [L1NLR-1:0] rv = g_l1.ob_rvalid[gq*L1NLR +: L1NLR], rg = g_l1.ob_rgrant[gq*L1NLR +: L1NLR]; wire [L1NLW-1:0] wv = g_l1.ob_wvalid[gq*L1NLW +: L1NLW], wg = g_l1.ob_wgrant[gq*L1NLW +: L1NLW];
        always @(posedge clk or negedge rst_n) if (!rst_n) begin mr <= 32'd0; mw <= 32'd0; ac <= 32'd0; gc <= 32'd0; for (li = 0; li < L1NLR; li = li + 1) wr_c[li] <= 16'd0; for (li = 0; li < L1NLW; li = li + 1) ww_c[li] <= 16'd0; end
        else begin
          ac <= ac + (((|rv) || (|wv)) ? 32'd1 : 32'd0); gc <= gc + 32'($countones(rv & rg)) + 32'($countones(wv & wg));
          for (li = 0; li < L1NLR; li = li + 1) begin wr_c[li] <= (rv[li] && !rg[li]) ? wr_c[li] + 16'd1 : 16'd0; if (rv[li] && !rg[li] && {16'd0, wr_c[li]} + 32'd1 > mr) mr <= {16'd0, wr_c[li]} + 32'd1; end
          for (li = 0; li < L1NLW; li = li + 1) begin ww_c[li] <= (wv[li] && !wg[li]) ? ww_c[li] + 16'd1 : 16'd0; if (wv[li] && !wg[li] && {16'd0, ww_c[li]} + 32'd1 > mw) mw <= {16'd0, ww_c[li]} + 32'd1; end
        end
        assign l1x_lane[gq*128 +: 128] = {gc, ac, mw, mr};
      end
      // PE-1.5 stage f (XF6B), simulation only: waiting of a CHANNEL (the client of a bank's arbiter): consecutive cycles in which port p's read (write) channel asks for bank b and is not selected
      wire [L1NB*L1NP-1:0] cq_r, cq_w, cs_r, cs_w;
      for (genvar gk = 0; gk < L1NB; gk++) begin : g_cq assign cq_r[gk*L1NP +: L1NP] = g_l1.u_l1.u_x.g_bank[gk].rreq; assign cq_w[gk*L1NP +: L1NP] = g_l1.u_l1.u_x.g_bank[gk].wreq; assign cs_r[gk*L1NP +: L1NP] = g_l1.u_l1.u_x.g_bank[gk].rsel; assign cs_w[gk*L1NP +: L1NP] = g_l1.u_l1.u_x.g_bank[gk].wsel; end
      for (genvar gq = 0; gq < L1NP; gq++) begin : g_cw
        reg [31:0] mr, mw; reg [15:0] cr_c [0:L1NB-1]; reg [15:0] cw_c [0:L1NB-1]; integer bi;
        always @(posedge clk or negedge rst_n) if (!rst_n) begin mr <= 32'd0; mw <= 32'd0; for (bi = 0; bi < L1NB; bi = bi + 1) begin cr_c[bi] <= 16'd0; cw_c[bi] <= 16'd0; end end
        else for (bi = 0; bi < L1NB; bi = bi + 1) begin
          cr_c[bi] <= (cq_r[bi*L1NP + gq] && !cs_r[bi*L1NP + gq]) ? cr_c[bi] + 16'd1 : 16'd0; if (cq_r[bi*L1NP + gq] && !cs_r[bi*L1NP + gq] && {16'd0, cr_c[bi]} + 32'd1 > mr) mr <= {16'd0, cr_c[bi]} + 32'd1;
          cw_c[bi] <= (cq_w[bi*L1NP + gq] && !cs_w[bi*L1NP + gq]) ? cw_c[bi] + 16'd1 : 16'd0; if (cq_w[bi*L1NP + gq] && !cs_w[bi*L1NP + gq] && {16'd0, cw_c[bi]} + 32'd1 > mw) mw <= {16'd0, cw_c[bi]} + 32'd1;
        end
        assign l1x_chan[gq*64 +: 64] = {mw, mr};
      end
      // the commit observation and the statistics are counted outside this file (simulation only): sim/models/l1_rtl_obs.sv
      l1_rtl_obs #(.NP(L1NP), .NB(L1NB), .NLW(L1NLW), .AW((L1NB * L1DEPTH > 1) ? $clog2(L1NB * L1DEPTH) : 1), .MKW(L0WB / L1MASKG), .MASKG(L1MASKG), .WB(L0WB), .IW(IGW), .OW(DOOW), .TGW((L1RB > 1) ? $clog2(L1RB) : 1), .FPW((L1WF > 1) ? $clog2(L1WF) : 1)) u_obs (.clk(clk), .rst_n(rst_n),
        .wvalid(g_l1.ob_wvalid[L1NLW-1:0]), .wgrant(g_l1.ob_wgrant[L1NLW-1:0]), .waddr(g_l1.ob_waddr[L1NLW*g_l1.AW1-1:0]), .wmask(g_l1.ob_wmask[L1NLW*(L0WB/L1MASKG)-1:0]),
        .ig_take(g_l1.a_ig_take), .eg_take(g_l1.a_eg_take), .rq_fire(g_l1.a_rq_valid & g_l1.c_rq_ready), .wq_fire(g_l1.a_wq_valid & g_l1.c_wq_ready), .k_valid(g_l1.a_k_valid),
        .rwwin(g_l1.o_rwwin), .rwarb(g_l1.o_rwarb), .rwlink(g_l1.o_rwlink), .wwarb(g_l1.o_wwarb), .es_fifo(g_l1.es_fifo), .es_nohdr(g_l1.es_nohdr), .rocc(g_l1.o_rocc), .rinfl(g_l1.o_rinfl), .wfifo(g_l1.o_wfifo),
        .rout(g_l1.o_rout), .wout(g_l1.o_wout), .illegal(l1_illegal), .b_rd(g_l1.lb_rd), .b_wr(g_l1.lb_wr), .cm_count(l1_cm_count), .cm_addr(l1_cm_addr), .cm_bytes(l1_cm_bytes), .cnt(l1x_cnt));
      assign l1_es_unavail = 1'b0; assign l1_es_fifo = g_l1.es_fifo[0]; assign l1_es_nohdr = g_l1.es_nohdr[0]; assign l1_is_unavail = 1'b0; assign l1_is_credit = 1'b0;
      assign l1_wfifo_o = 16'(g_l1.o_wfifo[0 +: g_l1.FPW1 + 1]); assign l1_wout = g_l1.o_wout[7:0]; assign l1_rout = g_l1.o_rout[7:0];
      // the behavioural traffic source on port 1 (index 0 of the xs_* vectors), if there is a port 1 and it is enabled
      if (L1NP > 1) begin : g_sys
        wire t_rq_valid, t_wq_valid; wire [31:0] t_rq_addr, t_wq_addr; wire [15:0] t_rq_words, t_wq_words; wire [DOLB-1:0] t_rq_last, t_wq_last; wire [7:0] t_wq_id; wire [1:0] t_wq_epoch;
        wire [IGW-1:0] t_ig_take; wire [DOOW-1:0] t_eg_count; wire [DONO*L0WB*8-1:0] t_eg_data;
        l1_sys_traffic #(.WB(L0WB), .NI(INGNI), .NO(DONO)) u_sys (.clk(clk), .rst_n(rst_n), .cfg_en(l1s_en), .cfg_rlen(l1s_rlen), .cfg_wlen(l1s_wlen), .cfg_gap(l1s_gap), .cfg_base(l1s_base), .cfg_span(l1s_span), .cfg_w(l1s_w),
          .rq_valid(t_rq_valid), .rq_ready(g_l1.c_rq_ready[1]), .rq_addr(t_rq_addr), .rq_words(t_rq_words), .rq_last(t_rq_last), .ig_count(g_l1.a_ig_count[IGW +: IGW]), .ig_data(g_l1.a_ig_data[INGNI*L0WB*8 +: INGNI*L0WB*8]), .ig_take(t_ig_take),
          .wq_valid(t_wq_valid), .wq_ready(g_l1.c_wq_ready[1]), .wq_addr(t_wq_addr), .wq_words(t_wq_words), .wq_last(t_wq_last), .wq_id(t_wq_id), .wq_epoch(t_wq_epoch), .eg_count(t_eg_count), .eg_data(t_eg_data), .eg_take(g_l1.a_eg_take[DOOW +: DOOW]),
          .k_valid(g_l1.a_k_valid[1]), .k_id(g_l1.a_k_id[8 +: 8]), .k_epoch(g_l1.a_k_epoch[2 +: 2]), .errors(l1s_errors), .n_reads(l1s_reads), .n_writes(l1s_writes), .w_read(l1s_wread), .w_written(l1s_wwritten));
        assign s_rq_valid = l1s_en ? L1XP'(t_rq_valid) : xs_rq_valid; assign s_rq_addr = l1s_en ? (L1XP*32)'(t_rq_addr) : xs_rq_addr; assign s_rq_words = l1s_en ? (L1XP*16)'(t_rq_words) : xs_rq_words;
        assign s_rq_last = l1s_en ? (L1XP*DOLB)'(t_rq_last) : xs_rq_last; assign s_ig_take = l1s_en ? (L1XP*IGW)'(t_ig_take) : xs_ig_take; assign s_wq_valid = l1s_en ? L1XP'(t_wq_valid) : xs_wq_valid;
        assign s_wq_addr = l1s_en ? (L1XP*32)'(t_wq_addr) : xs_wq_addr; assign s_wq_words = l1s_en ? (L1XP*16)'(t_wq_words) : xs_wq_words; assign s_wq_last = l1s_en ? (L1XP*DOLB)'(t_wq_last) : xs_wq_last;
        // port contract version 2: the traffic source is a version 1 client; a behavioural shim opens its port after the L1's reset and gives its write requests the port's epoch
        wire t_fl; l1_client_open u_sop (.clk(clk), .rst_n(l1r_n), .fl_done(g_l1.a_fl_done[1]), .fl_req(t_fl));
        assign s_fl_req = (l1s_en && L1CV == 2) ? L1XP'(t_fl) : xs_fl_req;
        assign s_wq_id = l1s_en ? (L1XP*8)'(t_wq_id) : xs_wq_id; assign s_wq_epoch = l1s_en ? ((L1CV == 2) ? (L1XP*2)'(s_epoch_o[1:0]) : (L1XP*2)'(t_wq_epoch)) : xs_wq_epoch; assign s_eg_count = l1s_en ? (L1XP*DOOW)'(t_eg_count) : xs_eg_count;
        assign s_eg_data = l1s_en ? (L1XP*DONO*L0WB*8)'(t_eg_data) : xs_eg_data;
      end else begin : g_nosys
        assign s_fl_req = xs_fl_req;
        assign l1s_errors = 32'd0; assign l1s_reads = 32'd0; assign l1s_writes = 32'd0; assign l1s_wread = 32'd0; assign l1s_wwritten = 32'd0;
        assign s_rq_valid = xs_rq_valid; assign s_rq_addr = xs_rq_addr; assign s_rq_words = xs_rq_words; assign s_rq_last = xs_rq_last; assign s_ig_take = xs_ig_take; assign s_wq_valid = xs_wq_valid; assign s_wq_addr = xs_wq_addr;
        assign s_wq_words = xs_wq_words; assign s_wq_last = xs_wq_last; assign s_wq_id = xs_wq_id; assign s_wq_epoch = xs_wq_epoch; assign s_eg_count = xs_eg_count; assign s_eg_data = xs_eg_data;
      end
    end
  endgenerate
  assign ig_count_e = l1_on ? m_ig_count : ig_count; assign ig_data_e = l1_on ? m_ig_data : ig_data; assign eg_take_e = l1_on ? m_eg_take : eg_take; assign oh_ready_e = l1_on ? m_oh_ready : oh_ready;
  assign ok_valid_e = l1_on ? m_k_valid : ok_valid; assign ok_id_e = l1_on ? m_k_id : ok_id; assign ok_epoch_e = l1_on ? m_k_epoch : ok_epoch;
  assign l1_ig_count = ig_count_e; assign l1_eg_take = eg_take_e; assign l1_oh_ready = oh_ready_e; assign l1_k_valid = ok_valid_e; assign l1_k_id = ok_id_e; assign l1_k_epoch = ok_epoch_e;
`else
  assign s_fl_req = xs_fl_req;
  assign r_rq_valid = l1q_valid; assign r_rq_addr = l1q_addr; assign r_rq_words = l1q_words; assign r_rq_last = l1q_last;
  assign s_rq_valid = xs_rq_valid; assign s_rq_addr = xs_rq_addr; assign s_rq_words = xs_rq_words; assign s_rq_last = xs_rq_last; assign s_ig_take = xs_ig_take; assign s_wq_valid = xs_wq_valid; assign s_wq_addr = xs_wq_addr;
  assign s_wq_words = xs_wq_words; assign s_wq_last = xs_wq_last; assign s_wq_id = xs_wq_id; assign s_wq_epoch = xs_wq_epoch; assign s_eg_count = xs_eg_count; assign s_eg_data = xs_eg_data;
  assign ig_count_e = (L1 != 0) ? r_ig_count : ig_count; assign ig_data_e = (L1 != 0) ? r_ig_data : ig_data; assign eg_take_e = (L1 != 0) ? r_eg_take : eg_take; assign oh_ready_e = (L1 != 0) ? r_oh_ready : oh_ready;
  assign ok_valid_e = (L1 != 0) ? r_k_valid : ok_valid; assign ok_id_e = (L1 != 0) ? r_k_id : ok_id; assign ok_epoch_e = (L1 != 0) ? r_k_epoch : ok_epoch;
`endif
  // ---------------------------------------------------------------- operand feeder and engine
  wire [NP-1:0] ld_buf, ld_ctx, ld_first;
  wire [NP*KW-1:0] ld_idx; wire [NP*SWW-1:0] ld_seg; wire [NP*(KW+1)-1:0] ld_cnt; wire [NP*PWW-1:0] ld_rows; wire [NP*BWE*16-1:0] ld_data;
  wire [NAWW-1:0] wa_first; wire [NAWW*SWW-1:0] wa_seg; wire [NAWW*(KW+1)-1:0] wa_cnt; wire [NAWW*AWE*16-1:0] wa_data;
  wire [2*BWR-1:0] wb_first; wire [2*BWR*C*16-1:0] wb_data;
  mx_feed #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NP(NP), .BW(BWE), .PF(PF), .BWR(BWR), .TOPO(TOPO), .DENSE(DENSE), .AW(AWE), .SW(SWW),
            .PW(PWW), .NAW(NAWW), .NU(NU)) feed (.*);
  mx_stream #(.R(R), .C(C), .KMAX(KMAX), .RW(RW), .CW(CW), .KW(KW), .NC(NC), .TW(TW), .AW(AWE), .NAW(NAWW), .NBW(BWR), .SW(SWW), .NCB(NCB), .CARB(CARB)) dut (.*);
  // ---------------------------------------------------------------- banked L0 and its read clients
  localparam DMX = L0NWL, GVX = L0NWL * ((DMA != 0) ? 2 : 1);
  wire wr_urg; reg [L0NWC*2-1:0] wr_pri;
  always @* begin
    wr_pri = {(L0NWC*2){1'b1}};
    wr_pri[1:0] = cfg_prw;
    if (DMA != 0) wr_pri[3:2] = cfg_pdm;
    if (GVU != 0) wr_pri[(GVX / L0NWL)*2 +: 2] = gv_crit ? cfg_pgc : cfg_pgi;
  end
  wire [NP*L0NL*L0AWD-1:0] rq_addr; wire [NP*L0NL*L0TGW-1:0] rq_tag, rs_tag; wire [NP*L0NL*L0WB*8-1:0] rs_data;
  wire [L0NRC*L0NL-1:0] xq_valid, xq_grant, xs_valid; wire [L0NRC*L0NL*L0AWD-1:0] xq_addr; wire [L0NRC*L0NL*L0TGW-1:0] xq_tag, xs_tag; wire [L0NRC*L0NL*L0WB*8-1:0] xs_data;
  wire [L0NWL-1:0] gv_valid; wire [L0NWL*L0AWD-1:0] gv_addr; wire [L0NWL*L0WB*8-1:0] gv_data; wire [L0NWL*L0MKW-1:0] gv_mask;
  wire [L0NWL-1:0] rw_valid; wire [L0NWL*L0AWD-1:0] rw_addr; wire [L0NWL*L0WB*8-1:0] rw_data; wire [L0NWL*L0MKW-1:0] rw_mask;
  wire [L0NWL-1:0] dm_valid; wire [L0NWL*L0AWD-1:0] dm_addr; wire [L0NWL*L0WB*8-1:0] dm_data; wire [L0NWL*L0MKW-1:0] dm_mask;
  wire [DONL*L0TGX-1:0] oq_tag, os_tag; wire [DONL*L0WB*8-1:0] os_data;
  generate
    if (DMAO != 0 && L0RX == 0) begin : g_illegal PE_ILLEGAL_PARAMETERS_DMAO_needs_L0RX u(); end
    // parameter safety (PE-1.4 closure, plan section 3.3): the read-out engine counts the reads in flight per lane in 3 bits; one grant per lane and cycle, so the L0 read latency bounds it
    if (DMAO != 0 && L0RLAT > 7) begin : g_illegal_fl PE_ILLEGAL_PARAMETERS_DMAO_needs_L0RLAT_at_most_7 u(); end
    if (L0RX == 0) begin : g_l0
    l0_banked #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .RLAT(L0RLAT), .TP(L0TP), .MAP(L0MAP), .NRC(L0NRC), .NL(L0NL), .TGW(L0TGW), .MASKG(L0MASKG), .RDW(L0RDW),
                  .ARB(L0ARB), .ACC(L0ACC), .FIXED(L0FIX), .NWC(L0NWC), .NWL(L0NWL), .WARB(L0WARB), .WFIX(L0WFIX), .RARB(L0RARB), .RBND(L0RBND), .WBND(L0WBND)) u_l0 (.clk(clk), .rst_n(rst_n), .wr_urg(wr_urg), .wr_pri(wr_pri), .w_age(w_age),
        .rq_valid(xq_valid), .rq_addr(xq_addr), .rq_tag(xq_tag), .rq_grant(xq_grant), .rs_valid(xs_valid), .rs_tag(xs_tag), .rs_data(xs_data),
        .wr_valid(wr_valid), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .wr_ready(wr_ready), .b_rd(b_rd), .b_wr(b_wr), .b_conf(b_conf), .b_wwc(b_wwc));
      assign b_rreq = '0; assign b_rgnt = '0;
    end else begin : g_l0
      // the extended read interconnect: the regular clients' lanes with their tags widened to the interconnect's tag width, then the read-out engine's lanes
      wire [L0TL-1:0] yq_valid, yq_grant, ys_valid; wire [L0TL*L0AWD-1:0] yq_addr; wire [L0TL*L0TGX-1:0] yq_tag, ys_tag; wire [L0TL*L0WB*8-1:0] ys_data;
      reg [L0NCL*2-1:0] rd_pri; integer rp;
      always @* begin
        rd_pri = {(L0NCL*2){1'b1}};
        for (rp = 0; rp < NP; rp = rp + 1) rd_pri[rp*2 +: 2] = cfg_rpm;
        if (GVU != 0) rd_pri[NP*2 +: 2] = gv_crit ? cfg_rpgc : cfg_rpgi;
        if (DMAO != 0) rd_pri[L0NRC*2 +: 2] = cfg_rpd;
      end
      genvar gy;
      for (gy = 0; gy < L0NRC*L0NL; gy = gy + 1) begin : g_y
        assign yq_valid[gy] = xq_valid[gy]; assign yq_addr[gy*L0AWD +: L0AWD] = xq_addr[gy*L0AWD +: L0AWD]; assign yq_tag[gy*L0TGX +: L0TGX] = {{(L0TGX){1'b0}}, xq_tag[gy*L0TGW +: L0TGW]};
        assign xq_grant[gy] = yq_grant[gy]; assign xs_valid[gy] = ys_valid[gy]; assign xs_tag[gy*L0TGW +: L0TGW] = ys_tag[gy*L0TGX +: L0TGW]; assign xs_data[gy*L0WB*8 +: L0WB*8] = ys_data[gy*L0WB*8 +: L0WB*8];
      end
      if (DMAO != 0) begin : g_yo
        assign yq_valid[L0TL-1 -: DONL] = oq_valid; assign yq_addr[L0TL*L0AWD-1 -: DONL*L0AWD] = oq_addr; assign yq_tag[L0TL*L0TGX-1 -: DONL*L0TGX] = oq_tag;
        assign oq_grant = yq_grant[L0TL-1 -: DONL]; assign os_valid = ys_valid[L0TL-1 -: DONL]; assign os_tag = ys_tag[L0TL*L0TGX-1 -: DONL*L0TGX]; assign os_data = ys_data[L0TL*L0WB*8-1 -: DONL*L0WB*8];
      end
      l0_banked_rx #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .RLAT(L0RLAT), .TP(L0TP), .MAP(L0MAP), .NRC(L0NRC), .NL(L0NL), .NX(L0NX), .TGW(L0TGX), .MASKG(L0MASKG), .RDW(L0RDW),
                .ARB(L0ARB), .ACC(L0ACC), .FIXED(L0FIX), .NWC(L0NWC), .NWL(L0NWL), .WARB(L0WARB), .WFIX(L0WFIX), .RPOL(L0RPOL), .RBND(L0RBND), .WBND(L0WBND)) u_l0 (.clk(clk), .rst_n(rst_n), .wr_urg(wr_urg), .wr_pri(wr_pri), .w_age(w_age),
        .rq_valid(yq_valid), .rq_addr(yq_addr), .rq_tag(yq_tag), .rq_grant(yq_grant), .rs_valid(ys_valid), .rs_tag(ys_tag), .rs_data(ys_data), .rd_pri(rd_pri),
        .wr_valid(wr_valid), .wr_addr(wr_addr), .wr_data(wr_data), .wr_mask(wr_mask), .wr_ready(wr_ready), .b_rd(b_rd), .b_wr(b_wr), .b_conf(b_conf), .b_wwc(b_wwc), .b_rreq(b_rreq), .b_rgnt(b_rgnt));
    end
    if (DMAO != 0) begin : g_dmao
      wire e_ot_valid, e_ot_ready, e_ot_err;
      if (L1OWN != 0) begin : g_b
        // PE-1.5d: the variants B. The request of a descriptor runs ahead of its reads; a refusal for ownership ends that descriptor DENIED
        wire ox_valid; wire [7:0] ox_id;
        l0_dma_out_guard_b #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .LW(16), .MASKG(L1MASKG), .IDW(8), .WAW(L1AWX), .NT(DODQ + DOCQ + 1), .RW(OWRW), .GW(L1OWNGW)) u_og (.clk(clk), .rst_n(rst_n), .link_up(lk_up), .lkab(lk_abort),
          .cfg_wlo(p0_alo), .cfg_whi(p0_ahi), .g_valid(ot_valid), .g_ready(ot_ready), .g_err(ot_err), .g_code(ot_code), .g_base(ot_base), .g_words(ot_words), .g_last(ot_last), .g_glg(ot_glg), .g_g0(ot_g0),
          .g_l1(ot_l1), .g_id(ot_id), .g_tok(ot_tok), .g_seal(ot_seal), .t_valid(e_ot_valid), .t_ready(e_ot_ready), .t_err(e_ot_err), .d_valid(od_done), .d_id(od_id), .x_valid(ox_valid), .x_id(ox_id),
          .c_valid(oc_valid), .c_ready(oc_ready), .c_id(oc_id), .c_status(oc_status), .c_sealed(oc_sealed), .rc_valid(og_rc_valid), .rc_ready(og_rc_ready), .rc_rvalid(og_rc_rvalid), .rc_err(og_rc_err), .rc_ent(og_rc_ent), .rc_gen(og_rc_gen),
          .o_out(), .st_mismatch(og_mismatch));
        l0_dma_out_b #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .NLO(DONL), .ISS(DOISS), .ORW(DORW), .EGQ(DOEGQ), .NO(DONO), .TGW(L0TGX), .DQ(DODQ), .CQ(DOCQ), .LW(16), .L1AW(32), .IDW(8), .EPW(2), .TKW(OWTK), .BYP(DOBYP)) u_dmao (.clk(clk), .rst_n(dl_rst_n),
          .cfg_epoch(oh_epoch_cfg), .t_valid(e_ot_valid), .t_ready(e_ot_ready), .t_err(e_ot_err), .t_base(ot_base), .t_words(ot_words), .t_last(ot_last), .t_glg(ot_glg), .t_g0(ot_g0), .t_l1(ot_l1), .t_id(ot_id), .t_tok(ot_tok),
          .rq_valid(oq_valid), .rq_addr(oq_addr), .rq_tag(oq_tag), .rq_grant(oq_grant), .rs_valid(os_valid), .rs_tag(os_tag), .rs_data(os_data),
          .h_valid(oh_valid), .h_ready(oh_ready_e), .h_addr(oh_addr), .h_words(oh_words), .h_last(oh_last), .h_id(oh_id), .h_epoch(oh_epoch), .h_tok(oh_tok), .h_ref(p0_wq_err), .h_den(p0_wq_den), .x_valid(ox_valid), .x_id(ox_id),
          .e_count(eg_count), .e_data(eg_data), .e_take(eg_take_e), .k_valid(ok_valid_e), .k_id(ok_id_e), .k_epoch(ok_epoch_e),
          .d_valid(od_done), .d_id(od_id), .sr_valid(osr_valid), .sr_id(osr_id), .busy(do_busy),
          .o_occ(do_occ), .o_resv(do_resv), .o_cwait(do_cwait), .o_drop(do_drop), .o_kerr(do_kerr), .o_eglevel(do_eglevel), .o_await(do_await));
      end else begin : g_a
        if (DMAC != 0) begin : g_guard
          l0_dma_out_guard #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .LW(16), .MASKG(L1MASKG), .IDW(8), .WAW(L1AWX), .NT(DODQ + DOCQ)) u_og (.clk(clk), .rst_n(rst_n), .link_up(lk_up), .lkab(lk_abort),
            .cfg_wlo(p0_alo), .cfg_whi(p0_ahi), .g_valid(ot_valid), .g_ready(ot_ready), .g_err(ot_err), .g_code(ot_code), .g_base(ot_base), .g_words(ot_words), .g_last(ot_last), .g_glg(ot_glg), .g_g0(ot_g0),
            .g_l1(ot_l1), .g_id(ot_id), .t_valid(e_ot_valid), .t_ready(e_ot_ready), .t_err(e_ot_err), .d_valid(od_done), .d_id(od_id), .c_valid(oc_valid), .c_ready(oc_ready), .c_id(oc_id), .c_status(oc_status), .o_out(), .st_mismatch());
        end else begin : g_noguard
          assign e_ot_valid = ot_valid; assign ot_ready = e_ot_ready; assign ot_err = e_ot_err; assign ot_code = 3'd0; assign oc_valid = 1'b0; assign oc_id = 8'd0; assign oc_status = 2'd0;
        end
        l0_dma_out #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .NLO(DONL), .ISS(DOISS), .ORW(DORW), .EGQ(DOEGQ), .NO(DONO), .TGW(L0TGX), .DQ(DODQ), .CQ(DOCQ), .LW(16), .L1AW(32), .IDW(8), .EPW(2)) u_dmao (.clk(clk), .rst_n(dl_rst_n),
          .cfg_epoch(oh_epoch_cfg), .t_valid(e_ot_valid), .t_ready(e_ot_ready), .t_err(e_ot_err), .t_base(ot_base), .t_words(ot_words), .t_last(ot_last), .t_glg(ot_glg), .t_g0(ot_g0), .t_l1(ot_l1), .t_id(ot_id),
          .rq_valid(oq_valid), .rq_addr(oq_addr), .rq_tag(oq_tag), .rq_grant(oq_grant), .rs_valid(os_valid), .rs_tag(os_tag), .rs_data(os_data),
          .h_valid(oh_valid), .h_ready(oh_ready_e), .h_addr(oh_addr), .h_words(oh_words), .h_last(oh_last), .h_id(oh_id), .h_epoch(oh_epoch),
          .e_count(eg_count), .e_data(eg_data), .e_take(eg_take_e), .k_valid(ok_valid_e), .k_id(ok_id_e), .k_epoch(ok_epoch_e),
          .d_valid(od_done), .d_id(od_id), .sr_valid(osr_valid), .sr_id(osr_id), .busy(do_busy),
          .o_occ(do_occ), .o_resv(do_resv), .o_cwait(do_cwait), .o_drop(do_drop), .o_kerr(do_kerr), .o_eglevel(do_eglevel));
        assign oc_sealed = 1'b0; assign og_rc_valid = 1'b0; assign og_rc_ent = '0; assign og_rc_gen = '0; assign oh_tok = '0; assign og_mismatch = 1'b0; assign do_await = 1'b0;
      end
    end else begin : g_nodmao
      assign ot_code = 3'd0; assign oc_valid = 1'b0; assign oc_id = 8'd0; assign oc_status = 2'd0;
      assign oc_sealed = 1'b0; assign og_rc_valid = 1'b0; assign og_rc_ent = '0; assign og_rc_gen = '0; assign oh_tok = '0; assign og_mismatch = 1'b0; assign do_await = 1'b0;
      assign ot_ready = 1'b1; assign ot_err = 1'b0; assign oh_valid = 1'b0; assign oh_addr = '0; assign oh_words = '0; assign oh_last = '0; assign oh_id = '0; assign oh_epoch = '0; assign eg_count = '0; assign eg_data = '0;
      assign od_done = 1'b0; assign od_id = '0; assign osr_valid = 1'b0; assign osr_id = '0; assign do_busy = 1'b0; assign do_occ = '0; assign do_resv = '0; assign do_cwait = 1'b0; assign do_drop = 1'b0; assign do_kerr = 1'b0; assign do_eglevel = '0;
      assign oq_valid = '0; assign oq_addr = '0; assign oq_tag = '0; assign oq_grant = '0; assign os_valid = '0; assign os_tag = '0; assign os_data = '0;
    end
  endgenerate
  assign mq_addr = rq_addr; assign rq_grant = xq_grant[NP*L0NL-1:0]; assign rs_valid = xs_valid[NP*L0NL-1:0]; assign rs_tag = xs_tag[NP*L0NL*L0TGW-1:0]; assign rs_data = xs_data[NP*L0NL*L0WB*8-1:0];
  genvar gi, gj;
  generate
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
  endgenerate
  // ---------------------------------------------------------------- result path: FIFO, writeback; DMA; the write clients in priority order
  wire [DCW-1:0] ig_ocount; wire [L0NWL*L0WB*8-1:0] ig_odata, dq_data;
  l0_wback #(.C(C), .NB(L0NB), .WB(L0WB), .AWD(L0AWD), .MASKG(L0MASKG), .DQ(4), .SW(RSW)) u_wb (.clk(clk), .rst_n(rst_n), .cfg_bf16(cfg_bf), .cfg_glg(cfg_resglg), .cfg_g0(cfg_resg0),
    .t_valid(wd_valid), .t_ready(wd_ready), .t_base(wd_base), .t_stride(wd_stride), .t_nbytes(wd_nbytes),
    .r_valid(l0_valid), .r_ready(wk_ready), .r_part(o_part), .r_last(o_last), .r_data(o_data),
    .w_valid(rw_valid), .w_addr(rw_addr), .w_data(rw_data), .w_mask(rw_mask), .w_grant(wr_ready[L0NWL-1:0]),
    .c_valid(wk_cvalid), .c_part(wk_cpart), .rc_valid(wk_rc), .busy(wk_busy));
  generate
    if (DMA != 0) begin : g_dma
      if (DMAC != 0) begin : g_v3
        // contract version 3 (docs/39): the descriptor port it_*, the L1 read request issued here, a byte mask on the last word, an outcome per descriptor. The descriptor port dt_* is not used.
        l0_dma_in #(.NB(L0NB), .WB(L0WB), .DEPTH(L0DEPTH), .AWD(L0AWD), .NWL(L0NWL), .DQ(DIDQ), .OQ(DIOQ), .LW(16), .MASKG(L0MASKG), .IDW(8), .WAW(L1AWX), .OWN(L1OWN), .TKW(OWTK)) u_dma (.clk(clk), .rst_n(rst_n), .link_up(lk_up), .lkab(lk_abort),
          .cfg_wlo(p0_alo), .cfg_whi(p0_ahi), .t_tok(it_tok), .rq_tok(di_rq_tok), .rq_den(p0_rq_den), .t_valid(it_valid), .t_ready(it_ready), .t_err(it_err), .t_code(it_code), .t_base(it_base), .t_words(it_words), .t_last(it_last), .t_glg(it_glg), .t_g0(it_g0),
          .t_l1(it_l1), .t_id(it_id), .rq_valid(di_rq_valid), .rq_ready(p0_rq_ready), .rq_err(p0_rq_err), .rq_addr(di_rq_addr), .rq_words(di_rq_words), .rq_last(di_rq_last),
          .s_count(dq_count), .s_data(dq_data), .s_take(ds_take), .w_valid(dm_valid), .w_addr(dm_addr), .w_data(dm_data), .w_mask(dm_mask), .w_grant(wr_ready[DMX +: L0NWL]),
          .c_valid(ic_valid), .c_ready(ic_ready), .c_id(ic_id), .c_status(ic_status), .d_valid(dm_done), .busy(dm_busy), .lk_err(di_lk_err), .o_out(), .o_iss(), .o_owed());
        assign dt_ready = 1'b0;
        // the link of port 0: the flush handshake; an abort when the L1 was reset or refused what a controller had passed
        dma_link u_lk (.clk(clk), .rst_n(rst_n), .fl_done(p0_fl_done), .lk_err(di_lk_err || (oh_valid && oh_ready_e && p0_wq_err && !p0_wq_den)), .fl_req(pe_fl_req), .link_up(lk_up), .lkab(lk_abort), .lrst_n(lk_lrst_n),
          .st_lkerr(lk_error), .o_aborts(lk_aborts));
      end else begin : g_v12
      l0_dma #(.NB(L0NB), .WB(L0WB), .AWD(L0AWD), .NWL(L0NWL), .DQ(DMADQ), .LW(16), .MASKG(L0MASKG)) u_dma (.clk(clk), .rst_n(rst_n),
        .t_valid(dt_valid), .t_ready(dt_ready), .t_base(dt_base), .t_words(dt_words), .t_glg(dt_glg), .t_g0(dt_g0), .s_count(dq_count), .s_data(dq_data), .s_take(ds_take),
        .w_valid(dm_valid), .w_addr(dm_addr), .w_data(dm_data), .w_mask(dm_mask), .w_grant(wr_ready[DMX +: L0NWL]), .d_valid(dm_done), .busy(dm_busy));
        assign it_ready = 1'b0; assign it_err = 1'b0; assign it_code = 3'd0; assign ic_valid = 1'b0; assign ic_id = 8'd0; assign ic_status = 2'd0; assign di_rq_tok = '0; assign di_rq_valid = 1'b0; assign di_rq_addr = 32'd0; assign di_rq_words = 16'd0; assign di_rq_last = '0;
        assign di_lk_err = 1'b0; assign pe_fl_req = 1'b0; assign lk_up = 1'b0; assign lk_abort = 1'b0; assign lk_lrst_n = rst_n; assign lk_error = 1'b0; assign lk_aborts = 8'd0;
      end
      if (GVU != 0) begin : g_w assign wr_valid = {bg_valid, gv_valid, dm_valid, rw_valid}; assign wr_addr = {bg_addr, gv_addr, dm_addr, rw_addr}; assign wr_data = {bg_data, gv_data, dm_data, rw_data}; assign wr_mask = {bg_mask, gv_mask, dm_mask, rw_mask}; end
      else begin : g_w assign wr_valid = {bg_valid, dm_valid, rw_valid}; assign wr_addr = {bg_addr, dm_addr, rw_addr}; assign wr_data = {bg_data, dm_data, rw_data}; assign wr_mask = {bg_mask, dm_mask, rw_mask}; end
    end else begin : g_nodma
      if (GVU != 0) begin : g_w assign wr_valid = {bg_valid, gv_valid, rw_valid}; assign wr_addr = {bg_addr, gv_addr, rw_addr}; assign wr_data = {bg_data, gv_data, rw_data}; assign wr_mask = {bg_mask, gv_mask, rw_mask}; end
      else begin : g_w assign wr_valid = {bg_valid, rw_valid}; assign wr_addr = {bg_addr, rw_addr}; assign wr_data = {bg_data, rw_data}; assign wr_mask = {bg_mask, rw_mask}; end
      assign dm_valid = '0; assign dm_addr = '0; assign dm_data = '0; assign dm_mask = '0; assign dt_ready = 1'b1; assign ds_take = '0; assign dm_done = 1'b0; assign dm_busy = 1'b0;
      assign it_ready = 1'b0; assign it_err = 1'b0; assign it_code = 3'd0; assign ic_valid = 1'b0; assign ic_id = 8'd0; assign ic_status = 2'd0; assign di_rq_tok = '0; assign di_rq_valid = 1'b0; assign di_rq_addr = 32'd0; assign di_rq_words = 16'd0; assign di_rq_last = '0;
      assign di_lk_err = 1'b0; assign pe_fl_req = 1'b0; assign lk_up = 1'b0; assign lk_abort = 1'b0; assign lk_lrst_n = rst_n; assign lk_error = 1'b0; assign lk_aborts = 8'd0;
    end
    if (INGQ != 0 && DMA != 0) begin : g_ing
      l0_ingress_sel #(.ORG(INGORG), .WB(L0WB), .QW(INGQ), .NI(INGNI), .NO(L0NWL)) u_ing (.clk(clk), .rst_n(dl_rst_n), .cfg_pw(cfg_pw), .i_count(ig_count_e), .i_data(ig_data_e), .i_take(ig_take), .free(ig_free),
        .o_count(ig_ocount), .o_data(ig_odata), .o_take(ds_take), .level(ig_level));
      assign dq_count = (ig_ocount < cfg_dmalanes) ? ig_ocount : cfg_dmalanes; assign dq_data = ig_odata;
    end else begin : g_noing
      assign dq_count = ds_count; assign dq_data = ds_data; assign ig_take = '0; assign ig_free = '0; assign ig_level = '0; assign ig_ocount = '0; assign ig_odata = '0;
    end
  endgenerate
  assign wr_urg = (f_level >= cfg_wurg);
  drain_fwd #(.C(C), .F(F), .FW(FW), .RW(RW), .DP((NCB == 2) ? 1 : 0)) u_fwd (.clk(clk), .rst_n(rst_n), .in_valid(out_valid), .in_ready(out_ready),
    .in0_row(out_row), .in1_row(out1_row), .in_last({out1_last, out_last}), .in0_data(out_data), .in1_data(out1_data),
    .cfg_op(4'b0), .cfg_bf16(cfg_bf), .cfg_fwd(2'b0), .l0_valid(l0_valid), .l0_ready(wk_ready), .gvu_valid(gvu_valid), .gvu_ready(1'b1),
    .out_part(o_part), .out_row(o_row), .out_last(o_last), .out_data(o_data), .level(f_level));
`ifdef PE_PROTOCOL_MONITORS
  // Contract monitors on the internal interfaces. They observe; nothing here drives a signal of the design. Not part of any synthesis.
  //   0 reader -> feeder beat (RV)        1 / 2 engine -> result FIFO, partition 0 / 1 (RV)      3 result FIFO -> result writer (RV)
  //   4 .. 7 write lanes of write client 0 .. 3 (request / grant, RV)      8 read lanes of the feeder's readers      9 read lanes of the vector client
  //   10 DMA source stream, consumer rules (CT1, CT2)     11 the same, producer rule (CT4)      12 link -> ingress, consumer rules (CT1 to CT3)      13 the same, producer rule (CT4)
  //   14 DMA descriptor completion (CP)      15 beat descriptors      16 DMA descriptors      17 vector descriptors (harness -> RTL, RV)
  wire [15:0] pv [0:17]; wire [31:0] pc [0:17];
  genvar gm, gk;
  generate
    for (gm = 0; gm < 18; gm = gm + 1) begin : g_pm assign pm_viol[gm*16 +: 16] = pv[gm]; assign pm_cnt[gm*32 +: 32] = pc[gm]; end
    rv_monitor #(.W(4 + KW + SWW + KW + 1 + PWW + BWE*16)) m_ld (.clk(clk), .rst_n(rst_n), .valid(ld_valid[0]), .ready(ld_ready[0]),
      .payload({ld_kind[0], ld_buf[0], ld_ctx[0], ld_first[0], ld_idx[KW-1:0], ld_seg[SWW-1:0], ld_cnt[KW:0], ld_rows[PWW-1:0], ld_data[BWE*16-1:0]}), .viol(pv[0]), .transfers(pc[0]));
    rv_monitor #(.W(RW + 1 + TW + C*32)) m_o0 (.clk(clk), .rst_n(rst_n), .valid(out_valid[0]), .ready(out_ready[0]), .payload({out_row, out_last, out_tag, out_data}), .viol(pv[1]), .transfers(pc[1]));
    rv_monitor #(.W(RW + 1 + TW + C*32)) m_o1 (.clk(clk), .rst_n(rst_n), .valid(out_valid[1]), .ready(out_ready[1]), .payload({out1_row, out1_last, out1_tag, out1_data}), .viol(pv[2]), .transfers(pc[2]));
    rv_monitor #(.W(2 + RW + C*32)) m_wk (.clk(clk), .rst_n(rst_n), .valid(l0_valid), .ready(wk_ready), .payload({o_part, o_last, o_row, o_data}), .viol(pv[3]), .transfers(pc[3]));
    for (gm = 0; gm < 4; gm = gm + 1) begin : g_wc
      if (gm < L0NWC) begin : g_on
        wire [15:0] lv_ [0:L0NWL-1]; wire [31:0] lc_ [0:L0NWL-1]; wire [16*L0NWL-1:0] fv; wire [32*L0NWL-1:0] fc;
        for (gk = 0; gk < L0NWL; gk = gk + 1) begin : g_l
          rv_monitor #(.W(L0AWD + L0WB*8 + L0MKW)) m (.clk(clk), .rst_n((DMA != 0 && gm == DMX / L0NWL) ? mon_rst_n : rst_n), .valid(wr_valid[gm*L0NWL + gk]), .ready(wr_ready[gm*L0NWL + gk]),
            .payload({wr_addr[(gm*L0NWL + gk)*L0AWD +: L0AWD], wr_data[(gm*L0NWL + gk)*L0WB*8 +: L0WB*8], wr_mask[(gm*L0NWL + gk)*L0MKW +: L0MKW]}), .viol(lv_[gk]), .transfers(lc_[gk]));
          assign fv[gk*16 +: 16] = lv_[gk] + ((gk == 0) ? 16'd0 : fv[(gk == 0 ? 0 : gk-1)*16 +: 16]); assign fc[gk*32 +: 32] = lc_[gk] + ((gk == 0) ? 32'd0 : fc[(gk == 0 ? 0 : gk-1)*32 +: 32]);
        end
        assign pv[4 + gm] = fv[(L0NWL-1)*16 +: 16]; assign pc[4 + gm] = fc[(L0NWL-1)*32 +: 32];
      end else begin : g_off assign pv[4 + gm] = 16'd0; assign pc[4 + gm] = 32'd0; end
    end
    begin : g_rq
      wire [15:0] lv_ [0:NP*L0NL-1]; wire [31:0] lc_ [0:NP*L0NL-1]; wire [16*NP*L0NL-1:0] fv; wire [32*NP*L0NL-1:0] fc;
      for (gk = 0; gk < NP*L0NL; gk = gk + 1) begin : g_l
        rv_monitor #(.W(L0AWD)) m (.clk(clk), .rst_n(rst_n), .valid(rq_valid[gk]), .ready(rq_grant[gk]), .payload(mq_addr[gk*L0AWD +: L0AWD]), .viol(lv_[gk]), .transfers(lc_[gk]));
        assign fv[gk*16 +: 16] = lv_[gk] + ((gk == 0) ? 16'd0 : fv[(gk == 0 ? 0 : gk-1)*16 +: 16]); assign fc[gk*32 +: 32] = lc_[gk] + ((gk == 0) ? 32'd0 : fc[(gk == 0 ? 0 : gk-1)*32 +: 32]);
      end
      assign pv[8] = fv[(NP*L0NL-1)*16 +: 16]; assign pc[8] = fc[(NP*L0NL-1)*32 +: 32];
    end
    begin : g_gq
      wire [15:0] lv_ [0:L0NL-1]; wire [31:0] lc_ [0:L0NL-1]; wire [16*L0NL-1:0] fv; wire [32*L0NL-1:0] fc;
      for (gk = 0; gk < L0NL; gk = gk + 1) begin : g_l
        rv_monitor #(.W(L0AWD)) m (.clk(clk), .rst_n(rst_n), .valid(gq_valid[gk]), .ready(gq_grant[gk]), .payload(gq_addr[gk*L0AWD +: L0AWD]), .viol(lv_[gk]), .transfers(lc_[gk]));
        assign fv[gk*16 +: 16] = lv_[gk] + ((gk == 0) ? 16'd0 : fv[(gk == 0 ? 0 : gk-1)*16 +: 16]); assign fc[gk*32 +: 32] = lc_[gk] + ((gk == 0) ? 32'd0 : fc[(gk == 0 ? 0 : gk-1)*32 +: 32]);
      end
      assign pv[9] = fv[(L0NL-1)*16 +: 16]; assign pc[9] = fc[(L0NL-1)*32 +: 32];
    end
    ct_monitor #(.NW(L0NWL), .WB(L0WB), .CW(DCW), .RW(DCW), .CHECK_ROOM(0)) m_ds (.clk(clk), .rst_n(mon_rst_n), .count(dq_count), .take(ds_take), .data(dq_data), .width(DCW'(L0NWL)), .room({DCW{1'b0}}),
      .viol_consumer(pv[10]), .viol_producer(pv[11]), .words(pc[10]));
    assign pc[11] = pc[10];
    ct_monitor #(.NW(INGNI), .WB(L0WB), .CW(IGW), .RW(IGC), .CHECK_ROOM((INGQ != 0) ? 1 : 0)) m_ig (.clk(clk), .rst_n(mon_rst_n), .count(ig_count_e), .take(ig_take), .data(ig_data_e), .width(cfg_pw), .room(ig_free),
      .viol_consumer(pv[12]), .viol_producer(pv[13]), .words(pc[12]));
    assign pc[13] = pc[12];
    // PE-1.5d: under region ownership a descriptor counts from its AUTHORIZATION (the L1 accepts its request: clause DA-1), not from its admission: a descriptor that
    // ends DENIED was admitted and is never executed. The two completion monitors then watch the request channel of port 0 in the place of the descriptor port
    completion_monitor #(.NWL(L0NWL), .LW(16), .DQ((DMAC != 0) ? DIDQ : DMADQ), .QD(((DMAC != 0) ? DIDQ : DMADQ) + 2)) m_cp (.clk(clk), .rst_n(mon_rst_n),
      .t_valid((L1OWN != 0) ? (di_rq_valid && !p0_rq_err) : (DMAC != 0) ? (it_valid && !it_err) : dt_valid),
      .t_ready((L1OWN != 0) ? p0_rq_ready : (DMAC != 0) ? it_ready : dt_ready), .t_words((L1OWN != 0) ? di_rq_words : (DMAC != 0) ? it_words : dt_words), .w_valid(dm_valid), .w_grant(wr_ready[DMX +: L0NWL] & {L0NWL{(DMA != 0)}}),
      .done(dm_done), .viol(pv[14]), .accepted(), .completed(pc[14]), .committed_words());
    rv_monitor #(.W(MW + L0NWW + L0SHW + L0NBW + L0NL*L0AWD)) m_d (.clk(clk), .rst_n(rst_n), .valid(d_valid[0]), .ready(d_ready[0]), .payload({d_meta[MW-1:0], d_nw[L0NWW-1:0], d_shift[L0SHW-1:0], d_nbytes[L0NBW-1:0], d_addr[L0NL*L0AWD-1:0]}),
      .viol(pv[15]), .transfers(pc[15]));
    rv_monitor #(.W(L0AWD + 16 + 4 + 8)) m_dt (.clk(clk), .rst_n(rst_n), .valid(dt_valid), .ready(dt_ready), .payload({dt_base, dt_words, dt_glg, dt_g0}), .viol(pv[16]), .transfers(pc[16]));
    rv_monitor #(.W(4 + 3*L0AWD + 16 + 12 + 24 + 1)) m_gt (.clk(clk), .rst_n(rst_n), .valid(gt_valid), .ready(gt_ready), .payload({gt_op, gt_base, gt_words, gt_glg, gt_g0, gt_crit}), .viol(pv[17]), .transfers(pc[17]));
    // PE-1.3 channels: 0 read-out descriptors (RV)   1 L1 write request (RV)   2 egress stream, consumer rules (CT1, CT2)   3 the same, producer rule (CT4)
    //   4 read lanes of the read-out engine (request / grant, RV)   5 read-out completion (CP, direction 1)
    wire [15:0] qv [0:5]; wire [31:0] qc_ [0:5];
    for (gm = 0; gm < 6; gm = gm + 1) begin : g_pm2 assign pm2_viol[gm*16 +: 16] = qv[gm]; assign pm2_cnt[gm*32 +: 32] = qc_[gm]; end
    rv_monitor #(.W(L0AWD + 16 + DOLB + 4 + 8 + 32 + 8)) m_ot (.clk(clk), .rst_n(rst_n), .valid(ot_valid), .ready(ot_ready), .payload({ot_base, ot_words, ot_last, ot_glg, ot_g0, ot_l1, ot_id}), .viol(qv[0]), .transfers(qc_[0]));
    rv_monitor #(.W(32 + 16 + DOLB + 8 + 2)) m_oh (.clk(clk), .rst_n(mon_rst_n), .valid(oh_valid), .ready(oh_ready_e), .payload({oh_addr, oh_words, oh_last, oh_id, oh_epoch}), .viol(qv[1]), .transfers(qc_[1]));
    ct_monitor #(.NW(DONO), .WB(L0WB), .CW(DOOW), .RW(DOOW), .CHECK_ROOM(0)) m_eg (.clk(clk), .rst_n(mon_rst_n), .count(eg_count), .take(eg_take_e), .data(eg_data), .width(DOOW'(DONO)), .room({DOOW{1'b0}}),
      .viol_consumer(qv[2]), .viol_producer(qv[3]), .words(qc_[2]));
    assign qc_[3] = qc_[2];
    begin : g_oq
      wire [15:0] lv_ [0:DONL-1]; wire [31:0] lc_ [0:DONL-1]; wire [16*DONL-1:0] fv; wire [32*DONL-1:0] fc;
      for (gk = 0; gk < DONL; gk = gk + 1) begin : g_l
        rv_monitor #(.W(L0AWD)) m (.clk(clk), .rst_n(rst_n), .valid(oq_valid[gk]), .ready(oq_grant[gk]), .payload(oq_addr[gk*L0AWD +: L0AWD]), .viol(lv_[gk]), .transfers(lc_[gk]));
        assign fv[gk*16 +: 16] = lv_[gk] + ((gk == 0) ? 16'd0 : fv[(gk == 0 ? 0 : gk-1)*16 +: 16]); assign fc[gk*32 +: 32] = lc_[gk] + ((gk == 0) ? 32'd0 : fc[(gk == 0 ? 0 : gk-1)*32 +: 32]);
      end
      assign qv[4] = fv[(DONL-1)*16 +: 16]; assign qc_[4] = fc[(DONL-1)*32 +: 32];
    end
    out_completion_monitor #(.LW(16), .IDW(8), .EPW(2), .CW(DOOW), .QD(DODQ + DOCQ + 1)) m_ocp (.clk(clk), .rst_n(mon_rst_n), .t_valid((L1OWN != 0) ? oh_valid : ot_valid), .t_ready((L1OWN != 0) ? oh_ready_e : ot_ready), .t_err((L1OWN != 0) ? p0_wq_err : ot_err),
      .t_words((L1OWN != 0) ? oh_words : ot_words), .t_id((L1OWN != 0) ? oh_id : ot_id), .e_take(eg_take_e),
      .k_valid(ok_valid_e), .k_id(ok_id_e), .k_epoch(ok_epoch_e), .cfg_epoch(oh_epoch_cfg), .d_valid(od_done), .d_id(od_id), .viol(qv[5]), .accepted(), .completed(qc_[5]), .words());
    // PE-1.4: the L1 side of port 0 (the obligations of docs/31), when the L1 is RTL
    if (L1 != 0) begin : g_pm3
      l1_link_monitor #(.NI(INGNI), .NO(DONO), .QD(((L1RQ > L1WQ) ? L1RQ : L1WQ) + 1)) m_l1 (.clk(clk), .rst_n((L1CV == 2) ? (l1r_n && l1_open[0]) : rst_n),      // version 2: the L1's own reset and the state of its port; a PE in reset is a silent client of an L1 that may still be answering
       .rq_valid(((DMAC != 0) ? di_rq_valid : r_rq_valid) && !p0_rq_err), .rq_ready(p0_rq_ready), .rq_words((DMAC != 0) ? di_rq_words : r_rq_words), .ig_count(ig_count_e), .ig_take(ig_take),
        .wq_valid(oh_valid && !p0_wq_err), .wq_ready(oh_ready_e), .wq_words(oh_words), .wq_id(oh_id), .wq_epoch(oh_epoch), .eg_count(eg_count), .eg_take(eg_take_e), .k_valid(ok_valid_e), .k_id(ok_id_e), .k_epoch(ok_epoch_e),
        .lim_r((cfg_l1rmax[7:0] < L1RQ) ? cfg_l1rmax[7:0] : 8'(L1RQ)), .lim_w((cfg_l1wmax[7:0] < L1WQ) ? cfg_l1wmax[7:0] : 8'(L1WQ)), .viol(pm3_viol), .n_rq(), .n_wq(), .n_k());
    end else begin : g_nopm3 assign pm3_viol = '0; end
  endgenerate
`endif
`ifdef PE_SIM_PROBES
  assign p_en = dut.en; assign p_want = dut.want; assign p_pend = dut.pv; assign p_own = dut.own; assign p_conf = dut.conflict; assign p_launch = dut.launch;
  generate
    for (gi = 0; gi < R; gi = gi + 1) begin : g_pr
      assign p_f[gi] = dut.f_h[gi][0];
      for (gj = 0; gj < C; gj = gj + 1) begin : g_pc assign p_v[gi*C + gj] = dut.v_h[gi][gj]; end
    end
    // backdoor: preload of the banks before the run and read-out after it. Word address as everywhere: MAP 0 interleaved (bank = address mod NB), MAP 1 blocked.
    wire [L0WB*8-1:0] bd_q [0:L0NB-1];
    for (gi = 0; gi < L0NB; gi = gi + 1) begin : g_bd
      wire hit = (L0MAP == 0) ? ((bd_addr % L0NB) == gi) : ((bd_addr / L0DEPTH) == gi);
      wire [31:0] ix = (L0MAP == 0) ? (bd_addr / L0NB) : (bd_addr % L0DEPTH);
      always @(posedge clk) if (bd_we && hit) g_l0.u_l0.g_bank[gi].u.mem[ix] <= bd_wdata;
      assign bd_q[gi] = g_l0.u_l0.g_bank[gi].u.mem[ix];
    end
    assign bd_rdata = bd_q[(L0MAP == 0) ? (bd_addr % L0NB) : (bd_addr / L0DEPTH)];
  endgenerate
`endif
endmodule
