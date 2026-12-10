# Expected values for the Power BI report

Taken from `data\o2c.db` (tables `kpi_summary`, `kpi_stage`, `ar_aging`) and `outputs\scenario_results.csv`, with every slicer cleared (Open Balance and Open Invoices also ignore the Order month slicer by design). `powerbi\verify_export.py` recomputes each one in pandas from the exported CSVs. If the scenario file is regenerated, re-run `export_tables.py` and `verify_export.py` and update the page 2 table. Synthetic data; the verdict follows from our assumptions; it is not evidence about a real company.

## Page 1 (seed 1)

| Measure | Value on the card | SQL source |
|---|---|---|
| Orders Received | 2,500 | kpi_summary Orders |
| Paid Orders in KPI Population | 2,189 | kpi_summary Paid |
| KPI-01 Mean O2C Days | 47.63 | 47.634956 |
| KPI-03 Auto-approved Share | 0.0% (AS-IS has no auto approvals) | 0 |
| KPI-03x Rule-eligible Share | 60.4% | 0.603600 |
| KPI-04 Missed-exception Rate | blank (no auto-approved orders in AS-IS) | n/a |
| KPI-04x Later-exception Rate (rule-eligible) | 3.6% | 0.036448 |
| KPI-05 SLA Breach Rate | 19.8% | 0.198000 |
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
| Late payment (signed) | 6.26 |

Stage means add up to KPI-01 (0.96 + 2.43 + 2.76 + 35.23 + 6.26 = 47.64, rounding). Bottleneck Label reads: `Bottleneck: Late payment, 6.26 days` (the largest controllable stage). Contractual terms is larger but not controllable.

AR aging (Open Balance by AgingBucket; the buckets add up to $570,953.87):

| Bucket | Invoices | Balance |
|---|---|---|
| Not yet due | 217 | $527,720.95 |
| 1-30 | 14 | $32,259.77 |
| 31-60 | 5 | $10,356.26 |
| 61-90 | 1 | $616.89 |
| Over 90 | 0 | no bar |

## Page 2 (30-seed mean and seed 1)

| Scenario | H1 days saved, 30-seed mean | H1 seed 1 | H1 result | H3 rate, 30-seed mean | H3 seed 1 | H3 result | Auto-approved share (30-seed mean) |
|---|---|---|---|---|---|---|---|
| low | 0.81 | 0.75 | FAIL | 3.1% | 3.1% | FAIL | 60.1% |
| medium | 0.84 | 0.78 | FAIL | 2.4% | 2.2% | FAIL | 59.7% |
| high | 0.87 | 0.85 | FAIL | 1.7% | 1.6% | FAIL | 59.2% |

Thresholds: H1 needs at least 2.00 days, H3 allows at most 1.0%. Only the medium scenario is pre-registered.

Verdict Text must read:

`H1 FAIL: the medium scenario cuts 0.84 days against the 2.0 needed. H3 FAIL: 2.4% of auto-approved orders later prove to be exceptions against a 1.0% limit. H2 FAIL: the largest controllable stage is Late payment (5.27 days); approval is 0.96 days. Recommendation: Do not pilot. Work on late payment first.`

Page 1 stage means are seed 1 (late payment 6.26 days); the H2 sentence uses the 30-seed mean (late payment 5.27 days). The two differ on purpose.
