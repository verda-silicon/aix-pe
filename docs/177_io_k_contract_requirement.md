# 177. IO-K: requirement text approved for the next PE-2 contract amendment (not yet applied; implementation and verification OPEN)

> Status: the owner ACCEPTED the responsibility partition of docs/172 in principle and APPROVED IO-K for inclusion in the next PE-2 contract amendment as a MANDATORY requirement (docs/175 item 5). This document is the requirement text prepared for that amendment, with the owner's additions (overflow-safe extent validation; identity and descriptor consistency; separate refusal, fault, abort and retirement semantics). **It is not the amendment: `docs/128` (implementation contract) and `docs/115` are not edited here, no hardware status encoding, field width or signal is fixed, no admission logic is implemented, no functional RTL is modified. IO-K implementation and verification remain OPEN.** Architecture A remains normative; nothing here adopts Architecture B.

## 1. Requirement IO-K (mandatory)

**An illegal K extent must not produce a successful result.** The issuer owns legal job construction and descriptor consistency. PE command admission owns local K-extent legality. The engine executes accepted legal jobs.

| | requirement | owner of the requirement |
|---|---|---|
| IOK-1 | no result element becomes observable, no destination is sealed and no completion reports success for a command, or a product containing a command, whose K extent is illegal | the PE as a whole |
| IOK-2 | every engine job has 1 <= k <= **KMAX**, the engine's build parameter (128 in the candidate). k = 0 is illegal | admission (local check); issuer (never constructs otherwise) |
| IOK-3 | where product-wide accumulation applies (Architecture B only, not adopted): the K extents of the blocks of one logical product sum to the declared total, and neither the running sum nor the total exceeds **KPRODUCT_MAX**. KPRODUCT_MAX is a different limit from KMAX, with a different reason (accumulator range per product against buffer size and accumulator range per block); it is a candidate value until B is decided. Under Architecture A only IOK-2 applies | admission (running sum, PE-local state); issuer (declared total, block sequence) |
| IOK-4 **overflow-safe extent validation** | every comparison of an extent with a limit is made on the WHOLE field as received and in a form that cannot wrap: all bits of the `k` field take part (a value whose low bits alone look legal is illegal); a running sum is compared before it is stored, in a width that holds limit plus field maximum, or as `k <= limit - sum`; no extent is truncated, wrapped or saturated into a legal value on the way from the command to the engine's `start` | admission |
| IOK-5 **identity and descriptor consistency** | the `k` of a command equals the extent of the operand ranges its descriptors name; the blocks of one product carry one product identity, consecutive block indices, the same declared total and the same destination (and, under B, the same window and reference set); a block that contradicts the identity of the product it claims is illegal. What admission can see in the command and in PE-local state it checks; what only the issuer can know (whether the data has that extent) is the issuer's guarantee and is never the only barrier | issuer (construction); admission (what is locally visible) |
| IOK-6 nothing illegal reaches the engine | the engine's `start` is issued only for an admitted command, with its `k` (and `m`, `n`) unchanged between admission and `start`. This is the property the engine proofs assume (`a_shape0`, `a_shape1`) | admission and everything between it and the engine |
| IOK-7 **separate outcomes** | REFUSAL: not accepted; no effect, no PE state changed, no table entry consumed, no completion. FAULT: accepted, then ended invalid by a detected violation; no result visible, destination not sealed, the product's accepted blocks completed non-successfully. ABORT: accepted, then ended by abandon, flush or a failed dependency. RETIREMENT: the release of whatever the command held, required in every one of the cases. Normal completion is a fifth, distinct outcome. None is expressed as another: a refusal is not a completion, a fault is not a refusal, an abort is not a fault | PE |
| IOK-8 when each applies | an illegal extent the command itself reveals (IOK-2; IOK-3 against the running sum or the limit; IOK-5 against local state) is REFUSED at acceptance. One that can only be known after acceptance (the last block leaves the declared total unreached or exceeded; an inconsistency the PE observes later) is a FAULT of the product. Neither degrades into a successful completion | PE |
| IOK-9 verification | on the implemented admission path together with the engine: (a) admission refuses every illegal value of the field, exhaustively over the field, not by samples; (b) `start` implies an admitted command with unchanged shape; (c) the comparisons are overflow-safe (IOK-4) at the field's extreme values; (d) the outcomes of IOK-7 are distinguishable at the PE boundary. Only with (a) and (b) proved on the integrated design is the engine proofs' assumption a property instead of an assumption | implementation stage that adds admission |

Not fixed by this text: status encodings, field widths, where the comparators sit, whether the engine also carries a redundant assertion, the capability mechanism by which the issuer learns KMAX and KPRODUCT_MAX.

## 2. What depends on it today

Every engine-level proof in this repository ASSUMES a legal shape at `start`: the job-length invariant (docs/163, docs/171, docs/176), through it the cell proofs' term bound and the W = 48 / W = 56 composition, and the Stage 1 interface assertions. **Assuming a legal `k` in a proof harness does not discharge IO-K.** The engine (`rtl/matrix/mx_stream.v`, unchanged) compares nothing with KMAX.

## 3. Status

| | |
|---|---|
| requirement | APPROVED FOR INCLUSION in the next PE-2 contract amendment, mandatory (owner, docs/175 item 5) |
| contract text | NOT YET AMENDED (`docs/128`, `docs/115` unchanged); this document is the text to carry in |
| implementation | **OPEN.** No command admission exists in RTL; none is added here |
| verification | **OPEN** (IOK-9) |
| architecture side | `aix-arch` CF-2 / CF-3 (refusal against invalid product; a named outcome for excessive K) are answered by IOK-7 / IOK-8 from the PE side; `aix-arch` is not modified |
