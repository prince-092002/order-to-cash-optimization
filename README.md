# Order-to-Cash Process Optimization

**Result: in this model, do not pilot the order approval rule. Fix late payment first.** The rule saves 0.84 days of order-to-cash time against the 2.0 days needed (H1 fails). Of the orders it would auto-approve, 2.4% later turn out to have an exception, against a 1% limit (H3 fails).

## Contents

- [What this project is](#what-this-project-is)
- [Business problem](#business-problem)
- [Objective](#objective)
- [What I did](#what-i-did)
- [Results](#results)
- [Power BI report](#power-bi-report)
- [Charts and process maps](#charts-and-process-maps)
- [Project files](#project-files)
- [How to run it](#how-to-run-it)
- [Limitations and next steps](#limitations-and-next-steps)
- [References](#references)

## What this project is

A portfolio project in business analysis and reporting. It asks whether rule-based order approval would shorten order-to-cash enough to be worth a pilot. The company is fictional (a mid-size Chicago wholesale distributor) and all data is synthetic. The verdict follows from our assumptions; it is not evidence about a real company.

Status: analysis, process designs and the Power BI report are complete. The Power Automate flow is designed, not built. UAT is not signed off, and no real stakeholder has reviewed the work.

## Business problem

Order-to-cash is the time from a customer order to cash received. For a wholesaler it matters twice over. Unpaid invoices tie up cash already spent on stock and staff. Orders waiting in an approval queue are not shipped or billed, so the cash cycle starts late.

The question: would auto-approving clean, small orders shorten order-to-cash enough to justify a pilot? A second question: where does the process lose the most time?

## Objective

Three tests were written down before any to-be run:

- **H1 (primary, speed):** the medium scenario saves at least 2.0 days of order-to-cash time.
- **H2 (bottleneck):** approval is the largest controllable stage in the as-is process.
- **H3 (guardrail, risk):** at most 1% of auto-approved orders are later found to be exceptions.

A pilot needs H1 and H3 to pass. H2 shows where to look first.

## What I did

1. **Requirements** (skill: requirements). 11 user stories, 26 acceptance criteria; 25 pass, 1 is partial. [docs/requirements.md](docs/requirements.md)
2. **Process maps and approval design** (skill: BPMN). AS-IS and TO-BE maps; the rule is written as decision tables and Power Automate steps. [process/approval-rules.md](process/approval-rules.md), [process/as-is.bpmn](process/as-is.bpmn), [process/to-be.bpmn](process/to-be.bpmn)
3. **Synthetic data** (skill: Python). About 2,500 orders over 12 months, with planted problems: name casing, two date formats, blanks and duplicate rows. [src/generate.py](src/generate.py), [config/parameters.csv](config/parameters.csv)
4. **Cleaning and KPIs** (skill: SQL). SQLite queries clean the data and calculate the KPIs. [sql/01_clean.sql](sql/01_clean.sql), [sql/02_model.sql](sql/02_model.sql), [sql/03_kpis.sql](sql/03_kpis.sql)
5. **Scenario analysis** (skill: Python). A simulator runs 30 seeds for low, medium and high scenarios; only medium is pre-registered. [src/simulate.py](src/simulate.py), [outputs/hypothesis_verdict.csv](outputs/hypothesis_verdict.csv)
6. **Automated tests** (skill: Python). 68 pytest tests, all passing. A mutation check seeded 14 faults; the tests caught all 14. [tests/](tests/), [outputs/test_results.txt](outputs/test_results.txt), [outputs/traceability.csv](outputs/traceability.csv)
7. **Power BI report** (skill: Power BI). Two pages, with DAX measures and Power Query M, checked against expected values. [powerbi/measures.dax](powerbi/measures.dax), [powerbi/power_query.m](powerbi/power_query.m), [powerbi/expected_values.md](powerbi/expected_values.md)
8. **User acceptance testing** (skill: UAT). 17 cases from stakeholder roles; 16 pass, 1 is partial. Not signed off. [uat/uat_cases.csv](uat/uat_cases.csv), [docs/uat_results.md](docs/uat_results.md)

## Results

| Test | Threshold | Result (30-seed mean) | Pass or fail |
|---|---|---|---|
| H1 (primary): days saved, medium scenario | at least 2.0 days | 0.84 days (seed range 0.64 to 1.10) | Fail |
| H2 (bottleneck): approval is the largest controllable stage | approval largest | Approval 0.96 days; late payment 5.27 days. Approval is largest in 0 of 30 seeds | Fail: late payment comes first |
| H3 (guardrail): auto-approved orders later found to be exceptions | at most 1% | 2.41% (seed range 1.55% to 3.71%). Same orders under today's process: 2.41% | Fail |

The H3 rate is total risk, not added risk. The same orders show 2.41% under today's process, by construction in the model.

**Recommendation.** H3 fails, so the pre-registered rule says do not pilot. H2 puts late payment first. The model does not test a late-payment fix.

**Break-even and what would change it** (exploratory; does not change the verdict):

- If manual reviews took about 12% longer (median 0.73 hours, not 0.65), H1 would pass. H3 would still fail, so the answer stays "do not pilot".
- H3 would pass only if hidden exceptions on small orders were about 1.5% (assumed 3.5%), or if about 74% were caught at order entry (assumed 35%). H1 would still fail, which gives "do not prioritise". A pilot needs both to pass.

**Money case** (illustrative, medium scenario, at an assumed 7% financing rate): about $15,000 one-time cash freed and about $1,000 a year financing saving.

Not pre-registered: in the model, approver hours fall from about 2,140 to 1,000 a year. This follows from our assumed review time and the share auto-approved. It is capacity, not cash, and does not change the 'do not pilot' result. It could be a hypothesis for a future test on real data.

## Power BI report

The report is built: [powerbi/order_to_cash.pbix](powerbi/order_to_cash.pbix), with the source as a Power BI project in [powerbi/order_to_cash.pbip](powerbi/order_to_cash.pbip).

![Power BI report, page 1: order-to-cash KPIs and stage bars for seed 1](powerbi/screenshots/page1.png)

Page 1 (seed 1, the published dataset): mean order-to-cash is 47.63 days, and the bottleneck card reads late payment at 6.26 days.

![Power BI report, page 2: scenario results against the 2.0-day test, using 30-seed means](powerbi/screenshots/page2.png)

Page 2 (30-seed means): all three scenarios fail H1 and H3. Late payment averages 5.27 days.

The two late-payment figures differ on purpose. Page 1 shows seed 1 (6.26 days); page 2 shows the 30-seed mean (5.27 days).

## Charts and process maps

![Bar chart of mean days per stage in the as-is process, with late payment highlighted](outputs/chart_stage_breakdown.png)

Figure 1 (30-seed means). Late payment (5.3 days) is the largest controllable stage. Contractual terms (34.5 days) is larger but fixed by contract.

![Bar charts of days saved by scenario against the 2.0-day threshold, and the split between approval and total saving](outputs/chart_asis_vs_scenarios.png)

Figure 2. No scenario reaches the 2.0-day line. Approval gives about 0.78 of the 0.84 days in the medium case.

![Two charts: days saved against manual review time, and later exceptions against hidden-exception rate, each with its threshold line](outputs/chart_breakeven.png)

Figure 3. Break-even. H1 passes once median review time passes about 0.73 hours. H3 passes only below about 1.5% hidden exceptions. H3 still fails where H1 passes.

![Column chart of open invoices by days past due at the as-of date](outputs/chart_ar_aging.png)

Figure 4 (seed 1). Most open balance (217 invoices, about $528,000) is not yet due. Past-due balances are small.

[![AS-IS approval phase: a person reviews every order, the Order Desk for normal orders and the Credit Controller for flagged ones](process/as-is-approval.png)](process/as-is.png)

Figure 5. Today a person reviews every order: the Order Desk, or the Credit Controller if the order is flagged. Click the image for the full map.

[![TO-BE approval phase: orders that meet all four conditions are auto-approved; others wait in a queue with a one-working-day timer](process/to-be-approval.png)](process/to-be.png)

Figure 6. Orders that meet all four conditions are auto-approved and logged. Others go to a queue with a one-working-day timer. Click the image for the full map.

## Project files

| Path | What it is for |
|---|---|
| [docs/](docs/) | One-page summary, requirements and decision log, data dictionary, UAT results. |
| [config/parameters.csv](config/parameters.csv) | Every assumption, tagged. |
| [data/raw/](data/raw/) | Synthetic raw files. `run_all.py` builds the SQLite database from them. |
| [src/](src/) | Data generator, 30-seed simulator, database build and charts. |
| [sql/](sql/) | Cleaning, data model and KPI queries. |
| [process/](process/) | AS-IS and TO-BE BPMN maps, PNG images, approval rules, map build script. |
| [uat/uat_cases.csv](uat/uat_cases.csv) | 17 UAT cases. |
| [outputs/](outputs/) | Verdict, scenarios, break-even, money case, KPI files, traceability, test logs, charts. |
| [powerbi/](powerbi/) | The report (.pbix), its source project (.pbip), DAX, Power Query M, theme, expected values, build guide, screenshots. |
| [tests/](tests/) | pytest suite and mutation check. |
| [run_all.py](run_all.py), [requirements.txt](requirements.txt) | One-command rebuild, and Python packages. |

## How to run it

From the project folder, in Python 3.12:

```
pip install -r requirements.txt
python run_all.py
python -m pytest -q
```

Run `run_all.py` before pytest, because the tests read the outputs it writes. `run_all.py` takes about 2 minutes. To open the Power BI report, follow [powerbi/build_guide.md](powerbi/build_guide.md).

## Limitations and next steps

- The company and data are fictional. The results show what the assumptions imply, not what a real company would save.
- Thresholds were fixed before any to-be run, but AS-IS results had already been seen. So the H2 result was known, and the H1 and H3 failures were predictable.
- Key inputs have no public source: the 2,500 threshold, hidden-exception rates, review times, the SLA rescue rate and the duplicate match key.
- Two AS-IS values changed after a first look at the results: the manual review median (0.5 to 0.65 hours) and the customer lateness bias (+2 to -3 days). Both move H1 or H2 toward passing ([decision log](docs/requirements.md#12-decision-log)).
- AC-08 is partial: in the published dataset, 1 of 34 duplicate orders was missed.
- An earlier draft showed about a 1.8-day cut. It is not evidence.
- Public holidays are ignored.
- UAT is not signed off, and no real stakeholder has reviewed the work. The RACI roles are not agreed.
- The Power Automate flow is designed, not built or tested.

Next steps:

1. Get a real order-to-cash extract and study late payment first: payment terms, payment runs and late-paying customers.
2. Ask the Finance Controller to review the requirements and the pre-registered test.
3. If the scenario file changes, re-run the export and check scripts, then check the report against [powerbi/expected_values.md](powerbi/expected_values.md).
4. Test the approval rule on real data only if H1 and H3 both pass with real inputs.

## References

- **OCEL 2.0 Order Management event log**, Creative Commons Attribution 4.0 (CC BY 4.0). https://zenodo.org/records/8428112. The activity structure of the synthetic event log was informed by this log.
- **DSO benchmarks.** Vendor and trade sources. Directional only.
  - ERP Software Blog, "AR Benchmarks by Industry: DSO Averages, Formulas and Variants." Vendor article. https://erpsoftwareblog.com/2026/10/ar-benchmarks-by-industry/
  - Resolve Pay, "Average DSO for Plumbing Supply: Industry Benchmarks (2026)." Vendor article. https://resolvepay.com/blog/average-dso-plumbing-supply
- **BPMN 2.0 specification**, Object Management Group (OMG). The notation used for the process maps.
- **Tools used:** Python (https://www.python.org/), pandas (https://pandas.pydata.org/), NumPy (https://numpy.org/), Matplotlib (https://matplotlib.org/), SQLite (https://www.sqlite.org/), pytest (https://docs.pytest.org/), Power BI (https://learn.microsoft.com/en-us/power-bi/fundamentals/power-bi-overview).
