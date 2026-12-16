// pe_sim: standalone C++ (Verilator) simulation of rtl/matrix_subsystem_top.sv  (docs/05_simulation_framework.md)
//
// The C++ code owns the clock, the reset, every input of the subsystem and the end of the run. It plays the parts of the
// PE that are not RTL yet -- the tile sequencer with its operand-context bookkeeping, the DMA scheduler and refill link,
// the list of synthetic vector operations, an optional background writer -- and it checks and counts everything.
//
// It is a port of the bench sim/sv/mx/tb_mxs.sv (the validated reference, unchanged from aix-arch) for the configuration
// this top covers: streaming engine, banked L0, result writeback. Section numbers and variable names follow the bench so
// that the two can be read side by side. With the same workload and options the two produce the same event file, the
// same per-cycle files, the same counters and the same final memory contents (tests/integration/test_differential.py).
// Options of the bench that only exist with its ideal operand source or its ideal sink (+srcmb, +srcp, +srclat, +ldskip,
// +uncon, +sinkmode, +rst) are refused, not ignored.
//
// A cycle is identified by the number of rising clock edges since the end of reset; an event at cycle c happened in the
// clock cycle that ended at edge c.
#include <algorithm>
#include <chrono>
#include <cinttypes>
#include <cstdarg>
#include <cstdio>
#include <deque>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "Vmatrix_subsystem_top.h"
#include "verilated.h"
#if VM_TRACE_FST
#include "verilated_fst_c.h"
#endif
#include "bits.h"
#include "json.h"
#include "protocol_monitor.hpp"
#include "pe_params.h"      // generated from config/*.yaml by tools/gen_params.py: namespace P

using std::string;
using std::vector;
typedef long long ll;

// ---------------------------------------------------------------- derived constants (as the localparams of the bench and of the top)
static constexpr int clog2c(ll x) { int r = 0; while ((1LL << r) < x) r++; return r; }
namespace D {
using namespace P;
constexpr int LD = (KMAX > C) ? KMAX : C, H = R / 2, NCX = NC;
constexpr int BWE = (BW == 0) ? LD : BW, AWE = (BWE < KMAX) ? BWE : KMAX;
constexpr int SWW = (KMAX / AWE > 1) ? clog2c(KMAX / AWE) : 1, PWW = clog2c(PF + 1);
constexpr int NAWW = (TOPO == 2) ? 2 : 1, NU = (TOPO == 2) ? 2 : 1, BUSB = BWE * 2;
constexpr int L0NL = (BUSB / L0WB < 1 ? 1 : BUSB / L0WB) + ((L0FIX != 0) ? 0 : 1);
constexpr int L0AWD = (L0NB * L0DEPTH > 1) ? clog2c(L0NB * L0DEPTH) : 1, L0TGW = (L0RB > 1) ? clog2c(L0RB) : 1;
constexpr int L0NWW = clog2c(L0NL + 1), L0SHW = (L0WB > 1) ? clog2c(L0WB) : 1, L0NBW = clog2c(BUSB + 1);
constexpr int MW = 4 + KW + SWW + (KW + 1) + PWW + 3;
constexpr int L0NWL = (C * 4 + L0WB - 1) / L0WB, L0NWC = 2 + ((DMA != 0) ? 1 : 0) + ((GVU != 0) ? 1 : 0), L0NWX = L0NWC * L0NWL, L0MKW = L0WB / L0MASKG;
constexpr int BGX = (L0NWC - 1) * L0NWL, DMX = L0NWL, DCW = clog2c(L0NWL + 1), GVX = L0NWL * ((DMA != 0) ? 2 : 1);
constexpr int GVW = clog2c(((L0NL > L0NWL) ? L0NL : L0NWL) + 1), IGW = clog2c(INGNI + 1);
constexpr int RSW = 8, RNBW = clog2c(C * 4 + 1), WBITS = L0WB * 8, NWORDS = L0NB * L0DEPTH;
constexpr int OWRW = (L1OWNR > 1) ? clog2c(L1OWNR) : 1, OWTK = OWRW + L1OWNGW, OWPW = (L1NP > 1) ? clog2c(L1NP) : 1, OWAW = ((((ll)L1NB * L1DEPTH) > 1) ? clog2c((ll)L1NB * L1DEPTH) : 1) + 1;      // PE-1.5d: token and region control widths
constexpr int XOW = clog2c(DONO + 1), XLBW = clog2c(L0WB + 1);      // the widths of an egress count and of a count of valid last bytes (the xs_* pins of the capacity experiments)
constexpr int L0NRC = NP + ((GVU != 0) ? 1 : 0), L0NCL = L0NRC + ((DMAO != 0) ? 1 : 0);      // PE-1.3: read clients of the extended interconnect (readers, vector client, read-out engine)
}
using namespace D;
static_assert(L0NL <= 16 && L0NWL <= 16 && L0NB <= 64 && NP <= 2 && L0WB <= 64 && L0WB % 4 == 0 && MW <= 64, "configuration outside the harness limits");

// ---------------------------------------------------------------- inputs of the DUT: `cur` is on the ports, `nx` is what the bench assigns for the next cycle (the bench's non-blocking assignments)
struct In {
  bool rst_n = false;
  int d_valid = 0, d_nw[2] = {}, d_shift[2] = {}, d_nbytes[2] = {}, d_addr[2][16] = {}; uint64_t d_meta[2] = {};
  bool mode_req = false, shared_b1 = false; int start = 0, m[2] = {}, k[2] = {}, n[2] = {}, a_ctx = 0, b_ctx = 0, tag[2] = {}, stall = 0;
  int wd_valid = 0, wd_base[2] = {}, wd_stride[2] = {}, wd_nbytes[2] = {};
  bool dt_valid = false; int dt_base = 0, dt_words = 0, dt_glg = 0, dt_g0 = 0;
  bool it_valid = false; int it_l1 = 0, it_id = 0;      // PE-1.4 closure, contract version 3 (DMAC = 1): the direction-0 descriptor, whole (the L0 fields are dt_*); the harness issues no L1 read request
  // PE-1.4 closure, capacity experiments (option l1cap; docs/44): the system-side agent on L1 port 1 (the xs_* pins): refill writes and drain reads
  // PE-1.5d (L1OWN = 1): tokens of the descriptors and of the system side's requests, the seal flag of a read-out, one region control operation of port 1
  // PE-1.5 stage e (SYSA = 1): one operation offered to the system-side agent; the external data stream into it
  bool sa_valid = false; int sa_kind = 0, sa_words = 0, sa_tok = 0, sa_tag = 0, sa_lo = 0, sa_hi = 0, sa_wr = 0, sa_rdm = 0, sa_type = 0, sa_idx = 0, sa_xi_count = 0, sa_xi_base = -1; long long sa_addr = 0;
  int it_tok = 0, ot_tok = 0, xw_tok = 0, xr_tok = 0; bool ot_seal = false, rc_valid = false; int rc_op = 0, rc_ent = 0, rc_lo = 0, rc_hi = 0, rc_wr = 0, rc_rdm = 0, rc_gen = 0, rc_rg = -1;
  bool xw_valid = false, xr_valid = false; long long xw_addr = 0, xr_addr = 0; int xw_words = 0, xr_words = 0, xw_id = 0, xw_epoch = 0, xe_count = 0, xe_base = -1;
  int ds_count = 0, ds_base = 0, ig_count = 0, ig_base = 0;
  bool gt_valid = false, gt_crit = false; int gt_op = 0, gt_base[3] = {}, gt_words = 0, gt_glg[3] = {}, gt_g0[3] = {};
  int bg_valid = 0, bg_addr[16] = {}; Word bg_data[16]; uint64_t bg_mask[16] = {};
  bool ot_valid = false, rq_valid = false; int ot_base = 0, ot_words = 0, ot_last = 0, ot_glg = 0, ot_g0 = 0, ot_l1 = 0, ot_id = 0, rq_addr = 0, rq_words = 0;      // PE-1.3: read-out descriptor, L1 read request
};

struct Opts {      // run options: the plusargs of the bench, by the same names
  std::map<string, ll> v;
  ll get(const char* k, ll d) const { auto it = v.find(k); return it == v.end() ? d : it->second; }
};

static uint32_t nxt(uint32_t x) { return (x << 1) | (((x >> 31) ^ (x >> 21) ^ (x >> 1) ^ x) & 1); }
static uint64_t fnv1a(const string& s) { uint64_t h = 1469598103934665603ull; for (unsigned char c : s) { h ^= c; h *= 1099511628211ull; } return h; }

struct Bench {
  Vmatrix_subsystem_top* t = nullptr; VerilatedContext* ctx = nullptr;
#if VM_TRACE_FST
  VerilatedFstC* tfp = nullptr;
#endif
  uint64_t simtime = 0; In cur, nx; int last_ds_base = -1, last_ig_base = -1;
  // ---------------- workload
  int NOP = 0, nj = 0;
  vector<vector<uint16_t>> opA, opB; vector<int> opA_k, opB_n;      // block -> elements (row-major)
  vector<vector<uint32_t>> expv;                                    // tile -> m * n
  vector<int> j_seg, j_part, j_full, j_sh, j_m, j_k, j_n, j_a, j_b, j_arr;
  vector<int> pl[2]; int pc[2] = {0, 0};
  // ---------------- options
  int o_ldgap = 0, o_seed = 1, o_stall = 0, o_cyc = 0, o_maxcyc = 20000000, o_ldpol = 2, o_ldord = 0, o_prof = 0;
  int o_wrmb = 0, o_wrmode = 0, o_wrburst = 1, o_wrboff = 0, o_wrgroup = 0, o_wrbase = 0, o_wrspan = 1, o_wrmask = 0, o_wrlanes = 1, o_resbf = 0;
  int o_dmamb = 0, o_dmalanes = 1, o_dmacap = 0, o_resglg = 0, o_resg0 = 0, o_gvuvl = 1, o_gvugap = 0, o_cvpol = 0, o_cvgap = 0;
  int o_prw = 0, o_pdm = 1, o_pgc = 2, o_pgi = 2, o_wurg = (F + 1) / 2, o_dmaper = 0, o_dmaon = 1;
  int o_lkmode = 1, o_lkpw = 4, o_lkper = 64, o_lkon = 16, o_lkburst = 4, o_lkuq = 64, o_lkcl = 0, o_lkover = 0;
  string outpfx;
  // ---------------- DMA schedule
  struct DO { int kind, blk, slot, base, words, pre, glg, g0, init, off, pay, rem = 0, elig = -1, push = -1, first = -1, wait = 0, lim = 0; long long l1p = -1; int sys = -1; int rg = -1; };      // l1p, sys: capacity experiments: the L1 address of the source and the refill it waits for
  vector<DO> dob; int ndo = 0, dpush = 0, dcur = 0, dsp = 0, dend = 0, dwtot = 0; ll dcredit = 0; bool dt_prev = false;
  std::deque<int> v3_out_ids; int v3_out_n = 0, v3_in_n = 0;      // contract version 3: identifiers of the accepted read-out descriptors whose outcome is owed; outcomes seen
  vector<Word> ddw; std::unordered_map<int, Word> dexp;
  vector<char> resA, resB, acc_t; int slot_kind[256], slot_blk[256];
  ll n_dm_words = 0, n_dm_wait = 0, n_dm_lim = 0, n_dm_noreg = 0, n_dm_busy = 0, n_dm_pay = 0, n_dm_ops = 0, n_wdma[2] = {}, res_bytes = 0, res_sum = 0, res_max = 0, res_init = 0, n_dm_take = 0;
  ll dq_max = 0, dq_sum = 0;
  // ---------------- vector-unit operation list
  struct GO { int op, s0, s1, d, words, glg[3], g0[3], pre, at, crit = 0, elig = -1, push = 0, first = 0, rw = 0, ww = 0; };
  vector<GO> gop; int ngo = 0, gpush = 0, gcur = 0, g_loop = 0; bool gt_prev = false, g_open = false; vector<int> gv_need;
  std::unordered_map<int, int> gs_idx[2], gd_idx; vector<Word> g_rv[2]; vector<int> g_rgot[2], g_wgot; uint32_t g_xchk = 0;
  Word g_pipe[16][4]; bool g_pv[16][4] = {};
  ll n_gv_rd = 0, n_gv_wr = 0, n_gv_rwait = 0, n_gv_wwait = 0, n_gv_busy = 0, n_gv_ops = 0, n_gv_desc = 0, n_gv_step = 0, n_gv_stall = 0, n_gv_slots = 0, n_gv_lat = 0, n_gv_back = 0, n_gv_brd[64] = {}, n_gv_bwr[64] = {}, n_wgv[2] = {};
  int gv_lat_max = 0, gv_last = 0, n_hazard = 0, n_crit_ops = 0;
  // ---------------- converter-aware issue
  int cv_l[2] = {-1, -1}, cv_t[2] = {}, cv_m[2] = {}, cv_pend[2] = {}, cv_nt[2] = {}, cv_nm[2] = {}, cv_debt = 0, cv_iv[2] = {}; ll n_cvw[2] = {};
  // ---------------- L0 schedule, image, result map
  struct SE { int nw, shift, nb, addr[16]; };
  vector<SE> sch; vector<int> sbaseA, sbaseB, rs_base, rs_stride, rs_nb, depA, depB;
  vector<Word> l0img;
  int wrow_tg = -1, wrow_idx = 0, wrow_p = 0, wrow_cyc = 0, wrow_wait = 0, wrow_base = 0, wrow_nb = 0, wrow_got[64] = {}; uint8_t wrow_bytes[16 * 64] = {};
  int bgv[64] = {}, bg_n[64] = {}, bg_cyc[64] = {}, bg_wait[64] = {}; int wtx_id = 0;
  ll n_wk_rows = 0, n_wk_words = 0, n_wk_pay = 0, n_wk_wait = 0, n_wk_busy = 0, n_wk_blk = 0, n_wk_hold = 0, n_wk_exp = 0, n_bg_pay = 0, n_wdep[2] = {}, n_bank_ww[64] = {}; int wk_wait_max = 0;
  int bq[2][64][16]; int bq_w[2] = {}, bq_r[2] = {}; int sout[2][3] = {};
  ll wcredit = 0; int wr_n = 0, wr_left = 0; uint32_t wrnd = 0xC0FFEE11u;
  ll n_bank_rd[64] = {}, n_bank_wr[64] = {}, n_bank_conf[64] = {}, n_rd_stall[2] = {}, n_rd_slots[2] = {}, n_desc[2] = {}, n_wr_words = 0, n_wr_wait = 0, n_wl0[2] = {};
  int rd_slots_max[2] = {}; uint32_t rnd = 0x12345678u;
  int bw_age[64][4] = {}; ll n_ww_hist[4][9] = {}, n_ww_sum[4] = {}; int ww_max[4] = {};
  // ---------------- link
  int lk_sent = 0, lk_prod = 0, lk_uq = 0, lk_cred = 0, lk_uq_max = 0, lk_ret[64] = {}, lk_lvl_max = 0;
  ll n_lk_off = 0, n_lk_acc = 0, n_lk_full = 0, n_lk_empty = 0, n_lk_bp = 0, n_lk_cstarve = 0, n_lk_pstall = 0, n_lk_lvl = 0, n_lk_starve = 0, n_lk_hist[6] = {};
  // ---------------- sequencer state
  enum { D_NEXT = 0, D_LOAD = 2, D_ISSUE = 6, D_DONE = 7 };
  enum { A_NONE = 0, A_NOJOB, A_WAITSEG, A_ARR, A_WAITCTX, A_LOAD, A_PORT, A_GAP, A_ISSUE, A_SRC, A_RDY, A_LAND, A_L0, A_DEP, A_DMA, A_CVW };
  enum { S_OFF = 0, S_LOAD = 2, S_DONE = 3 };
  int dstate[2], dj[2] = {}, dpos[2], darr[2], dac[2] = {}, dbc[2] = {}, dact[2], dbbuf[2] = {};
  bool dlda[2] = {}, dldb[2] = {}, dissued[2] = {}, pla[2] = {}, plb[2] = {}, astart[2] = {};
  int sst[2][3], scur[2][3], send[2][3], sseg[2][3], splc[2][3], rqf[2][3], wport[2][3], wgap[2][3], wsrc[2][3], wrdy[2][3];
  int bland[2], plc[2][2], plk[2][2], outst[2][2], po[2], gapc[2];
  int seg_cur = 0, clA[2][2], clB[2][2], cA[2][2], cAfull[2], cB[2][2], ldB[2][2]; bool grA[2][2], grB[2][2];
  bool ldrr = false; int ldown = -1, ldlast = 1;
  bool cyc_L[2] = {}; int cyc_accb[2][3] = {}, cyc_txn[2][3] = {}, cyc_phys = 0;
  bool q_v[2] = {}; int q_part[2] = {}, q_kind[2] = {}, q_bytes[2] = {}, q_tile[2] = {}, q_ctx[2] = {}, q_rows[2] = {};
  // ---------------- checker / profiler state
  int cyc = 0, errors = 0;
  vector<int> af[2]; int af_r[2] = {};
  vector<int> rows_out, rows_wb; vector<char> complete; int ncomplete = 0, ndone = 0;
  int sq_tag[2][256], sq_row[2][256], sq_w[2] = {}, sq_r[2] = {};
  vector<int> dq[2]; int dq_r[2] = {};
  vector<int> sh_tag, rowtag, rowmacs; vector<char> rows_live; vector<int> rowptr[2];
  vector<ll> t_macs; vector<int> t_col0;
  int cls[2] = {}, cls_prev[2] = {-1, -1}; ll n_cls[2][14] = {}, n_flag[16] = {};
  ll n_L = 0, n_C = 0, n_D = 0, n_W = 0, n_LC = 0, n_CD = 0, n_LCD = 0, n_LD = 0, n_Cp[2] = {}, n_Dp[2] = {}, n_CDp[2] = {}, n_Lp[2] = {}, n_LCp[2] = {}, n_LCDp[2] = {}, n_CDx[2] = {}, n_LCDx[2] = {};
  ll macs_tot[2] = {}; int mac_max = 0; ll fifo_sum = 0; int fifo_max = 0; ll acc_sum[2] = {}; int acc_max[2] = {}; ll op_sum = 0; int op_max = 0;
  ll by_ld = 0, by_reuse = 0, by_acc = 0, by_res = 0; int by_ld_peak = 0, by_res_peak = 0;
  int last_cyc = 0, nresets = 0;
  FILE *fev = nullptr, *fcy = nullptr, *ftx = nullptr, *fcx = nullptr, *fwx = nullptr, *fdx = nullptr, *fgx = nullptr; int txn_id = 0;
  int rq_kind[2] = {}, rq_bytes[2] = {}, cls2[2] = {}; ll n_cls2[2][19] = {};
  ll n_beats[2] = {}, n_pphys[2] = {}, n_ppay[2] = {}, n_phold[2] = {}, n_awr = 0, n_brow = 0, n_stage[2] = {}, n_wsrc[2] = {}, n_wrdy[2] = {}, n_wland[2] = {};
  ll n_reqc[2][3] = {}, n_reqb[2][3] = {}, n_accb[2][3] = {}, n_txn[2][3] = {}, n_wport[2] = {}, n_wgap[2] = {}, n_frz_conf[2] = {}, n_frz[2] = {}, n_starve[2] = {};
  ll n_ffull = 0, n_fempty = 0, n_ov = 0, n_ovr = 0, n_wbv = 0, n_sinkr = 0, n_ctxfull = 0, n_ctxempty = 0;
  int mt_id[16], mt_ct[16], mt_pt[16], mt_n = 0, rdy_rows[2] = {};
  bool running = false, fin_req = false; bool fired[2] = {}; int ftag[2] = {}, macs_now[2] = {}; bool wave[2] = {}; int accocc[2] = {};
  int l0_mis = 0; bool quiet = false;
  // ---------------- PE-1.2: measurements of the ingress buffer (C++ harness only; printed as INGS lines, not counters of the reference bench)
  std::vector<int> ing_acc; size_t ing_head = 0; ll ing_lat_sum = 0, ing_lat_n = 0, ing_hol = 0, ing_hol_taken_all = 0, ing_pad_sum = 0, ing_cyc = 0, ing_presented = 0, ing_bp_hold = 0; int ing_lat_max = 0, o_lkcred = -1;

  // ---------------- PE-1.3: bidirectional DMA (docs/25, docs/26). C++ harness only: read-out descriptors of the workload's `egress` list, the behavioural L1 model on
  // both links (option l1on), statistics of the read arbitration and of the read-out path; printed as BD lines, not counters of the reference bench
  struct EO { int id, base, words, last, glg, g0, l1, pre_tile, pre_dma, at, hold_tile, pre_vop; int elig = -1, acc = -1, gr0 = -1, sr = -1, tk0 = -1, tk1 = -1, cm = -1, done = -1, taken = 0, committed = 0; vector<int> asys; int rg = -1, seal = 0; };      // asys: capacity experiments: the drains that free its destination
  vector<EO> eob; int neo = 0, epush = 0, esr = 0, etk = 0, ecm = 0, edone = 0; vector<vector<int>> hold_eg;      // hold_eg[tile]: the read-out descriptors that must be released before the tile starts
  int o_l1on = 0, o_egrel = 0, o_l1src = 0, o_rpm = 0, o_rpgc = 1, o_rpgi = 3, o_rpd = 2;
  std::unordered_map<int, int> eg_src; std::map<int, int> l1exp; std::deque<int> eg_tkc; FILE *fbc = nullptr, *fbx = nullptr;
  ll bd_words = 0, bd_grants = 0, bd_arbw = 0, bd_selfc = 0, bd_cwait = 0, bd_bp = 0, bd_unav = 0, bd_fifo = 0, bd_nohdr = 0, bd_occ_sum = 0, bd_resv_sum = 0, bd_eg_sum = 0, bd_drop = 0, bd_kerr = 0, bd_active = 0, bd_hol = 0;
  ll bd_clat_sum = 0, bd_clat_n = 0, bd_klat_sum = 0, bd_dlat_sum = 0, bd_ewait_sum = 0, bd_isun = 0, bd_iscr = 0, bd_L = 0, bd_C = 0, bd_S = 0, bd_LC = 0, bd_LS = 0, bd_CS = 0, bd_LCS = 0, bd_weg[2] = {}, bd_src_written = 0, bd_refused = 0, bd_l1mis = 0;
  int bd_occ_max = 0, bd_resv_max = 0, bd_tot_max = 0, bd_eg_max = 0, bd_clat_max = 0, bd_klat_max = 0, bd_dlat_max = 0, bd_last = 0, bd_wfifo_max = 0, bd_wout_max = 0;
  ll rd_req[4] = {}, rd_wait[4] = {}, rd_gnt[4] = {}, rd_hist[4][7] = {}; int rd_age[64][4] = {}, rd_max[4] = {};
  bool eg_released(int e) const { return o_egrel ? (eob[e].sr >= 0) : (eob[e].done >= 0); }
  void bd_observe(); void bd_drive(); void bd_finish();
  // ---- PE-1.4 closure, capacity experiments: the system-side agent on L1 port 1 (docs/44). An operation is a refill (a write of operand words that a DMA-IN
  // transfer reads afterwards) or a drain (a read of the words a read-out descriptor wrote). Regions are reused: an operation waits for what frees its region.
  struct SO { int id = 0, kind = 0; long long addr = 0, virt = -1; int words = 0, off = 0, eg = -1, dma = -1; vector<int> adma, aops; int aeg = -1; int at = 0, acc = -1, done = -1, sent = 0, got = 0; vector<Word> data; int rg = -1; };
  vector<SO> sob; vector<int> sw_list, sr_list; int sw_acc = 0, sw_str = 0, sw_ack = 0, sr_acc = 0, sr_str = 0; bool sys_on = false; int o_xsw = 4, o_xson = 0, o_xsper = 0, o_xswmax = 2, o_xsrmax = 2;
  ll xs_wwords = 0, xs_rwords = 0, xs_live_max = 0, xs_live_sum = 0, xs_mis = 0, xs_dm_wait = 0, xs_eg_wait = 0, xs_full_wait = 0, xs_live_cyc = 0; int xs_last = -1;
  bool xs_avail(int c) const { return o_xsper == 0 || (c % o_xsper) < o_xson; }
  bool sys_ready(const SO& o) const {
    for (int d : o.adma) if (dcur <= d) return false;
    for (int x : o.aops) if (sob[x].done < 0) return false;
    if (o.aeg >= 0 && eob[o.aeg].done < 0) return false;
    return cyc >= o.at;
  }
  bool sat_stop() const { for (auto& o : sob) if (o.done < 0) return false; return true; }      // the plan's data operations are all answered: the scratch traffic stops
  bool sys_all_done() const { if (!sys_on) return true; if (agent_on && !sa_tags.empty()) return false; for (auto& o : sob) if (o.done < 0) return false; for (auto& r : rgs) if (own_on && r.st != 3) return false; return true; }
  // ---- PE-1.5d: region ownership (docs/60). The system side (port 1) is the manager: it acquires an arena generation before its first write, seals its own refills,
  // and releases a generation when its last reader is done. A result arena is sealed by the PE's last read-out of the generation (the seal flag). Software keeps the
  // tokens: the generation an ACQUIRE reports. An ACQUIRE refused INUSE or OVERLAP (the entry is still retiring) is tried again; every other refusal is an error.
  struct RG { int entry = 0, lo = 0, hi = 0, writer = 0, rdm = 0, after = -1; vector<int> wops, rdma, rops, egs; int st = 0, gen = 0, want = -1, acq = -1, sealed = -1, rel_want = -1, rel = -1; bool busy = false; };      // st: 0 not acquired, 1 WRITING, 2 SEALED, 3 released
  vector<RG> rgs; bool own_on = false; int oc_n = 0; std::deque<std::pair<int, int>> rc_fl;      // rc_fl: the control operations accepted and not answered (operation, region), in order
  ll own_ops = 0, own_acq_retry = 0, own_seal_retry = 0, own_ctl_wait = 0, own_w_refill = 0, own_w_drain = 0, own_w_dma = 0, own_w_readout = 0, own_acq_lat = 0, own_rel_lat = 0, own_used_max = 0, own_seal_pe = 0, own_await = 0, own_retire_cyc = 0;
  int tok(int g) const { return (g < 0) ? 0 : (rgs[g].entry | (rgs[g].gen << OWRW)); }
  bool own_st(int g, int st) const { return !own_on || g < 0 || rgs[g].st == st; }
  bool rg_readers_done(const RG& r) const {
    for (int d : r.rdma) if (dcur <= d) return false;
    for (int x : r.rops) if (sob[x].done < 0) return false;
    return true;
  }
  bool rg_written(const RG& r) const { for (int x : r.wops) if (sob[x].done < 0) return false; return true; }
  void own_step();
  // ---- PE-1.5 stage e: the system side through the RTL agent (rtl/sys/sys_agent.v). The harness is the SOFTWARE (it gives the plan's operations when their dependencies
  // hold, with the retry of an ACQUIRE) and the EXTERNAL SERVICE MODEL (simulation only: request latency o_xlat, the availability pattern and width of the external
  // interface, one link for both directions if o_xshared). Neither is hardware.
  int o_s_wlo = 0, o_s_whi = 0;
  // PE-1.5 stage f (docs/77 sections 2, 3; SOFTWARE MODELS, simulation only). o_sasat: a scratch region of port 1 (words [o_sat_lo, o_sat_hi), entry o_sat_ent) on which the
  // software keeps refills and drains outstanding without gaps (XF6). o_saeager: a drain is given before its region is SEALED, as soon as its read-out is accepted, and is
  // given again o_sabackoff cycles after a DENIED (XF7). o_sarslow: the software takes a response only every o_sarslow-th cycle.
  int o_sasat = 0, o_sat_lo = 0, o_sat_hi = 0, o_sat_ent = 0, o_sat_words = 16, o_sat_out = 3, o_saeager = 0, o_sabackoff = 0, o_sarslow = 1, sat_st = 0, sat_gen = 0, sat_fl[2] = {0, 0}, sat_dir = 0;
  ll sat_ops[2] = {0, 0}, sat_wrd[2] = {0, 0}, sa_retries = 0, sa_ok_data = 0, sa_denied_then_ok = 0; std::deque<std::pair<int, int>> sa_rt; std::vector<char> sa_was_denied; unsigned sat_rng = 12345;
  bool agent_on = false; int o_xlat = 0, o_xshared = 0, sa_next_tag = 1, sa_cfg = 0, sw_sub = 0, sr_sub = 0; bool sa_pref = false;
  struct XE { int tag, sob, words, moved, t_ready; };
  std::deque<XE> sa_xin, sa_xout; std::map<int, std::pair<int, int>> sa_tags; std::map<int, int> sa_t0;      // tag -> (0 refill, 1 drain, 2 control, 3 configure; index); tag -> cycle given
  ll sa_ops[3] = {0, 0, 0}, sa_lat[3] = {0, 0, 0}, sa_latmax[3] = {0, 0, 0}, sa_xreq = 0, sa_wcred = 0, sa_wresp = 0, sa_qwait = 0, sa_xwait_lat = 0, sa_xwait_bw = 0, sa_denied = 0;
  void sa_step();
  void own_answer(int op_, RG& r, bool e, int code, int gen);
  void sys_step();

