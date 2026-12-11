[Back to the project README](../README.md)

# Technical guide

**Current advice (from the README):** do not pilot the order approval rule. Look at the company's own order, invoice and payment records before spending anything on late payment.

Two sources advise differently, so they are kept apart here.

- **What the model's pre-set rule said:** do not pilot, and fix late payment first. The rule saves 0.84 days against the 2.0 needed (H1 fails). Of the orders it would auto-approve, 2.4% later had an exception, against a 1% limit (H3 fails). Late payment was the largest controllable stage, at 5.27 days (H2).
- **The advice after the real-records check:** do not pilot. Late payment was not confirmed as the main delay, so look at the company's own records first. See [Check against real records](#check-against-real-records).

The model's numbers and tests are unchanged by the real-records check.

## What this project is

A portfolio project asking whether rule-based order approval would shorten order-to-cash enough to justify a pilot, and where the process loses the most time. The company is fictional (a mid-size Chicago wholesale distributor) and its data is synthetic.

Status: analysis, process maps and the real-records check are done. The Power BI report has three pages. The connected Power Automate flow is designed, not built; a local prototype has run on made-up orders. UAT is not signed off, and no real stakeholder has reviewed the work.

## Pass marks

Set after the as-is results had been seen, and before any to-be run:

- **H1 (speed):** the medium scenario saves at least 2.0 days.
- **H2 (bottleneck):** approval is the largest controllable stage. It is not.
- **H3 (guardrail):** at most 1% of auto-approved orders later turn out to be exceptions.

