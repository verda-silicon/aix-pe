# 257. PE-2 Stage 4: exact signed W 56 product bound, and the converter boundary: derivations

> Status: **DERIVATION, documentation only** (owner, docs/254 sections 9, 10). Hand derivation from the text of the pinned cell `rtl/matrix/mx_cell.v` (tag `pe1_5-conditional-closure`; unmodified and reused by ENG-R and proposed unchanged for Stage 4); every integer below was recomputed with Python integers (pure arithmetic, no design tool). **Nothing was elaborated, simulated or solved. This is not a proof about an implementation: it states what must be TRUE of the Stage 4 engine for the bound to hold (the premises of section 6), and those premises are verification obligations of the Stage 4 contract.** The Stage 3 single-job invariant A-8 is not used anywhere in it.

## 1. Result

| question | answer |
|---|---|
| does KPRODUCT_MAX = 32,768 hold at W = 56, S = 24, for BOTH signed endpoints? | **Yes.** For a product of at most 32,768 terms per accumulator every reachable partial sum A satisfies **-(2^55 - 511 x 2^39) <= A <= 2^55 - 511 x 2^39**, strictly inside the two's-complement range [-2^55, 2^55 - 1] |
| margin | 511 x 2^39 - 1 = 280,925,220,896,767 below the positive endpoint 2^55 - 1; 511 x 2^39 = 280,925,220,896,768 above the negative endpoint -2^55 |
| is "no spare bit" exact? | No spare BIT, but not tight: the largest term count for which the bound holds is **33,025** (33,025 x T <= 2^55 - 1 < 33,026 x T). 32,768 is the largest power of two |
| is the bound attained? | yes: 32,768 terms of the largest magnitude and one sign are legal data (section 4) |
| does it depend on the references being valid? | the RANGE bound does not (section 5); the MEANING of the sum does |
| design decision needed? | **none for the value.** The bound holds as proposed. KPRODUCT_MAX is not lowered, the accumulator is not widened, wraparound is not permitted. What is needed is the set of premises of section 6 as mandatory verification obligations |

## 2. One term, from the cell's text

Operand bundle: sign, 8-bit significand m (0 to 255), 6-bit deficit (0 to 63, saturated by the feeder), flags.

| step (line of `mx_cell.v`) | definition | range |
|---|---|---|
| `p = ma * mb` (16 bits) | product of the two significands | 0 <= p <= 255 x 255 = 65,025 < 2^16 |
| `d = da + db` (7 bits) | sum of the two deficits | 0 <= d <= 126 |
| `up = {24'b0, p} << (24 - d)`, used when d <= 24 | left shift by S - d: magnitude p x 2^(24 - d), exact | 0 <= magnitude <= 65,025 x 2^24, largest at d = 0 |
| `dn = (d - 24 >= 16) ? 0 : (p >> (d - 24))`, used when d > 24 | right shift of the MAGNITUDE: floor(p / 2^(d - 24)), i.e. truncation toward zero; zero from d = 40 | 0 <= magnitude <= 32,512 |
| `mag` (40 bits) | the one or the other | **0 <= mag <= T, T = 65,025 x 2^24 = 1,090,938,470,400 < 2^40** |
| `term = (sa ^ sb) ? -mag : +mag`, sign-extended to W bits | the sign is applied AFTER the shift and truncation | **-T <= term <= +T**, symmetric |

| | value |
|---|---|
| **maximum positive contribution** | **+T = +65,025 x 2^24**, attained by m = 255 on both operands, d = 0, equal signs |
| **maximum negative contribution** | **-T = -65,025 x 2^24**, attained likewise with opposite signs. Exactly the negation of the positive maximum: truncation acts on the magnitude, so no negative term is larger in magnitude than the largest positive one |
| special operands | NaN and infinity have m = 0 in the bundle, zeros have m = 0: their term is 0; they act through the sticky flags, not the accumulator |

## 3. The accumulator recurrence and every partial sum

Text: `acc <= (first_in ? 0 : acc) + term` when the cell is enabled with a valid input; otherwise `acc` is unchanged. W-bit two's-complement addition.

Let t_1, t_2, ..., t_n be the terms accepted by one cell since its last initialization (the term with `first_in`), |t_q| <= T. The TRUE integer partial sums are A_q = t_1 + ... + t_q, so **|A_q| <= q x T for every q <= n**.

Claim: if n x T <= 2^55 - 1, the register holds A_q exactly after every term, for every q <= n, with no wraparound. Proof by induction on q: the register holds A_(q-1) (exact; for q = 1 the initialization supplies 0); the mathematical sum A_(q-1) + t_q = A_q satisfies -(2^55 - 1) <= -q x T <= A_q <= q x T <= 2^55 - 1, which lies inside [-2^55, 2^55 - 1], so the W = 56 two's-complement adder returns it exactly. **Every intermediate partial sum, not only the final one, is covered,** because the bound is on q x T for each prefix and q x T is increasing in q.

