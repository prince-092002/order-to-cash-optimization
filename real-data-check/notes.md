# Real-data check: notes

**Source.** City of Los Angeles, "Checkbook L.A." (dataset pggv-e4fn), https://controllerdata.lacity.org/resource/pggv-e4fn. Licence: Creative Commons Attribution 4.0. Attribution: City of Los Angeles, Office of the Controller. Downloaded on 2026-12-10 with `get_data.py` (no login). The city is the customer; its suppliers stand in for distributors.

**What was kept.** Fiscal year 2026, paid lines with a positive amount and a PO date, invoice receipt date, due date and payment date, in 76 goods categories (plumbing and pipe, electrical, heating and cooling, hardware, tools; list in `get_data.py`). I chose generic category names a distributor would sell. About 7,500 rarer names, mostly vehicle-part SKUs, were left out. Result: 28,791 lines, 6,982 invoices, 190 suppliers, $37.0M. One invoice with a total of zero or less is left out, so the analysis covers 6,981. Left out by the filters: 3 cancelled or negative lines and 1,623 paid lines with no PO date. Supplier names were never downloaded; supplier, invoice and PO numbers are replaced by random codes.

**How it is read.** One row per invoice (a 180-line invoice counts once). Order size is the whole invoice total, including non-goods lines on the same invoice. "Late" means paid after the due date in the data. A second measure uses 30 days from invoice receipt, which is my assumption, not a contract term. Order-to-invoice time uses only one-off orders: one PO, only one invoice on it across all years, an ordinary "CPO" number, PO not dated after the invoice.

**Limits.**
- One public body, and the records show no supplier approval date, so this cannot test the approval rule.
- "Transaction date" is taken as the payment date; the dataset documentation does not say so. The data fits (see the validation tables).
- The invoice date is the city's receipt date, not the supplier's issue date.
- The due date looks calculated by the city (about 30 days from receipt, often moved to a Friday). It is not reset at payment, since 9.7% were paid after it.
- Invoice totals cover fiscal year 2026 lines only.
- Late payment is concentrated: one supplier holds two thirds of the late invoices, so averages depend on it.
- An invoice dated 2005 and some payments over 700 days late stay in; medians are shown next to means.

**Verdict.** The real records weaken "fix late payment first". Most invoices (90.3%) were paid on time, one supplier accounts for two thirds of the late ones, and the longer wait is between order and invoice (one-off median 11 days, mean 31.8, against 6.1 in the model). Like for like, paid versus due date is 1.6 days on average (median -2, signed, early = negative) against the model's 5.3; see `outputs/comparison.csv`. These records cannot test the approval rule. Against 30 days from receipt, 25.7% were late and payment averaged about 6 days over, so this finding depends on the city's due date.

Files: `data/la_invoices.csv`, `analysis.sql`, `analyse.py`, `outputs/*.csv` (including `comparison.csv`), `images/`, `test_real_data.py`.
