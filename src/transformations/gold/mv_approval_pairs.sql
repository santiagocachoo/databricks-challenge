-- GOLD - mv_approval_pairs: who approves whose voids and discounts (Phase 3 "if time allows" item).
--
-- A void or discount usually needs a manager's approval. If one employee's approvals almost always come from
-- the same manager, and both look risky, that pair is worth a look. One row per employee-manager pair:
--   n_approvals, approved_amount     void + discount lines with an amount > 0 approved by that manager
--   share_of_employee_approvals      share of the employee's approved dollars that came from this manager
--   is_dominant_pair                 this manager approved 80%+ of the employee's approved dollars (10+ approvals)
--   employee_tier / manager_tier     tiers from gold.mv_employee_risk_score ('not scored' if below the bar)
-- Self-approvals (employee = manager) are excluded here; they are counted per store in mv_store_void_profile.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_approval_pairs
CLUSTER BY (employee_id)
COMMENT 'Employee-manager approval pairs for voids and discounts: count, dollars, share of the employee''s approvals, dominant-pair flag and both risk tiers.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH clean AS (SELECT dt, location_id, check_id FROM silver.mv_checks),
approvals AS (
  SELECT v.employee_id, v.manager_id, v.location_id, 'void' AS kind, v.amount
  FROM silver.st_voids v JOIN clean c ON c.dt = v.dt AND c.location_id = v.location_id AND c.check_id = v.check_id
  WHERE v.amount > 0 AND v.employee_id IS NOT NULL AND v.manager_id IS NOT NULL AND NOT v.is_self_approved
  UNION ALL
  SELECT d.employee_id, d.manager_id, d.location_id, 'discount' AS kind, d.amount
  FROM silver.st_discounts d JOIN clean c ON c.dt = d.dt AND c.location_id = d.location_id AND c.check_id = d.check_id
  WHERE d.amount > 0 AND d.employee_id IS NOT NULL AND d.manager_id IS NOT NULL AND NOT d.is_self_approved
),
pairs AS (
  SELECT employee_id, manager_id,
         mode(location_id)            AS location_id,
         count(*)                     AS n_approvals,
         count_if(kind = 'void')      AS n_void_approvals,
         count_if(kind = 'discount')  AS n_discount_approvals,
         sum(amount)                  AS approved_amount
  FROM approvals GROUP BY employee_id, manager_id
),
shares AS (
  SELECT p.*, try_divide(p.approved_amount, sum(p.approved_amount) OVER (PARTITION BY p.employee_id)) AS share
  FROM pairs p
)
SELECT
  s.employee_id,
  s.manager_id,
  s.location_id,
  st.store_name,
  s.n_approvals,
  s.n_void_approvals,
  s.n_discount_approvals,
  round(s.approved_amount, 2)            AS approved_amount,
  round(s.share, 3)                      AS share_of_employee_approvals,
  s.share >= 0.8 AND s.n_approvals >= 10 AS is_dominant_pair,
  coalesce(re.risk_tier, 'not scored')   AS employee_tier,
  coalesce(rm.risk_tier, 'not scored')   AS manager_tier
FROM shares s
LEFT JOIN gold.mv_employee_risk_score re ON re.employee_id = s.employee_id
LEFT JOIN gold.mv_employee_risk_score rm ON rm.employee_id = s.manager_id
LEFT JOIN silver.mv_stores st ON st.location_id = s.location_id;
