-- =====================================================================================
-- Ask Kovela: the safe data layer
-- =====================================================================================
--
-- WHAT THIS FILE DOES
--   1. Creates the schema "ai": a set of read-only VIEWS. These are the ONLY things the AI's
--      database login (kovela_ai) is allowed to read. A view is a saved query that looks like a
--      table. Here each one shows a cleaned-up, friendly version of the raw data.
--   2. Builds a BRANCH FILTER into every view that has branch data, so each question only ever
--      sees the branches its asker is allowed to see.
--   3. Creates the schema "app" with the audit-log table (app.ai_log).
--   4. Gives the kovela_ai login exactly one permission: read the ai views.
--
-- HOW TO RUN IT
--   Don't run it by hand. Run:   python tools/setup_ai_db.py
--   That script creates the kovela_ai login (with a random password), fills in the client's
--   branch-name prefix where you see {{BRANCH_PREFIX}}, and runs this file. It's safe to run again:
--   the ai schema is rebuilt from scratch each time.
--
-- WHY FRIENDLY VIEWS?
--   A small AI model writes better SQL when the data is easy to read. So the views:
--     - use plain column names (revenue, cost, profit, branch, product)
--     - do the joins in advance (a sale line already knows its branch, product and category)
--     - convert times to the shop's local clock (the raw data stores local time labelled as UTC)
--     - leave out technical columns (source_system, ingested_at …) and personal contact details
--
-- THE BRANCH FILTER
--   For every question, the app (never the AI) runs:
--       SELECT set_config('kovela.branches', 'BR001,BR002', true)
--   inside the same read-only transaction, listing the branches the logged-in user may see.
--   Each view keeps only rows whose branch is in that list:
--       branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','))
--   If the app forgot to set it, current_setting() raises an error or returns an empty list,
--   so the default is to show NOTHING rather than everything.
--
-- WHY "security_barrier"?
--   It tells PostgreSQL to apply the view's own WHERE filter BEFORE anything in the AI's query
--   runs. Without it, a cleverly written query could peek at rows the filter removes.
-- =====================================================================================


-- -------------------------------------------------------------------------------------
-- 0. Start clean. The ai schema only ever contains views, so dropping it loses no data.
-- -------------------------------------------------------------------------------------
DROP SCHEMA IF EXISTS ai CASCADE;
CREATE SCHEMA ai;
COMMENT ON SCHEMA ai IS 'Read-only, branch-filtered views for the Ask Kovela AI. Rebuilt by tools/setup_ai_db.py.';


-- -------------------------------------------------------------------------------------
-- 1. Dates covered by the data. The AI uses this to work out "last month" or "the last
--    30 days" relative to the newest sale, because this demo data ends on 1 Aug 2026.
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.data_dates WITH (security_barrier = true) AS
SELECT MIN((s.sale_at AT TIME ZONE 'UTC')::date) AS first_sale_date,
       MAX((s.sale_at AT TIME ZONE 'UTC')::date) AS last_sale_date
FROM raw.sales s
WHERE s.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.data_dates IS 'One row: the first and last day with sales. Treat last_sale_date as "today".';


-- -------------------------------------------------------------------------------------
-- 2. Branches (only the allowed ones)
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.branches WITH (security_barrier = true) AS
SELECT b.source_id                                    AS branch_id,
       replace(b.branch_name, {{BRANCH_PREFIX}}, '')  AS branch,        -- short name, e.g. 'CBD'
       b.branch_name                                  AS branch_full_name,
       b.town,
       b.county
FROM raw.branches b
WHERE b.source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.branches IS 'One row per branch the asker may see.';


-- -------------------------------------------------------------------------------------
-- 3. Products (the catalogue is the same for every branch, so no branch filter)
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.products WITH (security_barrier = true) AS
SELECT p.source_id                 AS product_id,
       p.product_name              AS product,
       p.generic_name,
       c.category_name             AS category,
       p.dosage_form,
       p.strength,
       p.pack_unit,
       p.requires_prescription     AS prescription_only,
       p.current_purchase_price    AS buying_price,
       p.current_selling_price     AS selling_price
FROM raw.products p
LEFT JOIN raw.product_categories c ON c.source_id = p.category_source_id;
COMMENT ON VIEW ai.products IS 'One row per product, with its category. Prices in KES.';