  const char* CLS[14] = {"COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_ACC_CONTEXT", "WAIT_OUTPUT_BUFFER", "DOWNSTREAM_BACKPRESSURE",
                         "PARTITION_CONFLICT", "MODE_SWITCH", "MEMORY_PORT", "DEPENDENCY", "INJECTED_STALL", "OTHER"};
  const char* CLS2[19] = {"COMPUTE", "IDLE", "DRAIN_TAIL", "UNUSED", "WAIT_OPERAND", "WAIT_MEMORY_PORT", "WAIT_ACC_CONTEXT", "WAIT_ACC_ROW", "WAIT_RESULT_FIFO",
                          "DOWNSTREAM_BACKPRESSURE", "CONVERTER_CONFLICT", "MODE_TRANSITION", "DEPENDENCY", "INJECTED_STALL", "OTHER", "WAIT_OPERAND_SOURCE", "WAIT_FEEDER_WRITE", "WAIT_L0_RESPONSE", "WAIT_DMA"};
  const char* FLG[13] = {"load_port_busy", "out_fifo_full", "sink_not_ready", "ext_stall_p0", "ext_stall_p1", "converter_contention", "frozen_p0", "frozen_p1",
                         "staged_p0", "staged_p1", "no_operand_ctx_p0", "no_operand_ctx_p1", "load_throttled"};

  void err(const char* fmt, ...) {
    errors++;
    if (errors < 20) { va_list ap; va_start(ap, fmt); std::printf("ERROR: "); std::vprintf(fmt, ap); std::printf("\n"); va_end(ap); }
  }
  [[noreturn]] void fatal(const char* m) { std::printf("ERROR: %s\nRESULT: FAIL\n", m); std::exit(2); }
  // The mode column and the buffer suffix are padded exactly as the SV bench prints them (a Verilog conditional of string literals has the
  // width of the longer one), so that the files of the two flows compare byte for byte; readers strip the blanks.
  void ev(const char* name, int tile, int part, const char* buffer, int res, const char* reason, ll arg) {
    std::fprintf(fev, "%d,%s,%d,%d,%s,%s,%d,%s,%lld\n", cyc, name, tile, part, (tile >= 0) ? (j_full[tile] ? " FULL" : "SPLIT") : "     ", buffer, res, reason, arg);
  }
  void evd(const char* name, int tile, int part, const char* buffer, int res) {
    std::fprintf(fev, "%d,%s,%d,%d,%s,%s,%d,,0\n", cyc + 1, name, tile, part, j_full[tile] ? " FULL" : "SPLIT", buffer, res);
  }

  // ---------------------------------------------------------------- DUT access
  void apply() {
    const In& i = cur;
    t->rst_n = i.rst_n;
    for (int q = 0; q < NP; q++) {
      S(t->d_valid, q, 1, (i.d_valid >> q) & 1); S(t->d_nw, q * L0NWW, L0NWW, i.d_nw[q]); S(t->d_shift, q * L0SHW, L0SHW, i.d_shift[q]);
      S(t->d_nbytes, q * L0NBW, L0NBW, i.d_nbytes[q]); S(t->d_meta, q * MW, MW, i.d_meta[q]);
      for (int w = 0; w < L0NL; w++) S(t->d_addr, (q * L0NL + w) * L0AWD, L0AWD, i.d_addr[q][w]);
    }
    t->mode_req = i.mode_req; t->start = i.start; t->shared_b1 = i.shared_b1; t->m0 = i.m[0]; t->m1 = i.m[1]; t->k0 = i.k[0]; t->k1 = i.k[1]; t->n0 = i.n[0]; t->n1 = i.n[1];
    t->a_ctx = i.a_ctx; t->b_ctx = i.b_ctx; t->tag0 = i.tag[0]; t->tag1 = i.tag[1]; t->stall = i.stall;
    t->wd_valid = i.wd_valid;
    for (int p = 0; p < 2; p++) { S(t->wd_base, p * L0AWD, L0AWD, i.wd_base[p]); S(t->wd_stride, p * RSW, RSW, i.wd_stride[p]); S(t->wd_nbytes, p * RNBW, RNBW, i.wd_nbytes[p]); }
    t->dt_valid = i.dt_valid; t->dt_base = i.dt_base; t->dt_words = i.dt_words; t->dt_glg = i.dt_glg; t->dt_g0 = i.dt_g0;
    t->it_tok = i.it_tok; t->ot_tok = i.ot_tok; t->ot_seal = i.ot_seal;
    t->it_valid = i.it_valid; t->it_base = i.dt_base; t->it_words = i.dt_words; t->it_last = 0; t->it_glg = i.dt_glg; t->it_g0 = i.dt_g0; t->it_l1 = i.it_l1; t->it_id = i.it_id;
    t->l1_rst_n = i.rst_n;      // the workload harness resets the PE and the L1 together; the two resets apart are exercised by the protocol benches
    t->ds_count = i.ds_count;
    if (DMA != 0 && i.ds_base != last_ds_base) { for (int x = 0; x < L0NWL; x++) setw(t->ds_data, x * WBITS, L0WB, (i.ds_base + x < dwtot) ? ddw[i.ds_base + x] : Word()); last_ds_base = i.ds_base; }
    t->ig_count = i.ig_count;
    if (INGQ != 0 && i.ig_base != last_ig_base) { for (int x = 0; x < INGNI; x++) setw(t->ig_data, x * WBITS, L0WB, (i.ig_base + x < dwtot) ? ddw[i.ig_base + x] : Word()); last_ig_base = i.ig_base; }
    t->gt_valid = i.gt_valid; t->gt_crit = i.gt_crit; t->gt_op = i.gt_op; t->gt_words = i.gt_words;
    for (int s = 0; s < 3; s++) { S(t->gt_base, s * L0AWD, L0AWD, i.gt_base[s]); S(t->gt_glg, s * 4, 4, i.gt_glg[s]); S(t->gt_g0, s * 8, 8, i.gt_g0[s]); }
    t->ot_valid = i.ot_valid; t->ot_base = i.ot_base; t->ot_words = i.ot_words; t->ot_last = i.ot_last; t->ot_glg = i.ot_glg; t->ot_g0 = i.ot_g0; t->ot_l1 = i.ot_l1; t->ot_id = i.ot_id;
    t->l1_rq_valid = i.rq_valid; t->l1_rq_addr = i.rq_addr; t->l1_rq_words = i.rq_words; t->l1_rq_last = 0;
    if (sys_on) {      // the system-side agent on port 1 (index 0 of the xs_* vectors); the take of the read stream is set in sys_step() from the count of its own cycle
      S(t->xs_wq_valid, 0, 1, i.xw_valid); S(t->xs_wq_addr, 0, 32, (uint64_t)i.xw_addr); S(t->xs_wq_words, 0, 16, i.xw_words); S(t->xs_wq_last, 0, XLBW, 0); S(t->xs_wq_id, 0, 8, i.xw_id); S(t->xs_wq_epoch, 0, 2, i.xw_epoch);
      S(t->xs_rq_valid, 0, 1, i.xr_valid); S(t->xs_rq_addr, 0, 32, (uint64_t)i.xr_addr); S(t->xs_rq_words, 0, 16, i.xr_words); S(t->xs_rq_last, 0, XLBW, 0);
      S(t->xs_eg_count, 0, XOW, i.xe_count); S(t->xs_ig_take, 0, IGW, 0);
      if (agent_on) {
        t->sa_o_valid = i.sa_valid; t->sa_o_kind = i.sa_kind; t->sa_o_addr = (uint32_t)i.sa_addr; t->sa_o_words = i.sa_words; t->sa_o_tok = i.sa_tok; t->sa_o_tag = i.sa_tag; t->sa_o_lo = i.sa_lo; t->sa_o_hi = i.sa_hi; t->sa_o_wr = i.sa_wr; t->sa_o_rdm = i.sa_rdm;
        t->sa_r_ready = (o_sarslow <= 1) || (cyc % o_sarslow == 0); t->sa_x_ready = 1; S(t->sa_xi_count, 0, XOW, i.sa_xi_count); S(t->sa_xo_take, 0, IGW, 0);
        for (int x = 0; x < DONO; x++) setw(t->sa_xi_data, x * WBITS, L0WB, (x < i.sa_xi_count && i.sa_xi_base >= 0 && i.sa_xi_base + x < dwtot) ? ddw[i.sa_xi_base + x] : Word());
      }
      S(t->xs_wq_tok, 0, OWTK, i.xw_tok); S(t->xs_rq_tok, 0, OWTK, i.xr_tok); S(t->xs_rc_valid, 0, 1, i.rc_valid); S(t->xs_rc_op, 0, 2, i.rc_op); S(t->xs_rc_ent, 0, OWRW, i.rc_ent); S(t->xs_rc_lo, 0, OWAW, i.rc_lo); S(t->xs_rc_hi, 0, OWAW, i.rc_hi);
      S(t->xs_rc_wr, 0, OWPW, i.rc_wr); S(t->xs_rc_rdm, 0, L1NP, i.rc_rdm); S(t->xs_rc_gen, 0, L1OWNGW, i.rc_gen);
      for (int x = 0; x < DONO; x++) setw(t->xs_eg_data, x * WBITS, L0WB, (x < i.xe_count && i.xe_base >= 0 && i.xe_base + x < dwtot) ? ddw[i.xe_base + x] : Word());
    }
    for (int l = 0; l < L0NWL; l++) {
      S(t->bg_valid, l, 1, (i.bg_valid >> l) & 1); S(t->bg_addr, l * L0AWD, L0AWD, i.bg_addr[l]); S(t->bg_mask, l * L0MKW, L0MKW, i.bg_mask[l]);
      if ((i.bg_valid >> l) & 1) setw(t->bg_data, l * WBITS, L0WB, i.bg_data[l]);
    }
  }
  void eval() {
    t->eval();
#if VM_TRACE_FST
    if (tfp) tfp->dump(simtime);
#endif
    simtime++;
  }
  void edge() {      // one rising edge with the inputs of the cycle that ends, then the inputs of the next cycle
    t->clk = 1; eval();
    cur = nx; apply();
    t->clk = 0; eval();
  }

  // ---------------------------------------------------------------- helpers of the bench
  uint32_t tb_bf16(uint32_t x) {
    if (((x >> 23) & 0xFF) == 0xFF && (x & 0x7FFFFF) != 0) return 0x00007FC0u;
    uint32_t r = (x >> 16) + (((x >> 15) & 1) && ((x & 0x7FFF) != 0 || ((x >> 16) & 1)) ? 1 : 0);
    return r & 0xFFFF;
  }
  int gphys(int u, int g, int o) { return (u >> g) * L0NB + o + (u & ((1 << g) - 1)); }
  int rphys(int u) { return (u >> o_resglg) * L0NB + o_resg0 + (u & ((1 << o_resglg) - 1)); }
  uint32_t resv(int tg, int rw, int j) { uint32_t e = expv[tg][rw * j_n[tg] + j]; return o_resbf ? tb_bf16(e) : e; }
  int wmaxage() { int m = 0; for (int b = 0; b < L0NB; b++) for (int c = 0; c < L0NWC; c++) if (bw_age[b][c] > m) m = bw_age[b][c]; return m; }
  Word g_fill(int a, bool fn) {
    Word w; uint16_t av = (uint16_t)a & (uint16_t)((1 << L0AWD) - 1);
    for (int b = 0; b < L0WB; b++) w.b[b] = (uint8_t)(((av & 0xFF) ^ (av >> 8)) + (uint8_t)b * 29 + (fn ? 0xFF : 0));
    return w;
  }
  uint32_t g_fold(const Word& w) { uint32_t f = 0; for (int m = 0; m < L0WB / 4; m++) f ^= (uint32_t)w.b[4 * m] | ((uint32_t)w.b[4 * m + 1] << 8) | ((uint32_t)w.b[4 * m + 2] << 16) | ((uint32_t)w.b[4 * m + 3] << 24); return f; }
  Word g_exp(int o, int i) {
    bool r0 = gop[o].op & 1, r1 = gop[o].op & 2, fn = gop[o].op & 8; Word w;
    if (r0 && r1) { for (int b = 0; b < L0WB; b++) w.b[b] = g_rv[0][i].b[b] ^ g_rv[1][i].b[b]; return w; }
    if (r0 || r1) { const Word& s = g_rv[r1 ? 1 : 0][i]; for (int b = 0; b < L0WB; b++) w.b[b] = fn ? (uint8_t)~s.b[b] : s.b[b]; return w; }
    return g_fill(gop[o].d + i, fn);
  }
  void gv_begin(int o) {
    gs_idx[0].clear(); gs_idx[1].clear(); gd_idx.clear();
    for (int s = 0; s < 2; s++) { if ((int)g_rv[s].size() < gop[o].words) { g_rv[s].resize(gop[o].words); g_rgot[s].resize(gop[o].words); } }
    if ((int)g_wgot.size() < gop[o].words) g_wgot.resize(gop[o].words);
    for (int i = 0; i < gop[o].words; i++) {
      if (gop[o].op & 1) gs_idx[0][gphys(gop[o].s0 + i, gop[o].glg[0], gop[o].g0[0])] = i;
      if (gop[o].op & 2) gs_idx[1][gphys(gop[o].s1 + i, gop[o].glg[1], gop[o].g0[1])] = i;
      if (gop[o].op & 4) gd_idx[gphys(gop[o].d + i, gop[o].glg[2], gop[o].g0[2])] = i;
      g_rgot[0][i] = 0; g_rgot[1][i] = 0; g_wgot[i] = 0;
    }
    g_open = true; gop[o].first = -1; gop[o].rw = 0; gop[o].ww = 0;
  }
  bool opnd_ok(int p, int j) {
    int a = j_a[j], b = j_b[j], bb = (p == 1 && !j_sh[j]) ? 1 : 0;
    bool ia = j_full[j] ? (cAfull[0] == a || cAfull[1] == a) : (cA[p][0] == a || cA[p][1] == a);
    bool ib = (cB[bb][0] == b || cB[bb][1] == b || ldB[bb][0] == b || ldB[bb][1] == b);
    return (resA[a] || ia) && (resB[b] || ib);
  }
  void tile_complete(int tg, int p) {
    if (complete[tg]) err("tile %d completed twice", tg);
    complete[tg] = 1; ncomplete++; last_cyc = cyc;
    if (t_macs[tg] != (ll)j_m[tg] * j_k[tg] * j_n[tg]) err("tile %d: %lld useful products, expected %d", tg, t_macs[tg], j_m[tg] * j_k[tg] * j_n[tg]);
    ev("complete", tg, p, "", 0, "", t_macs[tg]);
  }
  bool useA(int h, int c) { if (c >= NCX) return true; return ((t->a_use >> (2 * h + c)) & 1) || grA[h][c]; }
  bool useB(int b, int c) { if (c >= NCX) return true; return ((t->b_use >> (2 * b + c)) & 1) || grB[b][c]; }
  bool dn_rdy() { return !t->l0_valid || t->wk_ready; }
  int blocker(int p) {
    if ((t->p_want >> p) & 1) {
      bool ov = (t->out_valid >> p) & 1, orr = (t->out_ready >> p) & 1;
      if (ov && orr) return 5;
      if (ov) return dn_rdy() ? 6 : 7;
      return 8;
    }
    return 5;
  }
  int refine(int c, int p) {
    switch (c) {
      case 4: return (dact[p] == A_GAP) ? 5 : (dact[p] == A_SRC) ? 15 : (dact[p] == A_RDY || dact[p] == A_LAND) ? 16 : (dact[p] == A_L0) ? 17 : (dact[p] == A_DMA) ? 18 : 4;
      case 5: return ((t->p_conf >> p) & 1) ? 7 : 6;
      case 6: return 8; case 7: return 9; case 8: return 10; case 9: return 11;
      case 10: return 5; case 11: return 12; case 12: return 13; case 13: return 14;
      default: return c;
    }
  }

  void seq_init() {
    for (int p = 0; p < 2; p++) {
      dstate[p] = D_NEXT; dact[p] = A_NONE; darr[p] = -1; dissued[p] = false; dpos[p] = 0;
      while (dpos[p] < pc[p] && complete[pl[p][dpos[p]]]) dpos[p]++;
      af_r[p] = (int)af[p].size(); sq_r[p] = sq_w[p]; dq_r[p] = (int)dq[p].size();
      for (int c = 0; c < 2; c++) { clA[p][c] = 0; clB[p][c] = 0; cA[p][c] = -1; cB[p][c] = -1; ldB[p][c] = -1; grA[p][c] = false; grB[p][c] = false; plc[p][c] = 0; plk[p][c] = -1; outst[p][c] = 0; }
      cAfull[p] = -1; cls_prev[p] = -1; pla[p] = false; plb[p] = false; astart[p] = false; bland[p] = 0;
      for (int s = 0; s < 3; s++) { sst[p][s] = S_OFF; scur[p][s] = 0; send[p][s] = 0; sseg[p][s] = 0; splc[p][s] = 0; rqf[p][s] = -1; wport[p][s] = 0; wgap[p][s] = 0; wsrc[p][s] = 0; wrdy[p][s] = 0; }
      po[p] = -1; gapc[p] = 0; q_v[p] = false; cyc_L[p] = false;
      for (int k = 0; k < 3; k++) { cyc_accb[p][k] = 0; cyc_txn[p][k] = 0; sout[p][k] = 0; }
      bq_w[p] = 0; bq_r[p] = 0;
    }
    seg_cur = 1 << 30;
    for (int p = 0; p < 2; p++) if (dpos[p] < pc[p] && j_seg[pl[p][dpos[p]]] < seg_cur) seg_cur = j_seg[pl[p][dpos[p]]];
    for (int i = 0; i < R; i++) {
      rows_live[i] = 0; rowmacs[i] = 0; rowtag[i] = -1; rowptr[0][i] = (int)af[0].size(); rowptr[1][i] = (int)af[1].size();
      for (int j = 0; j < C; j++) sh_tag[i * C + j] = -1;
    }
    for (int x = 0; x < nj; x++) if (!complete[x]) { rows_out[x] = 0; rows_wb[x] = 0; t_macs[x] = 0; t_col0[x] = 0; }
    ldown = -1; ldlast = 1; cyc_phys = 0;
    for (int p = 0; p < 2; p++) { rq_kind[p] = 0; rq_bytes[p] = 0; }
  }

  // ---------------------------------------------------------------- operand delivery (the sequencer's side of the feeder)
  int port_of(int p, int s, int j) {
    if (TOPO == 1) return (s == 2) ? 1 : 0;
    if (TOPO == 2) return (s == 2) ? dbbuf[p] : (s == 1) ? 1 : (j_full[j] ? 0 : p);
    return 0;
  }
  int brows(int j) { int r = BWE / ((DENSE != 0) ? j_n[j] : C); if (r > PF) r = PF; if (r > BWR) r -= r % BWR; return r; }
  static int rank(int a) { switch (a) { case A_LOAD: return 6; case A_PORT: return 5; case A_GAP: return 4; case A_SRC: return 3; case A_RDY: return 2; default: return 0; } }
  int oldest(int p) { int o = 1 << 30; for (int s = 0; s < 3; s++) if (dstate[p] == D_LOAD && sst[p][s] == S_LOAD && rqf[p][s] >= 0 && rqf[p][s] < o) o = rqf[p][s]; return o; }

  void serve(int p, int s, int& st) {
    if (sst[p][s] != S_LOAD) return;
    int j = dj[p], q = port_of(p, s, j), bb = dbbuf[p], nb, rows, cnt; bool isb = (s == 2);
    if (isb) { rows = (brows(j) < j_k[j] - scur[p][s]) ? brows(j) : (j_k[j] - scur[p][s]); cnt = j_n[j]; nb = 2 * cnt * rows; }
    else { rows = 1; cnt = j_k[j] - sseg[p][s] * AWE; if (cnt > AWE) cnt = AWE; nb = 2 * cnt; }
    {                                              // the beat is requested from L0: a descriptor to the port's reader, the data arrives later
      if (po[q] == p) return;
      if (rq_kind[p] == 0) { rq_kind[p] = isb ? 2 : 1; rq_bytes[p] = nb; }
      if (rqf[p][s] < 0) rqf[p][s] = cyc + 1;
      if (po[q] >= 0) { wport[p][s]++; if (rank(A_PORT) > rank(st)) st = A_PORT; return; }
      if (gapc[q] != 0) { wgap[p][s]++; if (rank(A_GAP) > rank(st)) st = A_GAP; return; }
      if (!((t->d_rdy_nxt >> q) & 1)) { wsrc[p][s]++; if (rank(A_SRC) > rank(st)) st = A_SRC; return; }
      po[q] = p; gapc[q] = o_ldgap + 1;
      if (DMA != 0 && !(isb ? resB[j_b[j]] : resA[j_a[j]])) err("cycle %d: tile %d reads operand block %s%d, which is not in L0", cyc, j, isb ? "B" : "A", isb ? j_b[j] : j_a[j]);
      int base = isb ? sbaseB[j_b[j]] : sbaseA[j_a[j]];
      int e = isb ? (base + scur[p][s] / brows(j)) : (base + scur[p][s] * ((j_k[j] + AWE - 1) / AWE) + sseg[p][s]);
      if (base < 0 || e >= (int)sch.size() || sch[e].nb != (isb ? 2 * C * rows : nb)) { err("cycle %d: the schedule has no matching beat for tile %d operand %s (entry %d)", cyc, j, isb ? "B" : "A", e); if (base < 0 || e >= (int)sch.size()) e = 0; }
      nx.d_valid |= (1 << q); nx.d_nw[q] = sch[e].nw; nx.d_shift[q] = sch[e].shift; nx.d_nbytes[q] = sch[e].nb;
      for (int w = 0; w < L0NL; w++) nx.d_addr[q][w] = sch[e].addr[w];
      // {stream[2], partition, rows[PWW], cnt[KW+1], seg[SWW], idx[KW], first, ctx, buf, kind}
      uint64_t meta = 0; int sh = 0;
      auto put = [&](uint64_t v, int w) { meta |= (v & ((1ull << w) - 1)) << sh; sh += w; };
      put(isb, 1); put(isb && bb != 0, 1); put((isb ? dbc[p] : dac[p]) & 1, 1); put(isb ? (scur[p][s] == 0) : (sseg[p][s] == 0), 1);
      put(isb ? scur[p][s] : (((!j_full[j] && p == 1) ? H : 0) + scur[p][s]), KW); put(isb ? 0 : sseg[p][s], SWW); put(cnt, KW + 1); put(rows, PWW); put(p, 1); put(s, 2);
      nx.d_meta[q] = meta;
      int x = bq_w[q] % 64;
      int rec[16] = {p, s, j, (int)isb, isb ? j_b[j] : j_a[j], isb ? dbc[p] : dac[p], scur[p][s], nb, rows, isb ? 0 : sseg[p][s], rqf[p][s], wport[p][s], wgap[p][s], wsrc[p][s], cyc + 1, sch[e].nw};
      std::memcpy(bq[q][x], rec, sizeof rec);
      bq_w[q]++; sout[p][s]++; n_desc[q]++;
    }
    if (rank(A_LOAD) > rank(st)) st = A_LOAD;
    ldown = p;
    by_ld += nb; if (nb > by_ld_peak) by_ld_peak = nb;
    if (!isb) {
      if (!astart[p]) { evd("load_start", j, p, "A", dac[p]); astart[p] = true; }
      sseg[p][s]++; if (sseg[p][s] * AWE >= j_k[j]) { sseg[p][s] = 0; scur[p][s]++; }
      if (scur[p][s] == send[p][s]) sst[p][s] = S_DONE;
    } else {
      if (scur[p][s] == 0) evd("load_start", j, p, (bb == 0) ? "B0" : "B1", dbc[p]);
      scur[p][s] += rows;
      if (scur[p][s] == j_k[j]) sst[p][s] = S_DONE;
    }
    rqf[p][s] = -1; wport[p][s] = 0; wgap[p][s] = 0; wsrc[p][s] = 0; wrdy[p][s] = 0;
  }
  bool place_a(int p, int j) {
    bool full = j_full[j] != 0; int found = -1;
    for (int c = 0; c < NCX; c++) if (full ? (cAfull[c] == j_a[j]) : (cA[p][c] == j_a[j])) found = c;
    if (found >= 0) {
      dac[p] = found;
      if (full) { clA[0][found] = p + 1; clA[1][found] = p + 1; } else clA[p][found] = p + 1;
      sst[p][0] = S_DONE; sst[p][1] = S_DONE; return true;
    }
    for (int c = NCX - 1; c >= 0; c--)
      if (full ? (clA[0][c] == 0 && clA[1][c] == 0 && !useA(0, c) && !useA(1, c)) : (clA[p][c] == 0 && !useA(p, c))) found = c;
    if (found < 0) return false;
    dac[p] = found; dlda[p] = true;
    if (full) { clA[0][found] = p + 1; clA[1][found] = p + 1; cA[0][found] = -1; cA[1][found] = -1; }
    else { clA[p][found] = p + 1; cA[p][found] = -1; }
    cAfull[found] = -1;
    sst[p][0] = S_LOAD; scur[p][0] = 0; send[p][0] = j_m[j]; sseg[p][0] = 0; splc[p][0] = cyc + 1; sst[p][1] = S_DONE;
    if (TOPO == 2 && full && j_m[j] > H) { send[p][0] = H; sst[p][1] = S_LOAD; scur[p][1] = H; send[p][1] = j_m[j]; sseg[p][1] = 0; splc[p][1] = cyc + 1; }
    return true;
  }
  bool place_b(int p, int j) {
    int found = -1, bb = (p == 1 && !j_sh[j]) ? 1 : 0; dbbuf[p] = bb;
    for (int c = 0; c < NCX; c++) if (cB[bb][c] == j_b[j]) found = c;
    if (found >= 0) { dbc[p] = found; clB[bb][found] |= (1 << p); sst[p][2] = S_DONE; return true; }
    for (int c = 0; c < NCX; c++) if (ldB[bb][c] == j_b[j]) found = c;      // the other partition is loading this block: wait for it
    if (found >= 0) return false;
    for (int c = NCX - 1; c >= 0; c--) if (clB[bb][c] == 0 && !useB(bb, c)) found = c;
    if (found < 0) return false;
    dbc[p] = found; dldb[p] = true; clB[bb][found] = (1 << p); cB[bb][found] = -1; ldB[bb][found] = j_b[j];
    sst[p][2] = S_LOAD; scur[p][2] = 0; send[p][2] = j_k[j]; sseg[p][2] = 0; splc[p][2] = cyc + 1;
    return true;
  }

