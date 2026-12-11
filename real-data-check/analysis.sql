-- Real-data check, SQLite. analyse.py loads data/la_invoices.csv into table `lines` (one row per invoice line),
-- runs this file, and writes each "-- OUTPUT name" query to outputs/name.csv.
-- median() and p90() are aggregates registered by analyse.py (SQLite has none built in).

-- Step 1: one row per INVOICE (a supplier's invoice number is only unique within a supplier; inv_id already combines them).
CREATE TABLE inv_group AS          -- the invoice's category group = the group of its largest line
SELECT inv_id, category_group FROM (
  SELECT inv_id, category_group,
         ROW_NUMBER() OVER (PARTITION BY inv_id ORDER BY amount DESC, category_group) AS rn FROM lines)
WHERE rn = 1;

CREATE TABLE invoice AS
SELECT l.inv_id,
       MIN(l.supplier_id)        AS supplier_id,
       g.category_group,
       MIN(l.po_prefix)          AS po_prefix,
       COUNT(DISTINCT l.po_id)   AS n_po,
       MAX(l.po_invoice_count)   AS po_invoice_count,
       MIN(l.po_date)            AS po_date,
       MIN(l.inv_date)           AS inv_date,      -- first receipt date if lines differ
       MAX(l.due_date)           AS due_date,      -- one value per invoice in this extract
       MAX(l.paid_date)          AS paid_date,     -- last payment date if paid in parts
       COUNT(*)                  AS n_lines,
       SUM(l.amount)             AS goods_amount,  -- goods lines only
       MAX(l.inv_total_all)      AS order_size,    -- the whole invoice, all lines: our "order size"
       MIN(l.payment_method)     AS payment_method,
       COUNT(DISTINCT l.inv_date) AS n_receipt_dates
FROM lines l JOIN inv_group g USING (inv_id)
GROUP BY l.inv_id;

-- Step 2: the day counts. Invoices with a total of zero or less (credit notes) are left out of the analysis.
CREATE TABLE inv AS
SELECT *,
  julianday(due_date)  - julianday(inv_date)  AS terms_days,       -- receipt to due date
  julianday(paid_date) - julianday(due_date)  AS paid_vs_due,      -- negative = paid early
  MAX(0, julianday(paid_date) - julianday(due_date)) AS late_days, -- 0 when on time
  julianday(paid_date) - julianday(inv_date)  AS inv_to_paid,
  MAX(0, julianday(paid_date) - julianday(inv_date) - 30) AS late_days_30,  -- against 30 days from receipt (assumption)
  julianday(inv_date)  - julianday(po_date)   AS order_to_inv,
  julianday(paid_date) - julianday(po_date)   AS order_to_paid,
  CASE WHEN order_size <= 2500 THEN 'Up to $2,500' ELSE 'Over $2,500' END AS size_band,
  -- one-off order: one PO, that PO has only this one invoice in the whole dataset, an ordinary "CPO", PO not dated after the invoice
  CASE WHEN n_po = 1 AND po_invoice_count = 1 AND po_prefix = 'CPO' AND inv_date >= po_date THEN 1 ELSE 0 END AS one_off
FROM invoice WHERE order_size > 0;

-- Step 3: late payment is not spread evenly, so keep a per-supplier tally and pick out the supplier with most late invoices.
CREATE TABLE sup_late AS
SELECT supplier_id, COUNT(*) AS n, SUM(late_days > 0) AS late, SUM(late_days) AS late_days FROM inv GROUP BY supplier_id;
CREATE TABLE top_late AS SELECT supplier_id FROM sup_late ORDER BY late DESC, supplier_id LIMIT 1;

-- OUTPUT data_overview
SELECT 'Lines in the extract' AS item, COUNT(*) AS value FROM lines
UNION ALL SELECT 'Invoices (supplier + invoice number)', COUNT(*) FROM invoice
UNION ALL SELECT 'Suppliers', COUNT(DISTINCT supplier_id) FROM lines
UNION ALL SELECT 'Dollars on the goods lines', ROUND(SUM(amount)) FROM lines
UNION ALL SELECT 'Invoices with more than one line', COUNT(*) FROM invoice WHERE n_lines > 1
UNION ALL SELECT 'Most lines on one invoice', MAX(n_lines) FROM invoice
UNION ALL SELECT 'Invoices whose lines carry more than one receipt date', COUNT(*) FROM invoice WHERE n_receipt_dates > 1
UNION ALL SELECT 'Invoices spread over more than one PO', COUNT(*) FROM invoice WHERE n_po > 1
UNION ALL SELECT 'Invoices that also hold non-goods lines (services, freight, tax)', COUNT(*) FROM invoice WHERE order_size > goods_amount + 0.005
UNION ALL SELECT 'Invoices with a total of zero or less (left out)', COUNT(*) FROM invoice WHERE order_size <= 0
UNION ALL SELECT 'Invoices analysed', COUNT(*) FROM inv
UNION ALL SELECT 'Duplicate invoice-line keys', COUNT(*) - COUNT(DISTINCT inv_id || '|' || inv_line || '|' || inv_dist_line) FROM lines
UNION ALL SELECT 'Invoices with due date before receipt date', COUNT(*) FROM inv WHERE terms_days < 0
UNION ALL SELECT 'Invoices paid before receipt date', COUNT(*) FROM inv WHERE inv_to_paid < 0
UNION ALL SELECT 'Invoices with PO dated after the invoice', COUNT(*) FROM inv WHERE order_to_inv < 0
UNION ALL SELECT 'Invoices paid more than 365 days after receipt', COUNT(*) FROM inv WHERE inv_to_paid > 365
UNION ALL SELECT 'One-off orders (used for order-to-invoice)', COUNT(*) FROM inv WHERE one_off = 1;

-- OUTPUT validation_terms_days
SELECT CAST(terms_days AS INTEGER) AS days_from_receipt_to_due, COUNT(*) AS invoices,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM inv), 1) AS pct_of_invoices
FROM inv GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

