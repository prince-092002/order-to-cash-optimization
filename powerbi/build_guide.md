# Power BI build guide: Order-to-Cash report

## The report is already built

`build_pbip.py` generates the whole report as a Power BI Project from `power_query.m`, `measures.dax` and `theme.json`. To use it:

1. Copy `powerbi\data\*.csv` (eight files, including `real_compare.csv` and `real_facts.csv` for page 3) to a short folder such as `C:\o2c_powerbi\data\` (or change `FOLDER_PATH` in `build_pbip.py` and re-run `python build_pbip.py`).
2. Open `order_to_cash.pbip` in Power BI Desktop. If your data folder differs, go to Home > Transform data > Edit parameters and set `FolderPath` (keep the final backslash).
3. Home > Refresh. Compare the cards and tables with `expected_values.md`.
4. File > Save as `order_to_cash.pbix`, then take the screenshots as in section G.

`python build_pbip.py` also validates the files (schemas, fields, layout). The segment "Unknown" in the source data is shown as "Not recorded" (calculated column `SegmentLabel`); page 2 uses the calculated column `ScenarioLabel` for plain-English scenario names and the extra `Verdict ...` measures for the headline and the three result lines. Page 3 "What do real records show?" reads `real_compare` and `real_facts` (written by `export_tables.py` from `real-data-check\outputs`) and uses the `Real ...` measures. The Stage chart bar colours come from the measure `Stage Color` (Format > Bars > Colors > fx > Field value).

## Appendix: manual build (not needed when you use the project above)

The steps below build pages 1 and 2 by hand (the page and table names have since changed: scenarios are Cautious / Expected (the test) / Optimistic, results read Met / Not met, and page 3 is only in the generated report; see `expected_values.md` for the current text). Layout numbers in sections E and F are the original plan; the generated report uses slightly larger text boxes and spacing.

About 60 minutes, mostly copy and paste. You need Power BI Desktop and these files in `powerbi\`: `data\*.csv`, `power_query.m`, `measures.dax`, `theme.json`, `expected_values.md`.

## Purpose

- Audience: the Finance Controller and the Credit Controller of a fictional Chicago wholesale distributor.
- Questions: where does order-to-cash lose time, and is rule-based approval worth doing against the pre-registered 2.0-day test?
- Drill path: KPI cards, then the stage chart (find the bottleneck), then the segment, region and month slicers, then the segment table.

Seed labels used on the pages: **seed 1** = the published dataset (page 1, and the "seed 1" series on page 2). **30-seed mean** = average over seeds 1 to 30 (page 2).

## A. Load the data

1. Open Power BI Desktop, start a blank report. Home > Transform data.
2. Parameter: Home > Manage parameters > New parameter. Name `FolderPath`, Type Text, Current value = the full path of your `powerbi\data` folder, ending in a backslash (for example `D:\work\o2c\powerbi\data\`). The placeholder `C:\path\to\powerbi\data\` inside `power_query.m` is only an example: replace it with your own path. OK.
3. For each of the eight tables in `power_query.m`: Home > New source > Blank query > Advanced editor, delete the text, paste the block under that table's `// =====` banner (not the banner line), Done. Rename the query (right-click > Rename) to the banner name: `dim_customer`, `dim_date`, `fact_order`, `fact_invoice`, `fact_payment`, `scenario_results`, `real_compare`, `real_facts`. If a query shows a yellow "credentials" bar, choose Edit credentials > Connect.
4. Home > Close & apply.

## B. Model

5. Model view. Delete any relationship Power BI created on its own, then add these (drag the From column onto the To column, then double-click the line to set cardinality and direction):

| From (many side) | To (one side) | Cardinality | Cross-filter direction | Active |
|---|---|---|---|---|
| fact_order[customer_id] | dim_customer[customer_id] | Many to one | Single | Yes |
| fact_order[order_date] | dim_date[date_key] | Many to one | Single | Yes |
| fact_invoice[order_id] | fact_order[order_id] | Many to one | Single | Yes |
| fact_payment[invoice_id] | fact_invoice[invoice_id] | Many to one | Single | Yes |

   No other relationships. `scenario_results` and `Stage` (created in step 7) stay unrelated on purpose. `fact_invoice` reaches `dim_customer` and `dim_date` only through `fact_order`, so there is exactly one path between any two tables and the segment, region and month slicers all filter the invoice KPIs (invoice error rate, paid on time). `Open Balance` and `Open Invoices` use `REMOVEFILTERS ( dim_date )`, so AR aging stays at the fixed as-of date 2026-11-30 and ignores the month slicer; segment and region still apply.
