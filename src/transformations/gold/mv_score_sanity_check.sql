-- GOLD - mv_score_sanity_check: Phase 3 deliverable 03 ("Does the score mean anything?").
--
-- The data has no fraud labels, so the score cannot be validated directly. The closest outside signal we have
-- is the HR file: employees marked 'Deleted' later left the company. If the score picks up something real,
-- flagged employees should have left more often than the rest. This table compares the share who left in
-- several cohorts of the eligible employees:
--   check_name     how employees are grouped (risk tier, top 10% on each signal, score quintile, ...)
--   cohort         the group within that check;  sort_order orders the groups for charts
--   pct_left       share of the cohort marked Deleted in HR
--   pct_left_rest  share among all OTHER eligible employees
--   lift           pct_left / pct_left_rest  (1.0 = no difference; 1.5 = left 50% more often)
-- Leaving is not misconduct (people quit for many reasons). A lift above 1 is a confidence signal, not proof.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_score_sanity_check
COMMENT 'Score sanity check: share of employees who later left (HR Deleted) by risk tier, by top-10% signal and by score quintile, vs everyone else. A confidence signal, not proof.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH base AS (
  SELECT
    r.employee_id,
    r.risk_tier,
    r.risk_score,
    r.top10_void, r.top10_discount, r.top10_walkout, r.top10_comp, r.top10_tip_over_bill,
    ntile(5) OVER (ORDER BY r.risk_score) AS score_quintile,
    coalesce(e.is_deleted_in_hr, false)   AS has_left
  FROM gold.mv_employee_risk_score r
  LEFT JOIN silver.mv_employees e ON e.employee_id = r.employee_id
),
long AS (
  SELECT employee_id, has_left, g.check_name, g.cohort, g.sort_order
  FROM base
  LATERAL VIEW explode(array(
    named_struct('check_name', 'Risk tier', 'cohort', risk_tier,
                 'sort_order', CASE risk_tier WHEN 'review first' THEN 1 WHEN 'watch' THEN 2 ELSE 3 END),
    named_struct('check_name', 'Score quintile', 'cohort', concat('Q', CAST(score_quintile AS STRING),
                 CASE score_quintile WHEN 1 THEN ' (lowest)' WHEN 5 THEN ' (highest)' ELSE '' END), 'sort_order', score_quintile),
    named_struct('check_name', 'Top 10% on voids',          'cohort', CASE WHEN top10_void          THEN 'Yes' ELSE 'No' END, 'sort_order', CASE WHEN top10_void          THEN 1 ELSE 2 END),
    named_struct('check_name', 'Top 10% on walkouts',       'cohort', CASE WHEN top10_walkout       THEN 'Yes' ELSE 'No' END, 'sort_order', CASE WHEN top10_walkout       THEN 1 ELSE 2 END),
    named_struct('check_name', 'Top 10% on discounts',      'cohort', CASE WHEN top10_discount      THEN 'Yes' ELSE 'No' END, 'sort_order', CASE WHEN top10_discount      THEN 1 ELSE 2 END),
    named_struct('check_name', 'Top 10% on comps',          'cohort', CASE WHEN top10_comp          THEN 'Yes' ELSE 'No' END, 'sort_order', CASE WHEN top10_comp          THEN 1 ELSE 2 END),
    named_struct('check_name', 'Top 10% on tips over bill', 'cohort', CASE WHEN top10_tip_over_bill THEN 'Yes' ELSE 'No' END, 'sort_order', CASE WHEN top10_tip_over_bill THEN 1 ELSE 2 END),
    named_struct('check_name', 'Top 10% on voids and walkouts', 'cohort',
                 CASE CAST(top10_void AS INT) + CAST(top10_walkout AS INT) WHEN 2 THEN 'Both' WHEN 1 THEN 'One' ELSE 'Neither' END,
                 'sort_order', 3 - CAST(top10_void AS INT) - CAST(top10_walkout AS INT))
  )) t AS g
),
totals AS (SELECT count(*) AS n_all, count_if(has_left) AS left_all FROM base),
grouped AS (
  SELECT check_name, cohort, min(sort_order) AS sort_order,
         count(*) AS n_employees, count_if(has_left) AS n_left
  FROM long
  GROUP BY check_name, cohort
)
SELECT
  g.check_name,
  g.cohort,
  g.sort_order,
  g.n_employees,
  g.n_left,
  round(100 * try_divide(g.n_left, g.n_employees), 1)                                   AS pct_left,
  round(100 * try_divide(t.left_all - g.n_left, t.n_all - g.n_employees), 1)            AS pct_left_rest,
  round(try_divide(try_divide(g.n_left, g.n_employees),
                   try_divide(t.left_all - g.n_left, t.n_all - g.n_employees)), 2)      AS lift,
  round(100 * try_divide(t.left_all, t.n_all), 1)                                       AS pct_left_all
FROM grouped g CROSS JOIN totals t;
