# CR-02 Power Automate test results

These are Power Automate Desktop runs on 40 made-up orders, on one PC. They are kept apart from the Python tests in `tests/` and from the simulated acceptance tests in `uat/`. The test cases come from `automation/test_map.csv`. The expected answers come from `automation/expected_results.csv`, which was written from the order and decision inputs without the flow. The actual answers come from `automation/evidence/1-first-run/results.csv`.

Result: 36 of 36 test-map cases pass on the status column. `automation/check_results.py` also compares reason and role for all 40 orders, and reports OK for the first run.

| Case | Order | Requirement | Expected status | Actual status | Pass/Fail |
|---|---|---|---|---|---|
| valid below limit | PAD-001 | PA-01 | Auto-approved | Auto-approved | Pass |
| exactly 2500.00 | PAD-002 | PA-01 | Auto-approved | Auto-approved | Pass |
| 2500.01 above limit | PAD-003 | PA-02 | Pending review | Pending review | Pass |
| flagged | PAD-004 | PA-02 | Pending review | Pending review | Pass |
| missing credit | PAD-005 | PA-02 | Pending review | Pending review | Pass |
| suspected duplicate unresolved | PAD-006 | PA-03, DH-01 | Duplicate investigation | Duplicate investigation | Pass |
| confirmed duplicate | PAD-008 | PA-05, DH-03 | Rejected after review | Rejected after review | Pass |
| cleared duplicate then approved | PAD-010 | PA-05, DH-04 | Approved after review | Approved after review | Pass |
| cleared duplicate not yet approved | PAD-012 | DH-04 | Pending review | Pending review | Pass |
| missing value | PAD-013 | PA-04, DH-06 | On hold | On hold | Pass |
| negative value | PAD-014 | PA-04 | On hold | On hold | Pass |
| invalid data type | PAD-015 | PA-04 | On hold | On hold | Pass |
| multiple exceptions | PAD-016 | PA-02 | Pending review | Pending review | Pass |
| manual approval | PAD-017 | PA-05 | Approved after review | Approved after review | Pass |
| manual rejection | PAD-018 | PA-05 | Rejected after review | Rejected after review | Pass |
| unresolved manual review | PAD-003 | PA-02, PA-07 | Pending review | Pending review | Pass |
| release of unresolved duplicate (Approve only) | PAD-020 | PA-06, DH-05 | Duplicate investigation | Duplicate investigation | Pass |
| repeated order id, first row | PAD-021 (row 22) | PA-04, DH-06 | On hold | On hold | Pass |
| repeated order id, second row | PAD-021 (row 23) | PA-04, DH-06 | On hold | On hold | Pass |
| missing id | ROW-24 | PA-04, DH-06 | On hold | On hold | Pass |
| missing customer | PAD-022 | PA-04 | On hold | On hold | Pass |
| approve on an On hold order | PAD-022 | PA-06, DH-06 | On hold | On hold | Pass |
| missing PO (N/A token) | PAD-023 | PA-04 | On hold | On hold | Pass |
| bad time | PAD-024 | PA-04, DH-06 | On hold | On hold | Pass |
| out-of-sequence time | PAD-025 | PA-04 | On hold | On hold | Pass |
| bad flag | PAD-026 | PA-04 | On hold | On hold | Pass |
| copy of an On hold order | PAD-027 | PA-03, DH-01 | Duplicate investigation | Duplicate investigation | Pass |
| value 100.005 | PAD-028 | PA-04, DH-06 | On hold | On hold | Pass |
| contradictory decisions approve+reject | PAD-029 | PA-06 | Pending review | Pending review | Pass |
| contradictory verdicts confirmed+not duplicate | PAD-031 | DH-02, PA-06 | Duplicate investigation | Duplicate investigation | Pass |
| incomplete decision: no reason | PAD-032 | DH-02 | Pending review | Pending review | Pass |
| incomplete decision: SYSTEM-AUTO | PAD-033 | DH-02 | Pending review | Pending review | Pass |
| incomplete decision: time before order | PAD-034 | DH-02 | Pending review | Pending review | Pass |
| duplicate differing in case and spaces | PAD-036 | PA-03, DH-01 | Duplicate investigation | Duplicate investigation | Pass |
| duplicate and flagged | PAD-038 | PA-02, PA-03 | Duplicate investigation | Duplicate investigation | Pass |
| decision on auto-approved order | PAD-001 | PA-01, PA-07 | Auto-approved | Auto-approved | Pass |
| Repeat run, same input (RUN-20261211-005744) | All 40 orders | PA-07 | No status change; one summary row added | Results and audit log identical; 13 final orders skipped | Pass |
| New decisions, one corrected order, one new order (RUN-20261211-005849) | PAD-003, 006, 012, 013, 020, 038, 040 | PA-05, PA-06, DH-04, DH-05 | Seven audit rows; PAD-020 stays pending because its approval came before the duplicate was cleared | Seven audit rows for exactly those orders; PAD-020 pending | Pass |
| Order held for bad data, then corrected (same run) | PAD-013 | PA-04 | Pending review, not auto-approved | Pending review, DATA_CORRECTED | Pass |
| Held duplicate edited: PO changed, or value blanked (RUN-20261211-005954) | PAD-036, PAD-027 | PA-03, DH-01 | Neither is approved | PAD-036 still held; PAD-027 On hold and still marked a duplicate | Pass |
| Corrected order that matches a copy already approved (same run) | PAD-023, copy PAD-040 | PA-03, DH-01 | Duplicate investigation | Duplicate investigation | Pass |
| Approval given while the order was on hold, data then corrected (same run) | PAD-022 | PA-06 | Pending review; old approval refused | Pending review; old approval refused | Pass |
| New approval after a correction, or after a duplicate was cleared (same run) | PAD-013, PAD-020 | PA-05, DH-04 | Approved after review | Approved after review | Pass |
| Amount of 2500.40 that Excel displays as 2500 (same run) | PAD-039 | PA-01, PA-02 | Pending review | Pending review | Pass |
| The edited orders run again (RUN-20261211-010110) | All 42 orders | PA-07 | No change; refused approvals stay refused | Audit log identical; 19 final orders skipped | Pass |
| Forced error partway: Decisions column renamed | orders.xlsx | PA-10 | Flow stops; nothing saved | Error message; results.xlsx identical before and after (SHA-256 512216ad63e473cc...) | Pass |