-- OUTPUT validation_weekday
SELECT CASE strftime('%w', d) WHEN '0' THEN '7 Sun' WHEN '1' THEN '1 Mon' WHEN '2' THEN '2 Tue' WHEN '3' THEN '3 Wed'
                              WHEN '4' THEN '4 Thu' WHEN '5' THEN '5 Fri' ELSE '6 Sat' END AS weekday,
       SUM(kind = 'receipt') AS receipt_dates, SUM(kind = 'due') AS due_dates, SUM(kind = 'paid') AS payment_dates
FROM (SELECT 'receipt' AS kind, inv_date AS d FROM inv UNION ALL SELECT 'due', due_date FROM inv UNION ALL SELECT 'paid', paid_date FROM inv)
GROUP BY 1 ORDER BY 1;

-- OUTPUT validation_payment_timing
SELECT payment_method, COUNT(*) AS invoices,
       median(paid_vs_due) AS median_days_paid_vs_due,
       MIN(paid_vs_due) AS earliest,
       ROUND(100.0 * AVG(paid_vs_due BETWEEN -7 AND -1), 1) AS pct_paid_1_to_7_days_before_due,
       ROUND(100.0 * AVG(paid_vs_due = 0), 1) AS pct_paid_on_due_date,
       ROUND(100.0 * AVG(paid_vs_due > 0), 1) AS pct_paid_after_due,
       MAX(paid_vs_due) AS latest
FROM inv GROUP BY payment_method
UNION ALL
SELECT 'ALL', COUNT(*), median(paid_vs_due), MIN(paid_vs_due), ROUND(100.0 * AVG(paid_vs_due BETWEEN -7 AND -1), 1),
       ROUND(100.0 * AVG(paid_vs_due = 0), 1), ROUND(100.0 * AVG(paid_vs_due > 0), 1), MAX(paid_vs_due) FROM inv;

-- OUTPUT validation_po_type
SELECT CASE WHEN n_po > 1 THEN 'Invoice spans several POs'
            WHEN po_invoice_count > 1 THEN 'PO has several invoices' ELSE 'PO has this one invoice' END AS po_pattern,
       po_prefix, COUNT(*) AS invoices,
       median(order_to_inv) AS median_po_to_invoice_days, p90(order_to_inv) AS p90_po_to_invoice_days,
       SUM(order_to_inv < 0) AS po_dated_after_invoice
FROM inv GROUP BY 1, 2 ORDER BY 1, 2;

