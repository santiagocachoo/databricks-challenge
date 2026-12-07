-- GOLD - Phase 3 deliverable 04 (Munster deep dive), built for EVERY restaurant so the same view explains any
-- outlier. Munster (location 80) voids 2.29% of sales, 2.9x the chain median, every month. Two tables:
--
-- mv_store_void_profile: one row per restaurant, "what kind of void problem is this?"
--   top3_employee_share   share of the store's void $ rung by its 3 biggest voiders (high = a few people)
--   top_approver_share    share of manager-approved void $ approved by one manager (high = one approver)
--   pct_self_approved     void $ approved by the same person who voided
--   cash_share_*          cash share of payments on receipts with a void vs without (theft voids skew to cash)
--   void_pattern          plain-language reading: concentrated in a few people vs spread across the staff
--   *_chain_median        the same measure for the median store, to compare against
--
-- mv_store_void_reasons: one row per restaurant and void reason, with the chain-wide share of that reason.
CREATE OR REFRESH MATERIALIZED VIEW gold.mv_store_void_profile
COMMENT 'Per restaurant: who voids (concentration), who approves, self-approval, cash share on void receipts, top reason and a plain-language pattern, each with the chain median.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH clean AS (
  SELECT dt, location_id, check_id, store_name, gross_sales, amount_paid, cash_paid, has_void
  FROM silver.mv_checks
),
v AS (
  SELECT v.* FROM silver.st_voids v
  JOIN clean c ON c.dt = v.dt AND c.location_id = v.location_id AND c.check_id = v.check_id
),
store AS (
  SELECT location_id, first(store_name, true) AS store_name, count(*) AS n_receipts, sum(gross_sales) AS gross_sales,
         try_divide(sum(CASE WHEN has_void THEN cash_paid END), sum(CASE WHEN has_void THEN amount_paid END))         AS cash_share_void_receipts,
         try_divide(sum(CASE WHEN NOT has_void THEN cash_paid END), sum(CASE WHEN NOT has_void THEN amount_paid END)) AS cash_share_other_receipts
  FROM clean GROUP BY location_id HAVING count(*) >= 200
),
void_totals AS (
  SELECT location_id, count(*) AS n_void_lines, sum(amount) AS void_amount,
         try_divide(count_if(is_zero_amount), count(*))            AS pct_zero_amount_lines,
         try_divide(sum(CASE WHEN is_self_approved THEN amount ELSE 0 END), sum(amount)) AS pct_self_approved,
         count(DISTINCT employee_id)                               AS n_employees_voiding
  FROM v GROUP BY location_id
),
by_emp AS (
  SELECT location_id, employee_id, sum(amount) AS amt,
         row_number() OVER (PARTITION BY location_id ORDER BY sum(amount) DESC) AS rn
  FROM v GROUP BY location_id, employee_id
),
emp_conc AS (
  SELECT location_id, try_divide(sum(CASE WHEN rn <= 3 THEN amt ELSE 0 END), sum(amt)) AS top3_employee_share
  FROM by_emp GROUP BY location_id
),
by_mgr AS (
  SELECT location_id, manager_id, sum(amount) AS amt FROM v
  WHERE manager_id IS NOT NULL AND NOT is_self_approved GROUP BY location_id, manager_id
),
mgr_conc AS (
  SELECT location_id, try_divide(max(amt), sum(amt)) AS top_approver_share FROM by_mgr GROUP BY location_id
),
reasons AS (
  SELECT location_id, void_reason, sum(amount) AS amt,
         row_number() OVER (PARTITION BY location_id ORDER BY sum(amount) DESC) AS rn
  FROM v GROUP BY location_id, void_reason
),
joined AS (
  SELECT s.*, t.n_void_lines, t.void_amount, t.pct_zero_amount_lines, t.pct_self_approved, t.n_employees_voiding,
         ec.top3_employee_share, mc.top_approver_share, r.void_reason AS top_void_reason,
         try_divide(r.amt, t.void_amount) AS top_void_reason_share,
         try_divide(t.void_amount, s.gross_sales) AS void_rate,
         100 * try_divide(t.n_void_lines, s.n_receipts) AS void_lines_per_100_receipts
  FROM store s
  LEFT JOIN void_totals t ON t.location_id = s.location_id
  LEFT JOIN emp_conc   ec ON ec.location_id = s.location_id
  LEFT JOIN mgr_conc   mc ON mc.location_id = s.location_id
  LEFT JOIN reasons     r ON r.location_id = s.location_id AND r.rn = 1
),
med AS (
  SELECT percentile(void_rate, 0.5) AS m_void_rate, percentile(top3_employee_share, 0.5) AS m_top3,
         percentile(top_approver_share, 0.5) AS m_top_appr, percentile(pct_self_approved, 0.5) AS m_self,
         percentile(void_lines_per_100_receipts, 0.5) AS m_lines,
         percentile(cash_share_void_receipts - cash_share_other_receipts, 0.5) AS m_cash_gap
  FROM joined
)
SELECT
  j.location_id,
  j.store_name,
  j.n_receipts,
  j.n_void_lines,
  round(j.void_amount, 2)                         AS void_amount,
  round(j.void_rate, 5)                           AS void_rate,
  round(try_divide(j.void_rate, m.m_void_rate), 2) AS void_vs_chain,
  round(j.void_lines_per_100_receipts, 2)         AS void_lines_per_100_receipts,
  round(m.m_lines, 2)                             AS void_lines_per_100_receipts_chain_median,
  round(j.pct_zero_amount_lines, 3)               AS pct_zero_amount_lines,
  j.n_employees_voiding,
  round(j.top3_employee_share, 3)                 AS top3_employee_share,
  round(m.m_top3, 3)                              AS top3_employee_share_chain_median,
  round(j.top_approver_share, 3)                  AS top_approver_share,
  round(m.m_top_appr, 3)                          AS top_approver_share_chain_median,
  round(j.pct_self_approved, 4)                   AS pct_self_approved,
  round(m.m_self, 4)                              AS pct_self_approved_chain_median,
  round(j.cash_share_void_receipts, 3)            AS cash_share_void_receipts,
  round(j.cash_share_other_receipts, 3)           AS cash_share_other_receipts,
  round(m.m_cash_gap, 3)                          AS cash_share_gap_chain_median,
  j.top_void_reason,
  round(j.top_void_reason_share, 3)               AS top_void_reason_share,
  CASE
    WHEN j.top3_employee_share > m.m_top3 * 1.5 THEN 'Concentrated: a few people ring most of the voids'
    WHEN j.top_approver_share  > 0.8            THEN 'One manager approves most of the voids'
    WHEN j.pct_self_approved   > 0.10           THEN 'Many voids are self-approved'
    ELSE 'Spread across the staff: points to a process issue, not one person'
  END                                             AS void_pattern,
  rank() OVER (ORDER BY j.void_rate DESC)         AS void_rank
