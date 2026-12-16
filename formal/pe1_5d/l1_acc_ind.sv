// PE-1.5 stage f, group decomp (docs/77 section 5: a decomposition ATTEMPT for the three two-port checks that timed out in stage d; budget line: contingency).
// FORMAL ONLY. rtl/l1/l1_top.v ALONE (unchanged), two ports, requests, words, flushes and windows free; no table, no front.
// Piece (ii) of the decomposition, WRITE HALF: W-own. A bank write to the symbolic word address `fa` for port p happens only while a write request of port p
// whose range covers `fa` has been accepted by the guard and is not yet acknowledged (or flushed). With the table's inductive properties (every request the guard
// is given is authorized on the state of its cycle; an entry does not leave WRITING / RETIRING while a write of its writer is outstanding) this would give
// property B1 of formal/pe1_5d/own_l1_fv.sv at the banks without a bound, PROVIDED the table's outstanding counts cover the L1's (assumption E-b and the
// agreement of the ends). The ghost below is the CLIENT's knowledge: per port the accepted, unacknowledged write requests, in order, each with "covers fa".
module l1_acc_ind #(parameter TP = 1, parameter RLAT = 1) (input wire clk);
  localparam NP = 2, NB = 2, DEPTH = 2, AW = 2, WB = 1, NI = 1, NO = 1, NLR = 1, NLW = 1, RQ = 1, WQ = 2, RB = 2, WF = 2, IW = 1, OW = 1, TGW = 1, FPW = 1, MKW = 1;
  (* anyseq *) reg [NP-1:0] fl_req, rq_valid, wq_valid; (* anyseq *) reg [NP*(AW+1)-1:0] cfg_wlo, cfg_whi; (* anyseq *) reg [NP*32-1:0] rq_addr, wq_addr; (* anyseq *) reg [NP*16-1:0] rq_words, wq_words;
  (* anyseq *) reg [NP*8-1:0] wq_id; (* anyseq *) reg [NP*2-1:0] wq_epoch; (* anyseq *) reg [NP*IW-1:0] ig_take; (* anyseq *) reg [NP*OW-1:0] eg_count; (* anyseq *) reg [NP*NO*8-1:0] eg_data;
  (* anyconst *) reg [AW-1:0] fa; (* anyconst *) reg [NP*4-1:0] cfg_pri;
  reg f_init = 1'b1; always @(posedge clk) f_init <= 1'b0; wire rst_n = !f_init;
  wire [NP-1:0] g_rq_err, g_wq_err, rq_ready, wq_ready, o_open, fl_done, k_valid, st_illegal; wire [NP*3-1:0] g_rq_code, g_wq_code; wire [NP*IW-1:0] ig_count; wire [NP*NI*8-1:0] ig_data; wire [NP*OW-1:0] eg_take;
  wire [NP*8-1:0] k_id, o_rout, o_wout; wire [NP*2-1:0] k_epoch, p_epoch; wire [NP*(TGW+1)-1:0] o_rocc, o_rinfl; wire [NP*(FPW+1)-1:0] o_wfifo; wire [NP-1:0] o_rwwin, o_rwarb, o_rwlink, o_wwarb, es_fifo, es_nohdr;
  wire [NP*NLR-1:0] ob_rvalid, ob_rgrant; wire [NP*NLW-1:0] ob_wvalid, ob_wgrant; wire [NP*NLW*AW-1:0] ob_waddr; wire [NP*NLW*MKW-1:0] ob_wmask; wire [NB-1:0] b_rd, b_wr; wire [NB*2*NP-1:0] b_req, b_gnt;
  l1_top #(.NB(NB), .DEPTH(DEPTH), .WB(WB), .MASKG(1), .TP(TP), .RLAT(RLAT), .NP(NP), .NI(NI), .NO(NO), .NLR(NLR), .NLW(NLW), .RQ(RQ), .WQ(WQ), .RB(RB), .WF(WF), .POL(1), .BND(4), .CV(2)) u_l1 (.clk(clk), .rst_n(rst_n),
    .fl_req(fl_req), .fl_done(fl_done), .p_epoch(p_epoch), .cfg_wlo(cfg_wlo), .cfg_whi(cfg_whi), .rq_err(g_rq_err), .rq_code(g_rq_code), .wq_err(g_wq_err), .wq_code(g_wq_code), .o_open(o_open),
    .cfg_iw({NP{1'b1}}), .cfg_ew({NP{1'b1}}), .cfg_rmax({NP{8'd1}}), .cfg_wmax({NP{8'd2}}), .cfg_pri(cfg_pri), .rq_valid(rq_valid), .rq_ready(rq_ready), .rq_addr(rq_addr), .rq_words(rq_words), .rq_last({NP{1'b0}}),
    .ig_count(ig_count), .ig_data(ig_data), .ig_take(ig_take), .wq_valid(wq_valid), .wq_ready(wq_ready), .wq_addr(wq_addr), .wq_words(wq_words), .wq_last({NP{1'b0}}), .wq_id(wq_id), .wq_epoch(wq_epoch),
    .eg_count(eg_count), .eg_data(eg_data), .eg_take(eg_take), .k_valid(k_valid), .k_id(k_id), .k_epoch(k_epoch), .st_illegal(st_illegal), .o_rout(o_rout), .o_wout(o_wout), .o_rocc(o_rocc), .o_rinfl(o_rinfl), .o_wfifo(o_wfifo),
    .o_rwwin(o_rwwin), .o_rwarb(o_rwarb), .o_rwlink(o_rwlink), .o_wwarb(o_wwarb), .es_fifo(es_fifo), .es_nohdr(es_nohdr), .ob_rvalid(ob_rvalid), .ob_rgrant(ob_rgrant), .ob_wvalid(ob_wvalid), .ob_wgrant(ob_wgrant), .ob_waddr(ob_waddr),
    .ob_wmask(ob_wmask), .b_rd(b_rd), .b_wr(b_wr), .b_req(b_req), .b_gnt(b_gnt));
  // the client's record of its outstanding write requests (at most WQ = 2 per port): does each cover `fa`
  reg [1:0] gv [0:NP-1]; reg [1:0] gc [0:NP-1]; integer p; reg acc, cov; reg [32:0] lo, hi;
  always @(posedge clk) for (p = 0; p < NP; p = p + 1) begin
    acc = wq_valid[p] && wq_ready[p] && !g_wq_err[p]; lo = {1'b0, wq_addr[p*32 +: 32]}; hi = lo + {17'd0, wq_words[p*16 +: 16]}; cov = (lo <= {31'd0, fa}) && ({31'd0, fa} < hi);
    if (!rst_n || fl_done[p]) begin gv[p] <= 2'b00; gc[p] <= 2'b00; end
    else begin
      if (k_valid[p] && acc) begin gv[p] <= {1'b1, gv[p][1]}; gc[p] <= gv[p][1] ? {cov, gc[p][1]} : {1'b0, cov}; if (!gv[p][1]) gv[p] <= 2'b01; end
      else if (k_valid[p]) begin gv[p] <= {1'b0, gv[p][1]}; gc[p] <= {1'b0, gc[p][1]}; end
      else if (acc) begin if (!gv[p][0]) begin gv[p] <= 2'b01; gc[p] <= {1'b0, cov}; end else begin gv[p][1] <= 1'b1; gc[p][1] <= cov; end end
    end
  end
  always @* if (rst_n) for (p = 0; p < NP; p = p + 1) begin
    if (ob_wgrant[p] && ob_waddr[p*AW +: AW] == fa) assert ((gv[p][0] && gc[p][0]) || (gv[p][1] && gc[p][1]));      // W-own
    cover (ob_wgrant[p] && ob_waddr[p*AW +: AW] == fa && gv[p][1] && gc[p][1] && !gc[p][0]);      // a write for the SECOND outstanding request while the first does not cover fa
  end
endmodule