-- -------------------------------------------------------------------------------------
-- 4. Sales: one row per receipt (only the allowed branches)
--    Customer NAMES are left out on purpose (a decision still open in the plan, section 12);
--    the customer id and type are enough to count and group customers.
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.sales WITH (security_barrier = true) AS
SELECT s.source_id                                     AS sale_id,
       replace(b.branch_name, {{BRANCH_PREFIX}}, '')   AS branch,
       (s.sale_at AT TIME ZONE 'UTC')                  AS sold_at,      -- shop local time
       (s.sale_at AT TIME ZONE 'UTC')::date            AS sale_date,
       EXTRACT(HOUR FROM s.sale_at AT TIME ZONE 'UTC')::int AS sale_hour,
       s.customer_source_id                            AS customer_id,  -- empty for walk-ins
       cu.customer_type,                                                -- WALKIN, REGULAR, CORPORATE
       s.payment_method,                                                -- MPESA, CASH, CARD, INSURANCE, CREDIT
       s.total_amount                                  AS revenue,      -- KES
       s.discount_amount                               AS discount
FROM raw.sales s
JOIN raw.branches b ON b.source_id = s.branch_source_id
LEFT JOIN raw.customers cu ON cu.source_id = s.customer_source_id
WHERE s.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.sales IS 'One row per sale (receipt). revenue is the receipt total in KES.';


-- -------------------------------------------------------------------------------------
-- 5. Sale lines: one row per product on a receipt. The view the AI will use most:
--    it already carries the branch, product, category, revenue, cost and profit.
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.sale_lines WITH (security_barrier = true) AS
SELECT i.sale_source_id                                AS sale_id,
       replace(b.branch_name, {{BRANCH_PREFIX}}, '')   AS branch,
       (s.sale_at AT TIME ZONE 'UTC')                  AS sold_at,
       (s.sale_at AT TIME ZONE 'UTC')::date            AS sale_date,
       p.product_name                                  AS product,
       c.category_name                                 AS category,
       p.requires_prescription                         AS prescription_only,
       i.quantity,                                                       -- in the product's own pack unit
       i.net_amount                                    AS revenue,       -- KES, after discount
       i.quantity * i.unit_cost                        AS cost,          -- KES, what the stock cost to buy
       i.net_amount - i.quantity * i.unit_cost         AS profit,        -- KES, gross profit
       s.payment_method
FROM raw.sale_items i
JOIN raw.sales s             ON s.source_id = i.sale_source_id
JOIN raw.branches b          ON b.source_id = i.branch_source_id
JOIN raw.products p          ON p.source_id = i.product_source_id
LEFT JOIN raw.product_categories c ON c.source_id = p.category_source_id
WHERE i.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.sale_lines IS 'One row per product on a receipt, with revenue, cost and profit in KES.';


-- -------------------------------------------------------------------------------------
-- 6. Stock on the shelves now: one row per batch per branch
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.stock WITH (security_barrier = true) AS
SELECT replace(b.branch_name, {{BRANCH_PREFIX}}, '')   AS branch,
       p.product_name                                  AS product,
       c.category_name                                 AS category,
       bt.batch_number,
       bt.expiry_date,
       ib.quantity_on_hand                             AS units_on_hand,
       COALESCE(bt.unit_cost, p.current_purchase_price) AS unit_cost,
       ib.quantity_on_hand * COALESCE(bt.unit_cost, p.current_purchase_price) AS stock_value,  -- KES at cost
       (ib.last_movement_at AT TIME ZONE 'UTC')        AS last_movement_at
FROM raw.inventory_balances ib
JOIN raw.branches b          ON b.source_id = ib.branch_source_id
JOIN raw.products p          ON p.source_id = ib.product_source_id
LEFT JOIN raw.product_categories c ON c.source_id = p.category_source_id
LEFT JOIN raw.batches bt     ON bt.source_id = ib.batch_source_id
WHERE ib.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.stock IS 'Stock on the shelves now, one row per batch per branch; stock_value is at cost.';


-- -------------------------------------------------------------------------------------
-- 7. Stock count results: what each monthly count found missing or extra
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.stock_count_results WITH (security_barrier = true) AS
SELECT (a.adjustment_at AT TIME ZONE 'UTC')::date      AS counted_on,
       replace(b.branch_name, {{BRANCH_PREFIX}}, '')   AS branch,
       p.product_name                                  AS product,
       c.category_name                                 AS category,
       a.reason,                                                         -- SHRINKAGE or COUNT_DISCREPANCY
       a.quantity                                      AS units_change,  -- negative = missing, positive = found
       a.quantity * a.unit_cost                        AS value_change,  -- KES, negative = lost
       GREATEST(-a.quantity, 0) * a.unit_cost          AS value_missing, -- KES lost (0 if found)
       GREATEST(a.quantity, 0) * a.unit_cost           AS value_found    -- KES found (0 if missing)