FROM joined j CROSS JOIN med m;

CREATE OR REFRESH MATERIALIZED VIEW gold.mv_store_void_reasons
COMMENT 'Per restaurant and void reason: void lines and dollars, share of the store total, and the chain-wide share of the same reason.'
TBLPROPERTIES ('quality' = 'gold')
AS
WITH v AS (
  SELECT v.location_id, c.store_name, v.void_reason, v.amount
  FROM silver.st_voids v
  JOIN silver.mv_checks c ON c.dt = v.dt AND c.location_id = v.location_id AND c.check_id = v.check_id
),
store_reason AS (
  SELECT location_id, first(store_name, true) AS store_name, void_reason, count(*) AS n_void_lines, sum(amount) AS void_amount
  FROM v GROUP BY location_id, void_reason
),
chain AS (
  SELECT void_reason, try_divide(sum(amount), sum(sum(amount)) OVER ()) AS chain_share
  FROM v GROUP BY void_reason
)
SELECT
  s.location_id,
  s.store_name,
  s.void_reason,
  s.n_void_lines,
  round(s.void_amount, 2)                                                            AS void_amount,
  round(try_divide(s.void_amount, sum(s.void_amount) OVER (PARTITION BY s.location_id)), 4) AS store_share,
  round(c.chain_share, 4)                                                            AS chain_share,
  round(try_divide(try_divide(s.void_amount, sum(s.void_amount) OVER (PARTITION BY s.location_id)), c.chain_share), 2) AS share_vs_chain
FROM store_reason s
LEFT JOIN chain c ON c.void_reason = s.void_reason;
