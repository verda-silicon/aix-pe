# 172. IO-K: K-extent legality. Contract proposal (responsibilities, semantics; no encoding, no RTL)

> Status: PROPOSAL for the future PE contract amendment (docs/170 item 3). **IO-K stays OPEN.** Nothing here is implemented, no check is added to any RTL, no status encoding, width or signal is fixed, and no normative contract text (`aix-pe` docs/115, docs/128; `aix-arch`) is amended. **IO-K is not discharged by any proof in this repository: the proofs ASSUME a legal `k` at the engine's `start` (assumption `a_shape`); an assumption is not evidence.** Architecture A remains normative; Architecture B is not adopted.

## 1. The fact that creates the obligation

| | |
|---|---|
| what the engine does | `rtl/matrix/mx_stream.v` stores the `k` presented with `start` (`k0`, `k1`, KW + 1 bits: at the candidate KMAX = 128, values up to 511 are representable) and its head feeder counts up to it. **It does not compare `k` with KMAX**, nor `m`, `n` with their limits |
| what happens with k > KMAX at the engine today (by reading; not simulated, not a verified statement) | the element index wraps in the operand buffers (`xk[KW-1:0]`), cells accumulate more than KMAX terms, the 48-bit accumulator may leave the range the cell proofs cover, and the job completes normally with a result. Nothing signals it. That is exactly "a successful accepted result from an illegal K extent" |
| what rests on k <= KMAX | the engine job-length invariant (docs/163, docs/171: proved UNDER this assumption); through it the accepted cell proofs (sign extension, capacity) and the W = 48 / W = 56 composition; the buffer indexing; the Stage 1 interface assertions as proved |
| existing proposed text | docs/115 section 4 (PROPOSED, no RTL): refusal `BAD_SHAPE` ("m, k, n out of the built range, k > KMAX") and `K_PRODUCT` ("k_total above the limit") at command acceptance; docs/125 section 4.4: `ksum <= KPRODUCT_MAX` "before every launch" with no named outcome (`aix-arch` CF-3) |

## 2. Two different limits

| | KMAX | KPRODUCT_MAX |
|---|---|---|
| what it bounds | the K extent of ONE ENGINE JOB (one K-block): the number of terms a cell accepts between two `first` | the K extent of one LOGICAL PRODUCT under Architecture B: the sum of its K-blocks' extents |
| value | a BUILD parameter of the engine: 128 in the candidate | 32,768: a candidate of docs/125, NOT an approved contract; it exists only for Architecture B, which has no RTL |
| why | the size of the operand buffers and the accumulator's range per block (128 x 65,025 x 2^24 < 2^47) | the accumulator's range per product at the candidate window (log2(KPRODUCT_MAX) + 16 + S <= W - 1) |
| exists in RTL today | as a parameter; NOT as a check | no |
| under Architecture A | the only limit: a longer reduction is several jobs whose binary32 results are combined above the engine | not applicable |

