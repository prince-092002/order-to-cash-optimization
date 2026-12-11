# Order approval flow: local Power Automate prototype

A working prototype, run on one PC with 40 made-up orders. It is not deployed, not connected to any live system, and not approved by any stakeholder.

The flow reads an orders file and a decisions file. It applies the approval rules and writes each order's status, reason and role to a results file, with an audit log. It never changes the input files, and on an unexpected error it saves nothing.

## Decisions

| Situation | Status | Who |
|---|---|---|
| Valid, 2,500.00 or less, not flagged, with credit data, not a duplicate | Auto-approved | System |
| Valid but over 2,500.00, flagged, or no credit data | Pending review | Order Desk (Credit Controller if flagged) |
| Same customer, PO number and value as an earlier order | Duplicate investigation | Order Desk (Credit Controller if flagged) |
| Missing or invalid data | On hold | Order Desk |
| Complete Approve or Reject on a pending review order | Approved or Rejected after review | Same as above |
| Confirmed duplicate | Rejected after review | Same as above |

An order cleared as not a duplicate goes back to Pending review. Incomplete decisions are ignored. Approving an unresolved duplicate, or an order with bad data, is refused.

## What happened when it ran

- **First run:** all 40 orders matched the expected answers from a separate check script: 9 auto-approved, 9 pending review, 2 approved after review, 2 rejected after review, 12 on hold, 6 duplicate investigation.
- **Repeat run:** the same input changed no order.
- **New decisions:** five decisions and one corrected order changed only six orders. An approval given before a duplicate was cleared was refused.
- **Edited orders:** held duplicates that were then edited stayed held, and an order held for bad data went to a person once it was corrected.
- **Forced error:** the flow stopped without saving. The results file was unchanged.

This is the fourth version. Testing and review found five ways the earlier ones could approve the wrong order, such as a $2,500.40 order that Excel displayed as $2,500. All five are fixed and listed in the [test results](test_results.md).

![Run summary: 40 orders read, counts by status](evidence/screenshots/2-run-finished.png)

![Results sheet: status, reason and role per order](evidence/screenshots/3-results.png)

![Flow in the Power Automate Desktop editor](evidence/screenshots/1-flow-editor.png)

## How to run it yourself

You need Windows, Power Automate Desktop and Excel.

1. Copy `orders.xlsx` and `results.xlsx` to `C:\o2c_automation`. `results.xlsx` starts with headings only.
2. In Power Automate Desktop, create a new flow with Power Fx switched off.
3. Paste the contents of `order_approval_flow.txt`.
4. Select Run.

## How to check

With Python installed, run from the project folder:

```
python automation/check_results.py automation/evidence/1-first-run
```

It prints OK if the results match the expected answers.

## Limits

- The 1-working-day timer is not built. The flow runs only when started.
- Rows must be in the order received. Out-of-sequence rows go on hold.
- If an order number is missing or repeated, fixing it makes the flow treat the order as new.
- The flow cannot undo a decision, and edits after a final decision are not checked again.
- `orders.xlsx` must keep every past order, and an order number must never be reused.
- Names, roles and times are typed in and not verified.
- Duplicates need an exact match on customer, PO number (any case) and value.
- Tested only on 40 made-up orders, on one PC. Not tested with the files open in Excel.
