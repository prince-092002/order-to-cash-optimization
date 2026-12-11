# Expected values for the Power BI report

Taken from `data\o2c.db` (tables `kpi_summary`, `kpi_stage`, `ar_aging`) and `outputs\scenario_results.csv`, with every slicer cleared (Open Balance and Open Invoices also ignore the Order month slicer by design). `powerbi\verify_export.py` recomputes each one in pandas from the exported CSVs. If the scenario file is regenerated, re-run `export_tables.py` and `verify_export.py` and update the page 2 and page 3 tables. Pages 1 and 2 are synthetic data; the verdict follows from our assumptions; it is not evidence about a real company. Page 3 uses real public records.

## Page 1 (one simulated year, seed 1)

| Measure | Value on the card | SQL source |
|---|---|---|
| Orders Received | 2,500 | kpi_summary Orders |
| Paid Orders in KPI Population | 2,189 | kpi_summary Paid |
| KPI-01 Mean O2C Days | 47.63 | 47.634956 |
| KPI-03 Auto-approved Share | 0.0% (AS-IS has no auto approvals) | 0 |
| KPI-03x Rule-eligible Share | 60.4% | 0.603600 |
| KPI-04 Missed-exception Rate | blank (no auto-approved orders in AS-IS) | n/a |
| KPI-04x Later-exception Rate (rule-eligible) | 3.6% | 0.036448 |
| KPI-05 SLA Breach Rate (card "Orders decided after 1 day") | 19.8% | 0.198000 |
| KPI-06 Invoice Error Rate | 3.2% | 0.031739 |
| KPI-07 On-time Payment Share | 31.4% | 0.314299 |
| Open Balance | $570,953.87 | sum of ar_aging.balance |
| Open Invoices | 237 | sum of ar_aging.invoices |

Mean days per stage (paid population, Stage chart):

| Stage | Mean days |
|---|---|
| Approval | 0.96 |
| Fulfilment | 2.43 |
| Invoicing | 2.76 |
| Contractual terms | 35.23 |
| Late payment | 6.26 |

Stage means add up to KPI-01 (0.96 + 2.43 + 2.76 + 35.23 + 6.26 = 47.64, rounding). Bottleneck Label reads: `Bottleneck: Late payment, 6.26 days` (the largest controllable stage). Contractual terms is larger but not controllable.

AR aging (Open Balance by AgingBucket; the buckets add up to $570,953.87):

| Bucket | Invoices | Balance |
|---|---|---|
| Not yet due | 217 | $527,720.95 |
| 1-30 | 14 | $32,259.77 |
| 31-60 | 5 | $10,356.26 |
| 61-90 | 1 | $616.89 |
| Over 90 | 0 | no bar |

## Page 2 (average of 30 simulated years)

| Scenario | Days saved (average) | Speed result | Approved orders with a later problem (average) | Safety result | Auto-approved share |
|---|---|---|---|---|---|
| Cautious | 0.81 | Not met | 3.1% | Not met | 60.1% |
| Expected (the test) | 0.84 | Not met | 2.4% | Not met | 59.7% |
| Optimistic | 0.87 | Not met | 1.7% | Not met | 59.2% |

Thresholds: speed needs at least 2.00 days saved, safety allows at most 1.0%. Only the Expected scenario is the test. (Cautious, Expected, Optimistic = `low`, `medium`, `high` in `scenario_results[scenario]`; the label column is `ScenarioLabel`.)

Verdict Headline must read: `Do not pilot the rule. Check the company's own records next.`

The three lines under it:

- Speed: `Speed: saves 0.84 days, needed 2.0. Not met.`
- Safety: `Safety: 2.4% of approved orders later have a problem, limit 1.0%. Not met.`
- Stage: `In the model, late payment is the longest fixable delay (5.27 days; approval 0.96).`

Verdict Text is the four texts above joined with single spaces.

Page 1 stage means are one simulated year (late payment 6.26 days); the stage line uses the 30-year average (late payment 5.27 days). The two differ on purpose.

## Page 3 (real City of Los Angeles records)

Source: `real-data-check\outputs` (comparison.csv, size_comparison.csv, late_payment.csv), exported by `export_tables.py` to `powerbi\data\real_compare.csv` and `real_facts.csv`. Slicers do not apply. `verify_export.py` asserts every number below.

| Item | Value |
|---|---|
| Real Intro Line | `6,981 real invoices from the City of Los Angeles, covering one year.` |
| Table, order to invoice (days, my model vs Los Angeles) | 6.1 vs 31.8 |
| Table, invoice to due date | 34.5 vs 34.6 |
| Table, paid after due date | 5.3 vs 1.6 |
| Column chart, invoices up to $2,500 | share of invoices 64.2%, share of money 7.0% |
| Bar chart, paid on time / paid late | 90.3% / 9.7% |
| Real Note | `The city may pay better than a private customer and seems to set its own due dates. Against a plain 30 days, 25.7% were late. The records do not show approval, so they cannot test the rule.` |
| Footer | `Source: City of Los Angeles open data, fiscal year 2026 (CC BY 4.0)` |
