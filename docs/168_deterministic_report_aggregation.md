# 168. Deterministic report aggregation: versioned module, migration of the PE-2 generators, tests

> Status: RECORD (docs/161 item 9). The docs/87 erratum (docs/159) is accepted by the owner. **Historical generation behaviour and historical artifacts are preserved: no PE-1.5 report generator, no document of the closure package and nothing at the tag `pe1_5-conditional-closure` (`be36f63`) is changed or regenerated. No Docker regression invocation was made.**

## 1. The module: `tools/report_agg.py`, VERSION 1.0

| | policy fixed by version 1.0 |
|---|---|
| value | a recorded quantity is the DECIMAL number written in the record: an integer, a decimal literal, or a binary64 taken as its shortest round-trip text (what a JSON record holds). The hidden binary digits of a float are not used. NaN, infinities and booleans are refused |
| sum | exact: the mathematical sum of those decimal values (rational arithmetic). Independent of operand order and of the interpreter's float summation |
| ratio, percentage | exact rational of exact values; a zero denominator is an error (a percentage of a zero base is written "-") |
| rounding | ONCE, at display, to a stated number of decimals, to nearest, **ties to even** |
| display | fixed decimals, no exponent notation, no negative zero |

A later change of any of these is a new VERSION; a generator states the version it uses.

## 2. Migration

| generator | status |
|---|---|
| `tools/pe2_s2_report.py` (docs/146) | MIGRATED to `report_agg` 1.0. It already used exact decimal sums and ties-to-even through local helpers; the helpers are replaced by the module. **docs/146 regenerates byte-identical** (`--check`: up to date) |
| `tools/pe2_rt_report.py` (docs/157) | MIGRATED (fractions of counts). **docs/157 regenerates byte-identical** |
| generators written from now on | use `report_agg`; a float `sum` or a `%.Nf` format of a computed float in a new generator is a defect |
| `tools/pe1_5*_report.py` and the other generators of the PE-1.5 closure snapshot | **NOT migrated, deliberately.** Their documents are part of the closure package; the fixed regression (`make pe1_5d-reports`, Python 3.11) must keep reproducing them, the historical 271 of docs/87 included. The one cell that a deterministic policy would change is recorded in the erratum docs/159 and nowhere else |
| `tools/pe2_s1*`, P4.1 and earlier PE-2 generators whose documents are accepted records | not changed (their documents are records of reviews already held); none of them was found to depend on a float tie (not exhaustively audited: only the nine generators of the PE-1.5 regression were, docs/144) |

## 3. Tests: `tests/unit/test_report_agg.py` (four tests)

| test | content |
|---|---|
| the docs/87 cell | the eight recorded durations sum to exactly 543/2; displayed 272; the same for 200 random orders and for 2,000 permutations; the historical left-to-right binary64 arithmetic gives 271.49999999999994 -> 271 in the recorded order and BOTH 271 and 272 across permutations (the order dependence the module removes) |
| exact half-way cases | 0.5, 1.5, 2.5, 3.5, their negatives, 271.5, 272.5, a 20-digit tie, and ties at one, two and three decimals (0.125, 0.375, 2.675, 1.005, 0.05, 0.15, 0.25, 0.45, 0.0005, 0.0015) round to even; 2.675 at two decimals gives 2.68 where the binary64 format gives 2.67; values just beside a tie go to their side; rational ties |
| order and interpreter independence | 300 random lists of mixed magnitude and precision: the sum is the same in recorded, reversed, sorted and shuffled order and equals the rational sum of the decimal texts; a list on which float summation loses a term; `0.1` ten times is exactly 1 |
| ratios, percentages, refusals | the percentages quoted in the Stage 2 documents reproduce (103 -> 117 is +13.6 %; 272 -> 263 is -3.3 %); a tie in a percentage goes to even; NaN, infinity, booleans and non-numbers are refused; division by zero is an error |

## 4. Not done

No historical document was regenerated. No report tool of the closure snapshot was edited. A corrected docs/87 was not issued beyond the erratum.
