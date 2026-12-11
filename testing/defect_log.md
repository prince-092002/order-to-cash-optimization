# Defect log

Every defect found while checking this project, one line each. The company, its people and all data are made up. "Fixed" means the next check passed; it does not mean a stakeholder accepted anything. Severity: High, Medium or Low (nothing found was Critical).

## A. Early review findings (F01 to F25)

| ID | What | Severity | Status | How confirmed |
|---|---|---|---|---|
| F01 | The simulator's duplicate check reads the generator's label instead of matching fields | Medium | Accepted limit (a field-matching hold was added separately; the simulator still uses the label) | Source read; `dup = g("is_dup")` still in src/simulate.py |
| F02 | A run that stopped early or only listed tests overwrote saved results with "fail" rows | Low | Fixed | Listing the tests now leaves both files unchanged |
| F03 | Model on-time payment (about 32%) is far from the real-data figure (90%) and the two are not shown side by side | Low | Open | Review figures; README not yet changed |
| F04 | The front page said small orders hold too little of the cash, which is true of the Los Angeles records but less so of the model | Medium | Fixed | Both figures are now shown |
| F05 | The "later exception" result depends on an unsourced 3.5% hidden-exception rate | Medium | Open | Review figures; at 1.5% only that test would pass |
| F06 | "Pre-registered" overstated it: today's results were seen before the pass marks were fixed | Medium | Fixed in the documents; saved result files keep the old word | docs/requirements.md section 9 |
| F07 | Cash freed uses a count-weighted average; value-weighted gives about 8% less | Medium | Open (not rechecked) | Review figures, not re-run |
| F08 | The original mutation check covered only SQL rule, aging, reconciliation and two small items | Medium | Fixed (21 extra faults in testing/mutation_check_model.py; 3 survived at first, see Q-01 to Q-03) | Ran the script |
| F09 | Some tests only search design text; money tests reuse the same formula; UAT file has no objective, evidence or defect columns | Medium | Open | uat/uat_cases.csv header unchanged; AC-05 and AC-19 still inspection only |
| F10 | KPI-03, 04, 06 and 07 had no criterion and no direct test | Medium | Fixed for the published data and one seed (testing/test_kpis.py); no acceptance criterion was added | Ran the new tests; seeded faults caught |
| F11 | Status names in the connected design differ from the six used in the flow | Medium | Fixed (difference now stated) | process/approval-rules.md |
| F12 | Missing credit is an order-level field but the connected design uses the customer's | Medium | Fixed (difference now stated) | process/approval-rules.md |
| F13 | The real-data comparison is not like for like | Medium | Fixed (the front page now says it is rough) | README.md |
| F14 | The role table has no Order Desk | Medium | Fixed (stated under the table) | docs/requirements.md section 6 |
| F15 | No licence, and no credit file for the open data used | Medium | Fixed | LICENSE and NOTICE.md added |
| F16 | Package versions were not fixed | Medium | Fixed | requirements.txt; installed and tested in a clean copy |
| F18 | Power BI cannot be checked automatically, and its folder path is fixed | Low | Accepted limit (checked by hand, powerbi/checklist.md) | powerbi/build_pbip.py uses a fixed path |
| F19 | Front-page figures are typed in and no test tied them to the results | Low | Fixed | testing/test_front_page.py |
| F21 | Hours released depend almost in proportion on an unsourced review time (raised from 30 to 39 minutes after results were seen) | High | Accepted limit (a 10, 20 and 39 minute range is shown in the business case) | financial-analysis/README.md; scenarios re-run in Phase 4 |
| F22 | A duplicate the reviewer overlooks is still released (51 of 1,106 over 30 seeds) | Medium | Fixed in the separate duplicate hold (nothing is released without a recorded decision); the original result stays as it was | duplicate-control tests; hold re-checked |
| F23 | At about 44 minutes of review time, one of the two tests passes | Medium | Fixed (disclosed in business document 5) | Document read |
| F24 | Building the Power Automate flow was listed as out of scope | Low | Fixed by change request CR-02 (docs/requirements.md section 16) | Document read |
| F25 | Hours released assume zero minutes per auto-approved order and ignore duplicate investigation time | Low | Open | config/parameters.csv |

F17 and F20 from that review are notes, not defects, and are left out.

## B. Duplicate hold: first test round (21 failed checks, D-01 to D-10)

Round one ran 55 checks: 34 passed, 21 failed. The 21 failed checks roll up into these defects. All were retested after the fixes.

| ID | What | Severity | Status | How confirmed |
|---|---|---|---|---|
| D-01 | A time zone in a decision or order time, or a decisions file with columns missing, crashed the run and wrote nothing (3 failed checks) | Medium | Fixed | Retested in round two; no crash |
| D-02 | Values finer than a cent were rounded, so 100.004 matched 100.00 (3 failed checks) | Medium | Fixed | Retested; now put On hold |
| D-03 | Two rows with the same order number and the same key were never flagged (2 failed checks) | Medium | Fixed | Retested; repeated numbers go On hold |
| D-04 | An unreadable order time made the real original look like the copy; such an order could never be cleared (2 failed checks) | Medium | Fixed (but see Q-04) | Retested |
| D-05 | Text such as "nan", "None" or "N/A" in customer, PO or order number counted as a real value (3 failed checks) | Medium | Fixed | Retested; now On hold |
| D-06 | Decider names such as "System Auto", "nan" or "." and empty reasons were accepted (3 failed checks) | Low | Fixed | Retested |
| D-07 | The release check said yes for unknown, mistyped or blank order numbers (3 failed checks) | Medium | Fixed | Retested; now fails closed |
| D-08 | "0 released without a decision" is true by construction, so it cannot fail (1 failed check) | Medium | Fixed (wording now says so); the count still cannot fail | Retested; README and requirements read |
| D-09 | The process map leaves out the On hold and ignored-decision paths (note on a passing check) | Low | Accepted limit | Not retested |
| D-10 | A public code file named a private folder in its first line (1 failed check) | Low | Fixed | Retested |