## 4. The two signed endpoints at n = 32,768

| | exact value | against the endpoint |
|---|---|---|
| T | 65,025 x 2^24 = (2^16 - 511) x 2^24 | |
| n x T at n = 32,768 = 2^15 | 65,025 x 2^39 = **2^55 - 511 x 2^39** = 35,747,871,798,067,200 | |
| largest reachable sum | +(2^55 - 511 x 2^39) | positive endpoint 2^55 - 1: **margin 511 x 2^39 - 1** |
| smallest reachable sum | -(2^55 - 511 x 2^39) | negative endpoint -2^55: **margin 511 x 2^39** |
| why an absolute-value bound "< 2^55" alone would NOT have been enough | the positive endpoint is 2^55 - 1, not 2^55: a sum of exactly +2^55 would wrap. The argument above does not use "< 2^55": it uses n x T <= 2^55 - 1, which holds because 65,025 < 65,536. With p allowed up to 65,535 the same K would give at most 65,535 x 2^39 = 2^55 - 2^39, still inside; with p = 65,536 it would give exactly 2^55 and FAIL at the positive endpoint only | the asymmetry of two's complement is covered by the slack 511 x 2^39, not by symmetry |
| largest n for which n x T <= 2^55 - 1 | **33,025** (33,025 x T = 36,028,242,984,960,000; 2^55 - 1 = 36,028,797,018,963,967; 33,026 x T exceeds it) | 257 terms of headroom above 32,768; not a recommendation to raise the limit |
| attained? | a product with `ktot` = 32,768 whose every element has significand 255 and effective exponent equal to its reference (deficit 0), all products of one sign, is legal and reaches +(2^55 - 511 x 2^39) at every cell; the opposite sign reaches the negative value | the bound is exact for the legal domain |

The architecture clause PN-5 (`aix-arch` docs/115) argues log2 K + 16 + S <= W - 1, i.e. 15 + 16 + 24 = 55. That inequality bounds a 16-bit product by 2^16 and gives |sum| <= 2^55 - 2^39 (with p <= 65,535), which is inside both endpoints by the same reasoning; it is consistent with, and weaker than, the exact figure above. Its remark "with no spare bit" is right about bits and is not the same as "tight".

## 5. What the range bound does and does not assume about references

