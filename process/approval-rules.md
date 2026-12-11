# Approval rules and Power Automate design

Status: designed, not built. A simpler local version has been built, see [../automation/README.md](../automation/README.md); the connected design in section 7 is still not built. The local version uses different status names (requirements section 16), and checks the credit limit on the order instead of looking up the customer's. No real stakeholder has reviewed it. The 2,500.00 threshold is an assumption (requirements section 5, RAID R-02). Maps: [as-is.png](as-is.png), [to-be.png](to-be.png). Sections 1 to 7 are the original design; section 8 is a later improvement.

## 1. Decision table 1: route the order

DMN style. Hit policy: **FIRST** (rules are read top to bottom; the first match decides).

| Rule | Order value | Exception flag known at entry | Credit data present | Duplicate | Route |
|---|---|---|---|---|---|
| 1 | <= 2500.00 | No | Yes | No | Auto-approve |
| 2 | any | any | any | any | Manual queue |

A duplicate has the same customer, PO number and value.

Boundary values (order meets the other three conditions):

| Order value | Value condition | Route |
|---|---|---|
| 2500.00 | met | Auto-approve |
| 2500.01 | not met | Manual queue |

Values are compared as exact two-decimal amounts, with no rounding.

## 2. Decision table 2: reason logged for a manual-queue order

Hit policy: **COLLECT** (every matching reason is logged, so a flagged duplicate carries both).

| Condition | Reason code |
|---|---|
| Value > 2500.00 | VALUE_OVER_LIMIT |
| Exception flag known at entry = Yes | FLAGGED |
| Credit data present = No | NO_CREDIT_DATA |
| Duplicate = Yes | DUPLICATE |

## 3. Who decides

| Case | Decider |
|---|---|
| Auto-approve | The flow (approver logged as `SYSTEM-AUTO`) |
| Manual queue, order not flagged | Order Desk |
| Manual queue, flagged order | Credit Controller, using the checklist |
| Duplicate | Order Desk reviews it in the manual queue and rejects it. The original order keeps its status. A flagged duplicate goes to the Credit Controller. |
| SLA breached | Finance Controller |
| Credit note after a dispute | Finance Controller |
| Credit hold after approval | Credit Controller re-approves |

Assumption: the Order Desk is an operational role not listed in the RACI. This matches the current process, where the Order Desk decides unflagged orders and the Credit Controller decides flagged ones.

## 4. SLA and escalation

- SLA: 1 working day (Monday to Friday; public holidays ignored).
- The clock starts at order receipt. A weekend order starts at 00:00 Monday.
- The deadline is the same clock time on the next working day.
- The SLA covers each reviewer's whole "review and decide" task, including the checklist for flagged orders, because the clock starts at receipt.
- Each reviewer task has its own timer. Breach: still undecided at the deadline. The flow notifies the Finance Controller, who decides. The escalation is logged.

## 5. Checklist for flagged orders

The Credit Controller completes all items as part of the "review and decide" task:

1. Read the exception reason recorded at entry.
2. Check credit data and credit limit against the order value.
3. Confirm the customer has no open credit hold.
4. Confirm the order is not a duplicate.
5. Record the decision and a reason.

## 6. What is logged

One row per decision, in an `ApprovalLog` list:

| Field | Content |
|---|---|
| order_id | Order key |
| decision_ts | Time of the decision |
| approver | Person or `SYSTEM-AUTO` |
| decision | routed, approved, rejected or escalated |
| reason | Free text plus reason codes from table 2 |
| step | routing, initial, escalation, credit_hold_reapproval or credit_note_approval |

Also logged: each escalation, each rejection, and each exception that surfaces after approval. Every order that reaches approval has at least one row.

## 7. Power Automate design (designed, not built; a simpler local version exists in ../automation/README.md)

Assumed stack: Orders and Customers as Dataverse tables or SharePoint lists, plus the Approvals connector. Names are placeholders.

**Trigger**
1. When a row is added to `Orders` (status = Received).

