# One-page summary: order approval rule

For: Finance Controller. Fictional company, synthetic data. The verdict follows from our assumptions; it is not evidence about a real company. Not signed off; no real stakeholder has reviewed it.

## Business question

Would rule-based order approval shorten order-to-cash enough to be worth a pilot?

## Answer

Do not pilot the rule. Work on late payment first.

The thresholds were set before any TO-BE run. The AS-IS results had already been seen, though. So the H2 result was known, and the H1 and H3 failures were predictable.

## Three numbers

Medium scenario, 30-seed means:
- **0.84 days saved** against the 2.0 days needed (H1 fails).
- **2.4%** of auto-approved orders later have an exception, against a 1% limit (H3 fails). This is total risk, not added risk: the same orders show 2.41% under today's process. All 30 seeds are above 1%.
- **Late payment 5.3 days** against **approval 1.0 day** (H2: approval is not the bottleneck).

## Why

Approval is short: 0.96 days before the rule. The rule saves about 0.78 of the 0.84 days in that stage.

## Money and approver time (illustrative)

- About $15,000 one-time cash freed.
- About $1,000 a year financing saving (assumed 7% rate).
- Not pre-registered: in the model, approver hours fall from about 2,140 to 1,000 a year. This follows from our assumed review time and the share auto-approved. It is capacity, not cash, and does not change the 'do not pilot' result. It could be a hypothesis for a future test on real data.

## Do / Don't / Pilot

| | |
|---|---|
| **Do** | Work on late payment first. Study payment terms, payment runs and late-paying customers in real data. |
| **Don't** | Don't pilot the auto-approval rule in its current form. |
| **Pilot** | No pilot now. A pilot needs both H1 and H3 to pass. H1 fails in the model. |

## What would change our mind (exploratory)

- Hidden exceptions on small orders near 1.5% (assumed 3.5%): H3 passes, but H1 still fails. Result: "do not prioritise", not "pilot".
- Entry checks catching about 74% of hidden exceptions (assumed 35%): same result.
- Manual reviews about 12% slower: H1 passes, but H3 still fails. Result: do not pilot.

## What to do next

1. Get a real order-to-cash extract and test the late-payment causes.
2. Review the requirements and the pre-registered test. The sponsor has not approved them.
3. Power BI report: built, two pages ([powerbi/order_to_cash.pbix](../powerbi/order_to_cash.pbix)). Its numbers are checked against [powerbi/expected_values.md](../powerbi/expected_values.md).
