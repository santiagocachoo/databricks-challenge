-- GOLD - mv_review_case_receipts: Phase 3 deliverable 01, the evidence. For every review case
-- (gold.mv_review_cases), the receipts a manager should open first: the employee's 3 largest voids, 3 largest
-- discounts, 3 largest walkouts and 3 largest fully comped receipts (only kinds the employee actually has).
--   evidence      Void / Discount / Walkout / Comp
--   amount        dollars of that action on the receipt (void $, discount $, walked-out $, comped gross $)
--   detail        void reason or discount name, as rung at the register
--   approval      who approved it: 'Manager', 'Self-approved' or 'No approval'
-- The receipt key (dt, location_id, check_id) lets a manager find the original receipt in the POS.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_review_case_receipts
CLUSTER BY (case_id)
COMMENT 'Example receipts behind each review case: largest voids, discounts, walkouts and comps of the employee, with reason and approval.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH cases AS (
  SELECT case_id, employee_id, risk_tier FROM gold.mv_review_cases
),
clean AS (
  SELECT dt, location_id, check_id, store_name, open_time, gross_sales, amount_paid, cash_paid, is_fully_comped
  FROM silver.mv_checks
),
voids AS (
  SELECT v.employee_id, v.dt, v.location_id, v.check_id, 'Void' AS evidence,
         sum(v.amount) AS amount,
         concat_ws(', ', collect_set(v.void_reason)) AS detail,
         CASE WHEN bool_or(v.is_self_approved) THEN 'Self-approved'
              WHEN bool_and(v.manager_id IS NULL) THEN 'No approval' ELSE 'Manager' END AS approval
  FROM silver.st_voids v JOIN cases c ON c.employee_id = v.employee_id
  WHERE v.amount > 0
  GROUP BY v.employee_id, v.dt, v.location_id, v.check_id
),
discounts AS (
  SELECT d.employee_id, d.dt, d.location_id, d.check_id,
         CASE WHEN d.is_walkout THEN 'Walkout' ELSE 'Discount' END AS evidence,
         sum(d.amount) AS amount,
         concat_ws(', ', collect_set(d.discount_name)) AS detail,
         CASE WHEN bool_or(d.is_self_approved) THEN 'Self-approved'
              WHEN bool_and(d.no_manager) THEN 'No approval' ELSE 'Manager' END AS approval
  FROM silver.st_discounts d JOIN cases c ON c.employee_id = d.employee_id
  WHERE d.amount > 0
  GROUP BY d.employee_id, d.dt, d.location_id, d.check_id, CASE WHEN d.is_walkout THEN 'Walkout' ELSE 'Discount' END
),
comps AS (
  SELECT DISTINCT i.employee_id, i.dt, i.location_id, i.check_id
  FROM silver.st_items i JOIN cases c ON c.employee_id = i.employee_id
),
comp_rows AS (
  SELECT x.employee_id, x.dt, x.location_id, x.check_id, 'Comp' AS evidence,
         k.gross_sales AS amount, 'Whole receipt comped (paid $0)' AS detail, CAST(NULL AS STRING) AS approval
  FROM comps x JOIN clean k ON k.dt = x.dt AND k.location_id = x.location_id AND k.check_id = x.check_id
  WHERE k.is_fully_comped
),
evidence AS (
  SELECT * FROM voids UNION ALL SELECT * FROM discounts UNION ALL SELECT * FROM comp_rows
),
ranked AS (
  SELECT e.*, row_number() OVER (PARTITION BY e.employee_id, e.evidence ORDER BY e.amount DESC, e.dt, e.check_id) AS rn
  FROM evidence e
  -- only clean receipts (exact copies removed)
  JOIN clean k ON k.dt = e.dt AND k.location_id = e.location_id AND k.check_id = e.check_id
)
SELECT
  c.case_id,
  c.risk_tier,
  r.evidence,
  r.rn                          AS evidence_rank,
  r.dt,
  r.location_id,
  k.store_name,
  r.check_id,
  date_format(k.open_time, 'HH:mm') AS opened_at,
  round(r.amount, 2)            AS amount,
  r.detail,
  r.approval,
  round(k.gross_sales, 2)       AS receipt_gross_sales,
  round(k.amount_paid, 2)       AS receipt_amount_paid,
  round(k.cash_paid, 2)         AS receipt_cash_paid
FROM ranked r
JOIN cases c ON c.employee_id = r.employee_id
JOIN clean k ON k.dt = r.dt AND k.location_id = r.location_id AND k.check_id = r.check_id
WHERE r.rn <= 3;