**Conditions and actions**
2. Initialize variables: `reasons` (array), `route` (string).
3. Get the customer row by `customer_id`.
4. Duplicate check: list `Orders` where customer, PO number and value equal this order and the order id differs. Match only orders received earlier than this one (earlier received time; on a tie, the lower order id), so the original is never flagged as the duplicate. If any row is returned, add DUPLICATE to `reasons`.
5. If order value > 2500.00, add VALUE_OVER_LIMIT.
6. If the exception flag is set, add FLAGGED.
7. If the customer's credit limit is empty, add NO_CREDIT_DATA.
8. Condition: length of `reasons` = 0.
   - Yes: set status = Approved; add an `ApprovalLog` row (approver `SYSTEM-AUTO`, reason "All four conditions met").
   - No: set status = In manual queue; add an `ApprovalLog` row (decision routed, step routing) with the reason codes; continue at step 9.
9. Compute the deadline. Convert the received time to Central time. Saturday or Sunday: start = 00:00 next Monday, deadline = start + 1 day. Monday to Thursday: deadline = received + 1 day. Friday: deadline = received + 3 days.
10. Assign the reviewer. If FLAGGED is in `reasons`, the reviewer is the Credit Controller and the checklist (section 5) is sent with the task. Otherwise the reviewer is the Order Desk.
11. Run two parallel branches. The run ends only when both have finished, so hand-over to fulfilment is a separate flow that starts when status changes to Approved.
    - Branch A: Start and wait for an approval (Approve/Reject) for the reviewer. When it returns, read the order status. If status is still In manual queue, set status Approved or Rejected and go to step 13. If status is Escalated, ignore the late response and log "late response ignored".
    - Branch B: Delay until the deadline from step 9. Then read the order status. If it is still In manual queue, set status = Escalated, add an `ApprovalLog` row (decision escalated, step escalation), and start an approval for the Finance Controller. Use its outcome in step 13. If status is already decided, do nothing.
12. Remind the Finance Controller daily while the escalated approval is open; log each reminder.
13. Add an `ApprovalLog` row with time, approver and reason. Set status to Approved or Rejected.
14. Rejected: stop. Approved: the separate fulfilment flow picks it up.

**Error handling**
- Put steps 3 to 8 in a Scope named `Try`. Add a Scope `Catch` that runs after `Try` has failed or timed out.
- On error, never auto-approve. `Catch` sets status = In manual queue, logs reason FLOW_ERROR, notifies the process owner by email with the run link, and continues at step 9 so the order still gets a reviewer and a timer.
- Set the retry policy on connector actions to 3 attempts with exponential back-off.
- If a lookup returns no customer row, treat it as NO_CREDIT_DATA.
- If the Finance Controller does not answer, the flow keeps reminding (step 12). It does not auto-decide.
- Use Configure run after on the log actions so a logging failure raises the same alert.

## 8. Duplicate hold (later improvement, change request CR-01)

Status: built and tested in `duplicate-control/`. Not approved by any stakeholder. It is separate from the original design above and from the original test. Map: [duplicate-hold.png](duplicate-hold.png).

A suspected duplicate is held until a person records a decision. Time alone never releases it.

**Who decides:** the Order Desk. If the order is also flagged, the Credit Controller (existing rule).

**Statuses:** Duplicate investigation while the hold is open; Rejected after review or Pending review once decided; On hold when the order number, customer, PO number, value or order time is missing, invalid or repeated.

| Situation | Result |
|---|---|
| Same customer, PO number and value as an earlier order | Duplicate investigation |
| Order number, customer, PO number, value or order time missing, invalid or repeated | On hold; cannot be cleared as not a duplicate |
| Decision: confirmed duplicate | Rejected after review |
| Decision: not a duplicate | Pending review, never auto-approved |
| Decision incomplete (no reason, no named person, or a time before the order was received) | Ignored, reason logged; the hold stays |
| Two decisions that disagree | The hold stays |
| No decision after 1 working day | Escalated to the Finance Controller; the hold stays |

Escalation never releases an order. The Finance Controller also has to record a decision.

The hold guarantees a recorded decision, not a correct one.