6. Select `dim_date` > Table tools > Mark as date table > Date column `date_key`.

## C. Calculated tables, columns and measures (from `measures.dax`)

7. Data view or Report view > Modeling > New table: paste the `Stage` block. Then select the table `Stage`, select column `Stage`, Column tools > Sort by column > `StageOrder`.
8. New column (select the home table named in the bracket first), one block at a time: `YearMonth`, `YearMonthSort` (dim_date); `SlaBreach` (fact_order); `AgingBucket`, `AgingOrder` (fact_invoice). `ScenarioOrder` already comes from the `scenario_results` query. Then set Sort by column: `YearMonth` by `YearMonthSort`; `AgingBucket` by `AgingOrder`; `scenario` by `ScenarioOrder`.
9. New measure. Copy from the name line down to the blank line; never copy // lines. One item at a time. Paste every measure block in sections 3 and 4 of `measures.dax`. Section 3 blocks go into `fact_order` or `fact_invoice` as the bracket says; section 4 blocks go into `scenario_results`. If Power BI rejects a name, it is a typing slip in the paste; the names are plain text before the first `=`.
10. Measure tools > Format for each measure:

| Measure | Format |
|---|---|
| KPI-01 Mean O2C Days, all Mean ... Days, Mean Days per Stage | Decimal, 2 places |
| KPI-03, KPI-03x, KPI-04, KPI-04x, KPI-05, KPI-06, KPI-07, all H3 rates, Auto-approved Share TO-BE | Percentage, 1 place |
| H1 Days Saved (both), H1 Threshold Days | Decimal, 2 places |
| H3 Threshold Rate | Percentage, 1 place |
| Open Balance | Currency $, 2 places |
| Real Percent | Percentage, 1 place |
| Real Invoices | Whole number, thousands separator |
| Orders Received, Paid Orders in KPI Population, Open Invoices | Whole number, thousands separator |

11. Check the model now: put `Orders Received`, `KPI-01 Mean O2C Days` and `Open Balance` on cards and compare with `expected_values.md` before building pages.

## D. Theme

12. View > Themes > Browse for themes > pick `powerbi\theme.json`. Colours are colour-blind safe; the page background is light grey.

## E. Page 1 "Where does the time go?"

Page size 16:9 (1280 x 720; Format page > Canvas settings > Type 16:9). Rename the page. In Format > Position set X, Y, Width, Height as listed. All numbers on this page are **seed 1**.

13. Title: Insert > Text box, X 20 Y 10 W 1240 H 40, text `Where does the time go? Order to cash, seed 1 (published dataset)`, 20 pt bold.
14. Slicers, Y 60 H 60, Format > Slicer settings > Style Dropdown:
    - X 20 W 300: `dim_customer[segment]`, title "Segment".
    - X 340 W 300: `dim_customer[region]`, title "Region".
    - X 660 W 300: `dim_date[YearMonth]`, title "Order month".
15. KPI cards, Y 130 H 90, W 196, X = 20, 226, 432, 638, 844, 1050. Each is a Card with one field, category label on:

| X | Field | Card title |
|---|---|---|
| 20 | `KPI-01 Mean O2C Days` | Mean order-to-cash days |
| 226 | `KPI-05 SLA Breach Rate` | SLA breach rate |
| 432 | `KPI-06 Invoice Error Rate` | Invoice error rate |
| 638 | `KPI-07 On-time Payment Share` | Paid on time |
| 844 | `KPI-03x Rule-eligible Share` | Orders the rule would auto-approve |
| 1050 | `KPI-04x Later-exception Rate (rule-eligible)` | Later exceptions among those |

