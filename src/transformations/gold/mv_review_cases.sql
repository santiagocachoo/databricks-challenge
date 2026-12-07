-- GOLD - mv_review_cases: Phase 3 deliverable 01 ("Why was this person flagged?") + part of 02 (dollars at risk).
--
-- One row per employee in the 'review first' or 'watch' tier of gold.mv_employee_risk_score. A score alone is
-- not something a manager can act on, so each case carries the evidence behind it:
--   case_id            anonymous case label (C-001 = highest ranked). Reports show case_id, never employee_id.
--   *_vs_median        the employee's rate divided by the median eligible employee (3.0 = three times typical)
--   excess_*_amount    dollars above what the employee would have voided / discounted at the median rate
--   why_flagged        the top-10% signals in plain words, strongest first, for people with no context
--   is_deleted_in_hr   the person later left the company (HR 'Deleted'); used by the score sanity check
-- Example receipts for every case: gold.mv_review_case_receipts.
-- A case is a reason to LOOK, never a verdict: the data has no fraud labels.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_review_cases
CLUSTER BY (risk_tier, main_store_id)
COMMENT 'Review cases: review-first and watch employees with their signals vs the median employee, dollars above the median and a plain-language reason. Anonymous case_id for reports.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH med AS (
  SELECT
    percentile(void_rate, 0.5)          AS med_void,
    percentile(discount_rate, 0.5)      AS med_discount,
    percentile(walkout_rate, 0.5)       AS med_walkout,
    percentile(comp_rate, 0.5)          AS med_comp,
    percentile(tip_over_bill_rate, 0.5) AS med_tip_over_bill
  FROM gold.mv_employee_risk_score
),
cases AS (
  -- dollar amounts and counts rebuilt from the rates (rate x base), so this table only needs the score table
  SELECT r.*,
         r.void_rate * r.gross_sales             AS void_amount,
         r.discount_rate * r.gross_sales         AS discount_amount,
         CAST(round(r.walkout_rate * r.n_receipts) AS INT) AS n_walkout_receipts,
         CAST(round(r.comp_rate * r.n_receipts) AS INT)    AS n_comped_receipts
  FROM gold.mv_employee_risk_score r
  WHERE r.risk_tier IN ('review first', 'watch')
),
ratios AS (
  SELECT
    c.*,
    round(try_divide(c.void_rate, m.med_void), 2)                   AS void_vs_median,
    round(try_divide(c.discount_rate, m.med_discount), 2)           AS discount_vs_median,
    round(try_divide(c.walkout_rate, nullif(m.med_walkout, 0)), 2)  AS walkout_vs_median,
    round(try_divide(c.comp_rate, m.med_comp), 2)                   AS comp_vs_median,
    round(try_divide(c.tip_over_bill_rate, m.med_tip_over_bill), 2) AS tip_over_bill_vs_median,
    greatest(0, c.void_amount - m.med_void * c.gross_sales)         AS excess_void_amount,
    greatest(0, c.discount_amount - m.med_discount * c.gross_sales) AS excess_discount_amount,
    m.med_walkout
  FROM cases c CROSS JOIN med m
)
SELECT
  concat('C-', lpad(CAST(row_number() OVER (ORDER BY r.risk_rank, r.employee_id) AS STRING), 3, '0')) AS case_id,
  r.employee_id,
  r.main_store_id,
  st.store_name                                    AS main_store_name,
  r.risk_tier,
  r.risk_rank,
  r.risk_score,
  r.n_top10_signals,
  round(r.gross_sales, 2)                          AS gross_sales,
  r.n_receipts,
  r.void_rate, r.discount_rate, r.walkout_rate, r.comp_rate, r.tip_over_bill_rate,
  r.void_vs_median, r.discount_vs_median, r.walkout_vs_median, r.comp_vs_median, r.tip_over_bill_vs_median,
  r.top10_void, r.top10_discount, r.top10_walkout, r.top10_comp, r.top10_tip_over_bill,
  round(r.void_amount, 2)                          AS void_amount,
  round(r.discount_amount, 2)                      AS discount_amount,
  r.n_walkout_receipts,
  r.n_comped_receipts,
  round(r.excess_void_amount, 2)                   AS excess_void_amount,
  round(r.excess_discount_amount, 2)               AS excess_discount_amount,
  round(r.excess_void_amount + r.excess_discount_amount, 2) AS excess_total_amount,
  concat_ws(' · ', filter(array(
    CASE WHEN r.top10_walkout THEN
      CASE WHEN r.med_walkout = 0 THEN concat('Walkouts on ', CAST(round(100 * r.walkout_rate, 1) AS STRING), '% of receipts (typical: none)')
           ELSE concat('Walkouts ', CAST(r.walkout_vs_median AS STRING), '× typical') END END,
    CASE WHEN r.top10_void          THEN concat('Voids ', CAST(r.void_vs_median AS STRING), '× typical') END,
    CASE WHEN r.top10_discount      THEN concat('Discounts ', CAST(r.discount_vs_median AS STRING), '× typical') END,
    CASE WHEN r.top10_comp          THEN concat('Comped receipts ', CAST(r.comp_vs_median AS STRING), '× typical') END,
    CASE WHEN r.top10_tip_over_bill THEN concat('Card tips over the bill ', CAST(r.tip_over_bill_vs_median AS STRING), '× typical') END
  ), x -> x IS NOT NULL))                          AS why_flagged,
  coalesce(e.is_deleted_in_hr, false)              AS is_deleted_in_hr
FROM ratios r
LEFT JOIN silver.mv_stores    st ON st.location_id = r.main_store_id
LEFT JOIN silver.mv_employees e  ON e.employee_id  = r.employee_id;
