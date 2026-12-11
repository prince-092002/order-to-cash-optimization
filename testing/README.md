# Testing

These checks were done separately from the build. The company, its people and all data are made up. Nothing here is sign-off by a real stakeholder.

## Three kinds of testing, kept apart

1. **Python tests.** The project's own tests (`tests/`, `duplicate-control/`, `financial-analysis/`) plus `test_kpis.py` here, which recomputes four KPIs and compares them with the saved values, and `test_pass_marks.py`, which stops the pass marks or the verdict changing unnoticed, and `test_front_page.py`, which ties the front page to the results. `mutation_check_model.py` breaks the code in a temporary copy, 21 ways, to see whether a test notices.
2. **Power Automate runs.** Real runs of the flow on 40 made-up orders on one PC. `test_cases.csv` holds 16 named cases. The actual results come from the exported run files, not from the project's own results note.
3. **Simulated acceptance tests.** The 17 cases in `uat/` are played by the test suite as made-up personas. They are not real user sign-off and are not counted here.

## Results

- **16 named cases:** 16 pass, 0 fail, 0 blocked. Defect Q-05, found in case 15, is fixed.
- **Python:** the full suite passes: 156 tests (143 existing, 13 new).
- **Seeded faults:** 18 of 21 were caught by the existing tests. Three were not (Q-01, Q-02, Q-03), so tests were added, and all 21 are now caught.
- **Traceability:** `traceability.csv` lists 57 requirements (26 acceptance criteria, 7 KPIs, 8 duplicate-hold, 10 flow, 6 business-case). 3 are partial (AC-08, KPI-01, DH-07). Two criteria are inspection only (AC-05, AC-19).
- **Defects:** `defect_log.md` lists all of them, including 12 new ones. Four were high, all cases where the flow could wrongly approve an order. All four are fixed and rerun.

## What was not tested

- Power BI Desktop (opening, refreshing, any measure on screen).
- The Power Automate flow was not run again by the tester; its results are read from saved files.
- The one-working-day escalation: it is not built.
- Files open in Excel, other PCs, real data, many users.
- Typos, changed values and split orders in duplicates (known limit).
- Any real stakeholder opinion.
- Online price and licence claims.
