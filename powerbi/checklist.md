# Power BI checklist

The automatic checks on GitHub cannot open Power BI, so go through this list by hand after any change to the data or the report.

- [ ] Run `python run_all.py`, then `python powerbi/export_tables.py` and `python powerbi/verify_export.py`. All pass.
- [ ] Copy `powerbi/data/*.csv` to `C:\o2c_powerbi\data\`, or set the `FolderPath` parameter to your folder.
- [ ] Open `order_to_cash.pbix` and choose Home > Refresh. No errors.
- [ ] Page 1: every card and the stage chart match [expected_values.md](expected_values.md).
- [ ] Page 2: the headline still reads "Do not pilot the rule. Check the company's own records next."
- [ ] Page 3: the Los Angeles figures match.
- [ ] Try each slicer, then clear it. The numbers return to the expected values.
- [ ] Retake the three screenshots if anything on the page changed.

Last checked: not yet checked since this list was written.
