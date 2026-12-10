-- 01_clean.sql: clean the planted messiness (see docs/data_dictionary.md).
-- Inputs (loaded verbatim as TEXT by src/build_db.py): raw_customers, raw_orders, raw_approvals,
-- raw_shipments, raw_invoices, raw_payments, raw_exceptions, raw_event_log, and param(name, scenario, value).

CREATE TABLE clean_customers AS
SELECT customer_id,
       TRIM(customer_name)                                   AS customer_name,       -- trailing spaces
       COALESCE(NULLIF(TRIM(segment), ''), 'Unknown')        AS segment,             -- blanks
       CASE LOWER(TRIM(region))                                                         -- mixed spellings
            WHEN 'il' THEN 'IL' WHEN 'illinois' THEN 'IL'
            WHEN 'in' THEN 'IN' WHEN 'indiana'  THEN 'IN'
            WHEN 'wi' THEN 'WI' WHEN 'wisconsin' THEN 'WI' END AS region,
       CAST(terms_days AS INTEGER)                           AS terms_days,
       payment_run,
       CAST(credit_limit AS REAL)                            AS credit_limit
FROM raw_customers;

-- Order names are taken from the customer master (joined by customer_id); order timestamps: US format to ISO.
CREATE TABLE clean_orders AS
SELECT o.order_id, o.customer_id, c.customer_name, TRIM(o.po_number) AS po_number,
       CASE WHEN o.order_ts LIKE '__/__/____ __:__'
            THEN substr(o.order_ts, 7, 4) || '-' || substr(o.order_ts, 1, 2) || '-' || substr(o.order_ts, 4, 2)
                 || ' ' || substr(o.order_ts, 12, 5) || ':00'
            ELSE o.order_ts END                              AS order_ts,
       CAST(o.order_value AS REAL)                           AS order_value,
       CAST(NULLIF(o.credit_limit, '') AS REAL)              AS credit_limit,        -- NULL = missing credit data (real)
       o.entry_flag, NULLIF(o.flag_reason, '') AS flag_reason, NULLIF(o.sales_rep, '') AS sales_rep
FROM raw_orders o JOIN clean_customers c ON c.customer_id = o.customer_id;

CREATE TABLE clean_approvals AS
SELECT approval_id, order_id, queue_entered_ts, decision_ts, approver, decision, reason, step FROM raw_approvals;

CREATE TABLE clean_shipments AS
SELECT shipment_id, order_id, shipped_ts, NULLIF(carrier, '') AS carrier FROM raw_shipments;

CREATE TABLE clean_invoices AS
SELECT invoice_id, order_id, invoice_ts, due_ts, CAST(terms_days AS INTEGER) AS terms_days,
       CAST(amount AS REAL) AS amount, CAST(original_amount AS REAL) AS original_amount,
       corrected, NULLIF(corrected_ts, '') AS corrected_ts
FROM raw_invoices;

-- Payment timestamps: 'DD-Mon-YYYY HH:MM' to ISO.
CREATE TABLE clean_payments AS
SELECT payment_id, order_id, invoice_id,
       CASE WHEN payment_ts LIKE '__-___-____ __:__'
            THEN substr(payment_ts, 8, 4) || '-'
                 || printf('%02d', (instr('JanFebMarAprMayJunJulAugSepOctNovDec', substr(payment_ts, 4, 3)) + 2) / 3)
                 || '-' || substr(payment_ts, 1, 2) || ' ' || substr(payment_ts, 13, 5) || ':00'
            ELSE payment_ts END                              AS payment_ts,
       CAST(amount AS REAL) AS amount, payment_run
FROM raw_payments;

CREATE TABLE clean_exceptions AS
SELECT exception_id, order_id, exception_type, known_at_entry, recorded_ts, NULLIF(resolved_ts, '') AS resolved_ts
FROM raw_exceptions;

CREATE TABLE clean_event_log AS                               -- exact duplicate rows removed
SELECT DISTINCT case_id, activity, timestamp, resource FROM raw_event_log;

-- What cleaning changed (documented, reconciles raw to clean)
CREATE TABLE clean_log AS
SELECT 'orders: customer_name differed from master' AS issue, COUNT(*) AS rows_affected
  FROM raw_orders o JOIN raw_customers c ON c.customer_id = o.customer_id WHERE o.customer_name <> TRIM(c.customer_name)
UNION ALL SELECT 'customers: name had stray spaces', COUNT(*) FROM raw_customers WHERE customer_name <> TRIM(customer_name)
UNION ALL SELECT 'customers: region not a 2-letter code', COUNT(*) FROM raw_customers WHERE LENGTH(TRIM(region)) <> 2 OR region <> UPPER(region)
UNION ALL SELECT 'customers: blank segment', COUNT(*) FROM raw_customers WHERE TRIM(segment) = ''
UNION ALL SELECT 'orders: US-format timestamp', COUNT(*) FROM raw_orders WHERE order_ts LIKE '__/__/____ __:__'
UNION ALL SELECT 'orders: blank sales_rep', COUNT(*) FROM raw_orders WHERE sales_rep = ''
UNION ALL SELECT 'orders: blank credit_limit (real missing credit data, kept as NULL)', COUNT(*) FROM raw_orders WHERE credit_limit = ''
UNION ALL SELECT 'shipments: blank carrier', COUNT(*) FROM raw_shipments WHERE carrier = ''
UNION ALL SELECT 'payments: DD-Mon-YYYY timestamp', COUNT(*) FROM raw_payments WHERE payment_ts LIKE '__-___-____ __:__'
UNION ALL SELECT 'event_log: exact duplicate rows removed', (SELECT COUNT(*) FROM raw_event_log) - (SELECT COUNT(*) FROM clean_event_log);