## C. Duplicate hold: problems found in the fixes, and design limits

| ID | What | Severity | Status | How confirmed |
|---|---|---|---|---|
| N-1 | Order list A, A, B: both A rows went On hold but B (a copy of A) was not held | Low | Fixed | Phase 2 main-session check; re-run here: B is now held |
| N-2 | A decider whose name started with "System Auto" (for example "System Automation Lead") was refused | Low | Fixed | Re-run here: accepted; plain "System Auto" still refused |
| N-3 | The release check given a plain text string as the approvals list reads it letter by letter | Low | Accepted limit (callers pass lists) | Phase 2 note; not changed |
| O-1 | A wrong decision row can only be corrected by deleting rows from the decisions file | Low | Accepted limit | Phase 2 observation |
| L-01 | The one-working-day escalation to the Finance Controller (DH-07) is a text label only; no timer exists in the code or the flow | Medium | Accepted limit (documented in requirements sections 15 and 16) | Code and flow read; no timer found |

## D. Business case wording (Phase 4 check)

| ID | What | Severity | Status | How confirmed |
|---|---|---|---|---|
| BC-01 | Options document quoted only the optimistic figures for the automatic-approval option | Low | Fixed | business-documents/5-options-and-recommendation.md now shows ranges |
| BC-02 | "Today's process has the same problems" stated as fact | Low | Fixed | grep of both files |
| BC-03 | Results table lacked "undiscounted" and "Modeled", and the 39-minute origin | Low | Fixed in financial-analysis/README.md | Document read |
| BC-04 | No cost for change management or exception handling; optimistic case has no unattended licences | Low | Accepted limit (stated in the document) | Phase 4 check; not changed |

## E. New in this test round (Q-01 to Q-12)

| ID | What | Severity | Status | How confirmed |
|---|---|---|---|---|
| Q-01 | Loosening the later-exception limit from 1% to 3% in src/simulate.py flips the result from "Do not pilot" to "Do not prioritise", and all 143 existing tests still pass: nothing tested the limit or the verdict rule | Medium | Fixed by testing/test_pass_marks.py | The seeded fault survived at first and is now caught |
| Q-02 | A one-day grace on the due date in the KPI-07 SQL passes all 143 existing tests | Low | Fixed by the new KPI test (the original suite is still blind to it) | Fault survived the existing tests; testing/test_kpis.py catches it |
| Q-03 | Changing the rescue test from "after the deadline" to "at or after" changes the rescued count in 21 of 90 seed and scenario runs; no test checked that count | Low | Fixed by testing/test_pass_marks.py | The seeded fault survived at first and is now caught |
| Q-04 | In the duplicate hold, a valid original is labelled a duplicate of a later copy whose order time is unreadable (the copy goes On hold). Safe (held, not released) but the wrong order is labelled | Low | Open | Probe run on hold.py: A valid, B unreadable time gave A held as duplicate |
| Q-05 | An Approve that was refused because the duplicate was unresolved is applied later, as soon as a Not a duplicate verdict arrives, with the original reason ("Looks fine"). The approver never saw the verdict | Medium | Fixed in flow version 3 | Rerun: PAD-020 stayed pending until a later approval (automation/evidence/3-new-decisions and 4-edited-orders) |
| Q-06 | Correcting an input row (PAD-013, blank value changed to 300.00) moved an On hold order straight to Auto-approved; the audit log shows no record that the input was edited or by whom | Low | Fixed in flow version 4 (a corrected order goes to a person and is marked DATA_CORRECTED; who edited the file is still not recorded) | Rerun: PAD-013 |
| Q-07 | Forced-error tests rested on one screenshot | Low | Fixed (rerun on version 3; file fingerprint identical, recorded in automation/test_results.md) | Rerun |
| Q-08 | A 2,500.40 order that Excel displayed as 2500 was auto-approved, because the flow read displayed text | High | Fixed in flow version 3 | Failed run kept in automation/evidence/superseded/version-2-failed-run; passes on rerun (PAD-039) |
| Q-09 | In the flow, editing a held duplicate's PO number or value, or removing the original, could release it | High | Fixed in flow version 3 | Found by code review; rerun with PAD-036 and PAD-027 edited, both stayed held |
| Q-10 | The Python duplicate hold compares the current file only, so an edited order is checked afresh; it has no memory between runs | Medium | Accepted limit (the Power Automate flow remembers) | Code read |
| Q-11 | In the flow, an order is compared only with earlier rows. If it is on hold and its copy is approved, correcting it approves it too | High | Fixed in flow version 4 | Found by code review; rerun with PAD-023 and PAD-022 (automation/evidence/4-edited-orders) |
| Q-12 | In the flow, an approval refused for bad data takes effect once the data is fixed | High | Fixed in flow version 4 | Found by code review; rerun with PAD-023 and PAD-022 (automation/evidence/4-edited-orders) |