  // one sequencer step for partition p; returns true if it should be called again in this cycle
  bool seq_step(int p) {
    if (dstate[p] == D_DONE) { dact[p] = A_NOJOB; return false; }
    int j = dj[p];
    switch (dstate[p]) {
      case D_NEXT: {
        if (dpos[p] == pc[p]) { dstate[p] = D_DONE; dact[p] = A_NOJOB; return false; }
        j = pl[p][dpos[p]];
        if (j_seg[j] != seg_cur) { dact[p] = A_WAITSEG; return false; }
        if ((depA[j_a[j]] >= 0 && !complete[depA[j_a[j]]]) || (depB[j_b[j]] >= 0 && !complete[depB[j_b[j]]])) { dact[p] = A_DEP; return false; }
        if (GVU != 0 && gv_need[j] >= 0 && gcur <= gv_need[j]) { dact[p] = A_DEP; n_wgv[p]++; return false; }
        { bool held = false; for (int e : hold_eg[j]) if (!eg_released(e)) held = true; if (held) { dact[p] = A_DEP; bd_weg[p]++; return false; } }      // PE-1.3: the tile's result region is still being read out
        if (DMA != 0 && !opnd_ok(p, j)) { dact[p] = A_DMA; return false; }
        dj[p] = j; dlda[p] = false; dldb[p] = false;
        if (darr[p] < 0) darr[p] = j_arr[j];
        if (darr[p] > 0) { darr[p]--; dact[p] = A_ARR; return false; }
        darr[p] = -1; dstate[p] = D_LOAD; pla[p] = false; plb[p] = false; astart[p] = false; bland[p] = 0;
        for (int s = 0; s < 3; s++) { sst[p][s] = S_OFF; rqf[p][s] = -1; wport[p][s] = 0; wgap[p][s] = 0; wsrc[p][s] = 0; wrdy[p][s] = 0; }
        return true;
      }
      case D_LOAD: {
        int st = -1;
        if (o_ldord == 2) {
          if (!pla[p]) pla[p] = place_a(p, j);
          if (!plb[p]) plb[p] = place_b(p, j);
          if (!pla[p] || !plb[p]) st = A_WAITCTX;
          serve(p, 2, st); serve(p, 0, st); serve(p, 1, st);
        } else {
          for (int ph = 0; ph < 2; ph++) {
            bool isb = (ph == 0) ? (o_ldord == 1) : (o_ldord != 1);
            if (isb) {
              if (!plb[p]) { plb[p] = place_b(p, j); if (!plb[p]) { dact[p] = A_WAITCTX; return false; } }
              serve(p, 2, st);
              if (sst[p][2] != S_DONE) break;
            } else {
              if (!pla[p]) { pla[p] = place_a(p, j); if (!pla[p]) { dact[p] = A_WAITCTX; return false; } }
              serve(p, 0, st); serve(p, 1, st);
              if (sst[p][0] != S_DONE || sst[p][1] != S_DONE) break;
            }
          }
        }
        if (st >= 0) dact[p] = st;
        if (pla[p] && plb[p] && sst[p][0] == S_DONE && sst[p][1] == S_DONE && sst[p][2] == S_DONE) {
          if (bland[p] > 0) { if (st < 0) dact[p] = A_LAND; return false; }
          if (sout[p][0] + sout[p][1] + sout[p][2] != 0) { if (st < 0) dact[p] = A_L0; return false; }      // beats are still on their way through L0
          dstate[p] = D_ISSUE; return true;
        }
        return false;
      }
      case D_ISSUE: {
        if (dissued[p] && ((cur.start >> p) & 1) && ((t->ready >> p) & 1)) {         // accepted in the cycle that just ended
          nx.start &= ~(1 << p); dissued[p] = false;
          ev("accept", j, p, "", 0, "", 0);
          if (!dlda[p]) by_reuse += 2 * j_m[j] * j_k[j];
          if (!dldb[p]) by_reuse += 2 * j_k[j] * j_n[j];
          af[p].push_back(j); acc_t[j] = 1;
          if (!((t->wd_ready >> p) & 1)) err("cycle %d: the result writer has no room for the destination of tile %d", cyc, j);
          nx.wd_valid |= (1 << p); nx.wd_base[p] = rs_base[j]; nx.wd_stride[p] = rs_stride[j]; nx.wd_nbytes[p] = rs_nb[j];
          int bb = dbbuf[p];
          if (outst[bb][dbc[p]] != 0) err("cycle %d: tile %d accepted while %d rows of its B block are not in the buffer", cyc, j, outst[bb][dbc[p]]);
          if (j_full[j]) { clA[0][dac[p]] = 0; clA[1][dac[p]] = 0; grA[0][dac[p]] = true; grA[1][dac[p]] = true; }
          else { clA[p][dac[p]] = 0; grA[p][dac[p]] = true; }
          clB[bb][dbc[p]] &= ~(1 << p); grB[bb][dbc[p]] = true;
          dpos[p]++; dstate[p] = D_NEXT; return true;
        }
        if (!dissued[p] && o_cvpol != 0 && !j_full[j]) {
          bool ov = false;
          int base = (cv_l[p] >= 0) ? cv_l[p] + cv_t[p] * (1 + cv_pend[p]) : 0;
          int lc = (cyc + 2 > base) ? cyc + 2 : base;
          int lo = lc + j_k[j] + j_n[j], hi = lo + j_m[j] - 1 + o_cvgap;
          if (p == 1 && cv_l[0] >= 0) for (int i = 1; i <= 4; i++) if (cv_l[0] + cv_t[0] * i + cv_m[0] + o_cvgap >= lo && cv_l[0] + cv_t[0] * i + 1 <= hi) ov = true;
          if (o_cvpol == 2) {
            ov = false;
            if (p == 1 && cv_debt > 0 && cv_l[1] >= 0) {
              if (cyc < cv_l[1] + ((cv_iv[1] > cv_t[1]) ? cv_iv[1] : cv_t[1]) * (1 + cv_pend[1]) + cv_debt + o_cvgap - 2) ov = true; else cv_debt = 0;
            }
          }
          if (ov) { dact[p] = A_CVW; return false; }
          cv_nt[p] = j_k[j] + j_n[j] - 1; cv_nm[p] = j_m[j]; cv_pend[p] = 1;
        }
        if (ldown == p) { ldown = -1; ldlast = p; }
        nx.start |= (1 << p); dissued[p] = true; nx.mode_req = (j_full[j] == 0);
        nx.m[p] = j_m[j]; nx.k[p] = j_k[j]; nx.n[p] = j_n[j];
        nx.a_ctx = (nx.a_ctx & ~(1 << p)) | ((dac[p] & 1) << p); nx.b_ctx = (nx.b_ctx & ~(1 << p)) | ((dbc[p] & 1) << p); nx.tag[p] = j & ((1 << TW) - 1);
        if (p == 1) nx.shared_b1 = (j_sh[j] != 0);
        dact[p] = A_ISSUE; return false;
      }
      default: return false;
    }
  }

  void step();
  void finish_run();
  void load(const Json& w, const Opts& o);
};

// ---------------------------------------------------------------- PE-1.3: the read-out path and the read arbitration in the cycle that just ended
void Bench::bd_observe() {
  // read arbitration per bank and client (the extended interconnect reports who asked and who was granted)
  if (L0RX != 0) for (int b = 0; b < L0NB; b++) for (int c = 0; c < L0NCL; c++) {
    int k = (c < NP) ? 0 : (GVU != 0 && c == NP) ? 1 : 2;              // 0 matrix readers, 1 vector client, 2 DMA read-out
    bool rq = G(t->b_rreq, b * L0NCL + c, 1), gn = G(t->b_rgnt, b * L0NCL + c, 1);
    if (rq) { rd_req[k]++; if (gn) { rd_gnt[k]++; int a = rd_age[b][c]; rd_hist[k][(a == 0) ? 0 : (a == 1) ? 1 : (a < 4) ? 2 : (a < 8) ? 3 : (a < 16) ? 4 : (a < 32) ? 5 : 6]++; rd_age[b][c] = 0; }
              else { rd_wait[k]++; rd_age[b][c]++; if (rd_age[b][c] > rd_max[k]) rd_max[k] = rd_age[b][c]; } }
    else rd_age[b][c] = 0;
  }
  bool L = t->dm_busy, Cc = (t->busy != 0), Sx = t->do_busy;
  bd_L += L; bd_C += Cc; bd_S += Sx; bd_LC += L && Cc; bd_LS += L && Sx; bd_CS += Cc && Sx; bd_LCS += L && Cc && Sx;
  if (o_l1on) { bd_isun += t->l1_is_unavail; bd_iscr += t->l1_is_credit; if ((int)t->l1_wfifo_o > bd_wfifo_max) bd_wfifo_max = t->l1_wfifo_o; if ((int)t->l1_wout > bd_wout_max) bd_wout_max = t->l1_wout; }
  if (DMAO == 0) return;
  // a write into a region that is being read out is not a legal schedule (MO1, MO5)
  if (!eg_src.empty()) for (int x = 0; x < L0NWX; x++) if (G(t->wr_valid, x, 1) && G(t->wr_ready, x, 1) && eg_src.count((int)G(t->wr_addr, x * L0AWD, L0AWD))) { bd_src_written++; err("cycle %d: word %d is written while a read-out descriptor reads it", cyc, (int)G(t->wr_addr, x * L0AWD, L0AWD)); }
  if (cur.ot_valid && t->ot_ready) {
    EO& e = eob[epush];
    if (DMAC != 0 && !t->ot_err) v3_out_ids.push_back(e.id & 255);
    if (t->ot_err) { bd_refused++; err("cycle %d: read-out descriptor %d was refused", cyc, e.id); e.acc = e.sr = e.done = cyc; }
    else {
      e.acc = cyc; bd_ewait_sum += cyc - e.elig;
      for (int k = 0; k < e.words; k++) {
        int a = gphys(e.base + k, e.glg, e.g0), nb = (k == e.words - 1 && e.last) ? e.last : L0WB;
        eg_src[a]++;
        for (int m = 0; m < nb; m++) l1exp[e.l1 + k * L0WB + m] = l0img[a].b[m];
      }
    }
    epush++;
  }
  int ov = (int)t->oq_valid, og = (int)t->oq_grant;
  for (int l = 0; l < DONL; l++) if ((ov >> l) & 1) {
    int a = (int)G(t->oq_addr, l * L0AWD, L0AWD), b = (L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH);
    if ((og >> l) & 1) { bd_grants++; for (int e = esr; e < epush; e++) if (eob[e].acc >= 0 && eob[e].sr < 0) { if (eob[e].gr0 < 0) eob[e].gr0 = cyc; break; } }
    else if (G(t->b_rgnt, b * L0NCL + L0NCL - 1, 1)) bd_selfc++; else bd_arbw++;
  }
  if (t->osr_valid) {
    while (esr < neo && eob[esr].sr >= 0) esr++;
    if (esr >= epush || eob[esr].id != (int)t->osr_id) err("cycle %d: source release of descriptor %d out of order", cyc, (int)t->osr_id);
    else { EO& e = eob[esr]; e.sr = cyc; for (int k = 0; k < e.words; k++) { int a = gphys(e.base + k, e.glg, e.g0); if (--eg_src[a] == 0) eg_src.erase(a); } esr++; }
  }
  int ec = (int)t->eg_count, et = o_l1on ? (int)t->l1_eg_take : 0;
  for (int i = 0; i < et; i++) {
    while (etk < neo && (eob[etk].done >= 0 && eob[etk].acc == eob[etk].done)) etk++;      // refused descriptors have no words
    if (etk >= epush) { err("cycle %d: a word left on the egress stream that no descriptor names", cyc); break; }
    EO& e = eob[etk]; if (e.tk0 < 0) e.tk0 = cyc; e.taken++; eg_tkc.push_back(cyc);
    if (e.taken == e.words) { e.tk1 = cyc; etk++; }
  }
  if (et) { bd_words += et; bd_last = cyc; }
  int cmn = o_l1on ? (int)t->l1_cm_count : 0;                                  // committed at the edge that ended the cycle before this one
  for (int i = 0; i < cmn; i++) {
    while (ecm < neo && (eob[ecm].done >= 0 && eob[ecm].acc == eob[ecm].done)) ecm++;
    if (ecm >= epush || eg_tkc.empty()) { err("cycle %d: L1 committed a word nobody sent", cyc); break; }
    int d = (cyc - 1) - eg_tkc.front(); eg_tkc.pop_front(); bd_clat_sum += d; bd_clat_n++; if (d > bd_clat_max) bd_clat_max = d;
    EO& e = eob[ecm]; e.committed++;
    if (e.committed == e.words) { e.cm = cyc - 1; ecm++; }
  }
  if (DMAC != 0 && t->oc_valid) {      // contract version 3: one outcome per accepted read-out descriptor, in order, status OK
    if (v3_out_ids.empty() || v3_out_ids.front() != (int)t->oc_id || t->oc_status != 0) err("cycle %d: outcome of a read-out descriptor (identifier %d, status %d) not as expected", cyc, (int)t->oc_id, (int)t->oc_status);
    if (own_on && oc_n < neo) {      // PE-1.5d: outcomes come in acceptance order; the last read-out of a result arena generation seals it
      EO& e = eob[oc_n];
      if (e.seal) { if (!t->oc_sealed) err("cycle %d: read-out descriptor %d ended without sealing its region", cyc, e.id); else if (e.rg >= 0) { rgs[e.rg].st = 2; rgs[e.rg].sealed = cyc; own_seal_pe++; } }
      else if (t->oc_sealed) err("cycle %d: read-out descriptor %d sealed a region without the flag", cyc, e.id);
    }
    oc_n++;
    if (!v3_out_ids.empty()) v3_out_ids.pop_front(); v3_out_n++; }
  if (t->od_done) {
    while (edone < neo && eob[edone].done >= 0) edone++;
    if (edone >= epush || eob[edone].id != (int)t->od_id) err("cycle %d: completion of read-out descriptor %d out of order", cyc, (int)t->od_id);
    else {
      EO& e = eob[edone];
      if (e.cm < 0 || e.cm >= cyc) err("cycle %d: read-out descriptor %d completed before its last word was committed in L1", cyc, e.id);
      e.done = cyc; bd_last = cyc; int kl = cyc - e.cm, dl = cyc - e.acc; bd_klat_sum += kl; bd_dlat_sum += dl; if (kl > bd_klat_max) bd_klat_max = kl; if (dl > bd_dlat_max) bd_dlat_max = dl;
      edone++;
    }
  }
  while (edone < neo && eob[edone].done >= 0) edone++;
  int occ = (int)t->do_occ, rsv = (int)t->do_resv, egl = (int)t->do_eglevel;
  bd_active += t->do_busy; bd_cwait += t->do_cwait; bd_drop += t->do_drop; bd_kerr += t->do_kerr; bd_bp += (ec > et);
  if (o_l1on) { bd_unav += t->l1_es_unavail; bd_fifo += t->l1_es_fifo; bd_nohdr += t->l1_es_nohdr; }
  bd_hol += (occ > 0 && ec == 0 && DOEGQ == 0);
  bd_occ_sum += occ; bd_resv_sum += rsv; bd_eg_sum += egl; if (occ > bd_occ_max) bd_occ_max = occ; if (rsv > bd_resv_max) bd_resv_max = rsv; if (occ + rsv > bd_tot_max) bd_tot_max = occ + rsv; if (egl > bd_eg_max) bd_eg_max = egl;
  if (fbc) std::fprintf(fbc, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%llu,%llu,%d,%d,%d,%d\n", cyc, ov, og, (int)t->os_valid, ec, et, occ, rsv, egl,
                        (int)t->do_cwait | ((int)t->do_drop << 1) | ((int)t->do_kerr << 2) | ((int)(t->oh_valid && (o_l1on ? t->l1_oh_ready : 0)) << 3) | ((int)(o_l1on ? t->l1_k_valid : 0) << 4) | ((int)t->od_done << 5) | ((int)t->osr_valid << 6),
                        cur.ig_count, (int)t->ig_take, cmn, (unsigned long long)G(t->b_rreq, 0, L0NB * L0NCL), (unsigned long long)G(t->b_rgnt, 0, L0NB * L0NCL), (int)t->rd_stall, (int)t->dm_busy, (int)t->do_busy, (int)(t->busy != 0));
}

// the read-out scheduler in the next cycle: a descriptor is offered when the tile or the transfer it follows is complete, and held until taken (RV)
void Bench::bd_drive() {
  nx.rq_valid = false;
  if (DMAO == 0) return;
  bool keep = cur.ot_valid && !t->ot_ready;
  int nxt_e = epush + ((cur.ot_valid && t->ot_ready) ? 0 : 0);
  if (!keep) {
    nx.ot_valid = false;
    if (nxt_e < neo) {
      EO& e = eob[nxt_e];
      bool elig = (e.pre_tile < 0 || complete[e.pre_tile]) && (e.pre_dma < 0 || dcur > e.pre_dma) && (e.pre_vop < 0 || gcur > e.pre_vop) && cyc >= e.at;
      if (elig && sys_on) for (int x : e.asys) if (sob[x].done < 0) { elig = false; xs_eg_wait++; break; }      // its destination still holds words nobody has taken
      if (elig && !own_st(e.rg, 1)) { elig = false; own_w_readout++; }                                          // PE-1.5d: its result arena is not acquired yet
      if (elig) { nx.ot_tok = tok(own_on ? e.rg : -1); nx.ot_seal = own_on && e.seal; }
      if (elig) { if (e.elig < 0) e.elig = cyc; nx.ot_valid = true; nx.ot_base = e.base & ((1 << L0AWD) - 1); nx.ot_words = e.words; nx.ot_last = e.last; nx.ot_glg = e.glg; nx.ot_g0 = e.g0; nx.ot_l1 = e.l1; nx.ot_id = e.id & 255; }
    }
  }
}

void Bench::sys_step() {
  if (!sys_on) return;
  nx.xw_valid = false; nx.xr_valid = false; nx.xe_count = 0;
  // ---- what happened in the cycle that ends
  if (cur.xw_valid && G(t->xs_wq_ready, 0, 1)) {
    SO& o = sob[sw_list[sw_acc]];
    if (G(t->xs_wq_err, 0, 1)) err("cycle %d: refill %d was refused by the L1 (code %d, ownership code %d)", cyc, o.id, (int)G(t->xs_wq_code, 0, 3), (int)G(t->xs_wq_code4, 0, 4)); else o.acc = cyc;
    sw_acc++;
  }
  { int tk = (int)G(t->xs_eg_take, 0, XOW);
    if (tk > cur.xe_count) err("cycle %d: the L1 took %d refill words, %d were offered", cyc, tk, cur.xe_count);
    for (int i = 0; i < tk && sw_str < (int)sw_list.size(); i++) { SO& o = sob[sw_list[sw_str]]; o.sent++; xs_wwords++; if (o.sent == o.words) sw_str++; } }
  if (G(t->xs_k_valid, 0, 1)) {
    if (sw_ack >= sw_acc) err("cycle %d: an acknowledgment on port 1 that no refill expects", cyc);
    else { SO& o = sob[sw_list[sw_ack]]; if ((int)G(t->xs_k_id, 0, 8) != (o.id & 255)) err("cycle %d: acknowledgment of refill %d with identifier %d", cyc, o.id, (int)G(t->xs_k_id, 0, 8)); o.done = cyc; xs_last = cyc; sw_ack++; }
  }
  if (cur.xr_valid && G(t->xs_rq_ready, 0, 1)) {
    SO& o = sob[sr_list[sr_acc]];
    if (G(t->xs_rq_err, 0, 1)) err("cycle %d: drain %d was refused by the L1 (code %d, ownership code %d)", cyc, o.id, (int)G(t->xs_rq_code, 0, 3), (int)G(t->xs_rq_code4, 0, 4)); else o.acc = cyc;
    sr_acc++;
  }
  // ---- the read stream of this cycle: take what is offered, at the width and pattern of the external interface; the words are those the read-out wrote
  { int cnt = (int)G(t->xs_ig_count, 0, IGW), w = xs_avail(cyc) ? o_xsw : 0, tk = cnt < w ? cnt : w;
    if (tk > INGNI) tk = INGNI;
    for (int i = 0; i < tk && sr_str < sr_acc; i++) {
      SO& o = sob[sr_list[sr_str]]; Word wd = getw(t->xs_ig_data, i * WBITS, L0WB);
      for (int m = 0; m < L0WB; m++) { auto it = l1exp.find((int)(o.addr + (long long)o.got * L0WB + m)); if (it != l1exp.end() && it->second != wd.b[m]) xs_mis++; }
      o.data.push_back(wd); o.got++; xs_rwords++;
      if (o.got == o.words) { o.done = cyc; xs_last = cyc; sr_str++; }
    }
    S(t->xs_ig_take, 0, IGW, tk); t->eval();
  }
  // ---- the live working set: words in the L1 that somebody still needs (a refill accepted whose transfer is not done; a read-out accepted whose drain is not done)
  { ll live = 0;
    for (auto& o : sob) {
      if (o.kind == 0) { if (o.acc >= 0 && (o.dma < 0 || dcur <= o.dma)) live += o.words; }
      else if (o.eg >= 0 && eob[o.eg].acc >= 0 && o.done < 0) live += o.words;
    }
    if (live > xs_live_max) xs_live_max = live; xs_live_sum += live; xs_live_cyc++; }
  // ---- the next cycle
  bool open = G(t->l1_open, 1, 1);
  if (cur.xw_valid && !G(t->xs_wq_ready, 0, 1)) { nx.xw_valid = true; nx.xw_addr = cur.xw_addr; nx.xw_words = cur.xw_words; nx.xw_id = cur.xw_id; nx.xw_epoch = cur.xw_epoch; nx.xw_tok = cur.xw_tok; }
  else if (open && sw_acc < (int)sw_list.size() && sw_acc - sw_ack < o_xswmax) {
    SO& o = sob[sw_list[sw_acc]];
    if (sys_ready(o) && !own_st(o.rg, 1)) own_w_refill++;      // PE-1.5d: its arena is not acquired yet
    else if (sys_ready(o)) { nx.xw_valid = true; nx.xw_addr = o.addr; nx.xw_words = o.words; nx.xw_id = o.id & 255; nx.xw_epoch = (int)G(t->xs_epoch, 0, 2); nx.xw_tok = tok(own_on ? o.rg : -1); }
    else if (!o.adma.empty() || !o.aops.empty()) xs_full_wait++;      // the region it would overwrite is not free: the operand ring is full
  }
  if (cur.xr_valid && !G(t->xs_rq_ready, 0, 1)) { nx.xr_valid = true; nx.xr_addr = cur.xr_addr; nx.xr_words = cur.xr_words; nx.xr_tok = cur.xr_tok; }
  else if (open && sr_acc < (int)sr_list.size() && sr_acc - sr_str < o_xsrmax) {
    SO& o = sob[sr_list[sr_acc]];
    if (sys_ready(o) && !own_st(o.rg, 2)) own_w_drain++;       // PE-1.5d: its arena is not sealed yet
    else if (sys_ready(o)) { nx.xr_valid = true; nx.xr_addr = o.addr; nx.xr_words = o.words; nx.xr_tok = tok(own_on ? o.rg : -1); }
  }
  own_step();
  if (sw_str < sw_acc && xs_avail(cyc + 1)) {      // words of the oldest accepted refill that is not completely sent
    SO& o = sob[sw_list[sw_str]]; int rem = o.words - o.sent, w = o_xsw < DONO ? o_xsw : DONO;
    nx.xe_count = rem < w ? rem : w; nx.xe_base = o.off + o.sent;
  }
}

// PE-1.5d: the region control operations of the system side, one at a time on the control channel of port 1 (docs/60 section 5)
void Bench::own_answer(int op_, RG& r, bool e, int code, int gen) {
  own_ops++;
  if (op_ == 0) {
    if (!e) { r.st = 1; r.gen = gen; r.acq = cyc; own_acq_lat += cyc - r.want; }
    else if (code == 12 || code == 14) own_acq_retry++;
    else err("cycle %d: ACQUIRE of entry %d [%d, %d) refused with code %d", cyc, r.entry, r.lo, r.hi, code);
  } else if (op_ == 1) {
    if (!e) { r.st = 2; r.sealed = cyc; } else if (code == 13) own_seal_retry++; else err("cycle %d: SEAL of entry %d refused with code %d", cyc, r.entry, code);
  } else if (op_ == 2) {
    if (!e) { r.st = 3; r.rel = cyc; own_rel_lat += cyc - r.rel_want; } else err("cycle %d: RELEASE of entry %d refused with code %d", cyc, r.entry, code);
  }
}

