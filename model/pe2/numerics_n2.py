"""pe2-n2: the aix-pe SOFTWARE numerical model, version 2.0 (docs/170 item 4, docs/173). It supersedes pe2-n1.0 (model/pe2/numerics_p41.py) for new work; pe2-n1.0 is kept
unchanged: it is the model of P4.1 and of the R1 evidence. This remains the PE's OWN model: it does not call the aix-arch reference.

What version 2.0 changes against 1.0 (the differences found by the AE-14 comparison, docs/165):
  1. Architecture A, a product of ONE K-block: the result is the block's own converted result (so a negative value that rounds to zero is -0). 1.0 added every block result
     to +0, which turns -0 into +0. For two or more blocks nothing changes: the blocks' binary32 results are added in k order starting from +0.
  2. Architecture B has SEMANTIC OUTCOMES. A product is either OK, with a result, or it is invalid and has NO result:
       INVALID_REF_MISSING        a product of more than one K-block without a reference set (one block may use its own maxima: today's block)
       INVALID_REF_FORMAT         a reference outside 1 .. 254, or a reference vector of the wrong length
       INVALID_REF_UNDERESTIMATE  a reference below the effective exponent of an operand it bounds (detected at the first K-block that contains such an operand)
       INVALID_K_EXTENT           a K-block of fewer than 1 or more than KMAX terms; a product of more than KPRODUCT_MAX terms; a product of no block
     Architecture A has one such outcome: INVALID_K_EXTENT for a K-block outside 1 .. KMAX.
  3. NO SUCCESSFUL RESULT for an invalid product: `result` is None; no bit pattern, no partial result, no flag beside a value.

These are semantic outcomes, NOT hardware status encodings: the names say what happened; how a PE reports it (refusal at acceptance, a completion code, a fault) is a contract
question (docs/172) and nothing here fixes a code, a width or a signal. KMAX (the length of one engine job, 128) and KPRODUCT_MAX (the length of a logical product, 32,768,
a candidate) are different quantities and are checked separately.

The window arithmetic, the rounding and the special-value rules are those of pe2-n1.0, used through its functions; they were compared bit for bit with the architecture
reference on the R1 operands (docs/165). A product here is M rows of A against ONE column of B (the per-element form: each row is one output element)."""
import numpy as np

from . import numerics_p41 as N1

VERSION = "pe2-n2.0"
KMAX, KPRODUCT_MAX = 128, 32768
OK = "OK"
INVALID_REF_MISSING = "INVALID_REF_MISSING"
INVALID_REF_FORMAT = "INVALID_REF_FORMAT"
INVALID_REF_UNDERESTIMATE = "INVALID_REF_UNDERESTIMATE"
INVALID_K_EXTENT = "INVALID_K_EXTENT"
OUTCOMES = (OK, INVALID_REF_MISSING, INVALID_REF_FORMAT, INVALID_REF_UNDERESTIMATE, INVALID_K_EXTENT)


def _res(outcome, result=None, at=None):
    assert (outcome == OK) == (result is not None)                 # an invalid product never carries a result
    return dict(outcome=outcome, result=result, detected_at_block=at)


def _block(da, db, lo, hi, W=48, S=24):
    """one K-block as the engine returns it: one window on the block's own maxima, one rounding; special values override"""
    a, b = N1.cut(da, lo, hi), N1.cut(db, lo, hi); ra, rb = N1.maxima(a), N1.maxima(b); acc, _ = N1.window(a, b, ra, rb, S); fn, fp, fm = N1.flags(a, b); out = []
    for i in range(len(acc)):
        sp = N1.special(fn[i], fp[i], fm[i]); out.append(sp if sp is not None else N1.rne32(int(acc[i]), int(ra[i]) + int(rb[i]) + N1.E0 - S))
    return out


def arch_a(da, db, blocks, kmax=KMAX):
    """Architecture A (normative). blocks: K ranges [lo, hi) in k order. -> dict(outcome, result: list of binary32 bit patterns or None)"""
    if not blocks or any(not 1 <= hi - lo <= kmax for lo, hi in blocks):
        return _res(INVALID_K_EXTENT, at=next((i for i, (lo, hi) in enumerate(blocks) if not 1 <= hi - lo <= kmax), 0))
    if len(blocks) == 1:
        return _res(OK, _block(da, db, *blocks[0]))               # the single block's result itself: a negative underflow stays -0
    return _res(OK, N1.arch_a(da, db, blocks))                    # two or more blocks: binary32 additions in k order from +0 (unchanged from 1.0)


def product_b(da, db, blocks, ra=None, rb=None, W=56, S=24, kmax=KMAX, kproduct_max=KPRODUCT_MAX):
    """Architecture B: one logical product of M rows against one column, executed as the K-blocks given, in the order given.
    ra: row references (length M) or None; rb: the column reference (one integer, or an array of length M holding that one value) or None.
    Both None is legal for ONE block only (the block's own maxima). -> dict(outcome, result or None, detected_at_block)"""
    m = da[0].shape[0]; own = ra is None and rb is None
    if not own:
        if ra is None or rb is None:
            return _res(INVALID_REF_FORMAT)
        ra = np.asarray(ra).astype(np.int64).reshape(-1); rb = np.asarray(rb).astype(np.int64).reshape(-1)
        if len(ra) != m or len(rb) not in (1, m) or (len(rb) == m and len(set(rb.tolist())) != 1):
            return _res(INVALID_REF_FORMAT)
        rb = np.full(m, int(rb[0]), np.int64)
        if ((ra < 1) | (ra > 254)).any() or ((rb < 1) | (rb > 254)).any():
            return _res(INVALID_REF_FORMAT)
    if not blocks:
        return _res(INVALID_K_EXTENT)
    k = 0
    for idx, (lo, hi) in enumerate(blocks):                        # the launch checks, block by block, in execution order: the first failure decides
        if not 1 <= hi - lo <= kmax or k + (hi - lo) > kproduct_max:
            return _res(INVALID_K_EXTENT, at=idx)
        if own:
            if idx > 0:
                return _res(INVALID_REF_MISSING, at=idx)
        else:
            a, b = N1.cut(da, lo, hi), N1.cut(db, lo, hi)
            if (N1.maxima(a) > ra).any() or (N1.maxima(b) > rb).any():
                return _res(INVALID_REF_UNDERESTIMATE, at=idx)
        k += hi - lo
    if own:
        lo, hi = blocks[0]; a, b = N1.cut(da, lo, hi), N1.cut(db, lo, hi); ra, rb = N1.maxima(a), N1.maxima(b)
    bits, ovf, under = N1.arch_b(da, db, blocks, ra, rb, W=W, S=S)
    assert not any(under), "an underestimate passed the launch checks"                         # arithmetic safety: with valid references and K within KPRODUCT_MAX the window cannot overflow
    assert not any(ovf), "window overflow in a valid product"
    return _res(OK, [int(x) for x in bits])