## Mistakes found in earlier versions

| ID | Version | How found | What was wrong | Fix |
|---|---|---|---|---|
| Q-05 | 1 | Run RUN-20261210-202216 | A refused approval took effect later (PAD-020) | Approvals dated before the duplicate was cleared no longer count |
| Q-09 | 1 | Review | A held duplicate could be approved after an edit | A duplicate mark now survives edits |
| Q-08 | 2 | Run RUN-20261211-001038 | 2500.40 shown as 2500 was auto-approved (PAD-039) | The flow reads stored amounts, not displayed ones |
| Q-11 | 3 | Review | A corrected order was not compared with a copy approved after it | Each order is also compared with every approved order |
| Q-12 | 3 | Review | An approval refused for bad data took effect once the data was fixed | A corrected order needs a new approval |

Evidence for versions 1 to 3 is in [evidence/superseded](evidence/superseded).

Notes:
- The first run (RUN-20261211-005620) matches the expected answers for all 40 orders: 9 auto-approved, 9 pending review, 2 approved after review, 2 rejected after review, 12 on hold, 6 duplicate investigation.
- To check a later run, give the checker the run before it and that run's own inputs, for example `python automation/check_results.py automation/evidence/4-edited-orders --previous automation/evidence/3-new-decisions --inputs automation/evidence/4-edited-orders`.
- The table shows status only. Reason and role are checked by `check_results.py`.
- The error test shows the file was not changed. That rows had already been written but not saved is inferred from the flow's order of steps.
