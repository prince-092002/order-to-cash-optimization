-- 02_model.sql: star schema. dim_customer, dim_date, fact_order (one row per order, five stage durations),
-- fact_invoice, fact_payment. All durations are calendar days (julianday differences).

CREATE TABLE dim_customer AS SELECT * FROM clean_customers;

-- One row per calendar day from the first order date to the as-of date.
CREATE TABLE dim_date AS
WITH RECURSIVE d(date_key) AS (
    SELECT (SELECT value FROM param WHERE name = 'order_window_start')
    UNION ALL
    SELECT date(date_key, '+1 day') FROM d
    WHERE date_key < (SELECT value FROM param WHERE name = 'as_of_date'))
SELECT date_key,
       CAST(strftime('%Y', date_key) AS INTEGER) AS year,
       CAST(strftime('%m', date_key) AS INTEGER) AS month,
       CAST(strftime('%w', date_key) AS INTEGER) AS weekday_num,            -- 0 = Sunday
       CASE WHEN strftime('%w', date_key) IN ('0', '6') THEN 0 ELSE 1 END AS is_working_day
FROM d;

CREATE TABLE fact_order AS
WITH dup AS (       -- duplicate = same customer, PO and value as an earlier order (requirements A-03)
    SELECT order_id, ROW_NUMBER() OVER (PARTITION BY customer_id, po_number, order_value
                                        ORDER BY order_ts, order_id) AS rn
    FROM clean_orders),
first_dec AS (SELECT order_id, decision_ts, decision FROM clean_approvals WHERE step = 'initial'),
sla_start AS (      -- weekend orders start 00:00 Monday; deadline = same clock time next working day
    SELECT order_id,
           CASE strftime('%w', order_ts) WHEN '6' THEN datetime(date(order_ts, '+2 days'))
                                         WHEN '0' THEN datetime(date(order_ts, '+1 day'))
                                         ELSE order_ts END AS s
    FROM clean_orders),
base AS (
    SELECT o.order_id, o.customer_id, o.order_ts, date(o.order_ts) AS order_date, o.order_value,
           CASE WHEN o.credit_limit IS NULL THEN 1 ELSE 0 END AS credit_missing,
           CASE WHEN o.entry_flag = 'Y' THEN 1 ELSE 0 END AS entry_flag,
           CASE WHEN dup.rn > 1 THEN 1 ELSE 0 END AS is_duplicate,
           f.decision_ts AS first_decision_ts,
           CASE WHEN f.decision = 'approved' THEN f.decision_ts END AS approved_ts,
           CASE WHEN f.decision = 'rejected' THEN 1 ELSE 0 END AS is_rejected,
           s.shipped_ts, i.invoice_ts, i.due_ts, p.payment_ts AS paid_ts,
           CASE WHEN i.corrected = 'Y' THEN 1 ELSE 0 END AS invoice_corrected,
           CASE WHEN EXISTS (SELECT 1 FROM clean_exceptions e
                             WHERE e.order_id = o.order_id AND e.known_at_entry = 'N') THEN 1 ELSE 0 END AS has_later_exception,
           datetime(ss.s, CASE strftime('%w', ss.s) WHEN '5' THEN '+3 days' ELSE '+1 day' END) AS sla_deadline_ts
             -- one working day; sla_working_days = 1 is asserted in src/build_db.py
    FROM clean_orders o
    JOIN dup USING (order_id)
    JOIN sla_start ss USING (order_id)
    LEFT JOIN first_dec f USING (order_id)
    LEFT JOIN clean_shipments s USING (order_id)
    LEFT JOIN clean_invoices i USING (order_id)
    LEFT JOIN clean_payments p USING (order_id))
SELECT b.*,
       CASE WHEN b.order_value <= CAST((SELECT value FROM param WHERE name = 'auto_approve_threshold') AS REAL)
             AND b.entry_flag = 0 AND b.credit_missing = 0 AND b.is_duplicate = 0 THEN 1 ELSE 0 END AS rule_eligible,
       CASE WHEN b.paid_ts IS NOT NULL THEN 1 ELSE 0 END AS is_paid,
       julianday(b.approved_ts) - julianday(b.order_ts)     AS approval_days,
       julianday(b.shipped_ts)  - julianday(b.approved_ts)  AS fulfilment_days,
       julianday(b.invoice_ts)  - julianday(b.shipped_ts)   AS invoicing_days,
       julianday(b.due_ts)      - julianday(b.invoice_ts)   AS terms_days,
       julianday(b.paid_ts)     - julianday(b.due_ts)       AS late_days,          -- signed: early is negative
       julianday(b.paid_ts)     - julianday(b.order_ts)     AS o2c_days
FROM base b;

CREATE TABLE fact_invoice AS
SELECT i.invoice_id, i.order_id, o.customer_id, i.invoice_ts, i.due_ts, i.terms_days, i.amount, i.original_amount,
       CASE WHEN i.corrected = 'Y' THEN 1 ELSE 0 END AS corrected,
       p.payment_ts AS paid_ts, p.amount AS paid_amount,
       CASE WHEN p.payment_ts IS NULL THEN 1 ELSE 0 END AS is_open,
       CASE WHEN p.payment_ts IS NULL THEN CAST(julianday((SELECT value FROM param WHERE name = 'as_of_date'))
                                                - julianday(date(i.due_ts)) AS INTEGER) END AS days_past_due_asof,
       CASE WHEN p.payment_ts <= i.due_ts THEN 1 WHEN p.payment_ts IS NOT NULL THEN 0 END AS paid_on_time
FROM clean_invoices i
JOIN clean_orders o USING (order_id)
LEFT JOIN clean_payments p USING (invoice_id);

CREATE TABLE fact_payment AS
SELECT p.payment_id, p.invoice_id, p.order_id, p.payment_ts, p.amount, p.payment_run,
       julianday(p.payment_ts) - julianday(i.due_ts) AS days_late
FROM clean_payments p JOIN clean_invoices i USING (invoice_id);