-- OUTPUT validation_lines_per_invoice
SELECT CASE WHEN n_lines = 1 THEN '1 line' WHEN n_lines <= 5 THEN '2-5 lines' WHEN n_lines <= 20 THEN '6-20 lines' ELSE 'over 20 lines' END AS band,
       COUNT(*) AS invoices, SUM(n_lines) AS lines,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM inv), 1) AS pct_of_invoices,
       ROUND(100.0 * SUM(n_lines) / (SELECT SUM(n_lines) FROM inv), 1) AS pct_of_lines
FROM inv GROUP BY 1 ORDER BY MIN(n_lines);

-- OUTPUT line_vs_invoice_check
-- Does "small orders take longer" survive when each invoice counts once? Days from PO date to payment, all orders (no one-off filter).
SELECT 'Per line, banded by line amount' AS basis, CASE WHEN amount <= 2500 THEN 'Up to $2,500' ELSE 'Over $2,500' END AS size_band,
       COUNT(*) AS n, ROUND(AVG(julianday(paid_date) - julianday(po_date)), 1) AS mean_po_to_paid_days,
       median(julianday(paid_date) - julianday(po_date)) AS median_po_to_paid_days,
       ROUND(AVG(julianday(paid_date) - julianday(inv_date)), 1) AS mean_invoice_to_paid_days,
       median(julianday(paid_date) - julianday(inv_date)) AS median_invoice_to_paid_days
FROM lines GROUP BY 2
UNION ALL
SELECT 'Per line, banded by invoice total', CASE WHEN inv_total_all <= 2500 THEN 'Up to $2,500' ELSE 'Over $2,500' END,
       COUNT(*), ROUND(AVG(julianday(paid_date) - julianday(po_date)), 1), median(julianday(paid_date) - julianday(po_date)),
       ROUND(AVG(julianday(paid_date) - julianday(inv_date)), 1), median(julianday(paid_date) - julianday(inv_date))
FROM lines WHERE inv_total_all > 0 GROUP BY 2
UNION ALL
SELECT 'Per invoice (each counted once)', size_band, COUNT(*), ROUND(AVG(order_to_paid), 1), median(order_to_paid),
       ROUND(AVG(inv_to_paid), 1), median(inv_to_paid)
FROM inv GROUP BY 2
UNION ALL
SELECT 'Per invoice, one-off orders only', size_band, COUNT(*), ROUND(AVG(order_to_paid), 1), median(order_to_paid),
       ROUND(AVG(inv_to_paid), 1), median(inv_to_paid)
FROM inv WHERE one_off = 1 GROUP BY 2;

-- OUTPUT stage_summary
SELECT 'Order (PO date) to invoice received' AS stage, 'one-off orders' AS covers, COUNT(order_to_inv) AS invoices,
       ROUND(AVG(CASE WHEN one_off = 1 THEN order_to_inv END), 1) AS mean_days,
       median(CASE WHEN one_off = 1 THEN order_to_inv END) AS median_days, p90(CASE WHEN one_off = 1 THEN order_to_inv END) AS p90_days
FROM inv WHERE one_off = 1
UNION ALL SELECT 'Invoice received to due date (payment terms)', 'all invoices', COUNT(*), ROUND(AVG(terms_days), 1), median(terms_days), p90(terms_days) FROM inv
UNION ALL SELECT 'Due date to paid (negative = paid early)', 'all invoices', COUNT(*), ROUND(AVG(paid_vs_due), 1), median(paid_vs_due), p90(paid_vs_due) FROM inv
UNION ALL SELECT 'Days paid after due date (on time counts as 0)', 'all invoices', COUNT(*), ROUND(AVG(late_days), 1), median(late_days), p90(late_days) FROM inv
UNION ALL SELECT 'Days paid after due date, late invoices only', 'late invoices', COUNT(*), ROUND(AVG(late_days), 1), median(late_days), p90(late_days) FROM inv WHERE late_days > 0
UNION ALL SELECT 'Invoice received to paid', 'all invoices', COUNT(*), ROUND(AVG(inv_to_paid), 1), median(inv_to_paid), p90(inv_to_paid) FROM inv
UNION ALL SELECT 'Order (PO date) to paid', 'one-off orders', COUNT(*), ROUND(AVG(order_to_paid), 1), median(order_to_paid), p90(order_to_paid) FROM inv WHERE one_off = 1;