16. Stage breakdown: Clustered bar chart, X 20 Y 235 W 620 H 280. Y-axis `Stage[Stage]`, X-axis `Mean Days per Stage`. Tooltips: `Stage Flag`. Data labels on, 2 decimals. Title "Mean days per stage (late payment is signed: early = negative)".
17. Bottleneck label: Card, X 660 Y 235 W 600 H 80, field `Bottleneck Label`, font 14, title off.
18. AR aging: Clustered column chart, X 660 Y 325 W 600 H 190. X-axis `fact_invoice[AgingBucket]`, Y-axis `Open Balance`, data labels on. Filters pane > this visual > `AgingBucket` > Advanced filtering > "is not blank". Title "Open balance by days past due, at 2026-11-30".
19. Table by segment: Table visual, X 20 Y 525 W 620 H 155. Columns `dim_customer[segment]`, `Mean Approval Days`, `Mean Fulfilment Days`, `Mean Invoicing Days`, `Mean Terms Days`, `Mean Late Payment Days`, `KPI-01 Mean O2C Days`. Format > Totals: Off. Title "Mean days by customer segment".
20. Open balance cards: two Cards, Y 525 H 75, W 292, X 660 and X 968: `Open Balance` and `Open Invoices`.
21. Note: Text box, X 660 Y 610 W 600 H 70, text: `Numbers on this page are seed 1: the published dataset, 2,500 orders, as of 2026-11-30. The 30-seed means are on page 2.`
22. Footer: Text box, X 20 Y 690 W 1240 H 24, 10 pt, text exactly: `Synthetic data; the verdict follows from our assumptions; it is not evidence about a real company.`

## F. Page 2 "Is the approval rule worth it?"

New page, same canvas. All page-2 numbers come from `scenario_results`; each chart shows the **30-seed mean** and **seed 1** as two series.

23. Title: Text box, X 20 Y 10 W 1240 H 40, `Is the approval rule worth it? Low, medium and high scenarios against the 2.0-day test`.
24. Verdict: Card, X 20 Y 60 W 1240 H 100, field `Verdict Text`, font 14, title "Pre-registered verdict (medium scenario, 30-seed mean)". If the text is cut off, enlarge the card or use font 12.
25. Days saved: Clustered column chart, X 20 Y 170 W 620 H 300. X-axis `scenario_results[scenario]`, Y-axis `H1 Days Saved (30-seed mean)` and `H1 Days Saved (seed 1)`, legend on, data labels on 2 decimals. Format > Y axis > Minimum 0, Maximum 2.5. Analytics > Constant line > Add: value 2, label "2.0-day threshold (H1)", colour `#B42318`. Title "Order-to-cash days saved vs the 2.0 needed".
26. Exceptions: Clustered column chart, X 660 Y 170 W 600 H 300. X-axis `scenario`, Y-axis `H3 Missed-exception Rate (30-seed mean)` and `H3 Missed-exception Rate (seed 1)`. Y axis Minimum 0, Maximum 0.05. Constant line value 0.01, label "1% limit (H3)". Title "Auto-approved orders later found to be exceptions".
27. Summary table: Table visual, X 20 Y 480 W 1240 H 140. Columns `scenario`, `H1 Days Saved (30-seed mean)`, `H1 Result`, `H3 Missed-exception Rate (30-seed mean)`, `H3 Result`, `Auto-approved Share TO-BE (30-seed mean)`. Format > Totals: Off. Colour: select `H1 Result` in the Values well > Conditional formatting > Font color > Format style "Field value" > based on field `H1 Result Color`; repeat for `H3 Result` with `H3 Result Color`.
28. Note: Text box, X 20 Y 625 W 1240 H 55: `30-seed mean = average of seeds 1 to 30. Seed 1 = the published dataset. Only the medium scenario is the pre-registered test (H1 and H3); low and high are context. Parameters were fixed before any TO-BE run; AS-IS results had been seen.`
29. Footer: same text box as step 22 (copy and paste it onto this page).

## G. Check and screenshot

30. Compare every card, chart label and table cell with `expected_values.md`. Differences beyond rounding mean a paste or relationship error.
31. File > Save as `order_to_cash.pbix` (do not commit the .pbix without checking its size).
32. Create the folder `powerbi\screenshots`. For each page: View > Fit to page, close the Filters pane, then press Win+Shift+S and capture the whole canvas. Save as `powerbi\screenshots\page1.png` (page 1, all slicers cleared) and `powerbi\screenshots\page2.png` (page 2). Check that the footer is visible in both.
