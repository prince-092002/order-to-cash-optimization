# Requirements: what the solution must do

This is a case study about a fictional company. This page sets out what a solution must do, in plain words, grouped by priority. The full version, with user stories and every acceptance check, is in the [requirements document](../docs/requirements.md).

## Must have

The rule must approve an order automatically only when all four conditions hold. The order is 2,500 dollars or less. No problem is flagged when it is entered. Credit information is on file. It is not a copy of an order already received.

A flagged order must never be approved automatically. An order without credit information goes to a person. A copy of an order is never approved automatically, and a person rejects it with the reason logged.

A later improvement, kept apart from the original test, would hold every suspected copy until a person records a decision, so no copy can be released without one. It is built and tested, but nobody has approved it. See section 15 of the [requirements document](../docs/requirements.md).

Every decision must be logged with the time, the approver and the reason. Each invoice must link to exactly one order, and each payment to exactly one invoice, so that cash can be matched. For every paid order, the five stage times must add up to the total time, with no gap. The report must show the average days in each stage and name the largest part the company can control.

## Should have

An order that nobody has decided within one working day must go to the Finance Controller, and each such escalation is logged. The company should see its open invoices by how long they are overdue. The groups are not yet due, 1 to 30 days, 31 to 60 days, 61 to 90 days and over 90 days, and the groups must add up to the full open balance.

## Could have

An illustrative money case, with the one-time cash freed shown apart from the yearly financing saving. The case must be labelled as illustrative.

## Will not do now

The solution will not connect live to the company's order system, and the approval flow will not be built in this stage. It will not include a customer portal, changes to pricing or credit limits, or collections calls.

Back to the [project README](../README.md). Previous: [2. Stakeholders](2-stakeholders.md). Next: [4. Process today and proposed](4-process-today-and-proposed.md).