-- OUTPUT late_payment
SELECT 'City due date' AS standard, COUNT(*) AS invoices,
       ROUND(100.0 * AVG(late_days > 0), 1) AS pct_late, ROUND(100.0 * AVG(late_days > 7), 1) AS pct_over_7_days_late,
       ROUND(100.0 * AVG(late_days > 30), 1) AS pct_over_30_days_late,
       ROUND(AVG(late_days), 1) AS mean_days_late_all_invoices,
       ROUND(AVG(CASE WHEN late_days > 0 THEN late_days END), 1) AS mean_days_late_if_late,
       median(CASE WHEN late_days > 0 THEN late_days END) AS median_days_late_if_late,
       ROUND(100.0 * SUM(CASE WHEN late_days > 30 THEN late_days ELSE 0 END) / SUM(late_days), 1) AS pct_of_late_days_from_over_30_late
FROM inv
UNION ALL
SELECT '30 days from receipt (my assumption)', COUNT(*),
       ROUND(100.0 * AVG(late_days_30 > 0), 1), ROUND(100.0 * AVG(late_days_30 > 7), 1), ROUND(100.0 * AVG(late_days_30 > 30), 1),
       ROUND(AVG(late_days_30), 1), ROUND(AVG(CASE WHEN late_days_30 > 0 THEN late_days_30 END), 1),
       median(CASE WHEN late_days_30 > 0 THEN late_days_30 END),
       ROUND(100.0 * SUM(CASE WHEN late_days_30 > 30 THEN late_days_30 ELSE 0 END) / SUM(late_days_30), 1)
FROM inv;

-- OUTPUT late_concentration
SELECT 'Suppliers in the extract' AS item, COUNT(*) AS value FROM sup_late
UNION ALL SELECT 'Suppliers with at least one late invoice', SUM(late > 0) FROM sup_late
UNION ALL SELECT 'Late invoices', SUM(late) FROM sup_late
UNION ALL SELECT '% of late invoices from the one supplier with most late invoices', ROUND(100.0 * MAX(late) / SUM(late), 1) FROM sup_late
UNION ALL SELECT '% of that supplier''s own invoices that were late', ROUND(100.0 * late / n, 1) FROM sup_late WHERE supplier_id = (SELECT supplier_id FROM top_late)
UNION ALL SELECT '% of all late days from that supplier', ROUND(100.0 * late_days / (SELECT SUM(late_days) FROM sup_late), 1) FROM sup_late WHERE supplier_id = (SELECT supplier_id FROM top_late)
UNION ALL SELECT '% of late invoices from the top 5 suppliers', ROUND(100.0 * SUM(late) / (SELECT SUM(late) FROM sup_late), 1) FROM (SELECT late FROM sup_late ORDER BY late DESC LIMIT 5)
UNION ALL SELECT '% of invoices late, without that supplier', ROUND(100.0 * AVG(late_days > 0), 1) FROM inv WHERE supplier_id <> (SELECT supplier_id FROM top_late)
UNION ALL SELECT '% of invoices over 30 days late, without that supplier', ROUND(100.0 * AVG(late_days > 30), 1) FROM inv WHERE supplier_id <> (SELECT supplier_id FROM top_late)
UNION ALL SELECT 'Mean days paid late, all invoices, without that supplier', ROUND(AVG(late_days), 1) FROM inv WHERE supplier_id <> (SELECT supplier_id FROM top_late)
UNION ALL SELECT 'That supplier''s share of all invoices (%)', ROUND(100.0 * n / (SELECT SUM(n) FROM sup_late), 1) FROM sup_late WHERE supplier_id = (SELECT supplier_id FROM top_late);