FROM raw.stock_adjustments a
JOIN raw.branches b          ON b.source_id = a.branch_source_id
JOIN raw.products p          ON p.source_id = a.product_source_id
LEFT JOIN raw.product_categories c ON c.source_id = p.category_source_id
WHERE a.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.stock_count_results IS 'Differences found at stock counts. value_missing = stock lost, value_found = stock found, in KES at cost.';


-- -------------------------------------------------------------------------------------
-- 8. Suppliers (no phone numbers or e-mails: the AI never needs contact details)
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.suppliers WITH (security_barrier = true) AS
SELECT su.supplier_name  AS supplier,
       su.town,
       su.county,
       su.payment_terms_days
FROM raw.suppliers su;
COMMENT ON VIEW ai.suppliers IS 'One row per supplier. Contact details are deliberately left out.';


-- -------------------------------------------------------------------------------------
-- 9. Purchases: one row per product ordered from a supplier (only the allowed branches)
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.purchases WITH (security_barrier = true) AS
SELECT pi.purchase_source_id                           AS order_id,
       replace(b.branch_name, {{BRANCH_PREFIX}}, '')   AS branch,
       su.supplier_name                                AS supplier,
       (pu.ordered_at AT TIME ZONE 'UTC')::date        AS ordered_on,
       (pu.expected_delivery_at AT TIME ZONE 'UTC')::date AS expected_on,
       (pu.received_at AT TIME ZONE 'UTC')::date       AS received_on,
       p.product_name                                  AS product,
       c.category_name                                 AS category,
       pi.ordered_quantity                             AS units_ordered,
       pi.received_quantity                            AS units_received,
       pi.unit_cost,                                                     -- KES per unit
       pi.received_quantity * pi.unit_cost             AS amount,        -- KES actually bought
       bt.batch_number,
       bt.expiry_date,
       bt.expiry_date - (pu.received_at AT TIME ZONE 'UTC')::date AS shelf_life_days  -- days left when it arrived
FROM raw.purchase_items pi
JOIN raw.purchases pu        ON pu.source_id = pi.purchase_source_id
JOIN raw.branches b          ON b.source_id = pi.branch_source_id
JOIN raw.suppliers su        ON su.source_id = pi.supplier_source_id
JOIN raw.products p          ON p.source_id = pi.product_source_id
LEFT JOIN raw.product_categories c ON c.source_id = p.category_source_id
LEFT JOIN raw.batches bt     ON bt.source_id = pi.batch_source_id
WHERE pi.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.purchases IS 'One row per product line on a purchase order. amount = units_received x unit_cost, in KES.';


-- -------------------------------------------------------------------------------------
-- 10. Supplier deliveries: promised vs actual date, and how much arrived
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.deliveries WITH (security_barrier = true) AS
SELECT d.source_id                                     AS delivery_id,
       d.purchase_source_id                            AS order_id,
       replace(b.branch_name, {{BRANCH_PREFIX}}, '')   AS branch,
       su.supplier_name                                AS supplier,
       (d.expected_at AT TIME ZONE 'UTC')::date        AS promised_on,
       (d.delivered_at AT TIME ZONE 'UTC')::date       AS delivered_on,
       ((d.delivered_at AT TIME ZONE 'UTC')::date
        - (d.expected_at AT TIME ZONE 'UTC')::date)    AS days_late,     -- negative = early
       d.ordered_quantity                              AS units_ordered,
       d.delivered_quantity                            AS units_delivered,
       d.delivery_status                               AS status         -- COMPLETE or PARTIAL
FROM raw.supplier_deliveries d
JOIN raw.branches b          ON b.source_id = d.branch_source_id
JOIN raw.suppliers su        ON su.source_id = d.supplier_source_id
WHERE d.branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.deliveries IS 'One row per supplier delivery. days_late > 0 means late.';


