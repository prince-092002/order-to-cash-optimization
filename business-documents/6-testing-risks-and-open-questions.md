# Testing, risks and open questions

The company and its data are fictional, apart from the real records below. Nobody has signed off.

## Checks

All 156 automated checks passed. Of 17 acceptance checks, 16 passed and one passed only in part. I also planted 35 deliberate faults to see whether the checks would notice. They missed three at first, so I added checks, and now all 35 are caught. The approval flow was run separately on 40 made-up orders. Its [test results](../automation/test_results.md) include the mistakes found and fixed.

## Pass marks

The pass marks (2.0 days saved, and at most 1% of auto-approved orders later found to have a problem) were set after I saw today's results, before the new process was tested. A failure was therefore predictable. I also changed two assumptions after a first look: a typical review went from 30 minutes to 39, and customers now aim to pay three days early, not two days late. The rule still failed.

## Model results

The rule saves 0.84 days against the 2.0 needed. Of the orders it approved, 2.4% later had a problem, against 1%. In the published dataset, 1 of 34 duplicate orders was missed. It was not approved automatically, but it could be billed twice.

## Real records

I compared the results with City of Los Angeles records: 6,981 invoices from 190 suppliers over one year. Invoice to due date matched the model (34.6 days against 34.5). Order to invoice was far longer (31.8 days against 6.1). Nine in ten invoices were paid by the city's due date. Against a plain 30 days from receipt, about one in four was late, so late payment cannot be ruled out.

Limits:

- One city, which may pay more reliably than a private customer and sets its own due dates.
- One-off orders only for order to invoice. The invoice date is the day the city received it.
- One supplier holds two thirds of the late invoices.
- No approval is shown, so the rule itself cannot be tested.

## Risks and sign-off

The hidden-problem rates, review times and the 2,500 dollar limit have no public source. The duplicate check (customer, PO number, value) would miss a real copy that differs in one. A later duplicate hold (requirements section 15) would stop a copy from being released without a recorded decision, but a person could still clear one wrongly, and no stakeholder has approved it. The approval flow is designed; a local prototype has run on made-up orders, but the connected flow is not built. I do not know the real problem rate after approval, real review times, or what a trial would cost. The [secondary business case](../financial-analysis/README.md) shows how much depends on those review times.

The Finance Controller is the proposed sponsor. No approval has been given.

Back to the [project README](../README.md).