A pilot needs H1 and H3 to pass. Two as-is values changed after a first look; see the [decision log](requirements.md#12-decision-log).

## Method

1. **Requirements:** 11 user stories and 26 acceptance criteria; 25 pass, AC-08 is partial. [requirements.md](requirements.md)
2. **Process maps:** AS-IS and TO-BE BPMN, with the rule written as decision tables and Power Automate steps. [process/](../process/)
3. **Synthetic data:** about 2,500 orders over 12 months, with planted problems (name casing, two date formats, blanks, duplicates). [generate.py](../src/generate.py), [parameters.csv](../config/parameters.csv)
4. **Cleaning and KPIs:** SQLite queries. [sql/](../sql/)
5. **Scenarios:** a simulator runs 30 seeds for low, medium and high. Only medium is the test. [simulate.py](../src/simulate.py)
6. **Tests:** 156 pytest tests, all passing. Two mutation checks seeded 35 faults in temporary copies; all 35 were caught. See [testing/](../testing/README.md)
7. **Power BI:** DAX, Power Query M and [expected values](../powerbi/expected_values.md)
8. **UAT:** 17 cases from stakeholder roles; 16 pass, 1 partial. [uat_cases.csv](../uat/uat_cases.csv), [uat_results.md](uat_results.md)

## Results (model)

| Test | Threshold | 30-seed result | Outcome |
|---|---|---|---|
| H1 days saved, medium | at least 2.0 days | 0.84 days (seed range 0.64 to 1.10) | Fail |
| H2 largest controllable stage | approval largest | Approval 0.96 days; late payment 5.27 days; approval largest in 0 of 30 seeds | Fail |
| H3 auto-approved exceptions | at most 1% | 2.41% (seed range 1.55% to 3.71%) | Fail |

The H3 rate is total risk, not added risk: the same orders show 2.41% under today's process.

Break-even (exploratory, verdict unchanged): a median review of about 0.73 hours (not 0.65) would pass H1, but H3 would still fail. H3 passes only at about 1.5% hidden exceptions (assumed 3.5%) or about 74% caught at entry (assumed 35%), and H1 still fails then.

Money case (illustrative, medium scenario, 7% assumed financing rate): about $15,000 one-time cash and about $1,000 a year in financing. Approver hours fall from about 2,140 to 1,000 a year. This is capacity, not cash, and was not a test.

## Check against real records

**Method.** Source: City of Los Angeles, "Checkbook L.A." (dataset pggv-e4fn), fiscal year 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The city is the customer, and its suppliers stand in for distributors. Kept: paid goods lines with a PO date, in 76 plumbing, electrical, heating, hardware and tool categories. One row per invoice. "Late" means paid after the city's due date. A second measure uses 30 days from receipt, which is my assumption. Order-to-invoice uses one-off orders only. Supplier names were not downloaded, and numbers are replaced by codes. Full method: [notes.md](../real-data-check/notes.md). Scripts and data: [real-data-check/](../real-data-check/).

**Key numbers** (6,981 invoices, 190 suppliers, $37.0M on goods lines):

- Order to invoice, one-off orders: mean 31.8 days (median 11.0), against 6.1 in the model.
- Invoice to due date: 34.6 days, against 34.5 in the model.
- Paid versus due date, signed: mean 1.6 days (median -2.0), against 5.3 late in the model.
- 90.3% of invoices were paid by the due date and 9.7% were late. Against 30 days from receipt, 25.7% were late.
- One supplier holds 66.2% of the late invoices.
- Invoices of $2,500 or less were 64.2% of invoices but 7.0% of dollars ([chart](../real-data-check/images/small-orders.png)).

**Limits.**

- One public body, which may pay more reliably than a private customer.
- The records have no supplier approval date, so the approval rule cannot be tested.
- The invoice date is the city's receipt date, not the supplier's issue date.
- "Transaction date" is taken as the payment date. The dataset does not say so, but the validation tables support it.
- The due date appears to be set by the city, about 30 days from receipt.
- Late payment is concentrated in one supplier. Outliers (an invoice dated 2005, payments over 700 days late) stay in, so medians are shown beside means.

## Power BI report

The report has three pages:

- **Page 1:** one simulated year (seed 1): order-to-cash measures, stage bars and open balances.
- **Page 2:** the average of 30 simulated years, comparing the three scenarios against H1 and H3.
- **Page 3:** what the real City of Los Angeles records show.

Screenshots: [page1.png](../powerbi/screenshots/page1.png), [page2.png](../powerbi/screenshots/page2.png), and [page3.png](../powerbi/screenshots/page3.png). Files: [order_to_cash.pbix](../powerbi/order_to_cash.pbix), [build guide](../powerbi/build_guide.md).

## Project files

- [README.md](../README.md): plain-language summary and current advice.
- [docs/](./): this guide, requirements and decision log, data dictionary, UAT results.
- [business-documents/](../business-documents/): six plain-language documents, from the business case to testing and risks.
- [real-data-check/](../real-data-check/): City of Los Angeles extract, scripts, outputs, images and notes.
- [data/](../data/), [src/](../src/), [sql/](../sql/), [config/](../config/), [process/](../process/), [outputs/](../outputs/), [uat/](../uat/), [tests/](../tests/): synthetic data and database, generator and simulator, SQL queries, parameters, process maps, results and charts, UAT cases, tests.
- [powerbi/](../powerbi/): report, source project, DAX, Power Query M, theme, expected values.
- [run_all.py](../run_all.py) and [requirements.txt](../requirements.txt): one-command rebuild and Python packages.

## Tests

- `tests/`: 68 tests of the original model.
- `real-data-check/test_real_data.py`: 6 tests.
- `duplicate-control/`, `financial-analysis/` and `testing/`: 82 tests of the later work.
- Total: 156, all passing. [GitHub checks](../.github/workflows/checks.yml) rebuild everything and rerun them after each change. They cannot check Power BI or run the Power Automate flow.

## How to run it

From the project folder, in Python 3.12:

```
pip install -r requirements.txt
python run_all.py
python -m pytest -q
```

Run `run_all.py` first, because the tests read its outputs. It takes about 2 minutes.

The secondary business case runs separately with `python financial-analysis/business_case.py` (about 15 seconds). It reads `financial-analysis/assumptions.csv` and writes to `financial-analysis/outputs/`.

## Limitations and next steps

- The company and data are fictional. Results show what the assumptions imply, not what a real company would save.
- The as-is results were seen before the pass marks were frozen, so the H2 result was known in advance.
- No public source exists for the 2,500 threshold, hidden-exception rates, review times, the SLA rescue rate or the duplicate match key.
- AC-08 is partial: 1 of 34 duplicate orders was missed. Public holidays are ignored. A separate, later duplicate hold (CR-01) is described in [duplicate-control/README.md](../duplicate-control/README.md); it does not change AC-08 or the results.
- The connected Power Automate flow is designed, not built. A local prototype was run on made-up orders, not tested with live data. No real stakeholder has signed off.

Next steps:

1. Pull the company's own order, invoice and payment records. Measure order-to-invoice time and late payment by customer.
2. Ask the Finance Controller to review the requirements and pass marks.
3. Test the approval rule on real data only if H1 and H3 both pass with real inputs.

## References

- **City of Los Angeles, Office of the Controller.** "Checkbook L.A.", dataset pggv-e4fn. Creative Commons Attribution 4.0 (CC BY 4.0). https://controllerdata.lacity.org/d/pggv-e4fn
- **OCEL 2.0 Order Management event log.** CC BY 4.0. https://zenodo.org/records/8428112. Informed the synthetic log's activity structure.
- **DSO benchmarks.** Vendor sources, directional only: [ERP Software Blog](https://erpsoftwareblog.com/2026/10/ar-benchmarks-by-industry/), [Resolve Pay](https://resolvepay.com/blog/average-dso-plumbing-supply).
- **BPMN 2.0.** Object Management Group (OMG), the notation for the process maps.
- **Tools:** Python, pandas, NumPy, Matplotlib, SQLite, pytest, Power BI.