// PE-1.5 stage e: the system side through the RTL agent. See the declaration: software and the external service model are played here; the agent is the hardware.
void Bench::sa_step() {
  nx.sa_valid = false; nx.sa_xi_count = 0;
  { int u = (int)t->own_used; if (u > own_used_max) own_used_max = u; }
  for (int n = 0; n < L1OWNR; n++) if (G(t->own_state, n * 2, 2) == 3) own_retire_cyc++;
  own_await += t->do_await; sa_wcred += (t->sa_obs >> 6) & 1; sa_wresp += (t->sa_obs >> 7) & 1;
  if (t->own_ovf || t->og_mismatch) err("cycle %d: a sticky fault of the ownership logic (count overflow %d, guard mismatch %d)", cyc, (int)t->own_ovf, (int)t->og_mismatch);
  // ---- responses
  if (t->sa_r_valid && t->sa_r_ready) {
    int tg = (int)t->sa_r_tag, stt = (int)t->sa_r_status, code = (int)t->sa_r_code;
    auto it = sa_tags.find(tg);
    if (it == sa_tags.end()) err("cycle %d: the agent answers tag %d, which no operation has", cyc, tg);
    else if (it->second.first >= 6) {      // the scratch traffic of XF6: 7 its ACQUIRE, 6 a refill (index 0) or a drain (index 1)
      if (stt != 0) err("cycle %d: an operation on the scratch region ended with status %d code %d", cyc, stt, code);
      if (it->second.first == 7) { sat_gen = (int)t->sa_r_gen; sat_st = 2; } else { int d = it->second.second; sat_ops[d]++; sat_wrd[d] += o_sat_words; sat_fl[d]--; }
      sa_tags.erase(it); sa_t0.erase(tg);
    }
    else if (it->second.first == 1 && stt == 3 && o_saeager) {      // XF7: a drain given early was DENIED: it is given again after the backoff (docs/60 RF-2)
      int ix = it->second.second; sa_denied++; sa_ops[1]++; if (code != 9) err("cycle %d: an early drain was denied with code %d, not STATE", cyc, code);
      sa_rt.push_back({ix, cyc + o_sabackoff}); if ((int)sa_was_denied.size() <= ix) sa_was_denied.resize(ix + 1, 0); sa_was_denied[ix] = 1;
      sa_tags.erase(it); sa_t0.erase(tg);
    }
    else {
      int ty = it->second.first, ix = it->second.second, cls = ty >= 2 ? 2 : ty; ll lat = cyc - sa_t0[tg];
      sa_ops[cls]++; sa_lat[cls] += lat; if (lat > sa_latmax[cls]) sa_latmax[cls] = lat;
      if (ty <= 1) { SO& o = sob[ix]; if (stt != 0) { if (stt == 3) sa_denied++; err("cycle %d: %s %d ended with status %d code %d", cyc, ty ? "drain" : "refill", o.id, stt, code); } o.done = cyc; xs_last = cyc; if (ty == 0) sw_ack++; if (stt == 0) { sa_ok_data++; if (ix < (int)sa_was_denied.size() && sa_was_denied[ix]) sa_denied_then_ok++; } }
      else if (ty == 2) { RG& r = rgs[ix >> 2]; r.busy = false; if (stt == 1 || stt == 3) err("cycle %d: a control operation ended with status %d", cyc, stt); else own_answer(ix & 3, r, stt == 2, code, (int)t->sa_r_gen); }
      else { if (stt != 0) err("cycle %d: the configuration of port 1 was refused", cyc); sa_cfg = 2; }
      sa_tags.erase(it); sa_t0.erase(tg);
    }
  }
  // ---- the operation offered in the cycle that ends
  bool held = cur.sa_valid && !t->sa_o_ready;
  if (cur.sa_valid && !held) {
    if (cur.sa_type == 0) { sob[cur.sa_idx].acc = cyc; sw_sub++; sw_acc++; } else if (cur.sa_type == 1) { sob[cur.sa_idx].acc = cyc; sr_sub++; sr_acc++; } else if (cur.sa_type == 5) sa_retries++; else if (cur.sa_type == 6) sat_fl[cur.sa_idx]++; else if (cur.sa_type == 3) sa_cfg = 1;
  }
  if (held) sa_qwait++;
  // ---- the external service model: a request is served o_xlat cycles after it was taken
  if (t->sa_x_valid) { int tg = (int)t->sa_x_tag; auto it = sa_tags.find(tg); sa_xreq++;
    if (it != sa_tags.end() && it->second.first == 6) { if ((int)t->sa_x_dir != it->second.second || (int)t->sa_x_words != o_sat_words) err("cycle %d: a wrong external request for the scratch traffic", cyc); (t->sa_x_dir ? sa_xout : sa_xin).push_back(XE{tg, -1, (int)t->sa_x_words, 0, cyc + o_xlat}); }
    else if (it == sa_tags.end() || it->second.first > 1 || (int)t->sa_x_dir != it->second.first || (int)t->sa_x_words != sob[it->second.second].words) err("cycle %d: an external request (tag %d) that is no data operation of the software", cyc, tg);
    else (t->sa_x_dir ? sa_xout : sa_xin).push_back(XE{tg, it->second.second, (int)t->sa_x_words, 0, cyc + o_xlat}); }
  { int tk = (int)G(t->sa_xi_take, 0, XOW);
    if (tk > cur.sa_xi_count) err("cycle %d: the agent took %d external words, %d were offered", cyc, tk, cur.sa_xi_count);
    if (tk && !sa_xin.empty()) { XE& x = sa_xin.front(); x.moved += tk; if (x.sob >= 0) { sob[x.sob].sent += tk; xs_wwords += tk; } if (x.moved >= x.words) { sa_xin.pop_front(); sw_str++; } } }
  // the two directions on the external interface in this and the next cycle: its width and availability; one link: the directions take turns when both have words
  auto dir_ok = [&](int c, int dir) { if (!xs_avail(c)) return false; if (!o_xshared) return true; bool in_rdy = !sa_xin.empty() && c >= sa_xin.front().t_ready, out_rdy = !sa_xout.empty() && c >= sa_xout.front().t_ready;
                                      return !(in_rdy && out_rdy) || ((c & 1) == dir); };
  { int cnt = (int)G(t->sa_xo_count, 0, IGW), tk = 0;
    if (cnt && !sa_xout.empty()) { XE& x = sa_xout.front();
      if (cyc < x.t_ready) sa_xwait_lat++; else if (!dir_ok(cyc, 1)) sa_xwait_bw++;
      else { tk = cnt < o_xsw ? cnt : o_xsw; if (tk > INGNI) tk = INGNI; if (tk > x.words - x.moved) tk = x.words - x.moved;
        if (x.sob < 0) { x.moved += tk; if (x.moved >= x.words) sa_xout.pop_front(); S(t->sa_xo_take, 0, IGW, tk); t->eval(); goto xo_done; }
        SO& o = sob[x.sob];
        for (int i = 0; i < tk; i++) { Word wd = getw(t->sa_xo_data, i * WBITS, L0WB);
          for (int m = 0; m < L0WB; m++) { auto it = l1exp.find((int)(o.addr + (long long)o.got * L0WB + m)); if (it != l1exp.end() && it->second != wd.b[m]) xs_mis++; }
          o.data.push_back(wd); o.got++; xs_rwords++; }
        x.moved += tk; if (x.moved >= x.words) { sa_xout.pop_front(); sr_str++; } } }
    S(t->sa_xo_take, 0, IGW, tk); t->eval(); }
  xo_done:
  if (!sa_xin.empty()) { XE& x = sa_xin.front();
    if (cyc + 1 < x.t_ready) sa_xwait_lat++; else if (!dir_ok(cyc + 1, 0)) sa_xwait_bw++;
    else { int rem = x.words - x.moved, w = o_xsw < DONO ? o_xsw : DONO; nx.sa_xi_count = rem < w ? rem : w; nx.sa_xi_base = (x.sob < 0) ? -1 : sob[x.sob].off + x.moved; } }
  // ---- the live working set (as the ideal agent's)
  { ll live = 0;
    for (auto& o : sob) { if (o.kind == 0) { if (o.acc >= 0 && (o.dma < 0 || dcur <= o.dma)) live += o.words; } else if (o.eg >= 0 && eob[o.eg].acc >= 0 && o.done < 0) live += o.words; }
    if (live > xs_live_max) xs_live_max = live; xs_live_sum += live; xs_live_cyc++; }
  // ---- the next operation the software gives
  if (held) { nx.sa_valid = true; nx.sa_kind = cur.sa_kind; nx.sa_addr = cur.sa_addr; nx.sa_words = cur.sa_words; nx.sa_tok = cur.sa_tok; nx.sa_tag = cur.sa_tag; nx.sa_lo = cur.sa_lo; nx.sa_hi = cur.sa_hi; nx.sa_wr = cur.sa_wr; nx.sa_rdm = cur.sa_rdm;
    nx.sa_type = cur.sa_type; nx.sa_idx = cur.sa_idx; return; }
  auto give = [&](int kind, int type, int idx, long long addr, int words, int tok_, int lo, int hi, int wr, int rdm) {
    int tg = sa_next_tag; while (sa_tags.count(tg)) tg = (tg % 255) + 1; sa_next_tag = (tg % 255) + 1;
    sa_tags[tg] = {type, idx}; sa_t0[tg] = cyc + 1;
    nx.sa_valid = true; nx.sa_kind = kind; nx.sa_type = type; nx.sa_idx = idx; nx.sa_addr = addr; nx.sa_words = words; nx.sa_tok = tok_; nx.sa_tag = tg; nx.sa_lo = lo; nx.sa_hi = hi; nx.sa_wr = wr; nx.sa_rdm = rdm; };
  if (sa_cfg == 0) { give(7, 3, 0, 0, 0, 0, o_s_wlo, o_s_whi, 1, 0); sa_cfg = -1; return; }      // first of all: the configuration of port 1 (its window, the managing right)
  if (sa_cfg != 2 || !G(t->l1_open, 1, 1)) return;
  // control operations first (a release frees an entry, a seal lets a reader start, an acquisition), never a second one for a region whose operation is not answered
  for (int pass = 0; pass < 3; pass++) for (size_t g = 0; g < rgs.size(); g++) { RG& r = rgs[g]; if (r.busy) continue;
    if (pass == 0 && r.st == 2 && rg_readers_done(r)) { if (r.rel_want < 0) r.rel_want = cyc; r.busy = true; give(4, 2, (int)(g << 2) | 2, 0, 0, tok((int)g), 0, 0, 0, 0); return; }
    if (pass == 1 && r.st == 1 && r.writer != 0 && rg_written(r)) { r.busy = true; give(3, 2, (int)(g << 2) | 1, 0, 0, tok((int)g), 0, 0, 0, 0); return; }
    if (pass == 2 && r.st == 0 && (r.after < 0 || rgs[r.after].st == 3)) { if (r.want < 0) r.want = cyc; r.busy = true; give(2, 2, (int)(g << 2) | 0, 0, 0, r.entry, r.lo, r.hi, r.writer, r.rdm); return; } }
  if (o_sasat && sat_st == 0) { sat_st = 1; give(2, 7, 0, 0, 0, o_sat_ent, o_sat_lo, o_sat_hi, 1, 2); return; }      // XF6: the scratch region, port 1 its writer and its reader
  if (!sa_rt.empty() && sa_rt.front().second <= cyc) { int ix = sa_rt.front().first; sa_rt.pop_front(); SO& o = sob[ix]; give(1, 1, ix, o.addr, o.words, tok(o.rg), 0, 0, 0, 0); nx.sa_type = 5; return; }
  bool cw = false, cr_ = false;
  if (sw_sub < (int)sw_list.size()) { SO& o = sob[sw_list[sw_sub]]; if (sys_ready(o)) { if (own_st(o.rg, 1)) cw = true; else own_w_refill++; } else if (!o.adma.empty() || !o.aops.empty()) xs_full_wait++; }
  if (sr_sub < (int)sr_list.size()) { SO& o = sob[sr_list[sr_sub]]; if (sys_ready(o)) { if (own_st(o.rg, 2) || (o_saeager && o.rg >= 0 && rgs[o.rg].st == 1)) cr_ = true; else own_w_drain++; }
    else if (o_saeager && o.rg >= 0 && rgs[o.rg].st == 1 && o.aeg >= 0 && eob[o.aeg].acc >= 0 && cyc >= o.at) { bool rest = true; for (int d : o.adma) if (dcur <= d) rest = false; for (int x : o.aops) if (sob[x].done < 0) rest = false; if (rest) cr_ = true; } }
  if (cw && (!cr_ || !sa_pref)) { SO& o = sob[sw_list[sw_sub]]; give(0, 0, sw_list[sw_sub], o.addr, o.words, tok(o.rg), 0, 0, 0, 0); sa_pref = true; }
  else if (cr_) { SO& o = sob[sr_list[sr_sub]]; give(1, 1, sr_list[sr_sub], o.addr, o.words, tok(o.rg), 0, 0, 0, 0); sa_pref = false; }
  else if (o_sasat && sat_st == 2 && !sat_stop()) {      // XF6: nothing of the plan to give in this cycle: the scratch traffic, both directions in turn, never more than o_sat_out in flight per direction
    int d = sat_dir; if (sat_fl[d] >= o_sat_out) d ^= 1;
    if (sat_fl[d] < o_sat_out) { sat_rng = sat_rng * 1103515245u + 12345u; int span = o_sat_hi - o_sat_lo - o_sat_words; long long a = (long long)(o_sat_lo + (span > 0 ? (int)((sat_rng >> 8) % (unsigned)span) : 0)) * L0WB;
      give(d, 6, d, a, o_sat_words, o_sat_ent | (sat_gen << OWRW), 0, 0, 0, 0); sat_dir = d ^ 1; } }
}

void Bench::own_step() {
  nx.rc_valid = false;
  if (!own_on) return;
  { int u = (int)t->own_used; if (u > own_used_max) own_used_max = u; }
  for (int n = 0; n < L1OWNR; n++) if (G(t->own_state, n * 2, 2) == 3) own_retire_cyc++;
  own_await += t->do_await;
  if (t->own_ovf || t->og_mismatch) err("cycle %d: a sticky fault of the ownership logic (count overflow %d, guard mismatch %d)", cyc, (int)t->own_ovf, (int)t->og_mismatch);
  bool held = cur.rc_valid && !G(t->xs_rc_ready, 0, 1);
  if (cur.rc_valid && !held) { rc_fl.push_back({cur.rc_op, cur.rc_rg}); rgs[cur.rc_rg].busy = true; }      // accepted: its answer comes with xs_rc_rvalid (this cycle, or two later with registered operations)
  if (G(t->xs_rc_rvalid, 0, 1)) {
    if (rc_fl.empty()) { err("cycle %d: an answer on the control channel that no operation expects", cyc); return; }
    int op_ = rc_fl.front().first; RG& r = rgs[rc_fl.front().second]; rc_fl.pop_front(); r.busy = false;
    own_answer(op_, r, G(t->xs_rc_err, 0, 1), (int)G(t->xs_rc_code, 0, 4), (int)G(t->xs_rc_gout, 0, L1OWNGW));
  }
  if (held) { nx.rc_valid = true; nx.rc_op = cur.rc_op; nx.rc_ent = cur.rc_ent; nx.rc_lo = cur.rc_lo; nx.rc_hi = cur.rc_hi; nx.rc_wr = cur.rc_wr; nx.rc_rdm = cur.rc_rdm; nx.rc_gen = cur.rc_gen; nx.rc_rg = cur.rc_rg; own_ctl_wait++; return; }
  if (!G(t->l1_open, 1, 1)) return;
  // the next operation (never a second one for a region whose operation is not answered yet): a release first (it frees an entry), then a seal (it lets a reader start), then an acquisition
  for (size_t g = 0; g < rgs.size(); g++) { RG& r = rgs[g];
    if (!r.busy && r.st == 2 && rg_readers_done(r)) { if (r.rel_want < 0) r.rel_want = cyc; nx.rc_valid = true; nx.rc_op = 2; nx.rc_ent = r.entry; nx.rc_gen = r.gen; nx.rc_rg = (int)g; return; } }
  for (size_t g = 0; g < rgs.size(); g++) { RG& r = rgs[g];
    if (!r.busy && r.st == 1 && r.writer != 0 && rg_written(r)) { nx.rc_valid = true; nx.rc_op = 1; nx.rc_ent = r.entry; nx.rc_gen = r.gen; nx.rc_rg = (int)g; return; } }
  for (size_t g = 0; g < rgs.size(); g++) { RG& r = rgs[g];
    if (!r.busy && r.st == 0 && (r.after < 0 || rgs[r.after].st == 3)) { if (r.want < 0) r.want = cyc; nx.rc_valid = true; nx.rc_op = 0; nx.rc_ent = r.entry; nx.rc_lo = r.lo; nx.rc_hi = r.hi; nx.rc_wr = r.writer; nx.rc_rdm = r.rdm; nx.rc_gen = 0; nx.rc_rg = (int)g; return; } }
}

