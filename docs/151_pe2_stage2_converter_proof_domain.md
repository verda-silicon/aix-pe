# 151. PE-2 Stage 2: the exact domain and meaning of the converter result (`conv_equiv`)

> Status: CLARIFICATION (docs/149 item 5). No check was run for it. The Stage 2 summary said the converter equivalence was "ESTABLISHED for every input"; that wording is too broad without its domain and is corrected here. **AE-1 (full legal-range W = 56 converter correctness) is NOT discharged, in whole or in part; it remains a separate Stage 5 obligation.**

## 1. The statement that was proved

`formal/pe2_s2/conv_eq.sv`, check `conv_equiv` (combinational, one step, ESTABLISHED in 17.2 s; one assertion, no assumption; model of the unmodified pinned `rtl/matrix/win2f32.v`):

> for every signed 48-bit value `a`, every signed 11-bit `ebase`, and every combination of the three special flags: `win2f32 #(.W(56))` applied to the 56-bit SIGN EXTENSION of `a` produces the same 32 output bits as `win2f32 #(.W(48))` applied to `a`.

| question (owner) | answer |
|---|---|
| input width and domain proved | `a`: all 2^48 two's-complement values, -2^47 to 2^47 - 1 (including -2^47, whose magnitude 2^47 does not fit a signed 48-bit positive). `ebase`: all 2^11 values, -1024 to 1023. Flags `f_nan`, `f_pinf`, `f_ninf`: all 8 combinations. 2^62 input points in all, covered completely by the solver (no sampling, no assumption) |
| legal input domain of the engine | a subset of the above: in the existing engine `ebase` is derived from the row and column exponent maxima of a job and the accumulator is bounded by K x 65,025 x 2^24 < 2^47 for K <= 128. The proof does not depend on these restrictions; it holds on the whole port domain |
| reference-scale assumptions | NONE in the proof: `ebase` is a free input. Consequently the proof says nothing about whether a particular reference scale is legal or produces a representable result; it only says both widths answer alike. The legal reference range of Architecture B (each reference 1 to 254, `aix-arch` docs/70 AE-1) is not modelled |
| sign-extended W = 48 values only? | **YES.** The 56-bit converter is exercised only on the 2^48 inputs whose upper nine bits are all equal: 2^48 of its 2^56 input values, a fraction of 2^-8 |
| full legal W = 56 domain? | **NO.** The 2^56 - 2^48 values with a magnitude of 2^47 or more (other than -2^47), which only a multi-block product can produce, are not covered by any Stage 2 check. For those values the leading-one search over bit positions 47 to 55, the shift amounts they imply, and guard and sticky bits drawn from a 56-bit magnitude are exercised by nothing here. The canary only shows that such inputs change the output (as they must) |
| differential or independent correctness? | **DIFFERENTIAL ONLY.** The property is equality of two instances of the same source text at two parameter values. It does not compare either converter with an independent specification of rounding. If `win2f32` rounds some input wrongly at W = 48, the proof shows the W = 56 instance rounds the sign-extended input wrongly in the same way. The converter's agreement with the numerical reference rests on the simulation benches (bit-exact against the reference model on the workloads run), not on this proof |
| rounding | the proof covers, differentially, every rounding situation a 48-bit magnitude can produce: round-to-nearest-even with guard and sticky at every shift distance, the carry out of rounding, and the three shift branches of the source (left shift, right shift, shift beyond the width). The last branch has a different threshold at the two widths (`sh > 48` against `sh > 56`); the proof shows the outputs agree nevertheless on sign-extended inputs |
| overflow | covered differentially: the overflow outputs (`e > 127`, and overflow after rounding) agree; the cover `c_overflow` (overflow to infinity without a flag) is reached. Whether the overflow threshold is the correct one is not shown |
| underflow, subnormals | covered differentially: the gradual-underflow path (`lsb_exp` clamped at -149) and total underflow agree; the cover `c_subnormal` is reached. Correctness of the subnormal results against a specification is not shown |
| signed zero | covered differentially, and by reading of the source (not a checked property): an accumulator of exactly zero gives +0 (`32'h00000000`) regardless of anything else; a non-zero NEGATIVE accumulator whose magnitude rounds to zero gives -0 (sign bit set, zero exponent and fraction), a positive one +0. Both widths do the same on sign-extended inputs. Whether these are the intended zero signs for a product is a contract question (AE-15, `aix-arch` CF-9), not decided here |
| special flags | covered differentially: NaN (also for both infinities together), +infinity, -infinity override the numerical path identically |
| nonvacuity | four covers reached at step 0 (negative normal result, subnormal, overflow, top magnitude bit of the 48-bit window in use); canary found (upper bits that are not the sign extension change the result) |

## 2. Corrected wording for the record

Where docs/146 and docs/148 say the converter equivalence is established "for every input" or "complete", read: **"DIFFERENTIAL equivalence of the W = 56 and W = 48 converters, complete over the whole W = 48 input domain (all 48-bit values, all `ebase`, all flags), the W = 56 converter being driven with sign-extended values only."** docs/146 is a generated document of the Stage 2 record and is not edited; this document carries the correction, and docs/160 repeats it.

## 3. What remains, and where

| obligation | status | where |
|---|---|---|
| AE-1: `win2f32` at W = 56 gives the reference rounding for EVERY value a legal product can produce (magnitude below 2^55, and -2^55), at every legal reference pair | **NOT STARTED. Not covered by Stage 2. Not discharged by compatibility evidence** | Stage 5, as a separate obligation with a separately reviewed verification plan and budget (owner's assignment; docs/101 section 10) |
| independent numerical correctness of the converter at W = 48 | simulation evidence only (the benches' bit-exact comparison with the reference model) | not a Stage 2 item; relevant to AE-1's method: a proof against an independent specification would cover both widths |
| converter under Architecture B's reference metadata (out-of-range references, product-wide scale) | not implemented, not studied | stages 3 to 5, not authorized |

A note for the AE-1 plan, from this stage's experience: the differential check over 2^62 points closed in 17 s, so a combinational proof of the 56-bit converter against an independent arithmetic specification (leading-one position, exact shifted value, round-to-nearest-even stated as an inequality on the exact value) is likely to be tractable in the same flow; that is an expectation, not a result.
