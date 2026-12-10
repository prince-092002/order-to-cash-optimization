-- 03_kpis.sql: AS-IS KPI-01 to KPI-07, stage breakdown with bottleneck label, AR aging (AC-20/21), self-checks.
-- Population for KPI-01/02: paid orders, rejected duplicates excluded (requirements s8).

CREATE TABLE kpi_stage AS
WITH p AS (SELECT * FROM fact_order WHERE is_paid = 1 AND is_rejected = 0),
s AS (
    SELECT 1 AS ord, 'Approval' AS stage,            1 AS controllable, AVG(approval_days)    AS mean_days FROM p
    UNION ALL SELECT 2, 'Fulfilment',                1, AVG(fulfilment_days) FROM p
    UNION ALL SELECT 3, 'Invoicing',                 1, AVG(invoicing_days)  FROM p
    UNION ALL SELECT 4, 'Contractual terms',         0, AVG(terms_days)      FROM p
    UNION ALL SELECT 5, 'Late payment (signed)',     1, AVG(late_days)       FROM p)
SELECT ord, stage, controllable, mean_days,
       CASE WHEN controllable = 1 AND mean_days = (SELECT MAX(mean_days) FROM s WHERE controllable = 1)
            THEN 'BOTTLENECK (largest controllable stage)' ELSE '' END AS label
FROM s;

CREATE TABLE kpi_summary AS
WITH p AS (SELECT * FROM fact_order WHERE is_paid = 1 AND is_rejected = 0),
inv AS (SELECT * FROM fact_invoice)
SELECT 'KPI-01' AS kpi, 'Mean order-to-cash days (paid orders)' AS name, AVG(o2c_days) AS value, 'days' AS unit FROM p
UNION ALL SELECT 'KPI-03', 'Auto-approved share (AS-IS: every order goes to the manual queue)',
       1.0 * (SELECT COUNT(*) FROM clean_approvals WHERE approver LIKE 'Auto%') / (SELECT COUNT(*) FROM fact_order), 'share'
UNION ALL SELECT 'KPI-03x', 'Rule-eligible share (orders the proposed rule would auto-approve)', AVG(rule_eligible), 'share' FROM fact_order
UNION ALL SELECT 'KPI-04x', 'Later-exception rate among rule-eligible orders (AS-IS; proxy for KPI-04)',
       AVG(has_later_exception), 'share' FROM fact_order WHERE rule_eligible = 1
UNION ALL SELECT 'KPI-05', 'SLA breach rate (decided after 1 working day, or undecided at as-of)',
       AVG(CASE WHEN first_decision_ts IS NULL OR first_decision_ts > sla_deadline_ts THEN 1.0 ELSE 0.0 END), 'share' FROM fact_order
UNION ALL SELECT 'KPI-06', 'Invoice error rate (corrected / issued)', AVG(corrected), 'share' FROM inv
UNION ALL SELECT 'KPI-07', 'On-time payment share (paid on or before due / paid)', AVG(paid_on_time), 'share' FROM inv WHERE paid_on_time IS NOT NULL
UNION ALL SELECT 'DSO-style', 'Mean days invoice to paid (paid invoices)', AVG(julianday(paid_ts) - julianday(invoice_ts)), 'days' FROM inv WHERE paid_ts IS NOT NULL
UNION ALL SELECT 'Open', 'Share of non-rejected orders not paid at as-of', 1.0 - AVG(is_paid), 'share' FROM fact_order WHERE is_rejected = 0
UNION ALL SELECT 'Orders', 'Orders received', COUNT(*), 'count' FROM fact_order
UNION ALL SELECT 'Paid', 'Paid orders in KPI population', COUNT(*), 'count' FROM p;

-- AR aging at the as-of date, open invoices only
CREATE TABLE ar_aging AS
WITH b(ord, bucket) AS (VALUES (1, 'Not yet due'), (2, '1-30'), (3, '31-60'), (4, '61-90'), (5, 'Over 90')),
o AS (SELECT amount, CASE WHEN days_past_due_asof <= 0 THEN 1 WHEN days_past_due_asof <= 30 THEN 2
                          WHEN days_past_due_asof <= 60 THEN 3 WHEN days_past_due_asof <= 90 THEN 4 ELSE 5 END AS ord
      FROM fact_invoice WHERE is_open = 1)
SELECT b.ord, b.bucket, COUNT(o.ord) AS invoices, ROUND(COALESCE(SUM(o.amount), 0), 2) AS balance
FROM b LEFT JOIN o ON o.ord = b.ord GROUP BY b.ord, b.bucket ORDER BY b.ord;

-- Self-checks: record counts reconcile raw to KPI output; acceptance criteria that can fail
CREATE TABLE qc_checks AS
SELECT 'raw orders = fact_order rows' AS chk, (SELECT COUNT(*) FROM raw_orders) AS actual, (SELECT COUNT(*) FROM fact_order) AS expected
UNION ALL SELECT 'raw invoices = fact_invoice rows', (SELECT COUNT(*) FROM raw_invoices), (SELECT COUNT(*) FROM fact_invoice)
UNION ALL SELECT 'raw payments = fact_payment rows', (SELECT COUNT(*) FROM raw_payments), (SELECT COUNT(*) FROM fact_payment)
UNION ALL SELECT 'paid orders in fact = payments', (SELECT SUM(is_paid) FROM fact_order), (SELECT COUNT(*) FROM raw_payments)
UNION ALL SELECT 'AC-13 invoices per order > 1', (SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM clean_invoices), 0
UNION ALL SELECT 'AC-14 payments per invoice > 1', (SELECT COUNT(*) - COUNT(DISTINCT invoice_id) FROM clean_payments), 0
UNION ALL SELECT 'AC-15 paid amount differs from invoice by more than 0.01',
       (SELECT COUNT(*) FROM fact_invoice WHERE paid_ts IS NOT NULL AND ABS(paid_amount - amount) > 0.01), 0
UNION ALL SELECT 'AC-16 decisions missing time, approver or reason',
       (SELECT COUNT(*) FROM clean_approvals WHERE decision_ts = '' OR approver = '' OR reason = ''), 0
UNION ALL SELECT 'AC-11 stage sum differs from O2C (paid orders)',
       (SELECT COUNT(*) FROM fact_order WHERE is_paid = 1 AND is_rejected = 0 AND ABS(o2c_days -
         (approval_days + fulfilment_days + invoicing_days + terms_days + late_days)) > 0.000001), 0
UNION ALL SELECT 'AC-21 aging total minus open balance (cents)',
       (SELECT CAST(ROUND(100 * SUM(balance)) AS INTEGER) FROM ar_aging),
       (SELECT CAST(ROUND(100 * SUM(amount)) AS INTEGER) FROM fact_invoice WHERE is_open = 1);

-- One long table written to outputs/kpi_asis.csv
CREATE TABLE kpi_export AS
SELECT 'kpi' AS section, kpi AS item, name AS detail, value, unit FROM kpi_summary
UNION ALL SELECT 'stage', stage, label, mean_days, 'days' FROM kpi_stage
UNION ALL SELECT 'ar_aging', bucket, invoices || ' invoices', balance, 'USD' FROM ar_aging
UNION ALL SELECT 'check', chk, CASE WHEN actual = expected THEN 'PASS' ELSE 'FAIL' END, actual, 'expected ' || expected FROM qc_checks
UNION ALL SELECT 'cleaning', issue, '', rows_affected, 'rows' FROM clean_log;
