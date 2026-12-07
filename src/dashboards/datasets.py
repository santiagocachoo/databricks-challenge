# Dashboard datasets: every query reads gold tables only (plus silver lookups for names).
G = "workspace.gold"
DATASETS = {
"kpis": ("Headline numbers", f"""
SELECT
  (SELECT sum(clean_receipts) FROM {G}.mv_data_quality_summary)                          AS receipts,
  (SELECT count(DISTINCT location_id) FROM {G}.mv_store_risk_score)                     AS restaurants,
  (SELECT max(days_loaded) FROM {G}.mv_dollars_at_risk)                                  AS days,
  (SELECT sum(gross_sales) FROM {G}.mv_dollars_at_risk)                                  AS gross_sales,
  (SELECT sum(void_amount) FROM {G}.mv_dollars_at_risk)                                  AS void_amount,
  (SELECT sum(discount_amount) FROM {G}.mv_dollars_at_risk)                              AS discount_amount,
  (SELECT sum(comp_amount) FROM {G}.mv_dollars_at_risk)                                  AS comp_amount,
  (SELECT sum(excess_total_amount) FROM {G}.mv_dollars_at_risk)                          AS excess_total,
  (SELECT sum(annualized_excess) FROM {G}.mv_dollars_at_risk)                            AS excess_annualized,
  (SELECT sum(excess_total_amount) FROM (SELECT excess_total_amount FROM {G}.mv_dollars_at_risk ORDER BY excess_rank LIMIT 10))
    / (SELECT sum(excess_total_amount) FROM {G}.mv_dollars_at_risk)                      AS top10_share,
  (SELECT count_if(risk_tier = 'review first') FROM {G}.mv_employee_risk_score)          AS review_first,
  (SELECT count(*) FROM {G}.mv_employee_risk_score)                                      AS employees_scored,
  (SELECT sum(clean_receipts - flag_unbalanced) * 100.0 / sum(clean_receipts) FROM {G}.mv_data_quality_summary) AS pct_balanced
"""),
"excess_by_store_lever": ("Excess dollars by restaurant and lever (long)", f"""
SELECT store_name, excess_rank, lever, amount FROM (
  SELECT store_name, excess_rank, excess_total_amount,
         stack(3, 'Discounts', excess_discount_amount, 'Comped receipts', excess_comp_amount, 'Voids', excess_void_amount) AS (lever, amount)
  FROM {G}.mv_dollars_at_risk)
WHERE excess_rank <= 15
"""),
"excess_by_lever": ("Excess dollars by lever (chain)", f"""
SELECT lever, amount, annualized FROM (
  SELECT stack(3,
    'Discounts', sum(excess_discount_amount), sum(excess_discount_amount) * 365 / max(days_loaded),
    'Comped receipts', sum(excess_comp_amount), sum(excess_comp_amount) * 365 / max(days_loaded),
    'Voids', sum(excess_void_amount), sum(excess_void_amount) * 365 / max(days_loaded)) AS (lever, amount, annualized)
  FROM {G}.mv_dollars_at_risk)
"""),
"daily_chain": ("Chain void and discount rate per day", f"""
SELECT dt, weekday,
       sum(void_amount) / sum(gross_sales)      AS void_rate,
       sum(discount_amount) / sum(gross_sales)  AS discount_rate,
       sum(gross_sales)                         AS gross_sales
FROM {G}.mv_daily_store_kpis GROUP BY dt, weekday
"""),
"stores": ("Restaurant ranking", f"""
SELECT d.excess_rank, d.store_name, s.risk_score, s.risk_rank,
       d.excess_total_amount, d.annualized_excess, d.excess_per_1k_sales,
       d.excess_void_amount, d.excess_discount_amount, d.excess_comp_amount,
       d.gross_sales, d.void_rate, d.discount_rate, s.walkout_rate, d.comp_rate,
       s.void_vs_chain, s.discount_vs_chain, s.walkout_vs_chain, s.comp_vs_chain,
       d.n_review_first, d.n_watch, p.void_pattern
FROM {G}.mv_dollars_at_risk d
JOIN {G}.mv_store_risk_score s USING (location_id)
LEFT JOIN {G}.mv_store_void_profile p USING (location_id)
ORDER BY d.excess_rank
"""),
"store_review_first": ("Top 15 restaurants by review-first employees", f"""
SELECT store_name, n_review_first, n_watch
FROM {G}.mv_dollars_at_risk
ORDER BY n_review_first DESC, n_watch DESC, store_name
LIMIT 15
"""),
"cases": ("Review cases", f"""
SELECT case_id, main_store_name AS store_name, risk_tier, risk_score, n_top10_signals, why_flagged,
       excess_total_amount, excess_void_amount, excess_discount_amount,
       void_vs_median, discount_vs_median, walkout_rate, comp_vs_median, tip_over_bill_vs_median,
       void_rate, discount_rate, gross_sales, n_receipts, n_walkout_receipts, n_comped_receipts,
       CASE WHEN is_deleted_in_hr THEN 'Left the company' ELSE 'Still employed' END AS hr_status
FROM {G}.mv_review_cases
ORDER BY case_id
"""),
"case_receipts": ("Evidence receipts per case", f"""
SELECT r.case_id, c.main_store_name AS case_store, r.risk_tier, r.evidence, r.evidence_rank, r.dt, r.store_name, r.check_id,
       r.opened_at, r.amount, r.detail, r.approval, r.receipt_gross_sales, r.receipt_amount_paid, r.receipt_cash_paid
FROM {G}.mv_review_case_receipts r JOIN {G}.mv_review_cases c USING (case_id)
ORDER BY r.case_id, r.evidence, r.evidence_rank
"""),
"tier_compare": ("Review first vs everyone else (long)", f"""
SELECT grp, signal, rate FROM (
  SELECT CASE WHEN risk_tier = 'review first' THEN 'Review first' ELSE 'Everyone else' END AS grp,
         avg(void_rate) AS v, avg(discount_rate) AS d, avg(walkout_rate) AS w, avg(comp_rate) AS c
  FROM {G}.mv_employee_risk_score GROUP BY 1)
LATERAL VIEW stack(4, 'Void % of sales', v, 'Discount % of sales', d, 'Walkouts % of receipts', w, 'Comped % of receipts', c) t AS signal, rate
"""),
"void_profile": ("Void profile per restaurant", f"""
SELECT *,
       round(100 * void_rate, 2)                   AS void_rate_pct,
       round(100 * top3_employee_share, 1)         AS top3_share_pct,
       round(100 * top_approver_share, 1)          AS top_approver_pct,
       round(100 * pct_self_approved, 1)           AS self_approved_pct,
       round(100 * cash_share_void_receipts, 1)    AS cash_void_pct,
       round(100 * cash_share_other_receipts, 1)   AS cash_other_pct,
       CASE WHEN top_void_reason LIKE '86%' THEN 'Out of stock (86)' ELSE CASE top_void_reason
         WHEN 'CUST CHANG' THEN 'Customer changed order'
         WHEN 'NOT RECVD' THEN 'Not received' WHEN 'SERV ERR' THEN 'Server error' WHEN 'WRONG ITEM' THEN 'Wrong item'
         WHEN 'TOO MANY' THEN 'Rang too many' WHEN 'WRONG CHK' THEN 'Wrong check' WHEN 'OTHER' THEN 'Other'
         ELSE initcap(top_void_reason) END END      AS top_void_reason_label
FROM {G}.mv_store_void_profile
"""),
"void_reasons": ("Void reasons per restaurant vs chain (long)", f"""
SELECT store_name,
       CASE WHEN void_reason LIKE '86%' THEN 'Out of stock (86)' ELSE CASE void_reason
         WHEN 'CUST CHANG' THEN 'Customer changed order'
         WHEN 'NOT RECVD' THEN 'Not received' WHEN 'SERV ERR' THEN 'Server error' WHEN 'WRONG ITEM' THEN 'Wrong item'
         WHEN 'TOO MANY' THEN 'Rang too many' WHEN 'WRONG CHK' THEN 'Wrong check' WHEN 'OTHER' THEN 'Other'
         ELSE initcap(void_reason) END END AS void_reason,
       share_type, share
FROM {G}.mv_store_void_reasons
LATERAL VIEW stack(2, 'This restaurant', store_share, 'Chain', chain_share) t AS share_type, share
"""),
"store_monthly": ("Monthly void rate: restaurant vs rest of chain", f"""
WITH m AS (SELECT date_trunc('MONTH', dt) AS month, store_name, sum(void_amount) AS v, sum(gross_sales) AS g
           FROM {G}.mv_daily_store_kpis GROUP BY 1, 2),
t AS (SELECT month, sum(v) AS v, sum(g) AS g FROM m GROUP BY 1)
SELECT m.store_name, m.month, 'This restaurant' AS series, m.v / m.g AS void_rate FROM m
UNION ALL
SELECT m.store_name, m.month, 'Rest of chain' AS series, (t.v - m.v) / (t.g - m.g) AS void_rate FROM m JOIN t USING (month)
"""),
"sanity_tier": ("Sanity check: share who left by risk tier", f"""
SELECT initcap(cohort) AS cohort, sort_order, n_employees, n_left, pct_left / 100 AS pct_left, lift, pct_left_all / 100 AS pct_left_all
FROM {G}.mv_score_sanity_check WHERE check_name = 'Risk tier'
"""),
"sanity_signal": ("Sanity check: lift by signal (top 10% vs rest)", f"""
SELECT initcap(replace(check_name, 'Top 10% on ', '')) AS signal,
       CASE WHEN lift >= 1.3 THEN 'Carries the signal' ELSE 'No clear difference' END AS reading, n_employees, pct_left / 100 AS pct_left, pct_left_rest / 100 AS pct_left_rest, lift
FROM {G}.mv_score_sanity_check
WHERE check_name LIKE 'Top 10% on %' AND check_name <> 'Top 10% on voids and walkouts' AND cohort = 'Yes'
"""),
"quality": ("Data quality per day", f"""
SELECT dt, raw_receipts, copies_removed, clean_receipts, unreconciled_receipts, pct_balanced, pct_flagged
FROM {G}.mv_data_quality_summary
"""),
"quality_kpis": ("Data quality headline", f"""
SELECT sum(raw_receipts) AS raw_receipts, sum(copies_removed) AS copies_removed, sum(clean_receipts) AS clean_receipts,
       sum(unreconciled_receipts) AS unreconciled,
       sum(clean_receipts - flag_unbalanced) * 100.0 / sum(clean_receipts) AS pct_balanced,
       sum(receipts_with_any_flag) * 100.0 / sum(clean_receipts) AS pct_flagged,
       (SELECT concat(CAST(count_if(passed) AS STRING), ' / ', CAST(count(*) AS STRING)) FROM {G}.quality_gate_results
         WHERE run_at = (SELECT max(run_at) FROM {G}.quality_gate_results)) AS gate_last_run
FROM {G}.mv_data_quality_summary
"""),
"pairs_summary": ("Approval pairs: top manager's share of each employee's approvals, by tier", f"""
WITH top AS (
  SELECT employee_id, employee_tier, max(share_of_employee_approvals) AS top_share, max(CAST(is_dominant_pair AS INT)) AS has_dominant
  FROM {G}.mv_approval_pairs WHERE employee_tier <> 'not scored' GROUP BY employee_id, employee_tier)
SELECT initcap(employee_tier) AS employee_tier, count(*) AS employees, percentile(top_share, 0.5) AS median_share, sum(has_dominant) AS dominant_pairs
FROM top GROUP BY employee_tier
"""),
"monday_picks": ("Three restaurants per strategy", f"""
SELECT CAST(monday AS STRING) AS review_date, strategy, position, store_name, location_id
FROM {G}.mv_weekly_review_backtest
LATERAL VIEW stack(2, 'Void dollars', volume_rank, 'Above median', excess_rank) t AS strategy, position
WHERE position <= 3 ORDER BY monday DESC, strategy, position
"""),
"monday_coverage": ("Share of next week's excess covered", f"""
SELECT CAST(monday AS STRING) AS review_date, strategy,
       try_divide(sum(CASE WHEN position <= 3 THEN observed_excess ELSE 0 END),
                  sum(observed_excess)) AS coverage
FROM {G}.mv_weekly_review_backtest
LATERAL VIEW stack(2, 'Void dollars', volume_rank, 'Above median', excess_rank) t AS strategy, position
GROUP BY monday, strategy
"""),
}

# Separate dataset keeps the historical comparison independent of the Monday selector.
DATASETS["monday_history"] = ("All evaluable Mondays", DATASETS["monday_coverage"][1])
