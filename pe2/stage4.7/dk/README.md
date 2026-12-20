# D-K′ intermediate source candidate (PE-2 Stage 4.7)

- `mx_stream_pk.v` is E2 (`pe2/stage4/rtl/mx_stream_p.v`, `b1e0f11`, unchanged) with only the D-K′ delta of docs/307 section 3: the whole legal PE shape (m, k, n) checked locally on every start, an illegal shape refused (`st_refused`), atomically, the other partition unaffected.
- Written only after the non-author review R-14 of the shape domain and refusal semantics (docs/307 section 3.7).
- **Not built, linted, simulated or formally executed under the Stage 4.7 release (docs/304).** Nothing instantiates it. The module is named `mx_stream_pk` so that it cannot stand in for E2.
- `tests/unit/test_pe2_s47_dk_candidate.py` checks, by reading text only, that the candidate differs from E2 in exactly the declared lines.
- Its evidence (KL-1 to KL-4) is phase P1 of docs/309, not authorized.
