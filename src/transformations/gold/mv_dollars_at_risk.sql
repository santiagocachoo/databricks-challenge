-- GOLD - mv_dollars_at_risk: Phase 3 deliverable 02 ("How much is worth a review?").
--
-- For each restaurant: how many dollars it voided, discounted and comped ABOVE what it would have at the chain
-- median rate for the same sales. Example: a store with $500K in sales and a 1.5% void rate, where the median
-- store voids 0.8%, has (1.5% - 0.8%) x $500K = $3,500 of excess voids. Stores at or below the median add $0.
--   excess_*_amount       dollars above the chain median rate (never negative)
--   excess_total_amount   void + discount + comp excess
--   excess_per_1k_sales   excess dollars per $1,000 of gross sales (compares stores of different size)
--   annualized_excess     excess_total_amount scaled to 365 days
--   n_review_first / n_watch   employees in those tiers whose main store is this one
-- Excess is NOT stolen money: promotions, comps for service recovery and honest mistakes are in it too.
-- It is the size of the gap a review could look at, which is how we rank where to start.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_dollars_at_risk
COMMENT 'Per restaurant: void, discount and comp dollars above the chain median rate, total, per $1K of sales and annualized, plus flagged employees. Excess is a size of gap to review, not proven loss.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH days AS (SELECT count(DISTINCT dt) AS n_days FROM silver.mv_checks),
store AS (
  SELECT
    location_id,
    first(store_name, true)                                       AS store_name,
    count(*)                                                      AS n_receipts,
    sum(gross_sales)                                              AS gross_sales,
    sum(void_amount)                                              AS void_amount,
    sum(item_discounts + check_discounts)                         AS discount_amount,
    sum(CASE WHEN is_fully_comped THEN gross_sales ELSE 0 END)    AS comp_amount
  FROM silver.mv_checks
  GROUP BY location_id
  HAVING count(*) >= 200
),
med AS (
  SELECT
    percentile(try_divide(void_amount, gross_sales), 0.5)     AS med_void_rate,
    percentile(try_divide(discount_amount, gross_sales), 0.5) AS med_discount_rate,
    percentile(try_divide(comp_amount, gross_sales), 0.5)     AS med_comp_rate
  FROM store
),
excess AS (
  SELECT
    s.*,
    m.med_void_rate, m.med_discount_rate, m.med_comp_rate,
    greatest(0, s.void_amount     - m.med_void_rate     * s.gross_sales) AS excess_void_amount,
    greatest(0, s.discount_amount - m.med_discount_rate * s.gross_sales) AS excess_discount_amount,
    greatest(0, s.comp_amount     - m.med_comp_rate     * s.gross_sales) AS excess_comp_amount
  FROM store s CROSS JOIN med m
),
tiers AS (
  SELECT main_store_id AS location_id,
         count_if(risk_tier = 'review first') AS n_review_first,
         count_if(risk_tier = 'watch')        AS n_watch
  FROM gold.mv_employee_risk_score
  GROUP BY main_store_id
)
SELECT
  e.location_id,
  e.store_name,
  e.n_receipts,
  round(e.gross_sales, 2)                                     AS gross_sales,
  round(e.void_amount, 2)                                     AS void_amount,
  round(e.discount_amount, 2)                                 AS discount_amount,
  round(e.comp_amount, 2)                                     AS comp_amount,
  round(try_divide(e.void_amount, e.gross_sales), 5)          AS void_rate,
  round(try_divide(e.discount_amount, e.gross_sales), 5)      AS discount_rate,
  round(try_divide(e.comp_amount, e.gross_sales), 5)          AS comp_rate,
  round(e.med_void_rate, 5)                                   AS chain_median_void_rate,
  round(e.med_discount_rate, 5)                               AS chain_median_discount_rate,
  round(e.med_comp_rate, 5)                                   AS chain_median_comp_rate,
  round(e.excess_void_amount, 2)                              AS excess_void_amount,
  round(e.excess_discount_amount, 2)                          AS excess_discount_amount,
  round(e.excess_comp_amount, 2)                              AS excess_comp_amount,
  round(e.excess_void_amount + e.excess_discount_amount + e.excess_comp_amount, 2) AS excess_total_amount,
  round(1000 * try_divide(e.excess_void_amount + e.excess_discount_amount + e.excess_comp_amount, e.gross_sales), 2) AS excess_per_1k_sales,
  round((e.excess_void_amount + e.excess_discount_amount + e.excess_comp_amount) * 365 / d.n_days, 0) AS annualized_excess,
  d.n_days                                                    AS days_loaded,
  coalesce(t.n_review_first, 0)                               AS n_review_first,
  coalesce(t.n_watch, 0)                                      AS n_watch,
  rank() OVER (ORDER BY e.excess_void_amount + e.excess_discount_amount + e.excess_comp_amount DESC) AS excess_rank
FROM excess e
CROSS JOIN days d
LEFT JOIN tiers t ON t.location_id = e.location_id;