| | |
|---|---|
| with VALID references (no reference below an element's effective exponent) | every deficit is the true non-negative difference; the term is the product placed at bit S - d as the contract defines; the sum has its meaning |
| with an UNDERESTIMATED reference (which the launch check must stop) | the feeder forms the deficit as a saturating 9-bit subtraction: a negative difference becomes a large value and saturates at 63. The cell still receives 0 <= d <= 126 and still produces |term| <= T. **The accumulator cannot overflow even then; the VALUE would be wrong.** Arithmetic safety therefore does not rest on reference validity, and correctness does |
| consequence | the overflow obligation and the no-underestimate obligation are separate; neither discharges the other (PN-14 of the architecture text: three validities) |

## 6. Premises: what must be established about the Stage 4 engine (none is established yet)

| # | premise | where it enters | Stage 4 obligation (docs/255, docs/259) |
|---|---|---|---|
| B-1 | the cell is `mx_cell` as read here, W = 56, S = 24. (The deficits' range is not needed: for ANY 19-bit bundles d is at most 126 and |term| <= T) | section 2 | cell reused unchanged; a cell-level check of |acc| <= n x T with n up to the limit, for any bundles (the recorded Stage 3 check assumed n < 128 and is NOT reused) |
| B-2 | **initialization:** the first term a cell receives for a product carries `first`, and no other term of that product does | section 3, q = 1 | lifecycle: initialization only by the first block; no `first` in a continuation block |
| B-3 | **continuation:** between two blocks, under stalls and waits, the accumulator is unchanged; a cell receives terms only from blocks of the product that owns its row | section 3 | retention; ownership across blocks |
| B-4 | **term count:** a launched block adds exactly k terms at each cell it reaches (one per element index), and at every cell the number of terms since initialization never exceeds the product's ACCEPTED K, with accepted K <= declared total <= limit in force <= KPRODUCT_MAX = 32,768. (Cells in columns at or beyond n also receive the terms and are bounded identically; they are never output) | n <= 32,768 | accepted-K accounting; K overrun prevention; block-length legality (each accepted block contributes exactly its k terms per cell) |
| B-5 | **block length:** an accepted block has 1 <= k <= KMAX, checked locally | B-4: k is added to the accepted K | local block-length legality (docs/254 section 5) |
| B-6 | **K-counter representability:** accepted K and the declared total range over 0 to 32,768 inclusive: 16 bits are needed (32,768 = 2^15 does not fit 15 bits); the overrun comparison "accepted + k <= total" must be evaluated without truncation: accepted <= 32,768 and k <= 128 give at most 32,896 < 2^16, so 16 bits suffice if k has already been bounded (B-5), and the comparison must use the whole k field as presented (a k field wider than KMAX must not be truncated before B-5 is checked) | B-4 | K accounting; whole-field checks |
| B-7 | **fault:** a block that faults after acceptance adds NO term (it is not launched); no LATER block of its product is accepted (held error). Terms of EARLIER, already launched blocks may still be arriving: they were counted in the accepted K, so the count stays within it | n counts only launched blocks' terms | failed-launch and product-error lifecycle |
| B-8 | **reuse:** after retirement, abort, error cleanup or reset the next product's first term initializes the accumulator; nothing of the old sum is added to the new | section 3, q = 1 for the next product | legal reuse; initialization |
| B-9 | **refusal:** a refused block changes neither accepted K nor any accumulator | B-4 | refusal has no effect |

If B-1 to B-9 hold, the bound of section 1 holds for every accumulator of every product, valid or not, at every moment. If any premise fails, the bound is not established and this document says nothing.

## 7. The converter boundary

### 7.1 What has evidence

The converter `win2f32` at W = 56 has evidence only for inputs in the sign-extended 48-bit domain **D48 = [-2^47, 2^47 - 1]**, and only differentially (W 56 against W 48). Full-range correctness (AE-1) is OPEN and stays assigned to its own later activity. Stage 4 changes no converter RTL.

### 7.2 The sufficient declared-K condition, derived

By section 3 a cell of a product with declared total K holds |A| <= K x T at every moment.

| | |
|---|---|
| condition for every reachable value to lie in D48 | K x T <= 2^47 - 1 (positive endpoint; the negative endpoint -2^47 is then also respected) |
| K x T <= 2^47 - 1 | <=> K x 65,025 x 2^24 <= 2^47 - 1 <=> K x 65,025 <= 2^23 - 2^-24 <=> **K x 65,025 <= 8,388,607** (integers) |
| K = 129 | 129 x 65,025 = 8,388,225 <= 8,388,607: holds. 129 x T = 2^47 - 383 x 2^24; margin to 2^47 - 1 is 383 x 2^24 - 1 = 6,425,673,727 |
| K = 130 | 130 x 65,025 = 8,453,250 > 8,388,607: fails, by 64,642 x 2^24 + 1 |
| **result** | **declared total K <= 129 is SUFFICIENT for every accumulator value of the product, at every moment, to lie in D48** |
| is it also necessary? | for the statement "EVERY legal product of that K stays in D48": yes, because the maximum is attained (section 4): at K = 130 a legal product exists whose accumulators reach 130 x T > 2^47 - 1 |

### 7.3 Three things that must not be confused

| | what it is | status |
|---|---|---|
| (a) the sufficient declared-K bound | K <= 129 implies D48, whatever the data | derived here; arithmetic |
| (b) the actual reachable accumulator domain of a GIVEN product | the values its data produce. A product with K = 32,768 of ordinary data may stay far inside D48; one with K = 130 of extreme data leaves it. It is a property of the data, decided per row at finalization by looking at the accumulator | observable; a classification, not a guarantee |
| (c) full legal W 56 converter correctness | correct conversion of every value in [-(2^55 - 511 x 2^39), 2^55 - 511 x 2^39] at every legal scale | **OPEN (AE-1). Mandatory downstream dependency. Not Stage 4** |

### 7.4 The isolated acceptance and observation boundary (clause set V of docs/255)

| for a row of a valid product at finalization | Stage 4 establishes | Stage 4 does NOT establish |
|---|---|---|
| every row | **the converter-input tuple is correct:** the accumulator value of each element equals the reference function's exact integer sum; the three flags equal the reference function's; the scale is the product's references' (scale association) | - |
| every element of the row in D48 (always so when K <= 129; otherwise by per-row classification on the accumulator) | additionally: **the binary32 result equals the reference function's** | - |
| some element of the row outside D48 | the converter-input tuple (as above) | **the binary32 result. It is recorded as OBSERVED, OUTSIDE THE VALIDATED CONVERTER DOMAIN, is never counted as a verified numerical output, and is never cited as conformance evidence** |

| consequences | |
|---|---|
| Stage 4 acceptance | can be complete for the persistent accumulator state and the converter-input tuple over the WHOLE legal product domain (K to 32,768), and for converted results inside D48 |
| what stays dependent on AE-1 | any statement that a product's binary32 result is correct when an accumulator left D48; hence general persistent-product numerical conformance; hence normative adoption (G-2) |
| not done | no converter RTL, proof or test is pulled from the following stage into Stage 4 |
| needed from verification code | a checker that reports the reference function's integer accumulator, flags and scale per element, and the D48 classification per row. Whether that needs a new version of the reference function is an open joint decision (docs/261) |
