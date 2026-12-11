# UAT results: order approval rule

Status: not signed off; no real stakeholder.

The 17 UAT cases check rule behaviour, the published dataset (seed 1) and the 30-seed runs. The cases use stakeholder roles as personas. No stakeholder has signed them off.

## Summary

| Item | Count | Source |
|---|---|---|
| UAT cases | 17: 16 pass, 1 partial | [uat/uat_cases.csv](../uat/uat_cases.csv) |
| Acceptance criteria | 26: 25 pass, 1 partial (AC-08) | [outputs/traceability.csv](../outputs/traceability.csv) |
| Automated tests | 156 in total, all passing | [testing/README.md](../testing/README.md) |

By persona: Credit Controller 5 cases (all pass), AR Clerk 4 (UAT-06 partial, the rest pass), Finance Controller 5 (all pass), Sales Manager 3 (all pass).

## AC-08 is partial

AC-08 says a duplicate is never auto-approved, and the reviewer rejects it with a logged reason.

In the published dataset there are 34 duplicate orders:
- 33 were rejected and logged.
- 1 was missed. The modelled reviewer did not catch it, so it was processed as a normal order. It could be billed twice.
- 0 were still undecided.

The missed duplicate was still sent to the manual queue. It was never auto-approved.

Across 30 seeds, the traceability note records 51 missed duplicates out of 1,106. The 95% catch rate is an assumption. It is held fixed, not tuned.

A later duplicate hold is described in [duplicate-control/README.md](../duplicate-control/README.md). It is separate from these cases, and AC-08 stays partial.

## Inspection-only criteria

Two criteria are checked by inspecting the design, not by an automated test:
- AC-05: a flagged order goes to the Credit Controller with the checklist.
- AC-19: each SLA escalation is logged.

Three criteria mix automated tests and inspection: AC-16 and AC-17 (decision logging) and AC-18 (SLA deadline and escalation).

## Not signed off

No stakeholder has reviewed or signed off these results. The roles in the RACI are not agreed. The requirements still need the sponsor's approval.

## Links

- Cases: [uat/uat_cases.csv](../uat/uat_cases.csv)
- Traceability: [outputs/traceability.csv](../outputs/traceability.csv)
- Test log of the original 74 tests: [outputs/test_results.txt](../outputs/test_results.txt)
- Tests: [tests/](../tests/)
- Requirements: [docs/requirements.md](requirements.md)