-- -------------------------------------------------------------------------------------
-- 11. Transfers between branches (visible if EITHER end is an allowed branch)
-- -------------------------------------------------------------------------------------
CREATE VIEW ai.transfers WITH (security_barrier = true) AS
SELECT t.transfer_number,
       replace(fb.branch_name, {{BRANCH_PREFIX}}, '')  AS from_branch,
       replace(tb.branch_name, {{BRANCH_PREFIX}}, '')  AS to_branch,
       (t.requested_at AT TIME ZONE 'UTC')             AS requested_at,
       (t.dispatched_at AT TIME ZONE 'UTC')            AS dispatched_at,
       (t.received_at AT TIME ZONE 'UTC')              AS received_at,
       EXTRACT(EPOCH FROM t.received_at - t.requested_at) / 3600 AS hours_to_arrive,
       p.product_name                                  AS product,
       ti.dispatched_quantity                          AS units_sent,
       ti.received_quantity                            AS units_received,
       ti.received_quantity * ti.unit_cost             AS value,         -- KES at cost
       t.transfer_status                               AS status
FROM raw.transfers t
JOIN raw.transfer_items ti   ON ti.transfer_source_id = t.source_id
JOIN raw.branches fb         ON fb.source_id = t.from_branch_source_id
JOIN raw.branches tb         ON tb.source_id = t.to_branch_source_id
JOIN raw.products p          ON p.source_id = ti.product_source_id
WHERE t.from_branch_source_id = ANY (string_to_array(current_setting('kovela.branches'), ','))
   OR t.to_branch_source_id   = ANY (string_to_array(current_setting('kovela.branches'), ','));
COMMENT ON VIEW ai.transfers IS 'One row per product moved between branches.';


-- -------------------------------------------------------------------------------------
-- 11b. Ready-made views for multi-step questions (ASK_KOVELA_PLAN.md section 14.1, fix 3).
--     A small model makes most of its mistakes when one query has to do several steps (add up
--     per month, then compare each month with the one before). These views do those steps once,
--     correctly, so the question becomes a simple SELECT. They're built on the views above, so
--     the branch filter applies to them automatically.
-- -------------------------------------------------------------------------------------

-- Every product, every month in the data (a month with no sales shows 0), with the month before
CREATE VIEW ai.product_months WITH (security_barrier = true) AS
WITH months AS (
    SELECT generate_series(date_trunc('month', d.first_sale_date), date_trunc('month', d.last_sale_date), INTERVAL '1 month')::date AS month_start,
           d.first_sale_date, d.last_sale_date
    FROM ai.data_dates d
),
sold AS (
    SELECT date_trunc('month', l.sale_date)::date AS month_start, l.product,
           SUM(l.quantity) AS units, SUM(l.revenue) AS revenue, SUM(l.profit) AS profit
    FROM ai.sale_lines l
    GROUP BY 1, 2
),
grid AS (
    SELECT m.month_start, m.first_sale_date, m.last_sale_date, p.product, p.category,
           COALESCE(s.units, 0) AS units, COALESCE(s.revenue, 0) AS revenue, COALESCE(s.profit, 0) AS profit
    FROM months m
    CROSS JOIN ai.products p
    LEFT JOIN sold s ON s.month_start = m.month_start AND s.product = p.product
)
SELECT to_char(month_start, 'YYYY-MM')                                        AS month,
       product,
       category,
       units,
       revenue,
       profit,
       LAG(revenue) OVER (PARTITION BY product ORDER BY month_start)          AS revenue_month_before,
       100 * (revenue / NULLIF(LAG(revenue) OVER (PARTITION BY product ORDER BY month_start), 0) - 1) AS revenue_change_pct,
       (month_start >= first_sale_date
        AND (month_start + INTERVAL '1 month' - INTERVAL '1 day')::date <= last_sale_date) AS full_month   -- the whole month is in the data
FROM grid;
COMMENT ON VIEW ai.product_months IS 'One row per product per month: units, revenue, profit, and the change from the month before.';

