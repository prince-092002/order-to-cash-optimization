# Duplicate hold (later improvement)

Status: built and tested; not approved by any stakeholder. Separate from the original test; do not pilot stands.

In the original process a reviewer is assumed to overlook 5% of duplicates, and an overlooked one is released. That was 1 of 34 in the published data and 51 of 1,106 across 30 seeds.

The hold keeps every suspected duplicate (same customer, PO number and value as an earlier order) in Duplicate investigation until a person records a complete decision: verdict, reason, name and time. Time never releases an order: after 1 working day it goes to the Finance Controller and stays held. Orders with a missing, invalid or repeated key detail go On hold.

Run it from the project root:

```
python duplicate-control/hold.py
python -m pytest -q
```

Results: [outputs/summary.csv](outputs/summary.csv) and [outputs/held_orders.csv](outputs/held_orders.csv). Released without a recorded decision: 0, by design. All 34 published duplicates stay held; no decisions were invented.

Limits: the hold guarantees a recorded decision, not a correct one; a person can still clear a duplicate wrongly. A typo in the PO number, a changed value or a split order is not matched, and an edited order is checked afresh. The data is synthetic and every duplicate is an exact copy.