void Bench::bd_finish() {
  if (L1 != 0) {      // PE-1.4: the L1 RTL. Its link monitor, its sticky illegal-request flag and the traffic source's own check are part of pass / fail
    static const char* SN[16] = {"read_words", "write_words", "read_requests", "write_requests", "acknowledgments", "read_window_wait_cycles", "read_bank_wait_cycles", "read_link_wait_cycles", "write_bank_wait_cycles",
                                 "write_fifo_full_cycles", "write_no_request_cycles", "read_store_max", "write_fifo_max", "read_outstanding_max", "write_outstanding_max", "illegal_request_flag"};
    for (int p = 0; p < L1NP; p++) for (int k = 0; k < 16; k++) std::printf("L1S p%d_%s %llu\n", p, SN[k], (unsigned long long)G(t->l1x_cnt, (p * 16 + k) * 32, 32));
    for (int p = 0; p < L1NP; p++) std::printf("L1S p%d_read_channel_wait_max %llu\nL1S p%d_write_channel_wait_max %llu\n", p, (unsigned long long)G(t->l1x_chan, p * 64, 32), p, (unsigned long long)G(t->l1x_chan, p * 64 + 32, 32));
    { static const char* LN[4] = {"read_lane_wait_max", "write_lane_wait_max", "lane_asking_cycles", "lane_grants"}; for (int p = 0; p < L1NP; p++) for (int k = 0; k < 4; k++) std::printf("L1S p%d_%s %llu\n", p, LN[k], (unsigned long long)G(t->l1x_lane, (p * 4 + k) * 32, 32)); }
    std::printf("L1S bank_reads %llu\nL1S bank_writes %llu\n", (unsigned long long)G(t->l1x_cnt, L1NP * 16 * 32, 32), (unsigned long long)G(t->l1x_cnt, L1NP * 16 * 32 + 32, 32));
    std::printf("L1S sys_enabled %d\nL1S sys_errors %u\nL1S sys_reads %u\nL1S sys_writes %u\nL1S sys_words_read %u\nL1S sys_words_written %u\n", (int)t->l1s_en, (unsigned)t->l1s_errors, (unsigned)t->l1s_reads, (unsigned)t->l1s_writes, (unsigned)t->l1s_wread, (unsigned)t->l1s_wwritten);
    if (t->l1s_errors) { errors++; std::printf("ERROR: L1 port 1: the traffic source saw %u errors\n", (unsigned)t->l1s_errors); }
    if ((int)t->l1_illegal != 0) { errors++; std::printf("ERROR: L1: an illegal request was accepted (ports %d)\n", (int)t->l1_illegal); }
#ifdef PE_PROTOCOL_MONITORS
    static const char* P3[8] = {"read_stream_owed", "read_outstanding_limit", "write_stream_take", "acknowledgment_order_identity", "acknowledgment_not_early", "write_outstanding_limit", "active_in_reset", "accept_at_limit"};
    long v3 = 0; for (int i = 0; i < 8; i++) { unsigned v = (unsigned)G(t->pm3_viol, i * 16, 16); std::printf("PROTO3 %s violations %u\n", P3[i], v); v3 += v; }
    if (v3) { errors++; std::printf("ERROR: L1 link monitor: %ld violations of the L1 obligations\n", v3); }
#endif
  }
  if (DMAO != 0 || o_l1on) {
    if (edone != neo || t->do_busy) { errors++; std::printf("ERROR: read-out: %d of %d descriptors complete\n", edone, neo); }
    if (!eg_src.empty()) { errors++; std::printf("ERROR: read-out: %zu source words never released\n", eg_src.size()); }
    for (auto& kv : l1exp) { t->l1_bd_addr = kv.first; t->eval(); if ((int)t->l1_bd_rdata != kv.second) bd_l1mis++; }
    if (bd_l1mis) { errors++; std::printf("ERROR: %lld L1 bytes differ from the expected contents\n", bd_l1mis); }
    if (sys_on) {
      int nd = 0; for (auto& o : sob) nd += (o.done >= 0);
      std::printf("L1S xs_operations %zu\nL1S xs_operations_done %d\nL1S xs_words_written %lld\nL1S xs_words_read %lld\nL1S xs_live_words_max %lld\nL1S xs_live_words_mean_x1000 %lld\nL1S xs_drain_bytes_wrong %lld\n", sob.size(), nd, xs_wwords, xs_rwords,
                  xs_live_max, xs_live_cyc ? xs_live_sum * 1000 / xs_live_cyc : 0, xs_mis);
      if (agent_on) {
        std::printf("L1S sa_refills %lld\nL1S sa_drains %lld\nL1S sa_control_operations %lld\nL1S sa_refill_latency_cycles %lld\nL1S sa_drain_latency_cycles %lld\nL1S sa_control_latency_cycles %lld\n", sa_ops[0], sa_ops[1], sa_ops[2], sa_lat[0], sa_lat[1], sa_lat[2]);
        std::printf("L1S sa_refill_latency_max %lld\nL1S sa_drain_latency_max %lld\nL1S sa_control_latency_max %lld\nL1S sa_external_requests %lld\nL1S sa_wait_credit_cycles %lld\nL1S sa_wait_response_place_cycles %lld\n", sa_latmax[0], sa_latmax[1], sa_latmax[2], sa_xreq, sa_wcred, sa_wresp);
        std::printf("L1S sa_operation_queue_full_cycles %lld\nL1S sa_external_wait_latency_cycles %lld\nL1S sa_external_wait_link_cycles %lld\nL1S sa_denied %lld\n", sa_qwait, sa_xwait_lat, sa_xwait_bw, sa_denied);
        std::printf("L1S sa_retries %lld\nL1S sa_data_operations_ok %lld\nL1S sa_denied_then_ok %lld\nL1S sa_denied_operations %d\nL1S sat_refills %lld\nL1S sat_drains %lld\nL1S sat_words_written %lld\nL1S sat_words_read %lld\n", sa_retries, sa_ok_data, sa_denied_then_ok, (int)std::count(sa_was_denied.begin(), sa_was_denied.end(), 1), sat_ops[0], sat_ops[1], sat_wrd[0], sat_wrd[1]);
      }
      if (own_on) {
        int nrel = 0; for (auto& r : rgs) nrel += (r.st == 3);
        std::printf("L1S own_regions %zu\nL1S own_regions_released %d\nL1S own_control_operations %lld\nL1S own_acquire_retries %lld\nL1S own_seal_retries %lld\nL1S own_control_wait_cycles %lld\n", rgs.size(), nrel, own_ops, own_acq_retry, own_seal_retry, own_ctl_wait);
        std::printf("L1S own_refill_wait_acquire_cycles %lld\nL1S own_drain_wait_seal_cycles %lld\nL1S own_dma_in_wait_seal_cycles %lld\nL1S own_read_out_wait_acquire_cycles %lld\n", own_w_refill, own_w_drain, own_w_dma, own_w_readout);
        std::printf("L1S own_acquire_latency_cycles %lld\nL1S own_release_latency_cycles %lld\nL1S own_entries_used_max %lld\nL1S own_seals_by_completion %lld\nL1S own_read_out_wait_authorization_cycles %lld\nL1S own_retiring_entry_cycles %lld\n", own_acq_lat, own_rel_lat, own_used_max, own_seal_pe, own_await, own_retire_cyc);
      }
      std::printf("L1S xs_dma_in_wait_refill_cycles %lld\nL1S xs_read_out_wait_drain_cycles %lld\nL1S xs_refill_wait_ring_full_cycles %lld\nL1S xs_last_done_cycle %d\n", xs_dm_wait, xs_eg_wait, xs_full_wait, xs_last);
      if (xs_mis) { errors++; std::printf("ERROR: %lld bytes read by the drains differ from what the read-out descriptors wrote\n", xs_mis); }
      if (nd != (int)sob.size()) { errors++; std::printf("ERROR: %d of %zu operations of the system-side agent done\n", nd, sob.size()); }
    }
    if (bd_drop || bd_kerr) { errors++; std::printf("ERROR: read-out: %lld responses dropped, %lld acknowledgments ignored in a legal run\n", bd_drop, bd_kerr); }
    if (!outpfx.empty()) {
      FILE* f = std::fopen((outpfx + ".l1final").c_str(), "w");                // every byte a read-out descriptor wrote, by address: for the functional reference
      if (sys_on) {      // capacity experiments: regions are reused, so the bytes are those the DRAINS read, at the addresses the functional reference uses
        for (auto& o : sob) if (o.kind == 1 && o.virt >= 0) for (int k = 0; k < (int)o.data.size(); k++) for (int m = 0; m < L0WB; m++) std::fprintf(f, "%lld %02x\n", o.virt + (long long)k * L0WB + m, (int)o.data[k].b[m]);
      } else
      for (auto& kv : l1exp) { t->l1_bd_addr = kv.first; t->eval(); std::fprintf(f, "%d %02x\n", kv.first, (int)t->l1_bd_rdata); }
      std::fclose(f);
      f = std::fopen((outpfx + ".etx").c_str(), "w");
      std::fprintf(f, "id,base,words,last_bytes,l1_address,after_tile,after_dma,eligible_cycle,accepted_cycle,first_grant_cycle,source_released_cycle,first_link_cycle,last_link_cycle,last_commit_cycle,completion_cycle\n");
      for (auto& e : eob) std::fprintf(f, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", e.id, e.base, e.words, e.last, e.l1, e.pre_tile, e.pre_dma, e.elig, e.acc, e.gr0, e.sr, e.tk0, e.tk1, e.cm, e.done);
      std::fclose(f);
    }
  }
  if (fbc) std::fclose(fbc);
  if (quiet || (L0RX == 0 && !o_l1on)) return;
#define BD(name, v) std::printf("BD %s %lld\n", name, (ll)(v))
  BD("total_cycles", (bd_last > last_cyc) ? bd_last : last_cyc); BD("egress_descriptors", neo); BD("egress_words", bd_words); BD("egress_last_cycle", bd_last);
  BD("egress_first_cycle", neo ? eob[0].acc : 0); BD("dma_out_busy_cycles", bd_active); BD("dma_out_read_grants", bd_grants);
  BD("dma_out_arbitration_wait_lane_cycles", bd_arbw); BD("dma_out_own_bank_conflict_lane_cycles", bd_selfc); BD("dma_out_credit_wait_cycles", bd_cwait); BD("egress_backpressure_cycles", bd_bp);
  BD("egress_stall_destination_unavailable", bd_unav); BD("egress_stall_receive_fifo_full", bd_fifo); BD("egress_stall_no_write_request", bd_nohdr); BD("egress_head_of_line_cycles", bd_hol);
  BD("response_store_max", bd_occ_max); BD("response_store_sum", bd_occ_sum); BD("reserved_max", bd_resv_max); BD("reserved_sum", bd_resv_sum); BD("stored_plus_reserved_max", bd_tot_max); BD("response_capacity", DORW);
  BD("egress_fifo_max", bd_eg_max); BD("egress_fifo_sum", bd_eg_sum); BD("dropped_responses", bd_drop); BD("ignored_acknowledgments", bd_kerr);
  BD("commit_latency_sum", bd_clat_sum); BD("commit_latency_words", bd_clat_n); BD("commit_latency_max", bd_clat_max); BD("completion_after_commit_sum", bd_klat_sum); BD("completion_after_commit_max", bd_klat_max);
  BD("descriptor_latency_sum", bd_dlat_sum); BD("descriptor_latency_max", bd_dlat_max); BD("descriptor_eligible_wait_sum", bd_ewait_sum);
  BD("l1_receive_fifo_max", bd_wfifo_max); BD("l1_outstanding_write_requests_max", bd_wout_max); BD("ingress_source_unavailable_cycles", bd_isun); BD("ingress_credit_starved_cycles", bd_iscr);
  BD("load_cycles", bd_L); BD("compute_cycles", bd_C); BD("store_cycles", bd_S); BD("load_compute_cycles", bd_LC); BD("load_store_cycles", bd_LS); BD("compute_store_cycles", bd_CS); BD("load_compute_store_cycles", bd_LCS);
  BD("tile_wait_read_out_p0", bd_weg[0]); BD("tile_wait_read_out_p1", bd_weg[1]); BD("source_written_while_read", bd_src_written); BD("refused_descriptors", bd_refused); BD("l1_bytes_checked", l1exp.size()); BD("l1_bytes_wrong", bd_l1mis);
  static const char* CN[3] = {"matrix", "vector", "dma_out"};
  for (int k = 0; k < 3; k++) {
    std::printf("BD read_%s_request_bank_cycles %lld\nBD read_%s_wait_bank_cycles %lld\nBD read_%s_grants %lld\nBD read_%s_wait_max %d\n", CN[k], rd_req[k], CN[k], rd_wait[k], CN[k], rd_gnt[k], CN[k], rd_max[k]);
    for (int h = 0; h < 7; h++) std::printf("BD read_%s_wait_hist_%d %lld\n", CN[k], h, rd_hist[k][h]);
  }
}

// ---------------------------------------------------------------- the clocked bench: one call per rising edge, before the edge is applied to the DUT
void Bench::step() {
  if (!running) return;
  cyc++;
  int tg, idx;
  // ---------------- 1. what happened in the cycle that just ended: outputs
  for (int i = 0; i < R; i++) if ((int)((t->p_own >> i) & 1) != rows_live[i]) err("cycle %d: ownership bit of row %d is %d, the bench's view is %d", cyc, i, (int)((t->p_own >> i) & 1), rows_live[i]);
  int fire_p = -1; bool xcomp = false;
  if (NCB != 2 && t->out_valid == 3) err("two streams valid on the shared bus");
  fired[0] = fired[1] = false; ftag[0] = ftag[1] = -1;
  for (int p = 0; p < 2; p++) if (((t->out_valid >> p) & 1) && ((t->out_ready >> p) & 1)) {
    bool alt = (p == 1 && NCB == 2);
    int out_row = alt ? (int)t->out1_row : (int)t->out_row, out_last = alt ? t->out1_last : t->out_last, out_tag = alt ? (int)t->out1_tag : (int)t->out_tag;
    fire_p = p; fired[p] = true;
    if (af_r[p] == (int)af[p].size()) err("cycle %d: partition %d row without a job", cyc, p);
    else {
      tg = af[p][af_r[p]]; ftag[p] = tg;
      if (out_tag != (tg & ((1 << TW) - 1))) err("cycle %d: tile tag %d, expected %d", cyc, out_tag, tg);
      if (out_row != rows_out[tg]) err("cycle %d: tile %d row order: got %d expected %d", cyc, tg, out_row, rows_out[tg]);
      for (int j = 0; j < C; j++) {
        uint32_t got = alt ? (uint32_t)G(t->out1_data, j * 32, 32) : (uint32_t)G(t->out_data, j * 32, 32);
        uint32_t want = (j < j_n[tg] && out_row < j_m[tg]) ? expv[tg][out_row * j_n[tg] + j] : 0;
        if (got != want) err("cycle %d: tile %d row %d col %d: got %08x expected %08x", cyc, tg, out_row, j, got, want);
      }
      if (out_last != (rows_out[tg] + 1 == j_m[tg])) err("cycle %d: out_last of tile %d", cyc, tg);
      idx = ((!j_full[tg] && p == 1) ? H : 0) + rows_out[tg];
      if (rowmacs[idx] != j_k[tg] * j_n[tg] || rowtag[idx] != tg) err("cycle %d: tile %d row %d drained before it is final (%d of %d products, row holds tile %d)", cyc, tg, rows_out[tg], rowmacs[idx], j_k[tg] * j_n[tg], rowtag[idx]);
      rows_live[idx] = 0;
      ev("drain_row", tg, p, "", rows_out[tg], "", 0);
      by_acc += 6 * j_n[tg];
      sq_tag[p][sq_w[p] % 256] = tg; sq_row[p][sq_w[p] % 256] = rows_out[tg]; sq_w[p]++;
      rows_out[tg]++;
      if (rows_out[tg] == j_m[tg]) { af_r[p]++; dq[p].push_back(tg); }
    }
  }
  for (int p = 0; p < 2; p++) if ((t->done >> p) & 1) {
    if (dq_r[p] == (int)dq[p].size()) err("cycle %d: done[%d] without a drained tile", cyc, p);
    else { ev("done", dq[p][dq_r[p]], p, "", 0, "", 0); dq_r[p]++; ndone++; }
  }
  auto wrv = [&](int x) { return (int)G(t->wr_valid, x, 1); };
  auto wrr = [&](int x) { return (int)G(t->wr_ready, x, 1); };
  auto wra = [&](int x) { return (int)G(t->wr_addr, x * L0AWD, L0AWD); };
  {                                              // the result writer in the cycle that just ended (client 0 of the write lanes)
    for (int l = 0; l < L0NWL; l++) {
      if (wrv(l) && wrr(l)) {
        n_wk_words++; wrow_got[l]++;
        if (wrow_tg < 0 || wra(l) != rphys(wrow_base + l)) err("cycle %d: result word written at %d, expected %d", cyc, wra(l), rphys(wrow_base + l));
        for (int m = 0; m < L0WB; m++) {
          bool me = ((l * L0WB + (m / L0MASKG) * L0MASKG) < wrow_nb);
          if ((bool)G(t->wr_mask, l * L0MKW + m / L0MASKG, 1) != me) err("cycle %d: result write mask, lane %d byte %d", cyc, l, m);
          else if (me && (uint8_t)G(t->wr_data, (l * L0WB + m) * 8, 8) != wrow_bytes[l * L0WB + m]) err("cycle %d: result write data, tile %d row %d lane %d byte %d", cyc, wrow_tg, wrow_idx, l, m);
          n_wk_pay += (l * L0WB + m < wrow_nb);
        }
      }
      if (wrv(l) && !wrr(l)) { n_wk_wait++; wrow_wait++; }
    }
    n_wk_busy += t->wk_busy; n_wk_blk += (t->wk_busy && !t->wk_rc); n_wk_hold += (t->l0_valid && !t->wk_ready);
    if (t->wk_rc) {
      for (int l = 0; l < L0NWL; l++) if (wrow_got[l] != (int)(l * L0WB < wrow_nb)) err("cycle %d: result row committed with word %d written %d times", cyc, l, wrow_got[l]);
      n_wk_rows++; if (wrow_wait > wk_wait_max) wk_wait_max = wrow_wait;
      if (o_prof >= 4) std::fprintf(fwx, "%d,result,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", wtx_id, wrow_tg, wrow_p, wrow_idx, wrow_cyc, cyc, (wrow_nb + L0WB - 1) / L0WB, wrow_nb, ((wrow_nb + L0WB - 1) / L0WB) * L0WB, wrow_wait, rphys(wrow_base));
      wtx_id++;
      if (wrow_tg >= 0) {
        if ((bool)t->wk_cvalid != (wrow_idx + 1 == j_m[wrow_tg]) || (t->wk_cvalid && (int)t->wk_cpart != wrow_p)) err("cycle %d: commit pulse of tile %d row %d", cyc, wrow_tg, wrow_idx);
        if (t->wk_cvalid) tile_complete(wrow_tg, wrow_p);
      } else err("cycle %d: row commit without a row", cyc);
      wrow_tg = -1;
    } else if (t->wk_cvalid) err("cycle %d: tile commit without a row commit", cyc);
  }
  bool Wb = t->l0_valid && t->wk_ready;
  if (Wb) {
    int p = t->o_part;
    if (sq_r[p] == sq_w[p]) err("cycle %d: sink row without a drained row", cyc);
    else {
      tg = sq_tag[p][sq_r[p] % 256]; idx = sq_row[p][sq_r[p] % 256]; sq_r[p]++;
      if ((int)t->o_row != idx || (bool)t->o_last != (idx + 1 == j_m[tg])) err("cycle %d: sink row order / last, tile %d", cyc, tg);
      for (int j = 0; j < j_n[tg]; j++) if ((uint32_t)G(t->o_data, j * 32, 32) != resv(tg, idx, j)) err("cycle %d: sink data tile %d row %d col %d", cyc, tg, idx, j);
      ev("wb_row", tg, p, "", idx, "", 0);
      by_res += 4 * j_n[tg]; if (4 * j_n[tg] > by_res_peak) by_res_peak = 4 * j_n[tg];
      rows_wb[tg]++;
      if (wrow_tg >= 0) err("cycle %d: the result writer took a row while it held one", cyc);
      wrow_tg = tg; wrow_idx = idx; wrow_p = p; wrow_cyc = cyc; wrow_wait = 0; wrow_base = rs_base[tg] + idx * rs_stride[tg]; wrow_nb = rs_nb[tg];
      std::memset(wrow_bytes, 0, sizeof wrow_bytes);
      for (int l = 0; l < L0NWL; l++) wrow_got[l] = 0;
      for (int j = 0; j < j_n[tg]; j++) {
        uint32_t rv = resv(tg, idx, j);
        if (o_resbf) { wrow_bytes[2 * j] = rv & 0xFF; wrow_bytes[2 * j + 1] = (rv >> 8) & 0xFF; }
        else for (int b = 0; b < 4; b++) wrow_bytes[4 * j + b] = (rv >> (8 * b)) & 0xFF;
      }
      for (int m = 0; m < L0NWL * L0WB; m++) if ((m / L0MASKG) * L0MASKG < wrow_nb) l0img[rphys(wrow_base + m / L0WB)].b[m % L0WB] = wrow_bytes[m];
      n_wk_exp += (wrow_nb + L0WB - 1) / L0WB;
    }
  }
  if (t->gvu_valid) err("row on the forwarding port");
  // ---------------- 2. products executed in the cycle that just ended
  macs_now[0] = macs_now[1] = 0; wave[0] = wave[1] = false; mt_n = 0;
  bool mode = t->mode; int p_en = t->p_en;
  for (int i = 0; i < R; i++) {
    int part = (mode && i >= H) ? 1 : 0, lrow = part ? (i - H) : i; bool e = (p_en >> ((i >= H) ? 1 : 0)) & 1;
    int t0 = rowtag[i]; bool v0 = G(t->p_v, i * C, 1), isfirst = v0 && G(t->p_f, i, 1);
    idx = 0;
    if (isfirst) {
      idx = rowptr[part][i];
      while (idx < (int)af[part].size() && j_m[af[part][idx]] <= lrow) idx++;
      if (idx >= (int)af[part].size()) { err("cycle %d: first product in row %d without an accepted tile", cyc, i); t0 = -1; }
      else t0 = af[part][idx];
    }
    if (isfirst && e) {
      rowptr[part][i] = idx + 1;
      if (rows_live[i]) err("cycle %d: accumulator row %d overwritten by tile %d before tile %d was drained", cyc, i, t0, rowtag[i]);
      rows_live[i] = 1; rowmacs[i] = 0; rowtag[i] = t0;
      if (lrow == 0 && t0 >= 0) ev("inject_first", t0, part, "", 0, "", 0);
    }
    for (int j = 0; j < C; j++) if (G(t->p_v, i * C + j, 1)) {
      tg = (j == 0) ? t0 : sh_tag[i * C + j];
      if (tg >= 0 && j < j_n[tg]) {
        wave[part] = true;
        if (e) {
          macs_now[part]++;
          if (o_prof != 0) {
            int q = 0;
            while (q < mt_n && mt_id[q] != tg) q++;
            if (q == mt_n && mt_n < 16) { mt_id[q] = tg; mt_ct[q] = 0; mt_pt[q] = part; mt_n++; }
            if (q < 16) mt_ct[q]++;
          }
          if (fired[part] && tg != ftag[part]) xcomp = true;
          if (t_macs[tg] == 0) ev("mac_first", tg, part, "", 0, "", 0);
          t_macs[tg]++;
          if (rowtag[i] == tg) rowmacs[i]++;
          if (j == 0) { t_col0[tg]++; if (t_col0[tg] == j_m[tg] * j_k[tg]) ev("inject_last", tg, part, "", 0, "", 0); }
          if (t_macs[tg] == (ll)j_m[tg] * j_k[tg] * j_n[tg]) ev("mac_last", tg, part, "", 0, "", t_macs[tg]);
        }
      }
    }
    if (e) {
      for (int j = C - 1; j >= 2; j--) sh_tag[i * C + j] = G(t->p_v, i * C + j - 1, 1) ? sh_tag[i * C + j - 1] : -1;
      if (C > 1) sh_tag[i * C + 1] = v0 ? t0 : -1;
    }
  }
  // ---------------- 3. classification of the cycle
  // As in the bench, the cycle-wide load flag is taken here, before the beats of this cycle are observed below: with the banked L0 it is
  // therefore never set (counters load_cycles, load_*_cycles and flag_load_port_busy stay 0; the per-partition load counters are exact).
  bool L = cyc_L[0] || cyc_L[1], Cc = (macs_now[0] + macs_now[1]) > 0, Dd = fire_p >= 0; int ldp = cyc_L[0] ? 0 : 1;
  {                                              // beats handed to the feeder in the cycle that just ended, the L0 banks, the reader, the writers
    for (int q = 0; q < NP; q++) if (((t->ld_valid >> q) & 1) && ((t->ld_ready >> q) & 1)) {
      int x = bq_r[q] % 64; int dp = bq[q][x][0], ds = bq[q][x][1], dj_ = bq[q][x][2], disb = bq[q][x][3];
      if (bq_r[q] == bq_w[q]) err("cycle %d: port %d delivered a beat nobody asked for", cyc, q);
      int mb = q * MW + 4 + KW + SWW + KW + 1 + PWW;
      if ((int)G(t->o_meta, mb, 1) != dp || (int)G(t->o_meta, mb + 1, 2) != ds || (int)((t->ld_kind >> q) & 1) != disb) err("cycle %d: port %d delivered beats out of order", cyc, q);
      bq_r[q]++; sout[dp][ds]--;
      cyc_L[dp] = true; cyc_accb[dp][disb ? 2 : 1] += bq[q][x][7]; cyc_txn[dp][disb ? 2 : 1]++;
      q_v[q] = true; q_part[q] = dp; q_kind[q] = disb ? 2 : 1; q_bytes[q] = bq[q][x][7]; q_tile[q] = dj_; q_ctx[q] = bq[q][x][5]; q_rows[q] = bq[q][x][8]; cyc_phys += 2 * BWE;
      int dbb = dbbuf[dp];
      if (disb) outst[dbb][bq[q][x][5]] += bq[q][x][8];
      if (o_prof != 0) {
        std::fprintf(ftx, "%d,%d,%d,%d,%s,%s%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", txn_id, cyc, dp, dj_, disb ? "B" : "A", disb ? "B" : "A", disb ? ((dbb == 0) ? "0" : "1") : " ", bq[q][x][4], bq[q][x][5], bq[q][x][6],
                     bq[q][x][7] / 2, bq[q][x][7], 2 * BWE, 2 * (disb ? C : KMAX), bq[q][x][10], cyc - bq[q][x][10], bq[q][x][11], bq[q][x][12]);
        if (o_prof >= 2) std::fprintf(ftx, ",%d,%d,%d,%d,%d,%d,%d", q, bq[q][x][8], bq[q][x][9], 2 * BWE, disb ? 2 * C * brows(dj_) : 2 * AWE, bq[q][x][13], 0);
        if (o_prof >= 3) std::fprintf(ftx, ",%d,%d,%d", bq[q][x][14], cyc - bq[q][x][14], bq[q][x][15]);
        std::fprintf(ftx, "\n");
      }
      txn_id++;
      if (sout[dp][ds] == 0 && sst[dp][ds] == S_DONE) {
        if (!disb) {
          if (sst[dp][0] == S_DONE && sst[dp][1] == S_DONE && sout[dp][0] + sout[dp][1] == 0) {
            ev("load_end", dj_, dp, "A", dac[dp], "", 0);
            if (j_full[dj_]) cAfull[dac[dp]] = j_a[dj_]; else cA[dp][dac[dp]] = j_a[dj_];
          }
        } else { ev("load_end", dj_, dp, (dbb == 0) ? "B0" : "B1", dbc[dp], "", 0); cB[dbb][dbc[dp]] = j_b[dj_]; ldB[dbb][dbc[dp]] = -1; }
      }
    }
    for (int b = 0; b < L0NB; b++) { n_bank_rd[b] += G(t->b_rd, b, 1); n_bank_wr[b] += G(t->b_wr, b, 1); n_bank_conf[b] += G(t->b_conf, b, 1); }
    for (int q = 0; q < NP; q++) {
      int sl = (int)G(t->rd_slots, q * (L0TGW + 1), L0TGW + 1);
      n_rd_stall[q] += (t->rd_stall >> q) & 1; n_rd_slots[q] += sl; if (sl > rd_slots_max[q]) rd_slots_max[q] = sl;
    }
    for (int p = 0; p < 2; p++) n_wl0[p] += (dact[p] == A_L0);
    for (int l = 0; l < L0NWL; l++) {
      bool v = (cur.bg_valid >> l) & 1;
      if (v && wrr(BGX + l)) {
        for (int m = 0; m < L0WB; m++) if ((cur.bg_mask[l] >> (m / L0MASKG)) & 1) { l0img[cur.bg_addr[l]].b[m] = cur.bg_data[l].b[m]; n_bg_pay++; }
        n_wr_words++;
        if (o_prof >= 4) std::fprintf(fwx, "%d,background,-1,-1,%d,%d,%d,1,%d,%d,%d,%d\n", wtx_id, bg_n[l], bg_cyc[l], cyc, L0WB, L0WB, bg_wait[l], cur.bg_addr[l]);
        wtx_id++;
      }
      if (v && !wrr(BGX + l)) { n_wr_wait++; bg_wait[l]++; }
    }
    if (DMA != 0) {                              // the DMA in the cycle that just ended
      int tk = (int)t->ds_take;
      for (int l = 0; l < L0NWL; l++) {
        if (wrv(DMX + l) && wrr(DMX + l)) {
          int a = wra(DMX + l);
          n_dm_words++;
          auto it = dexp.find(a);
          if (it == dexp.end()) err("cycle %d: the DMA wrote word %d, which no transfer in progress has (or wrote it twice)", cyc, a);
          else { if (!getw(t->wr_data, (DMX + l) * WBITS, L0WB).eq(it->second, L0WB)) err("cycle %d: DMA data at word %d", cyc, a); dexp.erase(it); }
          if (dcur < ndo) dob[dcur].rem--;
        }
        if (wrv(DMX + l) && !wrr(DMX + l)) { n_dm_wait++; if (dcur < ndo) dob[dcur].wait++; }
      }
      if (tk > (int)t->dq_count) err("cycle %d: the DMA took more words than offered", cyc);
      if (INGQ != 0) {                           // the physical interface and the ingress buffer in the cycle that just ended
        int a = (int)t->ig_take, lv = (int)t->ig_level;
        if (o_l1on) cur.ig_count = (int)t->l1_ig_count;      // PE-1.3: the L1 model is the sender; what it offered
        if (a > cur.ig_count || a > o_lkpw) err("cycle %d: the ingress buffer accepted %d words; offered %d, physical width %d", cyc, a, cur.ig_count, o_lkpw);
        if (lv > INGQ || a > INGQ - lv) err("cycle %d: the ingress buffer holds %d of %d words and accepted %d", cyc, lv, INGQ, a);
        if (o_lkmode == 3 && o_lkover == 0 && a != cur.ig_count) err("cycle %d: a word sent on a credit was not accepted", cyc);
        if (ncomplete < nj || cyc <= last_cyc) {
          n_lk_off += cur.ig_count; n_lk_acc += a; n_lk_full += (lv == INGQ); n_lk_empty += (lv == 0); n_lk_bp += (cur.ig_count > a); n_lk_lvl += lv; if (lv > lk_lvl_max) lk_lvl_max = lv;
          n_lk_hist[(lv == 0) ? 0 : (lv == INGQ) ? 5 : (4 * lv <= INGQ) ? 1 : (2 * lv <= INGQ) ? 2 : (4 * lv <= 3 * INGQ) ? 3 : 4]++;
          if (t->dm_busy && lv == 0) n_lk_starve++;
        }
        lk_sent += a;
        if (o_lkmode == 3) { lk_uq -= a; lk_cred -= a; }
        {   // PE-1.2: latency of every word through the buffer (accepted -> taken by the DMA; strict FIFO), head-of-line blocking, padding
          int pres = (int)t->dq_count, cap = (lv < L0NWL) ? lv : L0NWL;
          for (int i = 0; i < a; i++) ing_acc.push_back(cyc);
          for (int i = 0; i < tk && ing_head < ing_acc.size(); i++) { int d = cyc - ing_acc[ing_head++]; ing_lat_sum += d; ing_lat_n++; if (d > ing_lat_max) ing_lat_max = d; }
          if (ncomplete < nj || cyc <= last_cyc) {
            ing_cyc++; ing_presented += pres;
            if (pres < cap) { ing_hol++; if (tk == pres) ing_hol_taken_all++; }      // words are stored and not presented although the output has lanes
            ing_pad_sum += INGQ - lv - (int)t->ig_free;                              // word slots neither used nor free: padding of partly filled frames
          }
        }
      }
      if (tk > 0 && dcur < ndo && dob[dcur].first < 0) dob[dcur].first = cyc;
      dsp += tk; dcredit -= (ll)1000 * L0WB * tk; n_dm_take += tk;
      n_dm_busy += t->dm_busy;
      if (t->dm_done) {
        if (dcur >= ndo || dob[dcur].rem != 0) err("cycle %d: DMA transfer done with %d words not written", cyc, (dcur < ndo) ? dob[dcur].rem : -1);
        else {
          DO& o = dob[dcur];
          if (o.kind == 0) resA[o.blk] = 1; else resB[o.blk] = 1;
          res_bytes += o.words * L0WB; n_dm_ops++; n_dm_pay += o.pay;
          ev("dma_end", -1, 0, (o.kind == 0) ? "A" : "B", o.blk, "", o.words * L0WB);
          if (o_prof >= 5) std::fprintf(fdx, "%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", dcur, (o.kind == 0) ? "A" : "B", o.blk, o.slot, o.words, o.pay, o.words * L0WB, o.pre, o.elig, o.push, o.first, cyc, o.wait, o.lim);
        }
        dcur++;
        while (dcur < ndo && dob[dcur].init != 0) dcur++;
      }
      for (int p = 0; p < 2; p++) n_wdma[p] += (dact[p] == A_DMA);
      res_sum += res_bytes; if (res_bytes > res_max) res_max = res_bytes;
    }
    {                                            // every write client's wait at every bank; no grant without a request; the arbiter's ages
      for (int x = 0; x < L0NWX; x++) if (wrr(x) && !wrv(x)) err("cycle %d: write lane %d granted without a request", cyc, x);
      for (int b = 0; b < L0NB; b++) {
        int mx = 0;
        for (int c = 0; c < L0NWC; c++) if (bw_age[b][c] > mx) mx = bw_age[b][c];
        if (L0WARB == 4 && (int)G(t->w_age, b * 8, 8) != ((mx > 255) ? 255 : mx)) err("cycle %d: bank %d: the write arbiter's oldest age is %d, the requests say %d", cyc, b, (int)G(t->w_age, b * 8, 8), mx);
        for (int c = 0; c < L0NWC; c++) {
          bool rq = false, gr = false;
          for (int l = 0; l < L0NWL; l++) {
            int x = c * L0NWL + l, a = wra(x);
            if (wrv(x) && (((L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH)) == b) && (L0WFIX == 0 || (b % L0NWL) == l)) { rq = true; if (wrr(x)) gr = true; }
          }
          if (gr) {
            int a = bw_age[b][c], k = (a <= 0) ? 0 : (a <= 1) ? 1 : (a <= 2) ? 2 : (a <= 4) ? 3 : (a <= 8) ? 4 : (a <= 16) ? 5 : (a <= 32) ? 6 : (a <= 64) ? 7 : 8;
            n_ww_hist[c][k]++; n_ww_sum[c] += a; if (a > ww_max[c]) ww_max[c] = a;
            bw_age[b][c] = 0;
          } else if (rq) { if (bw_age[b][c] < 255) bw_age[b][c]++; }
          else bw_age[b][c] = 0;
        }
      }
    }
    {                                            // no word is read and written in the same cycle, whoever the clients are
      for (int x = 0; x < L0NWX; x++) if (wrv(x) && wrr(x)) {
        int a = wra(x);
        for (int l = 0; l < NP * L0NL; l++) if (G(t->rq_valid, l, 1) && G(t->rq_grant, l, 1) && (int)G(t->mq_addr, l * L0AWD, L0AWD) == a) { n_hazard++; err("cycle %d: word %d is read by the feeder and written in the same cycle", cyc, a); }
        for (int l = 0; l < L0NL; l++) if (G(t->gq_valid, l, 1) && G(t->gq_grant, l, 1) && (int)G(t->gq_addr, l * L0AWD, L0AWD) == a) { n_hazard++; err("cycle %d: word %d is read by the vector-unit client and written in the same cycle", cyc, a); }
      }
    }
    if (GVU != 0) {                              // the vector-unit client in the cycle that just ended
      int o = gcur % ((ngo > 0) ? ngo : 1);
      n_gv_busy += t->gv_busy; n_gv_desc += t->gv_sdesc; n_gv_step += t->gv_sstep; n_gv_stall += t->gv_stall; n_gv_slots += (int)t->gv_slots;
      n_gv_back += gpush - gcur;
      for (int l = 0; l < L0NL; l++) {
        bool sv = G(t->gs_valid, l, 1), gg = G(t->gq_grant, l, 1), gq = G(t->gq_valid, l, 1);
        if (sv != g_pv[l][L0RLAT - 1]) err("cycle %d: vector-unit read lane %d response valid", cyc, l);
        else if (sv && !getw(t->gs_data, l * WBITS, L0WB).eq(g_pipe[l][L0RLAT - 1], L0WB)) err("cycle %d: vector-unit read lane %d data", cyc, l);
        for (int st = L0RLAT - 1; st > 0; st--) { g_pv[l][st] = g_pv[l][st - 1]; g_pipe[l][st] = g_pipe[l][st - 1]; }
        g_pv[l][0] = gg;
        if (gg) {
          int a = (int)G(t->gq_addr, l * L0AWD, L0AWD), hit = 0, bk = (L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH);
          n_gv_rd++; n_gv_brd[bk]++;
          g_pipe[l][0] = l0img[a];
          if (!g_open) err("cycle %d: the vector-unit client read word %d without an operation", cyc, a);
          else {
            if (gop[o].first < 0) gop[o].first = cyc;
            for (int s2 = 0; s2 < 2; s2++) { auto it = gs_idx[s2].find(a); if (it != gs_idx[s2].end() && g_rgot[s2][it->second] == 0 && hit == 0) { g_rgot[s2][it->second] = 1; g_rv[s2][it->second] = l0img[a]; hit = 1; } }
            if (hit != 1) err("cycle %d: the vector-unit client read word %d, not a source word of operation %d (or read it twice)", cyc, a, gcur);
          }
        }
        if (gq && !gg) { n_gv_rwait++; if (g_open) gop[o].rw++; }
      }
      for (int x = 0; x < L0NWX; x++) if (wrv(x) && wrr(x) && !(x >= GVX && x < GVX + L0NWL) && g_open) {
        int a = wra(x);
        if (gs_idx[0].count(a) || gs_idx[1].count(a) || gd_idx.count(a)) { n_hazard++; err("cycle %d: word %d of vector-unit operation %d was written by another client", cyc, a, gcur); }
      }
      bool anyw = false;
      for (int l = 0; l < L0NWL; l++) {
        if (wrv(GVX + l) && wrr(GVX + l)) {
          int a = wra(GVX + l), bk = (L0MAP == 0) ? (a % L0NB) : (a / L0DEPTH); anyw = true;
          Word wd = getw(t->wr_data, (GVX + l) * WBITS, L0WB);
          n_gv_wr++; n_gv_bwr[bk]++;
          auto it = gd_idx.find(a);
          if (!g_open || it == gd_idx.end()) err("cycle %d: the vector-unit client wrote word %d, not a destination word of the operation in progress", cyc, a);
          else {
            int u = it->second;
            if (gop[o].first < 0) gop[o].first = cyc;
            g_wgot[u]++;
            if (g_wgot[u] != 1) err("cycle %d: vector-unit operation %d word %d written %d times", cyc, gcur, u, g_wgot[u]);
            if (((gop[o].op & 1) && g_rgot[0][u] != 1) || ((gop[o].op & 2) && g_rgot[1][u] != 1)) err("cycle %d: vector-unit operation %d word %d written before it was read", cyc, gcur, u);
            if (!wd.eq(g_exp(o, u), L0WB) || G(t->wr_mask, (GVX + l) * L0MKW, L0MKW) != ((L0MKW >= 64) ? ~0ull : ((1ull << L0MKW) - 1))) err("cycle %d: vector-unit operation %d word %d data", cyc, gcur, u);
          }
          l0img[a] = wd;
        }
        if (wrv(GVX + l) && !wrr(GVX + l)) { n_gv_wwait++; if (g_open) gop[o].ww++; }
      }
      if (cur.gt_valid && !t->gt_ready) err("cycle %d: vector-unit descriptor driven into a full queue", cyc);
      if (t->gv_crit && (!g_open || gop[o].crit == 0)) err("cycle %d: the vector-unit client signals a critical operation and none is in progress", cyc);
      if (anyw && g_open && ((int)t->gv_crit != (gop[o].crit & 1))) err("cycle %d: a word of vector-unit operation %d is written with criticality %d, its descriptor says %d", cyc, gcur, (int)t->gv_crit, gop[o].crit);
      if (t->gv_done) {
        if (!g_open) err("cycle %d: vector-unit operation done without an operation", cyc);
        else {
          GO& g = gop[o]; int nr, nw, vl = o_gvuvl;
          for (int i = 0; i < g.words; i++) {
            if (((g.op & 1) && g_rgot[0][i] != 1) || ((g.op & 2) && g_rgot[1][i] != 1) || ((g.op & 4) && g_wgot[i] != 1)) err("cycle %d: vector-unit operation %d done, word %d read %d / %d times, written %d times", cyc, gcur, i, g_rgot[0][i], g_rgot[1][i], g_wgot[i]);
            if ((g.op & 4) && !l0img[gphys(g.d + i, g.glg[2], g.g0[2])].eq(g_exp(o, i), L0WB)) err("cycle %d: vector-unit operation %d done, word %d is not in L0", cyc, gcur, i);
          }
          for (int i = 0; i < g.words; i += vl) for (int s2 = 0; s2 < 2; s2++) if ((g.op >> s2) & 1) {
            uint32_t f = 0;
            for (int k = i; k < i + vl && k < g.words; k++) f ^= g_fold(g_rv[s2][k]);
            g_xchk = ((g_xchk << 1) | (g_xchk >> 31)) ^ f;
          }
          if ((uint32_t)t->gv_chk != g_xchk) err("cycle %d: vector-unit operation %d done, checksum %08x, expected %08x", cyc, gcur, (uint32_t)t->gv_chk, g_xchk);
          nr = g.words * ((g.op & 1) + ((g.op >> 1) & 1)); nw = g.words * ((g.op >> 2) & 1);
          n_gv_ops++; n_gv_lat += cyc - g.elig; if (cyc - g.elig > gv_lat_max) gv_lat_max = cyc - g.elig; gv_last = cyc;
          ev("gvu_end", g.pre, 0, "", gcur, "", g.words * L0WB);
          if (o_prof >= 6) std::fprintf(fgx, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", gcur, o, g.op, g.words, nr, nw, g.pre, g.at, g.elig, g.push, g.first, cyc, g.rw, g.ww);
        }
        gcur++; g_open = false; gop[o].elig = -1;
        if (gcur < gpush) gv_begin(gcur % ngo);
      }
    }
    for (int b = 0; b < L0NB; b++) n_bank_ww[b] += G(t->b_wwc, b, 1);
    for (int p = 0; p < 2; p++) { n_wdep[p] += (dact[p] == A_DEP); n_cvw[p] += (dact[p] == A_CVW); }
    if (o_cvpol == 2 && t->p_want == 3) cv_debt++;
    if (o_cvpol != 0) for (int p = 0; p < 2; p++) if (((t->p_launch >> p) & 1) && cv_pend[p] != 0) { cv_iv[p] = (cv_l[p] >= 0) ? cyc - cv_l[p] : 0; cv_l[p] = cyc; cv_t[p] = cv_nt[p]; cv_m[p] = cv_nm[p]; cv_pend[p] = 0; }
  }
  // operand buffer writes of the cycle: never into a context a tile still reads; a B row only into its bank
  for (int w = 0; w < NAWW; w++) if (G(t->wa_valid, w, 1)) {
    int row = (int)G(t->wa_row, w * RW, RW), prow = (NAWW == 2) ? (w * H + (row % H)) : row;
    n_awr++;
    if ((t->a_use >> (2 * (prow >= H) + (int)G(t->wa_ctx, w, 1))) & 1) err("cycle %d: A slice written into a context in use", cyc);
  }
  for (int w = 0; w < 2 * BWR; w++) if (G(t->wb_valid, w, 1)) {
    int c = (int)G(t->wb_ctx, w, 1);
    n_brow++; outst[w / BWR][c]--;
    if ((t->b_use >> (2 * (w / BWR) + c)) & 1) err("cycle %d: B slice written into a context in use", cyc);
    if ((int)G(t->wb_k, w * KW, KW) % BWR != w % BWR) err("cycle %d: B row %d written through bank port %d", cyc, (int)G(t->wb_k, w * KW, KW), w % BWR);
    if (outst[w / BWR][c] < 0) err("cycle %d: B row written that no accepted beat carried", cyc);
  }
  int p_pend = t->p_pend, busy = t->busy, f_level = t->f_level;
  for (int p = 0; p < 2; p++) {
    if (p == 1 && !mode && (busy & 1)) cls[p] = 3;
    else if (macs_now[p] > 0) cls[p] = 0;
    else if (wave[p]) cls[p] = ((cur.stall >> p) & 1) ? 12 : blocker(p);
    else if ((p_pend >> p) & 1) cls[p] = blocker(p);
    else switch (dact[p]) {
      case A_ISSUE: cls[p] = (cur.mode_req != mode) ? 9 : blocker(p); break;
      case A_WAITCTX: cls[p] = 4; break;
      case A_LOAD: case A_GAP: case A_SRC: case A_RDY: case A_LAND: case A_L0: case A_DMA: cls[p] = 4; break;
      case A_PORT: cls[p] = 10; break;
      case A_ARR: case A_DEP: cls[p] = 11; break;
      case A_CVW: cls[p] = 8; break;
      case A_WAITSEG: cls[p] = 9; break;
      case A_NOJOB: cls[p] = (((busy >> p) & 1) || sq_r[p] != sq_w[p]) ? 2 : 1; break;
      case A_NONE: cls[p] = 1; break;
      default: cls[p] = 13;
    }
    n_cls[p][cls[p]]++;
    if (cls[p] != cls_prev[p]) { ev("state", -1, p, "", 0, CLS[cls[p]], 0); cls_prev[p] = cls[p]; }
    accocc[p] = 0;
  }
  for (int i = 0; i < R; i++) accocc[(mode && i >= H) ? 1 : 0] += rows_live[i];
  int occ = 0;
  for (int h = 0; h < 2; h++) for (int c = 0; c < NCX; c++) { occ += (clA[h][c] != 0 || useA(h, c)); occ += (clB[h][c] != 0 || useB(h, c)); }
  bool wv0 = wave[0] && !(p_en & 1), wv1 = wave[1] && !((p_en >> 1) & 1);
  int nflag = ((int)((gapc[0] != 0 || gapc[1] != 0) && !L) << 12) | ((dact[1] == A_WAITCTX) << 11) | ((dact[0] == A_WAITCTX) << 10) | (((p_pend >> 1) & 1) << 9) | ((p_pend & 1) << 8) | (wv1 << 7) | (wv0 << 6) |
              ((t->p_want == 3) << 5) | (((cur.stall >> 1) & 1) << 4) | ((cur.stall & 1) << 3) | ((!dn_rdy()) << 2) | ((f_level == F) << 1) | (int)L;
  for (int b = 0; b < 13; b++) if ((nflag >> b) & 1) n_flag[b]++;
  n_L += L; n_C += Cc; n_D += Dd; n_W += Wb; n_LC += (L && Cc); n_CD += (Cc && Dd); n_LCD += (L && Cc && Dd); n_LD += (L && Dd);
  for (int p = 0; p < 2; p++) {
    bool Lp = cyc_L[p], Cp = macs_now[p] > 0, Dp = fired[p];
    n_Cp[p] += Cp; n_Dp[p] += Dp; n_CDp[p] += (Cp && Dp); n_Lp[p] += Lp; n_LCp[p] += (Lp && Cp); n_LCDp[p] += (Lp && Cp && Dp);
    n_CDx[p] += (Dp && xcomp); n_LCDx[p] += (Lp && Dp && xcomp);
    macs_tot[p] += macs_now[p]; acc_sum[p] += accocc[p]; if (accocc[p] > acc_max[p]) acc_max[p] = accocc[p];
  }
  if (macs_now[0] + macs_now[1] > mac_max) mac_max = macs_now[0] + macs_now[1];
  fifo_sum += f_level; if (f_level > fifo_max) fifo_max = f_level;
  op_sum += occ; if (occ > op_max) op_max = occ;
  if (o_prof != 0) {
    string mts; int aocc = 0, bocc = 0; char buf[64];
    rdy_rows[0] = rdy_rows[1] = 0;
    for (int i = 0; i < R; i++) if (rows_live[i] && rowtag[i] >= 0 && rowmacs[i] == j_k[rowtag[i]] * j_n[rowtag[i]]) rdy_rows[(mode && i >= H) ? 1 : 0]++;
    for (int q = 0; q < mt_n; q++) { std::snprintf(buf, sizeof buf, "%s%d:%d", q ? ";" : "", mt_id[q], mt_ct[q]); mts += buf; }
    for (int h = 0; h < 2; h++) for (int c = 0; c < NCX; c++) { aocc += (clA[h][c] != 0 || useA(h, c)); bocc += (clB[h][c] != 0 || useB(h, c)); }
    for (int p = 0; p < 2; p++) {
      cls2[p] = refine(cls[p], p); n_cls2[p][cls2[p]]++;
      if (rq_kind[p] != 0) { n_reqc[p][rq_kind[p]]++; n_reqb[p][rq_kind[p]] += rq_bytes[p]; }
      if (dact[p] == A_PORT) n_wport[p]++;
      if (dact[p] == A_GAP) n_wgap[p]++;
      if (wave[p] && !((p_en >> p) & 1)) n_frz[p]++;
      if (wave[p] && ((t->p_conf >> p) & 1)) n_frz_conf[p]++;
      if (cls2[p] == 4 || cls2[p] == 5 || cls2[p] >= 15) n_starve[p]++;
    }
    for (int p = 0; p < 2; p++) {
      for (int k = 1; k < 3; k++) { n_accb[p][k] += cyc_accb[p][k]; n_txn[p][k] += cyc_txn[p][k]; }
      n_wsrc[p] += (dact[p] == A_SRC); n_wrdy[p] += (dact[p] == A_RDY); n_wland[p] += (dact[p] == A_LAND);
    }
    for (int q = 0; q < NP; q++) { n_beats[q] += q_v[q]; n_pphys[q] += q_v[q] ? 2 * BWE : 0; n_ppay[q] += q_v[q] ? q_bytes[q] : 0; }
    for (int u = 0; u < NU; u++) n_stage[u] += G(t->b_pend, u, 1);
    n_ffull += (f_level == F); n_fempty += (f_level == 0); n_ov += (t->out_valid != 0); n_ovr += ((t->out_valid & t->out_ready) != 0); n_wbv += t->l0_valid; n_sinkr += dn_rdy();
    n_ctxfull += (dact[0] == A_WAITCTX || dact[1] == A_WAITCTX); n_ctxempty += (aocc + bocc == 0);
    std::fprintf(fcx, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",
                 cyc, (int)L, q_v[0] ? q_part[0] : -1, q_v[0] ? q_kind[0] : 0, q_v[0] ? q_ctx[0] : -1, q_v[0] ? q_tile[0] : -1, q_v[0] ? q_bytes[0] : 0, rq_kind[0], rq_bytes[0], rq_kind[1], rq_bytes[1],
                 (int)(gapc[0] == 0), dact[0], dact[1], aocc, bocc, (int)t->a_use, (int)t->b_use, p_pend, busy, p_en, cur.stall, (int)t->p_conf, macs_now[0], macs_now[1], mts.c_str(),
                 accocc[0], accocc[1], rdy_rows[0], rdy_rows[1], (int)t->p_want, (int)t->out_valid, (int)t->out_ready, fire_p, f_level, (int)(f_level == F), (int)(f_level == 0),
                 (int)t->l0_valid, (int)dn_rdy(), (int)Wb, ncomplete, cls2[0], cls2[1], (int)t->p_launch);
    if (o_prof >= 2) {
      int na = 0, nbr = 0, pay = 0;
      for (int w = 0; w < NAWW; w++) na += (int)G(t->wa_valid, w, 1);
      for (int w = 0; w < 2 * BWR; w++) nbr += (int)G(t->wb_valid, w, 1);
      for (int p = 0; p < 2; p++) for (int k = 1; k < 3; k++) pay += cyc_accb[p][k];
      bool q1 = (NP > 1) && q_v[1];
      std::fprintf(fcx, ",%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", 0, (int)q1, q1 ? q_part[1] : -1, q1 ? q_kind[1] : 0, q1 ? q_bytes[1] : 0, 0, cyc_phys, pay, na, nbr, (int)t->b_pend, 0, (int)(t->p_want == 3),
                   cyc_accb[0][1] + cyc_accb[0][2], cyc_accb[1][1] + cyc_accb[1][2]);
    }
    auto ready_of = [&](int base) { int v = 0; for (int l = 0; l < L0NWL; l++) v |= wrr(base + l) << l; return v; };
    auto valid_of = [&](int base) { int v = 0; for (int l = 0; l < L0NWL; l++) v |= wrv(base + l) << l; return v; };
    if (o_prof >= 3)
      std::fprintf(fcx, ",%llu,%llu,%llu,%llu,%llu,%llu,%d,%d,%d,%d,%d", (unsigned long long)G(t->b_rd, 0, L0NB), (unsigned long long)G(t->b_wr, 0, L0NB), (unsigned long long)G(t->b_conf, 0, L0NB),
                   (unsigned long long)G(t->rq_valid, 0, NP * L0NL), (unsigned long long)G(t->rq_grant, 0, NP * L0NL), (unsigned long long)G(t->rs_valid, 0, NP * L0NL),
                   (int)G(t->rd_slots, 0, L0TGW + 1), (NP > 1) ? (int)G(t->rd_slots, (NP - 1) * (L0TGW + 1), L0TGW + 1) : 0, (int)t->rd_stall, cur.d_valid, ((cur.bg_valid != 0) << 1) | (ready_of(BGX) != 0));
    if (o_prof >= 4)
      std::fprintf(fcx, ",%d,%d,%d,%d,%llu,%d,%d,%d,%d,%d", valid_of(0), ready_of(0) & valid_of(0), cur.bg_valid, ready_of(BGX) & cur.bg_valid, (unsigned long long)G(t->b_wwc, 0, L0NB), (int)t->wk_busy, (int)(t->l0_valid && !t->wk_ready), (int)t->wk_rc, (int)t->wk_cvalid,
                   ((dact[1] == A_DEP) << 1) | (dact[0] == A_DEP));
    if (o_prof >= 5) {
      int dmv = (DMA != 0) ? valid_of(DMX) : 0, dmr = (DMA != 0) ? ready_of(DMX) : 0;
      std::fprintf(fcx, ",%d,%d,%d,%d,%d,%d,%d,%lld,%d", dmv, dmr & dmv, cur.ds_count, (int)t->ds_take, (int)((dend - dsp > 0) && (cur.ds_count < o_dmalanes) && (cur.ds_count < dend - dsp)), (int)t->dm_busy,
                   (int)((dpush < ndo) && !t->dm_busy && !cur.dt_valid), res_bytes, ((dact[1] == A_DMA) << 1) | (dact[0] == A_DMA));
    }
    if (o_prof >= 6) {
      int gvv = (GVU != 0) ? valid_of(GVX) : 0, gvr = (GVU != 0) ? ready_of(GVX) : 0;
      std::fprintf(fcx, ",%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", (int)G(t->gq_valid, 0, L0NL), (int)G(t->gq_grant, 0, L0NL), gvv, gvr & gvv, (int)t->gv_busy, (int)t->gv_slots, (int)t->gv_stall, (int)t->gv_sdesc, (int)t->gv_sstep,
                   (int)t->gv_done, gpush - gcur, (int)t->gv_crit, wmaxage(), cur.ig_count, (int)t->ig_take, (int)t->ig_level, lk_uq, lk_cred);
    }
    std::fprintf(fcx, "\n");
  }
  if (o_cyc != 0) std::fprintf(fcy, "%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", cyc, cls[0], cls[1], macs_now[0], macs_now[1], L ? ldp : -1, fire_p, (int)Wb, f_level, accocc[0], accocc[1], occ, p_en & 1, (p_en >> 1) & 1, nflag);
  bd_observe();
  // ---------------- 4. the sequencer drives the next cycle
  nx = cur;
  bd_drive();
  if (agent_on) sa_step(); else sys_step();
  nx.d_valid = 0; nx.wd_valid = 0; rq_kind[0] = rq_kind[1] = 0; rq_bytes[0] = rq_bytes[1] = 0; cyc_phys = 0;
  for (int h = 0; h < 2; h++) for (int c = 0; c < 2; c++) { grA[h][c] = false; grB[h][c] = false; }
  for (int q = 0; q < 2; q++) {
    po[q] = -1; q_v[q] = false; cyc_L[q] = false;
    for (int k = 0; k < 3; k++) { cyc_accb[q][k] = 0; cyc_txn[q][k] = 0; }
    if (gapc[q] > 0) gapc[q]--;
    if (bland[q] > 0) bland[q]--;
    for (int c = 0; c < 2; c++) if (plc[q][c] > 0) { plc[q][c]--; if (plc[q][c] == 0) { cB[q][c] = plk[q][c]; ldB[q][c] = -1; } }
  }
  if (o_wrmb != 0) {                             // background writer: up to +wrlanes words per cycle, into its own region of L0
    int g = (o_wrgroup != 0) ? o_wrgroup : L0NB, outs = 0;
    wcredit += o_wrmb;
    for (int l = 0; l < L0NWL; l++) if (((cur.bg_valid >> l) & 1) && wrr(BGX + l)) { nx.bg_valid &= ~(1 << l); bgv[l] = 0; if (wr_left > 0) wr_left--; }
    if (wr_left == 0 && wcredit >= (ll)1000 * L0WB * o_wrburst) { wr_left = o_wrburst; wcredit -= (ll)1000 * L0WB * o_wrburst; }
    for (int l = 0; l < L0NWL; l++) outs += bgv[l];
    for (int it = 0; it < o_wrlanes; it++) {
      if (wr_left - outs <= 0) break;
      uint32_t wt = nxt(nxt(wrnd));
      int n = (o_wrmode == 0) ? wr_n : (int)((wt >> 4) & 0xFFFFF);
      int bank = o_wrboff + (n % g), ix = o_wrbase + ((n / g) % o_wrspan), ln = -1;
      if (L0WFIX != 0) ln = bank % L0NWL;
      else for (int l = o_wrlanes - 1; l >= 0; l--) if (!bgv[l]) ln = l;
      if (ln < 0 || bgv[ln] != 0) break;
      wrnd = wt;
      nx.bg_valid |= (1 << ln); bgv[ln] = 1; outs++; bg_n[ln] = wr_n; bg_cyc[ln] = cyc + 1; bg_wait[ln] = 0;
      nx.bg_addr[ln] = (L0MAP == 0) ? (ix * L0NB + bank) : (bank * L0DEPTH + ix);
      for (int m = 0; m < L0WB; m++) nx.bg_data[ln].b[m] = (uint8_t)(wrnd >> ((m % 4) * 5)) ^ (uint8_t)(m * 37 + wr_n);
      nx.bg_mask[ln] = (o_wrmask != 0) ? (uint64_t)((wrnd & 0xFFFF) | 1) & ((L0MKW >= 64) ? ~0ull : ((1ull << L0MKW) - 1)) : ((L0MKW >= 64) ? ~0ull : ((1ull << L0MKW) - 1));
      wr_n++;
    }
  }
  if (DMA != 0) {                                // the DMA sequencer: hand over the next transfer when its region is free, feed the source stream at the link rate
    if (o_dmaper == 0) dcredit += o_dmamb; else if ((cyc % o_dmaper) < o_dmaon) dcredit += (ll)o_dmamb * o_dmaper / o_dmaon;
    if (dcredit > (ll)1000 * o_dmacap) dcredit = (ll)1000 * o_dmacap;
    if (ncomplete < nj || cyc <= last_cyc) { if (dcredit > dq_max) dq_max = dcredit; dq_sum += dcredit; }
    if (cur.dt_valid && !t->dt_ready) err("cycle %d: DMA descriptor driven into a full queue", cyc);
    if (cur.it_valid && (!t->it_ready || t->it_err)) err("cycle %d: DMA-IN descriptor not accepted (ready %d, refusal code %d)", cyc, (int)t->it_ready, (int)t->it_code);
    if (DMAC != 0 && t->ic_valid) { if ((int)t->ic_id != (v3_in_n & 255) || t->ic_status != 0) err("cycle %d: outcome of a DMA-IN descriptor (identifier %d, status %d) not as expected", cyc, (int)t->ic_id, (int)t->ic_status); v3_in_n++; }
    dt_prev = cur.dt_valid || cur.it_valid; nx.dt_valid = false; nx.it_valid = false;
    bool elig = (dpush < ndo) && (dob[dpush].pre < 0 || acc_t[dob[dpush].pre]);
    if (elig && sys_on && dob[dpush].sys >= 0 && sob[dob[dpush].sys].done < 0) { elig = false; xs_dm_wait++; }      // its operand words are not in the L1 yet (the refill is not acknowledged)
    if (elig && !own_st(dob[dpush].rg, 2)) { elig = false; own_w_dma++; }      // PE-1.5d: its operand arena is not sealed yet
    if (elig && dob[dpush].elig < 0) dob[dpush].elig = cyc;
    if (dpush < ndo && !elig && !t->dm_busy) n_dm_noreg++;
    if (elig && ((DMAC != 0) ? t->it_ready : t->dt_ready) && !dt_prev && (DMAC != 0 || !o_l1on || t->l1_rq_ready)) {
      DO& o = dob[dpush];
      if (DMAC != 0) { nx.it_valid = true; nx.it_l1 = (o.l1p >= 0) ? (int)o.l1p : o_l1src + o.off * L0WB; nx.it_id = dpush & 255; nx.it_tok = tok(own_on ? o.rg : -1); }      // version 3: the descriptor names its L1 source; the controller issues the read request
      else if (o_l1on) { nx.rq_valid = true; nx.rq_addr = o_l1src + o.off * L0WB; nx.rq_words = o.words; } int sk = slot_kind[o.slot], sb = slot_blk[o.slot];
      if (sb >= 0) {
        for (int p = 0; p < 2; p++) if (dstate[p] == D_LOAD && ((sk == 0 && dlda[p] && j_a[dj[p]] == sb && (sst[p][0] != S_DONE || sst[p][1] != S_DONE || sout[p][0] + sout[p][1] != 0)) ||
                                                                 (sk == 1 && dldb[p] && j_b[dj[p]] == sb && (sst[p][2] != S_DONE || sout[p][2] != 0))))
          err("cycle %d: DMA transfer %d overwrites operand block %s%d while tile %d is reading it", cyc, dpush, (sk == 0) ? "A" : "B", sb, dj[p]);
        if (sk == 0) resA[sb] = 0; else resB[sb] = 0;
        res_bytes -= o.words * L0WB;
      }
      slot_kind[o.slot] = o.kind; slot_blk[o.slot] = o.blk;
      nx.dt_valid = (DMAC == 0); nx.dt_base = o.base & ((1 << L0AWD) - 1); nx.dt_words = o.words; nx.dt_glg = o.glg; nx.dt_g0 = o.g0;
      for (int i = 0; i < o.words; i++) {
        int a = gphys(o.base + i, o.glg, o.g0);
        if (dexp.count(a)) err("cycle %d: DMA transfer %d overlaps a transfer in progress at word %d", cyc, dpush, a);
        dexp[a] = ddw[o.off + i]; l0img[a] = ddw[o.off + i];
      }
      o.rem = o.words; o.push = cyc + 1; dend = o.off + o.words;
      ev("dma_start", -1, 0, (o.kind == 0) ? "A" : "B", o.blk, "", o.words * L0WB);
      dpush++;
      while (dpush < ndo && dob[dpush].init != 0) dpush++;
    }
    if (INGQ != 0 && !o_l1on) {                  // the sender's side of the physical interface in the next cycle (with the L1 model: the model is the sender)
      int rem = dwtot - lk_sent, off = 0;
      bool on = (o_lkper == 0) || ((cyc % o_lkper) < o_lkon);
      if (o_lkmode == 3) {
        lk_ret[0] = (int)t->ds_take;
        lk_cred += lk_ret[o_lkcl];
        for (int i = 63; i > 0; i--) lk_ret[i] = lk_ret[i - 1];
        int p = on ? o_lkburst : 0;
        if (p > dwtot - lk_prod) p = dwtot - lk_prod;
        if (p > o_lkuq - lk_uq) { n_lk_pstall++; p = o_lkuq - lk_uq; }
        lk_uq += p; lk_prod += p; if (lk_uq > lk_uq_max) lk_uq_max = lk_uq;
        off = (lk_uq < o_lkpw) ? lk_uq : o_lkpw;
        if (off > lk_cred) { n_lk_cstarve++; off = lk_cred; }
      } else if (o_lkmode == 4) {                // PE-1.2: the gated sender, contract-legal: available `on` of every `period` cycles, and an offer is HELD until taken (CT4)
        int held = cur.ig_count - (int)t->ig_take; if (held < 0) held = 0;
        off = on ? ((rem < o_lkpw) ? rem : o_lkpw) : 0;
        if (off < held) { off = held; ing_bp_hold++; }
      } else off = (o_lkmode == 2 && !on) ? 0 : ((rem < o_lkpw) ? rem : o_lkpw);
      if (o_lkover != 0 && rem > off) off = (rem < INGNI) ? rem : INGNI;
      nx.ig_count = off & ((1 << IGW) - 1); nx.ig_base = lk_sent;
    }
    int avail = dend - dsp, c = (avail < o_dmalanes) ? avail : o_dmalanes;
    if ((ll)c * 1000 * L0WB > dcredit) {
      if (dcur < ndo && dob[dcur].push >= 0) { n_dm_lim++; dob[dcur].lim++; }
      c = (int)(dcredit / ((ll)1000 * L0WB)); if (c < 0) c = 0;
    }
    nx.ds_count = c & ((1 << DCW) - 1); nx.ds_base = dsp;
  }
  if (GVU != 0) {                                // the vector-unit sequencer: hand over the next operation when its precondition holds
    int o = gpush % ((ngo > 0) ? ngo : 1);
    bool more = (g_loop != 0) ? (ncomplete < nj) : (gpush < ngo);
    bool elig = more && ngo > 0 && (gop[o].pre < 0 || complete[gop[o].pre]) && (cyc >= gop[o].at);
    if (elig && gop[o].elig < 0) gop[o].elig = cyc;
    gt_prev = cur.gt_valid; nx.gt_valid = false;
    if (elig && t->gt_ready && !gt_prev && (gpush - gcur) < 2) {
      GO& g = gop[o];
      nx.gt_crit = g.crit & 1; n_crit_ops += g.crit;
      nx.gt_valid = true; nx.gt_op = g.op & 15; nx.gt_base[0] = g.s0 & ((1 << L0AWD) - 1); nx.gt_base[1] = g.s1 & ((1 << L0AWD) - 1); nx.gt_base[2] = g.d & ((1 << L0AWD) - 1); nx.gt_words = g.words;
      for (int s = 0; s < 3; s++) { nx.gt_glg[s] = g.glg[s] & 15; nx.gt_g0[s] = g.g0[s] & 255; }
      g.push = cyc + 1;
      ev("gvu_start", g.pre, 0, "", gpush, "", g.words * L0WB);
      if (gcur == gpush) gv_begin(o);
      gpush++;
    }
  }
  {
    bool adv = true; int nxt_seg = 1 << 30;
    for (int p = 0; p < 2; p++) {
      if (!(dstate[p] == D_NEXT || dstate[p] == D_DONE)) adv = false;
      else if (dpos[p] < pc[p]) {
        if (j_seg[pl[p][dpos[p]]] <= seg_cur) adv = false;
        if (j_seg[pl[p][dpos[p]]] < nxt_seg) nxt_seg = j_seg[pl[p][dpos[p]]];
      }
    }
    if (adv && nxt_seg != (1 << 30)) seg_cur = nxt_seg;
  }
  int o0 = oldest(0), o1 = oldest(1);
  int p0 = (o_ldpol == 0) ? (ldrr ? 1 : 0) : (o_ldpol == 1) ? 0 : (o_ldpol == 3 && o0 != o1) ? ((o0 < o1) ? 0 : 1) : (ldown >= 0) ? ldown : (1 - ldlast);
  for (int s = 0; s < 2; s++) {
    int p = s ? (1 - p0) : p0, guard = 0; bool again = true;
    while (again && guard < 8) { again = seq_step(p); guard++; }
  }
  if (cyc_L[0] || cyc_L[1]) ldrr = !ldrr;
  rnd = nxt(nxt(nxt(rnd)));
  nx.stall = (o_stall != 0) ? (((((rnd >> 9) & (rnd >> 13)) & 1) << 1) | (((rnd >> 17) & (rnd >> 21)) & 1)) : 0;
  if (cyc > o_maxcyc) { std::printf("ERROR: timeout at cycle %d (%d of %d tiles complete)\n", cyc, ncomplete, nj); errors++; running = false; fin_req = true; }
  else if (ncomplete == nj && edone == neo && sys_all_done() && !t->do_busy && !cur.ot_valid && busy == 0 && f_level == 0 && !t->l0_valid && !t->wk_busy && (GVU == 0 || (!t->gv_busy && !cur.gt_valid && gcur == gpush && (g_loop != 0 || gpush == ngo)))) { running = false; fin_req = true; }
}

void Bench::finish_run() {
  // every bank word against the image (preload + accepted writes), read through the backdoor
  for (int a = 0; a < NWORDS; a++) { t->bd_addr = a; t->eval(); if (!getw(t->bd_rdata, 0, L0WB).eq(l0img[a], L0WB)) l0_mis++; }
  if (!outpfx.empty()) {                         // final memory contents, one word per line: for the comparison with the SV bench and with the reference model
    FILE* f = std::fopen((outpfx + ".l0final").c_str(), "w");
    for (int a = 0; a < NWORDS; a++) { t->bd_addr = a; t->eval(); Word w = getw(t->bd_rdata, 0, L0WB); std::fprintf(f, "%d ", a); for (int b = L0WB - 1; b >= 0; b--) std::fprintf(f, "%02x", w.b[b]); std::fprintf(f, "\n"); }
    std::fclose(f);
  }
  if (l0_mis != 0) { errors++; std::printf("ERROR: %d L0 words differ from the expected contents\n", l0_mis); }
  for (int q = 0; q < NP; q++) if (bq_r[q] != bq_w[q]) { errors++; std::printf("ERROR: port %d: %d descriptors without a beat\n", q, bq_w[q] - bq_r[q]); }
  if (DMA != 0 && INGQ != 0 && (lk_sent != dwtot || (int)t->ig_level != 0)) { errors++; std::printf("ERROR: link: %d of %d words accepted, %d left in the ingress buffer\n", lk_sent, dwtot, (int)t->ig_level); }
  if (DMA != 0 && (dcur != ndo || !dexp.empty() || t->dm_busy)) { errors++; std::printf("ERROR: DMA: %d of %d transfers done, %zu words not written\n", dcur, ndo, dexp.size()); }
  if (GVU != 0 && (gcur != gpush || g_open || t->gv_busy || (g_loop == 0 && gcur != ngo))) { errors++; std::printf("ERROR: vector-unit client: %d of %d operations done (%d handed over)\n", gcur, ngo, gpush); }
  if (n_wk_words != n_wk_exp || wrow_tg >= 0) { errors++; std::printf("ERROR: result writer: %lld words written, %lld expected; a row left: %d\n", n_wk_words, n_wk_exp, (int)(wrow_tg >= 0)); }
  if (ndone != ncomplete && nresets == 0) { errors++; std::printf("ERROR: %d done pulses for %d tiles\n", ndone, ncomplete); }
  for (int x = 0; x < nj; x++) if (!complete[x] || rows_wb[x] != j_m[x]) { errors++; if (errors < 20) std::printf("ERROR: tile %d incomplete (%d rows)\n", x, rows_wb[x]); }
#define CNT(name, v) do { if (!quiet) std::printf("CNT %s %lld\n", name, (ll)(v)); } while (0)
#define CNTF(v, ...) do { char nm_[96]; std::snprintf(nm_, sizeof nm_, __VA_ARGS__); CNT(nm_, v); } while (0)
  CNT("cycles", last_cyc); CNT("tiles", ncomplete); CNT("resets", nresets);
  for (int p = 0; p < 2; p++) {
    for (int c = 0; c < 14; c++) CNTF(n_cls[p][c], "cls_p%d_%s", p, CLS[c]);
    CNTF(macs_tot[p], "macs_p%d", p); CNTF(n_Cp[p], "compute_cycles_p%d", p); CNTF(n_Dp[p], "drain_cycles_p%d", p); CNTF(n_CDp[p], "compute_drain_cycles_p%d", p);
    CNTF(n_Lp[p], "load_cycles_p%d", p); CNTF(n_LCp[p], "load_compute_cycles_p%d", p); CNTF(n_LCDp[p], "load_compute_drain_cycles_p%d", p);
    CNTF(n_CDx[p], "next_tile_compute_drain_cycles_p%d", p); CNTF(n_LCDx[p], "next_tile_load_compute_drain_cycles_p%d", p);
    CNTF(acc_sum[p], "acc_rows_sum_p%d", p); CNTF(acc_max[p], "acc_rows_max_p%d", p);
  }
  for (int b = 0; b < 13; b++) CNTF(n_flag[b], "flag_%s", FLG[b]);
  CNT("load_cycles", n_L); CNT("compute_cycles", n_C); CNT("drain_cycles", n_D); CNT("writeback_cycles", n_W); CNT("load_compute_cycles", n_LC); CNT("compute_drain_cycles", n_CD);
  CNT("load_drain_cycles", n_LD); CNT("load_compute_drain_cycles", n_LCD); CNT("mac_cells_max", mac_max); CNT("fifo_level_sum", fifo_sum); CNT("fifo_level_max", fifo_max);
  CNT("operand_ctx_sum", op_sum); CNT("operand_ctx_max", op_max); CNT("bytes_loaded", by_ld); CNT("bytes_reused", by_reuse); CNT("bytes_acc_drained", by_acc); CNT("bytes_result", by_res);
  CNT("bytes_load_peak", by_ld_peak); CNT("bytes_result_peak", by_res_peak); CNT("sim_cycles", cyc);
  if (o_prof != 0) {
    for (int p = 0; p < 2; p++) {
      for (int c = 0; c < ((o_prof >= 5) ? 19 : (o_prof >= 3) ? 18 : (o_prof == 2) ? 17 : 15); c++) CNTF(n_cls2[p][c], "cls2_p%d_%s", p, CLS2[c]);
      for (int k = 1; k < 3; k++) {
        const char* ab = (k == 1) ? "A" : "B";
        CNTF(n_reqc[p][k], "req_cycles_p%d_%s", p, ab); CNTF(n_reqb[p][k], "req_bytes_p%d_%s", p, ab); CNTF(n_accb[p][k], "acc_bytes_p%d_%s", p, ab); CNTF(n_txn[p][k], "txn_p%d_%s", p, ab);
      }
      CNTF(n_wport[p], "wait_port_cycles_p%d", p); CNTF(n_wgap[p], "wait_gap_cycles_p%d", p); CNTF(n_frz[p], "frozen_cycles_p%d", p); CNTF(n_frz_conf[p], "frozen_row_conflict_cycles_p%d", p);
      CNTF(n_starve[p], "operand_starved_cycles_p%d", p);
    }
    CNT("fifo_full_cycles", n_ffull); CNT("fifo_empty_cycles", n_fempty); CNT("drain_valid_cycles", n_ov); CNT("drain_fire_cycles", n_ovr); CNT("writeback_valid_cycles", n_wbv);
    CNT("sink_ready_cycles", n_sinkr); CNT("operand_ctx_wait_cycles", n_ctxfull); CNT("operand_ctx_empty_cycles", n_ctxempty); CNT("transactions", txn_id);
    if (o_prof >= 2) {
      for (int q = 0; q < 2; q++) {
        CNTF(n_beats[q], "port%d_beats", q); CNTF(n_pphys[q], "port%d_physical_bytes", q); CNTF(n_ppay[q], "port%d_payload_bytes", q); CNTF(n_phold[q], "port%d_hold_cycles", q);
        CNTF(n_stage[q], "staging%d_busy_cycles", q); CNTF(n_wsrc[q], "wait_source_cycles_p%d", q); CNTF(n_wrdy[q], "wait_feeder_cycles_p%d", q); CNTF(n_wland[q], "wait_landing_cycles_p%d", q);
      }
      if (o_prof >= 3) {
        for (int b = 0; b < L0NB; b++) { CNTF(n_bank_rd[b], "l0_bank%d_reads", b); CNTF(n_bank_wr[b], "l0_bank%d_writes", b); CNTF(n_bank_conf[b], "l0_bank%d_conflict_cycles", b); }
        for (int q = 0; q < 2; q++) {
          CNTF(n_rd_stall[q], "l0_reader%d_stall_cycles", q); CNTF(n_rd_slots[q], "l0_reader%d_slots_sum", q); CNTF(rd_slots_max[q], "l0_reader%d_slots_max", q);
          CNTF(n_desc[q], "l0_reader%d_descriptors", q); CNTF(n_wl0[q], "wait_l0_cycles_p%d", q);
        }
        CNT("l0_write_words", n_wr_words); CNT("l0_write_wait_cycles", n_wr_wait); CNT("l0_write_bytes", n_wr_words * L0WB); CNT("l0_image_mismatches", l0_mis);
        for (int c = 0; c < L0NWC; c++) { CNTF(ww_max[c], "wwait_c%d_max", c); CNTF(n_ww_sum[c], "wwait_c%d_sum", c); for (int k = 0; k < 9; k++) CNTF(n_ww_hist[c][k], "wwait_c%d_h%d", c, k); }
        if (o_prof >= 4) {
          CNT("wbk_rows", n_wk_rows); CNT("wbk_words", n_wk_words); CNT("wbk_payload_bytes", n_wk_pay); CNT("wbk_physical_bytes", n_wk_words * L0WB); CNT("wbk_lane_wait_cycles", n_wk_wait);
          CNT("wbk_busy_cycles", n_wk_busy); CNT("wbk_blocked_cycles", n_wk_blk); CNT("wbk_result_path_hold_cycles", n_wk_hold); CNT("wbk_row_wait_max", wk_wait_max); CNT("wbk_lanes", L0NWL);
          CNT("bg_payload_bytes", n_bg_pay); CNT("write_transactions", wtx_id);
          for (int b = 0; b < L0NB; b++) CNTF(n_bank_ww[b], "l0_bank%d_ww_conflict_cycles", b);
          for (int p = 0; p < 2; p++) CNTF(n_wdep[p], "wait_dependency_cycles_p%d", p);
          for (int p = 0; p < 2; p++) CNTF(n_cvw[p], "wait_converter_slot_cycles_p%d", p);
        }
        if (o_prof >= 5) {
          CNT("dma_transfers", n_dm_ops); CNT("dma_words", n_dm_words); CNT("dma_physical_bytes", n_dm_words * L0WB); CNT("dma_payload_bytes", n_dm_pay); CNT("dma_lane_wait_cycles", n_dm_wait);
          CNT("dma_link_limited_cycles", n_dm_lim); CNT("dma_no_region_cycles", n_dm_noreg); CNT("dma_busy_cycles", n_dm_busy); CNT("dma_words_taken", n_dm_take); CNT("dma_scheduled_transfers", ndo);
          CNT("dma_initial_resident_bytes", res_init); CNT("resident_bytes_sum", res_sum); CNT("resident_bytes_max", res_max);
          for (int p = 0; p < 2; p++) CNTF(n_wdma[p], "wait_dma_cycles_p%d", p);
          CNT("dma_ingress_millibytes_max", dq_max); CNT("dma_ingress_millibytes_sum", dq_sum);
          CNT("link_words_offered", n_lk_off); CNT("link_words_accepted", n_lk_acc); CNT("ingress_full_cycles", n_lk_full); CNT("ingress_empty_cycles", n_lk_empty); CNT("link_backpressure_cycles", n_lk_bp);
          CNT("link_credit_starved_cycles", n_lk_cstarve); CNT("upstream_production_stalled_cycles", n_lk_pstall); CNT("ingress_level_sum", n_lk_lvl); CNT("ingress_level_max", lk_lvl_max);
          CNT("upstream_queue_max", lk_uq_max); CNT("dma_busy_ingress_empty_cycles", n_lk_starve); CNT("link_words_sent", lk_sent);
          for (int k = 0; k < 6; k++) CNTF(n_lk_hist[k], "ingress_level_h%d", k);
        }
      }
      if (o_prof >= 6) {
        CNT("gvu_operations", n_gv_ops); CNT("gvu_words_read", n_gv_rd); CNT("gvu_words_written", n_gv_wr); CNT("gvu_read_bytes", n_gv_rd * L0WB); CNT("gvu_write_bytes", n_gv_wr * L0WB);
        CNT("gvu_read_lane_wait_cycles", n_gv_rwait); CNT("gvu_write_lane_wait_cycles", n_gv_wwait); CNT("gvu_busy_cycles", n_gv_busy); CNT("gvu_descriptors", n_gv_desc); CNT("gvu_steps", n_gv_step);
        CNT("gvu_reader_stall_cycles", n_gv_stall); CNT("gvu_reader_slots_sum", n_gv_slots); CNT("gvu_latency_sum", n_gv_lat); CNT("gvu_latency_max", gv_lat_max); CNT("gvu_last_done_cycle", gv_last);
        CNT("gvu_listed_operations", ngo); CNT("gvu_backlog_sum", n_gv_back); CNT("same_cycle_read_write_hazards", n_hazard);
        for (int b = 0; b < L0NB; b++) { CNTF(n_gv_brd[b], "gvu_bank%d_reads", b); CNTF(n_gv_bwr[b], "gvu_bank%d_writes", b); }
        for (int p = 0; p < 2; p++) CNTF(n_wgv[p], "wait_gvu_cycles_p%d", p);
        CNT("gvu_critical_operations", n_crit_ops);
      }
      CNT("a_buffer_writes", n_awr); CNT("b_buffer_rows_written", n_brow);
    }
    std::fclose(ftx); std::fclose(fcx); if (fwx) std::fclose(fwx); if (fdx) std::fclose(fdx); if (fgx) std::fclose(fgx);
  }
  bd_finish();
  std::printf("pe_sim: config %s R=%d C=%d KMAX=%d: %d tiles, %d cycles, %d errors\n", P::CONFIG_NAME, R, C, KMAX, ncomplete, last_cyc, errors);
  if (DMAC != 0) {      // contract version 3: every accepted descriptor had its outcome; the link never aborted in a workload run
    if (v3_in_n != dcur) err("contract version 3: %d DMA-IN outcomes for %d completed descriptors", v3_in_n, dcur);
    if (!v3_out_ids.empty()) err("contract version 3: %d read-out descriptors without an outcome", (int)v3_out_ids.size());
    if (t->lk_error || t->lk_aborts) err("contract version 3: link error %d, aborts %d", (int)t->lk_error, (int)t->lk_aborts);
    std::printf("V3 dma_in_outcomes %d\nV3 dma_out_outcomes %d\nV3 link_aborts %d\nV3 link_error %d\n", v3_in_n, v3_out_n, (int)t->lk_aborts, (int)t->lk_error);
  }
  std::printf("RESULT: %s\n", (errors == 0 && ncomplete == nj && nj > 0) ? "PASS" : "FAIL");
  std::fclose(fev); if (fcy) std::fclose(fcy);
}

// ---------------------------------------------------------------- workload (docs/06_workload_format.md)
void Bench::load(const Json& w, const Opts& o) {
  if (w.at("format").s() != "aix-pe-workload" || w.at("version").i() != 1) fatal("workload: format aix-pe-workload version 1 expected");
  const Json& hw = w.at("hardware");            // the workload names the hardware it was made for; it must be the hardware this executable was built from
  const std::pair<const char*, int> chk[] = {{"R", R}, {"C", C}, {"KMAX", KMAX}, {"F", F}, {"NC", NC}, {"NP", NP}, {"BW", P::BW}, {"PF", PF}, {"BWR", BWR}, {"TOPO", TOPO}, {"DENSE", DENSE}, {"L0NB", L0NB}, {"L0WB", L0WB},
    {"L0DEPTH", L0DEPTH}, {"L0RLAT", L0RLAT}, {"L0TP", L0TP}, {"L0MAP", L0MAP}, {"L0RB", L0RB}, {"L0ARB", L0ARB}, {"L0ACC", L0ACC}, {"L0FIX", L0FIX}, {"L0MASKG", L0MASKG}, {"L0RDW", L0RDW}, {"NCB", NCB}, {"CARB", CARB},
    {"DMA", DMA}, {"GVU", GVU}, {"L0RARB", L0RARB}, {"L0RBND", L0RBND}, {"INGQ", INGQ}, {"INGNI", INGNI}, {"INGORG", INGORG}, {"L0WBND", L0WBND}, {"L0WARB", L0WARB}, {"L0WFIX", L0WFIX},
    {"L0RX", L0RX}, {"L0RPOL", L0RPOL}, {"DMAO", DMAO}, {"DOISS", DOISS}, {"DONL", DONL}, {"DORW", DORW}, {"DOEGQ", DOEGQ}, {"DONO", DONO}, {"DMADQ", DMADQ}, {"DODQ", DODQ}, {"DOCQ", DOCQ},
    {"L1", L1}, {"L1NB", L1NB}, {"L1DEPTH", L1DEPTH}, {"L1MASKG", L1MASKG}, {"L1TP", L1TP}, {"L1RLAT", L1RLAT}, {"L1NP", L1NP}, {"L1NLR", L1NLR}, {"L1NLW", L1NLW}, {"L1RQ", L1RQ}, {"L1WQ", L1WQ}, {"L1RB", L1RB}, {"L1WF", L1WF},
    {"L1POL", L1POL}, {"L1BND", L1BND}, {"L1CV", L1CV}, {"L1ORG", L1ORG}, {"DMAC", DMAC}, {"DIDQ", DIDQ}, {"DIOQ", DIOQ},
    {"L1CFGV", L1CFGV}, {"L1OWN", L1OWN}, {"L1OWNR", L1OWNR}, {"L1OWNGW", L1OWNGW}, {"DOBYP", DOBYP}, {"L1OWNPR", L1OWNPR}, {"L1OWNRC", L1OWNRC}, {"L1OWNRB", L1OWNRB},
    {"SYSA", SYSA}, {"SAOPQ", SAOPQ}, {"SARSQ", SARSQ}, {"SAFW", SAFW}, {"SAFR", SAFR}, {"SACR", SACR}, {"SACRM", SACRM}, {"SARSRR", SARSRR}};      // PE-1.5d: optional; a workload that does not name them wants the defaults
  for (auto& c : chk) if (hw.has(c.first) && hw.at(c.first).i() != c.second) { std::printf("ERROR: workload wants %s = %lld, this executable was built with %d (config %s)\n", c.first, hw.at(c.first).i(), c.second, P::CONFIG_NAME); fatal("hardware mismatch"); }
  for (auto& kv : hw.obj) { bool known = false; for (auto& c : chk) known |= (kv.first == c.first); if (!known) { std::printf("ERROR: workload hardware parameter %s is not known to the harness\n", kv.first.c_str()); fatal("hardware mismatch"); } }
  static const char* refused[] = {"srcmb", "srclat", "srcp", "ldskip", "uncon", "sinkmode", "sinkn", "sinkp", "rst"};
  for (const char* k : refused) if (o.get(k, 0) != 0 && !(string(k) == "srcp" && o.get(k, 16) >= 16) && string(k) != "sinkn" && string(k) != "sinkp") { std::printf("ERROR: option %s belongs to the ideal source / sink of the SV bench\n", k); fatal("unsupported option"); }
  o_ldgap = o.get("ldgap", 0); o_seed = o.get("seed", 1); o_stall = o.get("stall", 0); o_cyc = o.get("cyc", 0); o_maxcyc = o.get("maxcyc", 20000000); o_ldpol = o.get("ldpol", 2); o_prof = o.get("prof", 0); o_ldord = o.get("ldord", 0);
  o_wrmb = o.get("wrmb", 0); o_wrmode = o.get("wrmode", 0); o_wrburst = o.get("wrburst", 1); o_wrboff = o.get("wrboff", 0); o_wrgroup = o.get("wrgroup", 0); o_wrbase = o.get("wrbase", 0); o_wrspan = o.get("wrspan", 1); o_wrmask = o.get("wrmask", 0);
  o_resglg = o.get("resglg", clog2c(L0NB)); o_resg0 = o.get("resg0", 0); o_dmamb = o.get("dmamb", 0); o_dmalanes = o.get("dmalanes", 1); o_dmacap = o.get("dmacap", L0NWL * L0WB);
  if (DMA != 0 && (o_dmalanes > L0NWL || o_dmalanes < 1)) fatal("unsupported DMA configuration");
  o_lkmode = o.get("lkmode", 1); o_lkpw = o.get("lkpw", 4); o_lkper = o.get("lkper", 64); o_lkon = o.get("lkon", 16); o_lkburst = o.get("lkburst", 4); o_lkuq = o.get("lkuq", 64); o_lkcl = o.get("lkcl", 0); o_lkover = o.get("lkover", 0); o_lkcred = o.get("lkcred", INGQ); lk_cred = o_lkcred;      // lkcred: the credits of a credit sender = the capacity it may count on (a framed buffer guarantees fewer words than it has slots)
  if (INGQ != 0 && (o_lkpw < 1 || o_lkpw > INGNI || o_lkcl > 62 || INGQ < L0NWL)) fatal("unsupported link configuration");
  o_prw = o.get("prw", 0); o_pdm = o.get("pdm", 1); o_pgc = o.get("pgc", 2); o_pgi = o.get("pgi", 2); o_wurg = o.get("wurg", (F + 1) / 2); o_dmaper = o.get("dmaper", 0); o_dmaon = o.get("dmaon", 1);
  o_gvuvl = o.get("gvuvl", 1); o_gvugap = o.get("gvugap", 0);
  if (GVU != 0 && (o_gvuvl < 1 || o_gvuvl > L0NL || o_gvuvl > L0NWL)) fatal("unsupported vector-unit client configuration");
  o_cvpol = o.get("cvpol", 0); o_cvgap = o.get("cvgap", 0); o_wrlanes = o.get("wrlanes", 1); o_resbf = o.get("resbf", 0);
  if (o_wrlanes > L0NWL) fatal("unsupported write configuration");
  if (BWE < C || (BWE / C < BWR) || (KMAX % AWE) != 0 || (BWR > PF) || NP != ((TOPO == 0) ? 1 : 2) || PF != BWR) fatal("unsupported feeder configuration");
  rnd = 0x9E3779B9u ^ (uint32_t)o_seed;
  // operands, tiles, expected rows
  auto hex16 = [](const string& s, size_t i) { return (uint16_t)std::strtoul(s.substr(4 * i, 4).c_str(), nullptr, 16); };
  auto hex32 = [](const string& s, size_t i) { return (uint32_t)std::strtoul(s.substr(8 * i, 8).c_str(), nullptr, 16); };
  for (int kind = 0; kind < 2; kind++) {
    const Json& a = w.at("operands").at(kind ? "B" : "A"); auto& dst = kind ? opB : opA;
    for (size_t i = 0; i < a.size(); i++) {
      size_t id = a[i].at("id").i(); const string& d = a[i].at("data").s();
      if (dst.size() <= id) dst.resize(id + 1);
      dst[id].resize(d.size() / 4); for (size_t e = 0; e < d.size() / 4; e++) dst[id][e] = hex16(d, e);
    }
  }
  NOP = (int)std::max(opA.size(), opB.size());
  const Json& tl = w.at("tiles"); nj = (int)tl.size();
  auto rs = [&](vector<int>& v, int n, int x) { v.assign(n, x); };
  rs(j_seg, nj, 0); rs(j_part, nj, 0); rs(j_full, nj, 0); rs(j_sh, nj, 0); rs(j_m, nj, 0); rs(j_k, nj, 0); rs(j_n, nj, 0); rs(j_a, nj, 0); rs(j_b, nj, 0); rs(j_arr, nj, 0);
  rs(rs_base, nj, 0); rs(rs_stride, nj, 0); rs(rs_nb, nj, 0); rs(rows_out, nj, 0); rs(rows_wb, nj, 0); rs(t_col0, nj, 0); rs(gv_need, nj, -1);
  expv.resize(nj); complete.assign(nj, 0); acc_t.assign(nj, 0); t_macs.assign(nj, 0);
  for (int x = 0; x < nj; x++) {
    const Json& j = tl[x];
    if (j.at("id").i() != x) fatal("workload: tile ids must be consecutive");
    j_seg[x] = j.at("segment").i(); j_part[x] = j.at("partition").i(); j_full[x] = j.at("full").i(); j_sh[x] = j.at("shared_b").i(); j_m[x] = j.at("m").i(); j_k[x] = j.at("k").i(); j_n[x] = j.at("n").i();
    j_a[x] = j.at("a").i(); j_b[x] = j.at("b").i(); j_arr[x] = j.geti("arrival", 0);
    rs_base[x] = j.at("result_base").i(); rs_stride[x] = j.at("result_stride").i(); rs_nb[x] = j.at("result_nbytes").i();
    const string& e = j.at("expected").s();
    if ((int)e.size() != 8 * j_m[x] * j_n[x]) fatal("workload: expected rows of a tile have the wrong size");
    expv[x].resize(j_m[x] * j_n[x]); for (int i = 0; i < j_m[x] * j_n[x]; i++) expv[x][i] = hex32(e, i);
    pl[j_part[x]].push_back(x); pc[j_part[x]]++;
    if (rs_nb[x] != (o_resbf ? 2 : 4) * j_n[x] || rs_stride[x] < (rs_nb[x] + L0WB - 1) / L0WB) err("tile %d: result destination of %d bytes per row, stride %d words", x, rs_nb[x], rs_stride[x]);
  }
  depA.assign(NOP, -1); depB.assign(NOP, -1); resA.assign(NOP, 0); resB.assign(NOP, 0); sbaseA.assign(NOP, -1); sbaseB.assign(NOP, -1);
  if (w.has("dependencies")) for (int kind = 0; kind < 2; kind++) { const Json& d = w.at("dependencies").at(kind ? "B" : "A"); for (size_t i = 0; i < d.size(); i++) (kind ? depB : depA)[d[i][0].i()] = (int)d[i][1].i(); }
  const Json& sc = w.at("operand_schedule");
  for (size_t i = 0; i < sc.size(); i++) {
    SE e{}; e.nw = sc[i].at("words").size(); e.shift = sc[i].at("shift").i(); e.nb = sc[i].at("nbytes").i();
    if (e.nw > L0NL) fatal("workload: schedule beat with more words than the reader has lanes");
    for (int x = 0; x < e.nw; x++) e.addr[x] = (int)sc[i].at("words")[x].i();
    if (sc[i].at("beat").i() == 0) (sc[i].at("kind").s() == "A" ? sbaseA : sbaseB)[sc[i].at("block").i()] = (int)sch.size();
    sch.push_back(e);
  }
  l0img.assign(NWORDS, Word());
  const Json& im = w.at("memory_image");
  for (size_t i = 0; i < im.size(); i++) l0img.at(im[i][0].i()) = hexword(im[i][1].s(), L0WB);
  for (int i = 0; i < 256; i++) { slot_kind[i] = -1; slot_blk[i] = -1; }
  if (GVU != 0) {
    const Json& g = w.at("vector"); g_loop = g.geti("loop", 0);
    const Json& ops = g.at("operations");
    for (size_t i = 0; i < ops.size(); i++) {
      GO x{}; const Json& q = ops[i];
      x.op = q.at("op").i(); x.s0 = q.at("s0").i(); x.s1 = q.at("s1").i(); x.d = q.at("d").i(); x.words = q.at("words").i(); x.pre = q.at("after_tile").i(); x.at = q.at("not_before_cycle").i(); x.crit = q.geti("critical", 0);
      for (int s = 0; s < 3; s++) { x.glg[s] = q.at("glg")[s].i(); x.g0[s] = q.at("g0")[s].i(); }
      if (x.words < 1) fatal("workload: vector operation without words");
      gop.push_back(x);
    }
    ngo = (int)gop.size();
    if (g.has("tile_needs")) for (size_t i = 0; i < g.at("tile_needs").size(); i++) gv_need[g.at("tile_needs")[i][0].i()] = (int)g.at("tile_needs")[i][1].i();
  }
  if (DMA != 0) {
    const Json& d = w.at("dma"); const Json& tr = d.at("transfers"); const Json& dd = d.at("data");
    for (size_t i = 0; i < dd.size(); i++) ddw.push_back(hexword(dd[i].s(), L0WB));
    dwtot = (int)ddw.size(); int off = 0;
    for (size_t i = 0; i < tr.size(); i++) {
      DO x{}; const Json& q = tr[i];
      x.kind = q.at("kind").s() == "A" ? 0 : 1; x.blk = q.at("block").i(); x.slot = q.at("slot").i(); x.base = q.at("base").i(); x.words = q.at("words").i(); x.pre = q.at("after_tile").i(); x.glg = q.at("glg").i(); x.g0 = q.at("g0").i();
      x.init = q.at("initial").i(); x.pay = q.at("payload_bytes").i(); x.off = q.at("data_offset").i(); x.elig = -1; x.push = -1; x.first = -1; (void)off;
      x.l1p = q.geti("l1_phys", -1); x.sys = q.geti("after_sys", -1); x.rg = q.geti("region", -1);
      if (x.init != 0) { (x.kind == 0 ? resA : resB)[x.blk] = 1; slot_kind[x.slot] = x.kind; slot_blk[x.slot] = x.blk; res_bytes += x.words * L0WB; res_init += x.words * L0WB; }
      dob.push_back(x);
    }
    ndo = (int)dob.size();
    while (dpush < ndo && dob[dpush].init != 0) dpush++;
    dcur = dpush;
    for (int i = 0; i < NOP; i++) { if (depA[i] >= 0) resA[i] = 1; if (depB[i] >= 0) resB[i] = 1; }      // a chained block is in L0 when its producer has committed
  }
  // PE-1.3: options and the read-out list
  o_l1on = o.get("l1on", 0); o_egrel = o.get("egrel", 0); o_l1src = o.get("l1src", 0); o_rpm = o.get("rpm", 0); o_rpgc = o.get("rpgc", 1); o_rpgi = o.get("rpgi", 3); o_rpd = o.get("rpd", 2);
  hold_eg.assign(nj, vector<int>());
  if (w.has("egress")) {
    if (DMAO == 0) fatal("workload: read-out descriptors need the read-out engine (DMAO)");
    const Json& eg = w.at("egress");
    for (size_t i = 0; i < eg.size(); i++) {
      const Json& q = eg[i]; EO x{};
      x.id = q.at("id").i(); x.base = q.at("base").i(); x.words = q.at("words").i(); x.last = q.geti("last_bytes", 0); x.glg = q.at("glg").i(); x.g0 = q.at("g0").i(); x.l1 = q.at("l1_address").i();
      x.pre_tile = q.geti("after_tile", -1); x.pre_dma = q.geti("after_dma", -1); x.at = q.geti("not_before_cycle", 0); x.hold_tile = -1; x.pre_vop = q.geti("after_vector_operation", -1);
      if (q.has("hold_tiles")) for (size_t h = 0; h < q.at("hold_tiles").size(); h++) hold_eg.at(q.at("hold_tiles")[h].i()).push_back((int)i);
      if (q.has("l1_phys")) x.l1 = q.at("l1_phys").i();      // capacity experiments: the destination in the result ring (l1_address stays the address the functional reference uses)
      if (q.has("after_sys")) for (size_t h = 0; h < q.at("after_sys").size(); h++) x.asys.push_back(q.at("after_sys")[h].i());
      x.rg = q.geti("region", -1); x.seal = q.geti("seal", 0);
      eob.push_back(x);
    }
    neo = (int)eob.size();
    if (w.has("l1_system")) {      // capacity experiments: the operations of the system-side agent on L1 port 1, refills and drains each in their order
      const Json& so = w.at("l1_system");
      for (size_t i = 0; i < so.size(); i++) {
        const Json& q = so[i]; SO x;
        x.id = (int)i; x.kind = q.at("kind").s() == "W" ? 0 : 1; x.addr = q.at("address").i(); x.words = q.at("words").i(); x.off = q.geti("data_offset", 0); x.virt = q.geti("virtual", -1); x.eg = q.geti("egress", -1); x.dma = q.geti("dma", -1);
        x.aeg = q.geti("after_egress", -1); x.at = q.geti("not_before_cycle", 0); x.rg = q.geti("region", -1);
        if (q.has("after_dma")) for (size_t h = 0; h < q.at("after_dma").size(); h++) x.adma.push_back(q.at("after_dma")[h].i());
        if (q.has("after_ops")) for (size_t h = 0; h < q.at("after_ops").size(); h++) x.aops.push_back(q.at("after_ops")[h].i());
        (x.kind == 0 ? sw_list : sr_list).push_back((int)i); sob.push_back(x);
      }
    }
    if (w.has("l1_regions")) {      // PE-1.5d: the arena generations of the plan as regions of the ownership table (tools/pe1_5d.py; model/planner/regions.py)
      const Json& rg = w.at("l1_regions");
      for (size_t i = 0; i < rg.size(); i++) {
        const Json& q = rg[i]; RG x;
        x.entry = q.at("entry").i(); x.lo = q.at("lo").i(); x.hi = q.at("hi").i(); x.writer = q.at("writer").i(); x.rdm = q.at("reader_mask").i(); x.after = q.geti("after_region", -1);
        for (const char* k : {"writes", "reads_dma", "reads_ops", "egress"}) if (q.has(k)) for (size_t h = 0; h < q.at(k).size(); h++) (std::string(k) == "writes" ? x.wops : std::string(k) == "reads_dma" ? x.rdma : std::string(k) == "reads_ops" ? x.rops : x.egs).push_back(q.at(k)[h].i());
        rgs.push_back(x);
      }
    }
  }
  if (o_l1on && (INGQ == 0 || DMA == 0)) fatal("the L1 model needs the DMA with its ingress buffer");
  if (L1 != 0 && !o_l1on) fatal("this hardware point has the L1 memory subsystem as RTL on the DMA links: the workload must use it (option l1on)");
  if (neo > 0 && !o_l1on) fatal("read-out descriptors need the L1 model as their destination (option l1on)");
  sh_tag.assign(R * C, -1); rowtag.assign(R, -1); rowmacs.assign(R, 0); rows_live.assign(R, 0); rowptr[0].assign(R, 0); rowptr[1].assign(R, 0);
  for (int p = 0; p < 2; p++) { dstate[p] = D_NEXT; dact[p] = A_NONE; }
}

static void usage() {
  std::printf("pe_sim (config %s)\n"
              "  --workload FILE      workload, format aix-pe-workload v1 (required)\n"
              "  --config FILE        the configuration file this executable is expected to be built from (checked against the build)\n"
              "  --out PREFIX         raw outputs PREFIX.ev (events), .l0final (memory) and, with --profile, .cx .txn .wtx .dtx .gtx .cyc\n"
              "  --profile [N]        profiling level 0..6 (default 6 when given without a number; the workload's own level otherwise)\n"
              "  --seed N             seed of the stall pattern (overrides the workload)\n"
              "  --max-cycles N       stop with an error after N cycles (overrides the workload)\n"
              "  --opt NAME=VALUE     override one run option (the plusarg names of the SV bench, docs/05)\n"
              "  --trace FILE.fst     waveform (needs a build with tracing: make build TRACE=1)\n"
              "  --quiet              no counters on stdout\n", P::CONFIG_NAME);
}

int main(int argc, char** argv) {
  string wl, cfgfile, out, trace; Opts ov; bool quiet = false; int prof = -1;
  for (int i = 1; i < argc; i++) {
    string a = argv[i]; auto val = [&]() -> string { if (i + 1 >= argc) { usage(); std::exit(2); } return argv[++i]; };
    if (a == "--workload") wl = val(); else if (a == "--config") cfgfile = val(); else if (a == "--out") out = val(); else if (a == "--trace") trace = val();
    else if (a == "--seed") ov.v["seed"] = std::atoll(val().c_str()); else if (a == "--max-cycles") ov.v["maxcyc"] = std::atoll(val().c_str());
    else if (a == "--profile") { prof = 6; if (i + 1 < argc && argv[i + 1][0] >= '0' && argv[i + 1][0] <= '9') prof = std::atoi(argv[++i]); }
    else if (a == "--opt") { string kv = val(); size_t e = kv.find('='); if (e == string::npos) { usage(); return 2; } ov.v[kv.substr(0, e)] = std::atoll(kv.substr(e + 1).c_str()); }
    else if (a == "--quiet") quiet = true; else if (a == "--version") { std::printf("pe_sim config %s hash %016" PRIx64 " verilator %s\n", P::CONFIG_NAME, P::CONFIG_HASH, Verilated::productVersion()); return 0; }
    else { usage(); return (a == "--help" || a == "-h") ? 0 : 2; }
  }
  if (wl.empty()) { usage(); return 2; }
  try {
    if (!cfgfile.empty() && fnv1a(read_file(cfgfile)) != P::CONFIG_HASH) { std::printf("ERROR: %s is not the configuration this executable was built from (%s); rebuild with CONFIG=%s\nRESULT: FAIL\n", cfgfile.c_str(), P::CONFIG_NAME, cfgfile.c_str()); return 2; }
    Json w = JsonParser(read_file(wl)).parse();
    Opts o;
    if (w.has("sim")) {
      const Json& s = w.at("sim");
      if (s.has("options")) for (auto& kv : s.at("options").obj) o.v[kv.first] = kv.second.i();
      if (s.has("seed")) o.v["seed"] = s.at("seed").i();
      if (s.has("max_cycles")) o.v["maxcyc"] = s.at("max_cycles").i();
    }
    for (auto& kv : ov.v) o.v[kv.first] = kv.second;
    if (prof >= 0) o.v["prof"] = prof;
    if (out.empty()) out = "pe_sim_out";
    Bench b;
    b.ctx = new VerilatedContext; b.ctx->commandArgs(argc, argv);
    b.t = new Vmatrix_subsystem_top(b.ctx);
    b.outpfx = out; b.quiet = quiet;
    b.load(w, o);
#if VM_TRACE_FST
    if (!trace.empty()) { b.ctx->traceEverOn(true); b.tfp = new VerilatedFstC; b.t->trace(b.tfp, 99); b.tfp->open(trace.c_str()); }
#else
    if (!trace.empty()) { std::printf("ERROR: this executable was built without tracing (make build TRACE=1)\nRESULT: FAIL\n"); return 2; }
#endif
    b.fev = std::fopen((out + ".ev").c_str(), "w");
    if (!b.fev) { std::printf("ERROR: cannot write %s.ev\n", out.c_str()); return 2; }
    std::fprintf(b.fev, "cycle,event,tile,part,mode,buf,res,reason,arg\n");
    if (b.o_cyc) { b.fcy = std::fopen((out + ".cyc").c_str(), "w"); std::fprintf(b.fcy, "cycle,cls0,cls1,mac0,mac1,load_part,drain_part,writeback,fifo,acc_rows0,acc_rows1,operand_ctx,en0,en1,flags\n"); }
    if (b.o_prof) {
      b.ftx = std::fopen((out + ".txn").c_str(), "w");
      std::fprintf(b.ftx, "txn_id,cycle,partition_id,tile_id,operand,buffer_id,block_id,ctx,index,elements,payload_bytes,interface_bytes,slice_capacity_bytes,first_request_cycle,wait_cycles,wait_port_cycles,wait_gap_cycles");
      if (b.o_prof >= 2) std::fprintf(b.ftx, ",port_id,rows,segment,physical_bytes,beat_capacity_bytes,wait_source_cycles,wait_feeder_cycles");
      if (b.o_prof >= 3) std::fprintf(b.ftx, ",descriptor_cycle,l0_cycles,l0_words");
      std::fprintf(b.ftx, "\n");
      b.fcx = std::fopen((out + ".cx").c_str(), "w");
      std::fprintf(b.fcx, "cycle,port_valid,port_part,port_kind,port_ctx,port_tile,port_bytes,req0_kind,req0_bytes,req1_kind,req1_bytes,port_ready,seq0,seq1,a_ctx_occ,b_ctx_occ,a_use,b_use,staged,busy,en,stall_in,row_conflict,mac0,mac1,mac_tiles,acc_rows0,acc_rows1,ready_rows0,ready_rows1,drain_want,drain_valid,drain_ready,drain_part,fifo,fifo_full,fifo_empty,wb_valid,sink_ready,wb_fire,tiles_complete,pstate0,pstate1,launch");
      if (b.o_prof >= 2) std::fprintf(b.fcx, ",port0_hold,port1_valid,port1_part,port1_kind,port1_bytes,port1_hold,physical_bytes,payload_bytes,a_buffer_writes,b_buffer_rows,staging_busy,source_limited,converter_contention,accepted_bytes0,accepted_bytes1");
      if (b.o_prof >= 3) std::fprintf(b.fcx, ",l0_bank_read,l0_bank_write,l0_bank_conflict,l0_lane_request,l0_lane_grant,l0_lane_response,l0_slots0,l0_slots1,l0_reader_stall,l0_descriptor,l0_write_valid_ready");
      if (b.o_prof >= 4) {
        std::fprintf(b.fcx, ",wb_lane_valid,wb_lane_grant,bg_lane_valid,bg_lane_grant,l0_bank_write_write_conflict,wb_row_held,wb_result_path_hold,wb_row_commit,wb_tile_commit,dependency_wait");
        b.fwx = std::fopen((out + ".wtx").c_str(), "w");
        std::fprintf(b.fwx, "id,client,tile_id,partition_id,row,first_request_cycle,commit_cycle,words,payload_bytes,physical_bytes,wait_lane_cycles,word_address\n");
      }
      if (b.o_prof >= 5) {
        std::fprintf(b.fcx, ",dma_lane_valid,dma_lane_grant,dma_words_offered,dma_words_taken,dma_link_limited,dma_busy,dma_no_region,resident_bytes,dma_wait");
        b.fdx = std::fopen((out + ".dtx").c_str(), "w");
        std::fprintf(b.fdx, "id,operand,block_id,slot,words,payload_bytes,physical_bytes,after_tile,eligible_cycle,descriptor_cycle,first_word_cycle,done_cycle,wait_lane_cycles,link_limited_cycles\n");
      }
      if (b.o_prof >= 6) {
        std::fprintf(b.fcx, ",gvu_read_valid,gvu_read_grant,gvu_write_valid,gvu_write_grant,gvu_busy,gvu_reader_slots,gvu_reader_stall,gvu_descriptor,gvu_step,gvu_done,gvu_outstanding,gvu_critical,write_wait_age_max,link_words_offered,link_words_accepted,ingress_level_words,upstream_queue_words,link_credits");
        b.fgx = std::fopen((out + ".gtx").c_str(), "w");
        std::fprintf(b.fgx, "id,list_index,op,words,words_read,words_written,after_tile,not_before_cycle,eligible_cycle,descriptor_cycle,first_grant_cycle,done_cycle,read_wait_lane_cycles,write_wait_lane_cycles\n");
      }
      std::fprintf(b.fcx, "\n");
    }
    auto t0 = std::chrono::steady_clock::now();
    Vmatrix_subsystem_top* t = b.t;
    // static configuration inputs
    t->cfg_bf = b.o_resbf ? 3 : 0; t->cfg_resglg = b.o_resglg & 15; t->cfg_resg0 = b.o_resg0 & 255;
    t->cfg_prw = b.o_prw & 3; t->cfg_pdm = b.o_pdm & 3; t->cfg_pgc = b.o_pgc & 3; t->cfg_pgi = b.o_pgi & 3; t->cfg_wurg = b.o_wurg;
    t->cfg_pw = b.o_lkpw & ((1 << IGW) - 1); t->cfg_dmalanes = b.o_dmalanes; t->gcfg_vl = b.o_gvuvl; t->gcfg_gap = b.o_gvugap & 255;
    // PE-1.3: read levels, epoch, the behavioural L1 model (inactive unless option l1on)
    t->cfg_rpm = b.o_rpm & 3; t->cfg_rpgc = b.o_rpgc & 3; t->cfg_rpgi = b.o_rpgi & 3; t->cfg_rpd = b.o_rpd & 3; t->cfg_epoch = 0; t->oh_ready = 0; t->eg_take = 0; t->ok_valid = 0;
    t->l1_on = b.o_l1on; t->l1_rlat = o.get("l1rlat", 1); t->l1_wlat = o.get("l1wlat", 1); t->l1_klat = o.get("l1klat", 1); t->l1_clat = o.get("l1clat", 1); t->l1_iw = o.get("l1iw", b.o_lkpw); t->l1_ew = o.get("l1ew", DONO);
    t->l1_cw = o.get("l1cw", 4); t->l1_shared = o.get("l1shared", 0); t->l1_sw = o.get("l1sw", 4); t->l1_rmax = o.get("l1rmax", 4); t->l1_wmax = o.get("l1wmax", 4); t->l1_wfifo = o.get("l1wfifo", 64);
    t->l1_credit = o.get("l1credit", 0); t->l1_cred = o.get("l1cred", INGQ); t->l1_ion = o.get("l1ion", 0); t->l1_iper = o.get("l1iper", 0); t->l1_ithr = o.get("l1ithr", 0); t->l1_iseed = o.get("l1iseed", 1);
    t->l1_eon = o.get("l1eon", 0); t->l1_eper = o.get("l1eper", 0); t->l1_ethr = o.get("l1ethr", 0); t->l1_eseed = o.get("l1eseed", 1); t->l1_estall_at = o.get("l1estall_at", 0); t->l1_estall_len = o.get("l1estall_len", 0); t->l1_flush = 1;
    t->l1_bd_we = 0; t->l1_bd_addr = 0; t->l1_rq_valid = 0;
    // PE-1.4: the L1 memory subsystem as RTL (parameter L1): runtime limits and levels of its ports (port 0: the PE; the same option names as the model's where they
    // mean the same); the BEHAVIOURAL traffic source on port 1 (options l1s*: a proxy, sim/models/l1_sys_traffic.sv)
    for (int p = 0; p < L1NP; p++) {
      const int OWd = clog2c(DONO + 1);
      S(t->cfg_l1iw, p * IGW, IGW, p == 0 ? o.get("l1iw", b.o_lkpw) : o.get("l1siw", INGNI)); S(t->cfg_l1ew, p * OWd, OWd, p == 0 ? o.get("l1ew", DONO) : o.get("l1sew", DONO));
      S(t->cfg_l1rmax, p * 8, 8, p == 0 ? o.get("l1rmax", 4) : o.get("l1srmax", 4)); S(t->cfg_l1wmax, p * 8, 8, p == 0 ? o.get("l1wmax", 4) : o.get("l1swmax", 4));
      S(t->cfg_l1pri, p * 2, 2, p == 0 ? o.get("l1pr", 0) : o.get("l1spr", 0)); S(t->cfg_l1pri, (L1NP + p) * 2, 2, p == 0 ? o.get("l1pw", 0) : o.get("l1spw", 0));
    }
    {   // PE-1.4 closure (docs/39): the window of every L1 port in word addresses (default: the whole capacity; windows may overlap); the outcomes are always taken
      const int AW1 = ((L1NB * L1DEPTH > 1) ? clog2c((ll)L1NB * L1DEPTH) : 1) + 1; const ll capw = (ll)L1NB * L1DEPTH;
      for (int p = 0; p < L1NP; p++) { S(t->cfg_l1wlo, p * AW1, AW1, p == 0 ? o.get("l1wlo", 0) : o.get("l1swlo", 0)); S(t->cfg_l1whi, p * AW1, AW1, p == 0 ? o.get("l1whi", capw) : o.get("l1swhi", capw)); }
      t->ic_ready = 1; t->oc_ready = 1; t->xs_fl_req = 0; t->l1_rst_n = 0;
      // PE-1.5d: with L1CFGV = 1 the windows are sent as configuration updates, held from the reset on (the same valid update every cycle: the pending configuration does not
      // change); the managing right is the system side's (port 1). With L1CFGV = 0 the pins are the window, as before
      t->cfg_l1v = (L1CFGV != 0) ? ((1u << L1NP) - 1) : 0; t->cfg_l1m = (L1NP > 1) ? (((1u << L1NP) - 1) & ~1u) : 0;
    }
    b.sys_on = (L1 != 0 && L1NP > 1 && DMAC != 0 && o.get("l1cap", 0) != 0 && !b.sob.empty());
    b.own_on = b.sys_on && L1OWN != 0 && !b.rgs.empty();
    b.o_s_wlo = o.get("l1swlo", 0); b.o_s_whi = o.get("l1swhi", (int)((ll)L1NB * L1DEPTH));
    b.agent_on = b.own_on && SYSA != 0; b.o_xlat = o.get("xlat", 0); b.o_xshared = o.get("xshared", 0); b.o_sasat = o.get("sasat", 0); b.o_sat_lo = o.get("sasat_lo", 0); b.o_sat_hi = o.get("sasat_hi", 0); b.o_sat_ent = o.get("sasat_ent", 0); b.o_sat_words = o.get("sasat_words", 16); b.o_sat_out = o.get("sasat_out", 3);
    b.o_saeager = o.get("saeager", 0); b.o_sabackoff = o.get("sabackoff", 0); b.o_sarslow = o.get("sarslow", 1);
    if (SYSA != 0 && !b.agent_on) { std::printf("ERROR: SYSA = 1 needs a workload with regions and the capacity agent (l1cap)\n"); return 2; }
    if (L1OWN != 0 && b.sys_on && b.rgs.empty()) { std::printf("ERROR: L1OWN = 1 needs a workload with regions (l1_regions)\n"); return 2; }
    b.o_xsw = o.get("xsw", 4); b.o_xson = o.get("xson", 0); b.o_xsper = o.get("xsper", 0); b.o_xswmax = o.get("xswmax", 2); b.o_xsrmax = o.get("xsrmax", 2);
    if (b.sys_on && o.get("l1s", 0)) { std::printf("ERROR: l1cap and l1s both use L1 port 1\n"); return 2; }
    t->l1q_valid = 0; t->l1s_en = (L1 != 0 && L1NP > 1) ? o.get("l1s", 0) : 0; t->l1s_rlen = o.get("l1srlen", 64); t->l1s_wlen = o.get("l1swlen", 8); t->l1s_gap = o.get("l1sgap", 0);
    t->l1s_base = o.get("l1sbase", 0); t->l1s_span = o.get("l1sspan", 1024); t->l1s_w = o.get("l1sw", 4);
    // reset, with the memory image written through the backdoor while the reset is held
    b.cur.rst_n = false; b.nx = b.cur; b.apply(); t->clk = 0; t->bd_we = 0; t->bd_addr = 0; b.eval();
    for (int a = 0; a < NWORDS; a++) { t->bd_we = 1; t->bd_addr = a; setw(t->bd_wdata, 0, L0WB, b.l0img[a]); t->clk = 1; b.eval(); t->clk = 0; b.eval(); }
    t->bd_we = 0;
    if (b.o_l1on && !b.sys_on) {                   // the source stream of the DMA transfers lies in L1 from byte l1src on, in transfer order (capacity experiments: nothing is preloaded, the agent refills)
      for (int i = 0; i < b.dwtot; i++) { t->l1_bd_we = 1; t->l1_bd_addr = b.o_l1src + i * L0WB; setw(t->l1_bd_wdata, 0, L0WB, b.ddw[i]); t->clk = 1; b.eval(); t->clk = 0; b.eval(); }
      t->l1_bd_we = 0;
    }
    if (b.o_cyc && DMAO != 0) { b.fbc = std::fopen((out + ".bcy").c_str(), "w"); std::fprintf(b.fbc, "cycle,rd_lane_valid,rd_lane_grant,rd_lane_response,egress_count,egress_take,stored,reserved,egress_fifo,flags,link_in_count,link_in_take,committed,bank_read_request,bank_read_grant,reader_stall,dma_in_busy,dma_out_busy,engine_busy\n"); }
    for (int i = 0; i < 4; i++) { t->clk = 1; b.eval(); t->clk = 0; b.eval(); }
    b.nx.rst_n = true; b.edge();
    b.seq_init(); b.running = true; b.nx = b.cur;
    b.edge();                                      // the edge at which the bench of the SV flow starts to run; its first step is at the next one
    while (!b.fin_req) { b.step(); b.edge(); }
    b.finish_run();
    if (INGQ != 0 && DMA != 0) {
      std::printf("INGS organisation %d\nINGS capacity_words %d\nINGS latency_mean_cycles %.4f\nINGS latency_max_cycles %d\nINGS words %lld\n", INGORG, INGQ, b.ing_lat_n ? (double)b.ing_lat_sum / b.ing_lat_n : 0.0, b.ing_lat_max, b.ing_lat_n);
      std::printf("INGS head_of_line_cycles %lld\nINGS head_of_line_cycles_reader_took_all %lld\nINGS padding_word_cycles %lld\nINGS presented_words_sum %lld\nINGS observed_cycles %lld\nINGS sender_held_offer_cycles %lld\n",
                  b.ing_hol, b.ing_hol_taken_all, b.ing_pad_sum, b.ing_presented, b.ing_cyc, b.ing_bp_hold);
    }
#ifdef PE_PROTOCOL_MONITORS
    {   // contract monitors: reported, not part of pass / fail (the reference bench has none; docs/18 says which channels obey which rule)
      long pvt = proto_report(t->pm_viol, t->pm_cnt, stdout);
      static const char* P2[6] = {"read_out_descriptor", "l1_write_request", "egress_stream_consumer", "egress_stream_producer", "read_out_lanes", "read_out_completion"};      // PE-1.3 channels (docs/25)
      if (DMAO != 0) for (int i = 0; i < 6; i++) { unsigned v = (unsigned)G(t->pm2_viol, i * 16, 16); std::printf("PROTO2 %s count %llu violations %u\n", P2[i], (unsigned long long)G(t->pm2_cnt, i * 32, 32), v); pvt += v; }
      std::printf("PROTO total_violations %ld\n", pvt);
    }
#endif
    double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("HOST wall_seconds %.3f\nHOST sim_cycles_per_second %.0f\n", sec, sec > 0 ? b.cyc / sec : 0.0);
#if VM_TRACE_FST
    if (b.tfp) { b.tfp->close(); }
#endif
    t->final();
    return (b.errors == 0 && b.ncomplete == b.nj && b.nj > 0) ? 0 : 1;
  } catch (const std::exception& e) { std::printf("ERROR: %s\nRESULT: FAIL\n", e.what()); return 2; }
}