-- Every branch, every month in the data, with the month before
CREATE VIEW ai.branch_months WITH (security_barrier = true) AS
WITH months AS (
    SELECT generate_series(date_trunc('month', d.first_sale_date), date_trunc('month', d.last_sale_date), INTERVAL '1 month')::date AS month_start,
           d.first_sale_date, d.last_sale_date
    FROM ai.data_dates d
),
sold AS (
    SELECT date_trunc('month', s.sale_date)::date AS month_start, s.branch,
           COUNT(*) AS sales, SUM(s.revenue) AS revenue
    FROM ai.sales s
    GROUP BY 1, 2
),
earned AS (
    SELECT date_trunc('month', l.sale_date)::date AS month_start, l.branch, SUM(l.profit) AS profit
    FROM ai.sale_lines l
    GROUP BY 1, 2
),
grid AS (
    SELECT m.month_start, m.first_sale_date, m.last_sale_date, b.branch,
           COALESCE(s.sales, 0) AS sales, COALESCE(s.revenue, 0) AS revenue, COALESCE(e.profit, 0) AS profit
    FROM months m
    CROSS JOIN ai.branches b
    LEFT JOIN sold s   ON s.month_start = m.month_start AND s.branch = b.branch
    LEFT JOIN earned e ON e.month_start = m.month_start AND e.branch = b.branch
)
SELECT to_char(month_start, 'YYYY-MM')                                        AS month,
       branch,
       sales,
       revenue,
       profit,
       LAG(revenue) OVER (PARTITION BY branch ORDER BY month_start)           AS revenue_month_before,
       100 * (revenue / NULLIF(LAG(revenue) OVER (PARTITION BY branch ORDER BY month_start), 0) - 1) AS revenue_change_pct,
       (month_start >= first_sale_date
        AND (month_start + INTERVAL '1 month' - INTERVAL '1 day')::date <= last_sale_date) AS full_month
FROM grid;
COMMENT ON VIEW ai.branch_months IS 'One row per branch per month: sales, revenue, profit, and the change from the month before.';

-- One row per transfer (ai.transfers has one row per product moved)
CREATE VIEW ai.transfer_summary WITH (security_barrier = true) AS
SELECT t.transfer_number,
       t.from_branch,
       t.to_branch,
       MIN(t.requested_at)    AS requested_at,
       MIN(t.received_at)     AS received_at,
       MIN(t.hours_to_arrive) AS hours_to_arrive,
       COUNT(*)               AS products,
       SUM(t.units_sent)      AS units_sent,
       SUM(t.units_received)  AS units_received,
       SUM(t.value)           AS value,
       MIN(t.status)          AS status
FROM ai.transfers t
GROUP BY t.transfer_number, t.from_branch, t.to_branch;
COMMENT ON VIEW ai.transfer_summary IS 'One row per transfer between branches, with its totals.';


-- -------------------------------------------------------------------------------------
-- 12. The audit log: every question asked, the SQL, and what happened.
--     It lives in its own schema "app", which the AI login can NOT read or write.
--     The app writes to it with its own login.
-- -------------------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS app;
CREATE TABLE IF NOT EXISTS app.ai_log (
    id          bigserial PRIMARY KEY,
    asked_at    timestamptz NOT NULL DEFAULT now(),
    username    text,                 -- who asked (from the login, once logins exist)
    branches    text,                 -- the branches they were allowed to see
    question    text NOT NULL,
    sql         text,                 -- the query the AI wrote (last attempt)
    status      text NOT NULL,        -- answered / declined / blocked / failed
    reason      text,                 -- why it was declined, blocked or failed
    rows        integer,              -- rows returned
    attempts    integer,              -- how many tries it took
    seconds     numeric(8, 2)         -- how long the whole answer took
);
COMMENT ON TABLE app.ai_log IS 'Audit trail of every Ask Kovela question. Not readable by kovela_ai.';
-- Added in step 6 (the page). "IF NOT EXISTS" keeps this safe to run again on an existing log.
ALTER TABLE app.ai_log ADD COLUMN IF NOT EXISTS feedback text;   -- 'up' or 'down': the asker's 👍 / 👎
ALTER TABLE app.ai_log ADD COLUMN IF NOT EXISTS reviewed text;   -- the owner's decision: 'added' (now a worked example) or 'dismissed'


-- -------------------------------------------------------------------------------------
-- 13. Permissions for the AI login (kovela_ai is created by tools/setup_ai_db.py).
--     Principle: give it exactly what it needs and nothing more ("least privilege").
-- -------------------------------------------------------------------------------------
-- Make sure it has NO access to the real tables or the audit log
REVOKE ALL ON SCHEMA raw FROM kovela_ai;
REVOKE ALL ON ALL TABLES IN SCHEMA raw FROM kovela_ai;
REVOKE ALL ON SCHEMA app FROM kovela_ai;
REVOKE ALL ON ALL TABLES IN SCHEMA app FROM kovela_ai;
REVOKE CREATE ON SCHEMA public FROM kovela_ai;

-- The one thing it may do: read the ai views
GRANT USAGE ON SCHEMA ai TO kovela_ai;
GRANT SELECT ON ALL TABLES IN SCHEMA ai TO kovela_ai;

-- Every session of this login is read-only and gives up after 5 seconds
ALTER ROLE kovela_ai SET default_transaction_read_only = on;
ALTER ROLE kovela_ai SET statement_timeout = '5s';
