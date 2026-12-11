# Secondary business case: automatic approval of small orders

## This does not change the recommendation: do not pilot

The original test failed twice. The rule saves 0.84 days against the 2.0 needed, and 2.41% of auto-approved orders later have a problem against the 1% allowed. This case cannot reverse that result.

All figures rest on made-up data and on assumptions in `assumptions.csv`. Each scenario combines several favourable or unfavourable guesses. They are not forecasts.

## Results

| | Conservative | Base | Optimistic |
|---|---|---|---|
| Days saved (needs 2.0) | 0.28 | 0.33 | 0.84 |
| Annual net benefit | -$10,504 | $1,085 | $27,912 |
| First-year return | -128% | -95% | 149% |
| Payback | not recoverable | 245 months | 4.8 months |
| Three-year total | -$68,432 | -$18,897 | $72,512 |
| One-time cash freed | $4,901 | $5,950 | $14,952 |

All results are modeled, and the three-year total is undiscounted. Even the optimistic scenario saves only 0.84 days, so the original test still fails. Its 39-minute review time is the original model's value, which I raised from 30 after seeing early results, so here it counts as the top of the range.

## What drives it

Two guesses matter most: how long a manual review takes (10 to 39 minutes) and how much of the released time is put to useful work (25% to 75%). In the base case, a 10-minute review loses $4,470 a year and a 44-minute review gains $16,447.

## Break-even (base case)

Net benefit reaches zero at about 510 released hours a year (570 modeled), or a 45% share of time put to use. Payback within 12 months is not reachable: it needs 1,717 hours, more than the approver hours used today.

## What is not counted

- The cost of problem orders that surface later. In the model, today's process has the same problems, so the rule neither adds to them nor catches them.
- The cost of a trial, of managing the change, or of handling exceptions in the new flow. Including them would make the case weaker.
- Released time is not payroll savings or job cuts. It is capacity, valued only for the share put to use.
- One-time cash is working capital, shown on its own line. It is never part of profit, return or payback.

## Change assumptions and rerun

The values in `assumptions.csv` were fixed before the calculation ran. To try others, edit that file and run:

```
python financial-analysis/business_case.py
python -m pytest -q
```

Results go to `financial-analysis/outputs/`.

## Sources

- Staff and analyst cost: US Bureau of Labor Statistics, Employer Costs for Employee Compensation, June 2026, Table 4.
- Licence prices: Microsoft Power Automate pricing, December 2026. The rest are illustrative assumptions.