-- OUTPUT size_comparison
SELECT size_band, COUNT(*) AS invoices,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM inv), 1) AS pct_of_invoices,
       ROUND(100.0 * SUM(order_size) / (SELECT SUM(order_size) FROM inv), 1) AS pct_of_dollars,
       median(order_size) AS median_invoice_total,
       median(terms_days) AS median_terms_days, ROUND(AVG(terms_days), 1) AS mean_terms_days,
       median(paid_vs_due) AS median_paid_vs_due, ROUND(100.0 * AVG(late_days > 0), 1) AS pct_late,
       ROUND(100.0 * AVG(late_days > 30), 1) AS pct_over_30_days_late, ROUND(AVG(late_days), 1) AS mean_late_days_all,
       ROUND(100.0 * AVG(late_days_30 > 0), 1) AS pct_late_vs_30_day_standard,
       median(inv_to_paid) AS median_invoice_to_paid, ROUND(AVG(inv_to_paid), 1) AS mean_invoice_to_paid,
       SUM(one_off) AS one_off_orders,
       median(CASE WHEN one_off = 1 THEN order_to_inv END) AS median_order_to_invoice_one_off,
       ROUND(AVG(CASE WHEN one_off = 1 THEN order_to_inv END), 1) AS mean_order_to_invoice_one_off,
       median(CASE WHEN one_off = 1 THEN order_to_paid END) AS median_order_to_paid_one_off,
       ROUND(AVG(CASE WHEN one_off = 1 THEN order_to_paid END), 1) AS mean_order_to_paid_one_off
FROM inv GROUP BY size_band ORDER BY size_band DESC;

-- OUTPUT size_by_group
SELECT category_group, size_band, COUNT(*) AS invoices, median(terms_days) AS median_terms_days,
       median(paid_vs_due) AS median_paid_vs_due, ROUND(100.0 * AVG(late_days > 0), 1) AS pct_late,
       ROUND(AVG(late_days), 1) AS mean_late_days_all,
       SUM(one_off) AS one_off_orders, median(CASE WHEN one_off = 1 THEN order_to_inv END) AS median_order_to_invoice_one_off
FROM inv GROUP BY 1, 2 ORDER BY 1, 2 DESC;

-- OUTPUT size_adjusted
-- Small minus large, compared inside cells (same category group, or same supplier) and then averaged with invoice-count weights.
-- Cells need at least 5 invoices in each size band.
WITH cell AS (
  SELECT 'none (all invoices together)' AS dim, '1' AS k, size_band, COUNT(*) AS n, AVG(late_days > 0) AS late, AVG(late_days) AS late_days, AVG(terms_days) AS terms FROM inv GROUP BY size_band
  UNION ALL SELECT 'same category group', category_group, size_band, COUNT(*), AVG(late_days > 0), AVG(late_days), AVG(terms_days) FROM inv GROUP BY category_group, size_band
  UNION ALL SELECT 'same supplier', supplier_id, size_band, COUNT(*), AVG(late_days > 0), AVG(late_days), AVG(terms_days) FROM inv GROUP BY supplier_id, size_band
  UNION ALL SELECT 'none, without the supplier with most late invoices', '1', size_band, COUNT(*), AVG(late_days > 0), AVG(late_days), AVG(terms_days)
    FROM inv WHERE supplier_id <> (SELECT supplier_id FROM top_late) GROUP BY size_band
  UNION ALL SELECT 'same category group, without that supplier', category_group, size_band, COUNT(*), AVG(late_days > 0), AVG(late_days), AVG(terms_days)
    FROM inv WHERE supplier_id <> (SELECT supplier_id FROM top_late) GROUP BY category_group, size_band),
pair AS (
  SELECT s.dim, s.n + l.n AS w, s.late - l.late AS d_late, s.late_days - l.late_days AS d_ld, s.terms - l.terms AS d_terms
  FROM cell s JOIN cell l ON s.dim = l.dim AND s.k = l.k AND s.size_band = 'Up to $2,500' AND l.size_band = 'Over $2,500'
  WHERE s.n >= 5 AND l.n >= 5)
SELECT dim AS compared_within, COUNT(*) AS cells, SUM(w) AS invoices_covered,
       ROUND(100.0 * SUM(w * d_late) / SUM(w), 1) AS small_minus_large_pct_points_late,
       ROUND(SUM(w * d_ld) / SUM(w), 1) AS small_minus_large_mean_late_days,
       ROUND(SUM(w * d_terms) / SUM(w), 1) AS small_minus_large_mean_terms_days
FROM pair GROUP BY dim ORDER BY CASE dim WHEN 'none (all invoices together)' THEN 1 WHEN 'same category group' THEN 2 WHEN 'same supplier' THEN 3 WHEN 'none, without the supplier with most late invoices' THEN 4 ELSE 5 END;
