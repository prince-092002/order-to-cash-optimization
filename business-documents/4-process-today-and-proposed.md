# Process today and proposed: one order, followed through

This is a case study about a fictional company. The example order is illustrative only.

## One order, followed through

A plumbing customer orders 900 dollars of copper pipe on a Friday at 16:30. Credit information is on file, nothing is flagged, and the order is not a copy of one already received.

Today, sales keys the order in and it joins the Order Desk queue. The Order Desk checks it and approves it. Approval takes about a day on average.

Under the proposed rule, the four checks run when the order is keyed in. All four pass, so the order is approved, logged at once and shipped.

A 3,000 dollar order placed at the same time fails the value check. It waits in the queue, and a person has one working day to decide it, until 16:30 on Monday.

## What would change

| Today | Proposed | Stays the same |
|---|---|---|
| Sales keys the order and flags known problems | Problems and missing credit information are checked at entry | Sales still keys and flags orders |
| The Order Desk checks for copies | Copies are matched automatically on customer, PO number and value | A person still rejects a copy and logs why |
| The Order Desk reviews every routine order | Small clean orders are approved and logged at once | Every decision is logged |
| The Credit Controller reviews flagged orders | Flagged orders still go to the Credit Controller, with a checklist | The same reviewer decides |
| Other orders wait for the Order Desk | Other orders get a one-working-day deadline, then go to the Finance Controller | The Order Desk still decides most of them |
| Shipping and invoicing follow approval | Nothing changes after approval | Shipping and invoicing run as now |
| Customers pay on their own dates | The rule does not change payment | Late payment stays as it is |

## The two process pictures

Today a person reviews every order.

[![Today's approval step](../process/as-is-approval.png)](../process/as-is.png)

Under the proposed rule, orders that meet all four conditions are approved at once, and the others wait in a queue with a one-working-day timer.

[![The proposed approval step](../process/to-be-approval.png)](../process/to-be.png)

## A later improvement: holding duplicates

The proposed rule still relies on a person to notice a copy. A separate, later improvement would hold every suspected copy until a person records a decision, and an unanswered hold goes to the Finance Controller without being released. It is built and tested, but nobody has approved it, and it does not change the result above or the advice not to pilot.

[![Duplicate hold, a later improvement](../process/duplicate-hold.png)](../process/duplicate-hold.png)

Back to the [project README](../README.md). Previous: [3. Requirements](3-requirements.md). Next: [5. Options and recommendation](5-options-and-recommendation.md).