A K extent is legal when BOTH hold where both apply: every job's k in 1 .. KMAX; under B additionally the product's running sum at most KPRODUCT_MAX and equal to the declared total at the last block. k = 0 is illegal (the engine's countdown `k + n - 1` and the head feeder assume k >= 1).

## 3. Responsibilities (the approved hierarchical partition is preserved)

| party | owns | does not own |
|---|---|---|
| **ISSUER** (the global processor / compiler / command source above the PE) | LEGAL JOB CONSTRUCTION: it never constructs a command whose K extent is outside the limits the PE was built and configured with; DESCRIPTOR CONSISTENCY: the `k` of a command equals the extent of the operand ranges it names, the blocks of a product add up to the declared `k_total`, block indices are consecutive; it knows KMAX and KPRODUCT_MAX of the target PE (CONFIGURE / capability, not specified here) | the PE's local protection: an issuer guarantee is never the only barrier |
| **PE COMMAND ADMISSION** (the acceptance stage of docs/115; not implemented) | LOCAL K-EXTENT LEGALITY: for every command, before anything of it reaches the engine, that 1 <= k <= KMAX; under B, that the product's accumulated K with this block does not exceed KPRODUCT_MAX and is consistent with `k_total`. It decides on what the command itself says and on PE-local state only | cross-PE or cross-product consistency; whether the operands really have that extent (it cannot see inside the data) |
| **ENGINE** (`mx_stream`) | executing a job it is given | checking `k`: it stays an executor. IO-K asks that nothing upstream of it can present an illegal `k`, not that the engine grow a check (whether a redundant engine-side assertion is wanted is an implementation choice for later, not proposed here) |

## 4. Proposed contract statements (K-1 to K-6)

| | statement |
|---|---|
| **K-1 no successful result from an illegal K extent** | A command whose K extent is illegal (section 2) NEVER produces a successful accepted result: no result element becomes observable, no destination is sealed, no completion reports success. This is the invariant; K-2 to K-5 are how it is to be met |
| K-2 refusal at acceptance (the normal protection) | An illegal K extent that the command itself reveals (k = 0; k > KMAX; under B: `k_total` > KPRODUCT_MAX, or this block's k taking the running sum above `k_total` or above KPRODUCT_MAX) is REFUSED at command acceptance: the command has no effect, changes no PE state, consumes no table entry, and has no completion (docs/115 L-1). The refusal names its class (shape / product extent); the encoding is not fixed here |
| K-3 nothing illegal reaches the engine | Between admission and the engine's `start` no transformation may turn a legal `k` into an illegal one; the engine's `start` is issued only for admitted commands, with their `k` unchanged. This is the statement the engine proofs need (their assumption `a_shape`), now placed on a named component |
| K-4 a violation found after acceptance is a FAULT of the product, not a refusal | If an illegal extent can only be detected after acceptance (under B: the last block leaves `k_total` unreached or exceeded; an inconsistency between descriptor and data that the PE can observe), the affected product ends with a DEFINED INVALID outcome: no result visible, destination not sealed, every accepted block of it completed non-successfully (the finding block with the error, the others aborted: docs/115 L-5), its partition released (partition-local: AE-13). It never degrades into a successful completion |
| K-5 distinct outcomes | Normal progress (accepted, executed, DONE), REFUSAL (not accepted, no effect), FAULT (accepted, ended invalid by a detected violation), ABORT (accepted, ended by ABANDON / FLUSH / dependency) and RETIREMENT (the release of what the command held, in every one of the previous cases) are different, separately specified outcomes; none is expressed as another. In particular a refusal is not a completion and a fault is not a refusal |
| K-6 verification obligation | K-1 is to be VERIFIED on the implemented admission path together with the engine: (a) admission refuses every illegal `k` (all values of the field, not samples); (b) `start` implies an admitted command with unchanged `k`; (c) with (b) the engine proofs' assumption is a proved property of the integrated design, and only then is IO-K discharged |

## 5. Relation to the models and to the architecture reference

The software model pe2-n2.0 (docs/173) has the SEMANTIC outcome `INVALID_K_EXTENT` for both limits, with no result, agreeing by name with `aix-arch` reference 2.0 on the directed cases (a block of 129; K = 32,769; K = 32,768 legal). A semantic outcome in a model is not a hardware status: whether the PE reports an illegal extent as a refusal (K-2) or as a product fault (K-4) depends on when it can be known, which the model does not represent. `aix-arch` CF-2 / CF-3 (refusal against invalid product; a named outcome for excessive K) are answered by K-2, K-4 and K-5 as PROPOSALS.

## 6. What stays open

| | |
|---|---|
| **IO-K** | OPEN until K-6 is done on implemented RTL. No command admission exists in RTL; the engine has no check |
| `m`, `n` and mode legality | the same structure applies (the engine does not check them either; the proofs assume them); stated here for completeness, not elaborated |
| KPRODUCT_MAX | a candidate value; its adoption is part of the Architecture B decision |
| encodings, field widths, where the comparison sits, whether the engine gets a redundant assertion | not fixed, not proposed |
