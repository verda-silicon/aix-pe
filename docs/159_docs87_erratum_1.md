# 159. Erratum 1 to docs/87 (PE-1.5 stage f.3 results): the `seconds` cell of group `own`

> Status: ERRATUM, separately versioned (docs/149 item 10). **docs/87 is NOT edited; its historical value 271 and the procedure that generated it are preserved**, as are the closure snapshot at `be36f63`, the original report tool and every record. This erratum is the place where the corrected value is stated. No Docker invocation and no solver run was made for it.

## 1. The cell

docs/87, table of recorded groups, row `own`, column `seconds`: **271** (historical). The cell is the sum of the recorded durations of the group's eight checks, formatted to an integer by the generator (`tools/pe1_5f3_report.py`, `f"{sum(r['seconds'] for r in d['rows']):.0f}"`).

| recorded durations of the eight checks (seconds, one decimal, as written in the ledger) | 19.3, 86.6, 5.5, 38.5, 91.0, 21.9, 7.3, 1.4 |
|---|---|
| exact mathematical sum | **271.5** exactly (a tie between 271 and 272) |
| historical computation (Python 3.11, built-in `sum`: binary64 additions from left to right) | 271.49999999999994, because the binary64 values nearest to the decimals do not add exactly; printed as **271** |
| Python 3.12 and later (built-in `sum` uses compensated summation) | 271.5; printed as **272** |
| `math.fsum` (correctly rounded sum of the binary64 operands) | 271.5; printed as 272 |
| exact decimal sum of the recorded values | 271.5; nearest integer, ties to even: 272; ties away from zero: 272 |

## 2. The intended rounding policy, determined before choosing a value

The generator's intent is visible in its code: the total of the recorded durations, displayed to the nearest integer. Its format operator rounds the value it is given to nearest, ties to even. Nothing in the generator or in docs/86 and docs/87 asks for truncation or for a particular order of floating-point additions; the left-to-right binary64 order is an accident of the interpreter version, shown by the fact that the same source prints a different integer under Python 3.12. The recorded quantities are decimal numbers with one decimal place. The policy that states the intent without depending on an interpreter is therefore: **the exact sum of the decimal values as recorded, rounded once to the nearest integer, ties to even** (the deterministic policy of docs/144 section 2, already used for new reports).

Under that policy the value is 271.5 -> **272**. It is not selected because it is 272: the tie resolves to 272 under ties-to-even (272 is even) and equally under ties-away-from-zero, and every summation method other than naive left-to-right binary64 gives 272. Only the historical arithmetic gives 271, by an error of 6 x 10^-14 in the binary sum that happens to fall on a tie.

## 3. Corrected value

| | historical (docs/87, preserved) | corrected (this erratum) |
|---|---|---|
| group `own`, `seconds` | 271 | **272** |

The difference is one unit in a displayed duration. No result class, count, verdict, budget conclusion or acceptance statement of docs/87 depends on it.

## 4. Other report cells

`tools/pe1_5_sum_audit.py` (results `results/pe1_5_docker/sum_audit.json`, run in a scratch clone of the tag for docs/144) regenerated the documents of all nine PE-1.5 report generators of the fixed regression under four aggregation policies. There are 24 source locations that sum floating-point values. Under the exact-decimal policy, and equally under compensated summation and `fsum`, **exactly one generated cell differs from the committed documents: this one.** Under naive summation none differs (that is the historical procedure). No total, percentage or derived statement elsewhere changes. Documents outside those nine generators were not regenerated; none of them is known to derive a displayed value from this sum.

## 5. What this erratum does not do

It does not change docs/87, the tag, the report tool or the regression: the fixed regression (`make pe1_5d-reports`) continues to reproduce the historical document, 271 included, in the pinned Python 3.11 environment (docs/144), and must continue to. A corrected report TOOL is not issued; if the owner wants the generators moved to the deterministic policy, that is a separately versioned tool change with its own regression record, not part of this erratum.
